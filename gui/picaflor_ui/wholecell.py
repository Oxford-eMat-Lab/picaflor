"""The Edge and Full cell tabs: the edge table (``picaflor.edge``), the unit-cell table (``picaflor.network``) and the whole-cell
network (``picaflor.fullcell``) of the engine, run in a job process like the other tabs.

Nothing here solves physics of its own: the tables and the network come from the engine's public functions, and the
designs are built from the engine's description classes (``Outline``, ``Line``, ``Sheet``, ``Pad``, ``Maps``,
``EdgeLaw``) and generators (``finger_unit``, ``bus_unit``, ``edge_strip``, ``opening_rect``, ``ibc_case``).

The case keeps the settings of the two tabs in ``case["edge_cell"]`` and ``case["full_cell"]``; they do not change the
results of the Run tab.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
import os
import time
import warnings

import numpy as np

from . import cases, limits
from .cases import CaseError, build_device, fingerprint, numerics_of

Q = 1.6021773e-19                      #: elementary charge (C), as picaflor.edge
#: bumped when the data of an edge or full-cell result change shape
RESULT_FORMAT = 1
#: largest lattice (rows × columns) of a whole cell
MAX_PATCHES = 160_000

# ---------------------------------------------------------------------------------------------------------- settings
EDGE_DEFAULTS = {
    "wall": "srh",             # "srh": recombination velocity S; "j0": saturation currents per wall area
    "s": 1000.0,               # cm/s
    "j01": 0.0,                # A/cm² of wall
    "j02": 0.0,                # A/cm² of wall
    "damage_um": 0.0,          # width of the damaged strip next to the wall (µm); 0: none
    "damage_tau_us": 1.0,      # its lifetime (µs)
    "orientation": "parallel",  # "parallel": the edge runs along the fingers; "perpendicular": across them
    "wall_side": "start",      # "start": the wall at x = 0 of the unit cell (the first column); "end": at x = W
    "jsc_ma": 40.0,            # uniform generation, as a short-circuit current density (mA/cm²)
    "vmax": 0.75,              # V
    "points": 31,
    "suns": [0.0, 1.0],
    "periods": 4,
    "level": 1,
    "level_3d": 0,             # mesh level of the 3D strip (a 3D case); its voltage nodes are 0.025 V apart
    "zone": None,              # the edge zone between the wall and the first unit cell (None or {"on": False}: none)
}

#: one column of the edge zone, in the units of the Surfaces tab
ZONE_COLUMN_DEFAULT = {"width": 1.0, "unit": "mm", "contact": 0.0, "sheet": 0.0, "j01": 0.0, "j02": 0.0, "gsh": 0.0, "transmission": 1.0}
ZONE_DEFAULT = {"on": False, "tau_us": None,
                "front": [dict(ZONE_COLUMN_DEFAULT)], "rear": [dict(ZONE_COLUMN_DEFAULT)]}
MAX_ZONE_COLUMNS = 12

TABLE_DEFAULTS = {"vmax": 0.8, "points": 41, "suns": [0.0, 0.5, 1.0, 1.2]}

FULLCELL_DEFAULTS = {
    "design": "h",
    "params": None,            # filled from the design's fields
    "geometry": None,          # the FullCellCase as a dict; built from the design unless edited by hand
    "edited": False,
    "metal_tcr": "Ag",         # metal of the lines, for their resistance at the temperature of the solve: "Ag" | "Cu" | "Al" | "custom" | "none"
    "metal_tcr_value": 0.0038, # the typed coefficient (1/K at 20 °C) for "custom"
    "edge_law": "none",        # "none" | "diode" | "table" (the Edge tab's table)
    "edge_j0": 1e-9,           # A/cm (diode law)
    "edge_n": 2.0,
    "edge_sides": "all",       # "all" | "x" | "y"
    "illumination": 1.0,       # suns on the whole cell (multiplies the design's own map)
    "feature_losses": False,   # also the shading, contact and edge losses as differences of runs
    "table": dict(TABLE_DEFAULTS),
    "sizes": [],               # side lengths (cm) of the size study; empty: no study
}

WALLS = ("srh", "j0")
ORIENTATIONS = ("parallel", "perpendicular")
EDGE_LAWS = ("none", "diode", "table")
SIDES = ("all", "x", "y")


def _num(v, label, lo=None, hi=None, integer=False, strict_lo=False):
    return cases._num(v, label, lo=lo, hi=hi, integer=integer, strict_lo=strict_lo)


def _suns(v, label):
    if not isinstance(v, list) or not v or not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        raise CaseError(f"{label}: give a list of numbers, for example 0, 1.")
    s = [float(x) for x in v]
    if any(x < 0 or x > 10 for x in s) or any(b <= a for a, b in zip(s, s[1:])):
        raise CaseError(f"{label}: the levels must rise and lie between 0 and 10 suns.")
    return s


def edge_settings(case: dict) -> dict:
    """The Edge tab's settings of a case, checked, with the defaults for anything missing."""
    raw = dict(EDGE_DEFAULTS)
    raw.update((case.get("edge_cell") or {}))
    e = {}
    if raw["wall"] not in WALLS:
        raise CaseError("The wall must be described by a recombination velocity or by saturation currents.")
    e["wall"] = raw["wall"]
    e["s"] = _num(raw["s"], "Wall recombination velocity", lo=0)
    e["j01"] = _num(raw["j01"], "Wall J01", lo=0)
    e["j02"] = _num(raw["j02"], "Wall J02", lo=0)
    e["damage_um"] = _num(raw["damage_um"], "Damaged strip width", lo=0, hi=10000)
    e["damage_tau_us"] = _num(raw["damage_tau_us"], "Damaged strip lifetime", lo=0, strict_lo=True)
    if raw["orientation"] not in ORIENTATIONS:
        raise CaseError("The orientation must be along the fingers or across them.")
    e["orientation"] = raw["orientation"]
    if raw["wall_side"] not in ("start", "end"):
        raise CaseError("The wall side must be the start or the end of the unit cell.")
    e["wall_side"] = raw["wall_side"]
    e["jsc_ma"] = _num(raw["jsc_ma"], "Generation (short-circuit current density)", lo=0, hi=100)
    src = raw.get("gen_source", "typed")
    if src not in ("typed", "optics"):
        raise CaseError("The generation of the edge table is typed, or taken from the optics of the case.")
    if src == "optics":                                    # in the settings (and the key) only when chosen (Gate G51)
        e["gen_source"] = "optics"
    e["vmax"] = _num(raw["vmax"], "Highest voltage of the edge table", lo=0.1, hi=1.5)
    e["points"] = _num(raw["points"], "Voltages of the edge table", lo=3, hi=121, integer=True)
    e["suns"] = _suns(raw["suns"], "Illumination levels of the edge table")
    e["periods"] = _num(raw["periods"], "Periods next to the wall", lo=1, hi=16, integer=True)
    e["level"] = _num(raw["level"], "Mesh level", lo=0, hi=3, integer=True)
    e["level_3d"] = _num(raw.get("level_3d", 0), "Mesh level of the 3D strip", lo=0, hi=2, integer=True)
    e["zone"] = zone_settings(raw.get("zone"))
    return e


FCA_EDGE_NOTE = ("The free-carrier absorption of the Optics tab does not enter the edge table by itself: the edge is solved with the "
                 "uniform generation set by the short-circuit current density of the Edge tab. Choose \"From the optics of the case\" "
                 "there, or take the short-circuit current of a run of this case (\"Take from the last run\"): both include the absorption.")
FCA_EDGE_OPTICS = ("The generation of the edge table is that of the case's own optics, so it includes the free-carrier absorption of "
                   "the Optics tab.")
GEN_OPTICS_NOTE = ("The generation of the edge table is taken from the optics of the case: all the carriers the light of the Optics tab "
                   "generates in the unit cell at 1 sun, spread evenly through the wafer.")
NO_FRONT_LIGHT = "The generation of the edge table cannot be taken from the optics: the case has no front illumination. Type it instead."


def _zone_columns(cols, side):
    if not isinstance(cols, list) or not cols:
        raise CaseError(f"Edge zone, {side}: give at least one column.")
    if len(cols) > MAX_ZONE_COLUMNS:
        raise CaseError(f"Edge zone, {side}: at most {MAX_ZONE_COLUMNS} columns.")
    out = []
    for k, c in enumerate(cols, 1):
        if not isinstance(c, dict):
            raise CaseError(f"Edge zone, {side}: column {k} is not valid.")
        raw = dict(ZONE_COLUMN_DEFAULT); raw.update(c)
        lab = f"Edge zone, {side} column {k}"
        if raw["unit"] not in ("mm", "%"):
            raise CaseError(f"{lab}: the width is given in mm or in % of the unit-cell width.")
        out.append({"width": _num(raw["width"], f"{lab}, width", lo=0),
                    "unit": raw["unit"],
                    "contact": _num(raw["contact"], f"{lab}, contact resistivity", lo=0),
                    "sheet": _num(raw["sheet"], f"{lab}, sheet resistance"),
                    "j01": _num(raw["j01"], f"{lab}, J01", lo=0),
                    "j02": _num(raw["j02"], f"{lab}, J02", lo=0),
                    "gsh": _num(raw["gsh"], f"{lab}, shunt conductance", lo=0),
                    "transmission": _num(raw["transmission"], f"{lab}, transmission", lo=0, hi=1)})
    return out


def zone_settings(raw):
    """The edge zone of the Edge tab, checked; None when there is none (absent or switched off)."""
    if not raw or not isinstance(raw, dict) or not raw.get("on"):
        return None
    z = {"front": _zone_columns(raw.get("front"), "front"), "rear": _zone_columns(raw.get("rear"), "rear")}
    tau = raw.get("tau_us")
    z["tau_us"] = None if tau is None or tau == "" else _num(tau, "Edge zone lifetime", lo=0, strict_lo=True)
    return z


def zone_of(z):
    """The engine's EdgeZone of the checked settings (None: no zone)."""
    if not z:
        return None
    from picaflor import edge as E
    col = lambda c: E.ZoneColumn(c["width"], c["unit"], c["contact"], c["sheet"], c["j01"], c["j02"], c["gsh"], c["transmission"])
    return E.EdgeZone([col(c) for c in z["front"]], [col(c) for c in z["rear"]],
                      None if z["tau_us"] is None else z["tau_us"] / 1e6)


def table_settings(fc: dict) -> dict:
    raw = dict(TABLE_DEFAULTS)
    raw.update((fc.get("table") or {}))
    return {"vmax": _num(raw["vmax"], "Highest voltage of the unit-cell table", lo=0.2, hi=1.5),
            "points": _num(raw["points"], "Voltages of the unit-cell table", lo=5, hi=401, integer=True),
            "suns": _suns(raw["suns"], "Illumination levels of the unit-cell table")}


def edge_voltages(e):
    return [float(v) for v in np.round(np.linspace(0.0, e["vmax"], e["points"]), 6)]


def table_voltages(t):
    return [float(v) for v in np.round(np.linspace(0.0, t["vmax"], t["points"]), 6)]


def wall_of(e):
    """The engine's Wall of the settings."""
    from picaflor.edge import Wall
    dmg = e["damage_um"] / 1e4
    return Wall(kind=e["wall"], s=e["s"] if e["wall"] == "srh" else 0.0,
                j01=e["j01"] if e["wall"] == "j0" else 0.0, j02=e["j02"] if e["wall"] == "j0" else 0.0,
                damage_width=dmg, damage_tau=(e["damage_tau_us"] / 1e6) if dmg > 0 else None,
                flip=e["wall_side"] == "end")


# ---------------------------------------------------------------------------------------------------------- the device
def device_case(case: dict) -> dict:
    """The case the tables are made from: the case's own physics and surfaces, with series resistance 0 (the geometry of
    the Full cell tab supplies the grid)."""
    c = {k: v for k, v in copy.deepcopy(case).items() if k not in ("edge_cell", "full_cell", "name", "description")}
    c.setdefault("device", {})["series_r"] = 0.0
    cases.drop_inactive(c)
    return c


def _engine(ex) -> str:
    """The engine's sentence of a refusal, as it is (with a full stop at the end)."""
    t = str(ex).strip()
    return t if t[-1:] in ".!?" else t + "."


def _case_error(text, ex=None):
    """A ``CaseError`` with the limitation of the engine's exception ``ex`` (its attribute ``limit``, if any)."""
    err = CaseError(text)
    err.limit = limits.limit_of(ex) if ex is not None else None
    return err


#: the interface's own refusal of bulk defects with the edge across the fingers in a 2D case (the engine has no averaged form)
DEFECTS_ACROSS = ("In a 2D case the edge across the fingers is solved on surfaces averaged over the columns, and the bulk defects of the "
                  "case have no averaged form: they would sit along the edge at their positions across the fingers. Set the orientation "
                  "to along the fingers, or switch the bulk defects off for the edge.")


def edge_refusal_info(case: dict, e=None):
    """(None, None) when the engine can make the edge table of this case, else (the sentence of the refusal, the limitation the
    engine names or None).

    Asks the engine's constructors, which refuse what the cross-section (2D) or the strip (3D) cannot hold, without solving
    anything: ``EdgeDevice.from_pc3d`` (2D: thin-layer stacks, an MS minority path, the skin's vertical resistance, the
    resistive metal; limitation L39) and ``EdgeDevice3D.from_pc3d`` (3D: the same options; L40); for a zone or a damaged
    strip the cell itself is built (``EdgeZone.regions`` checks the zone), ``EdgeCell3D`` in 3D on the cell the table solves
    (turned for the edge across the fingers). The interface adds two refusals of its own for the 2D edge across the fingers,
    which it builds from averaged surfaces: an edge zone, and bulk defects (no averaged form)."""
    from picaflor import edge as E
    e = e or edge_settings(case)
    dev = build_device(device_case(case)).fitted()
    wall = wall_of(e)
    try:
        wall.check()
        z = zone_of(e["zone"])
        if dev.requires_3d():
            from picaflor import edge3d
            ed3 = edge3d.EdgeDevice3D.from_pc3d(dev, gen=1.0)
            if z is not None or wall.damage_width > 0:
                d = ed3.transposed() if e["orientation"] != "parallel" else ed3
                if z is not None:
                    d = dataclasses.replace(d, zone=z)
                edge3d.EdgeCell3D(d, wall, 1, 0)                     # builds the mesh with the zone and the strip; no solve
        else:
            ed = E.EdgeDevice.from_pc3d(dev, gen=1.0)
            if e["orientation"] != "parallel":
                if z is not None:
                    return ("The edge zone is described for the edge that runs along the fingers; for the edge across the fingers "
                            "the surfaces are averaged over the columns, so set the orientation to along the fingers or switch the zone off."), None
                if ed.defects is not None:
                    return DEFECTS_ACROSS, None
            if z is not None:
                z.regions(dev.width)
    except (NotImplementedError, ValueError) as ex:
        return _engine(ex), limits.limit_of(ex)
    return None, None


def edge_refusal(case: dict, e=None):
    """None when the engine can make the edge table of this case, else the sentence of the refusal (``edge_refusal_info``)."""
    return edge_refusal_info(case, e)[0]


def _raise_refusal(case: dict, e=None):
    """Raise the ``CaseError`` of a refused edge table, with the limitation the engine names; nothing when it can be made."""
    why, lim = edge_refusal_info(case, e)
    if why:
        err = CaseError("The edge table cannot be made for this case: " + why)
        err.limit = lim
        raise err


def cut_falls(case: dict, e=None):
    """"finger" or "gap": where the wall of the edge along the fingers cuts the unit cell, from the engine's
    ``fullcell_workflow.wall_cut`` (Gate G55; the page read the regions itself up to 0.44, with the same answers for the
    examples); None when it cannot be told (a front layout, no front contact, contacts at both ends, a refused device) or
    for the edge across the fingers."""
    from picaflor.fullcell_workflow import wall_cut
    e = e or edge_settings(case)
    if e["orientation"] != "parallel":
        return None
    try:
        return wall_cut(build_device(device_case(case)), wall_of(e))
    except (CaseError, NotImplementedError, ValueError):
        return None


#: the Full cell tab's note when the Edge tab's cut does not match the outline of the designs (half a pitch from a finger)
CUT_NOTE = ("The edge table cuts the unit cell through the middle of a finger, while the outline of the Full cell tab's designs lies in "
            "the middle of a gap, half a finger pitch from the first finger. For the cut of these designs set the wall position in the "
            "Edge tab to the other side of the unit cell.")


def cut_note(case: dict):
    """``CUT_NOTE`` when the Full cell tab's edge is the edge table and the Edge tab's cut falls through a finger; else None."""
    fc = case.get("full_cell") or {}
    if fc.get("edge_law", "none") != "table":
        return None
    try:
        e = edge_settings(case)
    except CaseError:
        return None
    return CUT_NOTE if cut_falls(case, e) == "finger" else None


def _check_error(chk):
    """The ``CaseError`` of a failed ``edge_check``: its sentences, and the limitation of the refusal when the engine named one."""
    bad = [i for i in chk["items"] if not i["ok"]]
    err = CaseError(" ".join(i["text"] for i in bad))
    err.limit = next(((i.get("limit") or {}).get("id") for i in bad if i.get("limit")), None)
    return err


def edge_check(case: dict) -> dict:
    """What the Edge tab can do with this case: a list of plain statements, and whether the edge table can be made."""
    items, ok = [], True
    try:
        e = edge_settings(case)
        dev = build_device(device_case(case)).fitted()
        why, lim = edge_refusal_info(case, e)
    except CaseError as ex:
        return {"ok": False, "items": [{"ok": False, "text": str(ex)}], "dimension": case.get("dimension", "2D"), "cut_note": None}
    b3d = dev.requires_3d()
    if why:
        ok = False
        items.append({"ok": False, "text": "The edge table cannot be made for this case: " + why +
                      " In the Full cell tab the edge can still be described by a saturation current per length (the diode law).",
                      "limit": limits.describe(lim)})
    else:
        if b3d:
            items.append({"ok": True, "text": "This case needs the 3D solver, so the edge is a strip of 3D unit cells next to the wall. "
                                              "Its table has its own voltages, %.3g V apart, and takes minutes per illumination level"
                                              "%s." % (0.025, "; bulk defects make it longer, because their edges add points to the mesh" if any(dev.defects_enabled) else "")})
            if e["orientation"] == "perpendicular":
                items.append({"ok": True, "text": "Across the fingers, the strip is the unit cell turned by a quarter turn; this is exact in 3D."})
        items.append({"ok": True, "text": "Both tables are made with the physics and the surfaces of the case."})
        sr = (case.get("device") or {}).get("series_r", 0)
        items.append({"ok": True, "text": "The series resistance of the case is set to 0 for the tables: in the Full cell tab the metal grid supplies it."
                                          + (" (The case has %s Ω·cm².)" % sr if sr else "")})
        items.append({"ok": True, "text": "The edge table is solved with a uniform generation through the wafer, set by the short-circuit current density below; "
                                          "the unit-cell table keeps the light of the Optics tab."})
        if e["zone"]:
            items.append({"ok": True, "text": "The edge zone lies between the wall and the first unit cell; the table is the loss against the same area of unit cell."})
        if e.get("gen_source") == "optics":
            items.append({"ok": True, "text": GEN_OPTICS_NOTE})
        if cases.fca_of(case) is not None:
            items.append({"ok": True, "text": FCA_EDGE_OPTICS if e.get("gen_source") == "optics" else FCA_EDGE_NOTE})
        cut = cut_falls(case, e)
        if cut == "finger":
            items.append({"ok": True, "text": "The wall cuts the unit cell through the middle of a finger. The outline of the Full cell tab's designs "
                                              "lies in the middle of a gap: for that cut put the wall at the other side of the unit cell."})
        elif cut == "gap":
            items.append({"ok": True, "text": "The wall cuts the unit cell through the middle of a gap between fingers, as the outline of the Full cell tab's designs does."})
    return {"ok": ok, "items": items, "dimension": "3D" if b3d else "2D", "cut_note": cut_note(case)}


# ---------------------------------------------------------------------------------------------------------- tables (cached)
def _table_dir(run_dir):
    d = os.path.join(run_dir or cases.RUN_DIR, "tables")
    os.makedirs(d, exist_ok=True)
    return d


def _write_atomic(path, obj):
    tmp = path + ".tmp%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    os.replace(tmp, path)


def unit_key(dcase, t):
    import picaflor
    return "unit-" + fingerprint({"c": {k: v for k, v in dcase.items() if k != "tasks"}, "t": t, "v": picaflor.__version__})


def edge_key(dcase, e):
    import picaflor
    return "edge-" + fingerprint({"c": {k: v for k, v in dcase.items() if k != "tasks"}, "e": edge_key_part(dcase, e), "v": picaflor.__version__})


def edge_key_part(dcase, e):
    """The settings an edge table depends on: those of the 2D cross-section, or of the 3D strip (whose voltages are its own
    nodes over 0 to the highest voltage, so the number of voltages does not count); the zone only when there is one."""
    b3d = build_device(dcase).fitted().requires_3d()
    names = ["wall", "s", "j01", "j02", "damage_um", "damage_tau_us", "orientation", "wall_side", "jsc_ma", "vmax", "suns", "periods"]
    names += ["level_3d"] if b3d else ["points", "level"]
    keep = {k: e[k] for k in names}
    if e.get("gen_source") == "optics":                    # the typed number does not count; the optics are in the device's key
        keep.pop("jsc_ma")
        keep["gen_source"] = "optics"
    if e.get("zone"):
        keep["zone"] = e["zone"]
    return keep


def make_unit_table(dcase, t):
    """The engine's unit-cell table of a device case (direct call; no cache)."""
    from picaflor.network import UnitCellTable
    from picaflor.simulate import Simulation
    dev = build_device(dcase)
    return UnitCellTable.from_simulation(Simulation(dev, numerics=numerics_of(dcase)), table_voltages(t), t["suns"])


def generation_of(dev, e, numerics=None):
    """Uniform generation (cm⁻³ s⁻¹ at 1 sun) of the settings: the one that gives the typed short-circuit current
    density, or, with "from the optics of the case", the engine's photogeneration per area of the device's own optics
    (``Simulation.g_tot``: the spectrum, the optical model and free-carrier absorption included) at 1 sun of its front
    light, spread evenly through the wafer."""
    if e.get("gen_source") == "optics":
        from picaflor.simulate import Simulation
        suns = float(dev.illumination.front_suns)
        if not suns > 0:
            raise CaseError(NO_FRONT_LIGHT)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            g_tot = float(Simulation(dev, numerics=numerics).g_tot)
        return g_tot / suns / dev.fitted().height
    return (e["jsc_ma"] / 1e3) / (Q * dev.fitted().height)


def edge_call(dev, e, numerics=None):
    """The arguments of the engine's ``edge_table_from_device`` for these settings, as (args, kwargs); None for the 2D
    edge across the fingers, which is made from the engine's cells on averaged surfaces (``make_edge_table``)."""
    gen = generation_of(dev, e, numerics)
    wall = wall_of(e)
    if dev.fitted().requires_3d():
        return (dev, wall, [0.0, e["vmax"]], e["suns"]), dict(n_periods=e["periods"], level=e["level_3d"], gen=gen,
                                                             edge_along="y" if e["orientation"] == "parallel" else "x",
                                                             zone=zone_of(e["zone"]))
    if e["orientation"] != "parallel":
        return None
    return (dev, wall, edge_voltages(e), e["suns"]), dict(n_periods=e["periods"], level=e["level"], gen=gen, zone=zone_of(e["zone"]))


def make_edge_table(dcase, e):
    """The engine's edge table of a device case (direct call; no cache). A 2D case along the fingers, and every 3D case:
    ``edge_table_from_device`` (the 3D strip of ``picaflor.edge3d`` for a 3D case, with the edge across the fingers as the
    unit cell turned by a quarter turn); a 2D case across the fingers: the engine's cells on the area-averaged surfaces
    (``EdgeDevice.perpendicular``)."""
    from picaflor import edge as E
    dev = build_device(dcase)
    why, lim = edge_refusal_info(dcase, e)
    if why:
        err = CaseError("The edge table cannot be made for this case: " + why)
        err.limit = lim
        raise err
    call = edge_call(dev, e, numerics_of(dcase))
    if call is not None:
        return E.edge_table_from_device(*call[0], **call[1])
    gen = generation_of(dev, e, numerics_of(dcase))
    wall = wall_of(e)
    vs, ss = edge_voltages(e), e["suns"]
    ed = E.EdgeDevice.from_pc3d(dev, gen=gen).perpendicular()
    cw = E.EdgeCell(ed, wall, e["periods"], e["level"])
    cm = E.EdgeCell(ed, E.Wall(kind="mirror", flip=wall.flip), e["periods"], e["level"])
    rows = []
    for s in ss:
        xw = xm = None
        row = []
        for v in vs:
            sw = cw.solve(v, s, xw); sm = cm.solve(v, s, xm)
            xw, xm = sw["x"], sm["x"]
            row.append(sw["i_balance"] - sm["i_balance"])
        rows.append(row)
    return E.EdgeTable(vs, ss, np.array(rows))


def cached_unit_table(dcase, t, run_dir, emit=lambda *a, **k: None):
    from picaflor.network import UnitCellTable
    key = unit_key(dcase, t)
    p = os.path.join(_table_dir(run_dir), key + ".json")
    name = "Unit-cell table (%d voltages × %d illumination levels)" % (t["points"], len(t["suns"]))
    emit("step", name=name, state="running")
    t0 = time.perf_counter()
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
        tab = UnitCellTable(d["v"], d["suns"], np.array(d["j"]), d["vt"])
        tab.converged = np.array(d["converged"], bool)
        emit("step", name=name, state="done", seconds=time.perf_counter() - t0)
        return tab, key, True
    tab = make_unit_table(dcase, t)
    _write_atomic(p, {"v": tab.v.tolist(), "suns": tab.suns.tolist(), "j": np.asarray(tab.j).tolist(), "vt": float(tab.vt),
                      "converged": np.asarray(tab.converged).tolist()})
    emit("step", name=name, state="done", seconds=time.perf_counter() - t0)
    return tab, key, False


def cached_edge_table(dcase, e, run_dir, emit=lambda *a, **k: None):
    from picaflor.edge import EdgeTable
    key = edge_key(dcase, e)
    p = os.path.join(_table_dir(run_dir), key + ".json")
    b3d = build_device(dcase).fitted().requires_3d()
    from picaflor.edge3d import table_voltages as _nodes
    nv = len(_nodes([0.0, e["vmax"]])) if b3d else e["points"]
    name = ("3D edge table (%d voltages × %d illumination levels)" if b3d else "Edge table (%d voltages × %d illumination levels)") % (nv, len(e["suns"]))
    emit("step", name=name, state="running")
    t0 = time.perf_counter()
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as fh:
            d = json.load(fh)
        emit("step", name=name, state="done", seconds=time.perf_counter() - t0)
        return EdgeTable(d["v"], d["suns"], np.array(d["i_e"])), key, True
    try:
        tab = make_edge_table(dcase, e)
    except NotImplementedError as ex:
        raise _case_error("The edge table cannot be made for this case: " + _engine(ex), ex) from ex
    except RuntimeError as ex:
        raise _case_error(EDGE_NOT_SOLVED + " The solver reported: " + _engine(ex), ex) from ex
    _write_atomic(p, {"v": tab.v.tolist(), "suns": tab.suns.tolist(), "i_e": tab.i_e.tolist()})
    emit("step", name=name, state="done", seconds=time.perf_counter() - t0)
    return tab, key, False


def _f(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def unconverged(tab):
    """Points of a unit-cell table whose solve did not report convergence, apart from the dark point at 0 V (no current,
    so no relative change to converge on)."""
    c = np.asarray(tab.converged, bool).copy()
    v, s = np.asarray(tab.v), np.asarray(tab.suns)
    c[np.ix_(s == 0.0, v == 0.0)] = True
    return int(np.sum(~c))


def unit_point(tab, s=1.0):
    """Short-circuit current, open-circuit voltage and maximum power point of the unit-cell table at s suns."""
    from scipy.optimize import brentq, minimize_scalar
    j = lambda v: float(tab(v, s)[0])
    jsc = j(0.0)
    vmax = float(tab.v[-1])
    if j(vmax) >= 0:
        raise CaseError("The unit-cell table ends below the open-circuit voltage (%.3g V at %.3g suns). Raise its highest voltage under "
                        "Advanced in the Full cell tab." % (vmax, s))
    voc = brentq(j, 0.0, vmax, xtol=1e-12)
    r = minimize_scalar(lambda v: -v * j(v), bounds=(0.5 * voc, voc), method="bounded", options={"xatol": 1e-9})
    vmp = float(r.x)
    return {"jsc": jsc, "voc": voc, "vmp": vmp, "jmp": j(vmp), "pmp": vmp * j(vmp)}


# ---------------------------------------------------------------------------------------------------------- warnings, fits
def plain_warning(w) -> str:
    """A caught warning as the sentence the engine wrote (the class name is left out; it says nothing to the user)."""
    return str(w.message).strip()


def warning_limits(records) -> dict:
    """The limitation of each caught warning that names one, keyed by its sentence (``plain_warning``), for the page's link."""
    out = {}
    for w in records:
        lim = limits.limit_of(w)
        if lim:
            out[plain_warning(w)] = limits.describe(lim)
    return out


#: the sentence for an edge cross-section or 3D strip that does not converge; the solver's own sentence follows it
EDGE_NOT_SOLVED = ("The edge table could not be made: the cross-section next to the wall did not converge at one of its voltages. "
                   "In a 3D case this is known for small round rear contacts (below about 55 µm radius in a 1 mm unit cell); a "
                   "larger contact, or the diode law of the Full cell tab, avoids it.")

#: window width (V) of the engine's ``EdgeTable.fit_dark_window``
FIT_WINDOW_V = 0.2


def edge_fits(etab, vt):
    """The two diode fits of the dark edge current: the engine's ``fit_dark`` over 0.4 to 0.7 V (or to the top of the
    table), and ``fit_dark_window``, the 0.2 V window of the table's own nodes where the diode law fits best."""
    if float(etab.suns[0]) != 0.0:
        msg = "The edge table has no dark row (an illumination level of 0 suns), so no diode law is fitted to the dark edge current."
        return {"error": msg}, {"error": msg}
    v_lo, v_hi = 0.4, min(0.7, float(etab.v[-1]))
    try:
        if v_hi - v_lo < 0.1:
            raise ValueError("the edge table ends below 0.5 V")
        j0e, ne, resid = etab.fit_dark(v_lo, v_hi, vt=vt)
        fit = {"j0e": float(j0e), "n_e": float(ne), "residual": float(resid), "v_lo": v_lo, "v_hi": v_hi}
    except ValueError as ex:
        fit = {"error": "The dark edge current could not be fitted by a diode law over 0.4 to 0.7 V (%s)." % ex}
    try:
        j0e, ne, resid, (lo, hi) = etab.fit_dark_window(FIT_WINDOW_V, vt=vt)
        if not all(math.isfinite(x) for x in (j0e, ne, resid)):
            raise ValueError("the fit gave no finite values")
        win = {"j0e": float(j0e), "n_e": float(ne), "residual": float(resid), "v_lo": float(lo), "v_hi": float(hi), "width": FIT_WINDOW_V}
    except ValueError as ex:
        win = {"error": "No window of %g V of the table fits the dark edge current by a diode law (%s)." % (FIT_WINDOW_V, ex)}
    return fit, win


def zone_drawing(z, width_cm):
    """The zone's columns in cm from the wall, front and rear, for the drawing and the result."""
    def side(cols):
        out, x = [], 0.0
        for c in cols:
            w = c["width"] * 0.1 if c["unit"] == "mm" else c["width"] * width_cm / 100.0
            out.append(dict(c, x0=x, x1=x + w)); x += w
        return out
    return {"front": side(z["front"]), "rear": side(z["rear"]), "tau_us": z["tau_us"]}


# ---------------------------------------------------------------------------------------------------------- edge job
def run_edge(case, emit=lambda *a, **k: None, run_dir=None):
    t0 = time.perf_counter()
    chk = edge_check(case)
    if not chk["ok"]:
        raise _check_error(chk)
    import picaflor
    e = edge_settings(case)
    t = table_settings(case.get("full_cell") or {})
    dcase = device_case(case)
    caught = []
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        utab, ukey, ustored = cached_unit_table(dcase, t, run_dir, emit)
        etab, ekey, estored = cached_edge_table(dcase, e, run_dir, emit)
        caught += [plain_warning(w) for w in wl]
        wlim = warning_limits(wl)
    dev = build_device(dcase)
    res = {"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "settings": e,
           "generation": generation_of(dev, e, numerics_of(dcase)), "width_cm": float(dev.fitted().width), "height_cm": float(dev.fitted().height),
           "table": {"v": etab.v.tolist(), "suns": etab.suns.tolist(), "i_e": etab.i_e.tolist(), "key": ekey, "stored": estored},
           "unit_table": {"key": ukey, "stored": ustored, "unconverged": unconverged(utab)}}
    if res["unit_table"]["unconverged"]:
        caught.append("%d point(s) of the unit-cell table did not converge." % res["unit_table"]["unconverged"])
    res["dimension"] = "3D" if dev.fitted().requires_3d() else "2D"
    if e["zone"]:
        res["zone"] = zone_drawing(e["zone"], float(dev.fitted().width))
    res["fit"], res["fit_window"] = edge_fits(etab, float(dev.fitted().vt))
    try:
        up = unit_point(utab, 1.0)
        ie = float(etab(up["vmp"], 1.0)[0])
        res["unit"] = {k: _f(v) for k, v in up.items()}
        res["ie_at_vmp"] = ie
        res["share"] = [{"side_cm": L, "percent": 100.0 * (-ie * up["vmp"] * 4 * L) / (up["pmp"] * L * L)}
                        for L in (1.0, 2.0, 4.0, 8.0, 12.0, 16.0, 21.0)]
        if up["voc"] > float(etab.v[-1]):
            caught.append("The unit cell's open-circuit voltage (%.3f V) lies above the highest voltage of the edge table (%.3f V): "
                          "the edge current above it is extrapolated." % (up["voc"], float(etab.v[-1])))
    except CaseError as ex:
        res["unit_error"] = str(ex)
    res["warnings"] = sorted(set(caught))
    res["warning_limits"] = {k: v for k, v in wlim.items() if k in res["warnings"]}
    res["seconds"] = time.perf_counter() - t0
    return res


# ---------------------------------------------------------------------------------------------------------- designs
def _fld(key, label, unit, default, help_, kind="num", options=None, labels=None, advanced=False, when=None):
    d = {"key": key, "label": label, "unit": unit, "default": default, "help": help_, "kind": kind, "advanced": advanced}
    if when:
        d["when"] = when                     # shown only when the other inputs have these values
    if options is not None:
        d["options"], d["labels"] = list(options), list(labels or options)
    return d


_OUTLINE = [
    _fld("lx", "Width along the fingers", "cm", 15.6, "Size of the cell along the fingers (x)."),
    _fld("ly", "Length along the busbars", "cm", 15.6, "Size of the full cell along the busbars (y)."),
    _fld("chamfer", "Corner chamfer", "mm", 0.0, "Leg of the cut at each corner of a pseudo-square wafer; 0 is a square corner."),
    _fld("format", "Format", "", "full", "A half cell is the full cell cut in two across the busbars; the cut face is an edge like the others.",
         "select", ("full", "half"), ("Full cell", "Half cell (cut across the busbars)")),
]
_FINGER = [
    _fld("finger_w0", "Finger width at the busbar", "µm", 40.0, "Width of the finger where it meets the busbar."),
    _fld("finger_w1", "Finger width midway between busbars", "µm", 40.0, "Width at the far end of the finger; a different value makes a tapered finger."),
    _fld("finger_h", "Finger height", "µm", 15.0, "Height of the finger metal."),
    _fld("finger_rho", "Finger metal resistivity", "µΩ·cm", 3.0, "Resistivity of the finger metal (printed silver is about 2 to 4 µΩ·cm)."),
    _fld("finger_c", "Finger shape factor", "", 1.0, "Cross-section area divided by width × height: 1 for a rectangle, about 0.6 for a printed finger."),
]
_DESIGN_TEXT_PITCH = ("The fingers run along x, one lattice row per finger. The finger pitch is twice the unit-cell width W of the Geometry tab "
                      "(the unit cell spans from the middle of a finger to the middle between two fingers); the unit-cell table holds the "
                      "contact, the finger shading and the lateral flow within one pitch.")

DESIGNS = [
    {"id": "h", "name": "H-pattern (fingers and busbars)", "group": "cell",
     "text": "Fingers along x and printed busbars along y, the busbars fed at their ends or at every row. " + _DESIGN_TEXT_PITCH,
     "fields": _OUTLINE + [
         _fld("n_busbars", "Busbars", "", 5, "Number of busbars, evenly spaced across the width.", "int"),
         _fld("busbar_w", "Busbar width", "mm", 0.7, "Width of a busbar; it also shades the cell below it."),
         _fld("busbar_h", "Busbar height", "µm", 15.0, "Height of the busbar metal."),
         _fld("busbar_rho", "Busbar metal resistivity", "µΩ·cm", 3.0, "Resistivity of the busbar metal."),
         _fld("busbar_c", "Busbar shape factor", "", 1.0, "Cross-section area divided by width × height."),
         _fld("feed", "Busbars connected", "", "all", "Where the busbars meet the external circuit.", "select",
              ("both", "start", "all"), ("At both ends", "At one end (y = 0)", "Along their whole length (ribbon soldered on)")),
     ] + _FINGER + [
         _fld("rear", "Rear metal", "", "sheet", "Full rear metal at 0 V, or a rear grid of fingers and busbars (bifacial).", "select",
              ("sheet", "grid"), ("Full metal sheet", "Fingers and busbars")),
         _fld("rear_r_finger", "Rear finger resistance", "Ω/cm", 0.5, "Resistance per length of the rear fingers of one lattice row.", when={"rear": "grid"}),
         _fld("rear_r_busbar", "Rear busbar resistance", "Ω/cm", 0.02, "Resistance per length of a rear busbar (at the front busbars' positions).", when={"rear": "grid"}),
         _fld("cols_per_gap", "Columns between busbars", "", 0, "Lattice columns between two neighbouring busbars; 0 chooses them so that the patches are about square.", "int", advanced=True),
     ]},
    {"id": "wire", "name": "Multi-wire (busbarless)", "group": "cell",
     "text": "Fingers along x crossed by round wires along y instead of busbars; the wires sit on the fingers and are fed at one or both ends. "
             + _DESIGN_TEXT_PITCH,
     "fields": _OUTLINE + [
         _fld("n_wires", "Wires", "", 12, "Number of wires, evenly spaced across the width.", "int"),
         _fld("wire_d", "Wire diameter", "µm", 200.0, "Diameter of a round wire."),
         _fld("wire_rho", "Wire resistivity", "µΩ·cm", 1.72, "Resistivity of the wire (copper 1.72 µΩ·cm)."),
         _fld("wire_gamma", "Optical width factor", "", 0.4, "Shaded width of a wire divided by its diameter (light reflected from the round wire onto the cell is not lost)."),
         _fld("feed", "Wires connected", "", "both", "Where the wires meet the external circuit.", "select", ("both", "start"), ("At both ends", "At one end (y = 0)")),
     ] + _FINGER[:1] + [dict(_FINGER[1], label="Finger width midway between wires", help="Width midway between two wires; a different value makes a tapered finger.")] + _FINGER[2:] + [
         _fld("cols_per_gap", "Columns between wires", "", 0, "Lattice columns between two neighbouring wires (odd); 0 chooses them so that the patches are about square.", "int", advanced=True),
     ]},
    {"id": "ibc", "name": "Interdigitated back contact", "group": "cell",
     "text": "Rear p and n fingers along x in alternating lattice rows, the p busbar on the left edge and the n busbar on the right edge, each fed at y = 0. "
             "A patch joins neighbouring p and n fingers; the unit-cell table (an IBC unit cell) holds the transport between them. "
             "One pair of rows per pitch of twice the unit-cell width.",
     "fields": [_OUTLINE[0], _OUTLINE[1], _OUTLINE[2]] + [
         _fld("r_finger_p", "p finger resistance", "Ω/cm", 0.5, "Resistance per length of one p finger."),
         _fld("r_finger_n", "n finger resistance", "Ω/cm", 0.5, "Resistance per length of one n finger."),
         _fld("r_bus_p", "p busbar resistance", "Ω/cm", 0.02, "Resistance per length of the p busbar."),
         _fld("r_bus_n", "n busbar resistance", "Ω/cm", 0.02, "Resistance per length of the n busbar."),
         _fld("nx", "Lattice columns", "", 0, "Columns along the fingers; 0 chooses them so that the patches are about square.", "int", advanced=True),
     ]},
    {"id": "tco_finger", "name": "Conducting sheet with one finger", "group": "tco",
     "text": "One finger on a conducting sheet (a TCO or a diffused layer) and the sheet on either side of it up to the middle of the gap, "
             "the finger fed at its far end. The sheet and the contact between it and the finger come from the design; the unit cell stands "
             "for the absorber under the sheet. Only the opening generates (the finger is dark).",
     "fields": [
         _fld("r_sheet", "Sheet resistance", "Ω/sq", 50.0, "Sheet resistance of the conducting layer."),
         _fld("pitch", "Finger pitch", "mm", 1.5, "Distance between neighbouring fingers."),
         _fld("f", "Finger width", "µm", 30.0, "Width of the finger."),
         _fld("length", "Finger length", "cm", 1.0, "Length of the finger, from its free end to the end where it is fed."),
         _fld("rho_c", "Contact resistivity", "mΩ·cm²", 1.0, "Contact resistivity between the finger metal and the sheet."),
         _fld("rho_m", "Finger metal resistivity", "µΩ·cm", 3.0, "Resistivity of the finger metal."),
         _fld("c", "Finger shape factor", "", 1.0, "Cross-section area divided by width × height."),
         _fld("t", "Finger height", "µm", 10.0, "Height of the finger metal."),
         _fld("m", "Rows per half gap", "", 8, "Lattice rows between the finger and the middle of the gap.", "int", advanced=True),
         _fld("nx", "Lattice columns", "", 40, "Columns along the finger.", "int", advanced=True),
     ]},
    {"id": "tco_strip", "name": "Conducting strip contacted at its edges", "group": "tco",
     "text": "A strip of a conducting sheet, contacted along one or both long edges by a metal pad (dark), with no fingers. The sheet and the contact "
             "come from the design; the unit cell stands for the absorber under the sheet. One lattice row of the strip's length is modelled.",
     "fields": [
         _fld("r_sheet", "Sheet resistance", "Ω/sq", 50.0, "Sheet resistance of the conducting layer."),
         _fld("a", "Strip width", "cm", 0.5, "Width of the strip between the contacted edges."),
         _fld("fc", "Pad width", "cm", 0.05, "Width of the metal pad along a contacted edge."),
         _fld("rho_c", "Contact resistivity", "mΩ·cm²", 1.0, "Contact resistivity between the pad and the sheet."),
         _fld("edges", "Contacted edges", "", 1, "One or both long edges carry a pad.", "select", (1, 2), ("One", "Two")),
         _fld("n", "Lattice columns across the strip", "", 40, "Columns across the strip.", "int", advanced=True),
     ]},
    {"id": "tco_opening", "name": "Conducting sheet collected on all four sides", "group": "tco",
     "text": "A rectangular opening of a conducting sheet held at the terminal on all four sides, as inside a metal frame or a square mesh. "
             "The sheet comes from the design; the unit cell stands for the absorber under it.",
     "fields": [
         _fld("r_sheet", "Sheet resistance", "Ω/sq", 50.0, "Sheet resistance of the conducting layer."),
         _fld("a", "Opening width", "cm", 0.3, "Width of the opening."),
         _fld("b", "Opening length", "cm", 0.3, "Length of the opening."),
         _fld("n", "Lattice columns", "", 32, "Columns across the width; the rows follow from the shape.", "int", advanced=True),
     ]},
    {"id": "bus_unit", "name": "One collecting line", "group": "tco",
     "text": "A single line (a busbar or a wire) of given resistance per length, fed at one end, collecting the current of a strip of the cell on either side of it.",
     "fields": [
         _fld("r_lin", "Line resistance", "Ω/cm", 0.02, "Resistance per length of the line."),
         _fld("strip", "Strip width", "cm", 1.56, "Width of the strip of cell the line collects from."),
         _fld("length", "Line length", "cm", 7.8, "Length of the line from its free end to the fed end."),
         _fld("n", "Lattice rows", "", 40, "Rows along the line.", "int", advanced=True),
     ]},
]
DESIGN_IDS = [d["id"] for d in DESIGNS]


def design_defaults(did):
    d = next((x for x in DESIGNS if x["id"] == did), None)
    if d is None:
        raise CaseError("Unknown design.")
    return {f["key"]: f["default"] for f in d["fields"]}


def _params(did, raw):
    d = next((x for x in DESIGNS if x["id"] == did), None)
    if d is None:
        raise CaseError("Unknown design.")
    p = {}
    raw = raw or {}
    for f in d["fields"]:
        v = raw.get(f["key"], f["default"])
        if f["kind"] == "select":
            if v not in f["options"]:
                raise CaseError(f"{f['label']}: choose one of the listed options.")
            p[f["key"]] = v
        elif f["kind"] == "int":
            p[f["key"]] = _num(v, f["label"], lo=0, hi=100000, integer=True)
        else:
            p[f["key"]] = _num(v, f["label"])
    return p


def _outline(p):
    from picaflor import fullcell as F
    lx, ly, ch = p["lx"], p["ly"], p["chamfer"] / 10
    if lx <= 0 or ly <= 0:
        raise CaseError("The cell size must be above 0.")
    if ch < 0 or 2 * ch >= min(lx, ly):
        raise CaseError("The corner chamfer must be below half the cell size.")
    half = p.get("format") == "half"
    if not half:
        return F.Outline(lx, ly, ch), ly
    h = ly / 2
    if ch <= 0:
        return F.Outline(lx, h), h
    if ch >= h:
        raise CaseError("The corner chamfer must be below the length of the half cell.")
    return F.Outline(lx, h, 0.0, [[ch, 0.0], [lx - ch, 0.0], [lx, ch], [lx, h], [0.0, h], [0.0, ch]]), h


def _rows(ly, pitch):
    n = int(round(ly / pitch))
    if n < 1:
        raise CaseError("The cell is shorter than one finger pitch.")
    return n


def _r_line(rho_uohm, c, w_um, h_um):
    return (rho_uohm / 1e6) / (c * (h_um / 1e4) * (w_um / 1e4))


def _fingers(case, p, xs_feeds, nf, ly, lx):
    """Fingers along x, one per row, between the collecting lines at ``xs_feeds`` (cm). Untapered: one line across the cell
    (as ``from_fullcell``, resistance per length); tapered: from the middle of each gap to each line, with short joints
    at the middles."""
    from picaflor import fullcell as F
    w0, w1, h, rho, c = p["finger_w0"], p["finger_w1"], p["finger_h"], p["finger_rho"], p["finger_c"]
    if min(w0, w1, h, c) <= 0 or rho < 0:
        raise CaseError("The finger width, height and shape factor must be above 0.")
    pitch = ly / nf
    if w0 == w1:
        r = _r_line(rho, c, w0, h)
        for j in range(nf):
            y = (j + 0.5) * pitch
            case.lines.append(F.Line("finger", 0.0, y, lx, y, r_lin=r, contact="table", shade_width=0.0))
        return
    xs = sorted(xs_feeds)
    mids = [0.0] + [0.5 * (a + b) for a, b in zip(xs, xs[1:])] + [lx]
    cm_w0, cm_w1, cm_h, rho_cm = w0 / 1e4, w1 / 1e4, h / 1e4, rho / 1e6
    for j in range(nf):
        y = (j + 0.5) * pitch
        for k, xb in enumerate(xs):
            lo, hi = mids[k], mids[k + 1]
            if xb > lo:       # from the middle of the gap (narrow) to the line (wide)
                case.lines.append(F.Line("finger", lo, y, xb, y, w0=cm_w1, w1=cm_w0, height=cm_h, rho=rho_cm, c=c, contact="table", shade_width=0.0))
            if hi > xb:
                case.lines.append(F.Line("finger", xb, y, hi, y, w0=cm_w0, w1=cm_w1, height=cm_h, rho=rho_cm, c=c, contact="table", shade_width=0.0))
    return "tapered"


def _joints(case, p, xs, nf, ly, xe):
    """Joints of tapered fingers at the middles between lines: a short finger of the narrow width across the two cells there."""
    from picaflor import fullcell as F
    xs = sorted(xs)
    pitch = ly / nf
    xc = 0.5 * (np.asarray(xe[1:]) + np.asarray(xe[:-1]))
    for a, b in zip(xs, xs[1:]):
        m = 0.5 * (a + b)
        i = int(np.searchsorted(xc, m))       # first centre right of the middle
        if i <= 0 or i >= len(xc):
            continue
        for j in range(nf):
            y = (j + 0.5) * pitch
            case.lines.append(F.Line("finger", float(xc[i - 1]), y, float(xc[i]), y, w0=p["finger_w1"] / 1e4, height=p["finger_h"] / 1e4,
                                     rho=p["finger_rho"] / 1e6, c=p["finger_c"], contact="table", shade_width=0.0))


def _square_cols(gap, pitch, odd=False):
    m = max(1, int(round(gap / pitch)))
    if odd and m % 2 == 0:
        m += 1
    return m


def build_design(did, raw, width_cm):
    """The FullCellCase (engine description) of a design. ``width_cm``: the unit-cell width W (the finger pitch is 2W)."""
    from picaflor import fullcell as F
    p = _params(did, raw)
    pitch = 2.0 * width_cm
    if did == "h":
        o, ly = _outline(p)
        lx = p["lx"]
        nb = p["n_busbars"]
        if nb < 1:
            raise CaseError("The H-pattern needs at least one busbar.")
        nf = _rows(ly, pitch)
        m = p["cols_per_gap"] or _square_cols(lx / nb / 2, pitch)
        nx = 2 * nb * m
        xs = [(k + 0.5) * lx / nb for k in range(nb)]
        case = F.FullCellCase(o, nx, nf, name="H-pattern")
        tap = _fingers(case, p, xs, nf, ly, lx)
        if min(p["busbar_w"], p["busbar_h"], p["busbar_c"]) <= 0:
            raise CaseError("The busbar width, height and shape factor must be above 0.")
        rb = _r_line(p["busbar_rho"], p["busbar_c"], p["busbar_w"] * 1000, p["busbar_h"])
        for xb in xs:
            # a busbar on a column boundary: the engine shades half its width on each neighbouring column
            case.lines.append(F.Line("busbar", xb, 0.0, xb, ly, r_lin=rb, contact="none", on_boundary=True, feed=p["feed"],
                                     shade_width=p["busbar_w"] / 10))
        xe = np.linspace(0, lx, nx + 1)
        if tap:
            _joints(case, p, xs, nf, ly, xe)
        if p["rear"] == "grid":
            for j in range(nf):
                y = (j + 0.5) * (ly / nf)
                case.lines.append(F.Line("rear finger", 0.0, y, lx, y, r_lin=p["rear_r_finger"], contact="table", grid="rear", shade_width=0.0))
            for xb in xs:
                case.lines.append(F.Line("rear busbar", xb, 0.0, xb, ly, r_lin=p["rear_r_busbar"], contact="none", on_boundary=True,
                                         grid="rear", feed=p["feed"], shade_width=0.0))
        return case
    if did == "wire":
        o, ly = _outline(p)
        lx = p["lx"]
        nw = p["n_wires"]
        if nw < 1:
            raise CaseError("The design needs at least one wire.")
        if p["wire_d"] <= 0:
            raise CaseError("The wire diameter must be above 0.")
        nf = _rows(ly, pitch)
        m = p["cols_per_gap"] or _square_cols(lx / nw, pitch, odd=True)
        if m % 2 == 0:
            raise CaseError("The number of columns between wires must be odd, so that each wire runs through the middle of a column.")
        nx = nw * m
        xs = [(k + 0.5) * lx / nw for k in range(nw)]
        case = F.FullCellCase(o, nx, nf, name="multi-wire")
        tap = _fingers(case, p, xs, nf, ly, lx)
        d = p["wire_d"] / 1e4
        for xw in xs:
            case.lines.append(F.Line("wire", xw, 0.0, xw, ly, area=math.pi * d * d / 4, rho=p["wire_rho"] / 1e6, w0=d,
                                     contact="none", feed=p["feed"], shade_width=p["wire_gamma"] * d))
        if tap:
            _joints(case, p, xs, nf, ly, np.linspace(0, lx, nx + 1))
        return case
    if did == "ibc":
        o, ly = _outline(dict(p, format="full"))
        lx = p["lx"]
        n_pairs = _rows(ly, pitch)
        nx = p["nx"] or max(2, int(round(lx / pitch)))
        case = F.ibc_case(lx, ly, n_pairs, nx, p["r_finger_p"], p["r_finger_n"], p["r_bus_p"], p["r_bus_n"])
        case.outline = o
        return case
    if did == "tco_finger":
        if p["f"] / 1e4 >= p["pitch"] / 10:
            raise CaseError("The finger must be narrower than the pitch.")
        return F.finger_unit(p["r_sheet"], p["pitch"] / 10, p["f"] / 1e4, p["length"], p["rho_c"] / 1e3, p["rho_m"] / 1e6,
                             p["c"], p["t"] / 1e4, max(2, p["m"]), max(2, p["nx"]))
    if did == "tco_strip":
        return F.edge_strip(p["r_sheet"], p["a"], p["fc"], p["rho_c"] / 1e3, int(p["edges"]), max(2, p["n"]))
    if did == "tco_opening":
        return F.opening_rect(p["r_sheet"], p["a"], p["b"], max(2, p["n"]))
    if did == "bus_unit":
        return F.bus_unit(p["r_lin"], p["strip"], p["length"], max(2, p["n"]))
    raise CaseError("Unknown design.")


def design_request(body):
    """The geometry of a design for the page: ``{"design", "params", "case"}`` → the FullCellCase as a dict and its summary."""
    case = body.get("case") or {}
    w = unit_width_cm(case)
    fc = build_design(body.get("design"), body.get("params"), w)
    g = without_cuts(fc.to_dict())[0]
    return {"geometry": g, "summary": geometry_summary(g), "pitch_cm": 2 * w}


def unit_width_cm(case):
    try:
        return float(build_device(device_case(case)).fitted().width)
    except CaseError:
        w = (case.get("device") or {}).get("width_mm")
        if isinstance(w, (int, float)) and w > 0:
            return w * 0.1
        raise


# ---------------------------------------------------------------------------------------------------------- geometry
def without_cuts(g):
    """``(geometry without a ``cuts`` entry, number of cuts it had)``. A half or segmented cell is a smaller outline, so the
    geometry has no cuts; a case saved before that had them in its geometry, and they are left out when it is opened."""
    if not isinstance(g, dict) or "cuts" not in g:
        return g, 0
    n = len(g["cuts"]) if isinstance(g["cuts"], list) else 0
    return {k: v for k, v in g.items() if k != "cuts"}, n


def fullcell_case_of(g):
    """A FullCellCase from the page's dict, checked."""
    from picaflor import fullcell as F
    if not isinstance(g, dict):
        raise CaseError("The cell geometry is missing. Choose a design.")
    g = without_cuts(g)[0]
    try:
        fc = F.FullCellCase.from_dict(copy.deepcopy(g))
    except (TypeError, KeyError, ValueError) as e:
        raise CaseError(f"The cell geometry is not valid: {e}")
    if not (fc.outline.lx > 0 and fc.outline.ly > 0):
        raise CaseError("The cell size must be above 0.")
    for k in ("nx", "ny"):
        if not isinstance(getattr(fc, k), int) or getattr(fc, k) < 1:
            raise CaseError("The lattice needs at least one row and one column.")
    if fc.nx * fc.ny > MAX_PATCHES:
        raise CaseError("The lattice has %d patches; the largest is %d. Use fewer columns." % (fc.nx * fc.ny, MAX_PATCHES))
    for ln in fc.lines:
        if ln.contact not in ("table", "tlm", "rho_c", "none"):
            raise CaseError(f"Line '{ln.family}': the contact must be table, tlm, rho_c or none.")
        if ln.grid not in ("front", "rear", "rear_p", "rear_n"):
            raise CaseError(f"Line '{ln.family}': the grid must be front, rear, rear_p or rear_n.")
        if ln.feed not in ("none", "start", "end", "both", "all"):
            raise CaseError(f"Line '{ln.family}': the feed must be none, start, end, both or all.")
        if abs(ln.x1 - ln.x0) > 1e-12 and abs(ln.y1 - ln.y0) > 1e-12:
            raise CaseError(f"Line '{ln.family}': lines run along x or along y.")
    if fc.edge.kind not in ("none", "diode", "table") or fc.edge.sides not in SIDES:
        raise CaseError("The edge law is not valid.")
    return fc


def geometry_summary(g):
    fc = fullcell_case_of(g)
    fam = {}
    for ln in fc.lines:
        fam[ln.family] = fam.get(ln.family, 0) + 1
    return {"nx": fc.nx, "ny": fc.ny, "lx": fc.outline.lx, "ly": fc.outline.ly, "lines": fam, "sheets": len(fc.sheets),
            "pads": len(fc.pads), "perimeter_cm": fc.outline.perimeter(), "ibc": bool(fc.ibc)}


def fullcell_settings(case: dict) -> dict:
    raw = dict(FULLCELL_DEFAULTS)
    raw.update(case.get("full_cell") or {})
    s = {}
    if raw["edge_law"] not in EDGE_LAWS:
        raise CaseError("The edge law must be none, the diode law or the edge table.")
    s["edge_law"] = raw["edge_law"]
    s["edge_j0"] = _num(raw["edge_j0"], "Edge saturation current", lo=0)
    s["edge_n"] = _num(raw["edge_n"], "Edge ideality factor", lo=0.5, hi=10)
    if raw["edge_sides"] not in SIDES:
        raise CaseError("The edge sides must be all, x or y.")
    s["edge_sides"] = raw["edge_sides"]
    s["illumination"] = _num(raw["illumination"], "Illumination of the cell", lo=0, hi=10)
    s["feature_losses"] = bool(raw.get("feature_losses"))
    s["table"] = table_settings(raw)
    sizes = raw.get("sizes") or []
    if not isinstance(sizes, list) or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and 0 < x <= 50 for x in sizes) or len(sizes) > 12:
        raise CaseError("The sizes of the study: up to 12 side lengths between 0 and 50 cm.")
    s["sizes"] = [float(x) for x in sizes]
    s["design"] = raw.get("design")
    s["params"] = raw.get("params")
    s["edited"] = bool(raw.get("edited"))
    s["geometry"] = without_cuts(raw.get("geometry"))[0]
    # the metal lines at the temperature of the solve (Gate G46): only when the case is solved at another temperature
    tcr = raw.get("metal_tcr", "Ag")
    if tcr not in METAL_TCR:
        raise CaseError("The metal of the lines must be silver, copper, aluminium, a typed coefficient, or none.")
    s["thermal"] = None
    t = cases.temperature_of(case)
    if t and t["on"]:
        value = 0.0 if tcr == "none" else (_num(raw.get("metal_tcr_value", 0.0), "Temperature coefficient of the metal", lo=0, hi=0.02) if tcr == "custom" else tcr)
        s["thermal"] = {"t_c": float(t["t_c"]), "ref_c": float(_num((case.get("device") or {}).get("temperature_c"), "Temperature", lo=-100, hi=300)), "tcr": value}
    return s


#: the choices of the metal lines' temperature coefficient of resistance (the three metals are the engine's ``tmodels.TCR``)
METAL_TCR = ("Ag", "Cu", "Al", "custom", "none")


def metal_spec() -> dict:
    from picaflor import tmodels
    names = {"Ag": "Silver", "Cu": "Copper", "Al": "Aluminium"}
    return {"options": list(METAL_TCR), "names": [("%s (%.4g per K)" % (names[k], tmodels.TCR[k])) if k in tmodels.TCR else
                                                 ("A typed coefficient" if k == "custom" else "None (resistances as typed)") for k in METAL_TCR],
            "values": dict(tmodels.TCR)}


def network_case(s, edge_table=None):
    """The FullCellCase of the settings with the edge law and the illumination of the tab applied."""
    from picaflor import fullcell as F
    fc = fullcell_case_of(s["geometry"])
    if s["edge_law"] == "none":
        fc.edge = F.EdgeLaw("none", sides=s["edge_sides"])
    elif s["edge_law"] == "diode":
        fc.edge = F.EdgeLaw("diode", s["edge_j0"], s["edge_n"], s["edge_sides"])
    else:
        fc.edge = F.EdgeLaw("table", sides=s["edge_sides"])
    if s["illumination"] != 1.0:
        il = np.asarray(fc.maps.illumination, float) * s["illumination"]
        fc.maps.illumination = il.tolist() if il.ndim else float(il)
    th = s.get("thermal")
    if th:                                        # the lines' resistances at the temperature of the solve (the engine's function)
        from picaflor import tmodels
        fc = tmodels.fullcell_case_at_temperature(fc, th["t_c"], reference_c=th["ref_c"], tcr=th["tcr"])
    return fc


def _solve(fc, table, etable, p_in, curve=True):
    from picaflor import fullcell as F
    sv = F.build(fc, table, etable)
    iv = sv.light_iv(p_in)
    out = {"iv": {k: _f(v) for k, v in iv.items()}}
    if curve:
        vs = list(np.linspace(0.0, iv["Voc"], 25))
        x0, cur = None, []
        for v in vs:
            _, i, x0 = sv.solve(v, x0)
            cur.append(i)
        out["curve"] = {"v": [float(v) for v in vs], "i": [float(i) for i in cur]}
    sv.solve(iv["Vmp"])
    lo = sv.losses()
    out["losses"] = {"terminal": lo["terminal"], "cells": lo["cells"], "edge": lo["edge"], "links": dict(lo["links"]),
                     "links_total": lo["links_total"], "closure": lo["closure"]}
    return sv, out


def run_fullcell(case, emit=lambda *a, **k: None, run_dir=None):
    t0 = time.perf_counter()
    import picaflor
    from picaflor.simulate import Simulation
    s = fullcell_settings(case)
    fc0 = fullcell_case_of(s["geometry"])
    original = s["edge_law"] == "table"
    if original:
        _raise_refusal(case)
    dcase = device_case(case)
    caught = []
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        table, ukey, ustored = cached_unit_table(dcase, s["table"], run_dir, emit)
        etable, ekey, estored = (None, None, None)
        if original:
            etable, ekey, estored = cached_edge_table(dcase, edge_settings(case), run_dir, emit)
        unit_point(table, min(max(s["illumination"], 1e-6), float(table.suns[-1])))     # refuses a table that ends below Voc
        dev = build_device(dcase)
        p_sun = float(Simulation(dev, numerics=numerics_of(dcase)).illumination_power)
        p_in = p_sun * s["illumination"]
        if p_in <= 0:
            raise CaseError("The cell is not illuminated (no light in the Optics tab or an illumination of 0): there is no light I–V.")
        name = "Whole cell (%d × %d patches)" % (fc0.ny, fc0.nx)
        emit("step", name=name, state="running")
        t1 = time.perf_counter()
        fc = network_case(s)
        try:
            sv, out = _solve(fc, table, etable, p_in)
        except RuntimeError as e:
            raise CaseError("The whole-cell network did not solve: %s. Check that every line has a path to a terminal (a feed or a pad)." % e)
        g = sv.g
        geom = g.geom
        m = sv.map("voltage")
        out["map"] = {"x": geom["xe"].tolist(), "y": geom["ye"].tolist(),
                      "values": [[(None if not np.isfinite(v) else float(v)) for v in row] for row in m],
                      "voltage": out["iv"]["Vmp"]}
        area = float(np.sum(sv.size[~sv.is_edge]))
        out["area_cm2"] = area
        out["jsc_ma"] = 1e3 * out["iv"]["Isc"] / area if area else None
        out["lattice"] = {"nx": int(len(geom["xc"])), "ny": int(len(geom["yc"])), "nodes": int(g.n), "unknowns": int(sv.m),
                          "patches": int(np.sum(~sv.is_edge)), "edge_elements": int(np.sum(sv.is_edge)),
                          "edge_length_cm": float(np.sum(geom["edge_len"])) if s["edge_law"] != "none" else 0.0}
        out["p_in"] = p_in
        if s["edge_law"] != "none":
            fc_ne = network_case(dict(s, edge_law="none"))
            _, ne = _solve(fc_ne, table, None, p_in, curve=False)
            out["no_edge"] = ne["iv"]
            out["edge_loss"] = {"pmax_w": ne["iv"]["Pmax"] - out["iv"]["Pmax"],
                                "percent": 100.0 * (ne["iv"]["Pmax"] - out["iv"]["Pmax"]) / ne["iv"]["Pmax"]}
        emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
        if s["feature_losses"]:
            from picaflor.fullcell_workflow import feature_losses
            name = "Shading, contact and edge losses (three more runs)"
            emit("step", name=name, state="running")
            t1 = time.perf_counter()
            fl = feature_losses(fc, table, etable, p_in)
            out["feature_losses"] = {"pmax": fl["pmax"], "shading": fl["shading"], "contact": fl["contact"], "edge": fl["edge"],
                                     "pmax_without": dict(fl["pmax_without"])}
            emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
        if s["sizes"]:
            if s["edited"] or s["design"] not in ("h", "wire", "ibc"):
                caught.append("The size study needs one of the whole-cell designs (H-pattern, multi-wire, interdigitated) as chosen, not edited by hand; it was not made.")
            else:
                name = "Size study (%d sizes)" % len(s["sizes"])
                emit("step", name=name, state="running")
                t1 = time.perf_counter()
                w = float(dev.fitted().width)
                rows = []
                for L in s["sizes"]:
                    prm = dict(s["params"] or {}, lx=L, ly=L)
                    gg = without_cuts(build_design(s["design"], prm, w).to_dict())[0]
                    s2 = dict(s, geometry=gg)
                    _, r = _solve(network_case(s2), table, etable, p_in, curve=False)
                    row = {"side_cm": L, **{k: r["iv"][k] for k in ("Isc", "Voc", "FF", "Pmax", "Eff")}}
                    if s["edge_law"] != "none":
                        _, r0 = _solve(network_case(dict(s2, edge_law="none")), table, None, p_in, curve=False)
                        row["edge_loss_percent"] = 100.0 * (r0["iv"]["Pmax"] - r["iv"]["Pmax"]) / r0["iv"]["Pmax"]
                    rows.append(row)
                out["size_study"] = rows
                emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
        caught += [plain_warning(w_) for w_ in wl]
        wlim = warning_limits(wl)
    n_bad = unconverged(table)
    if n_bad:
        caught.append("%d point%s of the unit-cell table did not converge." % (n_bad, "" if n_bad == 1 else "s"))
    try:
        up = unit_point(table, min(1.0, float(table.suns[-1])))
        if out["iv"]["Voc"] and out["iv"]["Voc"] > float(table.v[-1]) - 1e-9:
            caught.append("The cell's open-circuit voltage lies at the top of the unit-cell table; raise its highest voltage.")
        out["unit"] = {k: _f(v) for k, v in up.items()}
    except CaseError as e:
        caught.append(str(e))
    out.update({"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "physics": "case",
                "tables": {"unit": {"key": ukey, "stored": ustored, **s["table"]},
                           "edge": None if etable is None else {"key": ekey, "stored": estored}},
                "warnings": sorted(set(caught)), "seconds": time.perf_counter() - t0})
    out["warning_limits"] = {k: v for k, v in wlim.items() if k in out["warnings"]}
    return out


# ---------------------------------------------------------------------------------------------------------- spec, keys
def spec():
    return {"designs": DESIGNS, "edge_defaults": EDGE_DEFAULTS, "fullcell_defaults": {k: v for k, v in FULLCELL_DEFAULTS.items()}, "metal_tcr": metal_spec(),
            "table_defaults": TABLE_DEFAULTS, "zone_default": ZONE_DEFAULT, "zone_column_default": ZONE_COLUMN_DEFAULT}


def open_notes(case: dict) -> list:
    """Notes for a case when it is opened: geometry entries that were left out, results that the engine now computes
    differently. Each a plain sentence."""
    notes = []
    fc = case.get("full_cell") or {}
    g = fc.get("geometry")
    _, n = without_cuts(g)
    if n:
        notes.append(("This case had %d cut%s in its cell geometry. Cuts are no longer part of the geometry and were left out. A half or a "
                      "segmented cell is made by giving the cell the smaller size.") % (n, "" if n == 1 else "s"))
    o = (g or {}).get("outline") if isinstance(g, dict) else None
    if isinstance(o, dict) and ((o.get("chamfer") or 0) > 0 or o.get("polygon")) and fc.get("edge_law", "none") != "none" \
            and fc.get("edge_sides") in ("x", "y"):
        notes.append("This case has a chamfered or polygon outline with the edge on the x or the y sides only. Such an outline now gets "
                     "its own share of the perimeter, where earlier runs counted the whole perimeter, so its results differ from runs "
                     "stored with it.")
    cn = cut_note(case)
    if cn:
        notes.append(cn)
    try:
        if (case.get("full_cell") or {}).get("edge_law") == "table" and cases.fca_of(case) is not None:
            notes.append((FCA_EDGE_OPTICS if (case.get("edge_cell") or {}).get("gen_source") == "optics" else FCA_EDGE_NOTE)
                         + " The unit-cell table includes it.")
    except CaseError:
        pass
    return notes


def job_key(kind, case):
    import picaflor
    if kind == "edge":
        e = edge_settings(case)
        t = table_settings(case.get("full_cell") or {})
        return fingerprint({"d": device_case(case), "e": e, "t": t, "v": picaflor.__version__, "f": RESULT_FORMAT}) + "-edge"
    s = fullcell_settings(case)
    orig = s["edge_law"] == "table"
    keep = {k: s[k] for k in ("edge_law", "edge_j0", "edge_n", "edge_sides", "illumination", "table", "sizes", "geometry")}
    if s["feature_losses"]:
        keep["feature_losses"] = True
    if s.get("thermal"):
        keep["thermal"] = s["thermal"]
    if s["sizes"]:
        keep.update(design=s["design"], params=s["params"], edited=s["edited"])
    extra = edge_settings(case) if orig else None
    return fingerprint({"d": device_case(case), "s": keep, "e": extra, "v": picaflor.__version__, "f": RESULT_FORMAT}) + "-cell"


def prepare(kind, case):
    """Check the input of an edge or full-cell job and return its payload (the key is ``job_key``)."""
    if kind == "edge":
        chk = edge_check(case)
        if not chk["ok"]:
            raise _check_error(chk)
        edge_settings(case)
        table_settings(case.get("full_cell") or {})
    else:
        s = fullcell_settings(case)
        fullcell_case_of(s["geometry"])
        build_device(device_case(case))
        if s["edge_law"] == "table":
            edge_settings(case)
            _raise_refusal(case)
    return {"case": case}


# ---------------------------------------------------------------------------------------------------------- scripts
def _edge_lines(e, a, b3d=False):
    a("from picaflor import edge as E")
    a("Q = 1.6021773e-19")
    a("edge_suns = %r" % e["suns"])
    if e.get("gen_source") == "optics":
        a("from picaflor.simulate import Simulation")
        a("# the generation of the case's own optics (free-carrier absorption included), per sun, spread evenly through the wafer")
        a("gen = Simulation(dev, numerics=numerics).g_tot / dev.illumination.front_suns / dev.fitted().height    # cm-3 s-1 at 1 sun")
    else:
        a("gen = (%r / 1e3) / (Q * dev.fitted().height)    # uniform generation of %r mA/cm2, cm-3 s-1 at 1 sun" % (e["jsc_ma"], e["jsc_ma"]))
    w = wall_of(e)
    a("wall = E.Wall(kind=%r, s=%r, j01=%r, j02=%r, damage_width=%r, damage_tau=%r, flip=%r)"
      % (w.kind, w.s, w.j01, w.j02, w.damage_width, w.damage_tau, w.flip))
    def zone_line():
        z = e["zone"]
        if z:
            col = lambda c: "E.ZoneColumn(%r, %r, %r, %r, %r, %r, %r, %r)" % (c["width"], c["unit"], c["contact"], c["sheet"], c["j01"], c["j02"], c["gsh"], c["transmission"])
            a("# the edge zone, from the wall inwards: width, unit, contact (mOhm cm2), sheet (Ohm/sq), J01 (fA/cm2), J02 (nA/cm2), Gsh (mS/cm2), transmission")
            a("zone = E.EdgeZone([%s], [%s], %r)" % (", ".join(col(c) for c in z["front"]), ", ".join(col(c) for c in z["rear"]),
                                                     None if z["tau_us"] is None else z["tau_us"] / 1e6))
        else:
            a("zone = None")
    if b3d:
        a("# a 3D unit cell: the strip of 3D unit cells next to the wall; its voltage nodes are its own, 0.025 V apart")
        zone_line()
        a("edge_table = E.edge_table_from_device(dev, wall, [0.0, %r], edge_suns, n_periods=%d, level=%d, gen=gen, edge_along=%r, zone=zone)"
          % (e["vmax"], e["periods"], e["level_3d"], "y" if e["orientation"] == "parallel" else "x"))
        return
    a("edge_voltages = %r" % edge_voltages(e))
    if e["orientation"] == "parallel":
        zone_line()
        a("edge_table = E.edge_table_from_device(dev, wall, edge_voltages, edge_suns, n_periods=%d, level=%d, gen=gen, zone=zone)" % (e["periods"], e["level"]))
    else:
        a("# the edge across the fingers: the same cells on the area-averaged surfaces (an approximation)")
        a("ed = E.EdgeDevice.from_pc3d(dev, gen=gen).perpendicular()")
        a("cw = E.EdgeCell(ed, wall, %d, %d)" % (e["periods"], e["level"]))
        a("cm = E.EdgeCell(ed, E.Wall(kind='mirror', flip=wall.flip), %d, %d)" % (e["periods"], e["level"]))
        a("rows = []")
        a("for s in edge_suns:")
        a("    xw = xm = None")
        a("    row = []")
        a("    for v in edge_voltages:")
        a("        sw = cw.solve(v, s, xw); sm = cm.solve(v, s, xm)")
        a("        xw, xm = sw['x'], sm['x']")
        a("        row.append(sw['i_balance'] - sm['i_balance'])")
        a("    rows.append(row)")
        a("edge_table = E.EdgeTable(edge_voltages, edge_suns, np.array(rows))")


def _table_lines(t, a):
    a("from picaflor.network import UnitCellTable")
    a("table = UnitCellTable.from_simulation(Simulation(dev, numerics=numerics), %r, %r)" % (table_voltages(t), t["suns"]))


def export_edge_script(case: dict) -> str:
    chk = edge_check(case)
    if not chk["ok"]:
        raise _check_error(chk)
    e = edge_settings(case)
    t = table_settings(case.get("full_cell") or {})
    dcase = device_case(case)
    b3d = build_device(dcase).fitted().requires_3d()
    dcase["name"] = case.get("name", "")
    L = cases.script_head(dcase)
    a = L.append
    L[0] = '"""Edge table of the case "%s" made in the picaflor interface (Edge tab): the physics of the case, series resistance 0."""' % str(case.get("name", "")).replace('"', "'")
    a("")
    _edge_lines(e, a, b3d)
    a("for s, row in zip(edge_table.suns, edge_table.i_e):")
    a("    for v, i in zip(edge_table.v, row):")
    a("        print('edge row', repr(float(s)), repr(float(v)), repr(float(i)))")
    a("vt = dev.fitted().vt")
    a("v_hi = min(0.7, float(edge_table.v[-1]))")
    a("dark = float(edge_table.suns[0]) == 0.0    # the fits use the first row, which must be the dark one")
    a("if dark and v_hi - 0.4 >= 0.1:")
    a("    j0e, n_e, residual = edge_table.fit_dark(0.4, v_hi, vt=vt)")
    a("    print('fit', repr(float(j0e)), repr(float(n_e)), repr(float(residual)))")
    a("try:")
    a("    if not dark:")
    a("        raise ValueError('the table has no dark row')")
    a("    j0e, n_e, residual, window = edge_table.fit_dark_window(%r, vt=vt)    # the window of the table where the diode law fits best" % FIT_WINDOW_V)
    a("    print('fit window', repr(float(j0e)), repr(float(n_e)), repr(float(residual)), window)")
    a("except ValueError as e:                  # too few voltages of the table in any window")
    a("    print('no fit window:', e)")
    a("")
    _table_lines(t, a)
    a("print('unit table converged', bool(np.all(table.converged)))")
    return "\n".join(L) + "\n"


def export_fullcell_script(case: dict) -> str:
    s = fullcell_settings(case)
    orig = s["edge_law"] == "table"
    if orig:
        _raise_refusal(case)
    fc = network_case(s)
    dcase = device_case(case)
    b3d = build_device(dcase).fitted().requires_3d()
    dcase["name"] = case.get("name", "")
    L = cases.script_head(dcase)
    a = L.append
    L[0] = '"""Whole cell of the case "%s" made in the picaflor interface (Full cell tab): the physics of the case, series resistance 0."""' % (
        str(case.get("name", "")).replace('"', "'"))
    a("")
    _table_lines(s["table"], a)
    if orig:
        _edge_lines(edge_settings(case), a, b3d)
    else:
        a("edge_table = None")
    a("from picaflor import fullcell as F")
    a("cell = F.FullCellCase.from_json(%r)" % json.dumps(without_cuts(fc.to_dict())[0]))
    a("p_in = Simulation(dev, numerics=numerics).illumination_power * %r    # W/cm2" % s["illumination"])
    a("sv = F.build(cell, table, edge_table)")
    a("iv = sv.light_iv(p_in)")
    a("for k in ('Isc', 'Voc', 'Vmp', 'Pmax', 'FF', 'Eff'):")
    a("    print('iv', k, repr(float(iv[k])))")
    a("sv.solve(iv['Vmp'])")
    a("losses = sv.losses()")
    a("for k in ('terminal', 'cells', 'edge', 'links_total', 'closure'):")
    a("    print('losses', k, repr(float(losses[k])))")
    a("for k, v in sorted(losses['links'].items()):")
    a("    print('link', k, repr(float(v)))")
    if s["feature_losses"]:
        a("from picaflor.fullcell_workflow import feature_losses")
        a("fl = feature_losses(cell, table, edge_table, p_in)    # W lost to shading, contacts and the edge (differences of runs)")
        a("for k in ('pmax', 'shading', 'contact', 'edge'):")
        a("    print('feature', k, repr(float(fl[k])))")
    return "\n".join(L) + "\n"

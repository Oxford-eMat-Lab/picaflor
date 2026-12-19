"""Run-time estimates: how long a job will take, from the form alone (nothing is solved).

The constants live in ``cost_model.json`` with their provenance: they were measured by benchmark scripts (kept with the
model in ``benchmarks/``) and fitted to a power law of the size of the problem. The estimate is

    picaflor task      (f + (points + k) * (s0 + a * P)) * physics_factor     P = harmonics along x * y * z, per dimension
    picaflor-s Run       (f + a * N**p) * (1 + e * (fit points - 3)) * statistics_factor     N = nodes of the box
    picaflor-s explorer  f + voltages * a * N**p * mode_ratio * light_factor

and is multiplied by a calibration factor taken from this computer's own history (``calibration``). The estimate is for
one worker; the numerics workers are not modelled.
"""
from __future__ import annotations

import json
import math
import numpy as np
import os
import statistics

_HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(_HERE, "cost_model.json")

with open(MODEL_PATH, encoding="utf-8") as _fh:
    MODEL = json.load(_fh)

#: seconds above which the interface warns about a long run
LONG_RUN_SECONDS = 600.0

EXTRA_LABELS = {"qss": "Quasi-steady-state lifetime", "tempco": "Temperature coefficients", "rs_mpp": "Series resistance", "lambertian": "Lambertian light trapping",
                "reverse": "Reverse bias"}
TASK_LABELS = {"light_iv": "Light I–V", "dark_iv": "Dark I–V", "pseudo_iv": "Pseudo I–V", "suns_voc": "Suns-Voc",
               "eqe": "Quantum efficiency"}

#: the option each model takes in the PC3D v1.7 physics (the cost factors of the other options are in the model)
LEGACY_PHYSICS = {"radiative": "off", "intrinsic": "pc3d", "mobility": "pc3d", "bgn": "none", "ni_model": "input"}


# ---------------------------------------------------------------- text
def format_seconds(s: float) -> str:
    """'under a second', 'about 12 s', 'about 3 min', 'about 1 h 10 min'."""
    if s is None or not math.isfinite(s):
        return "unknown"
    if s < 1.0:
        return "under a second"
    if s < 90:
        return "about %d s" % round(s)
    if s < 5400:
        return "about %d min" % round(s / 60)
    h = int(s // 3600)
    m = int(round((s - 3600 * h) / 60 / 5.0) * 5)
    if m >= 60:
        h, m = h + 1, 0
    return "about %d h %d min" % (h, m) if m else "about %d h" % h


def _short(s: float) -> str:
    """A time for a task card: '<1 s', '12 s', '3 min'."""
    if s < 1.0:
        return "<1 s"
    if s < 90:
        return "%d s" % round(s)
    if s < 5400:
        return "%d min" % round(s / 60)
    return "%.1f h" % (s / 3600)


# ---------------------------------------------------------------- helpers
def _power(c: dict, x: float) -> float:
    return c["a"] * max(x, 1.0) ** c["p"]


def physics_factor(physics: dict | None, model=None) -> float:
    """Cost of the physics options relative to PC3D v1.7: 1 + the sum of the extra cost of every model that is switched on."""
    m = (model or MODEL)["picaflor"]["physics"]
    ph = physics or {}
    f = 1.0
    for key, legacy in LEGACY_PHYSICS.items():
        v = ph.get(key, legacy)
        if v != legacy:
            f += m.get(key, {}).get(v, m.get(key, {}).get("*", 0.0))
    return f


def features_factor(case: dict, model=None) -> float:
    """Cost of the optional settings of the case (bulk lifetime table, Text-Z or a generation profile, a shape of light, bulk defects)
    relative to the same case without them, at the same number of harmonics: the factors measured in ``cost_model.json`` (all 1 within
    the scatter of the benchmark; a defect makes the grid finer, which the number of harmonics carries)."""
    from . import features
    fm = (model or MODEL)["measurements"]["features"]["factor"]
    f = 1.0
    try:
        if (case.get("physics") or {}).get("bulk_tau_table"):
            f *= fm["table"]
        om = features.optics_model_of(case)
        if om is not None:
            f *= fm["textz" if om["mode"] == "textz" else "profile"]
        if features.light_shape_of(case) is not None:
            f *= fm["shape"]
        if features.defects_of(case) is not None:
            f *= fm["defects"]
    except Exception:                                                    # noqa: BLE001 - a case that cannot be built has no estimate anyway
        pass
    return f


def picaflor_size(case: dict):
    """(dimension, P) of the device as it will be solved: harmonics along x, y and z, the resolution choice included."""
    from .cases import build_device, numerics_of
    f = build_device(case).fitted()
    hx, hy, hz = (int(v) for v in f.harmonics(table=numerics_of(case).table_resolution))   # a lifetime table counts (Gate G37)
    dim = "3D" if f.requires_3d() else "2D"
    return dim, float(hx * (hy if dim == "3D" else 1) * hz), (hx, hy, hz)


def _out_of_range(model, dim, P, notes):
    lo, hi = model["picaflor"]["range"][dim]
    if P > hi * 1.5 or P < lo / 1.5:
        notes.append("This grid is outside the sizes the estimate is based on (%d to %d harmonics products), so the estimate is an extrapolation." % (lo, hi))


# ---------------------------------------------------------------- picaflor
def _task_seconds(model, key, dim, P, n, phys):
    c = model["picaflor"]["tasks"][key][dim]
    return (c["f"] + (n + c["k"]) * (c["s0"] + c["a"] * P)) * phys


def _eqe_seconds(model, dim, P, task, phys):
    steps = int(task.get("steps", 18))
    if task.get("method") == "Accurate":
        c = model["picaflor"]["eqe_accurate"][dim]
        return c["f"] + steps * _power(c, P) * phys
    c = model["picaflor"]["eqe_fast"][dim]
    return c["f"] + _power(c, P) * phys


def estimate_run(case: dict, model=None) -> dict:
    """Per task and in total. ``parts`` lists (key, label, seconds) with the device preparation first."""
    from .cases import tasks_of
    from .cases import CaseError
    model = model or MODEL
    from .cases import extras_of
    extras = extras_of(case)
    if not tasks_of(case) and not extras:
        raise CaseError("No task is switched on. Choose at least one in the Problem tab.")
    dim, P, h = picaflor_size(case)
    phys = physics_factor(case.get("physics"), model) * features_factor(case, model)
    notes = []
    _out_of_range(model, dim, P, notes)
    init = _power(model["picaflor"]["init"][dim], P)
    from . import features as _ft
    om = _ft.optics_model_of(case)
    if om is not None and om["mode"] == "textz":
        init += model["measurements"]["features"]["textz_seconds"][dim]
    parts = [{"key": "init", "label": "Preparing the device", "seconds": init}]
    eqe_no = _ft.eqe_refusal(case)
    for key, c in tasks_of(case):
        if key == "eqe" and eqe_no:
            notes.append("The quantum efficiency is not counted: " + eqe_no)
            continue
        if key == "eqe":
            s = _eqe_seconds(model, dim, P, c, phys)
        else:
            s = _task_seconds(model, key, dim, P, int(c["n"]), phys)
        if key == "light_iv" and _fca_follows(case):
            s *= model["measurements"]["temperature"]["follow_factor"]
            notes.append("The light I–V follows the solved carrier densities: each point is solved three or four times.")
        parts.append({"key": key, "label": TASK_LABELS[key], "seconds": s})
    ms = model["measurements"]
    for key, c in extras_of(case):
        if key == "qss":
            secs = ms["qss"]["per_point"][dim] * int(c["n"]) * (P / (400.0 if dim == "2D" else 2000.0) if P > (400.0 if dim == "2D" else 2000.0) else 1.0)
            if c["gmax"] > 1e21:
                notes.append("Above 10²¹ cm⁻³ s⁻¹ a generation at which the solver does not converge can cost minutes before it is left out.")
        elif key == "tempco":
            secs = ms["tempco"]["seconds"][dim] * (1.0 if (case.get("tasks") or {}).get("light_iv", {}).get("on") else 1.5)   # the value at T needs a third light I–V
            secs *= _temperature_models_factor(case, model)
        elif key == "lambertian":                          # Gate G55: two optics of the device, no solve
            secs = ms["lambertian"]["seconds"]
        elif key == "reverse":                             # the measured model of the dark I–V with as many points (Gate G49)
            secs = _task_seconds(model, "dark_iv", dim, P, int(c["n"]), phys)
            notes.append("Reverse bias is estimated as a dark I–V of as many points; solves below 0 V may take longer.")
        else:
            secs = 0.0
        parts.append({"key": key, "label": EXTRA_LABELS[key], "seconds": secs})
    if _ft.defects_of(case) is not None:
        notes.append("A bulk defect makes the grid finer (more harmonics), which is why the run takes longer than without it.")
    if phys > 1.0:
        notes.append("The physics options switched on make each solve about %.1f times slower than the PC3D v1.7 physics." % phys)
    if dim == "3D":
        notes.append("A solve that converges with difficulty takes much longer than estimated (once, the Dark I–V of the IBC 3D example on 32 harmonics took 12 times as long).")
    _workers_note(case, notes)
    return _finish(parts, notes, dim=dim, harmonics=list(h))


def _fca_follows(case) -> bool:
    from . import cases
    try:
        return cases.fca_follows(case)
    except cases.CaseError:
        return False


def _temperature_models_factor(case, model) -> float:
    """The measured cost of the temperature-dependent models relative to the models of the examples (1 when the switch is off)."""
    t = case.get("temperature") if isinstance(case, dict) else None
    return float(model["measurements"]["temperature"]["models_factor"]) if isinstance(t, dict) and t.get("models") else 1.0


def estimate_sweep(case: dict, count: int, model=None, param=None, run_dir=None) -> dict:
    """One Light I–V (with the device built again) for each of ``count`` values; for an input of the edge zone, the whole
    cell for each value (the unit-cell table once, then an edge table and the network per value; Gate G38)."""
    model = model or MODEL
    if param and str(param).startswith("perovskite."):  # Gate G58: the Perovskite tab's run with its extras off, per value
        from . import pvk_sweep
        one = estimate_pvk(pvk_sweep.point_case(case, {}), model)
        return _finish([{"key": "sweep", "label": "Sweep (%d × the perovskite cell's stabilised curve)" % count, "seconds": one["seconds"] * count}],
                       ["%d values, the Perovskite tab's stabilised curve each (scans and the other extras off)." % count] + [x for x in one["notes"] if "long run" not in x])
    if param and str(param).startswith("edge_cell."):
        from . import wholecell as W
        one = estimate_fullcell(case, model, run_dir)
        parts = {p["key"]: p["seconds"] for p in one["parts"]}
        e = W.edge_settings(case)
        edge = _edge_table_seconds(model, e, _edge_b3d(W.device_case(case)), _edge_defects(W.device_case(case)))
        per = edge + parts.get("network", 0.0)
        return _finish([{"key": "unit", "label": "Unit-cell table (once)", "seconds": parts.get("unit", 0.0)},
                        {"key": "sweep", "label": "Sweep (%d × whole cell with its edge table)" % count, "seconds": per * count}],
                       ["%d values; each makes the edge table again and solves the whole cell." % count])
    dim, P, h = picaflor_size(case)
    if param == "device.temperature_c":                 # the temperature sweep: one light I–V of the engine's own points per value
        one = model["measurements"]["temperature"]["sweep_point"][dim] * _temperature_models_factor(case, model)
        notes = ["%d temperatures, one Light I–V each, reached from the inputs as typed." % count]
        return _finish([{"key": "sweep", "label": "Temperature sweep (%d × Light I–V)" % count, "seconds": one * count}], notes, dim=dim, harmonics=list(h))
    phys = physics_factor(case.get("physics"), model) * features_factor(case, model)
    n = int(((case.get("tasks") or {}).get("light_iv") or {}).get("n", 8))
    one = _power(model["picaflor"]["init"][dim], P) + _task_seconds(model, "light_iv", dim, P, n, phys)
    notes = ["%d values, one Light I–V of %d points each." % (count, n)]
    _out_of_range(model, dim, P, notes)
    _workers_note(case, notes)
    return _finish([{"key": "sweep", "label": "Sweep (%d × Light I–V)" % count, "seconds": one * count}], notes, dim=dim, harmonics=list(h))


def estimate_fields(case: dict, voltage, model=None) -> dict:
    """The fields job: the Light I–V to find the maximum power point (unless a voltage is given), then one solve."""
    model = model or MODEL
    dim, P, h = picaflor_size(case)
    phys = physics_factor(case.get("physics"), model)
    fc = model["picaflor"]["fields"][dim]
    parts = [{"key": "init", "label": "Preparing the device", "seconds": _power(model["picaflor"]["init"][dim], P)}]
    if voltage is None:
        n = int(((case.get("tasks") or {}).get("light_iv") or {}).get("n", 8))
        parts.append({"key": "mpp", "label": "Finding the maximum power point", "seconds": _task_seconds(model, "light_iv", dim, P, n, phys)})
    parts.append({"key": "solve", "label": "Solving and collecting the fields", "seconds": fc["f"] + _power(fc, P) * phys})
    notes = []
    _out_of_range(model, dim, P, notes)
    _workers_note(case, notes)
    return _finish(parts, notes, dim=dim, harmonics=list(h))


def _workers_note(case, notes):
    w = ((case.get("numerics") or {}).get("workers", 1))
    if isinstance(w, (int, float)) and w > 1:
        notes.append("The estimate is for one worker; %d workers are not modelled." % w)


# ---------------------------------------------------------------- picaflor-s
def picaflor_s_size(case: dict):
    """(dimension label, nodes, (nx, ny, nz)) of the box as the solver builds it."""
    from picaflor_s import PC3S
    from .picaflor_s_cases import build_pc3s_device
    s = PC3S(build_pc3s_device(case, quiet=True))
    return "%dD" % s.ndim, float(s.nx * s.ny * s.nz), (int(s.nx), int(s.ny), int(s.nz))


def _stat_factor(case, model, dim):
    """Cost of Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing relative to Boltzmann statistics with full
    ionisation and PC3S's narrowing (measured per dimension at three box sizes, ``benchmarks/bench_picaflor_s_cost_sizes.py``)."""
    st = case.get("statistics") or {}
    sm = model["picaflor_s"]["statistics"].get(dim, {})
    if st.get("bgn") == "Schenk":
        if st.get("ionization") == "incomplete":
            return sm.get("schenk_fd_incomplete", 1.0)
        if st.get("statistics") == "Fermi-Dirac":
            return sm.get("schenk_fd", 1.0)
        return sm.get("schenk_boltzmann", 1.0)
    if st.get("ionization") == "incomplete":
        return sm.get("fd_incomplete", 1.0)
    if st.get("statistics") == "Fermi-Dirac":
        return sm.get("fd_full", 1.0)
    return 1.0


def _mobility_factor(case, model, dim):
    """Cost of Klaassen's mobility relative to PC1D's mobility for the same physics (measured per dimension by
    ``benchmarks/bench_picaflor_s_cost_sizes.py``, at three box sizes: one factor for the plain case, one for Fermi-Dirac, incomplete ionisation and Schenk)."""
    st = case.get("statistics") or {}
    if st.get("mobility") != "Klaassen":
        return 1.0
    mm = model["picaflor_s"].get("mobility", {}).get(dim, {})
    if st.get("bgn") == "Schenk":
        return mm.get("klaassen_schenk", 1.0)
    return mm.get("klaassen", 1.0)


def estimate_picaflor_s(case: dict, model=None) -> dict:
    from .picaflor_s_cases import fit_settings
    model = model or MODEL
    dim, N, shape = picaflor_s_size(case)
    c = model["picaflor_s"]["run"][dim]
    points = fit_settings(case)[0]
    sf = _stat_factor(case, model, dim)
    mf = _mobility_factor(case, model, dim)
    base = (c["f"] + _power(c, N)) * sf * mf
    total = base * (1.0 + c["e"] * (points - 3))
    notes = []
    if sf > 1.0:
        if (case.get("statistics") or {}).get("bgn") == "Schenk":
            notes.append("Schenk band-gap narrowing (with the statistics and ionisation chosen) makes the solves about %.1f times slower than Boltzmann statistics with PC3S's narrowing: the shift is found at every node by an iteration." % sf)
        else:
            notes.append("Fermi–Dirac statistics or incomplete ionisation make the solves about %.1f times slower than Boltzmann statistics." % sf)
    if mf > 1.0:
        notes.append("Klaassen's mobility makes the solves about %.1f times slower than PC1D's mobility with the same physics: the mobility is evaluated at every node in every sweep." % mf)
    lo, hi = model["picaflor_s"]["range"][dim]
    if N > hi * 1.5 or N < lo / 1.5:
        notes.append("This box is outside the sizes the estimate is based on, so the estimate is an extrapolation.")
    notes.append("The time depends on how many iterations the solver needs for this box: it can differ from the estimate by a factor of two or three.")
    parts = [{"key": "recombination", "label": "Recombination macro (%d fit points)" % points, "seconds": total * c["share_recombination"]},
             {"key": "sheet_rho", "label": "Sheet Rho", "seconds": total * c["share_sheet_rho"]},
             {"key": "spectral", "label": "Spectral", "seconds": total * (1 - c["share_recombination"] - c["share_sheet_rho"])}]
    return _finish(parts, notes, dim=dim, shape=list(shape))


def _interp(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + t * (ys[i] - ys[i - 1])
    return ys[-1]


def estimate_explore(case: dict, opts: dict, model=None) -> dict:
    from .explorers import explore_options
    model = model or MODEL
    o = explore_options(opts)
    from .picaflor_s_cases import build_pc3s_device
    dev = build_pc3s_device(case, quiet=True)
    mode = o["mode"] or (dev.contact_mode if dev.contact_mode in ("Floating", "FlatBand") else "Bipolar")
    dim, N, shape = picaflor_s_size(case)
    c = model["picaflor_s"]["explore"][dim]
    ratio = model["picaflor_s"]["mode_ratio"][dim].get(mode, 1.0)
    per = _power(c, N) * ratio * _stat_factor(case, model, dim) * _mobility_factor(case, model, dim)
    volts = [0.0] if mode == "Open" else o["voltages"]
    if o["light"]:
        tab = model["picaflor_s"]["light"][dim]
        secs = c["f"] + sum(per * (1.0 + _interp(tab["v"], tab["extra"], abs(v))) for v in volts)
    else:
        secs = c["f"] + len(volts) * per
    nv = len(volts)
    label = "%s mode, %d voltage%s%s" % (mode, nv, "" if nv == 1 else "s", ", with light" if o["light"] else "")
    notes = ["The time depends on how many iterations the solver needs for this box: it can differ from the estimate by a factor of two or three."]
    if o["light"]:
        notes.append("Solves under light at low voltages take several times longer than in the dark.")
    return _finish([{"key": "explore", "label": label, "seconds": secs}], notes, dim=dim, shape=list(shape))


# ---------------------------------------------------------------- Edge and Full cell tabs
def _unit_table_seconds(model, dcase, t):
    """The unit-cell table: one picaflor solve per voltage and illumination level, counted as a Light I–V of that many points."""
    dim, P, _ = picaflor_size(dcase)
    phys = physics_factor(dcase.get("physics"), model)
    n = int(t["points"]) * len(t["suns"])
    return _power(model["picaflor"]["init"][dim], P) + _task_seconds(model, "light_iv", dim, P, n, phys), dim


def _edge_table_seconds(model, e, b3d=False, defects=False):
    """Seconds of an edge table: the 2D cross-section (points × a·cells^p) or, for a 3D case, the 3D strip (its own voltage
    nodes, 0.025 V apart, × the illumination levels × a·periods^p·level_factor^level, × defect_factor with bulk defects;
    Gates G36 and G42)."""
    if b3d:
        from picaflor.edge3d import table_voltages
        m = model["wholecell"]["edge3d_point"]
        nodes = len(table_voltages([0.0, float(e["vmax"])]))
        f = m.get("defect_factor", 1.0) if defects else 1.0
        return nodes * len(e["suns"]) * m["a"] * int(e["periods"]) ** m["p"] * m["level_factor"] ** int(e.get("level_3d", 0)) * f
    m = model["wholecell"]["edge_point"]
    cells = m["cells_per_period_level0"] * int(e["periods"]) * 4 ** int(e["level"])
    return int(e["points"]) * len(e["suns"]) * m["a"] * cells ** m["p"]


def _edge_defects(dcase):
    """True when the case has bulk defects switched on (they refine the mesh of the 3D strip)."""
    from .cases import build_device
    try:
        return bool(any(build_device(dcase).fitted().defects_enabled))
    except Exception:                                   # noqa: BLE001 - the estimate never fails for a case being typed
        return False


def _edge_b3d(dcase):
    from .cases import build_device
    try:
        return bool(build_device(dcase).fitted().requires_3d())
    except Exception:                                   # noqa: BLE001 - the estimate never fails for a case being typed
        return False


def _network_seconds(model, patches, curve=True):
    m = model["wholecell"]["network"]
    s = m["f"] + m["a"] * max(1.0, patches * m["nodes_per_patch"]) ** m["p"]
    return s if curve else s * m["no_curve_share"]


def _stored(run_dir, key):
    return bool(run_dir) and os.path.isfile(os.path.join(run_dir, "tables", key + ".json"))


def estimate_edge(case: dict, model=None, run_dir=None) -> dict:
    from . import wholecell as W
    model = model or MODEL
    e = W.edge_settings(case)
    t = W.table_settings(case.get("full_cell") or {})
    dcase = W.device_case(case)
    notes = []
    us, _ = _unit_table_seconds(model, dcase, t)
    if _stored(run_dir, W.unit_key(dcase, t)):
        us, ul = 0.0, "Unit-cell table (stored)"
    else:
        ul = "Unit-cell table (%d points)" % (t["points"] * len(t["suns"]))
    b3d = _edge_b3d(dcase)
    es = _edge_table_seconds(model, e, b3d, _edge_defects(dcase))
    if _stored(run_dir, W.edge_key(dcase, e)):
        es, el = 0.0, ("3D edge table (stored)" if b3d else "Edge table (stored)")
    elif b3d:
        from picaflor.edge3d import table_voltages
        el = "3D edge table (%d points)" % (len(table_voltages([0.0, e["vmax"]])) * len(e["suns"]))
    else:
        el = "Edge table (%d points)" % (e["points"] * len(e["suns"]))
    notes.append("Each point of the edge table solves the cross-section twice, with the wall and with the mirror." if not b3d else
                 "Each point of the 3D edge table solves a strip of 3D unit cells twice, with the wall and with the mirror; it takes minutes.")
    if b3d and int(e.get("level_3d", 0)) >= 2:
        notes.append("Mesh level 2 of the 3D strip is beyond the measured levels, so the estimate is an extrapolation.")
    return _finish([{"key": "unit", "label": ul, "seconds": us}, {"key": "edge", "label": el, "seconds": es}], notes)


def estimate_fullcell(case: dict, model=None, run_dir=None) -> dict:
    from . import wholecell as W
    model = model or MODEL
    s = W.fullcell_settings(case)
    fc = W.fullcell_case_of(s["geometry"])
    orig = s["edge_law"] == "table"
    dcase = W.device_case(case)
    parts, notes = [], []
    us, _ = _unit_table_seconds(model, dcase, s["table"])
    stored = _stored(run_dir, W.unit_key(dcase, s["table"]))
    parts.append({"key": "unit", "label": "Unit-cell table" + (" (stored)" if stored else " (%d points)" % (s["table"]["points"] * len(s["table"]["suns"]))),
                  "seconds": 0.0 if stored else us})
    if orig:
        e = W.edge_settings(case)
        stored = _stored(run_dir, W.edge_key(dcase, e))
        b3d = _edge_b3d(dcase)
        parts.append({"key": "edge", "label": ("3D edge table" if b3d else "Edge table") + (" (stored)" if stored else ""),
                      "seconds": 0.0 if stored else _edge_table_seconds(model, e, b3d, _edge_defects(dcase))})
    net = _network_seconds(model, fc.nx * fc.ny)
    if s["edge_law"] != "none":
        net += _network_seconds(model, fc.nx * fc.ny, curve=False)
    parts.append({"key": "network", "label": "Whole cell (%d × %d patches)" % (fc.ny, fc.nx), "seconds": net})
    if s["sizes"] and not s["edited"] and s["design"] in ("h", "wire", "ibc"):
        w = W.unit_width_cm(case)
        ss = 0.0
        for L in s["sizes"]:
            g = W.build_design(s["design"], dict(s["params"] or {}, lx=L, ly=L), w)
            ss += _network_seconds(model, g.nx * g.ny, curve=False) * (2 if s["edge_law"] != "none" else 1)
        parts.append({"key": "sizes", "label": "Size study (%d sizes)" % len(s["sizes"]), "seconds": ss})
    notes.append("The tables depend only on the device and their own settings: once made, they are kept and a change of the design solves only the network.")
    return _finish(parts, notes)


def estimate_optimise(case: dict, opts, model=None) -> dict:
    """A fit or an optimisation: the cap of evaluations times the estimate of one evaluation (the Run-tab estimate of
    ``optimise.evaluation_case``: a light I–V of the data's points, the lifetime task at the data's generations, or the case's
    own light I–V)."""
    from . import optimise
    model = model or MODEL
    s = optimise.settings(case, opts)
    if s.get("perovskite"):                              # Gate G58: one evaluation is at most the tab's stabilised curve
        from . import pvk_sweep
        one = estimate_pvk(pvk_sweep.point_case(case, {}), model)
    else:
        one = estimate_run(optimise.evaluation_case(case, s), model)
    n = s["max_evals"]
    what = "fit" if s["mode"] == "fit" else "optimisation"
    notes = ["At most %d evaluations of the case; the %s usually stops earlier." % (n, what)] + [x for x in one["notes"] if "long run" not in x]
    return _finish([{"key": "optimise", "label": "%s, %d evaluations at most" % (what.capitalize(), n), "seconds": n * one["seconds"]}], notes,
                   dim=one.get("dim"), harmonics=one.get("harmonics"))


def estimate_tandem(case: dict, model=None) -> dict:
    """The Tandem tab: the engine's open-circuit solve of the bottom cell and its contact-mode sweep from 0 V to Voc + 30 mV in
    10 mV steps (about 75 points), counted as a Light I–V of that many points, with the factor of Gate G39's benchmark."""
    model = model or MODEL
    dim, P, h = picaflor_size(case)
    phys = physics_factor(case.get("physics"), model) * features_factor(case, model)
    m = model["measurements"]["tandem"]
    n = m["points"]
    t = case.get("tandem") if isinstance(case.get("tandem"), dict) else {}
    if t.get("top_model") == "perovskite":              # the perovskite top cell (Gate GP2): the case's sweep at its own step, then the tandem
        from .tandem_tab import tandem_settings
        ts = tandem_settings(case)
        pk = model["measurements"]["perovskite"]
        n = max(2, int(round(m["points"] * 0.01 / ts["bottom_step"])))
        if ts.get("bottom_reverse"):                     # Gate G50: the reverse branch in steps of the engine's 0.05 V
            n += int(round(-ts["bottom_reverse"] / 0.05))
        fd = pk["fermi_dirac"] if ((case.get("perovskite") or {}).get("statistics") == "fermi-dirac") else 1.0
        if (((case.get("perovskite") or {}).get("absorber") or {}).get("ion2") or "off") != "off":     # the second ionic species (Gate G52)
            fd *= pk["second_species"]
        parts = [{"key": "tandem", "label": "Bottom cell under the top cell (%d voltages)" % n,
                  "seconds": (_power(model["picaflor"]["init"][dim], P) + _task_seconds(model, "light_iv", dim, P, n, phys)) * m["factor"]},
                 {"key": "curve", "label": "Stabilised curve of the tandem", "seconds": pk["tandem_curve"] * fd}]
        if ts["pvk_scans"]:
            parts.append({"key": "scans", "label": "Two scans", "seconds": pk["tandem_scans"] * fd})
        if ts.get("tstep"):                              # Gate G55: measured once (provenance_g55)
            parts.append({"key": "tstep", "label": "Voltage step of the tandem", "seconds": pk["tandem_step"] * fd})
        notes = ["The case is solved at about %d voltages under the light the top cell lets through; the perovskite cell is solved at every point of the tandem's curves." % n,
                 "The first run after the program starts takes a few seconds longer (the perovskite solver is compiled once)."]
        if ts.get("texture") == "random":                # not in the estimate: measured once in the cloud workspace (Gate G50)
            notes.append("Random pyramids are traced with 40000 rays: about half a minute more, not counted here.")
        if ts.get("front_internal") or ts.get("eta_mode") == "optics":
            notes.append("The silicon's front reflectances and the luminescent coupling from the optics take a few seconds each, not counted here.")
        _out_of_range(model, dim, P, notes)
        return _finish(parts, notes, dim=dim, harmonics=list(h))
    secs = (_power(model["picaflor"]["init"][dim], P) + _task_seconds(model, "light_iv", dim, P, n, phys)) * m["factor"]
    notes = ["The bottom cell is solved at about %d voltages under the light the top cell lets through; the top cell is a formula." % n]
    _out_of_range(model, dim, P, notes)
    return _finish([{"key": "tandem", "label": "Bottom cell under the top cell (%d voltages)" % n, "seconds": secs}], notes, dim=dim, harmonics=list(h))


def estimate_pvk(case: dict, model=None) -> dict:
    """The Perovskite tab: the stabilised curve and, when asked for, the two scans (measured times of the published sets; the
    time changes little with the inputs, and by the measured factor with Fermi-Dirac statistics)."""
    from .pvk_tab import pvk_settings
    pk = (model or MODEL)["measurements"]["perovskite"]
    s = pvk_settings(case)
    fd = pk["fermi_dirac"] if s["statistics"] == "fermi-dirac" else 1.0
    notes = ["The first run after the program starts takes a few seconds longer (the solver is compiled once)."]
    if s.get("model") == "reduced":                      # Gate G53: the reduced model
        parts = [{"key": "stabilised", "label": "Reduced model: stabilised curve", "seconds": pk["reduced_stabilised"] + (pk["optical_stack"] if s["light"] == "tmm" else 0.0)}]
        if s["scans"]:
            parts.append({"key": "scans", "label": "Reduced model: two scans at %g V/s" % s["scan_rate"], "seconds": pk["reduced_scans"]})
        return _finish(parts, notes)
    if s["absorber"].get("ion2"):                        # Gate G52: the measured factor of the second ionic species
        fd *= pk["second_species"]
        notes.append("With the second ionic species the solves take about %g times as long (measured once)." % pk["second_species"])
    if s.get("etl_ic") or s.get("htl_ic"):               # Gate G56: not in the estimate
        notes.append("With velocities set by the ions the solves may take longer than estimated (not measured).")
    parts = [{"key": "stabilised", "label": "Stabilised curve", "seconds": pk["stabilised"] * fd + (pk["optical_stack"] if s["light"] == "tmm" else 0.0)}]
    if s["scans"]:
        parts.append({"key": "scans", "label": "Two scans at %g V/s" % s["scan_rate"], "seconds": pk["scans"] * fd})
    if s.get("series_r"):
        parts.append({"key": "series", "label": "Curves behind the series resistance",
                      "seconds": (pk["series_stabilised"] + (pk["series_scans"] if s["scans"] else 0.0)) * fd})
    if s.get("eqe"):
        from .pvk_tab import eqe_wavelengths
        nw = len(eqe_wavelengths(s))
        parts.append({"key": "eqe", "label": "Quantum efficiency (%d wavelengths)" % nw, "seconds": pk["eqe_per_wavelength"] * nw * fd})
    if s.get("emission"):                                # Gate G55: optics only, no solve
        parts.append({"key": "emission", "label": "Emission shares", "seconds": pk["emission"]})
    if s.get("diffuse"):
        from .pvk_tab import covered_range
        lo, hi = covered_range(s)
        nw = len(np.arange(math.ceil(lo / s["diffuse"]["step"]) * s["diffuse"]["step"], hi + 1e-9, s["diffuse"]["step"]))
        parts.append({"key": "diffuse", "label": "Reflectance for diffuse light", "seconds": pk["diffuse_per_wavelength"] * nw})
    if s.get("losses"):                                  # Gate G53
        parts.append({"key": "losses", "label": "Losses", "seconds": pk["losses"] * fd})
    from .pvk_more import MEASURE_NAMES
    for k, m in (s.get("measurements") or {}).items():
        sec = pk["impedance_per_frequency"] * m["n"] if k == "impedance" else pk[k]
        parts.append({"key": k, "label": MEASURE_NAMES[k], "seconds": sec * fd})
    if s.get("measurements"):
        notes.append("The times of the measurements were measured once with the page's example values; they grow with longer or finer "
                     "time ranges, and the photovoltage is the slowest.")
    if (s.get("solver") or {}).get("carrier_storage"):
        notes.append("With the storage of the carriers on, the measurements resolve faster times and take longer than estimated.")
    return _finish(parts, notes)


# ---------------------------------------------------------------- calibration
def estimate_transient(case: dict, model=None) -> dict:
    from .transients import transient_settings
    c = (model or MODEL)["measurements"]["transient"]
    t = transient_settings(case)
    secs = c["f"] + c["per_step"] * t["steps"]
    return _finish([{"key": "transient", "label": "Transient solve (%d time steps)" % t["steps"], "seconds": secs}],
                   ["The wafer is one-dimensional, so the time does not depend on the lateral grid of the case."])


def estimate_lumin(case: dict, model=None) -> dict:
    from .lumin import luminescence_settings
    model = model or MODEL
    c = model["measurements"]["lumin"]
    s = luminescence_settings(case)
    dim, P, h = picaflor_size(case)
    base = (c["solve_el"] if s["mode"] == "el" else c["solve_pl"])[dim] * max(P / (400.0 if dim == "2D" else 2000.0), 1.0)
    per = c["per_point"][dim] * max(P / (400.0 if dim == "2D" else 2000.0), 1.0) * s["lam_points"]
    notes = []
    _out_of_range(model, dim, P, notes)
    _workers_note(case, notes)
    return _finish([{"key": "solve", "label": "Solving the cell", "seconds": base},
                    {"key": "emission", "label": "Emission at %d wavelength%s" % (s["lam_points"], "" if s["lam_points"] == 1 else "s"), "seconds": per}],
                   notes, dim=dim, harmonics=list(h))


def calibration(pairs, model=None) -> dict:
    """The factor measured/estimated on this computer. ``pairs`` are (measured, estimated) seconds of earlier runs,
    newest first; at least ``min_runs`` of them count, the median of the last ``last`` is used and the factor is clipped."""
    cal = (model or MODEL)["calibration"]
    use = [(m, e) for m, e in pairs if m and e and m > 0 and e > 0][: cal["last"]]
    if len(use) < cal["min_runs"]:
        return {"factor": 1.0, "runs": len(use), "applied": False}
    f = statistics.median(m / e for m, e in use)
    lo, hi = cal["clip"]
    return {"factor": min(max(f, lo), hi), "runs": len(use), "applied": True, "raw": f}


# ---------------------------------------------------------------- the answer
def _finish(parts, notes, **extra) -> dict:
    total = sum(p["seconds"] for p in parts)
    return {"seconds": total, "parts": parts, "notes": notes, **extra}


def apply_calibration(est: dict, cal: dict) -> dict:
    """Scale the estimate by the calibration factor and add the texts the interface shows."""
    f = cal["factor"] if cal.get("applied") else 1.0
    parts = [{**p, "seconds": p["seconds"] * f} for p in est["parts"]]
    total = sum(p["seconds"] for p in parts)
    notes = list(est["notes"])
    if cal.get("applied"):
        notes.append("Adjusted to this computer from %d earlier run%s (×%.2f)." % (cal["runs"], "" if cal["runs"] == 1 else "s", f))
    long = total > LONG_RUN_SECONDS
    if long:
        notes.append("This is a long run. Fewer points or a lower resolution make it faster; the Cancel button stops it.")
    text = format_seconds(total)
    out = {**est, "parts": [{**p, "short": _short(p["seconds"])} for p in parts], "seconds": total, "text": text, "notes": notes,
           "long": long, "calibration": {k: v for k, v in cal.items() if k != "raw"}, "stored": False,
           "line": "Estimated run time: %s on one worker" % text}
    return out

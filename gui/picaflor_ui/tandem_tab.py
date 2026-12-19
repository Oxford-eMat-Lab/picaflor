"""The Tandem tab: a two-terminal tandem on the picaflor cell of the case, with one of two top cells.

Nothing here solves physics of its own. ``top_model = "lumped"``: the top cell is the engine's ``TopCell`` (optical tables
and a two-diode law), the tandem the engine's ``Tandem`` (``picaflor.tandem``) with the case's device as the bottom cell, and
the light I–V, the subcell currents and the luminescent coupling are the engine's ``TandemIV``. ``top_model =
"perovskite"``: the top cell is the perovskite cell of the Perovskite tab (the engine's ``PVKStack``, with its mobile
ions), the tandem the engine's ``PVKTandem`` (``picaflor.pvk.tandem``): the stack in series with the current-voltage curve of
the case's device under the light the top cell lets through, joined by a resistor and an optional diode, with stabilised
curves and scans in time. The settings live in ``case["tandem"]``; they do not change the results of the other tabs.
"""
from __future__ import annotations

import copy
import math
import time
import warnings

import numpy as np

from . import cases
from .cases import CaseError, build_device, fingerprint, numerics_of

RESULT_FORMAT = 1
MAX_ROWS = 400

#: illustrative top cell (the example of the engine's notebook 15: a perovskite-like step absorptance; typical orders of
#: magnitude chosen for the example, not taken from a reference)
EXAMPLE_EG = 1.68


def _step(eg):
    lg = 1239.84 / eg
    return [[300.0, 0.9], [round(lg - 40.0, 4), 0.9], [round(lg, 4), 0.0]]


TANDEM_DEFAULTS = {
    "absorptance": _step(EXAMPLE_EG),
    "reflectance": [[300.0, 0.03], [1200.0, 0.03]],
    "parasitic": [],
    "j01_mode": "radiative",        # "radiative": from the band gap, the refractive index and η_ext; "given": J01 below
    "j01": 1e-20,                   # A/cm²
    "eg": EXAMPLE_EG,               # eV
    "n_index": 2.5,                 # refractive index of the top cell (luminescent coupling, radiative J01)
    "eta_ext": 0.05,                # external radiative efficiency
    "j01_rad": "absorptance",       # the radiative J01 from the absorptance table, or "sq" (a step at the band gap)
    "j02": 1e-12,                   # A/cm²
    "n1": 1.0,
    "rs": 0.5,                      # Ω·cm²
    "rsh": 1e4,                     # Ω·cm²; 0: no shunt
    "jsc_mode": "spectrum",         # "spectrum": from the absorptance and the case's spectrum; "given": Jsc below
    "jsc": 0.02,                    # A/cm²
    "coupling": True,               # luminescent coupling from the top cell to the bottom cell
    "points": 60,                   # points of the drawn curve
    # ---- the choice of the top cell, and the settings of the perovskite top cell (Gate GP2)
    "top_model": "lumped",          # "lumped": the two-diode top cell above; "perovskite": the cell of the Perovskite tab
    "pvk_optics": "stack",          # "stack": transfer matrices of the Perovskite tab's optical layers on silicon; "table": below
    "pvk_transmission": [[300.0, 0.0], [760.0, 0.0], [800.0, 0.85], [1200.0, 0.85]],   # illustrative: the light passed to the case
    "texture": "planar",            # "pyramids": conformal layers on upright pyramids (optical stack only)
    "ic_r": 0.0,                    # Ω·cm², resistance between the cells
    "ic_j0": 0.0,                   # A/cm², saturation current of the diode between the cells; 0: no diode
    "ic_n": 1.0,                    # ideality of that diode
    "eta": 0.0,                     # share of the top cell's radiative recombination that the case collects (0 to 1)
    "stored_charge": False,         # the case's stored charge in scans
    "bottom_shunt": 0.0,            # Ω·cm², a shunt across the case; 0: none
    "bottom_breakdown": 0.0,        # V, reverse breakdown voltage of the case; 0: none
    "bottom_m": "",                 # Miller's exponent of the breakdown (needed with a breakdown voltage)
    "bottom_step": 0.01,            # V, voltage step of the case's curve
    "pvk_scans": True,              # a forward and a reverse scan
    "pvk_rate": 0.1,                # V/s
    "pvk_points": 61,               # recorded points of each scan
    # ---- Gate G50: the engine's offers of 6 and 11 Dec 2026 (optical stack only; off by default)
    "front_internal": False,        # the silicon's front internal reflectances from the top stack (TandemOptics.front_internal)
    "eta_mode": "given",            # "given": the number eta above; "optics": from the optics by reciprocity (coupling_profile)
    "collection": 1.0,              # with "optics": the share of the photons entering the silicon that it collects (an input)
    "bottom_reverse": 0.0,          # V; below 0: the bottom curve starts there, solved by the silicon below 0 V; 0: a straight line
    # ---- Gate G55: a step of the tandem's voltage in time (PVKTandem.transient; off by default; illustrative values)
    "tstep": False,                 # the current after the tandem voltage is stepped from V0 to V1 at t = 0
    "tstep_v0": 0.0,                # V, the stabilised start
    "tstep_v1": 1.7,                # V, after the step
    "tstep_tmin": 1e-6,             # s, first output time
    "tstep_tmax": 100.0,            # s, last output time
    "tstep_n": 41,                  # output times, log-spaced
    # ---- Gate G52: a textured interface on planar stacks (optical stack, planar surface; off by default)
    "thickness_var": False,         # the thickness of one optical layer varies over the cell: an incoherent mean over planar stacks
    "tv_layer": 1,                  # which line of the Perovskite tab's optical layers (1 = the first)
    "tv_width": 10.0,               # % : the thicknesses spread evenly from d (1 - width) to d (1 + width)
    "tv_members": 5,                # number of thicknesses (3 to 15), equal weights
    "graded": False,                # a graded region between the last layer and the silicon (features small against the wavelength)
    "graded_height": 100.0,         # nm
    "graded_profile": "linear",     # "linear" (f = u) or "pyramids" (f = u²): the silicon's volume fraction over the depth
}
GRADED_PROFILES = ("linear", "pyramids")
TEXTURED_NEEDS = ("A thickness variation and a graded interface describe a textured interface on planar stacks: they need the optical "
                  "stack and the planar surface (not pyramids).")
#: the surfaces under the perovskite top cell: planar, the conformal pyramids at normal incidence of 0.37, or traced pyramids
TEXTURES = ("planar", "pyramids", "regular", "random")
SILICON = "Si_Green"                # the engine's table of the silicon's index under the optical stack


#: the engine finds Jsc where the tandem voltage crosses zero below the top cell's current at −1 V on its junction; a top cell
#: without a shunt that limits the current never reaches the reverse voltage that cancels the bottom cell's, so there is no Jsc
NO_JSC = ("The short-circuit current and the fill factor could not be found: the top cell limits the current and has no shunt, so its "
          "voltage does not fall far enough below zero to cancel the bottom cell's. Give the top cell a shunt resistance (a large one, "
          "such as 1e9 Ω·cm², changes the curve very little).")


def _num(v, label, lo=None, hi=None, integer=False, strict_lo=False):
    return cases._num(v, label, lo=lo, hi=hi, integer=integer, strict_lo=strict_lo)


def _table(raw, label, allow_empty=False):
    if raw in (None, "", []) and allow_empty:
        return None
    if not isinstance(raw, list) or len(raw) < 2:
        raise CaseError(f"{label}: give at least two lines of wavelength (nm) and fraction (0 to 1).")
    if len(raw) > MAX_ROWS:
        raise CaseError(f"{label}: at most {MAX_ROWS} lines.")
    out = []
    for k, r in enumerate(raw, 1):
        if not isinstance(r, (list, tuple)) or len(r) != 2:
            raise CaseError(f"{label}, line {k}: give two numbers, a wavelength and a fraction.")
        lam = _num(r[0], f"{label}, line {k}, wavelength", lo=250, hi=2500)
        a = _num(r[1], f"{label}, line {k}, fraction", lo=0, hi=1)
        out.append((lam, a))
    if any(b[0] <= a[0] for a, b in zip(out, out[1:])):
        raise CaseError(f"{label}: the wavelengths must increase from line to line.")
    return tuple(out)


def _pvk_settings(raw: dict) -> dict:
    """The settings of the perovskite top cell, checked."""
    s = {"top_model": "perovskite"}
    if raw["pvk_optics"] not in ("stack", "table"):
        raise CaseError("The optics of the perovskite top cell are an optical stack or a transmission table.")
    s["pvk_optics"] = raw["pvk_optics"]
    s["pvk_transmission"] = _table(raw["pvk_transmission"], "Transmission to the case") if s["pvk_optics"] == "table" else None
    if raw["texture"] not in TEXTURES:
        raise CaseError("The top cell is planar or lies on pyramids (conformal, or traced regular or random ones).")
    if raw["texture"] != "planar" and s["pvk_optics"] != "stack":
        raise CaseError("Pyramids need the optical stack (a transmission table has no angles).")
    s["texture"] = raw["texture"]
    # Gate G50: each option enters the settings (and so the key) only when it is on, so that keys of 0.39 stay
    for k in ("front_internal",):
        if not isinstance(raw.get(k, False), bool):
            raise CaseError("A switch of the tandem is on or off.")
    if raw.get("front_internal"):
        if s["pvk_optics"] != "stack":
            raise CaseError("The silicon's front reflectances under the top cell come from the optical stack; choose it.")
        s["front_internal"] = True
    if raw.get("eta_mode", "given") not in ("given", "optics"):
        raise CaseError("The luminescent coupling is a number, or found from the optics.")
    if raw.get("eta_mode") == "optics":
        if s["pvk_optics"] != "stack":
            raise CaseError("The luminescent coupling from the optics needs the optical stack; choose it.")
        s["eta_mode"] = "optics"
        s["collection"] = _num(raw.get("collection", 1.0), "Collected share of the photons entering the silicon", lo=0, hi=1)
    for k in ("thickness_var", "graded"):
        if not isinstance(raw.get(k, False), bool):
            raise CaseError("A switch of the tandem is on or off.")
    if raw.get("thickness_var") or raw.get("graded"):
        if s["pvk_optics"] != "stack" or s["texture"] != "planar":
            raise CaseError(TEXTURED_NEEDS)
    if raw.get("thickness_var"):
        s["thickness_var"] = {"layer": _num(raw.get("tv_layer", 1), "Layer whose thickness varies", lo=1, hi=20, integer=True),
                              "width": _num(raw.get("tv_width", 10.0), "Spread of the thickness", lo=0.1, hi=90),
                              "members": _num(raw.get("tv_members", 5), "Number of thicknesses", lo=3, hi=15, integer=True)}
    if raw.get("graded"):
        if raw.get("graded_profile", "linear") not in GRADED_PROFILES:
            raise CaseError("The profile of the graded interface is linear or that of pyramids.")
        s["graded"] = {"height": _num(raw.get("graded_height", 100.0), "Height of the graded interface", lo=1, hi=5000),
                       "profile": raw.get("graded_profile", "linear")}
    if not isinstance(raw.get("tstep", False), bool):              # Gate G55
        raise CaseError("A switch of the tandem is on or off.")
    if raw.get("tstep"):
        st = {"v0": _num(raw.get("tstep_v0", 0.0), "Voltage step: from", lo=-1, hi=5), "v1": _num(raw.get("tstep_v1", 1.7), "Voltage step: to", lo=-1, hi=5),
              "t_min": _num(raw.get("tstep_tmin", 1e-6), "Voltage step: first time", lo=1e-9, hi=1e3, strict_lo=True),
              "t_max": _num(raw.get("tstep_tmax", 100.0), "Voltage step: last time", lo=1e-8, hi=1e5),
              "n": _num(raw.get("tstep_n", 41), "Voltage step: times", lo=3, hi=201, integer=True)}
        if st["t_max"] <= st["t_min"]:
            raise CaseError("Voltage step of the tandem: the last time must be after the first.")
        if st["v0"] == st["v1"]:
            raise CaseError("Voltage step of the tandem: the two voltages are equal.")
        s["tstep"] = st
    rv = _num(raw.get("bottom_reverse", 0.0), "Lowest voltage of the bottom cell's curve", lo=-20, hi=0)
    if rv != 0.0:
        if rv > -0.05:
            raise CaseError("The lowest voltage of the bottom cell's curve is 0 (a straight line below 0 V) or −20 to −0.05 V.")
        s["bottom_reverse"] = rv
    s["ic_r"] = _num(raw["ic_r"], "Resistance between the cells", lo=0, hi=1e6)
    s["ic_j0"] = _num(raw["ic_j0"], "Saturation current of the diode between the cells", lo=0, hi=1e6)
    s["ic_n"] = _num(raw["ic_n"], "Ideality of the diode between the cells", lo=0.5, hi=10)
    s["eta"] = _num(raw["eta"], "Collected share of the top cell's radiative recombination", lo=0, hi=1)
    for k in ("stored_charge", "pvk_scans"):
        if not isinstance(raw[k], bool):
            raise CaseError("A switch of the tandem is on or off.")
        s[k] = raw[k]
    s["bottom_shunt"] = _num(raw["bottom_shunt"], "Shunt resistance of the bottom cell", lo=0, hi=1e12)
    s["bottom_breakdown"] = _num(raw["bottom_breakdown"], "Breakdown voltage of the bottom cell", lo=0, hi=1e4)
    s["bottom_m"] = None
    if s["bottom_breakdown"] > 0:
        if raw["bottom_m"] in (None, ""):
            raise CaseError("A breakdown voltage needs Miller's exponent of the bottom cell's junction (a measured value; the program has no default).")
        s["bottom_m"] = _num(raw["bottom_m"], "Miller's exponent", lo=1, hi=20)
    s["bottom_step"] = _num(raw["bottom_step"], "Voltage step of the bottom cell's curve", lo=0.001, hi=0.05)
    s["pvk_rate"] = _num(raw["pvk_rate"], "Scan rate", lo=1e-6, hi=1e6) if s["pvk_scans"] else None
    s["pvk_points"] = _num(raw["pvk_points"], "Recorded points of a scan", lo=11, hi=801, integer=True)
    return s


def tandem_settings(case: dict) -> dict:
    """The Tandem tab's settings of a case, checked, with the defaults for anything missing."""
    raw = copy.deepcopy(TANDEM_DEFAULTS)
    raw.update(case.get("tandem") or {})
    if raw["top_model"] not in ("lumped", "perovskite"):
        raise CaseError("The top cell is the two-diode model or the perovskite cell.")
    if raw["top_model"] == "perovskite":
        return _pvk_settings(raw)
    s = {"absorptance": _table(raw["absorptance"], "Top cell absorptance"),
         "reflectance": _table(raw["reflectance"], "Top cell reflectance", allow_empty=True),
         "parasitic": _table(raw["parasitic"], "Top cell parasitic absorptance", allow_empty=True)}
    if raw["j01_mode"] not in ("radiative", "given"):
        raise CaseError("The top cell's J01 is given, or found from its band gap and radiative efficiency.")
    s["j01_mode"] = raw["j01_mode"]
    s["j01"] = _num(raw["j01"], "Top cell J01", lo=0, strict_lo=True) if s["j01_mode"] == "given" else None
    s["n_index"] = _num(raw["n_index"], "Top cell refractive index", lo=1, hi=6) if raw["n_index"] not in (None, "") else None
    s["eg"] = _num(raw["eg"], "Top cell band gap", lo=0.5, hi=4.0) if s["j01_mode"] == "radiative" or raw["j01_rad"] == "sq" else None
    s["eta_ext"] = _num(raw["eta_ext"], "Top cell external radiative efficiency", lo=0, strict_lo=True, hi=1) if s["j01_mode"] == "radiative" else None
    if s["j01_mode"] == "radiative" and s["n_index"] is None:
        raise CaseError("A J01 from the band gap needs the top cell's refractive index.")
    if raw["j01_rad"] not in ("absorptance", "sq"):
        raise CaseError("The radiative J01 comes from the absorptance table or from a step at the band gap.")
    s["j01_rad"] = raw["j01_rad"]
    s["j02"] = _num(raw["j02"], "Top cell J02", lo=0)
    s["n1"] = _num(raw["n1"], "Top cell ideality factor", lo=0.5, hi=4)
    s["rs"] = _num(raw["rs"], "Top cell series resistance", lo=0)
    s["rsh"] = _num(raw["rsh"], "Top cell shunt resistance", lo=0)
    if raw["jsc_mode"] not in ("spectrum", "given"):
        raise CaseError("The top cell's short-circuit current comes from the spectrum or is given.")
    s["jsc_mode"] = raw["jsc_mode"]
    s["jsc"] = _num(raw["jsc"], "Top cell short-circuit current", lo=0) if s["jsc_mode"] == "given" else None
    if not isinstance(raw["coupling"], bool):
        raise CaseError("Luminescent coupling is on or off.")
    s["coupling"] = raw["coupling"]
    s["points"] = _num(raw["points"], "Points of the curve", lo=10, hi=400, integer=True)
    s["top_model"] = "lumped"
    return s


def top_kwargs(s: dict) -> dict:
    """The keyword arguments of the engine's ``TopCell`` of checked settings (the script prints exactly these)."""
    kw = {"absorptance": s["absorptance"], "reflectance": s["reflectance"], "parasitic": s["parasitic"],
          "j02": s["j02"], "n1": s["n1"], "rs": s["rs"], "rsh": math.inf if s["rsh"] == 0 else s["rsh"],
          "n_index": s["n_index"], "j01_rad": s["j01_rad"]}
    if s["j01_mode"] == "given":
        kw["j01"] = s["j01"]
    else:
        kw.update(eg=s["eg"], eta_ext=s["eta_ext"])
    if s["j01_rad"] == "sq" and s["eg"] is not None:
        kw["eg"] = s["eg"]
    if s["jsc_mode"] == "given":
        kw["jsc"] = s["jsc"]
    return kw


def top_cell(s: dict):
    from picaflor.tandem import TopCell
    try:
        return TopCell(**top_kwargs(s)).check()
    except ValueError as e:
        raise CaseError("The top cell is not valid: " + str(e)) from e


def tandem_check(case: dict) -> dict:
    """What the Tandem tab can do with this case: plain statements and whether it can run."""
    items, ok = [], True
    try:
        s = tandem_settings(case)
        if s["top_model"] == "perovskite":
            return _pvk_check(case, s)
        top_cell(s)
        dev = build_device(case)
        if dev.user_generation is not None:
            ok = False
            items.append({"ok": False, "text": "The bottom cell must take its light through the spectrum of the Optics tab (the top cell "
                                               "filters it); Text-Z optics and a generation profile replace that light. Choose the PC3D optics."})
        if (dev.illumination.rear_suns or 0) > 0:
            items.append({"ok": True, "text": "The top cell filters the front light only; the rear light of the case reaches the bottom cell unfiltered."})
    except CaseError as e:
        return {"ok": False, "items": [{"ok": False, "text": str(e)}]}
    if ok:
        items.append({"ok": True, "text": "The bottom cell is the case of the other tabs, under the light that the top cell lets through; "
                                          "the two cells are connected in series at equal current."})
    return {"ok": ok, "items": items}


def spec() -> dict:
    return {"defaults": TANDEM_DEFAULTS, "example_eg": EXAMPLE_EG, "silicon": SILICON}


def job_key(case: dict) -> str:
    import picaflor
    s = tandem_settings(case)
    c = {k: v for k, v in cases.run_part(case).items() if k not in ("tasks", "name", "description")}
    body = {"c": c, "t": {k: v for k, v in s.items() if k != "top_model"} if s["top_model"] == "lumped" else s,     # lumped: the key of earlier releases
            "v": picaflor.__version__, "f": RESULT_FORMAT}
    if s["top_model"] == "perovskite":              # the top cell is the Perovskite tab's: its settings are part of the run
        from . import pvk_tab
        body["p"] = {k: v for k, v in pvk_tab.pvk_settings(case).items() if k not in ("losses", "measurements", "emission", "diffuse")}   # Gates G53, G55: not used here
    return fingerprint(body) + "-tandem"


def prepare(case: dict) -> dict:
    chk = tandem_check(case)
    if not chk["ok"]:
        raise CaseError(" ".join(i["text"] for i in chk["items"] if not i["ok"]))
    return {"case": case}


def _f(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def run_tandem(case: dict, emit=lambda *a, **k: None, run_dir=None) -> dict:
    """The tandem light I–V of the case and its parts, from the engine."""
    import picaflor
    from picaflor.tandem import Tandem
    t0 = time.perf_counter()
    prepare(case)
    s = tandem_settings(case)
    if s["top_model"] == "perovskite":
        return run_pvk_tandem(case, emit)
    top = top_cell(s)
    dev = build_device(case)
    caught = []
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        emit("step", name="Bottom cell under the top cell (contact-mode sweep)", state="running")
        t1 = time.perf_counter()
        td = Tandem(dev, top, coupling=s["coupling"], numerics=numerics_of(case))
        iv = td.light_iv(n_points=s["points"])
        emit("step", name="Bottom cell under the top cell (contact-mode sweep)", state="done", seconds=time.perf_counter() - t1)
        caught += [str(w.message) for w in wl]
    tj = td.junction()
    bt = iv.bottom
    lam = np.linspace(300.0, 1200.0, 181)
    jsc_bottom = float(bt.j[np.argmin(np.abs(bt.v))]) if bt.v[0] <= 0 <= bt.v[-1] else None
    jsc_bottom = float(bt.p(0.0)) if bt.v[0] <= 0.0 <= bt.v[-1] else jsc_bottom
    voc_top = float(tj.v(0.0))
    voc_bottom = float(bt.v_of_j(0.0))
    res = {"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "settings": s,
           "tandem": {"voc": _f(iv.voc), "jsc": _f(iv.jsc), "pmax": _f(iv.pmax), "ff": _f(iv.ff), "efficiency": _f(iv.efficiency),
                      "illumination_power": _f(iv.illumination_power)},
           "curve": {"v": [float(r[0]) for r in iv.curve], "j": [float(r[1]) for r in iv.curve], "v_top": [float(r[2]) for r in iv.curve],
                     "v_bottom": [float(r[3]) for r in iv.curve], "j_lc": [float(r[4]) for r in iv.curve]},
           "top": {"jsc": _f(iv.jsc_top), "j01": _f(iv.j01_top), "j01_rad": _f(iv.j01r_top), "eta_lc": _f(iv.eta_lc), "voc": _f(voc_top)},
           "bottom": {"v": bt.v.tolist(), "j": bt.j.tolist(), "jsc": _f(jsc_bottom), "voc": _f(voc_bottom),
                      "unconverged": int(sum(1 for r in iv.bottom_results if not getattr(r, "converged", True)))},
           "optics": {"lam": lam.tolist(), "transmission": [float(top.transmission(l)) for l in lam],
                      "absorptance": [float(v) for v in np.interp(lam, *np.array(s["absorptance"]).T, left=0, right=0)]}}
    if res["bottom"]["jsc"] is not None and res["top"]["jsc"] is not None:
        res["limiting"] = "top" if res["top"]["jsc"] < res["bottom"]["jsc"] else "bottom"
        res["mismatch"] = _f(res["top"]["jsc"] - res["bottom"]["jsc"])
    if res["tandem"]["jsc"] is None:
        caught.append(NO_JSC)
    if res["bottom"]["unconverged"]:
        caught.append("%d point(s) of the bottom cell's sweep did not converge." % res["bottom"]["unconverged"])
    res["warnings"] = sorted(set(caught))
    res["seconds"] = time.perf_counter() - t0
    return res


def export_script(case: dict) -> str:
    """A Python script that makes the tandem with the public picaflor functions and prints the job's numbers."""
    prepare(case)
    s = tandem_settings(case)
    if s["top_model"] == "perovskite":
        return _pvk_script(case, s)
    L = cases.script_head(case)
    a = L.append
    L[0] = '"""Two-terminal tandem of the case "%s" made in the picaflor interface (Tandem tab): a lumped top cell over this cell."""' % (
        str(case.get("name", "")).replace('"', "'"))
    a("")
    a("import math")
    a("from picaflor.tandem import TopCell, Tandem")
    kw = top_kwargs(s)
    a("top = TopCell(" + ", ".join("%s=%r" % (k, v) if not (isinstance(v, float) and math.isinf(v)) else "%s=math.inf" % k for k, v in kw.items()) + ").check()")
    a("td = Tandem(dev, top, coupling=%r, numerics=numerics)" % s["coupling"])
    a("iv = td.light_iv(n_points=%d)" % s["points"])
    a("for k in ('voc', 'jsc', 'pmax', 'ff', 'efficiency', 'jsc_top', 'j01_top', 'j01r_top', 'eta_lc'):")
    a("    print('tandem', k, repr(float(getattr(iv, k))))")
    a("for row in iv.curve:")
    a("    print('curve', *[repr(float(x)) for x in row])")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- the perovskite top cell (Gate GP2)
def _pvk_check(case: dict, s: dict) -> dict:
    from . import pvk_tab
    items = []
    chk = pvk_tab.pvk_check(case)
    if not chk["ok"]:
        return {"ok": False, "items": [{"ok": False, "text": "The cell of the Perovskite tab: " + i["text"]} for i in chk["items"] if not i["ok"]]}
    p = pvk_tab.pvk_settings(case)
    if p.get("model") == "reduced":                    # Gate G53
        return {"ok": False, "items": [{"ok": False, "text": "The tandem takes the perovskite cell of the stack solver; the Perovskite tab has the "
                                                             "reduced model chosen. Choose the stack solver there."}]}
    dev = build_device(case)
    if dev.user_generation is not None:
        return {"ok": False, "items": [{"ok": False, "text": "The bottom cell must take its light through the spectrum of the Optics tab (the top cell "
                                                             "filters it); Text-Z optics and a generation profile replace that light. Choose the PC3D optics."}]}
    if s["pvk_optics"] == "stack":
        lo, hi = pvk_tab.covered_range(p, extra=(SILICON,))
        if p["glass"]:
            if s["texture"] != "planar":
                return {"ok": False, "items": [{"ok": False, "text": "Pyramids are not available with the glass of the Perovskite tab's optical layers; switch the glass off there."}]}
            if s.get("front_internal"):
                return {"ok": False, "items": [{"ok": False, "text": "The silicon's front reflectances under the top cell are not available with the glass of the Perovskite tab's optical layers; switch the glass off there, or this option."}]}
        items.append({"ok": True, "text": "Optics: the optical layers of the Perovskite tab on silicon, by transfer matrices, at the wavelengths of the case's "
                                          "spectrum table between %g and %g nm (where every optical table has values); the generation in the perovskite "
                                          "and the light that enters the silicon both come from it." % (lo, hi)})
        if p["light"] != "tmm":
            items.append({"ok": True, "text": "The Perovskite tab uses a Beer-Lambert profile for the cell on its own; in the tandem the optical layers listed there are used instead."})
    else:
        items.append({"ok": True, "text": "Optics: the generation of the Perovskite tab as it is, and the transmission table for the light that reaches the case."})
    items.append({"ok": True, "text": "The perovskite cell is solved in one dimension with its mobile ions; the case is solved as in the other tabs, under the "
                                      "light the top cell lets through, and enters as its current-voltage curve. The cells are in series at equal current."})
    if (dev.illumination.rear_suns or 0) > 0:
        items.append({"ok": True, "text": "The top cell filters the front light only; the rear light of the case reaches the bottom cell unfiltered."})
    return {"ok": True, "items": items}


def _pvk_parts(case: dict, s: dict):
    """The engine's objects of the tandem with the perovskite top cell: (stack, optics or None, arguments of the bottom curve,
    arguments of the tandem, warnings)."""
    from picaflor.pvk import materials
    from picaflor.pvk.tandem import Interconnect, tandem_optics
    from . import pvk_tab
    p = pvk_tab.pvk_settings(case)
    dev = build_device(case)
    caught, optics = [], None
    coupling = s["eta"]
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        if s["pvk_optics"] == "stack":
            lay, glass = pvk_tab.optical_layers(p)
            try:
                optics = tandem_optics(lay, p["optical_absorber"] - 1, dev, materials.material(SILICON), through=p["through"], superstrate=glass,
                                       texture=texture_arg(s["texture"]), **textured_kwargs(s, p))
            except ValueError as e:
                raise CaseError("The optical stack is not valid: " + str(e)) from e
            top, w = pvk_tab.stack(p, optics.generation)
            bottom_kw = dict(transmission=optics.transmission, front_transmission=100.0)
            af = optics.area_factor
            try:
                if s.get("front_internal"):                       # Gate G50
                    bottom_kw["front_internal"] = optics.front_internal(dev)
                if s.get("eta_mode") == "optics":
                    coupling = optics.coupling_profile(top, collection=s["collection"])
            except ValueError as e:
                raise CaseError(str(e)) from e
        else:
            top, w = pvk_tab.stack(p)
            bottom_kw = dict(transmission=s["pvk_transmission"])
            af = 1.0
        caught += w + [str(x.message) for x in wl]
    if s.get("bottom_reverse"):
        bottom_kw["reverse"] = s["bottom_reverse"]
    bottom_kw.update(step=s["bottom_step"], stored_charge=s["stored_charge"], shunt=s["bottom_shunt"] or None,
                     breakdown=s["bottom_breakdown"] or None, breakdown_exponent=s["bottom_m"], numerics=numerics_of(case))
    try:
        ic = Interconnect(resistance=s["ic_r"], j0=s["ic_j0"] or None, ideality=s["ic_n"])
    except ValueError as e:
        raise CaseError(str(e)) from e
    return top, optics, dev, bottom_kw, dict(interconnect=ic, coupling=coupling, area_factor=af), caught


def member_thicknesses(d_cm, width_pct, members):
    """The thicknesses (cm) of a layer whose thickness varies: ``members`` values spread evenly from d (1 − w) to d (1 + w)."""
    return [float(d_cm * (1.0 + width_pct / 100.0 * u)) for u in np.linspace(-1.0, 1.0, int(members))]


def textured_kwargs(s, p):
    """The engine's ``thickness_average`` and ``graded`` arguments of :func:`picaflor.pvk.tandem.tandem_optics` for the tab's
    settings (empty when neither is on)."""
    kw = {}
    tv = s.get("thickness_var")
    if tv:
        if tv["layer"] > len(p["optical"]):
            raise CaseError("The layer whose thickness varies is line %d, but the Perovskite tab has %d optical layers." % (tv["layer"], len(p["optical"])))
        kw["thickness_average"] = {tv["layer"] - 1: member_thicknesses(p["optical"][tv["layer"] - 1][1] * 1e-7, tv["width"], tv["members"])}
    g = s.get("graded")
    if g:
        from picaflor.pvk.tandem import GradedInterface
        kw["graded"] = GradedInterface(g["height"] * 1e-7, profile=g["profile"])
    return kw


def _textured_script(s, p):
    out = ""
    tv = s.get("thickness_var")
    if tv:
        out += ", thickness_average={%d: %r}" % (tv["layer"] - 1, member_thicknesses(p["optical"][tv["layer"] - 1][1] * 1e-7, tv["width"], tv["members"]))
    if s.get("graded"):
        out += ", graded=GradedInterface(%r, profile=%r)" % (s["graded"]["height"] * 1e-7, s["graded"]["profile"])
    return out


def texture_arg(texture):
    """The engine's ``texture`` argument of :func:`picaflor.pvk.tandem.tandem_optics` for the tab's choice."""
    if texture in ("regular", "random"):
        from picaflor.pvk.texture import PyramidTexture
        return PyramidTexture(kind=texture)
    return "pyramids" if texture == "pyramids" else None


def _curve(c):
    return {"v": [float(x) for x in c.V], "j": [float(x) for x in c.J], "v_top": [float(x) for x in c.V_top], "v_bottom": [float(x) for x in c.V_bottom],
            "v_ic": [float(x) for x in c.V_interconnect], "j_lc": [float(x) for x in c.J_coupling]}


def run_pvk_tandem(case: dict, emit=lambda *a, **k: None) -> dict:
    """The tandem of the Perovskite tab's cell on the case, from the engine's ``PVKTandem``."""
    import picaflor
    from picaflor.pvk import PVKSolveError
    from picaflor.pvk.tandem import BottomCurve, PVKTandem
    from picaflor.simulate import Simulation
    t0 = time.perf_counter()
    s = tandem_settings(case)

    def step(name, fn):
        emit("step", name=name, state="running")
        t1 = time.perf_counter()
        out = fn()
        emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
        return out
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        top, optics, dev, bkw, tkw, caught = step("Optics and the perovskite cell", lambda: _pvk_parts(case, s))
        try:
            cu = step("Bottom cell under the top cell (contact-mode sweep)", lambda: BottomCurve.from_device(dev, **bkw))
            tan = PVKTandem(top, cu, **tkw)
            f = step("Stabilised curve of the tandem", lambda: tan.figures())
            fine = step("Stabilised curve, drawn points", lambda: tan.stabilised_iv(np.linspace(0.0, f["Voc"], 41)))
            h = step("Scans at %g V/s" % s["pvk_rate"], lambda: tan.hysteresis(s["pvk_rate"], points=s["pvk_points"])) if s["pvk_scans"] else None
            ts = s.get("tstep")                                     # Gate G55
            tr = step("Voltage step of the tandem", lambda: tan.transient(tstep_times(ts), tstep_voltage(ts))) if ts else None
        except (PVKSolveError, ValueError, FloatingPointError, RuntimeError) as e:
            raise CaseError("The tandem could not be solved: " + str(e)) from e
        caught += [str(w.message) for w in wl]
    pin = Simulation(dev, numerics=numerics_of(case)).illumination_power            # the light on the tandem, before the top cell
    mpp = f["mpp"]
    voc_top = float(f["open_circuit"].V_top)
    res = {"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "settings": s,
           "tandem": {"voc": _f(f["Voc"]), "jsc": _f(f["Jsc"]), "pmax": _f(f["Pmax"]), "ff": _f(f["FF"]),
                      "efficiency": _f(100.0 * f["Pmax"] / pin) if pin else None, "illumination_power": _f(pin),
                      "vmpp": _f(mpp.V), "jmpp": _f(mpp.J)},
           "curve": _curve(fine),
           "top": {"jsc": _f(f["Jsc_top"]), "voc": _f(voc_top), "v_mpp": _f(mpp.V_top), "area_factor": _f(tkw["area_factor"]),
                   "generation_current": _f(tan.qG),
                   "eta": _f(getattr(tkw["coupling"], "eta", tkw["coupling"]))},
           "bottom": {"v": [float(x) for x in cu.V], "j": [float(x) for x in cu.J], "jsc": _f(f["Jsc_bottom"]), "voc": _f(f["open_circuit"].V_bottom),
                      "v_mpp": _f(mpp.V_bottom), "charge": [float(x) for x in cu.charge] if cu.charge is not None else None,
                      "unconverged": int(sum(1 for r in (cu.results or []) if not getattr(r, "converged", True)))},
           "limiting": f["limiting"], "mismatch": _f(f["Jsc_top"] - f["Jsc_bottom"])}
    if optics is not None:
        res["optics"] = {"lam": [float(x) for x in optics.lam], "transmission": [float(x) for x in optics.T], "reflectance": [float(x) for x in optics.R],
                         "absorptance": [float(x) for x in optics.A[[i for i, n in enumerate(optics.names)][_absorber_row(case)]]],
                         "balance": {k: float(v) for k, v in optics.currents().items()}}
    else:
        lam = np.linspace(300.0, 1200.0, 181)
        tab = np.array(s["pvk_transmission"])
        res["optics"] = {"lam": lam.tolist(), "transmission": np.interp(lam, tab[:, 0], tab[:, 1], left=0.0, right=0.0).tolist()}
    if h is not None:
        res["scans"] = {"rate": float(h["rate"]), "v_max": float(h["v_max"]), "hi": _f(h["HI"])}
        for k in ("forward", "reverse"):
            sc, fg = h[k], h["figures_" + k]
            res["scans"][k] = dict(_curve(sc), t=[float(x) for x in sc.t], steps=int(sc.steps),
                                   j_storage=[float(x) for x in sc.J_storage] if sc.J_storage is not None else None,
                                   figures={q.lower(): _f(fg.get(q)) for q in ("Jsc", "Voc", "Pmax", "FF")})
    if tr is not None:                                      # Gate G55
        res["tstep"] = dict(_curve(tr), t=[float(x) for x in tr.t], steps=int(tr.steps), v0=ts["v0"], v1=ts["v1"])
    fi = bkw.get("front_internal")
    if fi is not None:
        res["front_internal"] = {"lam": [float(x) for x in fi.lam], "specular": [float(x) for x in fi.specular], "diffuse": [float(x) for x in fi.diffuse],
                                 "spec": float(fi.spec), "diff": float(fi.diff), "angle": float(fi.angle)}
    cp = tkw["coupling"]
    if not isinstance(cp, (int, float)):
        es = cp.shares
        res["coupling"] = {"z_nm": [float(x) * 1e7 for x in es.z], "into_silicon": [float(cp.collection * x) for x in es.below],
                           "eta": float(cp.eta), "front": float(cp.front), "collection": float(cp.collection)}
    if res["bottom"]["unconverged"]:
        caught.append("%d point(s) of the bottom cell's sweep did not converge." % res["bottom"]["unconverged"])
    res["warnings"] = sorted(set(caught))
    res["seconds"] = time.perf_counter() - t0
    return res


def tstep_times(ts):
    """The output times (s) of the tandem's voltage step: ``n`` log-spaced from ``t_min`` to ``t_max``."""
    return np.logspace(math.log10(ts["t_min"]), math.log10(ts["t_max"]), int(ts["n"]))


def tstep_voltage(ts):
    """The tandem voltage in time: V0 up to t = 0 (the stabilised start), V1 after."""
    v0, v1 = float(ts["v0"]), float(ts["v1"])
    return lambda t: v0 if t <= 0 else v1


def _absorber_row(case):
    """The row of the perovskite in the optics' layer list (the list runs in the order the light meets the layers)."""
    from . import pvk_tab
    p = pvk_tab.pvk_settings(case)
    k = p["optical_absorber"] - 1
    return k if p["through"] == "ETL" else len(p["optical"]) - 1 - k


def _pvk_script(case: dict, s: dict) -> str:
    from . import pvk_tab
    p = pvk_tab.pvk_settings(case)
    L = cases.script_head(case)
    a = L.append
    L[0] = '"""Two-terminal tandem of the case "%s" made in the picaflor interface (Tandem tab): the perovskite cell of the Perovskite tab over this cell."""' % (
        str(case.get("name", "")).replace('"', "'"))
    a("")
    a("import numpy as np")
    a("from picaflor.pvk.tandem import BottomCurve, Interconnect, PVKTandem, tandem_optics")
    body = pvk_tab.script_lines(p, name="top")
    if s["pvk_optics"] == "stack":
        body = [ln for ln in body if not ln.startswith(("generation = ", "lam, phi", "keep = "))]
        if p["light"] == "beer":                      # the optical layers are not in the lines of a Beer-Lambert cell
            k = [i for i, ln in enumerate(body) if ln.startswith("device = ")][0]
            body[k:k] = ["layers = [" + ", ".join("OpticalLayer(%r, materials.material(%r), name=%r)" % (d * 1e-7, m, m) for m, d in p["optical"]) + "]",
                         "glass = " + ("OpticalLayer(0.1, materials.material('soda_lime_Rubin'), name='glass')" if p["glass"] else "None")]
        k = [i for i, ln in enumerate(body) if ln.startswith("device = ")][0]
        tex = {"regular": "PyramidTexture(kind='regular')", "random": "PyramidTexture(kind='random')"}.get(s["texture"], repr("pyramids" if s["texture"] == "pyramids" else None))
        body[k:k] = (["from picaflor.pvk.texture import PyramidTexture"] if s["texture"] in ("regular", "random") else []) + [
            "optics = tandem_optics(layers, %d, dev, materials.material(%r), through=%r, superstrate=glass, texture=%s%s)" % (
            p["optical_absorber"] - 1, SILICON, p["through"], tex, _textured_script(s, p)), "generation = optics.generation"]
        if s.get("graded"):
            body[k:k] = ["from picaflor.pvk.tandem import GradedInterface"]
        bottom = "transmission=optics.transmission, front_transmission=100.0"
        if s.get("front_internal"):
            body.append("fi = optics.front_internal(dev)")
            body.append("print('front internal', repr(float(fi.spec)), repr(float(fi.diff)), repr(float(fi.angle)))")
            bottom += ", front_internal=fi"
        af = "optics.area_factor"
    else:
        bottom = "transmission=%r" % (s["pvk_transmission"],)
        af = "1.0"
    L += body
    if s.get("bottom_reverse"):
        bottom += ", reverse=%r" % s["bottom_reverse"]
    coupling = repr(s["eta"])
    if s.get("eta_mode") == "optics":
        a("coupling = optics.coupling_profile(top, collection=%r)   # the luminescent coupling from the optics" % s["collection"])
        a("print('coupling', repr(float(coupling.eta)), repr(float(coupling.front)))")
        coupling = "coupling"
    a("bottom = BottomCurve.from_device(dev, %s, step=%r, stored_charge=%r, shunt=%r, breakdown=%r, breakdown_exponent=%r, numerics=numerics)" % (
        bottom, s["bottom_step"], s["stored_charge"], s["bottom_shunt"] or None, s["bottom_breakdown"] or None, s["bottom_m"]))
    a("tandem = PVKTandem(top, bottom, interconnect=Interconnect(resistance=%r, j0=%r, ideality=%r), coupling=%s, area_factor=%s)" % (
        s["ic_r"], s["ic_j0"] or None, s["ic_n"], coupling, af))
    a("f = tandem.figures()")
    a("for k in ('Jsc', 'Voc', 'Pmax', 'FF', 'Vmpp', 'Jmpp', 'Jsc_top', 'Jsc_bottom'):")
    a("    print('tandem', k, repr(float(f[k])))")
    a("print('tandem limiting', f['limiting'])")
    a("cu = tandem.stabilised_iv(np.linspace(0.0, f['Voc'], 41))")
    a("for row in zip(cu.V, cu.J, cu.V_top, cu.V_bottom, cu.V_interconnect, cu.J_coupling):")
    a("    print('curve', *[repr(float(x)) for x in row])")
    if s["pvk_scans"]:
        a("h = tandem.hysteresis(%r, points=%d)" % (s["pvk_rate"], s["pvk_points"]))
        a("print('scans HI', repr(float(h['HI'])))")
        a("for branch in ('forward', 'reverse'):")
        a("    for k in ('Jsc', 'Voc', 'Pmax', 'FF'):")
        a("        print(branch, k, repr(float(h['figures_' + branch][k])))")
        a("    for row in zip(h[branch].V, h[branch].J, h[branch].V_top, h[branch].V_bottom):")
        a("        print(branch, 'curve', *[repr(float(x)) for x in row])")
    if s.get("tstep"):                                          # Gate G55
        ts = s["tstep"]
        a("times = np.logspace(%r, %r, %d)" % (math.log10(ts["t_min"]), math.log10(ts["t_max"]), ts["n"]))
        a("tr = tandem.transient(times, lambda t: %r if t <= 0 else %r)   # from the stabilised point at %r V" % (ts["v0"], ts["v1"], ts["v0"]))
        a("for row in zip(tr.t, tr.J, tr.V_top, tr.V_bottom):")
        a("    print('step', *[repr(float(x)) for x in row])")
    return "\n".join(L) + "\n"

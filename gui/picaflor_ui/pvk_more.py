"""The Perovskite tab's measurements, losses, solver options and reduced model (Gate G53, v0.43).

Everything here calls the engine and solves nothing of its own:

* ``solver``: the options of the engine's stack solver ``picaflor.pvk.PVKStack`` (grid, tolerances, the majority carriers
  of the transport layers, the predictor of the time steps, the compiled assembly, the storage of the carriers);
* ``losses``: at the stabilised maximum power point and open-circuit voltage, the state at rest and the engine's
  ``radiative_current``, ``skin_losses`` and ``layer_resistance`` of it;
* ``measurements``: the engine's protocols of ``picaflor.pvk.protocols`` (a preconditioned curve with frozen ions, a voltage
  step, the photovoltage, a light pulse, the impedance);
* ``model = "reduced"``: the engine's reduced model ``picaflor.pvk.PVKSimulation`` (the surface polarisation model) with
  ``picaflor.pvk.standard_analysis``, built from the same inputs.

Each block enters the settings, and so the key of a run, only when it differs from the engine's default or is on, so that
the keys of runs made before stay as they were.
"""
from __future__ import annotations

import math

import numpy as np

from .cases import CaseError, _num

#: the engine's defaults of ``PVKStack(...)`` (its signature), as the page shows them
SOLVER_DEFAULTS = {"nodes": 300, "layer_nodes": 120, "tol": 1e-6, "tol_psi": 1e-9, "max_passes": 80, "majority": "auto",
                   "predictor": "quadratic", "compiled": "auto", "carrier_storage": False}
MAJORITY = ("auto", "solved", "flat")
PREDICTOR = {"quadratic": True, "linear": "linear", "off": False}
COMPILED = {"auto": None, "on": True, "off": False}
REDUCED_DEFAULTS = {"scan_from": "high", "points": 241}
#: the engine's standard analysis draws band diagrams, which need ``PVKSimulation(layers="resolved")`` (its default); the
#: published form with thin layers ("thin") has none, so the page uses the default (entry 106)
REDUCED_LAYERS = "resolved"
SCAN_FROM = ("high", "equilibrium")

#: the measurements, their inputs and defaults (illustrative values of the order the protocols are used with)
MEASURE_DEFAULTS = {
    "frozen": {"on": False, "v_pre": 1.2, "t_pre": 10.0, "light": 1.0},
    "step": {"on": False, "v0": 0.0, "v1": 1.0, "t_min": 1e-6, "t_max": 100.0, "n": 41, "light": 1.0},
    "photovoltage": {"on": False, "mode": "rise", "light": 1.0, "t_min": 1e-6, "t_max": 100.0, "n": 41},
    "pulse": {"on": False, "v": 0.0, "base": 0.1, "level": 1.0, "t1": 1.0, "t2": 2.0, "t_end": 4.0, "n": 80},
    "impedance": {"on": False, "v": "", "light": 1.0, "f_min": 1e-2, "f_max": 1e6, "n": 33},
}
MEASURE_ORDER = ("frozen", "step", "photovoltage", "pulse", "impedance")
MEASURE_NAMES = {"frozen": "Preconditioned curve with frozen ions", "step": "Voltage step", "photovoltage": "Photovoltage",
                 "pulse": "Light pulse", "impedance": "Impedance"}
PV_MODES = ("rise", "decay")
REDUCED_REFUSALS = (
    (lambda s: s["etl_barrier"] is not None or s["htl_barrier"] is not None, "contact barriers (its contacts are ohmic)"),
    (lambda s: s["statistics"] != "boltzmann", "Fermi–Dirac statistics"),
    (lambda s: bool(s["absorber"].get("ion2")), "a second mobile species"),
    (lambda s: bool(s.get("etl_ic") or s.get("htl_ic")), "interface velocities set by the ions"),
    (lambda s: bool(s.get("etl_qf") or s.get("htl_qf")), "fixed charges at the interfaces"),
    (lambda s: bool(s.get("series_r")), "series resistance"),
    (lambda s: bool(s.get("eqe")), "quantum efficiency"),
    (lambda s: bool(s.get("losses")), "losses"),
    (lambda s: bool(s.get("measurements")), "measurements"),
    (lambda s: bool(s.get("solver")), "options of the stack solver"),
    (lambda s: bool(s.get("emission")) or bool(s.get("diffuse")), "emission shares or diffuse reflectance"),
)


def _switch(v, label):
    if not isinstance(v, bool):
        raise CaseError(f"{label} is on or off.")
    return v


def _int(v, label, lo, hi):
    x = _num(v, label, lo=lo, hi=hi)
    if x != int(x):
        raise CaseError(f"{label} is a whole number.")
    return int(x)


def solver_settings(raw) -> dict:
    """The solver options that differ from the engine's defaults (an empty dict: the engine's defaults)."""
    if raw in (None, ""):
        return {}
    if not isinstance(raw, dict):
        raise CaseError("The options of the stack solver are not valid.")
    r = dict(SOLVER_DEFAULTS)
    r.update(raw)
    v = {"nodes": _int(r["nodes"], "Nodes in the perovskite", 50, 2000),
         "layer_nodes": _int(r["layer_nodes"], "Nodes in each transport layer", 20, 1000),
         "tol": _num(r["tol"], "Tolerance of the carriers", lo=1e-12, hi=1e-3),
         "tol_psi": _num(r["tol_psi"], "Tolerance of the potential", lo=1e-12, hi=1e-3),
         "max_passes": _int(r["max_passes"], "Largest number of passes", 10, 1000)}
    if r["majority"] not in MAJORITY:
        raise CaseError("The majority carriers of the transport layers are solved, flat, or chosen by the program.")
    if r["predictor"] not in PREDICTOR:
        raise CaseError("The start of each time step is quadratic, linear or the last state.")
    if r["compiled"] not in COMPILED:
        raise CaseError("The compiled assembly is on, off or chosen by the program.")
    v.update(majority=r["majority"], predictor=r["predictor"], compiled=r["compiled"],
             carrier_storage=_switch(r["carrier_storage"], "The storage of the carriers"))
    return {k: x for k, x in v.items() if x != SOLVER_DEFAULTS[k]}


def solver_kwargs(s: dict) -> dict:
    """The keyword arguments of ``PVKStack`` of the settings (only those that differ from its defaults)."""
    o = s.get("solver") or {}
    kw = {}
    for k in ("nodes", "layer_nodes", "tol", "tol_psi", "max_passes", "carrier_storage"):
        if k in o:
            kw[k] = o[k]
    if "majority" in o:
        kw["majority"] = None if o["majority"] == "auto" else o["majority"]
    if "predictor" in o:
        kw["predictor"] = PREDICTOR[o["predictor"]]
    if "compiled" in o:
        kw["compiled"] = COMPILED[o["compiled"]]
    return kw


def _times(m, label):
    lo = _num(m["t_min"], f"{label}, first time", lo=1e-12, hi=1e6, strict_lo=True)
    hi = _num(m["t_max"], f"{label}, last time", lo=1e-12, hi=1e7)
    if not hi > lo:
        raise CaseError(f"{label}: the last time must come after the first.")
    return lo, hi, _int(m["n"], f"{label}, number of times", 2, 400)


def _light(v, label):
    return _num(v, label, lo=0, hi=10)


def _volt(v, label):
    return _num(v, label, lo=-3, hi=3)


def measurement_settings(raw) -> dict:
    """The measurements that are on, checked (an empty dict: none)."""
    if raw in (None, ""):
        return {}
    if not isinstance(raw, dict):
        raise CaseError("The measurements of the perovskite cell are not valid.")
    out = {}
    for k in MEASURE_ORDER:
        m = dict(MEASURE_DEFAULTS[k])
        m.update(raw.get(k) or {})
        if not _switch(m["on"], MEASURE_NAMES[k]):
            continue
        name = MEASURE_NAMES[k]
        if k == "frozen":
            out[k] = {"v_pre": _volt(m["v_pre"], name + ", preconditioning voltage"),
                      "t_pre": _num(m["t_pre"], name + ", preconditioning time", lo=1e-9, hi=1e7, strict_lo=True),
                      "light": _light(m["light"], name + ", light")}
        elif k == "step":
            lo, hi, n = _times(m, name)
            out[k] = {"v0": _volt(m["v0"], name + ", voltage before"), "v1": _volt(m["v1"], name + ", voltage after"),
                      "t_min": lo, "t_max": hi, "n": n, "light": _light(m["light"], name + ", light")}
        elif k == "photovoltage":
            if m["mode"] not in PV_MODES:
                raise CaseError("The photovoltage is its rise (light on) or its decay (light off).")
            lo, hi, n = _times(m, name)
            out[k] = {"mode": m["mode"], "light": _num(m["light"], name + ", light", lo=0, hi=10, strict_lo=True),
                      "t_min": lo, "t_max": hi, "n": n}
        elif k == "pulse":
            d = {"v": _volt(m["v"], name + ", voltage"), "base": _light(m["base"], name + ", bias light"),
                 "level": _light(m["level"], name + ", light of the pulse"),
                 "t1": _num(m["t1"], name + ", start", lo=0, hi=1e7, strict_lo=True),
                 "t2": _num(m["t2"], name + ", end", lo=0, hi=1e7, strict_lo=True),
                 "t_end": _num(m["t_end"], name + ", last time", lo=0, hi=1e7, strict_lo=True),
                 "n": _int(m["n"], name + ", number of times", 2, 400)}
            if not d["t1"] < d["t2"] < d["t_end"]:
                raise CaseError(f"{name}: the pulse starts, then ends, before the last time.")
            if d["level"] == d["base"]:
                raise CaseError(f"{name}: the light of the pulse is the bias light.")
            out[k] = d
        else:
            v = m["v"]
            f_lo = _num(m["f_min"], name + ", lowest frequency", lo=0, hi=1e9, strict_lo=True)
            f_hi = _num(m["f_max"], name + ", highest frequency", lo=0, hi=1e9, strict_lo=True)
            if not f_hi > f_lo:
                raise CaseError(f"{name}: the highest frequency must lie above the lowest.")
            out[k] = {"v": None if v in (None, "") else _volt(v, name + ", voltage"), "light": _light(m["light"], name + ", light"),
                      "f_min": f_lo, "f_max": f_hi, "n": _int(m["n"], name + ", number of frequencies", 2, 400)}
    return out


def reduced_settings(raw) -> dict:
    r = dict(REDUCED_DEFAULTS)
    r.update(raw or {})
    if r.get("layers", REDUCED_LAYERS) != REDUCED_LAYERS:
        raise CaseError("The reduced model is solved with its boundary layers resolved: the thin form as published has no band diagram.")
    if r["scan_from"] not in SCAN_FROM:
        raise CaseError("The scans of the reduced model start just above the open-circuit voltage or from the state at 0 V.")
    return {"scan_from": r["scan_from"], "points": _int(r["points"], "Points of each scan", 11, 2001)}


def more_settings(raw: dict, s: dict) -> None:
    """Add the checked blocks of Gate G53 to the settings ``s`` (in place), each only when it is on or differs from the
    engine's default."""
    sv = solver_settings(raw.get("solver"))
    if sv:
        s["solver"] = sv
    if _switch(raw.get("losses", False), "The losses"):
        s["losses"] = True
    ms = measurement_settings(raw.get("measurements"))
    if ms:
        s["measurements"] = ms
    for k, label in (("emission", "The emission shares"), ("diffuse", "The diffuse reflectance")):     # Gate G55
        if _switch(raw.get(k, False), label):
            a_row = s["optical"][s["optical_absorber"] - 1][1]          # they come from the table of optical layers, used or not for the light
            if abs(a_row - s["absorber"]["thickness"]) > 1e-6 * s["absorber"]["thickness"]:
                raise CaseError(f"{label} come from the table of optical layers: give its perovskite row the thickness of the perovskite ({s['absorber']['thickness']:g} nm).")
            if k == "diffuse":
                if s["glass"]:
                    raise CaseError("The diffuse reflectance is found without the glass (its formula has no thick front layer): switch the glass off.")
                s[k] = {"step": _num(raw.get("eqe_step", 20.0), "Wavelength step", lo=5, hi=100)}
            else:
                s[k] = True
    model = raw.get("model", "stack")
    if model not in ("stack", "reduced"):
        raise CaseError("The model of the perovskite cell is the stack solver or the reduced model.")
    if model == "reduced":
        bad = [w for f, w in REDUCED_REFUSALS if f(s)]
        if bad:
            raise CaseError("The reduced model does not have " + "; ".join(bad) + ". Take them off, or choose the stack solver.")
        s["model"] = "reduced"
        s["reduced"] = reduced_settings(raw.get("reduced"))
    if s.get("solver", {}).get("majority") == "solved":
        for side in ("etl", "htl"):
            if not s[side]["mu_major"] > 0:
                raise CaseError("Solving the majority carriers of the transport layers needs a majority-carrier mobility in both.")


# ---------------------------------------------------------------- the reduced model
def reduced_device(s: dict, kw: dict, gen):
    """The engine's ``PVKDevice`` of the reduced model from the tab's inputs: each transport layer's majority band (the
    ETL's conduction band, the HTL's valence band) with its density of states, the other band only drawn."""
    from picaflor.pvk import InterfaceRecombination, Perovskite, PVKDevice, TransportLayer
    e, h, nm = s["etl"], s["htl"], 1e-7
    etl = TransportLayer(thickness=e["thickness"] * nm, eps_r=e["eps"], doping=e["doping"], dos=e["nc"], band_edge=e["ec"], other_band_edge=e["ev"])
    htl = TransportLayer(thickness=h["thickness"] * nm, eps_r=h["eps"], doping=h["doping"], dos=h["nv"], band_edge=h["ev"], other_band_edge=h["ec"])
    rec = {k: interface_law(v) for k, v in kw["recombination"].items()}
    try:
        return PVKDevice(etl, Perovskite(**kw["absorber"]), htl, temperature=s["temperature"], generation=gen,
                         recombination_etl=rec["etl"], recombination_htl=rec["htl"])
    except (ValueError, TypeError) as e:
        raise CaseError("The perovskite cell is not valid for the reduced model: " + str(e)) from e


def reduced_kwargs(s: dict) -> dict:
    """The tab's inputs as the reduced model's layers (for the script)."""
    e, h, nm = s["etl"], s["htl"], 1e-7
    return {"etl": dict(thickness=e["thickness"] * nm, eps_r=e["eps"], doping=e["doping"], dos=e["nc"], band_edge=e["ec"], other_band_edge=e["ev"]),
            "htl": dict(thickness=h["thickness"] * nm, eps_r=h["eps"], doping=h["doping"], dos=h["nv"], band_edge=h["ev"], other_band_edge=h["ec"])}


def reduced_result(s: dict, kw: dict, gen):
    """``standard_analysis`` of the engine's reduced model of the settings, and the warnings of building it."""
    import warnings
    from picaflor.pvk import PVKSimulation, standard_analysis
    rd = s["reduced"]
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        try:
            sim = PVKSimulation(reduced_device(s, kw, gen))
            r = standard_analysis(sim, rate=s["scan_rate"] if s["scans"] else None, step=s["step"], points=rd["points"],
                                  scan_from=rd["scan_from"], v_max=s["v_max"])
        except (ValueError, FloatingPointError, ArithmeticError) as e:
            raise CaseError("The reduced model could not solve the cell: " + str(e)) from e
    return sim, r, wl


# ---------------------------------------------------------------- losses
def losses_at(st, V):
    """The engine's losses of the state at rest at V."""
    q = st.rest(float(V))
    rad = float(st.radiative_current(q.n, q.p))
    se, sh = (float(x) for x in st.skin_losses(q))
    re_, rh = (float(x) for x in st.layer_resistance(q))
    return {"v": float(V), "j": float(q.J), "radiative": rad, "skin_etl": se, "skin_htl": sh, "r_etl": re_, "r_htl": rh}


def losses(st, r, j_gen):
    """At the stabilised maximum power point and at the stabilised open-circuit voltage; the rest (recombination through
    defects in the bulk and at the interfaces) as the difference of the generation current and the others."""
    f = r.figures
    out = {"generation": float(j_gen)}
    for name, key in (("mpp", "Vmpp"), ("voc", "Voc")):
        V = f.get(key)
        if V is None or not math.isfinite(float(V)):
            continue
        d = losses_at(st, V)
        d["rest"] = j_gen - d["j"] - d["radiative"] - d["skin_etl"] - d["skin_htl"]
        out[name] = d
    return out


# ---------------------------------------------------------------- measurements
def log_times(t_min, t_max, n):
    return np.logspace(math.log10(t_min), math.log10(t_max), int(n))


def pulse_times(m):
    return np.linspace(m["t_end"] / m["n"], m["t_end"], int(m["n"]))


class PulseLight:
    """The light of the pulse: ``base`` before t1 and after t2, ``level`` between (a picklable function of t)."""

    def __init__(self, base, level, t1, t2):
        self.base, self.level, self.t1, self.t2 = base, level, t1, t2

    def __call__(self, t):
        return self.level if self.t1 <= t < self.t2 else self.base


def frequencies(m):
    return np.logspace(math.log10(m["f_min"]), math.log10(m["f_max"]), int(m["n"]))


def _tr(tr):
    out = {"t": [float(x) for x in tr.t], "v": [float(x) for x in tr.V], "j": [float(x) for x in tr.J],
           "number": [float(x) for x in tr.number], "steps": int(tr.steps)}
    if tr.number2 is not None:
        out["number2"] = [float(x) for x in tr.number2]
    return out


def measure(st, s: dict, r, emit=lambda *a, **k: None):
    """Each measurement that is on, from the engine's protocols."""
    import time
    from picaflor.pvk import protocols as P
    from picaflor.pvk.simulate import iv_figures
    out = {}
    for k, m in (s.get("measurements") or {}).items():
        name = MEASURE_NAMES[k]
        emit("step", name=name, state="running")
        t0 = time.perf_counter()
        if k == "frozen":
            pre = P.precondition(st, m["v_pre"], m["t_pre"], illumination=m["light"])
            V = [float(v) for v in r.stabilised.V]
            pts = st.frozen_iv(V, pre.vacancies, m["light"])
            j = [float(p.J) for p in pts]
            d = {"v": V, "j": j, "figures": {kk.lower(): (float(x) if x is not None and math.isfinite(float(x)) else None)
                                             for kk, x in iv_figures(V, j).items() if kk in ("Jsc", "Voc", "Pmax", "FF", "Vmpp", "Jmpp")}}
        elif k == "step":
            d = _tr(P.voltage_step(st, m["v0"], m["v1"], log_times(m["t_min"], m["t_max"], m["n"]), illumination=m["light"]))
        elif k == "photovoltage":
            times = log_times(m["t_min"], m["t_max"], m["n"])
            if m["mode"] == "rise":
                d = _tr(P.photovoltage(st, times, m["light"]))
            else:
                voc = r.figures.get("Voc")
                if voc is None:
                    raise CaseError("The decay of the photovoltage starts at the open-circuit voltage, and none was found.")
                start = st.rest(float(voc), illumination=m["light"])
                d = _tr(P.photovoltage(st, times, 0.0, start=start))
                d["v_start"] = float(voc)
        elif k == "pulse":
            light = PulseLight(m["base"], m["level"], m["t1"], m["t2"])
            d = _tr(P.transient(st, pulse_times(m), m["v"], illumination=light, start=st.rest(m["v"], illumination=m["base"]),
                                jumps=(m["t1"], m["t2"])))
        else:
            V = m["v"]
            if V is None:
                V = r.figures.get("Voc")
                if V is None:
                    raise CaseError("The impedance is taken at the open-circuit voltage when no voltage is given, and none was found.")
            state = st.rest(float(V), illumination=m["light"])
            z = P.impedance(st, state, frequencies(m))
            d = {"v": float(V), "f": [float(x) for x in z.f], "z_re": [float(x) for x in z.Z.real], "z_im": [float(x) for x in z.Z.imag],
                 "y_re": [float(x) for x in z.Y.real], "y_im": [float(x) for x in z.Y.imag],
                 "capacitance": [float(y.imag / (2 * math.pi * f)) for y, f in zip(z.Y, z.f)],
                 "parts": {p: {"re": [float(x) for x in z.parts[p].real], "im": [float(x) for x in z.parts[p].imag]}
                           for p in ("carriers", "ions", "displacement")}}
        d["seconds"] = time.perf_counter() - t0
        emit("step", name=name, state="done", seconds=d["seconds"])
        out[k] = d
    return out


# ---------------------------------------------------------------- Gate G56: interface velocities set by the ions (IonCoupling)
IC_DEFAULTS = {"species": "vacancy", "form": "power", "gamma": 1.0, "beta": 0.5, "applies": "both", "width": "node", "width_nm": 5.0,
               "v_min": "", "v_max": ""}
IC_APPLIES = {"both": ("v_n", "v_p"), "v_n": ("v_n",), "v_p": ("v_p",)}
IC_NEEDS = ("Interface velocities set by the ions need the coupled solver of states at rest: the majority carriers of the "
            "transport layers solved (Model and solver) or Fermi–Dirac statistics.")


def coupling_settings(raw: dict, s: dict) -> None:
    """``s["etl_ic"]``, ``s["htl_ic"]``: the arguments of the engine's ``IonCoupling`` of each interface whose switch is on
    (absent when off, so the keys of 0.45 stay)."""
    for side, who in (("etl", "ETL"), ("htl", "HTL")):
        if not _switch(raw.get(side + "_ic", False), f"The velocities set by the ions at the {who}"):
            continue
        r = dict(IC_DEFAULTS)
        r.update({k[len(side) + 4:]: v for k, v in raw.items() if k.startswith(side + "_ic_")})
        if s[side + "_vn"] <= 0:
            raise CaseError(f"Velocities set by the ions at the {who} need recombination there (both velocities above 0).")
        if r["species"] not in ("vacancy", "second"):
            raise CaseError("The velocities follow the vacancies or the second species.")
        if r["species"] == "second" and not s["absorber"].get("ion2"):
            raise CaseError(f"Velocities set by the second species at the {who} need the second species switched on (Perovskite layer).")
        kw = {"species": r["species"]}
        if r["form"] == "power":
            kw.update(form="power", gamma=_num(r["gamma"], f"Exponent γ at the {who}", lo=-10, hi=10))
        elif r["form"] == "linear":
            kw.update(form="linear", beta=_num(r["beta"], f"Slope β at the {who}", lo=-10, hi=10))
        else:
            raise CaseError("The velocities follow a power or a linear law of the ions' density.")
        if r["applies"] not in IC_APPLIES:
            raise CaseError("The ions set both velocities, the electrons' or the holes'.")
        kw["applies_to"] = IC_APPLIES[r["applies"]]
        if r["width"] == "nm":
            w = _num(r["width_nm"], f"Width at the {who}", lo=0, hi=s["absorber"]["thickness"], strict_lo=True)
            if w >= s["absorber"]["thickness"]:
                raise CaseError(f"The width at the {who} must be less than the perovskite's thickness.")
            kw["width"] = w
        elif r["width"] == "debye":
            kw["width"] = "debye"
        elif r["width"] != "node":
            raise CaseError("The ions are taken at the node of the interface, over a width, or over their Debye length.")
        for k, label in (("v_min", "Lowest velocity"), ("v_max", "Highest velocity")):
            if r[k] not in (None, ""):
                kw[k] = _num(r[k], f"{label} at the {who}", lo=0, hi=1e9, strict_lo=True)
        if "v_min" in kw and "v_max" in kw and not kw["v_max"] > kw["v_min"]:
            raise CaseError(f"The highest velocity at the {who} must be above the lowest.")
        s[side + "_ic"] = kw


def coupling_checks(s: dict) -> None:
    """What the engine refuses with a coupling, said before the run (after the solver's and the measurements' settings)."""
    if not (s.get("etl_ic") or s.get("htl_ic")):
        return
    if (s.get("solver") or {}).get("majority") == "flat" and s["statistics"] != "fermi-dirac":
        e = CaseError(IC_NEEDS)
        e.limit = "LP34"
        raise e
    if "impedance" in (s.get("measurements") or {}):
        e = CaseError("The impedance does not take interface velocities set by the ions; switch one of them off.")
        e.limit = "LP34"
        raise e


def interface_law(v):
    """The engine's InterfaceRecombination of a law of ``device_kwargs`` (with its IonCoupling when there is one)."""
    from picaflor.pvk import InterfaceRecombination
    if not v:
        return None
    v = dict(v)
    ic = v.pop("ion_coupling", None)
    if ic is None:
        return InterfaceRecombination(**v)
    from picaflor.pvk import IonCoupling
    return InterfaceRecombination(**v, ion_coupling=IonCoupling(**ic))


def interface_law_text(v):
    """The script's text of ``interface_law(v)``."""
    if not v:
        return "None"
    v = dict(v)
    ic = v.pop("ion_coupling", None)
    t = ", ".join("%s=%r" % (k, x) for k, x in v.items())
    if ic is not None:
        t += ", ion_coupling=IonCoupling(" + ", ".join("%s=%r" % (k, x) for k, x in ic.items()) + ")"
    return "InterfaceRecombination(" + t + ")"


# ---------------------------------------------------------------- Gate G55: the optics of the cell's emission and of diffuse light
def light_side_layers(s, layers):
    """The optical layers from the side of the light (the medium above) to the back, and the row of the perovskite."""
    k = s["optical_absorber"] - 1
    if s["through"] == "ETL":
        return list(layers), k
    return list(layers)[::-1], len(layers) - 1 - k


def emission(s, layers, glass):
    """``picaflor.pvk.optics.emission_shares`` of the perovskite in the stack: air behind the cell, glass (or air) in front,
    band-to-band emission from the perovskite's gap."""
    from picaflor.pvk.optics import emission_shares
    lay, k = light_side_layers(s, layers)
    a = s["absorber"]
    try:
        es = emission_shares(lay, k, s["temperature"], 1.0, n_above=1.0, superstrate=glass, onset=a["ec"] - a["ev"])
    except ValueError as e:
        raise CaseError("The emission shares could not be found: " + str(e)) from e
    return {"z_nm": [float(x) * 1e7 for x in es.z], "front": [float(x) for x in es.above], "back": [float(x) for x in es.below],
            "mean_front": float(es.mean("above")), "mean_back": float(es.mean("below")),
            "lam": [float(x) for x in es.lam], "spectrum": [float(x) for x in es.spectrum]}


def diffuse(s, layers, wavelengths):
    """``picaflor.pvk.optics.hemispherical_reflectance`` of the stack for light from the air in front (cosine-weighted)."""
    from picaflor.pvk.optics import hemispherical_reflectance
    lay, _ = light_side_layers(s, layers)
    R = hemispherical_reflectance(lay, wavelengths, 1.0, 1.0)
    return {"lam": [float(x) for x in wavelengths], "reflectance": [float(x) for x in R]}


# ---------------------------------------------------------------- the script
def script_lines(s: dict) -> list:
    """The lines that print the losses and each measurement (after the stack and ``r`` of the standard result)."""
    L = []
    if s.get("losses"):
        L += ["", "# the losses at the stabilised maximum power point and open-circuit voltage (A/cm2, ohm cm2)",
              "import numpy as np",
              "j_gen = 1.602176634e-19 * float(np.sum(stack.carriers.vol * stack.carriers.G))",
              "for name, key in (('mpp', 'Vmpp'), ('voc', 'Voc')):", "    q = stack.rest(float(r.figures[key]))",
              "    rad = float(stack.radiative_current(q.n, q.p)); se, sh = stack.skin_losses(q); re_, rh = stack.layer_resistance(q)",
              "    print('losses', name, repr(float(q.J)), repr(rad), repr(float(se)), repr(float(sh)), repr(float(re_)), repr(float(rh)),",
              "          repr(j_gen - float(q.J) - rad - float(se) - float(sh)))"]
    if s.get("emission") or s.get("diffuse"):          # Gate G55
        L += ["", "# the optics of the emission and of diffuse light (the table of optical layers, from the side of the light)",
              "from picaflor.pvk import OpticalLayer, materials", "from picaflor.pvk.optics import emission_shares, hemispherical_reflectance",
              "layers_o = [" + ", ".join("OpticalLayer(%r, materials.material(%r), name=%r)" % (d * 1e-7, m, m) for m, d in s["optical"]) + "]",
              "glass_o = " + ("OpticalLayer(0.1, materials.material('soda_lime_Rubin'), name='glass')" if s["glass"] else "None"),
              "lay_l = layers_o if %r == 'ETL' else layers_o[::-1]" % s["through"], "k_l = %d" % light_side_layers(s, list(range(len(s["optical"]))))[1]]
        if s.get("emission"):
            L += ["es = emission_shares(lay_l, k_l, %r, 1.0, n_above=1.0, superstrate=glass_o, onset=%r)" % (s["temperature"], s["absorber"]["ec"] - s["absorber"]["ev"]),
                  "print('emission means', repr(float(es.mean('above'))), repr(float(es.mean('below'))))"]
        if s.get("diffuse"):
            from .pvk_tab import covered_range
            lo, hi = covered_range(s)
            st = s["diffuse"]["step"]
            L += ["import math", "import numpy as np", "lam_d = np.arange(math.ceil(%r / %r) * %r, %r + 1e-9, %r)" % (lo, st, st, hi, st),
                  "for w, r_ in zip(lam_d, hemispherical_reflectance(lay_l, lam_d, 1.0, 1.0)):", "    print('diffuse', repr(float(w)), repr(float(r_)))"]
    ms = s.get("measurements") or {}
    if ms:
        L += ["", "# the measurements (picaflor.pvk.protocols)", "import numpy as np", "from picaflor.pvk import protocols"]
    for k, m in ms.items():
        if k == "frozen":
            L += ["pre = protocols.precondition(stack, %r, %r, illumination=%r)" % (m["v_pre"], m["t_pre"], m["light"]),
                  "frozen = stack.frozen_iv([float(v) for v in r.stabilised.V], pre.vacancies, %r)" % m["light"],
                  "for v, p in zip(r.stabilised.V, frozen):", "    print('frozen', repr(float(v)), repr(float(p.J)))"]
        elif k == "step":
            L += ["times = np.logspace(np.log10(%r), np.log10(%r), %d)" % (m["t_min"], m["t_max"], m["n"]),
                  "tr = protocols.voltage_step(stack, %r, %r, times, illumination=%r)" % (m["v0"], m["v1"], m["light"]),
                  "for t, j in zip(tr.t, tr.J):", "    print('step', repr(float(t)), repr(float(j)))"]
        elif k == "photovoltage":
            L.append("times = np.logspace(np.log10(%r), np.log10(%r), %d)" % (m["t_min"], m["t_max"], m["n"]))
            if m["mode"] == "rise":
                L.append("tr = protocols.photovoltage(stack, times, %r)" % m["light"])
            else:
                L.append("tr = protocols.photovoltage(stack, times, 0.0, start=stack.rest(float(r.figures['Voc']), illumination=%r))" % m["light"])
            L += ["for t, v in zip(tr.t, tr.V):", "    print('photovoltage', repr(float(t)), repr(float(v)))"]
        elif k == "pulse":
            L += ["def light(t):", "    return %r if %r <= t < %r else %r" % (m["level"], m["t1"], m["t2"], m["base"]),
                  "times = np.linspace(%r / %d, %r, %d)" % (m["t_end"], m["n"], m["t_end"], m["n"]),
                  "tr = protocols.transient(stack, times, %r, illumination=light, start=stack.rest(%r, illumination=%r), jumps=(%r, %r))"
                  % (m["v"], m["v"], m["base"], m["t1"], m["t2"]),
                  "for t, j in zip(tr.t, tr.J):", "    print('pulse', repr(float(t)), repr(float(j)))"]
        else:
            V = "float(r.figures['Voc'])" if m["v"] is None else repr(m["v"])
            L += ["freq = np.logspace(np.log10(%r), np.log10(%r), %d)" % (m["f_min"], m["f_max"], m["n"]),
                  "z = protocols.impedance(stack, stack.rest(%s, illumination=%r), freq)" % (V, m["light"]),
                  "for f, Z in zip(z.f, z.Z):", "    print('impedance', repr(float(f)), repr(float(Z.real)), repr(float(Z.imag)))"]
    return L

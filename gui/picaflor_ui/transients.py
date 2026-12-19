"""The Transients tab: photoconductance decay (PCD), transient photovoltage (TPV) and transient photocurrent (TPC) of the
laterally uniform wafer of a case, from the engine's small-signal solver (``picaflor.transient``).

Nothing here solves physics of its own: the wafer is a ``picaflor.solver1d.Device1D`` filled from the case, and the
responses come from ``SmallSignal1D``. The settings live in ``case["transient"]``; they do not change the results of the Run tab.
"""
from __future__ import annotations

import math
import time

import numpy as np

from . import cases
from .cases import CaseError, build_device, fingerprint, numerics_of

#: bumped when the data of a transient result change shape
RESULT_FORMAT = 1

KINDS = ("pcd", "tpv", "tpc")
STEADY = ("none", "case", "uniform")
IDEAL_CONTACT = 1e12                  #: S/cm², as the engine's own checks use for an ideal contact

TRANSIENT_DEFAULTS = {
    "kind": "pcd",
    "steady": "none",          # the steady state under which the step is made: "none" (dark), "case" (the case's light), "uniform"
    "suns": 1.0,               # "case": the case's optical generation times this factor
    "g_uniform": 1e18,         # "uniform": cm⁻³ s⁻¹ through the thickness
    "step_percent": 0.1,       # δG as a share of the steady generation (%)
    "step_dark": 1e15,         # δG (cm⁻³ s⁻¹, uniform) when the steady state is dark
    "front": "average",        # surface of the wafer: the width-weighted average of the columns, or one column "1" to "5"
    "rear": "average",
    "contact_rho": 0.0,        # TPV, TPC: contact resistivity of the full-area contacts, mΩ·cm²; 0 is an ideal contact
    "voltage": 0.0,            # TPC: the contact voltage, V
    "span": "auto",            # "auto": decay_times × the slowest decay time; "manual": t_end_us
    "decay_times": 6.0,
    "t_end_us": 1000.0,
    "steps": 400,
}


def _num(v, label, lo=None, hi=None, integer=False, strict_lo=False):
    return cases._num(v, label, lo=lo, hi=hi, integer=integer, strict_lo=strict_lo)


def transient_settings(case: dict) -> dict:
    """The Transients tab's settings of a case, checked, with the defaults for anything missing."""
    raw = dict(TRANSIENT_DEFAULTS)
    raw.update(case.get("transient") or {})
    s = {}
    if raw["kind"] not in KINDS:
        raise CaseError("The measurement must be photoconductance decay, transient photovoltage or transient photocurrent.")
    s["kind"] = raw["kind"]
    if raw["steady"] not in STEADY:
        raise CaseError("The steady light must be none, the light of the case or a uniform generation.")
    s["steady"] = raw["steady"]
    s["suns"] = _num(raw["suns"], "Light of the case (factor)", lo=0, hi=100, strict_lo=True)
    s["g_uniform"] = _num(raw["g_uniform"], "Uniform generation", lo=1e10, hi=1e24)
    s["step_percent"] = _num(raw["step_percent"], "Size of the step", lo=0, hi=50, strict_lo=True)
    s["step_dark"] = _num(raw["step_dark"], "Size of the step in the dark", lo=1e5, hi=1e24)
    for k, label in (("front", "Front surface"), ("rear", "Rear surface")):
        if str(raw[k]) not in ("average", "1", "2", "3", "4", "5"):
            raise CaseError(f"{label}: choose the average of the columns or one column from 1 to 5.")
        s[k] = str(raw[k])
    s["contact_rho"] = _num(raw["contact_rho"], "Contact resistivity", lo=0, hi=1e6)
    s["voltage"] = _num(raw["voltage"], "Contact voltage", lo=-1.0, hi=2.0)
    if raw["span"] not in ("auto", "manual"):
        raise CaseError("The time span must be automatic or given.")
    s["span"] = raw["span"]
    s["decay_times"] = _num(raw["decay_times"], "Span in decay times", lo=0.5, hi=100)
    s["t_end_us"] = _num(raw["t_end_us"], "Time span", lo=1e-3, hi=1e8, strict_lo=True)
    s["steps"] = _num(raw["steps"], "Time steps", lo=20, hi=4000, integer=True)
    if s["kind"] == "tpv" and s["steady"] == "none":
        raise CaseError("A transient photovoltage needs a steady light: in the dark the open-circuit voltage is zero. Choose the light of the case or a uniform generation.")
    return s


# ---------------------------------------------------------------------------------------------------------- the wafer
def _surface(spec, width_cm, which):
    """J01 (A/cm²), J02 (A/cm²) and Gsh (S/cm²) of one side: the width-weighted average of the columns, or one column."""
    w = np.array([v * 10 * width_cm / 100 if u == "%" else v for v, u in zip(spec.col_widths, spec.col_units)], float)
    if which == "average":
        wt = w / w.sum()
    else:
        wt = np.zeros(len(w)); wt[int(which) - 1] = 1.0
    avg = lambda a: float(np.dot(wt, np.asarray(a[0], float)))
    return {"j01": 1e-15 * avg(spec.jo1), "j02": 1e-9 * avg(spec.jo2), "gsh": 1e-3 * avg(spec.gsh)}


def check_case(case: dict) -> list:
    """The reasons the case cannot be solved here, as plain sentences (empty: it can)."""
    out = []
    if case.get("dimension", "2D") != "2D":
        out.append("The transient solver treats a wafer that is the same everywhere along its surface. This case is 3D; use a plain 2D case.")
    try:
        has_layout = cases.layout_from_case(case) is not None
    except CaseError as e:
        out.append(str(e)); has_layout = False
    if has_layout:
        out.append("This case has a surface layout. The transient solver needs the surface columns of a plain 2D case.")
    return out


def wafer(dev, s):
    """``(Device1D, info)``: the laterally uniform wafer of the (fitted) device with the surfaces of the settings."""
    from picaflor.solver1d import Device1D
    f = dev.fitted()
    fr, rr = _surface(f.front, f.width, s["front"]), _surface(f.rear, f.width, s["rear"])
    g = IDEAL_CONTACT if s["contact_rho"] == 0 else 1.0 / (s["contact_rho"] * 1e-3)
    if f.p_type:
        gc_p, gc_n = (0.0, g), (g, 0.0)             # p-type: holes leave through the rear, electrons through the front
    else:
        gc_p, gc_n = (g, 0.0), (0.0, g)
    d1 = Device1D(height=f.height, doping=f.doping, ni=f.ni, vt=f.vt, dn=f.dn, dp=f.dp, tau_n=f.tau_n, tau_p=f.tau_p, ca=f.ca,
                  j01=(fr["j01"], rr["j01"]), j02=(fr["j02"], rr["j02"]), gsh=(fr["gsh"], rr["gsh"]),
                  gc_p=gc_p, gc_n=gc_n, mz=int(f.harmonics()[2]), physics=f.physics)
    info = {"type": "p" if f.p_type else "n", "doping": abs(f.doping), "height_um": f.height * 1e4, "tau_n_s": f.tau_n, "tau_p_s": f.tau_p,
            "front": fr, "rear": rr, "contact": g, "mz": d1.mz}
    return d1, info


def _generation(case, dev, s, mz):
    """Nodal generation (cm⁻³ s⁻¹) on the wafer's mz + 1 nodes."""
    if s["steady"] == "none":
        return np.zeros(mz + 1)
    if s["steady"] == "uniform":
        return np.full(mz + 1, s["g_uniform"])
    from picaflor.simulate import Simulation
    sim = Simulation(dev, numerics=numerics_of(case))
    g2 = np.asarray(sim._g(sim.gen), float)          # (nx, nz)
    if g2.shape[1] != mz + 1:
        raise CaseError("The depth grid of the optics does not match the wafer's.")
    w = np.ones(g2.shape[0]); w[[0, -1]] = 0.5
    return s["suns"] * (w @ g2) / (g2.shape[0] - 1)


def _step(gen, s):
    """δG: a share of the steady generation, or a uniform value in the dark."""
    if not np.any(gen):
        return np.full(gen.shape, s["step_dark"])
    return s["step_percent"] / 100.0 * gen


def _check_voc_estimate(d1, gen):
    from picaflor.iv import voc_estimate
    from picaflor.solver1d import _trap_avg
    eq = d1.eq
    g_tot = d1.height * _trap_avg(gen)
    return float(voc_estimate(g_tot, sum(d1.j01), eq, d1.height, d1.tau_n, d1.tau_p, d1.ca))


def transient_check(case: dict) -> dict:
    """The panel of statements the tab shows: ``{"ok", "items": [{"ok", "text"}]}``."""
    items = []
    try:
        transient_settings(case)
    except CaseError as e:
        return {"ok": False, "error": str(e), "items": [{"ok": False, "text": str(e)}]}
    bad = check_case(case)
    for t in bad:
        items.append({"ok": False, "text": t})
    if not bad:
        try:
            dev = build_device(case)
            f = dev.fitted()
            items.append({"ok": True, "text": "The wafer of the case: %s-type, %s cm⁻³, %.4g µm thick, a laterally uniform wafer with the surfaces of the case's columns." %
                          ("p" if f.p_type else "n", "%.3g" % abs(f.doping), f.height * 1e4)})
            ph = f.physics
            lacking = [n for n in ("mis_front", "mis_rear", "ms_front", "ms_rear", "tls_front", "tls_rear", "tls_n_front", "tls_n_rear")
                       if getattr(ph, n, ())] + (["contact_rv"] if (getattr(ph, "contact_rv_front", 0) or getattr(ph, "contact_rv_rear", 0)) else [])
            if lacking:
                items.append({"ok": False, "text": "The contact models of this case (%s) are not available for transients." % ", ".join(lacking)})
        except CaseError as e:
            items.append({"ok": False, "text": str(e)})
    return {"ok": all(i["ok"] for i in items), "items": items}


def spec() -> dict:
    return {"defaults": dict(TRANSIENT_DEFAULTS), "kinds": [
        {"id": "pcd", "name": "Photoconductance decay",
         "text": "The wafer without contacts: the light steps down, and the conductance of the wafer decays with the effective lifetime."},
        {"id": "tpv", "name": "Transient photovoltage",
         "text": "The open-circuit cell under steady light: the light steps down and the voltage decays."},
        {"id": "tpc", "name": "Transient photocurrent",
         "text": "The cell held at a contact voltage under steady light: the light steps down and the current decays."}]}


# ---------------------------------------------------------------------------------------------------------- the job
def job_key(case: dict) -> str:
    import picaflor
    s = transient_settings(case)
    c = {k: v for k, v in cases.run_part(case).items() if k not in ("tasks", "name", "description")}
    return fingerprint({"c": c, "t": s, "v": picaflor.__version__, "f": RESULT_FORMAT}) + "-trans"


def prepare(case: dict) -> dict:
    """Check the input of a transient job and return its payload (the key is ``job_key``)."""
    chk = transient_check(case)
    if not chk["ok"]:
        raise CaseError(" ".join(i["text"] for i in chk["items"] if not i["ok"]))
    transient_settings(case)
    return {"case": case}


def _lst(a):
    return [None if not math.isfinite(v) else float(v) for v in np.asarray(a, float).tolist()]


_trapz = getattr(np, "trapezoid", None) or np.trapz


def _steady_av(sol, h):
    from picaflor.solver1d import _trap_avg
    return float(_trap_avg(np.asarray(sol.gamma, float)))


def simulate(case: dict, emit=lambda *a, **k: None):
    """Everything the job computes: ``(settings, device1d, generation, dg, small-signal object, TransientResult, extras)``."""
    from picaflor import transient as T
    s = transient_settings(case)
    dev = build_device(case)
    emit("step", name="Building the wafer", state="running")
    t = time.perf_counter()
    d1, info = wafer(dev, s)
    gen = _generation(case, dev, s, d1.mz)
    dg = _step(gen, s)
    emit("step", name="Building the wafer", state="done", seconds=time.perf_counter() - t)
    emit("step", name="Solving the steady state", state="running")
    t = time.perf_counter()
    v_used = None
    try:
        if s["kind"] == "pcd":
            ss = T.SmallSignal1D(d1, gen, contacts=False)
        elif s["kind"] == "tpv":
            guess = _check_voc_estimate(d1, gen)
            err = None
            ss = None
            for v0 in (guess, 0.65, 0.55, 0.45):
                try:
                    ss = T.SmallSignal1D(d1, gen, voltage=float(v0), open_circuit=True)
                    v_used = float(v0)
                    break
                except RuntimeError as e:
                    err = e
            if ss is None:
                raise err
        else:
            ss = T.SmallSignal1D(d1, gen, voltage=s["voltage"])
            v_used = s["voltage"]
    except ValueError as e:
        raise CaseError("This case cannot be solved for transients: %s" % str(e).replace("SmallSignal1D: ", ""))
    except RuntimeError:
        raise CaseError("The steady state of the wafer did not converge at this light. Try a lower generation.")
    emit("step", name="Solving the steady state", state="done", seconds=time.perf_counter() - t)
    emit("step", name="Following the decay", state="running")
    t = time.perf_counter()
    rates = ss.rates()
    if not len(rates) or not rates[0] > 0:
        raise CaseError("The wafer has no decaying mode at these settings.")
    span = s["decay_times"] / rates[0] if s["span"] == "auto" else s["t_end_us"] * 1e-6
    dt = span / s["steps"]
    res = ss.run(dt, s["steps"], dg)
    emit("step", name="Following the decay", state="done", seconds=time.perf_counter() - t)
    return s, d1, info, gen, dg, ss, res, rates, dt, v_used


def run_transient(case: dict, emit=lambda *a, **k: None, run_dir=None) -> dict:
    import picaflor
    t0 = time.perf_counter()
    s, d1, info, gen, dg, ss, res, rates, dt, v_used = simulate(case, emit)
    h = d1.height
    steady = ss.steady
    out = {"picaflor_version": picaflor.__version__, "settings": s, "wafer": info, "dt": float(dt), "steps": int(s["steps"]),
           "t": _lst(res.t), "dn_av": _lst(res.dn_av), "sigma": _lst(res.sigma), "tau_eff": _lst(res.tau_eff()),
           "v": _lst(res.v), "j": _lst(res.j_p), "rates": _lst(rates[:4]),
           "steady": {"dn_av": _steady_av(steady, h), "g_av": float(np.mean(gen)), "g_tot": float(_trapz(gen, steady.z)),
                      "j_terminal": float(steady.j_terminal), "voltage": float(steady.voltage), "start_voltage": v_used,
                      "voc": float(steady.voc_contacts) if s["kind"] == "tpv" else None},
           "dg_av": float(np.mean(dg))}
    out["seconds"] = time.perf_counter() - t0
    return out


# ---------------------------------------------------------------------------------------------------------- the script
def export_script(case: dict) -> str:
    s = transient_settings(case)
    chk = transient_check(case)
    if not chk["ok"]:
        raise CaseError(" ".join(i["text"] for i in chk["items"] if not i["ok"]))
    dev = build_device(case)
    d1, info = wafer(dev, s)
    L = cases.script_head(case)
    a = L.append
    L[0] = '"""%s of the case "%s" made in the picaflor interface (Transients tab)."""' % (
        {"pcd": "Photoconductance decay", "tpv": "Transient photovoltage", "tpc": "Transient photocurrent"}[s["kind"]], str(case.get("name", "")).replace('"', "'"))
    a("")
    a("from picaflor import transient as T")
    a("from picaflor.solver1d import Device1D")
    a("")
    a("f = dev.fitted()")
    a("dev1d = Device1D(height=%r, doping=%r, ni=%r, vt=%r, dn=%r, dp=%r, tau_n=%r, tau_p=%r, ca=%r," % (
        d1.height, d1.doping, d1.ni, d1.vt, d1.dn, d1.dp, d1.tau_n, d1.tau_p, d1.ca))
    a("                j01=%r, j02=%r, gsh=%r," % (d1.j01, d1.j02, d1.gsh))
    a("                gc_p=%r, gc_n=%r, mz=%d, physics=f.physics)" % (d1.gc_p, d1.gc_n, d1.mz))
    if s["steady"] == "none":
        a("gen = np.zeros(%d)" % (d1.mz + 1))
        a("dg = np.full(%d, %r)" % (d1.mz + 1, s["step_dark"]))
    elif s["steady"] == "uniform":
        a("gen = np.full(%d, %r)" % (d1.mz + 1, s["g_uniform"]))
        a("dg = %r / 100.0 * gen" % s["step_percent"])
    else:
        a("sim = Simulation(dev, numerics=numerics)")
        a("g2 = np.asarray(sim._g(sim.gen), float)")
        a("w = np.ones(g2.shape[0]); w[[0, -1]] = 0.5")
        a("gen = %r * (w @ g2) / (g2.shape[0] - 1)" % s["suns"])
        a("dg = %r / 100.0 * gen" % s["step_percent"])
    if s["kind"] == "pcd":
        a("ss = T.SmallSignal1D(dev1d, gen, contacts=False)")
    elif s["kind"] == "tpv":
        a("ss = None")
        a("from picaflor.iv import voc_estimate")
        a("from picaflor.solver1d import _trap_avg")
        a("guess = float(voc_estimate(dev1d.height * _trap_avg(gen), sum(dev1d.j01), dev1d.eq, dev1d.height, dev1d.tau_n, dev1d.tau_p, dev1d.ca))")
        a("for v0 in (guess, 0.65, 0.55, 0.45):")
        a("    try:")
        a("        ss = T.SmallSignal1D(dev1d, gen, voltage=float(v0), open_circuit=True)")
        a("        break")
        a("    except RuntimeError:")
        a("        pass")
    else:
        a("ss = T.SmallSignal1D(dev1d, gen, voltage=%r)" % s["voltage"])
    a("rates = ss.rates()")
    if s["span"] == "auto":
        a("dt = (%r / rates[0]) / %d" % (s["decay_times"], s["steps"]))
    else:
        a("dt = (%r * 1e-6) / %d" % (s["t_end_us"], s["steps"]))
    a("res = ss.run(dt, %d, dg)" % s["steps"])
    a("print('dt', repr(float(dt)))")
    a("for name, arr in (('t', res.t), ('dn_av', res.dn_av), ('sigma', res.sigma), ('v', res.v), ('j', res.j_p)):")
    a("    for i, x in enumerate(arr):")
    a("        print(name, i, repr(float(x)))")
    a("for i, x in enumerate(res.tau_eff()):")
    a("    print('tau_eff', i, repr(float(x)))")
    a("for i, x in enumerate(rates[:4]):")
    a("    print('rate', i, repr(float(x)))")
    return "\n".join(L) + "\n"

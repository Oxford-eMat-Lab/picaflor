"""Jobs: running picaflor for a case in a separate process, with status, cancel, caching and a run history.

A job is a process started with the "spawn" method (the Windows default), so the server stays responsive and a cancel
ends the process. The worker puts small events on a queue; a thread in the server turns them into the job's status.
"""
from __future__ import annotations

import math

import json
import multiprocessing as mp
import os
import re
import threading
import time
import traceback
import uuid
import warnings
from dataclasses import asdict

import numpy as np

from picaflor.robust import EQEUnavailableError, SolveError

from . import cases, limits
from .cases import CaseError, build_device, fingerprint, numerics_of, tasks_of

#: bumped when the data of a picaflor result or of its fields change shape (16: the options that remove the current maps; Gate G16)
picaflor_RESULT_FORMAT = 16
SCAN_TYPES = {"light_iv": "Light IV", "dark_iv": "Dark IV", "pseudo_iv": "Pseudo IV", "suns_voc": "SunsVoc"}
SWEEP_PATH = re.compile(r"^(device\.[a-z_]+|(front|rear)\.columns\.[0-4]\.[a-z0-9_]+|illumination\.(front_suns|rear_suns)"
                        r"|numerics\.convergence|layout\.params\.[a-z0-9_]+"
                        # the inputs of Gates G30 to G36 (Gate G38): defects, light shapes, Text-Z, two scale factors, the edge zone
                        r"|defects\.(point|line|plane)\.(io|n|x|y|z)"
                        r"|light_shape\.(front|rear)\.(point_x|point_y|point_z|point_diameter|line_peak|line_width)"
                        r"|optics_model\.textz\.(t_ext|n|z0|zinf|zp|theta1_deg)|optics_model\.textz\.basore\.(rf1|rfn|rb1|rbn)"
                        r"|scale\.(bulk_tau|profile_g)"
                        # temperature and free-carrier absorption (Gate G48): the regions' densities, a profile through one
                        # factor, the numbers of the temperature models, the impurities' densities, the solve temperature
                        r"|fca\.(front|rear)\.(ne|nh)|fca\.(front|rear)_by_sheet\.[0-9]+\.[12]|scale\.fca_(front|rear)"
                        r"|physics\.(ni_300|srh_tau_coeff|skin_gamma|skin_ea)|physics\.srh_defects\.[0-9]+\.1|temperature\.t_c"
                        r"|edge_cell\.zone\.(front|rear)\.[0-9]+\.(width|contact|sheet|j01|j02|gsh|transmission)|edge_cell\.zone\.tau_us"
                        # the Perovskite tab's inputs (Gate G58; the list in pvk_sweep.PATH)
                        r"|perovskite\.[a-z0-9_.]+)$")
#: the inputs that are a table, swept through one scalar: the factor multiplies a column of the table (Gate G38)
SCALES = {"scale.bulk_tau": ("physics", "bulk_tau_table", 1, "the lifetimes of the bulk lifetime table"),
          "scale.profile_g": ("optics_model", "profile", None, "the generation of the generation profile"),
          "scale.fca_front": ("fca", "front", None, "the densities of the front region's depth profile"),
          "scale.fca_rear": ("fca", "rear", None, "the densities of the rear region's depth profile")}
#: the numbers of the temperature models (Gate G48): stored in ``case["physics"]``, 0 when the page has not set them
PHYSICS_NUMBERS = ("ni_300", "srh_tau_coeff", "skin_gamma", "skin_ea")


def _f(x):
    """A JSON-safe float (None for None or non-finite)."""
    if x is None:
        return None
    x = float(x)
    return x if np.isfinite(x) else None


# ---------------------------------------------------------------- serialisation of results
def _solution_near_mpp(scan, rs):
    row = scan.table[0]
    target = float(row[0]) + float(row[1]) * rs
    best, dist = None, None
    for s in scan.solutions:
        if s.open_circuit or not s.converged:
            continue
        d = abs(float(s.voltage) - target)
        if dist is None or d < dist:
            best, dist = s, d
    return best


def two_diode_curve(c, n=90):
    """The fitted two-diode curve J(V) of a CircuitModel (A/cm2), from V = 0 to just above Voc, as the model of
    circuit.two_diode_model: J = JL - J01 (exp(vj/Vt) - 1) - J02 (exp(vj/2Vt) - 1) - Gsh vj, vj = V + J Rs."""
    jl, jo1, jo2, gsh, rs = c.jl or 0.0, c.jo1 * 1e-15, c.jo2 * 1e-9, c.gsh * 1e-3, c.rs
    vt = 8.617333262e-5 * (c.temperature + 273.15)
    voc = c.voc or 0.0
    if not (jl > 0 and voc > 0):
        return None
    vs, js = [], []
    for k in range(n + 1):
        v = 1.04 * voc * k / n
        j = jl
        for _ in range(60):                              # Newton on f(J) = J - model(J)
            vj = v + j * rs
            e1, e2 = math.exp(min(vj / vt, 80)), math.exp(min(vj / (2 * vt), 80))
            f = j - (jl - jo1 * (e1 - 1) - jo2 * (e2 - 1) - gsh * vj)
            df = 1 + rs * (jo1 * e1 / vt + jo2 * e2 / (2 * vt) + gsh)
            step = f / df
            j -= step
            if abs(step) < 1e-14:
                break
        vs.append(v)
        js.append(j)
    return {"v": vs, "j": js}


def gui_fit(rows, circuit):
    """The program fit with the default options (relative weights, n2 = 2, Rs fitted) and, as data only (no longer drawn),
    the relative error of the engine's fit on the same points. The engine's fit is not changed."""
    from . import fit
    pts = [(r[0], r[1], r[2]) for r in rows]
    res = fit.run(pts, circuit.temperature)
    if not circuit.voc:
        return None
    k_rms, k_max = fit.rms_relative_of(pts, circuit.temperature, circuit.jl, circuit.jo1 * 1e-15, circuit.jo2 * 1e-9,
                                       circuit.gsh * 1e-3, circuit.rs)
    res["engine_rms_relative"], res["engine_max_relative"] = k_rms, k_max
    return res


class EngineSentence(CaseError):
    """A failure that ends with the engine's own sentence (``picaflor.robust``), with the limitation it names, if any."""

    def __init__(self, text, limit=None):
        super().__init__(text)
        self.limit = limit


def warning_text(label, w):
    """A caught warning under the name of its step: the engine's sentence alone for a warning meant for the user (the
    resolution warning, or one that names a limitation of the manual), the class name and the message for the others."""
    from picaflor.robust import ModelRangeWarning, ResolutionWarning
    if issubclass(w.category, (ResolutionWarning, ModelRangeWarning)) or limits.limit_of(w):
        return f"{label}: {w.message}"
    return f"{label}: {w.category.__name__}: {w.message}"


def newton_summary(solutions):
    """What the Newton stage did on the points of a scan, from the engine's records: points, converged, not run (PC3D's own
    iteration did not meet its stop test, so the stage was not started) and points where PC3D's clip of Γ ≤ 0 acted."""
    recs = [getattr(s, "newton", None) for s in solutions]
    recs = [r for r in recs if isinstance(r, dict)]
    return {"points": len(solutions), "records": len(recs),
            "converged": sum(1 for r in recs if r.get("converged")),
            "not_run": sum(1 for r in recs if r.get("not_run")),
            "clipped": sum(1 for r in recs if (r.get("clipped") or 0) > 0)}


def serialise_scan(sim, scan, circuit, kind):
    rows = []
    for i, r in enumerate(scan.table):
        if i >= 1 and scan.written[i]:
            rows.append([float(r[0]), float(r[1]), float(r[2])])
    rows.sort(key=lambda r: r[0])
    out = {
        "kind": kind,
        "points": rows,
        "isc": _f(scan.isc), "voc": _f(scan.voc), "pmax": _f(scan.pmax), "ff": _f(scan.ff),
        "efficiency": _f(scan.efficiency), "illumination_power": _f(scan.illumination_power),
        "voc_mode": _f(scan.voc_mode),
        "converged": bool(all(s.converged for s in scan.solutions)),
        "iterations": [int(s.iterations) for s in scan.solutions],
        "newton": newton_summary(scan.solutions),
        "circuit": None if circuit is None else {k: _f(v) for k, v in asdict(circuit).items()},
    }
    if circuit is not None and kind == "Light IV":
        try:
            out["fit_curve"] = two_diode_curve(circuit)
        except (OverflowError, ValueError, ZeroDivisionError):
            out["fit_curve"] = None
        try:
            out["fit_gui"] = gui_fit(rows, circuit)
        except (OverflowError, ValueError, ZeroDivisionError, np.linalg.LinAlgError):
            out["fit_gui"] = None
    if kind == "Light IV" and scan.pmax:
        r0 = scan.table[0]
        out["mpp"] = [float(r0[0]), float(r0[1]), float(r0[2])]
        s = _solution_near_mpp(scan, sim.dev.series_r)
        if s is not None:
            out["mpp_contact_voltage"] = _f(s.voltage)
            if s.fela:
                jt = _f(getattr(s, "j_terminal", None))
                if jt is not None:       # the terminal power of the very solution the analysis was made on
                    out["fela_terminal"] = {"v_contact": _f(s.voltage), "j": jt, "series_r": float(sim.dev.series_r),
                                            "p_contact": _f(float(s.voltage) * jt),
                                            "p_terminal": _f((float(s.voltage) - jt * float(sim.dev.series_r)) * jt)}
                out["fela"] = {k: (_f(v) if not isinstance(v, dict) else {a: _f(b) for a, b in v.items()})
                               for k, v in s.fela.items()}
            g = np.asarray(s.gamma, dtype=float)
            plane = None
            if g.ndim == 3:                                  # 3D: the plane y = 0, through the p contact
                g, plane = g[:, 0, :], "plane y = 0 (through the p contact)"
            out["map"] = {"quantity": "Γ, excess carrier density (cm⁻³)", "plane": plane, "nx": int(g.shape[0]), "nz": int(g.shape[1]),
                          "x_mm": np.linspace(0, sim.dev.width_mm, g.shape[0]).tolist(),
                          "z_um": np.linspace(0, sim.dev.height_um, g.shape[1]).tolist(),
                          "values": g.tolist(), "voltage": _f(s.voltage)}
    return out


def serialise_eqe(res, method):
    return {"method": method, "lam": [float(x) for x in res.lam], "eqe": [float(x) for x in res.eqe],
            "iqe": [float(x) for x in res.iqe], "total_current": _f(res.total_current),
            "bias_jsc": _f(res.bias_jsc), "warning": res.warning}


# ---------------------------------------------------------------- the worker (runs in the child process)
def _setpath(case, path, value):
    if path in SCALES:                                   # a table swept through one factor (the base table times the value)
        top, key, col, _ = SCALES[path]
        if path == "scale.bulk_tau":
            t = (case.get("physics") or {}).get("bulk_tau_table") or []
            case["physics"]["bulk_tau_table"] = [[r[0], r[1] * value] for r in t]
        elif path.startswith("scale.fca_"):                 # the densities (columns 2 and 3), not the depths
            reg = case["fca"][path.split("_")[-1]]
            reg["profile"] = [[r[0], r[1] * value, r[2] * value] for r in reg["profile"]]
        else:
            pr = case["optics_model"]["profile"]
            pr["table"] = [[r[0]] + [g * value for g in r[1:]] for r in pr["table"]]
        return
    obj = case
    parts = path.split(".")
    if parts[0] == "physics" and len(parts) == 2 and parts[1] in PHYSICS_NUMBERS:
        case.setdefault("physics", {})[parts[1]] = value
        return
    for p in parts[:-1]:
        obj = obj[int(p)] if isinstance(obj, list) else obj[p]
    last = parts[-1]
    if isinstance(obj, list):
        obj[int(last)] = value
    else:
        if last not in obj or isinstance(obj[last], (dict, list, str, bool)):
            raise CaseError(f"{path!r} is not a numeric input.")
        obj[last] = value


EXTRA_LABELS = {"qss": "Quasi-steady-state lifetime", "tempco": "Temperature coefficients", "rs_mpp": "Series resistance",
                "reverse": "Reverse bias", "lambertian": "Lambertian light trapping"}


def qss_generations(c):
    """The generations of the QSS lifetime task: ``n`` values from ``gmin`` to ``gmax``, equally spaced in the logarithm."""
    import numpy as np
    return [float(g) for g in np.logspace(np.log10(float(c["gmin"])), np.log10(float(c["gmax"])), int(c["n"]))]


def run_extra(k, c, dev, num, scans, caught, label, case=None):
    """One analysis of the Problem tab that follows the I–V tasks (Gate G29): the engine's ``picaflor.analysis``."""
    import numpy as np
    from picaflor import analysis
    if k == "qss":
        from picaflor.robust import QSSLifetimeError
        points, skipped, other = [], [], []
        for g in qss_generations(c):
            try:
                r = analysis.qss_lifetime(dev, [g], numerics=num)[0]
            except QSSLifetimeError as e:                    # the engine's sentence: no steady state at this generation
                skipped.append(g)
                caught.append(f"{label}: {e}")
                continue
            except RuntimeError:                            # any other failure of the solve (no sentence of its own): left out, said below
                skipped.append(g)
                other.append(g)
                continue
            points.append({"g": r["G"], "dn_av": _f(r["dn_av"]), "tau_eff": _f(r["tau_eff"]), "voc": _f(r["result"].voc_contacts)})
        if other:
            caught.append(f"{label}: no converged solve at G = " + ", ".join("%.3g" % g for g in other) + " cm⁻³ s⁻¹; these points are left out.")
        if not points:
            raise CaseError("No generation gave a converged open-circuit solve, so there is no lifetime to show.")
        return {"points": points, "skipped": skipped, "gmin": c["gmin"], "gmax": c["gmax"]}
    if k == "tempco":
        t0, d = float(dev.temperature_c), float(c.get("delta", 1.0))
        # the two neighbouring temperatures are reached from the device as entered, with its surfaces following the silicon
        # models (Gate G43); a case for which that step has no meaning gets its sentence and no number
        try:
            ref = cases.reference_device(case) if case is not None else dev
            thermal, note = cases.thermal_device(ref), cases.thermal_note(ref)
        except CaseError as e:
            return {"temperature_c": t0, "delta": d, "unavailable": str(e)}
        coef, (lo, hi) = analysis.temperature_coefficients(thermal, t0, d, numerics=num)
        if "light_iv" in scans:                                  # the value at T is the one of the light I–V of this run
            at_t = scans["light_iv"]
        else:
            from picaflor.simulate import Simulation
            at_t = Simulation(dev, numerics=num).light_iv()
        rel = {}
        for name in ("voc", "isc", "ff", "efficiency"):
            v0 = getattr(at_t, name)
            rel[name] = _f(100.0 * coef[name] / v0) if v0 else None
        return {"temperature_c": t0, "delta": d, "note": note, "absolute": {n: _f(v) for n, v in coef.items()}, "relative": rel,
                "at_temperature": {n: _f(getattr(at_t, n)) for n in coef},
                "low": {n: _f(getattr(lo, n)) for n in coef}, "high": {n: _f(getattr(hi, n)) for n in coef}}
    if k == "reverse":
        return reverse_bias(c, dev, num, case)
    if k == "lambertian":                                        # Gate G55: the engine's analysis.lambertian_reference
        r = analysis.lambertian_reference(dev, float(c["n"]), numerics=num)
        return {"n": float(c["n"]), "j_gen": _f(r["J_gen"]), "j_gen_lambertian": _f(r["J_gen_lambertian"]), "avoidable": _f(r["avoidable"])}
    light, pseudo = scans["light_iv"], scans["pseudo_iv"]
    j, rs = analysis.rs_curve(light, pseudo)
    j_mpp = float(light.table[0][1])
    out = {"j": [_f(v) for v in j], "rs": [_f(v) for v in rs], "j_mpp": _f(j_mpp), "v_mpp": _f(light.table[0][0])}
    try:
        out["rs_mpp"] = _f(analysis.rs_mpp(light, pseudo))
    except (ValueError, IndexError):
        out["rs_mpp"] = None
        caught.append(f"{label}: the maximum power point lies outside the range of the pseudo I–V; the curve is shown without it.")
    return out


def reverse_voltages(c):
    """The contact voltages of the reverse-bias card: evenly from its lowest voltage to 0 V."""
    import numpy as np
    return [float(v) for v in np.linspace(float(c["vmin"]), 0.0, int(c["n"]))]


def reverse_bias(c, dev, num, case=None):
    """The reverse-bias card (Gate G49): contact-mode solves from the lowest voltage to 0 V with the engine's
    ``Simulation.sweep``, in the dark (no generation) or under the illumination of the case (following the solved
    carrier densities when the case asks for it)."""
    import numpy as np
    from picaflor.simulate import Simulation
    sim = Simulation(dev, numerics=num)
    volts = reverse_voltages(c)
    light = bool(c.get("light"))
    if not light:
        res = sim.sweep(volts, gen=np.zeros_like(sim.gen), g_tot=0.0)
    elif case is not None and cases.fca_follows(case):
        from picaflor import tmodels
        res = [tmodels.fca_coupled_solve(sim, v)[0] for v in volts]
    else:
        res = sim.sweep(volts)
    rs = float(dev.series_r)
    pts = [{"v_contact": float(v), "j": _f(r.j_terminal), "v": _f(float(v) - float(r.j_terminal) * rs),
            "converged": bool(getattr(r, "converged", True))} for v, r in zip(volts, res)]
    return {"light": light, "vmin": float(c["vmin"]), "n": int(c["n"]), "points": pts}


FCA_FOLLOW_NO_LOSSES = ("The current loss analysis is not made when the light I–V follows the solved carrier densities: the "
                        "generation then differs from point to point.")


def coupled_light_iv(sim, n, infos, by_result=None):
    """The engine's light I–V (``picaflor.iv.light_iv``) with every point solved by ``tmodels.fca_coupled_solve``, so that the
    free-carrier absorption of the wafer follows the solved carrier densities; ``infos`` collects what each solve reports.
    Returns (scan, circuit model) as ``Simulation.iv`` does."""
    from picaflor import iv as ivmod, tmodels
    from picaflor.circuit import circuit_model

    def solve(v, oc):
        res, info = tmodels.fca_coupled_solve(sim, v, oc)
        infos.append(info)
        if by_result is not None:
            by_result[id(res)] = info
        return res
    scan = ivmod.light_iv(solve, sim.g_tot, sim.solver.voc_estimate(sim.g_tot), n, sim.dev.series_r, sim.illumination_power,
                          on_failure=getattr(sim, "_on_failure", None))
    return scan, circuit_model("Light IV", scan.fit_rows, sim.dev.vt)


def run_case(case, emit=lambda *a, **k: None):
    """Solve everything a case asks for. ``emit(event, **data)`` reports progress. Returns the result dict."""
    import picaflor
    from picaflor.simulate import Simulation
    t0 = time.perf_counter()
    dev = build_device(case)
    num = numerics_of(case)
    todo = tasks_of(case)
    extras = cases.extras_of(case)
    if not todo and not extras:
        raise CaseError("No task is switched on. Choose at least one in the Problem tab.")
    scans = {}
    result = {"picaflor_version": picaflor.__version__, "numerics": num.as_dict()}
    caught = []
    wlim = {}
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        mark = [0]

        def take(label):
            """Collect the warnings raised since the last call under the name of the step that raised them (Gate G15a). A
            warning that is a sentence for the user (the resolution warning, or one that names a limitation of the manual)
            is shown as its sentence; the others keep their class name."""
            for w in wl[mark[0]:]:
                text = warning_text(label, w)
                caught.append(text)
                lim = limits.limit_of(w)
                if lim:
                    wlim[text] = lim
            mark[0] = len(wl)

        emit("step", name="Preparing the device", state="running")
        t = time.perf_counter()
        sim = Simulation(dev, numerics=num)
        emit("step", name="Preparing the device", state="done", seconds=time.perf_counter() - t)
        take("Preparing the device")
        result["info"] = {"dimension": "3D" if sim.b3d else "2D", "harmonics": [sim.hx, sim.hy, sim.hz],
                          "illumination_power": _f(sim.illumination_power), "width_mm": dev.width_mm,
                          "height_um": dev.height_um, "series_r": dev.series_r}
        cu = cases.currents_unavailable(dev.physics)
        if cu:
            result["info"]["currents_unavailable"] = cu
        for k, c in todo:
            label = {"light_iv": "Light I–V", "dark_iv": "Dark I–V", "pseudo_iv": "Pseudo I–V", "suns_voc": "Suns-Voc",
                     "eqe": "EQE (" + str(c.get("method", "")).lower() + ")"}[k]
            emit("step", name=label, state="running")
            t = time.perf_counter()
            try:
                if k == "light_iv" and cases.fca_follows(case):
                    from . import lossan
                    infos, by_result = [], {}
                    scan, circuit = coupled_light_iv(sim, c["n"], infos, by_result)
                    scans[k] = scan
                    result[k] = serialise_scan(sim, scan, circuit, SCAN_TYPES[k])
                    # each point's bands with its own generation (Gate G48; 0.37 gave FCA_FOLLOW_NO_LOSSES here)
                    result[k]["current_losses"] = lossan.follow_loss_data(
                        sim, scan, lambda s: (by_result.get(id(s)) or {}).get("dn_used"), num)
                    cl_warning = (result[k]["current_losses"] or {}).get("warning")
                    if cl_warning:
                        caught.append(f"{label}: current loss analysis: {cl_warning}")
                    result[k]["fca_follow"] = {"solves": len(infos), "passes": [int(i["passes"]) for i in infos],
                                               "dn_max": _f(max(i["dn"] for i in infos)), "dn_min": _f(min(i["dn"] for i in infos)),
                                               "converged": bool(all(i["converged"] for i in infos))}
                elif k == "light_iv":
                    from . import lossan
                    with lossan.Recorder(sim) as rec:
                        scan, circuit = sim.iv(SCAN_TYPES[k], n_increments=c["n"])
                        scans[k] = scan
                        result[k] = serialise_scan(sim, scan, circuit, SCAN_TYPES[k])
                        result[k]["current_losses"] = lossan.current_loss_data(sim, scan, rec)
                        cl_warning = (result[k]["current_losses"] or {}).get("warning")
                        if cl_warning:
                            caught.append(f"{label}: current loss analysis: {cl_warning}")
                elif k in SCAN_TYPES:
                    scan, circuit = sim.iv(SCAN_TYPES[k], n_increments=c["n"])
                    scans[k] = scan
                    result[k] = serialise_scan(sim, scan, circuit, SCAN_TYPES[k])
                else:
                    try:
                        res = sim.eqe_fast() if c["method"] == "Fast" else sim.eqe_accurate()
                    except EQEUnavailableError as e:          # the optics have no wavelength to scan: the engine's sentence
                        caught.append(f"{label}: {e}")
                        lim = limits.limit_of(e)
                        if lim:
                            wlim[f"{label}: {e}"] = lim
                        res = None
                    if res is not None:
                        result["eqe"] = serialise_eqe(res, c["method"])
            except SolveError as e:                           # the engine's sentence (bulk defects, open circuit, ...)
                raise EngineSentence(f"{label}: {e}", limits.limit_of(e)) from e
            dt = time.perf_counter() - t
            result.setdefault("timings", {})[k] = dt
            emit("step", name=label, state="done", seconds=dt)
            take(label)
        for k, c in extras:
            label = EXTRA_LABELS[k]
            emit("step", name=label, state="running")
            t = time.perf_counter()
            result[k] = run_extra(k, c, dev, num, scans, caught, label, case)
            dt = time.perf_counter() - t
            result.setdefault("timings", {})[k] = dt
            emit("step", name=label, state="done", seconds=dt)
            take(label)
    result["warnings"] = sorted(set(caught))
    if wlim:
        result["warning_limits"] = {k: v for k, v in wlim.items() if k in result["warnings"]}
    result["seconds"] = time.perf_counter() - t0
    return result


def sweep_check(case, param):
    """A plain sentence (CaseError) when the input ``param`` does not change the result of the case, so a sweep of it would be
    flat: the feature it belongs to is off, the chosen shape or model does not use it, or a table overrides it."""
    from . import features as F
    if param.startswith("perovskite."):                 # Gate G58
        from . import pvk_sweep
        return pvk_sweep.check(case, param)
    parts = param.split(".")
    if parts[0] == "defects":
        if not (((case.get("defects") or {}).get(parts[1]) or {}).get("on")):
            raise CaseError(f"The {parts[1]} defect is off, so its {parts[2]} changes nothing. Switch it on in the Bulk tab to sweep it.")
    elif parts[0] == "light_shape":
        sh = ((case.get("light_shape") or {}).get(parts[1]) or {}).get("shape", "Uniform")
        if sh == "Uniform" or (sh == "Point") != parts[2].startswith("point_"):
            raise CaseError(f"The {parts[1]} light is {sh.lower()}, which does not use this input. Choose the shape in the Optics tab to sweep it.")
    elif parts[0] == "optics_model" or param == "scale.profile_g":
        om = F.optics_model_of(case)
        want = "profile" if param == "scale.profile_g" else "textz"
        if om is None or om["mode"] != want:
            raise CaseError("This input belongs to the %s, which the case does not use. Choose it in the Optics tab to sweep it."
                            % ("generation profile" if want == "profile" else "Text-Z optics"))
        if want == "textz":
            t, k = om["textz"], parts[-1]
            if k == "t_ext" and t["t_ext_table"]:
                raise CaseError("The transmission table of the Text-Z optics overrides the single transmission; empty the table to sweep it.")
            if k == "n" and (t["model"] not in ("green", "4n2") or t["n_table"]):
                raise CaseError("The path-length model does not use the single refractive index (or a table of the index overrides it).")
            if k in ("z0", "zinf", "zp") and t["model"] != "mcintosh":
                raise CaseError("Z0, Z∞ and Zp belong to McIntosh's path-length model, which the case does not use.")
            if parts[-2] == "basore" and t["model"] != "basore":
                raise CaseError("The reflectances belong to the extended Basore model, which the case does not use.")
    elif param == "scale.bulk_tau":
        if not (case.get("physics") or {}).get("bulk_tau_table"):
            raise CaseError("The case has no bulk lifetime table, so there is nothing to multiply. Fill it in the Bulk tab to sweep it.")
    elif parts[0] == "fca" or param.startswith("scale.fca_"):
        _fca_sweep_check(case, param)
    elif parts[0] == "physics" or parts[0] == "temperature":
        _thermal_sweep_check(case, param)
    elif parts[0] == "edge_cell":
        from . import wholecell as W
        if not W.edge_settings(case)["zone"]:
            raise CaseError("The edge zone is off, so it changes nothing. Switch it on in the Edge tab to sweep it.")
        if (case.get("full_cell") or {}).get("edge_law") != "table":
            raise CaseError("The edge zone acts through the edge table of the whole cell: set the edge of the Full cell tab to the edge "
                            "table to sweep it. Each point of the sweep is then a run of the Full cell tab.")


def _fca_sweep_check(case, param):
    f = case.get("fca") or {}
    if f.get("model", "none") == "none":
        raise CaseError("Free-carrier absorption is off, so its densities change nothing. Choose a model in the Optics tab to sweep them.")
    side = "front" if "front" in param else "rear"
    reg = f.get(side) or {}
    if param.startswith("scale."):
        if reg.get("mode") != "profile" or not reg.get("profile"):
            raise CaseError(f"The {side} region has no depth profile, so there is nothing to multiply. Give one in the Optics tab to sweep it.")
    elif "_by_sheet" in param:
        rows = f.get(side + "_by_sheet") or []
        if int(param.split(".")[2]) >= len(rows):
            raise CaseError(f"The {side} surface has no such region with its own densities. Type its densities in the Optics tab to sweep them.")
    elif reg.get("mode") != "sheet":
        raise CaseError(f"The {side} region is not given as sheet densities, so this input is not used. Choose sheet densities in the "
                        "Optics tab to sweep it.")


def _thermal_sweep_check(case, param):
    ph = case.get("physics") or {}
    t = cases.temperature_of(case)
    key = param.split(".")[1]
    if key == "t_c":
        if t is None:
            raise CaseError("The case is solved at the temperature of its inputs. Switch on \"Solve at another temperature\" in the "
                            "Bulk tab to vary the temperature of the solve.")
    elif key == "ni_300":
        if ph.get("ni_model", "input") == "input":
            raise CaseError("ni is typed in the Bulk tab, so the value at 300 K that pins a model of ni is not used. Choose a model of ni to sweep it.")
    elif key == "srh_tau_coeff":
        if ph.get("srh_tau_law", "none") == "none":
            raise CaseError("The lifetimes do not change with temperature, so the coefficient of the law is not used. Choose a law in the Bulk tab to sweep it.")
    elif key in ("skin_gamma", "skin_ea"):
        if t is None:
            raise CaseError("The extra laws of J01 act when the case is solved at another temperature than that of its inputs. Switch on "
                            "\"Solve at another temperature\" in the Bulk tab to sweep them.")
    elif key == "srh_defects":
        rows = ph.get("srh_defects") or []
        if int(param.split(".")[2]) >= len(rows):
            raise CaseError("The case has no such metal impurity. Type its density in the Bulk tab to sweep it.")


def light_scan(case, sim, n):
    """The light I–V of a run of the case (a sweep point, an evaluation of the optimiser): with "Follow the solved carrier
    densities" on, every point solved by ``tmodels.fca_coupled_solve`` (``coupled_light_iv``), else the engine's own."""
    if cases.fca_follows(case):
        return coupled_light_iv(sim, n, [])[0]
    return sim.light_iv(n_increments=n)


def terminal_currents(case, sim, voltages):
    """Terminal current densities of the case at contact-mode voltages (the fit's light points), following the densities
    when the case asks for it."""
    import numpy as np
    if cases.fca_follows(case):
        from picaflor import tmodels
        return np.array([tmodels.fca_coupled_solve(sim, float(v))[0].j_terminal for v in voltages], dtype=float)
    return np.array([r.j_terminal for r in sim.sweep(list(voltages))], dtype=float)


def run_sweep(case, param, values, emit=lambda *a, **k: None, run_dir=None):
    """Light I–V of the case for each value of one numeric input; for an input of the edge zone, the light I–V of the whole
    cell (a run of the Full cell tab per point)."""
    import copy
    from picaflor.simulate import Simulation
    if not SWEEP_PATH.match(param):
        raise CaseError(f"{param!r} cannot be swept.")
    sweep_check(case, param)
    if param.startswith("perovskite."):                 # Gate G58: the perovskite cell of the Perovskite tab
        from . import pvk_sweep
        return pvk_sweep.run_sweep(case, param, values, emit)
    if param.startswith("edge_cell."):
        return _run_cell_sweep(case, param, values, emit, run_dir)
    c0 = (case.get("tasks") or {}).get("light_iv") or {}
    n = int(c0.get("n", 8))
    num = numerics_of(case)
    points = []
    t0 = time.perf_counter()
    if param == TEMPERATURE_PARAM:
        return _run_temperature_sweep(case, values, emit, num, t0)
    for i, v in enumerate(values):
        c = copy.deepcopy(case)
        _setpath(c, param, float(v))
        emit("step", name=f"{param} = {v:.6g}", state="running", index=i, total=len(values))
        t = time.perf_counter()
        sim = Simulation(build_device(c), numerics=num)
        scan = light_scan(c, sim, n)
        points.append({"x": float(v), "voc": _f(scan.voc), "isc": _f(scan.isc), "ff": _f(scan.ff),
                       "efficiency": _f(scan.efficiency), "pmax": _f(scan.pmax),
                       "converged": bool(all(s.converged for s in scan.solutions))})
        emit("point", point=points[-1], index=i, total=len(values), seconds=time.perf_counter() - t)
    return {"param": param, "points": points, "seconds": time.perf_counter() - t0}


#: the Sweep tab's temperature: the temperature of the solve, reached from the device as entered (Gate G43)
TEMPERATURE_PARAM = "device.temperature_c"


def _run_temperature_sweep(case, values, emit, num, t0):
    """Light I–V against the temperature of the solve: the engine's ``analysis.temperature_sweep`` on the device as entered
    with its surfaces following the silicon models, one call per temperature so that each point is reported as it ends."""
    from picaflor import analysis
    thermal = cases.thermal_device(cases.reference_device(case))
    points = []
    for i, v in enumerate(values):
        emit("step", name=f"temperature = {v:.6g} °C", state="running", index=i, total=len(values))
        t = time.perf_counter()
        if cases.fca_follows(case):                       # the densities followed at each temperature (Gate G48)
            from picaflor.simulate import Simulation
            hot = thermal.with_temperature(float(v))
            scan = coupled_light_iv(Simulation(hot, numerics=num), hot.iv_increments, [])[0]
        else:
            row = analysis.temperature_sweep(thermal, [float(v)], numerics=num)[0]
            scan = row["iv"]
        points.append({"x": float(v), "voc": _f(scan.voc), "isc": _f(scan.isc), "ff": _f(scan.ff),
                       "efficiency": _f(scan.efficiency), "pmax": _f(scan.pmax),
                       "converged": bool(all(s.converged for s in scan.solutions))})
        emit("point", point=points[-1], index=i, total=len(values), seconds=time.perf_counter() - t)
    return {"param": TEMPERATURE_PARAM, "points": points, "seconds": time.perf_counter() - t0, "temperature": True,
            "note": cases.thermal_note(cases.reference_device(case))}


def _run_cell_sweep(case, param, values, emit, run_dir):
    """The whole cell (Full cell tab, edge table with the zone) for each value of an input of the edge zone. The unit-cell
    table is the same for every point and is kept; the edge table is made for each value."""
    import copy
    from . import wholecell as W
    points = []
    t0 = time.perf_counter()
    for i, v in enumerate(values):
        c = copy.deepcopy(case)
        _setpath(c, param, float(v))
        emit("step", name=f"{param} = {v:.6g}", state="running", index=i, total=len(values))
        t = time.perf_counter()
        r = W.run_fullcell(c, run_dir=run_dir)
        iv = r["iv"]
        points.append({"x": float(v), "voc": _f(iv["Voc"]), "isc": _f(iv["Isc"] / r["area_cm2"]) if r.get("area_cm2") else None,
                       "ff": _f(iv["FF"]), "efficiency": _f(iv["Eff"]), "pmax": _f(iv["Pmax"]), "converged": True,
                       "whole_cell": True})
        emit("point", point=points[-1], index=i, total=len(values), seconds=time.perf_counter() - t)
    return {"param": param, "points": points, "seconds": time.perf_counter() - t0, "whole_cell": True}


def worker(kind, payload, queue):
    """Child-process entry point (module level, so that "spawn" can import it)."""
    def emit(event, **data):
        queue.put((event, data))
    try:
        if kind == "run":
            res = run_case(payload["case"], emit)
        elif kind == "picaflor_s":
            from . import picaflor_s_cases
            res = picaflor_s_cases.run_pc3s(payload["case"], emit)
        elif kind == "fields":
            from . import explorers
            res = explorers.run_fields(payload["case"], payload.get("opts"), emit)
        elif kind == "picaflor_s_explore":
            from . import explorers
            res = explorers.run_picaflor_s_explore(payload["case"], payload.get("opts"), emit)
        elif kind == "edge":
            from . import wholecell
            res = wholecell.run_edge(payload["case"], emit, payload.get("run_dir"))
        elif kind == "fullcell":
            from . import wholecell
            res = wholecell.run_fullcell(payload["case"], emit, payload.get("run_dir"))
        elif kind == "transient":
            from . import transients
            res = transients.run_transient(payload["case"], emit)
        elif kind == "lumin":
            from . import lumin
            res = lumin.run_lumin(payload["case"], emit)
        elif kind == "tandem":
            from . import tandem_tab
            res = tandem_tab.run_tandem(payload["case"], emit)
        elif kind == "pvk":
            from . import pvk_tab
            res = pvk_tab.run_pvk(payload["case"], emit)
        elif kind == "optimise":
            from . import optimise
            res = optimise.run(payload["case"], payload.get("opts"), emit)
        else:
            res = run_sweep(payload["case"], payload["param"], payload["values"], emit, payload.get("run_dir"))
        queue.put(("result", {"result": res}))
    except CaseError as e:
        queue.put(("error", {"message": str(e), "plain": True, "limit": limits.describe(getattr(e, "limit", None))}))
    except (SolveError, EQEUnavailableError) as e:           # the engine's sentence, from any kind of job
        queue.put(("error", {"message": str(e), "plain": True, "limit": limits.describe(limits.limit_of(e))}))
    except Exception as e:                                   # noqa: BLE001 - reported to the person using the interface
        queue.put(("error", {"message": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(), "plain": False}))


# ---------------------------------------------------------------- the manager (runs in the server process)
class Job:
    def __init__(self, kind, payload, key):
        self.id = uuid.uuid4().hex[:10]
        self.kind, self.payload, self.key = kind, payload, key
        self.state = "running"
        self.steps, self.points = [], []
        self.result = None
        self.error = None
        self.cached = False
        self.started = time.time()
        self.finished = None
        self.process = None
        self.queue = None

    def snapshot(self, with_result=True):
        s = {"id": self.id, "kind": self.kind, "state": self.state, "steps": self.steps, "key": self.key,
             "cached": self.cached, "elapsed": (self.finished or time.time()) - self.started, "error": self.error}
        if self.kind == "sweep":
            s["points"] = self.points
        if with_result and self.result is not None:
            s["result"] = self.result
        return s


class Manager:
    def __init__(self, run_dir=None):
        self.ctx = mp.get_context("spawn")
        self.jobs = {}
        self.lock = threading.Lock()
        self.run_dir = run_dir or cases.RUN_DIR

    # -- storage
    def _dir(self, key):
        return os.path.join(self.run_dir, key)

    def _load_cached(self, key):
        p = os.path.join(self._dir(key), "result.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        return None

    def _store(self, job):
        d = self._dir(job.key)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "case.json"), "w", encoding="utf-8") as fh:
            json.dump(job.payload, fh, indent=1)
        with open(os.path.join(d, "result.json"), "w", encoding="utf-8") as fh:
            json.dump(job.result, fh)
        meta = {"key": job.key, "kind": job.kind, "name": job.payload["case"].get("name", ""),
                "time": time.strftime("%Y-%m-%d %H:%M:%S"), "seconds": job.result.get("seconds")}
        if job.kind == "run":
            li = job.result.get("light_iv") or {}
            meta.update({"voc": li.get("voc"), "isc": li.get("isc"), "ff": li.get("ff"), "efficiency": li.get("efficiency")})
        elif job.kind == "picaflor_s":
            meta.update({"J01": (job.result.get("recombination") or {}).get("J01")})
        elif job.kind == "fullcell":
            iv = job.result.get("iv") or {}
            meta.update({"voc": iv.get("Voc"), "isc": iv.get("Isc"), "ff": iv.get("FF"), "efficiency": iv.get("Eff")})
        elif job.kind in ("fields", "picaflor_s_explore", "edge", "transient", "lumin"):
            pass
        if job.kind in ("edge", "fullcell"):            # a run that loaded a stored table says nothing about the run time
            r = job.result
            tabs = [r.get("unit_table") or {}, (r.get("table") or {})] if job.kind == "edge" else list((r.get("tables") or {}).values())
            meta["tables_stored"] = any(bool((t or {}).get("stored")) for t in tabs)
        else:
            meta["param"] = job.result.get("param")
        with open(os.path.join(d, "meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh)

    def history(self):
        out = []
        if os.path.isdir(self.run_dir):
            for k in os.listdir(self.run_dir):
                p = os.path.join(self.run_dir, k, "meta.json")
                if os.path.isfile(p):
                    try:
                        with open(p, encoding="utf-8") as fh:
                            out.append(json.load(fh))
                    except (OSError, ValueError):
                        pass
        out.sort(key=lambda m: m.get("time", ""), reverse=True)
        return out

    def meta(self, key):
        """The stored run's meta.json (time, name, headline numbers), or {}."""
        try:
            with open(os.path.join(self._dir(key), "meta.json"), encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def stored(self, key):
        if not re.fullmatch(r"[0-9a-f]{12}(-sweep|-edge|-cell|-trans|-lum|-tandem|-opt|-pvk)?", key or ""):
            raise CaseError("That run id is not valid.")
        d = self._dir(key)
        try:
            with open(os.path.join(d, "case.json"), encoding="utf-8") as fh:
                payload = json.load(fh)
            with open(os.path.join(d, "result.json"), encoding="utf-8") as fh:
                result = json.load(fh)
        except OSError:
            raise CaseError("That run was not found.")
        return payload["case"], result

    # -- jobs
    def prepare(self, kind, case, param=None, values=None, opts=None):
        """Check the input and return the job's ``(key, payload)``: the start of a job and the estimate share it."""
        import picaflor
        if kind == "run":
            build_device(case)                       # refuse bad input before starting a process
            todo, extras = tasks_of(case), cases.extras_of(case)
            if not todo and not extras:
                raise CaseError("No task is switched on. Choose at least one in the Problem tab.")
            key = fingerprint({"c": cases.run_part(case), "v": picaflor.__version__, "f": picaflor_RESULT_FORMAT})
            payload = {"case": case}
        elif kind == "sweep":
            if not isinstance(values, list) or not (2 <= len(values) <= 40) or not all(isinstance(v, (int, float)) for v in values):
                raise CaseError("A sweep needs between 2 and 40 numeric values.")
            if not SWEEP_PATH.match(str(param)):
                raise CaseError(f"{param!r} cannot be swept.")
            import copy
            sweep_check(case, param)
            t = copy.deepcopy(case)
            _setpath(t, param, float(values[0]))
            build_device(t)
            if param == TEMPERATURE_PARAM:               # the step to another temperature must have a meaning (Gate G43)
                cases.thermal_device(cases.reference_device(case))
            if param.startswith("edge_cell."):            # a whole-cell sweep depends on the two tabs' settings too
                from . import wholecell as W
                W.prepare("fullcell", t)
                key = fingerprint({"c": case, "p": param, "v": values, "pv": picaflor.__version__})[:12] + "-sweep"
            else:
                key = fingerprint({"c": cases.run_part(case), "p": param, "v": values, "pv": picaflor.__version__})[:12] + "-sweep"
            payload = {"case": case, "param": param, "values": [float(v) for v in values], "run_dir": self.run_dir}
        elif kind == "picaflor_s":
            from . import picaflor_s_cases
            picaflor_s_cases.build_pc3s_device(case, quiet=True)          # refuse bad input before starting a process
            picaflor_s_cases.fit_settings(case)
            import picaflor_s
            key = fingerprint({"c": picaflor_s_cases.key_view(case), "v": getattr(picaflor_s, "__version__", ""), "k": "picaflor_s", "f": picaflor_s_cases.RESULT_FORMAT})
            payload = {"case": case}
        elif kind == "fields":
            from . import explorers
            build_device(case)
            v = (opts or {}).get("voltage")
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float)) or not (-1.0 <= float(v) <= 2.0)):
                raise CaseError("The voltage must be a number between -1 and 2 V.")
            opts = {"voltage": None if v is None else float(v)}
            key = fingerprint({"c": cases.run_part(case), "o": opts, "v": picaflor.__version__, "k": "fields", "f": picaflor_RESULT_FORMAT})
            payload = {"case": case, "opts": opts}
        elif kind == "picaflor_s_explore":
            from . import explorers, picaflor_s_cases
            picaflor_s_cases.build_pc3s_device(case, quiet=True)
            opts = explorers.explore_options(opts)
            import picaflor_s
            case = {k: v for k, v in case.items() if k != "fit"}        # the macro's fit voltages do not change the explorer
            key = fingerprint({"c": picaflor_s_cases.key_view(case), "o": opts, "v": getattr(picaflor_s, "__version__", ""), "k": "picaflor_s_explore", "f": picaflor_s_cases.RESULT_FORMAT})
            payload = {"case": case, "opts": opts}
        elif kind in ("edge", "fullcell"):
            from . import wholecell
            payload = wholecell.prepare(kind, case)
            key = wholecell.job_key(kind, case)
        elif kind == "transient":
            from . import transients
            payload = transients.prepare(case)
            key = transients.job_key(case)
        elif kind == "lumin":
            from . import lumin
            payload = lumin.prepare(case)
            key = lumin.job_key(case)
        elif kind == "tandem":
            from . import tandem_tab
            payload = tandem_tab.prepare(case)
            key = tandem_tab.job_key(case)
        elif kind == "pvk":
            from . import pvk_tab
            payload = pvk_tab.prepare(case)
            key = pvk_tab.job_key(case)
        elif kind == "optimise":
            from . import optimise
            build_device(case)
            s = optimise.settings(case, opts)
            payload = {"case": case, "opts": opts}
            key = fingerprint({"c": cases.run_part(case), "o": s, "v": picaflor.__version__, "f": optimise.RESULT_FORMAT})[:12] + "-opt"
        else:
            raise CaseError("Unknown job kind.")
        return key, payload

    def start(self, kind, case, param=None, values=None, force=False, opts=None):
        key, payload = self.prepare(kind, case, param, values, opts)
        case = payload["case"]
        if kind in ("edge", "fullcell"):
            payload = dict(payload, run_dir=self.run_dir)       # where the tables are kept; not part of the key
        job = Job(kind, payload, key)
        if not force:
            cached = self._load_cached(key)
            if cached is not None:
                job.result, job.state, job.cached, job.finished = cached, "done", True, time.time()
                with self.lock:
                    self.jobs[job.id] = job
                return job
        job.queue = self.ctx.Queue()
        job.process = self.ctx.Process(target=worker, args=(kind, payload, job.queue), daemon=False)
        job.process.start()
        with self.lock:
            self.jobs[job.id] = job
        threading.Thread(target=self._drain, args=(job,), daemon=True).start()
        return job

    # -- run-time estimates
    FAMILY = {"run": "picaflor", "sweep": "picaflor", "fields": "picaflor", "picaflor_s": "picaflor_s", "picaflor_s_explore": "picaflor_s", "edge": "edge", "fullcell": "fullcell", "transient": "transient", "lumin": "lumin", "tandem": "tandem", "pvk": "pvk", "optimise": "picaflor"}

    @staticmethod
    def _raw_estimate(kind, payload, run_dir=None):
        """The model's estimate (seconds in ``parts``, no calibration) of a prepared job. ``run_dir``: where stored tables
        count as instant (the Edge and Full cell tabs); None counts every table as made anew."""
        from . import costs
        case = payload["case"]
        if kind == "run":
            return costs.estimate_run(case)
        if kind == "sweep":
            return costs.estimate_sweep(case, len(payload["values"]), param=payload.get("param"), run_dir=run_dir)
        if kind == "fields":
            return costs.estimate_fields(case, (payload.get("opts") or {}).get("voltage"))
        if kind == "picaflor_s":
            return costs.estimate_picaflor_s(case)
        if kind == "edge":
            return costs.estimate_edge(case, run_dir=run_dir)
        if kind == "fullcell":
            return costs.estimate_fullcell(case, run_dir=run_dir)
        if kind == "transient":
            return costs.estimate_transient(case)
        if kind == "lumin":
            return costs.estimate_lumin(case)
        if kind == "tandem":
            return costs.estimate_tandem(case)
        if kind == "pvk":
            return costs.estimate_pvk(case)
        if kind == "optimise":
            return costs.estimate_optimise(case, payload.get("opts"))
        return costs.estimate_explore(case, payload.get("opts"))

    def _history_pairs(self, kind, limit=8):
        """(measured, estimated) seconds of the latest runs of the same family, newest first."""
        pairs = []
        cache = self.__dict__.setdefault("_est_cache", {})
        for m in self.history():
            if self.FAMILY.get(m.get("kind")) != self.FAMILY[kind] or not m.get("seconds") or m.get("tables_stored"):
                continue
            key = m["key"]
            if key not in cache:
                try:
                    with open(os.path.join(self._dir(key), "case.json"), encoding="utf-8") as fh:
                        payload = json.load(fh)
                    w = ((payload["case"].get("numerics") or {}).get("workers", 1))
                    cache[key] = None if (isinstance(w, (int, float)) and w > 1) else self._raw_estimate(m["kind"], payload)["seconds"]
                except Exception:                                   # noqa: BLE001 - an old or damaged record is skipped
                    cache[key] = None
            if cache[key]:
                pairs.append((float(m["seconds"]), cache[key]))
            if len(pairs) >= limit:
                break
        return pairs

    def estimate(self, kind, case, param=None, values=None, opts=None):
        """The estimate of a job the way ``start`` would run it, without starting anything."""
        from . import costs
        key, payload = self.prepare(kind, case, param, values, opts)
        est = self._raw_estimate(kind, payload, self.run_dir)
        out = costs.apply_calibration(est, costs.calibration(self._history_pairs(kind)))
        if self._load_cached(key) is not None:
            out["stored"] = True
            out["text"] = "stored, appears instantly"
            out["line"] = "Stored result: appears instantly (it would take " + costs.format_seconds(out["seconds"]) + " to run again)"
        return out

    def _drain(self, job):
        import queue as q
        while job.state == "running":
            try:
                event, data = job.queue.get(timeout=0.2)
            except q.Empty:
                if not job.process.is_alive() and job.state == "running":
                    try:                                # one last look at the queue
                        event, data = job.queue.get(timeout=0.3)
                    except q.Empty:
                        job.state, job.finished = "error", time.time()
                        job.error = {"message": "The worker stopped unexpectedly.", "plain": True}
                        return
                else:
                    continue
            if job.state != "running":
                return
            if event == "step":
                if data["state"] == "running":
                    job.steps.append({"name": data["name"], "state": "running", "index": data.get("index"),
                                      "total": data.get("total")})
                else:
                    for s in reversed(job.steps):
                        if s["name"] == data["name"]:
                            s["state"], s["seconds"] = "done", data.get("seconds")
                            break
            elif event == "point":
                job.points.append(data["point"])
                for s in reversed(job.steps):
                    if s["state"] == "running":
                        s["state"], s["seconds"] = "done", data.get("seconds")
                        break
            elif event == "result":
                job.result = data["result"]
                job.state, job.finished = "done", time.time()
                try:
                    self._store(job)
                except OSError as e:
                    job.result.setdefault("warnings", []).append(f"The run could not be saved to the history: {e}")
            elif event == "error":
                job.state, job.finished = "error", time.time()
                job.error = data
        self._reap(job)

    def _reap(self, job):
        try:
            job.process.join(timeout=5)
        except Exception:
            pass

    def get(self, job_id):
        with self.lock:
            j = self.jobs.get(job_id)
        if j is None:
            raise CaseError("That job was not found.")
        return j

    def cancel(self, job_id):
        j = self.get(job_id)
        if j.state == "running" and j.process is not None:
            j.state, j.finished = "cancelled", time.time()
            j.process.terminate()
            j.process.join(timeout=5)
            if j.process.is_alive():
                j.process.kill()
                j.process.join(timeout=5)
        return j

    def shutdown(self):
        for j in list(self.jobs.values()):
            if j.state == "running" and j.process is not None:
                j.process.terminate()

"""Fit of chosen inputs to measured data, and an optimiser of Pmax or efficiency over chosen inputs (Gate G40).

The inputs are the numeric inputs the Sweep tab offers (``jobs.SWEEP_PATH``, with the same refusal of an input the case does not
use). The fit is the engine's ``picaflor.analysis.fit`` (least squares on positive inputs, in ln x, scipy ``least_squares``): each
evaluation is a contact-mode solve of the case at the data's voltages (light I–V data, current density positive when the cell
generates) or the engine's ``analysis.qss_lifetime`` at the data's generations (lifetime data). The optimiser maximises Pmax or
the efficiency of the case's light I–V with ``scipy.optimize.minimize_scalar(method="bounded")`` for one input and
``scipy.optimize.minimize(method="Powell", bounds=...)`` for several. Both stop at a cap of evaluations, so the run-time estimate
is that cap times the estimate of one evaluation. Nothing here adds physics."""
from __future__ import annotations

import copy
import math
import time

import numpy as np

from . import cases
from .cases import CaseError, build_device, numerics_of

MAX_INPUTS = 4
MAX_EVALS = 200
DEFAULT_EVALS = {"fit": 40, "optimise": 25}
RESULT_FORMAT = 1


def _getpath(case, path):
    from .jobs import PHYSICS_NUMBERS
    parts = path.split(".")
    if parts[0] == "physics" and len(parts) == 2 and parts[1] in PHYSICS_NUMBERS:
        return (case.get("physics") or {}).get(parts[1], 0.0)        # 0 when the page has not set it (Gate G48)
    obj = case
    for p in path.split("."):
        obj = obj[int(p)] if isinstance(obj, list) else obj[p]
    return obj


def settings(case, opts):
    """Checked settings: mode ("fit" or "optimise"), inputs, bounds, start, data or target, cap of evaluations."""
    from . import jobs
    o = opts if isinstance(opts, dict) else {}
    mode = o.get("mode")
    if mode not in ("fit", "optimise"):
        raise CaseError("Choose a fit to data or an optimisation.")
    params = o.get("params")
    if not isinstance(params, list) or not (1 <= len(params) <= MAX_INPUTS) or len(set(params)) != len(params):
        raise CaseError(f"Choose from 1 to {MAX_INPUTS} different inputs.")
    bounds = o.get("bounds")
    if not isinstance(bounds, list) or len(bounds) != len(params):
        raise CaseError("Give a lowest and a highest value for each input.")
    from . import pvk_sweep
    kinds = {pvk_sweep.is_pvk(p) for p in params}
    if len(kinds) > 1:                                  # Gate G58
        raise CaseError("Choose inputs of the perovskite cell or of the silicon case, not both: the two are evaluated by different solvers.")
    pvk = kinds == {True}
    out = {"mode": mode, "params": [], "bounds": [], "x0": [], "perovskite": pvk}
    for p, b in zip(params, bounds):
        if not isinstance(p, str) or not jobs.SWEEP_PATH.match(p) or p.startswith("edge_cell.") or p.startswith("scale."):
            raise CaseError(f"{p!r} cannot be fitted or optimised here.")
        jobs.sweep_check(case, p)
        try:
            v0 = float(_getpath(case, p))
        except (KeyError, IndexError, TypeError, ValueError):
            raise CaseError(f"{p!r} is not a numeric input of this case.") from None
        lo, hi = cases._num(b[0] if isinstance(b, list) and len(b) == 2 else None, f"{p}: lowest value"), \
            cases._num(b[1] if isinstance(b, list) and len(b) == 2 else None, f"{p}: highest value")
        if not lo < hi:
            raise CaseError(f"{p}: the lowest value must be below the highest.")
        if mode == "fit" and lo <= 0:
            raise CaseError(f"{p}: the fit works on positive inputs; give a lowest value above 0.")
        out["params"].append(p)
        out["bounds"].append([lo, hi])
        out["x0"].append(min(max(v0, lo), hi))
    n = o.get("max_evals", DEFAULT_EVALS[mode])
    out["max_evals"] = cases._num(n, "Most evaluations", lo=3, hi=MAX_EVALS, integer=True)
    if mode == "fit":
        d = o.get("data") or {}
        kind = d.get("kind")
        if kind not in ("light_iv", "qss"):
            raise CaseError("The data are a light I–V (voltage, current density) or lifetimes (generation, effective lifetime).")
        if pvk and kind != "light_iv":
            raise CaseError("The perovskite cell is fitted to a light I–V only (voltage, current density).")
        rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) < 4 or len(rows) > 200:
            raise CaseError("Give from 4 to 200 lines of data.")
        clean = []
        for k, r in enumerate(rows, 1):
            if not isinstance(r, list) or len(r) < 2:
                raise CaseError(f"Data line {k}: give two numbers.")
            a, b2 = cases._num(r[0], f"Data line {k}, first number"), cases._num(r[1], f"Data line {k}, second number")
            if kind == "light_iv" and not (-1.0 <= a <= 2.0):
                raise CaseError(f"Data line {k}: the voltage must lie between −1 and 2 V.")
            if kind == "qss" and not (a > 0 and b2 > 0):
                raise CaseError(f"Data line {k}: the generation and the lifetime must be above 0.")
            if b2 == 0:
                raise CaseError(f"Data line {k}: a value of exactly 0 cannot be fitted in relative terms; leave the line out.")
            clean.append([a, b2])
        clean.sort(key=lambda r: r[0])
        out["data"] = {"kind": kind, "rows": clean}
    else:
        t = o.get("target", "efficiency")
        if t not in ("efficiency", "pmax"):
            raise CaseError("The target is the efficiency or the maximum power.")
        if pvk and t != "pmax":
            raise CaseError("The perovskite cell's light is a photon flux, not a power, so its efficiency is not defined; optimise the maximum power.")
        out["target"] = t
    return out


def _with(case, params, x):
    from .jobs import _setpath
    if params and params[0].startswith("perovskite."):  # Gate G58: the perovskite cell, its extras off
        from . import pvk_sweep
        return pvk_sweep.point_case(case, dict(zip(params, x)))
    c = copy.deepcopy(case)
    for p, v in zip(params, x):
        _setpath(c, p, float(v))
    return c


def measure_light(case, voltages, pvk=False):
    """Terminal current densities (A/cm², positive when generating) of the case at the voltages, contact mode; of the
    perovskite cell's states at rest with ``pvk`` (Gate G58)."""
    if pvk:
        from . import pvk_sweep
        return pvk_sweep.measure_light(case, voltages)
    from picaflor.simulate import Simulation
    from .jobs import terminal_currents
    sim = Simulation(build_device(case), numerics=numerics_of(case))
    return terminal_currents(case, sim, voltages)                    # following the densities when the case asks (Gate G48)


def measure_qss(case, gens):
    from picaflor import analysis
    return np.array([r["tau_eff"] for r in analysis.qss_lifetime(build_device(case), list(gens), numerics=numerics_of(case))], dtype=float)


def light_figure(case, target, pvk=False):
    if pvk:                                             # Gate G58
        from . import pvk_sweep
        return pvk_sweep.light_figure(case, target)
    from picaflor.simulate import Simulation
    n = int(((case.get("tasks") or {}).get("light_iv") or {}).get("n", 8))
    from .jobs import light_scan
    scan = light_scan(case, Simulation(build_device(case), numerics=numerics_of(case)), n)
    v = scan.efficiency if target == "efficiency" else scan.pmax
    return None if v is None else float(v)


def run(case, opts, emit=lambda *a, **k: None):
    s = settings(case, opts)
    t0 = time.perf_counter()
    hist = []
    if s["mode"] == "fit":
        from picaflor import analysis
        d = s["data"]
        xs, target = [r[0] for r in d["rows"]], np.array([r[1] for r in d["rows"]], dtype=float)
        devcase = {}

        def make(x):
            devcase["c"] = _with(case, s["params"], x)
            return devcase["c"]

        def meas(c):
            t = time.perf_counter()
            y = measure_light(c, xs, s["perovskite"]) if d["kind"] == "light_iv" else measure_qss(c, xs)
            hist.append({"x": [float(_getpath(c, p)) if not p.startswith("scale.") else None for p in s["params"]],
                         "rms_relative": float(np.sqrt(np.mean(((y - target) / np.abs(target)) ** 2)))})
            emit("step", name="Evaluation %d" % len(hist), state="done", seconds=time.perf_counter() - t)
            return y
        lo, hi = np.array([b[0] for b in s["bounds"]]), np.array([b[1] for b in s["bounds"]])
        x0 = np.clip(np.array(s["x0"], dtype=float), lo * (1 + 1e-9), hi * (1 - 1e-9))
        r = analysis.fit(make, x0, target, meas, bounds=(lo, hi), max_nfev=s["max_evals"])
        best = [float(v) for v in r.x]
        model = measure_light(_with(case, s["params"], best), xs, s["perovskite"]) if d["kind"] == "light_iv" else measure_qss(_with(case, s["params"], best), xs)
        # the standard error of each input from the Jacobian at the solution (in ln x, so a relative error) and the scatter left
        m, n = len(target), len(best)
        rel_std = [None] * n
        try:
            J = np.asarray(r.jac, dtype=float)
            if m > n:
                s2 = float(np.sum(np.asarray(r.fun, dtype=float) ** 2)) / (m - n)
                cov = np.linalg.pinv(J.T @ J) * s2
                rel_std = [float(math.sqrt(max(v, 0.0))) for v in np.diag(cov)]
        except (ValueError, np.linalg.LinAlgError):
            pass
        res = {"mode": "fit", "params": s["params"], "x0": s["x0"], "x": best, "bounds": s["bounds"], "success": bool(r.success),
               "relative_standard_error": rel_std,
               "message": str(r.message), "evaluations": len(hist), "data": d, "model": [float(v) for v in model],
               "rms_relative": float(np.sqrt(np.mean(((model - target) / np.abs(target)) ** 2)))}
    else:
        from scipy.optimize import minimize, minimize_scalar
        sign = -1.0

        def f(x):
            x = np.atleast_1d(x)
            t = time.perf_counter()
            v = light_figure(_with(case, s["params"], x), s["target"], s["perovskite"])
            hist.append({"x": [float(a) for a in x], "value": v})
            emit("step", name="Evaluation %d" % len(hist), state="done", seconds=time.perf_counter() - t)
            return 1e30 if v is None else sign * v
        if len(s["params"]) == 1:
            lo, hi = s["bounds"][0]
            r = minimize_scalar(f, bounds=(lo, hi), method="bounded", options={"maxiter": s["max_evals"], "xatol": 1e-4 * (hi - lo)})
            xb = [float(r.x)]
        else:
            r = minimize(f, np.array(s["x0"], dtype=float), method="Powell", bounds=s["bounds"], options={"maxfev": s["max_evals"], "xtol": 1e-4, "ftol": 1e-9})
            xb = [float(v) for v in np.atleast_1d(r.x)]
        best = max((h for h in hist if h["value"] is not None), key=lambda h: h["value"], default=None)
        if best is None:
            raise CaseError("No evaluation of the optimiser gave a result; narrow the bounds.")
        res = {"mode": "optimise", "params": s["params"], "target": s["target"], "bounds": s["bounds"], "x0": s["x0"],
               "x": best["x"], "value": best["value"], "x_method": xb, "success": bool(getattr(r, "success", True)),
               "message": str(getattr(r, "message", "")), "evaluations": len(hist)}
    res["history"] = hist
    res["seconds"] = time.perf_counter() - t0
    res["format"] = RESULT_FORMAT
    return res


def evaluation_case(case, s):
    """The case whose Run-tab estimate is the cost of one evaluation: a light I–V of as many points as the data (fit to I–V data:
    a sweep at those voltages), the lifetime task at the data's generations, or the case's own light I–V (optimiser)."""
    c = copy.deepcopy(case)
    t = c.setdefault("tasks", {})
    for k, v in t.items():
        if isinstance(v, dict):
            v["on"] = False
    if s["mode"] == "fit" and s["data"]["kind"] == "qss":
        rows = s["data"]["rows"]
        t["qss"] = dict(t.get("qss") or {}, on=True, n=len(rows), gmin=rows[0][0], gmax=rows[-1][0])
    else:
        t.setdefault("light_iv", {})
        t["light_iv"]["on"] = True
        if s["mode"] == "fit":
            t["light_iv"]["n"] = len(s["data"]["rows"])
    return c

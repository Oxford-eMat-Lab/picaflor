"""The program fit of the light I-V: a two-diode fit made by this program (the "program fit"). The engine's own fit
(PC3D's, the "PC3D fit") is left as it is in the engine and is no longer shown. Gate G15 added `run`, the fitter with options.

Model: J = JL - J01 (exp(vj/Vt) - 1) - J02 (exp(vj/(n2 Vt)) - 1) - Gsh vj, vj = V + J Rs.
For fixed Rs and n2 the four unknowns are linear, so each pair (Rs, n2) is a weighted linear least-squares problem.
The weights are relative: every point counts by its error divided by max(|J|, floor), with floor = 5 % of the
largest |J|, so the low-current points near open circuit weigh as much as the high-current ones. The scan over
Rs and n2 is a plain grid with one refinement, so the result does not depend on a start value."""
import math
import numpy as np
from scipy.optimize import nnls

KB_EV = 8.617333262e-5


def _solve(v, j, rs, n2, vt, w):
    vj = v + j * rs
    e1 = np.expm1(np.minimum(vj / vt, 80.0))
    e2 = np.expm1(np.minimum(vj / (n2 * vt), 80.0))
    a = np.column_stack([np.ones_like(v), -e1, -e2, -vj])        # j = a . (JL, J01, J02, Gsh)
    aw, jw = a * w[:, None], j * w
    sol, _ = nnls(aw, jw)                      # JL, J01, J02 and Gsh are all non-negative
    return sol, float(np.sum((aw @ sol - jw) ** 2))


def fit(points, temperature_c, rs_guess=0.0, n2_range=(1.0, 2.5), v_range=None, free_n2=True, relative=True):
    """points: rows (V, J, P) with J in A/cm2 (generating positive). Returns a dict or None."""
    pts = [(float(p[0]), float(p[1])) for p in points]
    if v_range is not None:
        pts = [p for p in pts if v_range[0] <= p[0] <= v_range[1]]
    if len(pts) < 6:
        return None
    v = np.array([p[0] for p in pts])
    j = np.array([p[1] for p in pts])
    vt = KB_EV * (temperature_c + 273.15)
    floor = 0.05 * float(np.max(np.abs(j)))
    w = 1.0 / np.maximum(np.abs(j), floor) if relative else np.ones_like(j)
    n2s = list(np.linspace(n2_range[0], n2_range[1], 16)) if free_n2 else [2.0]
    rss = list(np.linspace(0.0, max(4.0 * rs_guess, 2.0), 41))
    best = None
    for rs in rss:
        for n2 in n2s:
            try:
                sol, sse = _solve(v, j, rs, n2, vt, w)
            except np.linalg.LinAlgError:
                continue
            if best is None or sse < best[0]:
                best = (sse, rs, n2, sol)
    if best is None:
        return None
    _, rs0, n20, _ = best
    d_rs = (rss[1] - rss[0]) if len(rss) > 1 else 0.1
    d_n = (n2s[1] - n2s[0]) if len(n2s) > 1 else 0.0
    for rs in np.linspace(max(rs0 - d_rs, 0.0), rs0 + d_rs, 21):
        for n2 in (np.linspace(max(n2_range[0], n20 - d_n), min(n2_range[1], n20 + d_n), 11) if free_n2 else [2.0]):
            sol, sse = _solve(v, j, rs, n2, vt, w)
            if sse < best[0]:
                best = (sse, rs, n2, sol)
    sse, rs, n2, sol = best
    model = _model(v, rs, n2, vt, sol)
    rel = (model - j) / np.maximum(np.abs(j), floor)
    return {"jl": float(sol[0]), "j01": float(sol[1]), "j02": float(sol[2]), "gsh": float(sol[3]), "rs": float(rs),
            "n2": float(n2), "rms_relative": float(np.sqrt(np.mean(rel ** 2))), "max_relative": float(np.max(np.abs(rel))),
            "n_points": int(len(pts))}


def _model(v, rs, n2, vt, sol):
    out = []
    for vi in np.atleast_1d(v):
        jj = sol[0]
        for _ in range(80):
            vj = vi + jj * rs
            e1, e2 = math.exp(min(vj / vt, 80)), math.exp(min(vj / (n2 * vt), 80))
            f = jj - (sol[0] - sol[1] * (e1 - 1) - sol[2] * (e2 - 1) - sol[3] * vj)
            df = 1 + rs * (sol[1] * e1 / vt + sol[2] * e2 / (n2 * vt) + sol[3])
            step = f / df
            jj -= step
            if abs(step) < 1e-15:
                break
        out.append(jj)
    return np.array(out)


def curve(res, temperature_c, voc, n=90):
    vt = KB_EV * (temperature_c + 273.15)
    v = np.array([1.04 * voc * k / n for k in range(n + 1)])
    sol = (res["jl"], res["j01"], res["j02"], res["gsh"])
    return {"v": v.tolist(), "j": _model(v, res["rs"], res["n2"], vt, sol).tolist()}


def rms_relative_of(points, temperature_c, jl, j01, j02, gsh, rs, n2=2.0):
    """The same relative error for any parameter set, so the engine's fit and this one are compared alike."""
    pts = np.array([[p[0], p[1]] for p in points], float)
    vt = KB_EV * (temperature_c + 273.15)
    floor = 0.05 * float(np.max(np.abs(pts[:, 1])))
    m = _model(pts[:, 0], rs, n2, vt, (jl, j01, j02, gsh))
    rel = (m - pts[:, 1]) / np.maximum(np.abs(pts[:, 1]), floor)
    return float(np.sqrt(np.mean(rel ** 2))), float(np.max(np.abs(rel)))


# ---------------------------------------------------------------------- Gate G15: the fitter with options
DEFAULTS = {"weights": "relative", "n2": 2.0, "n2_free": False, "n2_min": 1.0, "n2_max": 2.5, "rs_mode": "fit", "rs": 0.0,
            "gsh": True, "v_min": None, "v_max": None}
RS_SEARCH = (0.0, 5.0)           # Ω·cm², the search range when Rs is fitted
MIN_POINTS = 6
FLOOR_FRACTION = 0.05            # floor of the relative error: 5 % of the largest |J| of the points used


def _num(opts, key, label, lo=None, hi=None, none_ok=False):
    v = opts.get(key)
    if v is None or v == "":
        if none_ok:
            return None
        raise ValueError(f"{label} must be a number.")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        try:
            v = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a number.")
    v = float(v)
    if not math.isfinite(v):
        raise ValueError(f"{label} must be a finite number.")
    if lo is not None and v < lo:
        raise ValueError(f"{label} must be at least {lo:g}.")
    if hi is not None and v > hi:
        raise ValueError(f"{label} must be at most {hi:g}.")
    return v


def check_options(options):
    """The options with the defaults filled in, or a ValueError that names the option."""
    if options is None:
        options = {}
    if not isinstance(options, dict):
        raise ValueError("The fit options must be an object.")
    o = dict(DEFAULTS)
    o.update({k: v for k, v in options.items() if k in DEFAULTS})
    if o["weights"] not in ("relative", "unit"):
        raise ValueError("The weighting must be \"relative\" or \"unit\".")
    o["n2_free"] = bool(o["n2_free"])
    o["gsh"] = bool(o["gsh"])
    if o["rs_mode"] not in ("fit", "fixed"):
        raise ValueError("The series resistance must be fitted (\"fit\") or fixed (\"fixed\").")
    o["n2"] = _num(o, "n2", "The second ideality factor n2", 1.0, 3.0)
    o["n2_min"] = _num(o, "n2_min", "The lower limit of the n2 range", 1.0, 3.0)
    o["n2_max"] = _num(o, "n2_max", "The upper limit of the n2 range", 1.0, 3.0)
    if o["n2_free"] and not o["n2_min"] < o["n2_max"]:
        raise ValueError("The lower limit of the n2 range must be below the upper limit.")
    o["rs"] = _num(o, "rs", "The fixed series resistance", 0.0, 20.0) if o["rs_mode"] == "fixed" else float(o["rs"] or 0.0)
    o["v_min"] = _num(o, "v_min", "The lowest voltage of the window", none_ok=True)
    o["v_max"] = _num(o, "v_max", "The highest voltage of the window", none_ok=True)
    if o["v_min"] is not None and o["v_max"] is not None and not o["v_min"] < o["v_max"]:
        raise ValueError("The lowest voltage of the window must be below the highest.")
    return o


def _columns(v, j, rs, n2, vt):
    vj = v + j * rs
    e1 = np.expm1(np.minimum(vj / vt, 80.0))
    e2 = np.expm1(np.minimum(vj / (n2 * vt), 80.0))
    return np.column_stack([np.ones_like(v), -e1, -e2, -vj])           # j = a . (JL, J01, J02, Gsh)


def _solve_opt(v, j, rs, n2, vt, w, gsh_ok):
    a = _columns(v, j, rs, n2, vt)
    if not gsh_ok:
        a = a[:, :3]
    aw, jw = a * w[:, None], j * w
    sol, _ = nnls(aw, jw)
    if not gsh_ok:
        sol = np.append(sol, 0.0)
    return sol, float(np.sum((aw @ sol[:aw.shape[1]] - jw) ** 2))


def _voc_of(v, j):
    for k in range(len(v) - 1):
        if j[k] > 0 >= j[k + 1]:
            return float(v[k] + j[k] * (v[k + 1] - v[k]) / (j[k] - j[k + 1]))
    return float(np.max(v))


def run(points, temperature_c, options=None):
    """The program fit with options (see DEFAULTS). points: rows (V, J, ...) with J in A/cm2, generating positive."""
    o = check_options(options)
    try:
        pts = [(float(p[0]), float(p[1])) for p in points]
    except (TypeError, ValueError, IndexError):
        raise ValueError("The points must be rows of voltage and current density.")
    if not all(math.isfinite(a) and math.isfinite(b) for a, b in pts):
        raise ValueError("The points must be finite numbers.")
    if len(pts) < MIN_POINTS:
        raise ValueError(f"The fit needs at least {MIN_POINTS} points; {len(pts)} given.")
    lo = -math.inf if o["v_min"] is None else o["v_min"]
    hi = math.inf if o["v_max"] is None else o["v_max"]
    used = [p for p in pts if lo <= p[0] <= hi]
    if len(used) < MIN_POINTS:
        raise ValueError(f"Only {len(used)} points lie inside the voltage window; at least {MIN_POINTS} are needed.")
    v = np.array([p[0] for p in used]); j = np.array([p[1] for p in used])
    vt = KB_EV * (float(temperature_c) + 273.15)
    floor = FLOOR_FRACTION * float(np.max(np.abs(j)))
    if floor <= 0:
        raise ValueError("The currents of the points are all zero.")
    w = 1.0 / np.maximum(np.abs(j), floor) if o["weights"] == "relative" else np.ones_like(j)
    gsh_ok = o["gsh"]
    free = o["n2_free"]
    rs_fixed = o["rs_mode"] == "fixed"
    n2s = list(np.linspace(o["n2_min"], o["n2_max"], 31)) if free else [o["n2"]]
    rss = [o["rs"]] if rs_fixed else list(np.linspace(RS_SEARCH[0], RS_SEARCH[1], 101))
    cells = []
    for rs in rss:
        for n2 in n2s:
            try:
                sol, sse = _solve_opt(v, j, rs, n2, vt, w, gsh_ok)
            except np.linalg.LinAlgError:
                continue
            cells.append((sse, rs, n2, sol))
    if not cells:
        raise ValueError("The fit did not converge for these points.")
    cells.sort(key=lambda c: c[0])
    best = cells[0]
    if not (rs_fixed and not free):
        # polish the four best cells of the grid with a bounded simplex search in the free nonlinear parameters (Rs, n2)
        from scipy.optimize import minimize
        lo_b = ([] if rs_fixed else [RS_SEARCH[0]]) + ([o["n2_min"]] if free else [])
        hi_b = ([] if rs_fixed else [RS_SEARCH[1]]) + ([o["n2_max"]] if free else [])

        def unpack(x):
            x = list(x)
            return (o["rs"] if rs_fixed else x.pop(0)), (x.pop(0) if free else o["n2"])

        def f(x):
            rs, n2 = unpack(x)
            try:
                return _solve_opt(v, j, rs, n2, vt, w, gsh_ok)[1]
            except np.linalg.LinAlgError:
                return float("inf")
        seen = []
        for c in cells:
            if len(seen) >= 4:
                break
            if all(abs(c[1] - q[1]) > 1e-9 or abs(c[2] - q[2]) > 1e-9 for q in seen):
                seen.append(c)
        for c in seen:
            x0 = ([] if rs_fixed else [c[1]]) + ([c[2]] if free else [])
            r = minimize(f, x0, method="Nelder-Mead", bounds=list(zip(lo_b, hi_b)), options={"xatol": 1e-10, "fatol": 1e-300, "maxiter": 2000, "maxfev": 4000})
            rs, n2 = unpack(np.clip(r.x, lo_b, hi_b))
            sol, sse = _solve_opt(v, j, rs, n2, vt, w, gsh_ok)
            if sse < best[0]:
                best = (sse, rs, n2, sol)
    sse, rs, n2, sol = best
    sol = np.array(sol, float)
    model = _model(v, rs, n2, vt, sol)
    rel = (model - j) / np.maximum(np.abs(j), floor)
    # standard errors of the linear parameters at the fitted Rs and n2: s2 (A'A)^-1 of the weighted design matrix, active set only
    a = _columns(v, j, rs, n2, vt) * w[:, None]
    active = [i for i in range(4) if sol[i] > 0 and (i < 3 or gsh_ok)]
    se = {k: None for k in ("jl", "j01", "j02", "gsh")}
    corr = None
    cond = None
    if active:
        aa = a[:, active]
        cond = float(np.linalg.cond(aa))
        dof = len(v) - len(active)
        if dof > 0:
            try:
                cov = (sse / dof) * np.linalg.inv(aa.T @ aa)
                for k, name in zip(range(4), ("jl", "j01", "j02", "gsh")):
                    if k in active:
                        se[name] = float(math.sqrt(max(cov[active.index(k), active.index(k)], 0.0)))
                if 1 in active and 2 in active:
                    i1, i2 = active.index(1), active.index(2)
                    d = math.sqrt(cov[i1, i1] * cov[i2, i2])
                    corr = float(cov[i1, i2] / d) if d > 0 else None
            except np.linalg.LinAlgError:
                pass
    voc = _voc_of(v, j)
    notes = []
    if free and (n2 - o["n2_min"] < 1e-9 or o["n2_max"] - n2 < 1e-9):
        notes.append("n2 is at an edge of its range (%.3g to %.3g): the data do not fix it; the range limits it." % (o["n2_min"], o["n2_max"]))
    if sol[1] <= 0:
        notes.append("J01 is zero: the first diode is not needed for these points.")
    if sol[2] <= 0:
        notes.append("J02 is zero: the second diode is not needed for these points.")
    if gsh_ok and sol[3] <= 0:
        notes.append("The shunt conductance is zero (it is not allowed to be negative).")
    if o["rs_mode"] == "fit" and (rs < 1e-9 or rs > RS_SEARCH[1] - 1e-9):
        notes.append("Rs is at an edge of its search range (%g to %g Ω·cm²)." % RS_SEARCH)
    rms_rel = float(np.sqrt(np.mean(rel ** 2)))
    if rms_rel > 0.05:
        notes.append("The r.m.s. relative error is above 5 %: the two-diode model does not describe these points well.")
    cv = np.array([1.04 * voc * k / 90 for k in range(91)])
    return {"jl": float(sol[0]), "j01": float(sol[1]), "j02": float(sol[2]), "gsh": float(sol[3]), "rs": float(rs), "n2": float(n2),
            "se": se, "corr_j01_j02": corr, "cond": cond, "rms_relative": rms_rel, "max_relative": float(np.max(np.abs(rel))),
            "rms_absolute": float(np.sqrt(np.mean((model - j) ** 2))), "n_points": int(len(v)), "n_total": int(len(pts)),
            "options": o, "voc_data": voc, "notes": notes,
            "curve": {"v": cv.tolist(), "j": _model(cv, rs, n2, vt, sol).tolist()},
            "residuals": {"v": v.tolist(), "j": j.tolist(), "model": model.tolist(), "rel": rel.tolist()}}


def fit_request(body):
    """POST /api/fit: {points, temperature_c, options} -> the fit; a ValueError carries the sentence for the person."""
    if not isinstance(body, dict) or not isinstance(body.get("points"), list):
        raise ValueError("The request needs the list of points (rows of voltage and current density).")
    t = body.get("temperature_c", 25.0)
    try:
        t = float(t)
    except (TypeError, ValueError):
        raise ValueError("The temperature must be a number (°C).")
    return run(body["points"], t, body.get("options"))

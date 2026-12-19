"""Coating n,k: the optical model picaflor-s uses for a coating layer, its curves, a fit of a measured table to it, and the
CSV template.

picaflor-s describes a layer by five numbers (n at 2 eV, dn/dE in eV⁻¹, an absorption edge Eg in eV, k_band, k_FCA):

    n = n(2 eV) + dn/dE·(E − 2), n ≥ 1;   k = k_FCA·(λ/λ_Eg)³ + k_band·(E/Eg − 1)² above Eg   (λ_Eg = hc/Eg),

and Eg ≤ 0 means no edge (k is then the constant k_FCA). ``model_nk`` repeats the engine's ``PC3S._coating_layer``
without building a solver; the tests compare the two.
"""
from __future__ import annotations

import math

import numpy as np

from .cases import CaseError

HC = 1239.8424                      # eV·nm, PC3S's constant (picaflor_s.constants.HC)
LAM_MIN, LAM_MAX = 250.0, 2500.0    # nm, the range of an imported table
PARAM_NAMES = ("n2", "dn_de", "eg", "k_band", "k_fca")
LIMITS = {"n2": (1.0, 10.0), "dn_de": (-2.0, 2.0), "eg": (0.0, 6.0), "k_band": (0.0, 50.0), "k_fca": (0.0, 50.0)}


def check_params(p, what="The coating parameter set"):
    """Five finite numbers inside the limits, as a tuple of floats."""
    try:
        v = tuple(float(x) for x in p)
    except (TypeError, ValueError):
        raise CaseError(f"{what} needs five numbers: n at 2 eV, dn/dE, Eg, k_band, k_FCA.") from None
    if len(v) != 5:
        raise CaseError(f"{what} needs five numbers: n at 2 eV, dn/dE, Eg, k_band, k_FCA (it has {len(v)}).")
    for name, x in zip(PARAM_NAMES, v):
        lo, hi = LIMITS[name]
        if not (math.isfinite(x) and lo <= x <= hi):
            raise CaseError(f"{what}: {name} must lie between {lo:g} and {hi:g} (it is {x:g}).")
    return v


def model_nk(params, lam_nm):
    """(n, k) arrays of the picaflor-s coating model at the wavelengths ``lam_nm`` (nm)."""
    n2, dn, eg0, kb, kf = (float(x) for x in params)
    lam = np.atleast_1d(np.asarray(lam_nm, dtype=float))
    eph = HC / lam
    n = np.maximum(n2 + dn * (eph - 2.0), 1.0)
    eg = np.where(eg0 <= 0, eph, eg0)
    lam_eg = HC / eg
    k = kf * (lam / lam_eg) ** 3 + np.where(eph > eg, kb * (eph / eg - 1.0) ** 2, 0.0)
    return n, k


def curve(params, lam_from=300.0, lam_to=1200.0, count=91):
    lam = np.linspace(lam_from, lam_to, count)
    n, k = model_nk(params, lam)
    return lam, n, k


def sellmeier_curve(name, lam_from=300.0, lam_to=1200.0, count=91):
    """The full Sellmeier index n(λ) of a reference material, or None for a material without a formula."""
    from picaflor_s.defaults import SELLMEIER, sellmeier_index
    if name not in SELLMEIER:
        return None
    lam = np.linspace(lam_from, lam_to, count)
    return lam, sellmeier_index(name, lam)


# ---------------------------------------------------------------- fit of a table to the model
def parse_table(text):
    """Rows (λ nm, n, k) from CSV text: comma, semicolon, tab or space separated, '#' lines and a header line ignored.
    Raises CaseError with a plain message."""
    rows = []
    for ln, raw in enumerate(str(text).splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p for p in line.replace(";", ",").replace("\t", ",").replace(" ", ",").split(",") if p != ""]
        try:
            vals = [float(p) for p in parts]
        except ValueError:
            if not rows and all(not _isnum(p) for p in parts):      # the header line
                continue
            raise CaseError(f"Line {ln}: {raw.strip()[:40]!r} is not three numbers (wavelength in nm, n, k).") from None
        if len(vals) == 2:
            vals.append(0.0)                                          # n only: k = 0
        if len(vals) != 3:
            raise CaseError(f"Line {ln}: expected wavelength in nm, n and k (3 columns); found {len(vals)}.")
        rows.append((ln, *vals))
    if len(rows) < 4:
        raise CaseError(f"The table needs at least 4 rows of wavelength, n and k; it has {len(rows)}.")
    seen = set()
    for ln, lam, n, k in rows:
        if not (LAM_MIN <= lam <= LAM_MAX):
            raise CaseError(f"Line {ln}: the wavelength {lam:g} nm is outside {LAM_MIN:g}-{LAM_MAX:g} nm.")
        if not math.isfinite(n) or n < 1.0:
            raise CaseError(f"Line {ln}: n = {n:g} is below 1.")
        if not math.isfinite(k) or k < 0:
            raise CaseError(f"Line {ln}: k = {k:g} is negative.")
        if lam in seen:
            raise CaseError(f"Line {ln}: the wavelength {lam:g} nm appears twice.")
        seen.add(lam)
    rows.sort(key=lambda r: r[1])
    return np.array([[r[1], r[2], r[3]] for r in rows])


def _isnum(s):
    try:
        float(s)
        return True
    except ValueError:
        return False


def fit_table(table):
    """Fit the five-parameter model to a table [[λ, n, k], ...]. n is a straight line in photon energy (least squares);
    k is fitted for the edge Eg (0 = none, otherwise a scan of 0.2-6 eV refined to 1e-12 eV) with non-negative k_band and
    k_FCA. Returns dict(params, rms_n, rms_k, lam, n_model, k_model)."""
    from scipy.optimize import minimize_scalar
    t = np.asarray(table, dtype=float)
    lam, n, k = t[:, 0], t[:, 1], t[:, 2]
    eph = HC / lam
    a = np.vstack([np.ones_like(eph), eph - 2.0]).T
    (n2, dn), *_ = np.linalg.lstsq(a, n, rcond=None)
    kmax = float(k.max())
    w = 1.0 / np.maximum(k, 1e-3 * max(kmax, 1e-300))

    def basis(eg):
        f1 = np.ones_like(lam) if eg <= 0 else (lam * eg / HC) ** 3
        f2 = np.zeros_like(lam) if eg <= 0 else np.where(eph > eg, (eph / eg - 1.0) ** 2, 0.0)
        return f1, f2

    def solve(eg):
        f1, f2 = basis(eg)
        best = (np.inf, 0.0, 0.0)
        for cols in ((f2, f1), (f2,), (f1,)):
            m = np.vstack(cols).T * w[:, None]
            c, *_ = np.linalg.lstsq(m, k * w, rcond=None)
            if np.any(c < 0):
                continue
            kb, kf = (c[0], c[1]) if len(cols) == 2 else ((c[0], 0.0) if cols[0] is f2 else (0.0, c[0]))
            r = float(np.sum(((np.vstack(cols).T @ c) - k) ** 2 * w ** 2))
            if r < best[0]:
                best = (r, float(kb), float(kf))
        return best

    if kmax <= 0:
        params = (float(n2), float(dn), 0.0, 0.0, 0.0)
    else:
        grid = [0.0] + list(np.arange(0.2, 6.0001, 0.01))
        res = [(solve(g)[0], g) for g in grid]
        r0, g0 = min(res)
        lo, hi = max(0.0, g0 - 0.01), g0 + 0.01
        if g0 > 0:
            opt = minimize_scalar(lambda g: solve(g)[0], bounds=(max(lo, 1e-6), hi), method="bounded",
                                  options={"xatol": 1e-13})
            if opt.fun <= r0:
                g0 = float(opt.x)
        _, kb, kf = solve(g0)
        params = (float(n2), float(dn), float(g0), kb, kf)
    nm, km = model_nk(params, lam)
    warn = []
    if params[2] > 0 and int(np.sum(eph > params[2])) < 4:
        warn.append("Fewer than 4 points lie above the fitted absorption edge, so the edge and k_band are not well determined.")
    if params[2] > 0 and params[3] == 0.0 and params[4] == 0.0 and kmax > 0:
        warn.append("The fit found no absorption it could use; check the k column.")
    return {"warnings": warn, "params": [float(x) for x in params], "rms_n": float(np.sqrt(np.mean((nm - n) ** 2))),
            "rms_k": float(np.sqrt(np.mean((km - k) ** 2))), "lam": lam.tolist(), "n_model": nm.tolist(),
            "k_model": km.tolist(), "n_data": n.tolist(), "k_data": k.tolist()}


def template_csv(params, name="", count=61):
    """A CSV file of the model's n,k at 250-1200 nm (the ultraviolet included, where an absorption edge shows), in the
    format the importer reads."""
    lam, n, k = curve(params, 250.0, 1200.0, count)
    head = ["# picaflor-s coating n,k table" + (f" of {name}" if name else ""),
            "# Columns: wavelength in nm, refractive index n, extinction coefficient k.",
            "# Lines that start with # are ignored; separators: comma, semicolon, tab or space; decimal point.",
            "# At least 4 rows between 250 and 2500 nm. picaflor-s describes a layer by five numbers, so the import fits",
            "# that model to these points (n as a straight line in photon energy, k as an edge plus a free-carrier term).",
            "wavelength_nm,n,k"]
    return "\n".join(head + [f"{float(a)!r},{float(b)!r},{float(c)!r}" for a, b, c in zip(lam, n, k)]) + "\n"


# ---------------------------------------------------------------- the three requests of the server
def _params_of(body):
    from .picaflor_s_cases import material_params
    if body.get("params") is not None:
        return check_params(body["params"]), str(body.get("name", ""))
    name = body.get("material")
    mats = material_params()
    custom = body.get("custom") or {}
    if isinstance(custom, dict) and name in custom:
        return check_params(custom[name], f"The custom material {name!r}"), name
    if name in mats:
        return tuple(mats[name]["params"]), name
    raise CaseError(f"{name!r} is not a known coating material.")


def curve_request(body):
    """n(λ), k(λ) of a material or a parameter set, with the Sellmeier curve for the reference materials."""
    params, name = _params_of(body)
    lo = float(body.get("lam_from", 300.0))
    hi = float(body.get("lam_to", 1200.0))
    if not (LAM_MIN <= lo < hi <= LAM_MAX):
        raise CaseError(f"The wavelength range must lie inside {LAM_MIN:g}-{LAM_MAX:g} nm.")
    lam, n, k = curve(params, lo, hi, 91)
    sell = sellmeier_curve(name, lo, hi, 91)
    return {"name": name, "params": list(params), "lam": lam.tolist(), "n": n.tolist(), "k": k.tolist(),
            "sellmeier": None if sell is None else {"lam": sell[0].tolist(), "n": sell[1].tolist()}}


def fit_request(body):
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        raise CaseError("The table is empty.")
    return fit_table(parse_table(text))


def template_request(body):
    params, name = _params_of(body)
    return template_csv(params, name)

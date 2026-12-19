"""Sweeps, the fit and the optimiser over the Perovskite tab's inputs (Gate G58). The page's own loops: each evaluation is the
tab's run (``pvk_tab.run_pvk``) of the case with one or more inputs changed and with the extras switched off (scans, quantum
efficiency, losses, measurements, emission shares, diffuse reflectance), or, for the fit, the engine's ``PVKStack.stabilised_iv``
at the data's voltages. Nothing here adds physics."""
from __future__ import annotations

import copy
import re
import time

import numpy as np

from .cases import CaseError

LAYER = r"thickness|eps|ec|ev|nc|nv"
PATH = re.compile(r"^perovskite\.(temperature|flux|alpha|series_r|(etl|htl)_(vn|vp|barrier|qf)|(etl|htl)_ic_(gamma|beta|v_min|v_max)"
                  r"|absorber\.(" + LAYER + r"|mu_n|mu_p|vacancies|mu_vacancy|ceiling|tau_n|tau_p|radiative|ion2_density|ion2_mu|ion2_ceiling)"
                  r"|(etl|htl)\.(" + LAYER + r"|doping|mu_major|mu_minor|radiative|lifetime))$")
#: what an evaluation leaves out: the tab's extras (each changes nothing of the stabilised curve)
EXTRAS_OFF = {"scans": False, "eqe": False, "losses": False, "emission": False, "diffuse": False}


def is_pvk(path) -> bool:
    return isinstance(path, str) and path.startswith("perovskite.")


def _get(raw, path):
    obj = raw
    for p in path.split(".")[1:]:
        obj = obj[p]
    return obj


def _set(raw, path, value):
    obj = raw
    parts = path.split(".")[1:]
    for p in parts[:-1]:
        obj = obj[p]
    obj[parts[-1]] = value


def check(case, path):
    """A plain sentence (CaseError) when ``path`` is not an input of the case's perovskite cell or changes nothing."""
    raw = case.get("perovskite")
    if not isinstance(raw, dict):
        raise CaseError("The case has no perovskite cell. Choose a set in the Perovskite tab to vary its inputs.")
    if not PATH.match(path or ""):
        raise CaseError(f"{path!r} is not an input of the perovskite cell that can be varied.")
    k = path.split(".", 1)[1]
    if k in ("flux", "alpha") and raw.get("light") != "beer":
        raise CaseError("The light is the optical stack, so the Beer–Lambert flux and absorption coefficient change nothing. Choose Beer–Lambert light in the Perovskite tab to vary them.")
    m = re.match(r"(etl|htl)_ic_(.*)", k)
    m_ic = m
    if m:
        if not raw.get(m.group(1) + "_ic"):
            raise CaseError(f"The velocities at the {m.group(1).upper()} interface are not set by the ions, so this input changes nothing. Switch the coupling on to vary it.")
        form = raw.get(m.group(1) + "_ic_form", "power")
        if m.group(2) in ("gamma", "beta") and (m.group(2) == "gamma") != (form == "power"):
            raise CaseError(f"The law at the {m.group(1).upper()} interface is {form}, so this coefficient is not used.")
        if m.group(2) in ("v_min", "v_max") and raw.get(k) in (None, ""):
            raise CaseError("This bound is empty (no bound). Type a value in the Perovskite tab to vary it.")
    m = re.match(r"(etl|htl)_barrier", k)
    if m and raw.get(k) in (None, ""):
        raise CaseError(f"The contact at the {m.group(1).upper()} is ohmic (no barrier typed). Type a barrier to vary it.")
    if k.startswith("absorber.ion2_") and (raw.get("absorber") or {}).get("ion2", "off") == "off":
        raise CaseError("The second mobile species is off, so its inputs change nothing. Switch it on to vary them.")
    if k.endswith("_qf") and raw.get(k) in (None, ""):  # an empty (or not yet typed) fixed charge is 0
        return
    if m_ic and k not in raw:                          # a coupling's input not yet typed: the tab's default (pvk_more.IC_DEFAULTS)
        return
    try:
        float(_get(raw, path))
    except (KeyError, TypeError, ValueError):
        raise CaseError(f"{path!r} is not a numeric input of this case.") from None


def point_case(case, values: dict):
    """The case of one evaluation: the inputs set, the extras switched off."""
    c = copy.deepcopy(case)
    raw = c["perovskite"]
    for p, v in values.items():
        _set(raw, p, float(v))
    raw.update(EXTRAS_OFF)
    m = raw.get("measurements")
    if isinstance(m, dict):
        for v in m.values():
            if isinstance(v, dict):
                v["on"] = False
    return c


def settings_of(c):
    from . import pvk_tab
    return pvk_tab.pvk_settings(c)


def figures(case):
    """The figures of one evaluation, as the tab reports them (those of the terminal curve with a series resistance)."""
    from . import pvk_tab
    r = pvk_tab.run_pvk(case)
    f = (r.get("series") or {}).get("figures") or r["figures"]
    return f


def run_sweep(case, param, values, emit=lambda *a, **k: None):
    check(case, param)
    vals = [float(v) for v in values]
    for v in vals:                                     # every value checked by the tab's own settings before the first solve
        try:
            settings_of(point_case(case, {param: v}))
        except CaseError as e:
            raise CaseError(f"At {param.split('.', 1)[1]} = {v:.6g}: {e}") from None
    points = []
    t0 = time.perf_counter()
    for i, v in enumerate(vals):
        emit("step", name=f"{param} = {v:.6g}", state="running", index=i, total=len(vals))
        t = time.perf_counter()
        f = figures(point_case(case, {param: v}))
        points.append({"x": v, "voc": f.get("voc"), "isc": f.get("jsc"), "ff": f.get("ff"), "pmax": f.get("pmax"),
                       "efficiency": None, "converged": True, "perovskite": True})
        emit("point", point=points[-1], index=i, total=len(vals), seconds=time.perf_counter() - t)
    return {"param": param, "points": points, "seconds": time.perf_counter() - t0, "perovskite": True}


def measure_light(case, voltages):
    """Current densities (A/cm², positive when generating) of the stack's states at rest at the voltages (terminal voltages
    behind the series resistance), from the engine's ``PVKStack.stabilised_iv``."""
    from . import pvk_tab
    pvk_tab.prepare(case)
    s = pvk_tab.pvk_settings(case)
    if s.get("model") == "reduced":
        raise CaseError("The fit of the perovskite cell uses the stack solver; choose it in Model and solver.")
    G, _ = pvk_tab.generation(s)
    st, _ = pvk_tab.stack(s, G)
    pts = st.stabilised_iv([float(v) for v in voltages], series_resistance=s.get("series_r") or None)
    return np.array([float(p.J) for p in pts], dtype=float)


def light_figure(case, target):
    if target != "pmax":
        raise CaseError("The perovskite cell's light is a photon flux, not a power, so its efficiency is not defined; optimise the maximum power.")
    v = figures(case).get("pmax")
    return None if v is None else float(v)

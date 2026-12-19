"""Field explorers: the solved fields of picaflor at the maximum power point, and those of picaflor-s in its box.

Arrays travel as base64 text of little-endian float64 (``pack``), so the browser receives exactly the numbers the
engine produced and a test can compare them bit for bit. Void nodes (above a texture) are NaN.
"""
from __future__ import annotations

import base64
import math
import time
import warnings
from dataclasses import replace

import numpy as np

from .cases import CaseError, build_device, currents_unavailable, numerics_of


def pack(a):
    return base64.b64encode(np.ascontiguousarray(np.asarray(a, dtype="<f8")).tobytes()).decode("ascii")


def unpack(text, shape=None):
    a = np.frombuffer(base64.b64decode(text), dtype="<f8")
    return a if shape is None else a.reshape(shape)


def _lst(a):
    """A JSON-safe list: NaN (the void) becomes None."""
    return [None if (isinstance(v, float) and v != v) else v for v in np.asarray(a, dtype=float).tolist()]


def _f(x):
    x = float(x)
    return x if math.isfinite(x) else None


# ---------------------------------------------------------------- picaflor at the maximum power point
#: key -> (label, unit, kind): kind "pos" = positive (log scale offered), "sig" = signed
picaflor_FIELDS = {
    "gamma": ("Excess carrier density Γ", "cm⁻³", "pos"), "p": ("Hole density p = p0 + Γ", "cm⁻³", "pos"),
    "n": ("Electron density n = n0 + Γ", "cm⁻³", "pos"),
    "qfls": ("Quasi-Fermi-level splitting Vt·ln(p·n/ni²)", "V", "sig"), "gen": ("Generation G", "cm⁻³ s⁻¹", "pos"),
    "recomb": ("Bulk recombination R", "cm⁻³ s⁻¹", "pos"), "net": ("Net recombination R − G", "cm⁻³ s⁻¹", "sig"),
    "ggx": ("∂Γ/∂x", "cm⁻⁴", "sig"), "ggy": ("∂Γ/∂y", "cm⁻⁴", "sig"), "ggz": ("∂Γ/∂z", "cm⁻⁴", "sig"),
    "ex": ("Electric field Ex = −∂Ψ/∂x", "V/cm", "sig"), "ey": ("Electric field Ey = −∂Ψ/∂y", "V/cm", "sig"),
    "ez": ("Electric field Ez = −∂Ψ/∂z", "V/cm", "sig"), "emag": ("Electric field magnitude", "V/cm", "pos"),
    "jpx": ("Hole current density Jp,x", "A/cm²", "sig"), "jpy": ("Hole current density Jp,y", "A/cm²", "sig"),
    "jpz": ("Hole current density Jp,z", "A/cm²", "sig"), "jpmag": ("Hole current density |Jp|", "A/cm²", "pos"),
    "jnx": ("Electron current density Jn,x", "A/cm²", "sig"), "jny": ("Electron current density Jn,y", "A/cm²", "sig"),
    "jnz": ("Electron current density Jn,z", "A/cm²", "sig"), "jnmag": ("Electron current density |Jn|", "A/cm²", "pos"),
    "jx": ("Total current density Jx", "A/cm²", "sig"), "jy": ("Total current density Jy", "A/cm²", "sig"),
    "jz": ("Total current density Jz", "A/cm²", "sig"), "jmag": ("Total current density |J|", "A/cm²", "pos"),
}
CURRENT_KEYS = ("jpx", "jpy", "jpz", "jpmag", "jnx", "jny", "jnz", "jnmag", "jx", "jy", "jz", "jmag")


def picaflor_fields(sim, res):
    """The fields of the solve that has just been made on ``sim`` (``res`` its result), as dict key -> array in the
    order (x, z) for 2D and (x, y, z) for 3D. Currents are formed as the engine's free-energy routine forms them:
    Jp = −q·Dp·((p0 + Γ)·∂Ψ/Vt + ∂Γ), Jn = −q·Dn·((n0 + Γ)·∂Ψ/Vt − ∂Γ)."""
    from picaflor.units import Q
    sv, dev, b3 = sim.solver, sim.dev, sim.b3d
    sv._grad_gamma_psi()
    e = sv.eq
    if b3:
        gg, gp = (sv.vGGX, sv.vGGY, sv.vGGZ), (sv.vGPX, sv.vGPY, sv.vGPZ)
        axes = "xyz"
    else:
        gg, gp = (sv.vGradGX, sv.vGradGZ), (sv.vGradPX, sv.vGradPZ)
        axes = "xz"
    gam = np.asarray(sv.vGamma, dtype=float)
    out = {"gamma": gam.copy(), "p": e.p0 + gam, "n": e.n0 + gam}
    out["qfls"] = e.vt * np.log((e.p0 + gam) * (e.n0 + gam) / e.ni ** 2)        # equilibrium ni of the engine
    gen = np.asarray(sim._g(sim.gen), dtype=float)
    rec = np.asarray(sv.vRecomb, dtype=float)
    out["gen"], out["recomb"], out["net"] = gen, rec, rec - gen
    for a, g in zip(axes, gg):
        out["gg" + a] = np.asarray(g, dtype=float)
    for a, g in zip(axes, gp):
        out["e" + a] = -np.asarray(g, dtype=float)
    out["emag"] = np.sqrt(sum(out["e" + a] ** 2 for a in axes))
    out["_axes"] = axes
    ph = dev.physics
    plain = ph.mobility == "pc3d" and ph.bgn == "none"
    out["_currents"] = bool(plain)
    if plain:
        vt, dn, dp = e.vt, dev.dn, dev.dp
        lp, ln = e.p0 + gam, e.n0 + gam
        for a, g1, g2 in zip(axes, gg, gp):
            out["jp" + a] = -Q * dp * (lp * np.asarray(g2) / vt + np.asarray(g1))
            out["jn" + a] = -Q * dn * (ln * np.asarray(g2) / vt - np.asarray(g1))
            out["j" + a] = out["jp" + a] + out["jn" + a]
        out["jpmag"] = np.sqrt(sum(out["jp" + a] ** 2 for a in axes))
        out["jnmag"] = np.sqrt(sum(out["jn" + a] ** 2 for a in axes))
        out["jmag"] = np.sqrt(sum(out["j" + a] ** 2 for a in axes))
    return out


def plane_currents(f, nx_weights=True):
    """Mean of Jz over each x(,y) plane, k = 0 .. nz-1 (trapezoid weights): list of floats."""
    jz = f["jz"]
    w = np.ones(jz.shape[0]); w[[0, -1]] = 0.5
    if jz.ndim == 2:
        return ((w @ jz) / (jz.shape[0] - 1)).tolist()
    wy = np.ones(jz.shape[1]); wy[[0, -1]] = 0.5
    return (np.einsum("i,ijk,j->k", w, jz, wy) / (jz.shape[0] - 1) / (jz.shape[1] - 1)).tolist()


def run_fields(case, opts, emit=lambda *a, **k: None):
    """Fields of the case at the maximum power point (or at ``opts["voltage"]``, the contact voltage in V)."""
    import picaflor
    from picaflor.simulate import Simulation
    from .jobs import _solution_near_mpp
    t0 = time.perf_counter()
    dev = build_device(case)
    num = numerics_of(case)
    emit("step", name="Preparing the device", state="running")
    sim = Simulation(dev, numerics=num)
    emit("step", name="Preparing the device", state="done", seconds=time.perf_counter() - t0)
    v = (opts or {}).get("voltage")
    if v is None:
        emit("step", name="Finding the maximum power point", state="running")
        t = time.perf_counter()
        n = int(((case.get("tasks") or {}).get("light_iv") or {}).get("n", 8))
        scan = sim.light_iv(n_increments=n)
        s = _solution_near_mpp(scan, dev.series_r)
        if s is None:
            raise CaseError("The light I–V has no converged point near the maximum power point.")
        v = float(s.voltage)
        emit("step", name="Finding the maximum power point", state="done", seconds=time.perf_counter() - t)
    emit("step", name="Solving at the maximum power point", state="running")
    t = time.perf_counter()
    res = sim.solve(float(v))
    f = picaflor_fields(sim, res)
    emit("step", name="Solving at the maximum power point", state="done", seconds=time.perf_counter() - t)
    axes = f.pop("_axes")
    has_cur = f.pop("_currents")
    shape = list(f["gamma"].shape)
    out = {"picaflor_version": picaflor.__version__, "voltage": float(v), "dimension": "3D" if sim.b3d else "2D",
           "shape": shape, "axes": axes,
           "x_mm": np.linspace(0, dev.width_mm, shape[0]).tolist(),
           "z_um": np.linspace(0, dev.height_um, shape[-1]).tolist(),
           "j_terminal": _f(res.j_terminal), "converged": bool(res.converged), "p_type": bool(dev.p_type),
           "fields": {}}
    if sim.b3d:
        out["y_mm"] = np.linspace(0, dev.length_mm, shape[1]).tolist()
    for k, a in f.items():
        label, unit, kind = picaflor_FIELDS[k]
        out["fields"][k] = {"label": label, "unit": unit, "kind": kind, "data": pack(a)}
    if has_cur:
        out["current_check"] = {"z_um": out["z_um"], "mean_jz": plane_currents(f),
                                "sign": 1.0 if dev.p_type else -1.0}
    else:
        out["currents_unavailable"] = currents_unavailable(dev.physics)
    try:
        from picaflor.contact_flux import contact_currents
    except ImportError:                          # an engine without the module: the explorer works without this check
        contact_currents = None
    if contact_currents is not None:
        cc = contact_currents(sim.solver)       # current through the contacts, from the solver's own contact terms
        out["contact_currents"] = {"holes": cc["holes"], "electrons": cc["electrons"], "front": cc["front"], "rear": cc["rear"],
                                   "j_terminal": float(res.j_terminal),
                                   "text": "Contact currents (A/cm² of cell area): hole contacts %.5g, electron contacts %.5g; terminal %.5g. "
                                           "Both contact sums equal the terminal current to the convergence of the solve." % (cc["holes"], cc["electrons"], float(res.j_terminal))}
    out["seconds"] = time.perf_counter() - t0
    return out


# ---------------------------------------------------------------- picaflor-s in its box
def _band_narrowing_mev(s):
    """ΔEg = Vp + Vn (meV) at every node of the box in the current state, from the engine's ``band_narrowing()`` (the static narrowing and
    the defect part with PC3S's model, the full self-consistent shift with Schenk)."""
    vp, vn = s.band_narrowing()
    return 1000.0 * (np.asarray(vp, float) + np.asarray(vn, float)) * np.ones(s.psi.shape)


picaflor_s_VOLT_FIELDS = {          # kept for every voltage
    "psi": ("Electrostatic potential ψ", "V", "sig"), "phip": ("Hole quasi-Fermi potential φp", "V", "sig"),
    "phin": ("Electron quasi-Fermi potential φn", "V", "sig"), "p": ("Hole density p", "cm⁻³", "pos"),
    "n": ("Electron density n", "cm⁻³", "pos"), "R": ("Recombination rate R", "cm⁻³ s⁻¹", "pos"),
    "jz": ("Total current density Jz (Γ-corrected)", "A/cm²", "sig"),
    "dEg": ("Band-gap narrowing ΔEg = Vp + Vn", "meV", "pos"),
    "mun": ("Electron mobility μn", "cm²/(V s)", "pos"), "mup": ("Hole mobility μp", "cm²/(V s)", "pos"),
}
picaflor_s_FIRST_FIELDS = {         # kept for the first voltage only
    "split": ("Quasi-Fermi splitting φp − φn", "V", "sig"), "G": ("Generation G", "cm⁻³ s⁻¹", "pos"),
    "jpx": ("Hole current Jp,x", "A/cm²", "sig"), "jpy": ("Hole current Jp,y", "A/cm²", "sig"),
    "jpz": ("Hole current Jp,z", "A/cm²", "sig"), "jpmag": ("Hole current |Jp|", "A/cm²", "pos"),
    "jnx": ("Electron current Jn,x", "A/cm²", "sig"), "jny": ("Electron current Jn,y", "A/cm²", "sig"),
    "jnz": ("Electron current Jn,z", "A/cm²", "sig"), "jnmag": ("Electron current |Jn|", "A/cm²", "pos"),
    "ex": ("Electric field Ex", "V/cm", "sig"), "ey": ("Electric field Ey", "V/cm", "sig"),
    "ez": ("Electric field Ez", "V/cm", "sig"), "emag": ("Electric field magnitude", "V/cm", "pos"),
}
PROFILE_KEYS = ("psi", "phip", "phin", "p", "n", "R", "jp_z", "jn_z", "jz", "dEg", "mun", "mup")
LOCATIONS = ("apex", "valley", "mid")


def explore_options(opts):
    """Validated explorer options: ``mode`` (one of the five picaflor-s modes, or None for the Recombination macro's own),
    ``voltages`` (V; mV in Lateral mode; Open mode takes none) and ``light`` (never in Lateral mode)."""
    from .picaflor_s_cases import MODE_KEYS
    o = opts or {}
    mode = o.get("mode")
    if mode is not None and mode not in MODE_KEYS:
        raise CaseError("The mode must be one of " + ", ".join(MODE_KEYS) + ".")
    volts = o.get("voltages", [0.3, 0.5, 0.7])
    if not isinstance(volts, list) or not (1 <= len(volts) <= 6):
        raise CaseError("Give between 1 and 6 voltages.")
    lo, hi, unit = (0.01, 100.0, "mV") if mode == "Lateral" else (-0.2, 1.2, "V")
    vs = []
    for v in volts:
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not (lo <= float(v) <= hi):
            raise CaseError("Each voltage must be a number between %g and %g %s." % (lo, hi, unit))
        vs.append(float(v))
    if mode == "Open":
        vs = [0.0]                                    # an open box has no applied voltage
    light = bool(o.get("light", False)) and mode != "Lateral"
    return {"voltages": vs, "light": light, "mode": mode}


def locate(ks):
    """(apex, valley, mid) columns (i, j) of the first-solid-node map: apex = lowest ks, valley = highest ks, mid = the
    column half-way between them; ties by C order."""
    ks = np.asarray(ks)
    a = tuple(int(x) for x in np.unravel_index(np.argmin(ks), ks.shape))
    v = tuple(int(x) for x in np.unravel_index(np.argmax(ks), ks.shape))
    m = (int(round((a[0] + v[0]) / 2)), int(round((a[1] + v[1]) / 2)))
    return {"apex": a, "valley": v, "mid": m}


def _currents(s, grad, carrier, F, axes=(1, 2, 3)):
    """Γ-corrected components of one carrier's current density on the whole grid (NaN in the void and for the axes
    not asked for)."""
    comp = np.full((3, s.nx, s.ny, s.nz), np.nan)
    for i in range(s.nx):
        for j in range(s.ny):
            for k in range(s.ks[i, j], s.nz):
                for ax in axes:
                    comp[ax - 1, i, j, k] = F.current_density(s, True, carrier, ax, i, j, k, grad_gamma=grad)
    return comp


def run_picaflor_s_explore(case, opts, emit=lambda *a, **k: None):
    from .picaflor_s_cases import build_pc3s_device, physics_of
    from picaflor_s import PC3S
    o = explore_options(opts)
    t0 = time.perf_counter()
    with warnings.catch_warnings(record=True) as wb:             # the engine's warning for Schenk with Boltzmann statistics is raised here
        warnings.simplefilter("always")
        dev = build_pc3s_device(case)
        mode = o["mode"] or (dev.contact_mode if dev.contact_mode in ("Floating", "FlatBand") else "Bipolar")
        emit("step", name="Preparing the box", state="running")
        t = time.perf_counter()
        s = PC3S(dev)
        s.dev = replace(dev, illumination="Dark", contact_mode=mode)
        s.reset()
        if o["light"]:
            s.solve_generation()
        emit("step", name="Preparing the box", state="done", seconds=time.perf_counter() - t)
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        out = explore_solves(s, mode, o, emit)
    out["warnings"] = sorted({f"{w.category.__name__}: {w.message}" for w in list(wb) + list(wl)})
    out["physics"] = physics_of(dev)
    out["seconds"] = time.perf_counter() - t0
    return out


def explore_solves(s, mode, o, emit=lambda *a, **k: None):
    """Solve the prepared box ``s`` (grid reset, light set up) at the voltages of ``o`` in ``mode`` and collect the fields.
    On the object of the Recombination macro the dark solves are reused from its cache and not repeated."""
    import picaflor_s
    from picaflor_s import fields as F
    from picaflor_s.constants import ELECTRONS, HOLES, MODES, Q
    o = explore_options(dict(o, mode=mode))
    t0 = time.perf_counter()
    cols = locate(s.ks)
    x_um, y_um, z_um = s.coordinates()
    out = {"picaflor_s_version": getattr(picaflor_s, "__version__", ""), "voltages": o["voltages"], "light": o["light"],
           "mode": mode, "voltage_unit": "mV" if mode == "Lateral" else ("" if mode == "Open" else "V"), "shape": [s.nx, s.ny, s.nz], "x_um": x_um.tolist(), "y_um": y_um.tolist(), "z_um": z_um.tolist(),
           "ks": np.asarray(s.ks).tolist(), "columns": {k: list(v) for k, v in cols.items()},
           "fields": {}, "profiles": {k: {} for k in LOCATIONS}, "bottom_check": []}
    void = ~np.asarray(s.active)
    store = {k: [] for k in picaflor_s_VOLT_FIELDS}
    first = {}
    for idx, v in enumerate(o["voltages"]):
        name = f"Solving at {v:g} V"
        emit("step", name=name, state="running")
        t = time.perf_counter()
        r = s.solve_nodes(MODES[mode], v)
        p, n = s.densities()
        mu_n, mu_p = s.mobilities()                    # cm²/(V s) of the model in use (Gate K1), in the state just solved
        cur = {}
        for car, key in ((HOLES, "p"), (ELECTRONS, "n")):
            _, grad = F.calculate_gamma(s, car, r)
            cur[key] = _currents(s, grad, car, F, (1, 2, 3) if idx == 0 else (3,))
        jz = cur["p"][2] + cur["n"][2]
        vals = {"psi": np.where(void, np.nan, s.psi), "phip": np.where(void, np.nan, s.phip),
                "phin": np.where(void, np.nan, s.phin), "p": np.where(void, np.nan, p), "n": np.where(void, np.nan, n),
                "R": np.where(void, np.nan, s.R), "jz": jz, "dEg": np.where(void, np.nan, _band_narrowing_mev(s)),
                "mun": np.where(void, np.nan, mu_n), "mup": np.where(void, np.nan, mu_p)}
        for k, a in vals.items():
            store[k].append(a)
        for loc, (i, j) in cols.items():
            d = out["profiles"][loc]
            for k, a in vals.items():
                d.setdefault(k, []).append(_lst(a[i, j, :]))
            d.setdefault("jp_z", []).append(_lst(cur["p"][2][i, j, :]))
            d.setdefault("jn_z", []).append(_lst(cur["n"][2][i, j, :]))
        act = np.asarray(s.active)
        out["bottom_check"].append({"V": v, "q_rtot": Q * r.total_recombination,
                                    "split_max": float(np.max((s.phip - s.phin)[act])), "split_min": float(np.min((s.phip - s.phin)[act])),
                                    "lateral_current": float(getattr(r, "lateral_current", 0.0)),
                                    "q_generation": Q * float(s.total_generation),
                                    "jbottom": F.bottom_current(s, HOLES) + F.bottom_current(s, ELECTRONS),
                                    "converged": bool(r.converged)})
        if idx == 0:
            gen = np.where(void, np.nan, s.generation)
            first["G"] = gen
            first["split"] = np.where(void, np.nan, s.phip - s.phin)
            for key, tag in (("p", "jp"), ("n", "jn")):
                c = cur[key]
                for ax, nm in enumerate("xyz"):
                    first[tag + nm] = c[ax]
                first[tag + "mag"] = np.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2)
            for ax, nm in ((1, "x"), (2, "y"), (3, "z")):
                a = np.full((s.nx, s.ny, s.nz), np.nan)
                for i in range(s.nx):
                    for j in range(s.ny):
                        for k in range(s.ks[i, j], s.nz):
                            a[i, j, k] = F.electric_field(s, ax, i, j, k)
                first["e" + nm] = a
            first["emag"] = np.sqrt(first["ex"] ** 2 + first["ey"] ** 2 + first["ez"] ** 2)
        emit("step", name=name, state="done", seconds=time.perf_counter() - t)
    for k, (label, unit, kind) in picaflor_s_VOLT_FIELDS.items():
        out["fields"][k] = {"label": label, "unit": unit, "kind": kind, "per_voltage": True,
                            "data": [pack(a) for a in store[k]]}
    for k, (label, unit, kind) in picaflor_s_FIRST_FIELDS.items():
        out["fields"][k] = {"label": label, "unit": unit, "kind": kind, "per_voltage": False, "data": [pack(first[k])]}
    out["seconds"] = time.perf_counter() - t0
    return out

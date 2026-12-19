"""Analysis functions on solved picaflor cells.

- :func:`current_losses` — current loss analysis (Quokka3's CLA balances): J_ideal − optical losses − recombination
  losses = J_terminal, the recombination split by region;
- :func:`rs_curve`, :func:`rs_mpp` — series resistance from a light and a pseudo (or Suns-Voc) I–V;
- :func:`temperature_coefficients` — central differences of the light I–V over the device temperature;
- :func:`optical_balance` — reflection, absorption and transmission per wavelength (PC3D's optics with its losses
  booked, :meth:`picaflor.lambertian.Photogeneration.calculate_rat`);
- :func:`lambertian_reference` — the generation current with ideal Lambertian internal optics (avoidable
  light-trapping losses);
- :func:`qss_lifetime` — the effective lifetime of a quasi-steady-state photoconductance measurement;
- :func:`fit` — least squares on device parameters (SciPy).

Currents are in A/cm² (PC3D's q), photon fluxes in cm⁻² s⁻¹.
"""
from __future__ import annotations

import dataclasses

import numpy as np

from .units import Q


# ---------------------------------------------------------------------- F4d / F4a: optics
def optical_balance(sim, lam, alpha=None, front_power=None, rear_power=None):
    """The optical balance of one wavelength (nm) on the simulation's device, as
    :meth:`~picaflor.lambertian.Photogeneration.calculate_rat` returns it. `alpha` (cm⁻¹) defaults to the spectrum
    table's (log interpolation, as PC3D's EQE); the powers (W/cm²) to 1 mW/cm² on the front."""
    from .data import interpolate_columns
    sp = sim.dev.spectrum
    if alpha is None:
        alpha = interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)
    fp = 0.001 if front_power is None else front_power
    rp = 0.0 if rear_power is None else rear_power
    return sim.optics.calculate_rat(lam, alpha, fp, rp, sim.front_illum, sim.rear_illum)


def _spectrum_balance(sim):
    """The device illumination's optical balance summed over the spectrum rows, in the order and with the selection of
    :meth:`~picaflor.lambertian.Photogeneration.solve` (photon fluxes per area)."""
    from .lambertian import MAX_PASSES, SMALL_DELTA
    d = sim.dev
    il = d.illumination
    if d.user_generation is not None:
        raise ValueError("current_losses: the device has a user generation; there is no incident light to balance")
    if il.b_mono or (il.front.shape == "Point" and il.front.point_z > 0) or (il.rear.shape == "Point" and il.rear.point_z > 0):
        raise ValueError("current_losses: spectrum illumination only (no monochromatic light, no buried point source)")
    keys = ("incident", "R_ext_front", "R_ext_rear", "escape_front", "escape_rear", "A", "in_flight", "dropped")
    if sim.dev.physics.fca_model != "none":
        keys += ("A_fca",)                     # free-carrier absorption (Physics.fca_model): its own band
    tot = dict.fromkeys(keys, 0.0)
    sp = d.spectrum
    n_max = int(np.argmax(sp[:, 0]))
    fs, rs = il.front_suns, il.rear_suns
    op = sim.optics
    for n in range(0, n_max + 1):
        lam, power, alpha, filt = sp[n]
        fp = 0.01 * filt * fs * power / 10000
        rp = rs * power / 10000
        o = op.calculate_rat(lam, alpha, fp, rp, sim.front_illum, sim.rear_illum)
        if not alpha * d.height * MAX_PASSES > SMALL_DELTA:      # PC3D generates nothing from this row
            o = dict(o, dropped=o["dropped"] + o["A"], A=0.0)
        for k in keys:
            tot[k] += o[k]
    return tot


# ---------------------------------------------------------------------- F4a: current loss analysis
def current_losses(sim, result=None):
    """Current loss analysis of the simulation's last solve (call it right after ``sim.solve``); `result` (optional)
    is that solve's result, checked against the solver state. Returns a dict of current densities (A/cm²):

    J_ideal (every incident photon one electron), optical losses (front reflection and shading = R_ext_front;
    escape_front, escape_rear: light the internal reflectances do not return, including parasitic absorption at the
    face; R_ext_rear; in_flight and dropped: the optics' own truncations; unbooked: what PC3D's optics leave
    unbalanced between their two lateral averages, ~1e-11 of J_ideal; fca, only with `Physics.fca_model`: the
    absorption by free carriers), J_generation = q·G_tot, recombination losses
    (bulk, of which bulk_defects; front_skin, rear_skin without their shunt parts front_shunt, rear_shunt;
    contact_minority, the MS minority path), and J_terminal = J_generation − Σ recombination."""
    sv = sim.solver
    if result is not None and getattr(result, "r_tot", sv.r_tot) != sv.r_tot:
        raise ValueError("current_losses: the solver state is not that of `result` (call it right after the solve)")
    opt = _spectrum_balance(sim)
    out = {"J_ideal": Q * opt["incident"]}
    for k in ("R_ext_front", "escape_front", "R_ext_rear", "escape_rear", "in_flight", "dropped"):
        out[k] = Q * opt[k]
    out["J_generation"] = Q * sim.g_tot
    out["unbooked"] = out["J_ideal"] - out["J_generation"] - sum(out[k] for k in ("R_ext_front", "escape_front",
                                                                               "R_ext_rear", "escape_rear",
                                                                               "in_flight", "dropped"))
    if "A_fca" in opt:                         # with Physics.fca_model: the parasitic absorption of the free carriers
        out["fca"] = Q * opt["A_fca"]
        out["unbooked"] -= out["fca"]
    rec = recombination_split(sim)
    out.update(rec)
    out["J_terminal"] = Q * (sim.g_tot - sv.r_tot)
    return out


def recombination_split(sim):
    """The solver's total recombination q·R_tot split by region (A/cm²): bulk (of which bulk_defects), front_skin and
    rear_skin (surface recombination without the shunt term), front_shunt, rear_shunt, contact_minority; and R_tot."""
    sv = sim.solver
    d = sv.dev
    if sim.b3d:
        from .solver3d import _surf_avg, _vol_avg as _bulk_avg
    else:
        from .solver2d import _surf_avg, _trap2 as _bulk_avg
    e = sv.eq
    out = {"bulk": Q * _bulk_avg(sv.vRecomb) * d.height, "bulk_defects": Q * sv.r_defect}
    for s, name in ((0, "front"), (1, "rear")):
        g = sv.sGamma[s]
        v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / sv._ni2(g))
        shunt = _surf_avg(sv.gsh[s] * v / Q)
        out[f"{name}_shunt"] = Q * shunt
        out[f"{name}_skin"] = Q * (_surf_avg(sv.sRecomb[s]) - shunt)
    from .contacts import solver_has_minority, solver_minority_recombination
    out["contact_minority"] = (Q * sum(_surf_avg(solver_minority_recombination(sv, s)[0]) for s in (0, 1))
                               if solver_has_minority(sv) else 0.0)
    out["R_tot"] = Q * sv.r_tot
    return out


def recombination_split_1d(sol, dev):
    """The same split for a :class:`picaflor.solver1d.Solution1D`: bulk (trapezoid in z, PC3D's), front, rear (A/cm²)."""
    from .solver1d import _trap_avg
    return {"bulk": Q * dev.height * _trap_avg(sol.r_bulk), "front_skin": Q * sol.r_surf[0], "rear_skin": Q * sol.r_surf[1],
            "R_tot": Q * sol.r_tot}


# ---------------------------------------------------------------------- F4b: series resistance
def _vj(curve):
    """(V, J) arrays from a LightIV (its written rows) or a sequence of (V, J[, ...]) rows."""
    rows = curve.fit_rows if hasattr(curve, "fit_rows") else [(r[0], r[1]) for r in curve]
    a = np.array(rows, float)
    return a[:, 0], a[:, 1]


def rs_curve(light, pseudo, j=None):
    """Rs(J) = (V_pseudo(J) − V_light(J))/J (Ω cm²), V(J) by linear interpolation in J on each curve. `light` and
    `pseudo` are LightIV results (a light I–V and a pseudo I–V or Suns-Voc) or sequences of (V, J) rows; `j` the
    current densities (A/cm²; default: the light curve's own J inside both curves' range, J > 0). Returns (j, rs)."""
    vl, jl = _vj(light)
    vp, jp = _vj(pseudo)
    ol, op_ = np.argsort(jl), np.argsort(jp)
    jl, vl, jp, vp = jl[ol], vl[ol], jp[op_], vp[op_]
    if j is None:
        lo, hi = max(jl[0], jp[0]), min(jl[-1], jp[-1])
        j = jl[(jl > 0) & (jl >= lo) & (jl <= hi)]
    j = np.asarray(j, float)
    return j, (np.interp(j, jp, vp) - np.interp(j, jl, vl)) / j


def rs_mpp(light, pseudo):
    """Rs at the light curve's maximum-power current (its refined maximum-power row), Ω cm²."""
    j_mpp = light.table[0][1] if hasattr(light, "table") else max(light, key=lambda r: r[0] * r[1])[1]
    return float(rs_curve(light, pseudo, [j_mpp])[1][0])


# ---------------------------------------------------------------------- F4c: temperature coefficients
def temperature_coefficients(dev, temperature_c, delta=1.0, **sim_kw):
    """Central differences (X(T + δ) − X(T − δ))/(2δ) of the light I–V's voc (V/K), isc (A/cm²/K), ff (1/K) and
    efficiency (%/K) over ``dev.with_temperature`` (so PC3D's temperature model applies when the device enables it).
    Returns (coefficients, (iv at T − δ, iv at T + δ))."""
    from .simulate import Simulation
    lo = Simulation(dev.with_temperature(temperature_c - delta), **sim_kw).light_iv()
    hi = Simulation(dev.with_temperature(temperature_c + delta), **sim_kw).light_iv()
    coef = {k: (getattr(hi, k) - getattr(lo, k)) / (2 * delta) for k in ("voc", "isc", "ff", "efficiency")}
    return coef, (lo, hi)


def temperature_sweep(dev, temperatures_c, **sim_kw):
    """Light I–V figures against temperature: one dict(temperature_c, voc, isc, ff, efficiency, iv) per entry of
    ``temperatures_c`` (°C), each from ``dev.with_temperature`` (PC3D's temperature model when the device enables it,
    else the temperature laws of the device's ``Physics``)."""
    from .simulate import Simulation
    rows = []
    for t in temperatures_c:
        iv = Simulation(dev.with_temperature(float(t)), **sim_kw).light_iv()
        rows.append(dict(temperature_c=float(t), voc=iv.voc, isc=iv.isc, ff=iv.ff, efficiency=iv.efficiency, iv=iv))
    return rows


# ---------------------------------------------------------------------- F4e: Lambertian reference
def lambertian_device(dev, n):
    """The device with ideal Lambertian internal optics: haze 100 % on both faces, rear internal reflectances 100 %,
    front internal reflectances 100·(1 − 1/n²) %, the transmissions into the wafer unchanged. `n` (refractive index of
    silicon, wavelength-independent as PC3D's model requires) has no default."""
    front = dataclasses.replace(dev.front, haze=np.full_like(np.asarray(dev.front.haze, float), 100.0),
                                spec_ref=np.full_like(np.asarray(dev.front.spec_ref, float), 100.0 * (1 - 1 / n ** 2)),
                                diff_ref=np.full_like(np.asarray(dev.front.diff_ref, float), 100.0 * (1 - 1 / n ** 2)))
    rear = dataclasses.replace(dev.rear, haze=np.full_like(np.asarray(dev.rear.haze, float), 100.0),
                               spec_ref=np.full_like(np.asarray(dev.rear.spec_ref, float), 100.0),
                               diff_ref=np.full_like(np.asarray(dev.rear.diff_ref, float), 100.0))
    return dataclasses.replace(dev, front=front, rear=rear)


def lambertian_reference(dev, n, **sim_kw):
    """Generation currents q·G_tot (A/cm²) of the device and of :func:`lambertian_device`; the avoidable
    light-trapping loss is their difference. Returns dict(J_gen, J_gen_lambertian, avoidable)."""
    from .simulate import Simulation
    j = Q * Simulation(dev, **sim_kw).g_tot
    jl = Q * Simulation(lambertian_device(dev, n), **sim_kw).g_tot
    return {"J_gen": j, "J_gen_lambertian": jl, "avoidable": jl - j}


# ---------------------------------------------------------------------- F4f: QSS lifetime
def qss_lifetime(dev, generations, **sim_kw):
    """Effective lifetime of a quasi-steady-state photoconductance measurement: open-circuit solves at uniform
    generation G (cm⁻³ s⁻¹, a user generation over the whole thickness), τ_eff = Δn_av/G with Δn_av the volume
    average of Γ (trapezoid weights). The open-circuit solve starts at PC3D's flat-band Voc estimate. With the restarts
    of the open-circuit solve on (the default ``Numerics()``) a point that does not converge is solved again from lower
    starts and then by raising the generation in steps from a fraction of it, which reaches 1e21 cm⁻³ s⁻¹ on the PERC,
    TOPCon and IBC examples; with ``Numerics.legacy()`` the solve starts at the estimate and again 50, 100 and 200 mV
    lower. A generation at which no
    steady state is found ends with :class:`picaflor.robust.QSSLifetimeError`, a ``RuntimeError`` whose sentence names the
    generation. Returns a list of dict(G, dn_av, tau_eff, result)."""
    from .generation import UserGeneration
    from .simulate import Simulation
    out = []
    for g in generations:
        d = dataclasses.replace(dev, user_generation=UserGeneration.uniform(g, dev.height_um))
        sim = Simulation(d, **sim_kw)
        v0 = sim.solver.voc_estimate(sim.g_tot)
        import warnings
        from .robust import OpenCircuitError, QSSLifetimeError
        # with the restarts of Simulation.solve on, one call tries the lower starts and the ramp of the generation itself
        starts = (v0,) if sim.numerics.continuation else (v0, v0 - 0.05, v0 - 0.1, v0 - 0.2)
        r = None
        for start in starts:                       # PC3D's flat-band start fails at high injection
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                try:
                    r = sim.solve(start, True)
                except OpenCircuitError:
                    r = None
                    continue
            if r.converged and (r.newton is None or r.newton.get("converged", True)):
                break
        if r is None or not (r.converged and (r.newton is None or r.newton.get("converged", True))):
            raise QSSLifetimeError(g)
        gam = np.asarray(r.gamma, float)
        w = 1.0
        for ax, n in enumerate(gam.shape):
            wa = np.ones(n); wa[[0, -1]] = 0.5
            shape = [1] * gam.ndim; shape[ax] = n
            w = w * wa.reshape(shape)
        dn = float((w * gam).sum() / np.asarray(w * np.ones_like(gam)).sum())
        out.append({"G": float(g), "dn_av": dn, "tau_eff": dn / float(g), "result": r})
    return out


# ---------------------------------------------------------------------- F4g: fit helper
def fit(make_device, x0, target, measure, bounds=None, **ls_kw):
    """Least squares on positive device parameters: minimise Σ ((measure(make_device(x)) − target)/abs(target))² over
    x > 0, in ln x. ``make_device(x)`` returns a device, ``measure(dev)`` an array like `target`. `bounds`: (lower,
    upper) in x. Returns scipy's OptimizeResult with ``x`` in the parameters' own units."""
    from scipy.optimize import least_squares
    target = np.asarray(target, float)
    scale = np.where(target != 0, np.abs(target), 1.0)

    def res(lx):
        return (np.asarray(measure(make_device(np.exp(lx))), float) - target) / scale
    kw = dict(xtol=1e-15, ftol=1e-15, gtol=1e-15, diff_step=1e-6)
    kw.update(ls_kw)
    b = (-np.inf, np.inf) if bounds is None else (np.log(bounds[0]), np.log(bounds[1]))
    r = least_squares(res, np.log(np.asarray(x0, float)), bounds=b, **kw)
    r.x = np.exp(r.x)
    return r

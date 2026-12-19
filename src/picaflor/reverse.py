"""Reverse bias in the Fourier solvers (the surface state of the Newton stage below 0 V).

PC3D's surface unknowns are the excess density Γ and the potential Ψ; the junction voltage of a surface node is
V_t ln((p0 + Γ)(n0 + Γ) / n_i²). Under a junction in reverse the minority density n_min = n_min,0 + Γ falls to
n_min,0 e^{V_j/V_t}: Γ is negative and equal to -n_min,0 within rounding once V_j is below about -0.9 V, so neither Γ
nor ln Γ can carry the junction voltage, and PC3D replaces Γ <= 0 by the equilibrium minority density (the junction
then never goes below 0 V: shunts and saturation currents carry no reverse current). For contact-mode solves below
0 V the Newton stage therefore uses

    w = ln(n_min / n_min,0),   Γ = n_min,0 (e^w - 1),

which is ln Γ - ln n_min,0 far in forward bias and follows V_j/V_t in reverse, and keeps w on the solver (``sW``).
The functions here give the solvers' surface quantities from (Γ, w) without forming n_min,0 + Γ:

    ln(n_min/n_min,0) = w,   ln(n_maj/n_maj,0) = log1p(Γ/n_maj,0),   n_min = n_min,0 e^w,
    V_j = V_t (w + log1p(Γ/n_maj,0) + ln(p0 n0 / n_i,eff²)).

In the bulk the series of Γ is used as it comes (PC3D sets Γ = 0 where the series is not positive, which is
not smooth), and the bulk rate is :func:`bulk_rate`. With ``sW`` None (every solve at 0 V and above, every open-circuit
solve, PC3D's own iteration) the solvers do not call this module.
"""
from __future__ import annotations

import numpy as np

__all__ = ["logs", "densities", "junction", "bulk_rate", "minority0"]


def minority0(eq):
    """The equilibrium minority density."""
    return eq.n0 if eq.p_type else eq.p0


def logs(sv, g, sl=None):
    """(ln(p/p0), ln(n/n0), p, n) on the surface nodes ``sl`` (all by default) of a solver with the state ``sW``, for
    their excess density g."""
    e = sv.eq
    w = sv.sW if sl is None else sv.sW[sl]
    dens = np.exp(np.maximum(w, -500.0))             # the density only scales Jacobian entries: kept above underflow
    if e.p_type:
        return np.log1p(g / e.p0), w, e.p0 + g, e.n0 * dens
    return w, np.log1p(g / e.n0), e.p0 * dens, e.n0 + g


def densities(sv, g, w):
    """(p, n) at surface nodes with excess density ``g`` and unknown ``w`` (the same shape)."""
    e = sv.eq
    dens = np.exp(np.maximum(w, -500.0))
    return (e.p0 + g, e.n0 * dens) if e.p_type else (e.p0 * dens, e.n0 + g)


def junction(sv, g, sl=None):
    """The junction voltage V_t ln(p n / n_i,eff²) of the surface nodes ``sl`` from the state ``sW``."""
    e = sv.eq
    lp, ln_, _, _ = logs(sv, g, sl)
    return e.vt * (lp + ln_ + np.log(e.p0 * e.n0 / sv._ni2(g)))


def bulk_rate(sv):
    """The bulk recombination rate (cm⁻³ s⁻¹) of a solver in the reverse-bias state. PC3D sets the rate to zero where
    Γ <= 0; a bulk below a reverse-biased junction has Γ < 0 over its whole depth, and its rate is then the thermal
    generation of the same law, (p n - n_i²) / ((p + n_i) τ_n + (n + n_i) τ_p) < 0 (with the Auger term), which is
    the base's part of the saturation current. With PC3D's own bulk law the rate is taken at every Γ (the law is
    algebraic: smooth through Γ = 0 and through -n_min,0, which the series of Γ can pass by its ripple). With the
    newer bulk models (``sv.bulk``) their laws are taken at every Γ as well
    (``BulkPhysics.recombination(..., below=True)``: a generation below equilibrium)."""
    d = sv.dev
    g = sv.vGamma
    if sv.bulk is not None:
        return sv.bulk.recombination(g, below=True)          # Gate TR5 part A: the newer models below equilibrium
    e = sv.eq
    p, n, ni = e.p0 + g, e.n0 + g, e.ni
    r = (p * n - ni ** 2) / ((p + ni) * d.tau_n + (n + ni) * d.tau_p)
    return r + d.ca * ((p ** 2 * n + n ** 2 * p) - (e.p0 ** 2 * e.n0 + e.n0 ** 2 * e.p0))

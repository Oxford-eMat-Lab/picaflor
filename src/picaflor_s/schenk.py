"""Schenk's band-gap narrowing for Fermi–Dirac statistics (opt-in, ``PC3SDevice.bgn = "Schenk"``).

A. Schenk, "Finite-temperature full random-phase approximation model of band gap narrowing for silicon device
simulation", J. Appl. Phys. 84, 3684 (1998). Densities are normalised to a_ex⁻³ and energies to Ry_ex (Table I), the
temperature to 𝒯 = k_B T/Ry_ex. The shift of band a (a = e conduction, h valence) is the sum of an
exchange–correlation part, Eq. (33), with U^xc from Eq. (32) and the parameters of Table II, and an ionic part,
Eq. (37), with U^i from Eq. (38) and Table III::

    Δ^xc_a = −[(4π)³ n_Σ² ((48 n_a/(π g_a))^{1/3} + c_a ln(1 + d_a n_p^{p_a})) + (8π α_a/g_a) n_a 𝒯² + √(8π n_Σ) 𝒯^{5/2}]
             / [(4π)³ n_Σ² + 𝒯³ + b_a √n_Σ 𝒯² + 40 n_Σ^{3/2} 𝒯],      n_Σ = n_e + n_h,  n_p = α_e n_e + α_h n_h
    Δ^i_a  = −n_i (1 + U^i) / [√(𝒯 n_Σ/2π) (1 + h_a ln(1 + √n_Σ/𝒯)) + j_a U^i n_p^{3/4} (1 + k_a n_p^{q_a})],   U^i = n_Σ²/𝒯³

n_e, n_h in Eq. (33) are the carrier densities n and p. In Eq. (37) the device reading of Eq. (39) is used: n_Σ → N_D + N_A,
n_p → α_e N_D + α_h N_A and n_i → N_D + N_A, with the ionised densities N_D⁺, N_A⁻ where dopants are incompletely
ionised. The paper's shifts are negative; the functions here return the narrowings −Δ in volts (positive).

Every expression is analytic in the densities (powers, logarithms and square roots of positive numbers), so the
complex-step derivatives of picaflor-s's Newton stage pass through it; arrays of any floating or complex type are accepted.
This module imports nothing from picaflor.
"""
from __future__ import annotations

import math

import numpy as np

class SchenkBoltzmannWarning(UserWarning):
    """``bgn = "Schenk"`` with Boltzmann statistics (it is meant for Fermi–Dirac statistics); limitation LS10 of the picaflor-s
    Limits page (``limit``)."""

    limit = "LS10"


#: Table I (Si): a_ex (cm), Ry_ex (eV), g, α; Table II: b, c, d, p; Table III: h, j, k, q (index e: conduction band, h: valence band)
A_EX = 37.19e-8
RY_EX = 16.55e-3
PARAMS = {
    "e": dict(g=12.0, alpha=0.5187, b=8.0, c=1.3346, d=0.893, p=7.0 / 30.0, h=3.91, j=2.8585, k=0.012, q=3.0 / 4.0),
    "h": dict(g=4.0, alpha=0.4813, b=1.0, c=1.2365, d=1.153, p=7.0 / 30.0, h=4.20, j=2.9307, k=0.19, q=1.0 / 4.0),
}
_PI = math.pi


def xc_part(n, p, vt, band):
    """Δ^xc_a of Eq. (33) as a narrowing in volts (≥ 0); ``band`` is ``"e"`` or ``"h"``; n, p cm⁻³; vt = k_B T/q in V."""
    c = PARAMS[band]
    a3 = A_EX ** 3
    ne, nh = a3 * n, a3 * p
    ns = ne + nh
    npp = PARAMS["e"]["alpha"] * ne + PARAMS["h"]["alpha"] * nh
    t = vt / RY_EX
    na = ne if band == "e" else nh
    num = ((4 * _PI) ** 3 * ns ** 2 * ((48 * na / (_PI * c["g"])) ** (1.0 / 3.0) + c["c"] * np.log(1 + c["d"] * npp ** c["p"]))
           + (8 * _PI * c["alpha"] / c["g"]) * na * t ** 2 + np.sqrt(8 * _PI * ns) * t ** 2.5)
    den = (4 * _PI) ** 3 * ns ** 2 + t ** 3 + c["b"] * np.sqrt(ns) * t ** 2 + 40 * ns ** 1.5 * t
    return RY_EX * num / den


def ionic_part(nd, na, vt, band):
    """Δ^i_a of Eq. (37) with the device reading of Eq. (39) as a narrowing in volts (≥ 0); nd, na: N_D⁺, N_A⁻ in cm⁻³."""
    c = PARAMS[band]
    a3 = A_EX ** 3
    ni = a3 * (nd + na)                                           # n_i, n_Σ → N_D + N_A
    npp = a3 * (PARAMS["e"]["alpha"] * nd + PARAMS["h"]["alpha"] * na)   # n_p → α_e N_D + α_h N_A
    t = vt / RY_EX
    live = np.real(ni) > 0
    ns = np.where(live, ni, 1.0)                                  # no dopants: no ionic part (guards 0/0)
    npp = np.where(live, npp, 1.0)
    u = ns ** 2 / t ** 3
    den = (np.sqrt(t * ns / (2 * _PI)) * (1 + c["h"] * np.log(1 + np.sqrt(ns) / t))
           + c["j"] * u * npp ** 0.75 * (1 + c["k"] * npp ** c["q"]))
    return RY_EX * np.where(live, ns * (1 + u) / den, 0.0)


def narrowing_parts(n, p, nd, na, vt):
    """(Δ^xc_e, Δ^xc_h, Δ^i_e, Δ^i_h) as narrowings in volts: carrier densities n, p and dopant densities nd, na (cm⁻³)."""
    return (xc_part(n, p, vt, "e"), xc_part(n, p, vt, "h"), ionic_part(nd, na, vt, "e"), ionic_part(nd, na, vt, "h"))


def narrowing(n, p, nd, na, vt):
    """The band-gap narrowing ΔE_g = −(Δ_e + Δ_h) in volts (≥ 0), the sum of the four parts of :func:`narrowing_parts`."""
    xe, xh, ie, ih = narrowing_parts(n, p, nd, na, vt)
    return xe + xh + ie + ih


def neutral_narrowing(dop, vt):
    """ΔE_g of neutral, uncompensated silicon with ``abs(dop)`` = N_D or N_A cm⁻³ (n = N_D or p = N_A, no minority
    carriers): the common case of the paper's figures. ``dop`` > 0 n-type (donors), < 0 p-type."""
    dop = np.asarray(dop, dtype=float)
    nd = np.where(dop > 0, dop, 0.0)
    na = np.where(dop < 0, -dop, 0.0)
    tiny = 1e-30 * np.ones_like(dop)
    return narrowing(np.where(dop > 0, dop, tiny), np.where(dop < 0, -dop, tiny), nd, na, vt)

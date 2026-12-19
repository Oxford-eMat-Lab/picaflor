"""Fermi–Dirac statistics and incomplete ionisation for picaflor-s (opt-in; Boltzmann statistics and
full ionisation, PC3S's own, are the defaults and run through the original expressions).

F_1/2 is the normalised Fermi–Dirac integral (2/√π)∫₀^∞ t^{1/2}/(1 + e^{t−η}) dt (Sze and Ng 2007, ch. 1). It is
evaluated by its series Σ(−1)^{k+1}e^{kη}/k^{3/2} for η ≤ −4, Chebyshev interpolants on [−4, 0], [0, 6], [6, 20], [20, 60]
made at import from adaptive quadrature at the Chebyshev points, and the Sommerfeld expansion above 60 (its
coefficients from ζ(2k)). Every branch is analytic in η, so complex-step derivatives (the Newton stage's Jacobian)
carry through.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

_SERIES_TERMS = 40
_CHEB = ((-4.0, 0.0, 48), (0.0, 6.0, 48), (6.0, 20.0, 48), (20.0, 60.0, 48))


def fd_half_quad(eta):
    """F_1/2(η) by adaptive quadrature (scipy), for the interpolants and tests."""
    from scipy.integrate import quad
    eta = float(eta)
    f = lambda t: math.sqrt(t) / (1.0 + math.exp(t - eta)) if t - eta < 700 else 0.0
    top = max(eta, 0.0) + 60.0
    pts = [eta] if 0 < eta < top else None
    v, _ = quad(f, 0.0, top, points=pts, limit=400, epsabs=0.0, epsrel=2e-14)
    return 2.0 / math.sqrt(math.pi) * v


@lru_cache(maxsize=None)
def _cheb_coeffs():
    out = []
    for a, b, deg in _CHEB:
        k = np.arange(deg + 1)
        x = np.cos(np.pi * (k + 0.5) / (deg + 1))                 # Chebyshev points of the first kind
        eta = 0.5 * (b - a) * x + 0.5 * (b + a)
        vals = np.array([fd_half_quad(e) for e in eta])
        out.append((a, b, np.polynomial.chebyshev.chebfit(x, vals, deg)))
    return tuple(out)


@lru_cache(maxsize=None)
def _sommerfeld():
    """Coefficients c_k of F_1/2(η) ≈ η^{3/2}/Γ(5/2)·(1 + Σ_k c_k η^{−2k}), c_k = 2(1 − 2^{1−2k})ζ(2k)·(3/2)(1/2)…(3/2 − 2k + 1)."""
    from scipy.special import zeta
    cs = []
    for k in range(1, 6):
        fall = 1.0
        for m in range(2 * k):
            fall *= (1.5 - m)
        cs.append(2.0 * (1.0 - 2.0 ** (1 - 2 * k)) * float(zeta(2 * k)) * fall)
    return tuple(cs)


def fd_half(eta):
    """F_1/2(η) for a real or complex array (complex: the complex-step derivative's imaginary part)."""
    eta = np.asarray(eta)
    cplx = np.iscomplexobj(eta)
    e = eta.astype(complex if cplx else float)
    re = e.real
    out = np.zeros(e.shape, dtype=e.dtype)
    lo = re <= _CHEB[0][0]
    if lo.any():
        x = e[lo]
        s = np.zeros(x.shape, dtype=e.dtype)
        for k in range(_SERIES_TERMS, 0, -1):                   # small terms first
            s = s + (-1.0) ** (k + 1) * np.exp(k * x) / k ** 1.5
        out[lo] = s
    for a, b, c in _cheb_coeffs():
        m = (re > a) & (re <= b)
        if m.any():
            x = (2 * e[m] - (a + b)) / (b - a)
            out[m] = np.polynomial.chebyshev.chebval(x, c)
    hi = re > _CHEB[-1][1]
    if hi.any():
        x = e[hi]
        s = np.ones(x.shape, dtype=e.dtype)
        for k, ck in enumerate(_sommerfeld(), start=1):
            s = s + ck * x ** (-2 * k)
        out[hi] = x ** 1.5 / math.gamma(2.5) * s
    return out if out.ndim else out[()]


def _exp_capped(x):
    """exp(x) with Re x capped at 600 (complex steps keep their imaginary part)."""
    if np.iscomplexobj(x):
        return np.exp(np.minimum(x.real, 600.0) + 1j * x.imag)
    return np.exp(np.minimum(x, 600.0))


def ionized_donors(nd, eta_n, ed_over_kt, gd):
    """N_D⁺ = N_D/(1 + g_D·exp(η_n + E_d/kT)) (Sze and Ng 2007, ch. 1)."""
    return nd / (1.0 + gd * _exp_capped(eta_n + ed_over_kt))


def ionized_acceptors(na, eta_p, ea_over_kt, ga):
    """N_A⁻ = N_A/(1 + g_A·exp(η_p + E_a/kT))."""
    return na / (1.0 + ga * _exp_capped(eta_p + ea_over_kt))

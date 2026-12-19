"""Maps between PC3D's solution variables (Γ, Ψ) and quasi-Fermi potentials (φp, φn) (spec §2)."""
from __future__ import annotations

import numpy as np

from .materials import Equilibrium


def function_gamma(phi_p, phi_n, eq: Equilibrium):
    """Γ from (φp, φn) assuming neutrality; 0 if φp <= φn.  [VBA: Functions.FunctionGamma]"""
    phi_p = np.asarray(phi_p, dtype=float)
    phi_n = np.asarray(phi_n, dtype=float)
    half = (eq.p0 + eq.n0) / 2
    split = phi_p - phi_n
    g = -half + np.sqrt(half ** 2 + eq.ni ** 2 * (np.exp(split / eq.vt) - 1))
    g = np.where(split > 0, g, 0.0)
    return float(g) if g.ndim == 0 else g


def function_psi(phi_p, phi_n, eq: Equilibrium):
    """Ψ from (φp, φn) assuming neutrality.  [VBA: Functions.FunctionPsi]"""
    phi_p = np.asarray(phi_p, dtype=float)
    phi_n = np.asarray(phi_n, dtype=float)
    e = np.exp((phi_p - phi_n) / eq.vt)
    if eq.p_type:
        a = (eq.p0 - eq.n0) / (2 * eq.ni)
        psi = phi_p - eq.vt * np.log(a + np.sqrt(a ** 2 + e)) - eq.psi_eq
    else:
        a = (eq.n0 - eq.p0) / (2 * eq.ni)
        psi = phi_n + eq.vt * np.log(a + np.sqrt(a ** 2 + e)) - eq.psi_eq
    return float(psi) if np.ndim(psi) == 0 else psi


def phi_p(gamma, psi, eq: Equilibrium):
    """φp = Ψ + Vt·ln((p0+Γ)/p0), with Γ <= 0 replaced by n_min,eq.  [VBA: Functions.PhiP]"""
    gamma = np.where(np.asarray(gamma, dtype=float) <= 0, eq.n_min_eq, gamma)
    r = psi + eq.vt * np.log((eq.p0 + gamma) / eq.p0)
    return float(r) if np.ndim(r) == 0 else r


def phi_n(gamma, psi, eq: Equilibrium):
    """φn = Ψ − Vt·ln((n0+Γ)/n0), with Γ <= 0 replaced by n_min,eq.  [VBA: Functions.PhiN]"""
    gamma = np.where(np.asarray(gamma, dtype=float) <= 0, eq.n_min_eq, gamma)
    r = psi - eq.vt * np.log((eq.n0 + gamma) / eq.n0)
    return float(r) if np.ndim(r) == 0 else r

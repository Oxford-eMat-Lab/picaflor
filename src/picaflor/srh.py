"""Bulk Shockley–Read–Hall recombination through defect levels, the boron–oxygen defect, and
measured lifetime curves.

These laws enter the bulk source term of the solvers through :class:`picaflor.simodels.BulkPhysics` (switches
``Physics.srh_levels``, ``srh_device``, ``bo_defect``, ``bulk_tau_table``, ``bulk_tau_kind``).

Models (definitions as in Quokka3's Modelling Guide, "Simplified SRH"):

- one defect level (Shockley and Read 1952, Hall 1952), steady state, no trapping:
  R = (pn − n_i,eff²) / [τ_n0 (p + p₁) + τ_p0 (n + n₁)], n₁ = n_i,eff exp(E_t/V_t), p₁ = n_i,eff exp(−E_t/V_t),
  with E_t the level's energy relative to the intrinsic level (mid-gap, so that n₁p₁ = n_i,eff²);
- capture parameters: τ_n0 = 1/(v_th σ_n N_t), τ_p0 = 1/(v_th σ_p N_t) (Quokka3 'sigma-Et-Nt'; v_th 2e7 cm/s,
  optionally × √(T/300 K));
- boron–oxygen defect (Altermatt, J. Comput. Electron. 10, 314 (2011), Eq. (9)): τ_n [µs] =
  4.02024×10⁴⁵ [B_s]^−0.824 [O_i]^−1.748 m, τ_p = 10 τ_n, E_d = E_c − 0.41 eV; a deactivated fraction f lowers the
  active density, τ → τ/(1 − f) (Quokka3 'BO-Altermatt2011');
- a lifetime curve τ(Δn): R = Δn/τ(Δn), ln τ linear in ln Δn between the rows, constant beyond the ends.

Units: cm, s, eV, K.
"""
from __future__ import annotations

import numpy as np

V_TH_DEFAULT = 2e7                  #: cm/s, Quokka3's default thermal velocity of a defect
BO_PREFACTOR_US = 4.02024e45        #: Altermatt 2011, Eq. (9)
BO_EXP_B = -0.824
BO_EXP_O = -1.748
BO_TAU_RATIO = 10.0                 #: τ_p / τ_n
BO_EC_MINUS_ED = 0.41               #: eV below the conduction band


def srh_rate(n, p, nie2, et, tau_n0, tau_p0, vt):
    """Net SRH rate of one level, cm⁻³ s⁻¹. `et` = E_t − E_i (eV), `vt` the thermal voltage (V)."""
    nie = np.sqrt(nie2)
    n1 = nie * np.exp(et / vt)
    p1 = nie * np.exp(-et / vt)
    return (p * n - nie2) / ((p + p1) * tau_n0 + (n + n1) * tau_p0)


def level_from_sigma(et, sigma_n, sigma_p, nt, vth=V_TH_DEFAULT, vth_tdep=False, temperature_k=300.0):
    """A level (E_t − E_i, τ_n0, τ_p0) from capture cross sections (cm²) and the defect density (cm⁻³)."""
    v = vth * np.sqrt(temperature_k / 300.0) if vth_tdep else vth
    return (float(et), 1.0 / (v * sigma_n * nt), 1.0 / (v * sigma_p * nt))


def bo_level(na, oi, m, f_deact, eg):
    """The boron–oxygen level (E_t − E_i, τ_n, τ_p) for a boron density `na`, interstitial oxygen `oi` (cm⁻³), the
    processing parameter `m`, the deactivated fraction `f_deact` and the band gap `eg` (eV); None if fully deactivated."""
    if f_deact >= 1.0:
        return None
    tau_n = BO_PREFACTOR_US * na ** BO_EXP_B * oi ** BO_EXP_O * m * 1e-6 / (1.0 - f_deact)
    return (0.5 * eg - BO_EC_MINUS_ED, tau_n, BO_TAU_RATIO * tau_n)


def tau_from_table(rows, dn):
    """τ(Δn), s, from rows ((Δn, τ), ...): ln τ linear in ln Δn between the first and the last row; outside that range τ is
    constant, equal to the first τ below the first Δn and to the last τ above the last Δn (no extrapolation); `dn` > 0."""
    x = np.log(np.array([r[0] for r in rows], float))
    y = np.log(np.array([r[1] for r in rows], float))
    return np.exp(np.interp(np.log(dn), x, y))


def table_reference_lifetime(rows, kind, tau_device):
    """Lifetime (s) for the reference diffusion length of the bulk solution of a case with a lifetime table: the shortest τ
    of the table for ``kind == "total"`` (the table replaces the bulk recombination), and 1/(1/τ_device + 1/τ_min) for
    ``"extrinsic"`` (the table is added to it). The shortest τ is taken because a reference rate above the true one only
    slows the iteration, while one far below it lets it diverge."""
    t_min = float(min(float(r[1]) for r in rows))
    if kind == "total":
        return t_min
    return 1.0 / (1.0 / float(tau_device) + 1.0 / t_min)


def table_rate(rows, gamma, below=False):
    """Γ/τ(Γ) for Γ > 0, 0 elsewhere. ``below`` (reverse bias): Γ/τ at every Γ, with τ at the table's lowest
    injection where Γ ≤ 0 (the low-injection lifetime: a generation −Γ/τ below equilibrium)."""
    gamma = np.asarray(gamma, float)
    pos = gamma > 0
    safe = np.where(pos, gamma, 1.0)
    if below:
        low = np.asarray(tau_from_table(rows, np.array([min(r[0] for r in rows)])), float).ravel()[0]
        return np.where(pos, safe / tau_from_table(rows, safe), gamma / low)
    return np.where(pos, safe / tau_from_table(rows, safe), 0.0)

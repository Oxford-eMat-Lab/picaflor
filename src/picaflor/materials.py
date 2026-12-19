"""Material models of PC3D v1.7, transcribed from the VBA (spec §4).

All functions are scalar-friendly and also work elementwise on numpy arrays.
n_i, lifetimes, Ca and (unless the Si model is chosen) Dn, Dp are user inputs, not constants.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .units import Q, VT300

# Default n_i(T) table on the Models sheet: (T in K, n_i in cm^-3)  [WB: Models!A5:B7]
DEFAULT_NI_TABLE = ((200.0, 4.7e4), (300.0, 1.0e10), (400.0, 5.6e12))
DEFAULT_NI = 8.56e9          #: default n_i at 25 °C, cm^-3   [WB: Recombination!N2]
DEFAULT_CA = 8.3e-31         #: default Auger coefficient, cm^6/s  [WB: Recombination!N3]


@dataclass(frozen=True)
class Equilibrium:
    """Equilibrium state of the uniformly doped bulk.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    doping: float      #: signed doping, cm^-3 (>= 0 p-type)
    ni: float          #: intrinsic concentration, cm^-3
    vt: float          #: thermal voltage, V
    psi_eq: float      #: equilibrium potential, V
    n0: float          #: equilibrium electron density, cm^-3
    p0: float          #: equilibrium hole density, cm^-3
    n_min_eq: float    #: equilibrium minority density, cm^-3

    @property
    def p_type(self) -> bool:
        """True for p-type (``doping`` ≥ 0)."""
        return self.doping >= 0


def equilibrium(doping: float, ni: float, vt: float) -> Equilibrium:
    """ψeq = −sgn(N)·Vt·ln(abs(N)/(2ni) + sqrt((N/(2ni))² + 1)); n0, p0, n_min,eq from Boltzmann.
    [VBA: SpreadsheetInterface.MapInputParameters]"""
    psi_eq = -np.sign(doping) * vt * np.log(abs(doping) / (2 * ni) + np.sqrt((doping / (2 * ni)) ** 2 + 1))
    n_min_eq = ni * np.exp(-abs(psi_eq) / vt)
    n0 = ni * np.exp(psi_eq / vt)
    p0 = ni * np.exp(-psi_eq / vt)
    return Equilibrium(float(doping), float(ni), float(vt), float(psi_eq), float(n0), float(p0), float(n_min_eq))


def _mobility(n_abs, tn, mu_max, mu_min, n_ref, alpha, beta2):
    beta1, beta3, beta4 = -0.57, 2.4, -0.146
    return mu_min * tn ** beta1 + (mu_max - mu_min) * tn ** beta2 / (1 + (n_abs / (n_ref * tn ** beta3)) ** (alpha * tn ** beta4))


def si_electron_diffusivity(doping: float, vt: float) -> float:
    """Dn = Vt·μn(abs(N)), PC1D v5.9 parameters; majority set if n-type.  [VBA: Functions.SiElectronDiffusivity]"""
    tn = vt / VT300
    if doping < 0:   # electrons are majority carriers
        mu = _mobility(abs(doping), tn, 1417.0, 60.0, 9.64e16, 0.664, -2.33)
    else:
        mu = _mobility(abs(doping), tn, 1417.0, 160.0, 5.6e16, 0.647, -2.33)
    return vt * mu


def si_hole_diffusivity(doping: float, vt: float) -> float:
    """Dp = Vt·μp(abs(N)), PC1D v5.9 parameters; majority set if p-type.  [VBA: Functions.SiHoleDiffusivity]"""
    tn = vt / VT300
    if doping >= 0:  # holes are majority carriers
        mu = _mobility(abs(doping), tn, 470.0, 37.4, 2.82e17, 0.642, -2.23)
    else:
        mu = _mobility(abs(doping), tn, 470.0, 155.0, 1e17, 0.9, -2.23)
    return vt * mu


def guard_diffusivity(d: float) -> float:
    """Non-positive diffusivity input is replaced by 1 cm²/s.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return d if d > 0 else 1.0


def d_min(dn: float, dp: float, eq: Equilibrium) -> float:
    """D_min = 2DpDn / (Dp + Dn + ((n0−p0)/(p0+n0))·(Dn−Dp)).  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return 2 * dp * dn / (dp + dn + (eq.n0 - eq.p0) / (eq.p0 + eq.n0) * (dn - dp))


def d_amb(dn: float, dp: float) -> float:
    """D_amb = 2DpDn/(Dp+Dn).  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return 2 * dp * dn / (dp + dn)


def resistivity(dn: float, dp: float, eq: Equilibrium) -> float:
    """Bulk resistivity, Ω·cm = Vt/(q·(p0·Dp + n0·Dn)).  [VBA: GlobalVariables.ResetElectrical]"""
    return eq.vt / (Q * (eq.p0 * dp + eq.n0 * dn))


def minority_diffusion_length_um(dn: float, dp: float, eq: Equilibrium, tau_n: float, tau_p: float) -> float:
    """Low-injection diffusion length in µm.  [VBA: GlobalVariables.ResetElectrical]"""
    dm = d_min(dn, dp, eq)
    return 10000 * np.sqrt(abs(dm * ((eq.p0 + eq.ni) * tau_n + (eq.n0 + eq.ni) * tau_p) / (eq.p0 + eq.n0)))


def ambipolar_diffusion_length_um(dn: float, dp: float, tau_n: float, tau_p: float) -> float:
    """High-injection diffusion length in µm.  [VBA: GlobalVariables.ResetElectrical]"""
    return 10000 * np.sqrt(abs(d_amb(dn, dp) * (tau_n + tau_p)))


def bulk_recombination(gamma, eq: Equilibrium, tau_n: float, tau_p: float, ca: float):
    """SRH (mid-gap) + single-coefficient Auger, cm^-3 s^-1; zero where Γ <= 0.
    [VBA: Calculations.CalculateRecombination]"""
    gamma = np.asarray(gamma, dtype=float)
    p = eq.p0 + gamma
    n = eq.n0 + gamma
    ni = eq.ni
    r = (p * n - ni ** 2) / ((p + ni) * tau_n + (n + ni) * tau_p)
    r = r + ca * ((p ** 2 * n + n ** 2 * p) - (eq.p0 ** 2 * eq.n0 + eq.n0 ** 2 * eq.p0))
    r = np.where(gamma > 0, r, 0.0)
    return float(r) if r.ndim == 0 else r


def local_splitting(gamma, eq: Equilibrium):
    """V_loc = Vt·ln((p0+Γ)(n0+Γ)/ni²).  [VBA: Functions.SurfaceRecombinationJo1]"""
    return eq.vt * np.log(((eq.p0 + gamma) * (eq.n0 + gamma)) / eq.ni ** 2)


def surface_recombination_j01(gamma, j01: float, eq: Equilibrium):
    """J01 skin recombination, cm^-2 s^-1 = J01·(exp(V/Vt) − 1)/q.  [VBA: Functions.SurfaceRecombinationJo1]"""
    v = local_splitting(gamma, eq)
    return j01 * (np.exp(v / eq.vt) - 1) / Q


def surface_recombination_j02_gsh(gamma, j02: float, gsh: float, eq: Equilibrium):
    """J02 and shunt skin recombination, cm^-2 s^-1 = J02·(exp(V/2Vt) − 1)/q + Gsh·V/q.
    [VBA: Functions.SurfaceRecombinationJo2]"""
    v = local_splitting(gamma, eq)
    return j02 * (np.exp(v / (2 * eq.vt)) - 1) / Q + gsh * v / Q


def ni_temperature(t_kelvin: float, table=DEFAULT_NI_TABLE) -> float:
    """n_i(T) from a parabola in ln(n_i) vs 1/T through three (T, n_i) points.  [VBA: Models.TemperatureModel]"""
    (t1, n1), (t2, n2), (t3, n3) = table
    x1, x2, x3 = 1 / t1, 1 / t2, 1 / t3
    y1, y2, y3 = np.log(n1), np.log(n2), np.log(n3)
    a = ((y3 - y2) * (x2 - x1) - (y2 - y1) * (x3 - x2)) / ((x3 ** 2 - x2 ** 2) * (x2 - x1) - (x2 ** 2 - x1 ** 2) * (x3 - x2))
    b = ((y2 - y1) - a * (x2 ** 2 - x1 ** 2)) / (x2 - x1)
    c = y1 - a * x1 ** 2 - b * x1
    return float(np.exp(a * (1 / t_kelvin) ** 2 + b * (1 / t_kelvin) + c))

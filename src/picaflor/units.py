"""Physical constants and input-unit conversions, exactly as PC3D v1.7 uses them.

Internal units (spec §1): cm, s, V, A, cm^-3; particle flux cm^-2 s^-1; current A/cm^2.
Every constant below is copied from GlobalVariables.bas; the local test suite re-parses that file.
"""
from __future__ import annotations

# ---- constants  [VBA: GlobalVariables]
Q: float = 1.6021773e-19          #: elementary charge, C            [VBA: GlobalVariables.q]
VT300: float = 0.025851483        #: thermal voltage at 300 K, V      [VBA: GlobalVariables.rVt300]
T_OFFSET: float = 273.15          #: °C -> K offset                   [VBA: GlobalVariables.rToffset]
PI: float = 3.141592654           #: truncated pi, kept by decision D2 [VBA: GlobalVariables.Pi]
HC: float = 1239.8424             #: h*c in eV*nm                     [VBA: GlobalVariables.hc]

_LIFETIME_UNIT = {"µs": 1e-6, "us": 1e-6, "ms": 1e-3, "s": 1.0}


def kelvin(t_celsius: float) -> float:
    """Temperature input (°C) to K.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return t_celsius + T_OFFSET


def thermal_voltage(t_kelvin: float) -> float:
    """Vt = Vt300 * T / 300.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return VT300 * t_kelvin / 300.0


def mm_to_cm(x: float) -> float:
    """Device width/length input (mm) to cm.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return x * 0.1


def um_to_cm(x: float) -> float:
    """Device height input (µm) to cm.  [VBA: SpreadsheetInterface.MapInputParameters]"""
    return x * 0.0001


def fA_to_A(x: float) -> float:
    """J01 input (fA/cm^2) to A/cm^2.  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 1e-15 * x


def nA_to_A(x: float) -> float:
    """J02 input (nA/cm^2) to A/cm^2.  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 1e-9 * x


def mS_to_S(x: float) -> float:
    """Gsh input (mS/cm^2) to S/cm^2.  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 1e-3 * x


def contact_conductance(rho_c_mohm_cm2: float) -> float:
    """Contact resistivity input (mΩ·cm^2) to contact conductance Gc = 1000/ρc in S/cm^2; 0 means no contact.
    [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 1000.0 / rho_c_mohm_cm2 if rho_c_mohm_cm2 > 0 else 0.0


def sheet_conductance(rho_sheet_ohm_sq: float) -> float:
    """Signed sheet resistance (Ω/sq; >0 p-type, <0 n-type, 0 undoped) to signed conductance (S).
    [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 1.0 / rho_sheet_ohm_sq if rho_sheet_ohm_sq != 0 else 0.0


def percent(x: float) -> float:
    """Optical percentage input to fraction.  [VBA: SpreadsheetInterface.MapSurfaceParameters]"""
    return 0.01 * x


def W_per_m2_to_W_per_cm2(x: float) -> float:
    """Spectrum power column (W/m^2) to W/cm^2.  [VBA: Photogeneration.SolveGeneration]"""
    return x / 10000.0


def lifetime(value: float, unit: str) -> float:
    """Lifetime input to seconds.

    VBA order: a non-positive entry is replaced first, then the unit factor is applied.
    VBA: τn <= 0 -> 1, τp <= 0 -> 0.  picaflor applies the τn rule to both carriers (decision D1),
    so any value <= 0 becomes 1 in the entered unit (1 µs, 1 ms or 1 s).
    [VBA: SpreadsheetInterface.MapInputParameters]
    """
    v = value if value > 0 else 1.0
    return v * _LIFETIME_UNIT.get(unit, 1.0)


def photon_flux(power_W_per_cm2: float, lambda_nm: float) -> float:
    """Photon flux (cm^-2 s^-1) = P·λ/(q·hc).  [VBA: Photogeneration.CalculatePhotogeneration]"""
    return power_W_per_cm2 * lambda_nm / (Q * HC)

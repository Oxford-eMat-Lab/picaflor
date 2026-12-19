"""Default tables of PC3S, with their provenance, so that devices can be built without the Excel workbook.

Spectrum
    :data:`SPECTRUM` (59 × 4: λ in nm, power per bin in W/m², α of Si in cm⁻¹, refractive index of Si) is PC3S v1.0's
    own default: the arrays ``rLambdaAMg``, ``rPowerAMg``, ``rSiAlpha`` and ``rSiIndex`` defined in
    ``GlobalVariables.InitializeAll`` and written into Optics!A14:D72 by the "Default Spectrum" button
    (``SpreadsheetInterface.OnDefaultSpectrum``). The table saved in the PC3S v1.0 workbook is identical to them,
    value for value. The 59 bins sum to 1000 W/m² (AM1.5G, 1 sun).

Coatings
    PC3S describes each coating layer by six numbers (Optics!F3:H8, one column per layer, column 1 next to the
    silicon): thickness d (nm), refractive index at 2 eV, dn/dE (eV⁻¹), an absorption edge Eg (eV), a band-absorption
    coefficient k_band and a free-carrier coefficient k_FCA (``WaveOptics.ARC``):
    n = n(2 eV) + dn/dE·(E − 2), n ≥ 1; k = k_FCA·(λ/λ_Eg)³ + k_band·(E/Eg − 1)² above Eg; Eg ≤ 0 means no edge.
    :data:`COATINGS` holds named parameter sets:

    - ``"SiO2 (PC3S example)"`` and ``"SiN 2.1 (PC3S example)"``: the two layers of the workbook's saved example
      (Optics!F4:G8), exactly.
    - ``"SiO2 (Malitson 1965)"``, ``"Al2O3 (Malitson-Dodge 1972, o)"``, ``"MgF2 (Dodge 1984, o)"`` and
      ``"Si3N4 (Philipp 1973)"``: bulk reference materials. n(2 eV) and dn/dE at 2 eV are the value and the analytic
      derivative of the published Sellmeier formula (coefficients in :data:`SELLMEIER`, checked against
      refractiveindex.info on 12 Oct 2026); k = 0 (transparent above 300 nm). The linear form is PC3S's; it departs
      from the Sellmeier curve away from 2 eV (:func:`sellmeier_index` gives the full curve). Deposited films
      (ALD AlOx, PECVD SiNx of other compositions, ITO) differ from these bulk values; no parameter set is given for
      them until measured or published data are supplied.
"""
from __future__ import annotations

import math

import numpy as np

from .constants import HC

# ---------------------------------------------------------------- spectrum  [VBA: GlobalVariables.InitializeAll]
_LAMBDA = (310, 320, 330, 340, 350, 370, 390, 410, 430, 450, 470, 490, 510, 530, 550, 590, 630, 670, 710, 730, 750,
           770, 790, 810, 830, 860, 900, 920, 940, 960, 990, 1070, 1120, 1140, 1180, 1220, 1280, 1360, 1460, 1540,
           1580, 1610, 1640, 1740, 1860, 1960, 2000, 2060, 2150, 2270, 2450, 2540, 2980, 3060, 3160, 3240, 3340, 3580,
           4000)
_ALPHA = (1440000, 1280000, 1170000, 1090000, 1040000, 697000, 150000, 67400, 39200, 25500, 17200, 12700, 9700,
          7850, 6390, 4490, 3270, 2390, 1780, 1540, 1300, 1100, 927, 707, 646, 480, 306, 200, 183, 134, 79.2, 8, 2, 1,
          0.065, 0.0082, 0.00012) + (0.000001,) * 22
_POWER = (0.72, 2.098, 4.137, 4.54, 7.8, 13.24, 14.554, 23.596, 23.964, 29.922, 31.471, 30.971, 30.34, 30.786,
          46.055, 59.071, 57.249, 54.424, 37.318, 22.895, 23.689, 19.435, 22.38, 19.899, 23.96, 33.649, 23.915, 13.4,
          5.945, 12.296, 39.5, 45.457, 5.609, 6.446, 17.074, 22.693, 27.044, 5.102, 7.075, 15.49, 8.718, 7.067,
          14.372, 16.759, 0.149, 1.452, 2.875, 6.055, 8.367, 9.837, 3.682, 0.058, 0.478, 0.276, 0.611, 0.307, 0.644,
          1.5, 1.584)
_SI_INDEX = (5.074, 5.102, 5.179, 5.293, 5.483, 6.863, 5.976, 5.305, 4.925, 4.676, 4.491, 4.348, 4.243, 4.151,
             4.077, 3.963, 3.878, 3.815, 3.764, 3.743, 3.723, 3.706, 3.689, 3.675, 3.662, 3.644, 3.62, 3.609, 3.598,
             3.588, 3.574, 3.549, 3.537, 3.532, 3.524, 3.516, 3.507, 3.496, 3.487, 3.482, 3.479, 3.477, 3.476, 3.469,
             3.461, 3.455, 3.452, 3.448, 3.443, 3.435, 3.423, 3.42, 3.419, 3.419, 3.418, 3.418, 3.418, 3.417, 3.416)


def default_spectrum() -> np.ndarray:
    """PC3S's default spectrum table, a new (59, 4) array: λ (nm), W/m² per bin, α of Si (cm⁻¹), n of Si."""
    return np.array([_LAMBDA, _POWER, _ALPHA, _SI_INDEX], dtype=float).T.copy()


SPECTRUM = default_spectrum()
SPECTRUM.setflags(write=False)

# ---------------------------------------------------------------- coatings
#: Sellmeier coefficients (B_i, λ_i in µm) of n² − 1 = Σ B_i λ²/(λ² − λ_i²), λ in µm, and their sources.
SELLMEIER = {
    "SiO2 (Malitson 1965)": (((0.6961663, 0.0684043), (0.4079426, 0.1162414), (0.8974794, 9.896161)),
                             "I. H. Malitson, J. Opt. Soc. Am. 55, 1205 (1965); fused silica, 20 °C, 0.21-3.71 µm"),
    "Al2O3 (Malitson-Dodge 1972, o)": (((1.4313493, 0.0726631), (0.65054713, 0.1193242), (5.3414021, 18.028251)),
                                        "I. H. Malitson and M. J. Dodge, J. Opt. Soc. Am. 62, 1405 (1972); M. J. Dodge, "
                                        "Handbook of Laser Science and Technology IV (CRC, 1986); sapphire, ordinary "
                                        "ray, 20 °C, 0.2-5 µm"),
    "MgF2 (Dodge 1984, o)": (((0.48755108, 0.04338408), (0.39875031, 0.09461442), (2.3120353, 23.793604)),
                             "M. J. Dodge, Appl. Opt. 23, 1980 (1984); ordinary ray, 19 °C, 0.2-7 µm"),
    "Si3N4 (Philipp 1973)": (((2.8939, 0.13967),),
                             "H. R. Philipp, J. Electrochem. Soc. 120, 295 (1973), fitted by T. Bååk, Appl. Opt. 21, "
                             "1069 (1982); 0.207-1.24 µm"),
}


def sellmeier_index(name: str, lam_nm):
    """Refractive index of a :data:`SELLMEIER` material at λ (nm)."""
    terms = SELLMEIER[name][0]
    lam2 = (np.asarray(lam_nm, dtype=float) / 1000.0) ** 2
    return np.sqrt(1.0 + sum(b * lam2 / (lam2 - c * c) for b, c in terms))


def _pc3s_params(name: str):
    """(n at 2 eV, dn/dE at 2 eV in eV⁻¹, Eg, k_band, k_FCA) from a Sellmeier formula, k = 0."""
    terms = SELLMEIER[name][0]
    lam_um = HC / 2.0 / 1000.0                       # λ of 2 eV, µm (HC is PC3S's 1239.8424 eV·nm)
    lam2 = lam_um ** 2
    n = math.sqrt(1.0 + sum(b * lam2 / (lam2 - c * c) for b, c in terms))
    dn2_dlam2 = sum(-b * c * c / (lam2 - c * c) ** 2 for b, c in terms)   # d(n²)/d(λ²)
    # E = HC/λ  =>  dλ²/dE = -2 λ² / E
    dn_dE = dn2_dlam2 / (2 * n) * (-2 * lam2 / 2.0)
    return (n, dn_dE, 0.0, 0.0, 0.0)


#: PC3S coating parameter sets: name -> (n at 2 eV, dn/dE in eV⁻¹, Eg in eV, k_band, k_FCA).
COATINGS = {
    "SiO2 (PC3S example)": (1.45, 0.0, 0.0, 0.0, 0.0),
    "SiN 2.1 (PC3S example)": (2.1, 0.2, 2.5, 0.2, 0.0),
    **{name: _pc3s_params(name) for name in SELLMEIER},
}


def coating_table(layers) -> np.ndarray:
    """PC3S's coating table (6 × 3) from up to three ``(name or 5-tuple, thickness_nm)`` pairs, the first next to
    the silicon. Unused columns are zero, as blank cells are in PC3S."""
    layers = list(layers)
    if len(layers) > 3:
        raise ValueError("PC3S has three coating layers")
    t = np.zeros((6, 3))
    for col, (mat, d_nm) in enumerate(layers):
        p = COATINGS[mat] if isinstance(mat, str) else tuple(float(v) for v in mat)
        if len(p) != 5:
            raise ValueError("a coating parameter set has 5 values: n(2 eV), dn/dE, Eg, k_band, k_FCA")
        t[0, col] = float(d_nm)
        t[1:, col] = p
    return t


#: The coating of the PC3S v1.0 workbook's saved example (5 nm SiO2 next to Si, 70 nm SiN 2.1).
EXAMPLE_COATING = (("SiO2 (PC3S example)", 5.0), ("SiN 2.1 (PC3S example)", 70.0))

#: Description of the workbook's saved example (Device!N2).
EXAMPLE_DESCRIPTION = ("P-type material with pyramidal texture and an n+ diffusion, passivated with thin interfacial "
                       "oxide and a positive-charge silicon nitride antireflection coating. ")

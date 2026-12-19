"""Temperature-dependent silicon models: band gap, densities of states, intrinsic density, doping-induced band-gap
narrowing, incomplete ionisation, mobility, Auger recombination and SRH lifetime laws.

Each model is one function of the temperature in kelvin (and of densities in cm⁻³ where it depends on them); the
options of :class:`picaflor.physics.Physics` select them and :class:`picaflor.simodels.BulkPhysics` evaluates them at the
device temperature. The models already in :mod:`picaflor.simodels` (Pässler band gap, Couderc n_i, Klaassen mobility,
Schenk band-gap narrowing, Niewelt Auger, Trupke and Altermatt radiative) stay there.

Sources:

- Sentaurus Device User Guide, version M-2016.12 (Synopsys): band gap (Eq. 157, Table 36), densities of states
  (Eq. 178 to 186, Tables 38 and 39), intrinsic density (Eq. 155), band-gap narrowing of Bennett and Wilson, Slotboom,
  del Alamo, Jain and Roulston (Eq. 163 to 166, Tables 34 and 37), incomplete ionisation (Eq. 212 to 215, Table 42),
  lattice mobility (Eq. 243, Table 46), Masetti (Table 47), Arora (Eq. 246 to 248, Table 48), University of Bologna
  (Table 49), Philips unified mobility parameters for arsenic (Table 56), Auger (Eq. 417 to 419, Table 78), SRH
  lifetime laws (Eq. 380 to 383);
- L. E. Black, Y. Zhu, Z. Hameiri, D. H. Macdonald, Sol. Energy Mater. Sol. Cells 295 (2026) 113985: Auger
  recombination from 117 to 463 K (Eq. 6 to 14, Table 1).

Units: cm, s, eV, K. The Boltzmann constant is CODATA 2018.
"""
from __future__ import annotations

import math
import warnings

import numpy as np

K_B_EV = 8.617333262e-5          #: eV/K
T0 = 300.0                       #: K, the reference temperature of the fits

# ------------------------------------------------------------------ parameter sets
#: Sentaurus Device M-2016.12, Table 36 (silicon): E_g(T) = E_g0 + δE_g0 − α T²/(T + β)
SENTAURUS_BANDGAP = dict(eg0=1.1696, alpha=4.73e-4, beta=636.0)
#: δE_g0 of each band-gap narrowing model, eV (Table 36)
SENTAURUS_DEG0 = {"bennett_wilson": 0.0, "slotboom": -4.795e-3, "old_slotboom": -1.595e-2, "del_alamo": -1.407e-2}
#: Tables 38 and 39: effective masses (Formula 1) and densities of states at 300 K (Formula 2)
SENTAURUS_DOS = dict(prefactor=2.5094e19, a=0.1905, ml=0.9163, nc300=2.890e19, nv300=3.140e19,
                     h=(0.4435870, 0.3609528e-2, 0.1173515e-3, 0.1263218e-5, 0.3025581e-8,
                        0.4683382e-2, 0.2286895e-3, 0.7469271e-6, 0.1727481e-8))
#: Table 37: E_ref (eV), N_ref (cm⁻³)
BGN_DOPING = {"bennett_wilson": (6.84e-3, 3.162e18), "slotboom": (6.92e-3, 1.3e17), "old_slotboom": (9.0e-3, 1.0e17),
              "del_alamo": (18.7e-3, 7.0e17)}
#: Table 34 (silicon): A (eV cm), B (eV cm^3/4), C, D (eV cm^3/2) for n-type and p-type
JAIN_ROULSTON = {"n": (1.02e-8, 4.15e-7, 1.45e-12, 1.48e-12), "p": (1.11e-8, 4.79e-7, 3.23e-12, 1.81e-12)}
#: Table 42: level E_0 (eV), degeneracy g, type; α = 3.1e-8 eV cm, N_crit = 1e22 cm⁻³
IONISATION = {"As": (0.054, 2.0, "donor"), "P": (0.045, 2.0, "donor"), "Sb": (0.039, 2.0, "donor"),
              "B": (0.045, 4.0, "acceptor"), "Al": (0.045, 4.0, "acceptor"), "In": (0.16, 4.0, "acceptor")}
IONISATION_ALPHA = 3.1e-8
#: Dopant-band model of Altermatt, Schenk and Heiser 2006 in its device form (Steinkemper, Altermatt, Hermle 2016,
#: Eq. 1 to 3): E_dop,0 (eV), N_ref (cm⁻³), c, N_b (cm⁻³), d, g, type. Phosphorus, arsenic, boron: Table I of part II
#: (J. Appl. Phys. 100, 113715; phosphorus also Table I of part I); aluminium: Steinkemper 2016, Table I
ALTERMATT2006 = {"P": (45.5e-3, 3e18, 2.0, 6e18, 2.3, 0.5, "donor"),
                 "As": (53.7e-3, 4e18, 1.5, 1.4e19, 3.0, 0.5, "donor"),
                 "B": (44.39e-3, 1.7e18, 1.4, 6e18, 2.4, 0.25, "acceptor"),
                 "Al": (69.0e-3, 7.1e18, 2.1, 5.0e18, 2.9, 0.25, "acceptor")}
#: Nguyen, Baker-Finch, Macdonald 2014: log10 of B (cm³/s), Eq. (5), and of B n_i² (cm⁻³/s), Eq. (3), as
#: polynomials in T (K), lowest order first; 90 to 363 K
NGUYEN2014_B = (-9.65614, -8.05258e-2, 6.02695e-4, -2.29844e-6, 4.31934e-9, -3.16154e-12)
NGUYEN2014_BNI2 = (-1.7698e2, 2.68812, -1.8137e-2, 6.56769e-5, -1.21382e-7, 8.99086e-11)
IONISATION_NCRIT = 1.0e22
#: Table 46: lattice mobility μ_L (cm²/Vs) and exponent ζ
LATTICE = dict(mu_e=1417.0, zeta_e=2.5, mu_h=470.5, zeta_h=2.2)
#: Table 47
MASETTI = dict(e=dict(mumin1=52.2, mumin2=52.2, mu1=43.4, pc=0.0, cr=9.68e16, cs=3.43e20, alpha=0.680, beta=2.0),
               h=dict(mumin1=44.9, mumin2=0.0, mu1=29.0, pc=9.23e16, cr=2.23e17, cs=6.10e20, alpha=0.719, beta=2.0))
#: Table 48
ARORA = dict(e=dict(amin=88.0, alm=-0.57, ad=1252.0, ald=-2.33, an=1.25e17, aln=2.4, aa=0.88, ala=-0.146),
             h=dict(amin=54.3, alm=-0.57, ad=407.0, ald=-2.23, an=2.35e17, aln=2.4, aa=0.88, ala=-0.146))
#: Table 49: (value at 300 K, exponent of T_n) pairs; electrons with arsenic or phosphorus donors, holes with boron
REGGIANI = {
    "e_As": dict(mumax=1441.0, c=-0.11, gamma=2.45, mu0d=(55.0, -0.6), mu0a=(132.0, -1.3), mu1d=(42.4, -0.5),
                 mu1a=(73.5, -1.25), cr1=(8.9e16, 3.65), cr2=(1.22e17, 2.65), cs1=(2.9e20, 0.0), cs2=7.0e20,
                 alpha=0.68, beta=0.72),
    "e_P": dict(mumax=1441.0, c=-0.11, gamma=2.45, mu0d=(62.2, -0.7), mu0a=(132.0, -1.3), mu1d=(48.6, -0.7),
                mu1a=(73.5, -1.25), cr1=(8.5e16, 3.65), cr2=(1.22e17, 2.65), cs1=(4.0e20, 0.0), cs2=7.0e20,
                alpha=0.68, beta=0.72),
    "h": dict(mumax=470.5, c=0.0, gamma=2.16, mu0d=(90.0, -1.3), mu0a=(44.0, -0.7), mu1d=(28.2, -2.0),
              mu1a=(28.2, -0.8), cr1=(1.3e18, 2.2), cr2=(2.45e17, 3.1), cs1=(1.1e18, 6.2), cs2=6.1e20,
              alpha=0.77, beta=0.719)}
#: Dorkel and Leturcq 1981: μ_L0 (cm²/Vs), α, A (cm⁻¹ V⁻¹ s⁻¹ K^−1.5), B (cm⁻³ K⁻²) of Eq. (1), (2); the constants of
#: Eq. (3) (carrier–carrier scattering) and Eq. (6)
DORKEL1981 = dict(e=(1430.0, 2.20, 4.61e17, 1.52e15), h=(495.0, 2.2, 1.0e17, 6.25e14),
                  ccs=(2.0e17, 8.28e8), fx=(1.025, 1.68, 1.43, 0.025))
#: Table 56, electrons with arsenic donors (the other Philips parameters are those of simodels.KLAASSEN1992)
KLAASSEN_ARSENIC = dict(umax_e=1417.0, umin_e=52.2, nref_e=9.68e16, alpha_e=0.68)
#: Black et al. 2026, Table 1
BLACK2026 = dict(c0_eeh_dir=1.02e-31, ea_eeh=2.8e-3, c0_eeh_pa=9.71e-32, hw_eeh=21.2e-3, c0_ehh_pa=4.51e-32,
                 hw_ehh=21.0e-3, gmax_eeh_inf=1.629, gmax_ehh_inf=1.815, a=880.9, t_ref=17.51, alpha=0.6434,
                 n_ref_300=4e17, theta=2.0, beta=4.0)
#: Black et al. 2026, Eq. (6)
BLACK2026_EMPIRICAL = dict(c=2.290e-31, a=811.7, t1=18.17, p=0.6498, t2=122.6)
#: Sentaurus Device M-2016.12, Table 78: A, B, C (cm⁶/s), H, N_0 (cm⁻³)
SENTAURUS_AUGER = dict(e=(6.7e-32, 2.45e-31, -2.2e-32, 3.46667, 1e18), h=(7.2e-32, 4.5e-33, 2.63e-32, 8.25688, 1e18))

#: Richter et al. 2012, Eq. (18), (19), 300 K: C_n, C_p, C_Δ (cm⁶/s and cm^(3·1.92)/s), exponent of Δn, g_max − 1 and
#: N_0 (cm⁻³) and exponent of each enhancement factor
RICHTER2012 = dict(cn=2.5e-31, cp=8.5e-32, cd=3.0e-29, ed=0.92, gn=13.0, n0n=3.3e17, en=0.66, gp=7.5, n0p=7.0e17, ep=0.63)
#: Kerr and Cuevas 2002, Eq. (20), 300 K
KERR2002 = dict(cn=1.8e-24, cp=6e-25, e0=0.65, cd=3e-27, ed=0.8)
#: Altermatt et al. 1997, Eq. (5a) to (5c) and (6); C_n of Dziewior and Schmid
ALTERMATT1997 = dict(cn=2.8e-31, cp=(7.91e-32, -4.13e-35, 3.59e-37), gn=(235548.0, -1.5013), gp=(564812.0, -1.6546),
                     n0=5e16, en=0.34, ep=0.29)

#: Green 1990, Table IV: E_g = A + B T + C T² (eV); (upper end of use in K, A, B, C). The first two ranges are those of
#: Bludau, Onton, Heinke 1974 (0 to 190 K, 150 to 300 K), the third (250 to 415 K) Macfarlane's data; joined at 170 K
#: and 300 K
GREEN1990_EG = ((170.0, 1.1700, 1.059e-5, -6.05e-7), (300.0, 1.1785, -9.025e-5, -3.05e-7), (1e9, 1.206, -2.73e-4, 0.0))
#: Green 1990, Eq. (14), (15): N_c, N_v at 300 K (cm⁻³) and their exponents of T/300; 200 to 500 K
GREEN1990_DOS = dict(nc300=2.86e19, ec=1.58, nv300=3.10e19, ev=1.85)
#: n_i = a (T/300)^b exp(−c/T), cm⁻³: Sproul and Green 1991, Eq. (14); Misiakos and Tsamakis 1993, Eq. (3)
NI_FITS = {"sproul1991": (9.15e19, 2.0, 6880.0), "misiakos1993": (5.29e19, 2.54, 6726.0)}
#: n_i = a T^b exp(−E_g/2kT), cm⁻³, with the gap of Green 1990's Table IV: Sproul and Green 1993, Eq. (7); Trupke et
#: al. 2003, Eq. (9)
NI_GAP_FITS = {"sproul1993": (1.640e15, 1.706), "trupke2003": (2.9135e15, 1.6)}
#: Green 2022, Table 1, with the corrigendum (Prog. Photovolt. 30, 1144): wavelength (nm), α at 25 °C (cm⁻¹),
#: normalised temperature coefficient of α at 25 °C (1e-4 K⁻¹)
GREEN2022 = (
    (250, 1.841e+06, -0.9), (260, 1.975e+06, -1.5), (270, 2.185e+06, -3.1), (280, 2.376e+06, -3.3), (290, 2.299e+06, 0.8),
    (300, 1.771e+06, 2.5), (310, 1.468e+06, 3.2), (320, 1.301e+06, 1.5), (330, 1.185e+06, 0.7), (340, 1.104e+06, 0.3),
    (350, 1.056e+06, 0), (360, 1.035e+06, -1.4), (370, 7.117e+05, 4.2), (380, 3.031e+05, 9.2), (390, 1.44e+05, 26),
    (400, 9.06e+04, 33), (410, 6.738e+04, 31), (420, 5.097e+04, 29), (430, 3.885e+04, 29), (440, 3.069e+04, 28),
    (450, 2.601e+04, 28), (460, 2.167e+04, 29), (470, 1.819e+04, 29), (480, 1.542e+04, 30), (490, 1.321e+04, 30),
    (500, 1.138e+04, 31), (510, 9948, 31), (520, 8819, 32), (530, 7893, 33), (540, 7094, 33),
    (550, 6407, 33), (560, 5833, 34), (570, 5317, 34), (580, 4873, 34), (590, 4509, 34),
    (600, 4145, 34), (610, 3833, 35), (620, 3549, 35), (630, 3286, 35), (640, 3044, 35),
    (650, 2824, 35), (660, 2620, 35), (670, 2430, 36), (680, 2252, 36), (690, 2085, 36),
    (700, 1930, 37), (710, 1784, 37), (720, 1648, 37), (730, 1521, 37), (740, 1402, 37),
    (750, 1291, 37), (760, 1187, 37), (770, 1091, 37), (780, 1000, 37), (790, 915.9, 38),
    (800, 837.7, 40), (810, 764.5, 41), (820, 696.4, 42), (830, 633.1, 44), (840, 574.1, 45),
    (850, 519.2, 46), (860, 468.2, 47), (870, 421, 49), (880, 377.4, 51), (890, 336.8, 52),
    (900, 299.6, 54), (910, 265.2, 56), (920, 233.5, 57), (930, 203.2, 59), (940, 178.1, 62),
    (950, 153.9, 65), (960, 131.5, 69), (970, 111.5, 73), (980, 93.77, 78), (990, 77.73, 84),
    (1000, 63.39, 91), (1010, 50.84, 98), (1020, 40.02, 106), (1030, 30.36, 113), (1040, 22.55, 121),
    (1050, 16.29, 136), (1060, 11.52, 146), (1070, 8.374, 156), (1080, 6.387, 161), (1090, 4.827, 166),
    (1100, 3.648, 176), (1110, 2.743, 181), (1120, 2.037, 186), (1130, 1.466, 191), (1140, 1.013, 201),
    (1150, 0.663, 211), (1160, 0.401, 231), (1170, 0.208, 262), (1180, 0.0634, 322), (1190, 0.0272, 347),
    (1200, 0.0164, 357), (1210, 0.00959, 382), (1220, 0.00585, 392), (1230, 0.00332, 408), (1240, 0.00172, 413),
    (1250, 0.000708, 433), (1260, 0.000267, 443), (1270, 0.000146, 458), (1280, 8.69e-05, 473), (1290, 5.15e-05, 503),
    (1300, 3.19e-05, 528), (1310, 1.88e-05, 553), (1320, 1.07e-05, 584), (1330, 5.3e-06, 614), (1340, 2.3e-06, 654),
    (1350, 1.1e-06, 674), (1360, 5.8e-07, 679), (1370, 3.5e-07, 684), (1380, 2.2e-07, 689), (1390, 1.3e-07, 694),
    (1400, 8.1e-08, 704), (1410, 4.6e-08, 714), (1420, 2.9e-08, 724), (1430, 1.4e-08, 735), (1440, 8.6e-09, 745),
    (1450, 5.8e-09, 755),
)
#: Green 2022, Table 1 with the corrigendum: wavelength (nm), real refractive index n at 25 °C, normalised temperature
#: coefficient of n at 25 °C (1e-4 K⁻¹)
GREEN2022_N = (
    (250, 1.664, 2.9), (260, 1.754, 2), (270, 2.087, 0), (280, 2.961, -4.8), (290, 4.386, -9), (300, 5.099, -3.8),
    (310, 5.118, -1.6), (320, 5.139, -1.3), (330, 5.209, -1.2), (340, 5.323, -1), (350, 5.524, -1.8), (360, 6.062, -4.1),
    (370, 6.96, -4.4), (380, 6.65, -2.3), (390, 6.058, 1), (400, 5.63, 2.1), (410, 5.345, 2.1), (420, 5.133, 1.9),
    (430, 4.962, 1.8), (440, 4.818, 1.7), (450, 4.697, 1.6), (460, 4.592, 1.6), (470, 4.502, 1.5), (480, 4.423, 1.4),
    (490, 4.355, 1.4), (500, 4.295, 1.3), (510, 4.241, 1.3), (520, 4.194, 1.2), (530, 4.151, 1.2), (540, 4.112, 1.2),
    (550, 4.077, 1.1), (560, 4.045, 1.1), (570, 4.015, 1.1), (580, 3.988, 1.1), (590, 3.963, 1), (600, 3.94, 1),
    (610, 3.918, 1), (620, 3.898, 1), (630, 3.879, 1), (640, 3.861, 1), (650, 3.844, 0.9), (660, 3.829, 0.9),
    (670, 3.814, 0.9), (680, 3.8, 0.9), (690, 3.787, 0.9), (700, 3.774, 0.9), (710, 3.763, 0.9), (720, 3.751, 0.9),
    (730, 3.741, 0.8), (740, 3.731, 0.8), (750, 3.721, 0.8), (760, 3.712, 0.8), (770, 3.703, 0.8), (780, 3.695, 0.8),
    (790, 3.687, 0.8), (800, 3.679, 0.8), (810, 3.672, 0.8), (820, 3.665, 0.8), (830, 3.658, 0.7), (840, 3.652, 0.7),
    (850, 3.645, 0.7), (860, 3.639, 0.7), (870, 3.634, 0.7), (880, 3.628, 0.7), (890, 3.623, 0.7), (900, 3.618, 0.7),
    (910, 3.613, 0.7), (920, 3.608, 0.7), (930, 3.604, 0.7), (940, 3.599, 0.7), (950, 3.595, 0.7), (960, 3.591, 0.7),
    (970, 3.587, 0.7), (980, 3.583, 0.7), (990, 3.579, 0.7), (1000, 3.575, 0.7), (1010, 3.571, 0.7), (1020, 3.568, 0.7),
    (1030, 3.565, 0.7), (1040, 3.562, 0.6), (1050, 3.559, 0.6), (1060, 3.556, 0.6), (1070, 3.553, 0.6), (1080, 3.55, 0.6),
    (1090, 3.547, 0.6), (1100, 3.5445, 0.6), (1110, 3.5421, 0.6), (1120, 3.5398, 0.6), (1130, 3.5375, 0.6), (1140, 3.5352, 0.6),
    (1150, 3.5331, 0.59), (1160, 3.531, 0.59), (1170, 3.5289, 0.58), (1180, 3.5269, 0.58), (1190, 3.525, 0.58), (1200, 3.5231, 0.57),
    (1210, 3.5213, 0.57), (1220, 3.5195, 0.57), (1230, 3.5178, 0.57), (1240, 3.5161, 0.56), (1250, 3.5144, 0.56), (1260, 3.5128, 0.56),
    (1270, 3.5112, 0.56), (1280, 3.5097, 0.56), (1290, 3.5082, 0.56), (1300, 3.5067, 0.55), (1310, 3.5053, 0.55), (1320, 3.5039, 0.55),
    (1330, 3.5026, 0.55), (1340, 3.5012, 0.55), (1350, 3.5, 0.55), (1360, 3.4987, 0.55), (1370, 3.4975, 0.55), (1380, 3.4963, 0.55),
    (1390, 3.4951, 0.55), (1400, 3.4939, 0.54), (1410, 3.4928, 0.54), (1420, 3.4917, 0.54), (1430, 3.4906, 0.54), (1440, 3.4896, 0.54),
    (1450, 3.4885, 0.54),
)
GREEN2022_T0 = 298.15            #: K, the reference temperature of the table
GREEN2022_SWITCH = 1030.0        #: nm: exponential law up to here, power law beyond (Green 2022, Section 5)

#: Niewelt et al. 2022, Eq. (12), (13): photon-recycling fraction f_PR of the radiative recombination; w in cm (1e-4 to
#: 0.1), Δn in cm⁻³ (planar form: below 1e17). planar: a + b log10(w) − c Δn^d; diffuse: a + b L³ + c L² + d L, L = log10(w)
NIEWELT2022_PR = dict(planar=(0.9835, 0.006841, 4.554e-9, 0.4612), diffuse=(0.8681, -0.0411, -0.2393, -0.117),
                      w=(1e-4, 0.1), dn_max=1e17)
#: Defect levels of metal impurities in silicon: Rein, Lifetime Spectroscopy (Springer 2005), Table 6.1 (Ti to Ni);
#: chromium from Sun et al. 2014 and Schmidt et al. 2007. Band edge the
#: level is measured from and its distance (eV); σ_n, σ_p (cm², at 300 K); the temperature law of the cross-sections:
#: ("power", α) for σ ∝ T^α, ("multiphonon", E_∞ in eV) for σ ∝ exp(−E_∞/kT), None for none given
DEFECTS = {"Ti": dict(edge="Ev", depth=0.289, sigma_n=2.3e-15, sigma_p=1.9e-16, law=("power", -1.6)),
           "Mo": dict(edge="Ev", depth=0.317, sigma_n=7.8e-15, sigma_p=6.0e-16, law=("power", -1.6)),
           "Fe_i": dict(edge="Ev", depth=0.394, sigma_n=3.6e-15, sigma_p=7.0e-17, law=("multiphonon", 0.024)),
           "FeB": dict(edge="Ec", depth=0.260, sigma_n=2.5e-15, sigma_p=5.5e-15, law=None),
           "Ni_p": dict(edge="Ec", depth=0.400, sigma_n=5.6e-17, sigma_p=8.0e-17, law=("power", -2.4)),
           "Ni_n": dict(edge="Ev", depth=0.189, sigma_n=4e-12, sigma_p=1.1e-15, law=("power", -2.5)),
           # chromium. "Cr_i", "CrB": Sun, Rougieux, Macdonald 2014, Table II (room temperature; no temperature law
           # given). "..._schmidt2007": Schmidt et al. 2007 (cross-sections independent of temperature, 25 to 149 °C
           # for Cr_i, 25 to 70 °C for CrB). Both papers take v_th = 1.1e7 cm/s at 300 K: key "vth"
           "Cr_i": dict(edge="Ec", depth=0.24, sigma_n=2.4e-14, sigma_p=0.8e-14, law=None, vth=1.1e7),
           "CrB": dict(edge="Ev", depth=0.27, sigma_n=3.8e-14, sigma_p=0.7e-14, law=None, vth=1.1e7),
           "Cr_i_schmidt2007": dict(edge="Ec", depth=0.24, sigma_n=2e-14, sigma_p=4e-15, law=None, vth=1.1e7),
           "CrB_schmidt2007": dict(edge="Ev", depth=0.28, sigma_n=5e-15, sigma_p=1e-14, law=None, vth=1.1e7)}
V_TH_300 = 1.0e7                 #: thermal velocity at 300 K, cm/s (Rein 2005, Eq. 3.15); ∝ T^0.5; a defect's own
                                 #: "vth" (the value its source used) takes its place

#: Mnatsakanov, Levinshtein, Pomortseva, Yurkov 2004, table (silicon): majority-carrier mobility
#: μ_max B (T/300)^β/[1 + B (T/300)^(α+β)], B = [μ_min + μ_max (N_g/N)^γ]/(μ_max − μ_min); cm²/Vs, cm⁻³
MNATSAKANOV2004 = {"e": dict(mumax=1414.0, mumin=68.5, ng=9.2e16, gamma=0.71, alpha=2.42, beta=0.26),
                   "h": dict(mumax=470.5, mumin=44.9, ng=2.2e17, gamma=0.72, alpha=2.20, beta=0.36)}
#: Fell et al. 2021: wavelength grid (nm) of the spontaneous emission integral and the Δn nodes of BulkPhysics' table
FELL2021 = dict(lam=(700.0, 1450.0, 2.0), dn=(1e12, 1e19, 4), n_gauss=48)

#: Free-carrier absorption α = C_n n λ^c_n + C_p p λ^c_p, cm⁻¹, λ in cm: Baker-Finch et al. 2014, Eq. (9) (phosphorus-
#: doped: electrons) and (10) (boron-doped: holes); 1 to 1.5 µm, 1e18 to 5e20 cm⁻³, 300 K
BAKER_FINCH2014 = dict(cn=1.68e-6, en=2.88, cp=1.82e-9, ep=2.18)
#: Sturm and Reaves 1992 (Svantesson and Nilsson's 1.06 µm measurement, 195 to 372 K, with λ² and a 2:1 split):
#: cross-sections σ = c T λ², cm², T in K, λ in µm
STURM_REAVES1992 = dict(cn=1.01e-20, cp=0.51e-20)
FCA_MODELS = ("baker_finch2014", "sturm_reaves1992")

#: Temperature coefficient of resistance of metals, 1/K at 20 °C (handbook values)
TCR = {"Ag": 0.0038, "Cu": 0.0039, "Al": 0.0043}

#: Temperature ranges (K) the sources state; None: no range stated (a fit at 300 K is given 290 to 310 K)
RANGES = {"green1990_eg": (0.0, 415.0), "green1990": (200.0, 500.0), "sproul1991": (275.0, 375.0),
          "misiakos1993": (78.0, 340.0), "sproul1993": (77.0, 400.0), "trupke2003": (77.0, 300.0),
          "richter2012": (290.0, 310.0), "kerr2002": (290.0, 310.0), "altermatt1997": (70.0, 400.0),
          "nguyen2014": (90.0, 363.0), "black2026": (117.0, 463.0), "niewelt2022": (290.0, 310.0), "reggiani2002": (298.15, 973.15),
          "dorkel1981": (200.0, 600.0), "mnatsakanov2004": (50.0, 1000.0), "fell2021": (250.0, 350.0),
          "trupke2003_fit": (77.0, 300.0), "trupke2003_300K": (290.0, 310.0), "bennett_wilson": (290.0, 310.0),
          "slotboom": (290.0, 310.0), "old_slotboom": (290.0, 310.0), "del_alamo": (290.0, 310.0),
          "jain_roulston": (290.0, 310.0), "masetti1983": None, "arora1982": None}


def check_range(model, t, what):
    """Warn (:class:`picaflor.robust.ModelRangeWarning`) when `model` is evaluated at `t` outside the range of
    :data:`RANGES`. Returns True if it warned."""
    rng = RANGES.get(model)
    if rng is None or rng[0] <= float(t) <= rng[1]:
        return False
    from .robust import ModelRangeWarning, model_range_note
    warnings.warn(ModelRangeWarning(model_range_note(what, model, float(t), rng)), stacklevel=3)
    return True


# ------------------------------------------------------------------ band gap, densities of states, n_i
def eg_sentaurus(t, bgn_model=None):
    """Band gap, eV: E_g0 + δE_g0 − α T²/(T + β) (δE_g0 of the band-gap narrowing model, 0 if None)."""
    p = SENTAURUS_BANDGAP
    t = np.asarray(t, float)
    return p["eg0"] + SENTAURUS_DEG0.get(bgn_model, 0.0) - p["alpha"] * t ** 2 / (t + p["beta"])


def band_gap(t, model="passler2002", bgn_model=None):
    """E_g(T), eV, of the model named: "passler2002" (:func:`picaflor.simodels.eg_passler`) or "sentaurus"."""
    if model == "passler2002":
        from .simodels import eg_passler
        return eg_passler(t)
    if model == "sentaurus":
        return eg_sentaurus(t, bgn_model)
    if model == "green1990":
        return eg_green1990(t)
    raise ValueError(model)


def eg_green1990(t):
    """E_g(T), eV: Green 1990, Table IV (Bludau, Onton, Heinke 1974 up to 300 K; Macfarlane's data above), 0 to 415 K."""
    t = np.asarray(t, float)
    out = np.empty(t.shape)
    lo = -np.inf
    for hi, a, b, c in GREEN1990_EG:
        m = (t > lo) & (t <= hi)
        out[m] = a + b * t[m] + c * t[m] ** 2
        lo = hi
    return out if out.ndim else float(out)


def ni_fit(t, model):
    """n_i(T), cm⁻³, of a published fit: "sproul1991", "misiakos1993" (a (T/300)^b exp(−c/T)); "sproul1993",
    "trupke2003" (a T^b exp(−E_g/2kT) with the gap of :func:`eg_green1990`, which the fits were made with)."""
    t = np.asarray(t, float)
    if model in NI_FITS:
        a, b, c = NI_FITS[model]
        return a * (t / T0) ** b * np.exp(-c / t)
    a, b = NI_GAP_FITS[model]
    return a * t ** b * np.exp(-eg_green1990(t) / (2 * K_B_EV * t))


def dos_formula1(t):
    """(N_c, N_v), cm⁻³, from temperature-dependent effective masses: m_n = 6^(2/3) (m_t² m_l)^(1/3) with
    m_t = a E_g(0)/E_g(T) (the gap of :func:`eg_sentaurus`), m_p a rational function of T;
    N = 2.5094e19 (m/m_0)^(3/2) (T/300)^(3/2)."""
    d = SENTAURUS_DOS
    t = np.asarray(t, float)
    mt = d["a"] * eg_sentaurus(0.0) / eg_sentaurus(t)
    mn = 6.0 ** (2.0 / 3.0) * (mt ** 2 * d["ml"]) ** (1.0 / 3.0)
    a, b, c, dd, e, f, g, h, i = d["h"]
    mp = ((a + b * t + c * t ** 2 + dd * t ** 3 + e * t ** 4) / (1 + f * t + g * t ** 2 + h * t ** 3 + i * t ** 4)) \
        ** (2.0 / 3.0)
    s = d["prefactor"] * (t / T0) ** 1.5
    return s * mn ** 1.5, s * mp ** 1.5


def dos_formula2(t):
    """(N_c, N_v), cm⁻³: the values at 300 K times (T/300)^(3/2)."""
    d = SENTAURUS_DOS
    s = (np.asarray(t, float) / T0) ** 1.5
    return d["nc300"] * s, d["nv300"] * s


def dos(t, model):
    if model == "sentaurus_formula1":
        return dos_formula1(t)
    if model == "sentaurus_formula2":
        return dos_formula2(t)
    if model == "green1990":
        g = GREEN1990_DOS
        tn = np.asarray(t, float) / T0
        return g["nc300"] * tn ** g["ec"], g["nv300"] * tn ** g["ev"]
    raise ValueError(model)


def ni_dos(t, eg_model, dos_model, bgn_model=None):
    """n_i = sqrt(N_c N_v) exp(−E_g/2kT), cm⁻³."""
    t = np.asarray(t, float)
    nc, nv = dos(t, dos_model)
    return np.sqrt(nc * nv) * np.exp(-band_gap(t, eg_model, bgn_model) / (2 * K_B_EV * t))


def ni_pinned(ni_t, ni_at_300, ni_300, t):
    """n_i(T) of a model with a rigid band-gap offset that makes it `ni_300` at 300 K:
    n_i(T) [ni_300/n_i(300 K)]^(300/T)."""
    return ni_t * (ni_300 / ni_at_300) ** (T0 / np.asarray(t, float))


def level_from_ec(ec_minus_et, t, eg_model, dos_model, bgn_model=None):
    """E_t − E_i (eV) at temperature T of a defect level given by its depth below the conduction band:
    E_g/2 − (E_c − E_t) − (kT/2) ln(N_v/N_c), the intrinsic level being at (E_c + E_v)/2 + (kT/2) ln(N_v/N_c)."""
    nc, nv = dos(t, dos_model)
    return float(band_gap(t, eg_model, bgn_model) / 2 - ec_minus_et - 0.5 * K_B_EV * t * np.log(nv / nc))


def defect_level(name, n_t, t, eg_model, dos_model, bgn_model=None):
    """(E_t − E_i in eV, τ_n0, τ_p0 in s) at temperature T of the defect `name` of :data:`DEFECTS` at the density
    `n_t` (cm⁻³): τ_n0 = 1/(N_t σ_n(T) v_th(T)), τ_p0 likewise; both cross-sections follow the defect's law from
    their values at 300 K (their ratio k is taken as constant), v_th = 1.0e7 (T/300)^0.5 cm/s (1.1e7 for the chromium
    entries, the value of their sources); the level from its
    distance to the band edge with the band gap and the densities of states of the models named."""
    if name not in DEFECTS:
        raise ValueError(f"defect: one of {sorted(DEFECTS)}, not {name!r}")
    if not n_t > 0:
        raise ValueError(f"defect {name}: the density must be > 0 cm⁻³")
    if dos_model == "none":
        raise ValueError("Physics.srh_defects needs Physics.dos_model (the level is given from a band edge)")
    d = DEFECTS[name]
    t = float(t)
    f = 1.0
    if d["law"] is not None:
        kind, c = d["law"]
        f = (t / T0) ** c if kind == "power" else math.exp(-c / K_B_EV * (1.0 / t - 1.0 / T0))
    vth = d.get("vth", V_TH_300) * math.sqrt(t / T0)
    if d["edge"] == "Ec":
        et = level_from_ec(d["depth"], t, eg_model, dos_model, bgn_model)
    else:
        nc, nv = dos(t, dos_model)
        et = float(d["depth"] - band_gap(t, eg_model, bgn_model) / 2 - 0.5 * K_B_EV * t * np.log(nv / nc))
    return et, 1.0 / (n_t * d["sigma_n"] * f * vth), 1.0 / (n_t * d["sigma_p"] * f * vth)


# ------------------------------------------------------------------ doping-induced band-gap narrowing
def bgn_doping(n_tot, model, majority="p"):
    """ΔE_g (eV, positive = narrower) of the doping-only models, from the total dopant density (cm⁻³)."""
    n = np.asarray(n_tot, float)
    if model == "jain_roulston":
        a, b, c, d = JAIN_ROULSTON[majority]
        return a * n ** (1 / 3) + b * n ** 0.25 + (c + d) * np.sqrt(n)
    eref, nref = BGN_DOPING[model]
    with np.errstate(divide="ignore"):
        x = np.log(np.where(n > 0, n, nref * 1e-300) / nref)
    if model == "bennett_wilson":
        return np.where(n >= nref, eref * x ** 2, 0.0)
    if model == "del_alamo":
        return np.where(n >= nref, eref * x, 0.0)
    return eref * (x + np.sqrt(x ** 2 + 0.5))                 # slotboom, old_slotboom


# ------------------------------------------------------------------ incomplete ionisation
def ionised_fraction(carrier, n_dop, n_tot, dopant, n_band, t):
    """Ionised fraction of a dopant: 1/(1 + g c/c_1), c the majority-carrier density, c_1 = N_band exp(−ΔE/kT),
    ΔE = E_0 − α N_tot^(1/3); 1 above the critical density."""
    e0, g, _ = IONISATION[dopant]
    de = e0 - IONISATION_ALPHA * np.asarray(n_tot, float) ** (1.0 / 3.0)
    c1 = n_band * np.exp(-de / (K_B_EV * t))
    return np.where(np.asarray(n_dop, float) >= IONISATION_NCRIT, 1.0, 1.0 / (1.0 + g * np.asarray(carrier, float) / c1))


def ionised_density(n_dop, dopant, nie, n_band, t, model="fixed_level"):
    """Ionised density (cm⁻³) of a single dopant species of density `n_dop` in a neutral bulk at equilibrium:
    c − n_i,eff²/c = N f(c), solved for the majority density c by bisection in ln c; f of the model named
    ("fixed_level" or "altermatt2006")."""
    n_dop = float(n_dop)
    if n_dop <= 0:
        return 0.0
    if model == "altermatt2006":
        def frac(c):
            return float(ionised_fraction_altermatt(c, n_dop, dopant, n_band, t))
    else:
        if n_dop >= IONISATION_NCRIT:
            return n_dop

        def frac(c):
            return float(ionised_fraction(c, n_dop, n_dop, dopant, n_band, t))

    def res(lc):
        c = math.exp(lc)
        return c - nie ** 2 / c - n_dop * frac(c)
    lo, hi = math.log(nie), math.log(n_dop + nie)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if res(mid) > 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-15:
            break
    c = math.exp(0.5 * (lo + hi))
    return n_dop * frac(c)


def ionised_fraction_altermatt(carrier, n_dop, dopant, n_band, t):
    """Ionised fraction 1 − b c/(c + g N_band exp(−E_dop/kT)) with b = 1/(1 + (N/N_b)^d) and
    E_dop = E_dop,0/(1 + (N/N_ref)^c): the dopant level moves to the band edge and the bound fraction vanishes above
    the Mott density."""
    e0, nref, c, nb, d, g, _ = ALTERMATT2006[dopant]
    n = np.asarray(n_dop, float)
    edop = e0 / (1 + (n / nref) ** c)
    bb = 1 / (1 + (n / nb) ** d)
    carrier = np.asarray(carrier, float)
    return 1 - bb * carrier / (carrier + g * n_band * np.exp(-edop / (K_B_EV * t)))


def b_low_nguyen2014(t):
    """Radiative coefficient at low carrier density, cm³/s (Nguyen et al. 2014, Eq. 5)."""
    return 10 ** np.polynomial.polynomial.polyval(np.asarray(t, float), NGUYEN2014_B)


def b_ni2_nguyen2014(t):
    """B n_i², cm⁻³/s (Nguyen et al. 2014, Eq. 3): the measured product, independent of any model of n_i."""
    return 10 ** np.polynomial.polynomial.polyval(np.asarray(t, float), NGUYEN2014_BNI2)


# ------------------------------------------------------------------ mobility (doping-only models)
def mobility_lattice(t):
    """(μ_e, μ_h), cm²/Vs: μ_L (T/300)^−ζ."""
    tn = np.asarray(t, float) / T0
    p = LATTICE
    return p["mu_e"] * tn ** -p["zeta_e"], p["mu_h"] * tn ** -p["zeta_h"]


def mobility_masetti(n_tot, t):
    """(μ_e, μ_h): μ_min1 exp(−P_c/N) + (μ_const − μ_min2)/(1 + (N/C_r)^α) − μ_1/(1 + (C_s/N)^β), μ_const the
    lattice mobility at T."""
    n = np.maximum(np.asarray(n_tot, float), 1e-30)
    out = []
    for c, mu_l in zip("eh", mobility_lattice(t)):
        p = MASETTI[c]
        out.append(p["mumin1"] * np.exp(-p["pc"] / n) + (mu_l - p["mumin2"]) / (1 + (n / p["cr"]) ** p["alpha"])
                   - p["mu1"] / (1 + (p["cs"] / n) ** p["beta"]))
    return tuple(out)


def mobility_arora(n_tot, t):
    """(μ_e, μ_h): μ_min + μ_d/(1 + (N/N_0)^A*), each parameter a power of T/300."""
    n = np.asarray(n_tot, float)
    tn = np.asarray(t, float) / T0
    out = []
    for c in "eh":
        p = ARORA[c]
        out.append(p["amin"] * tn ** p["alm"] + p["ad"] * tn ** p["ald"]
                   / (1 + (n / (p["an"] * tn ** p["aln"])) ** (p["aa"] * tn ** p["ala"])))
    return tuple(out)


def mobility_reggiani(na, nd, t, donor="As"):
    """(μ_e, μ_h), University of Bologna bulk mobility: μ_0 + (μ_L − μ_0)/(1 + (N_D/C_r1)^α + (N_A/C_r2)^β)
    − μ_1/(1 + (N_D/C_s1 + N_A/C_s2)^−2), μ_L = μ_max T_n^(−γ + c T_n), μ_0 and μ_1 the dopant-weighted averages of
    their donor and acceptor values."""
    na = np.asarray(na, float)
    nd = np.asarray(nd, float)
    tn = np.asarray(t, float) / T0
    tot = np.maximum(na + nd, 1e-30)
    out = []
    for key in ("e_P" if donor == "P" else "e_As", "h"):
        p = REGGIANI[key]
        pw = lambda name: p[name][0] * tn ** p[name][1]
        mu_l = p["mumax"] * tn ** (-p["gamma"] + p["c"] * tn)
        mu0 = (pw("mu0d") * nd + pw("mu0a") * na) / tot
        mu1 = (pw("mu1d") * nd + pw("mu1a") * na) / tot
        s = np.maximum(nd / pw("cs1") + na / p["cs2"], 1e-300)
        out.append(mu0 + (mu_l - mu0) / (1 + (nd / pw("cr1")) ** p["alpha"] + (na / pw("cr2")) ** p["beta"])
                   - mu1 / (1 + s ** -2.0))
    return tuple(out)


def mobility_dorkel(n_ion, n, p, t):
    """(μ_e, μ_h), cm²/Vs: Dorkel and Leturcq 1981, Eq. (1) to (7): lattice, ionised-impurity (Brooks–Herring) and
    carrier–carrier scattering combined by μ = μ_L [1.025/(1 + (X/1.68)^1.43) − 0.025],
    X = [6 μ_L (μ_I + μ_ccs)/(μ_I μ_ccs)]^0.5. `n_ion` the ionised dopant density, `n`, `p` the carrier densities."""
    t = float(t)
    n = np.asarray(n, float)
    pn = np.maximum(n * np.asarray(p, float), 1.0)       # a solver iterate can hold a non-positive density: there the
                                                         # carrier–carrier term is negligible, as at pn = 1 cm⁻⁶
    c1, c2 = DORKEL1981["ccs"]
    f1, f2, f3, f4 = DORKEL1981["fx"]
    mu_ccs = c1 * t ** 1.5 / np.sqrt(pn) / np.log(1 + c2 * t * t * pn ** (-1.0 / 3.0))
    out = []
    for key in ("e", "h"):
        mu0, alpha, a, b = DORKEL1981[key]
        mu_l = mu0 * (t / T0) ** (-alpha)
        bt2 = b * t * t
        mu_i = a * t ** 1.5 / n_ion / (math.log(1 + bt2 / n_ion) - bt2 / (n_ion + bt2))
        x = np.sqrt(6 * mu_l * (mu_i + mu_ccs) / (mu_i * mu_ccs))
        out.append(mu_l * (f1 / (1 + (x / f2) ** f3) - f4))
    return out[0], out[1]


def mobility_mnatsakanov(n_tot, t):
    """(μ_e, μ_h), cm²/Vs: Mnatsakanov et al. 2004, Eq. (2), (3) with the silicon parameters of its table; a
    majority-carrier mobility (50 to 1000 K, 1e13 to 1e20 cm⁻³), used here for both carriers with the total dopant
    density. At 300 K it is the Caughey–Thomas form μ_min + (μ_max − μ_min)/(1 + (N/N_g)^γ) (its Eq. 1)."""
    n = np.maximum(np.asarray(n_tot, float), 1e-30)
    tn = np.asarray(t, float) / T0
    out = []
    for c in "eh":
        p = MNATSAKANOV2004[c]
        b = (p["mumin"] + p["mumax"] * (p["ng"] / n) ** p["gamma"]) / (p["mumax"] - p["mumin"])
        out.append(p["mumax"] * b * tn ** p["beta"] / (1 + b * tn ** (p["alpha"] + p["beta"])))
    return tuple(out)


DOPING_ONLY_MOBILITY = ("lattice", "masetti1983", "arora1982", "reggiani2002", "mnatsakanov2004")


def mobility_doping_only(model, na, nd, t, donor="As"):
    """(μ_e, μ_h) of a model that depends on the dopant densities and the temperature only."""
    if model == "lattice":
        return mobility_lattice(t)
    if model == "masetti1983":
        return mobility_masetti(np.asarray(na, float) + np.asarray(nd, float), t)
    if model == "arora1982":
        return mobility_arora(np.asarray(na, float) + np.asarray(nd, float), t)
    if model == "reggiani2002":
        return mobility_reggiani(na, nd, t, donor)
    if model == "mnatsakanov2004":
        return mobility_mnatsakanov(np.asarray(na, float) + np.asarray(nd, float), t)
    raise ValueError(model)


# ------------------------------------------------------------------ Auger
def black2026_coefficients(t):
    """(C_n0, C_p0, g_max,eeh, g_max,ehh, N_ref) of Black et al. 2026 at T: screened coefficients (direct plus
    phonon-assisted eeh, phonon-assisted ehh), low-concentration Coulomb enhancement and its reference density."""
    b = BLACK2026
    t = np.asarray(t, float)
    kt = K_B_EV * t
    pa = lambda c0, hw: c0 * (1 + 2 / (np.exp(hw / kt) - 1))
    cn0 = b["c0_eeh_dir"] * np.exp(-b["ea_eeh"] / kt) + pa(b["c0_eeh_pa"], b["hw_eeh"])
    cp0 = pa(b["c0_ehh_pa"], b["hw_ehh"])
    e = 1 + b["a"] * np.exp(-(t / b["t_ref"]) ** b["alpha"])
    return cn0, cp0, b["gmax_eeh_inf"] * e, b["gmax_ehh_inf"] * e, b["n_ref_300"] * (t / T0) ** b["beta"]


def auger_black2026(n, p, nie2, t):
    """Auger rate, cm⁻³ s⁻¹: (np − n_i,eff²)(C_n0 g_eeh n + C_p0 g_ehh p), g = 1 + (g_max − 1)/(1 + ((n + p)/N_ref)^θ)."""
    cn0, cp0, gn, gp, nref = black2026_coefficients(t)
    n = np.asarray(n, float)
    p = np.asarray(p, float)
    x = 1 / (1 + ((n + p) / nref) ** BLACK2026["theta"])
    return (n * p - nie2) * (cn0 * (1 + (gn - 1) * x) * n + cp0 * (1 + (gp - 1) * x) * p)


def c_amb_black2026_empirical(t):
    """Ambipolar Auger coefficient at low carrier concentration, cm⁶/s (Black et al. 2026, Eq. 6): a description of
    the measurements, not a rate law (it does not separate the two processes)."""
    e = BLACK2026_EMPIRICAL
    t = np.asarray(t, float)
    return e["c"] * (1 + e["a"] * np.exp(-(t / e["t1"]) ** e["p"])) * (1 + t / e["t2"])


def auger_sentaurus(n, p, nie2, t):
    """Auger rate, cm⁻³ s⁻¹: (C_n n + C_p p)(np − n_i,eff²), C = (A + B T/300 + C (T/300)²)(1 + H exp(−c/N_0))."""
    tn = np.asarray(t, float) / T0
    n = np.asarray(n, float)
    p = np.asarray(p, float)
    coef = []
    for dens, (a, b, c, h, n0) in ((n, SENTAURUS_AUGER["e"]), (p, SENTAURUS_AUGER["h"])):
        coef.append((a + b * tn + c * tn ** 2) * (1 + h * np.exp(-dens / n0)))
    return (coef[0] * n + coef[1] * p) * (n * p - nie2)


def auger_richter2012(n, p, nie2, n0, p0, dn):
    """Auger rate, cm⁻³ s⁻¹, at 300 K (Richter et al. 2012, the Auger terms of Eq. 18):
    (np − n_i,eff²)(C_n g_eeh n_0 + C_p g_ehh p_0 + C_Δ Δn^0.92), g = 1 + (g_max − 1){1 − tanh[(c_0/N_0)^e]}."""
    r = RICHTER2012
    geeh = 1 + r["gn"] * (1 - np.tanh((n0 / r["n0n"]) ** r["en"]))
    gehh = 1 + r["gp"] * (1 - np.tanh((p0 / r["n0p"]) ** r["ep"]))
    dn = np.maximum(np.asarray(dn, float), 0.0)
    return (np.asarray(n, float) * p - nie2) * (r["cn"] * geeh * n0 + r["cp"] * gehh * p0 + r["cd"] * dn ** r["ed"])


def auger_kerr2002(n, p, nie2, n0, p0, dn):
    """Auger rate, cm⁻³ s⁻¹, at 300 K (Kerr and Cuevas 2002, Eq. 20, with np − n_i,eff² for np):
    (np − n_i,eff²)(1.8e-24 n_0^0.65 + 6e-25 p_0^0.65 + 3e-27 Δn^0.8)."""
    k = KERR2002
    dn = np.maximum(np.asarray(dn, float), 0.0)
    return (np.asarray(n, float) * p - nie2) * (k["cn"] * n0 ** k["e0"] + k["cp"] * p0 ** k["e0"] + k["cd"] * dn ** k["ed"])


def auger_altermatt1997(n, p, nie2, t):
    """Auger rate, cm⁻³ s⁻¹, from 70 to 400 K (Altermatt et al. 1997; fitted to low-injection lifetimes):
    (C_n g_eeh n + C_p g_ehh p)(np − n_i,eff²), g = 1 + (g_max(T) − 1){1 − tanh[(c/5e16)^e]}."""
    a = ALTERMATT1997
    t = np.asarray(t, float)
    n = np.asarray(n, float)
    p = np.asarray(p, float)
    cp = a["cp"][0] + a["cp"][1] * t + a["cp"][2] * t ** 2
    geeh = 1 + (a["gn"][0] * t ** a["gn"][1] - 1) * (1 - np.tanh((n / a["n0"]) ** a["en"]))
    gehh = 1 + (a["gp"][0] * t ** a["gp"][1] - 1) * (1 - np.tanh((p / a["n0"]) ** a["ep"]))
    return (a["cn"] * geeh * n + cp * gehh * p) * (n * p - nie2)


# ------------------------------------------------------------------ SRH lifetime laws
def srh_tau_factor(t, law, coeff):
    """τ(T)/τ(300 K): "power" (T/300)^coeff; "exp" exp(coeff (T/300 − 1)); "multiphonon"
    (T/300)^−0.5 exp[(coeff/k)(1/T − 1/300)] with coeff the capture barrier E_∞ in eV (a cross-section
    σ_∞ exp(−E_∞/kT) and a thermal velocity ∝ T^0.5; Rein 2005); "none" 1."""
    if law == "none":
        return 1.0
    tn = float(t) / T0
    if law == "power":
        return tn ** coeff
    if law == "exp":
        return math.exp(coeff * (tn - 1.0))
    if law == "multiphonon":
        return tn ** -0.5 * math.exp(coeff / K_B_EV * (1.0 / float(t) - 1.0 / T0))
    raise ValueError(law)


# ------------------------------------------------------------------ the device at another temperature
def device_at_temperature(dev, temperature_c):
    """Copy of a :class:`picaflor.device.PC3DDevice` at another temperature with the laws of its `Physics`:
    ``skin_tlaw = "nieff"`` multiplies the J01 tables by r², the J02 tables by r (G_sh unchanged), and the J01 and J02 of
    the regions of a surface layout likewise,
    r = n_i,eff(T_new)/n_i,eff(T_old) at equilibrium from the device's own models (with ``skin_gamma`` γ and
    ``skin_ea`` E_a also by a and √a, a = (T_new/T_old)^γ exp[−(E_a/k)(1/T_new − 1/T_old)]); ``optics_tlaw = "eg_shift"`` moves
    the absorption column by the change of the band gap of ``eg_model``, as PC3D's temperature model does with its own
    band-gap law; ``optics_tlaw = "green2022"`` multiplies the absorption column by the ratio of
    :func:`alpha_factor_green2022` at the two temperatures (the measured temperature coefficients of Green 2022)."""
    from dataclasses import replace
    from .device import interpolate_columns
    from .units import HC, T_OFFSET
    ph = dev.physics
    new = replace(dev, temperature_c=temperature_c)
    if temperature_c == dev.temperature_c:
        return new
    changes = {}
    if ph.skin_tlaw == "nieff":
        r = equilibrium_nieff(new) / equilibrium_nieff(dev)
        a = 1.0
        if ph.skin_gamma or ph.skin_ea:            # the user's activation term on top of n_i,eff²
            t0, t1 = dev.temperature_c + T_OFFSET, temperature_c + T_OFFSET
            a = (t1 / t0) ** ph.skin_gamma * math.exp(-ph.skin_ea / K_B_EV * (1.0 / t1 - 1.0 / t0))
        for side in ("front", "rear"):
            s = getattr(dev, side)
            if a == 1.0:
                changes[side] = replace(s, jo1=np.asarray(s.jo1, float) * r ** 2, jo2=np.asarray(s.jo2, float) * r)
            else:
                changes[side] = replace(s, jo1=np.asarray(s.jo1, float) * (r ** 2 * a),
                                        jo2=np.asarray(s.jo2, float) * (r * math.sqrt(a)))
            lay = getattr(dev, side + "_layout")
            if lay is not None:
                changes[side + "_layout"] = lay.scaled(r ** 2 * a, r * math.sqrt(a))
    if ph.optics_tlaw == "eg_shift":
        bgn = ph.bgn if ph.bgn in SENTAURUS_DEG0 else None
        delta_e = float(band_gap(temperature_c + T_OFFSET, ph.eg_model, bgn)
                        - band_gap(dev.temperature_c + T_OFFSET, ph.eg_model, bgn))
        sp_old = np.array(dev.spectrum, dtype=float)
        sp = sp_old.copy()
        for i in range(sp.shape[0]):
            old_l = sp_old[i, 0]
            if not old_l > 0:
                break
            sp[i, 2] = interpolate_columns(old_l / (1 - delta_e * old_l / HC), sp_old[:, 0], sp_old[:, 2], log=True)
        changes["spectrum"] = sp
    elif ph.optics_tlaw == "green2022":
        sp = np.array(dev.spectrum, dtype=float)
        ok = sp[:, 0] > 0
        sp[ok, 2] = sp[ok, 2] * (alpha_factor_green2022(sp[ok, 0], temperature_c + T_OFFSET)
                                 / alpha_factor_green2022(sp[ok, 0], dev.temperature_c + T_OFFSET))
        changes["spectrum"] = sp
    return replace(new, **changes) if changes else new


def _green2022_columns():
    a = np.array(GREEN2022, float)
    return a[:, 0], a[:, 1], a[:, 2] * 1e-4


def alpha_factor_green2022(wavelength_nm, t):
    """Factor f(λ, T) by which the absorption coefficient of silicon at 25 °C is multiplied at the temperature T (K):
    exp[c (T − 298.15)] up to 1030 nm, (T/298.15)^(298.15 c) beyond, with c(λ) the normalised temperature coefficient
    of Green 2022 (Table 1), interpolated linearly in wavelength and held at its end values outside 250 to 1450 nm."""
    lam, _, c = _green2022_columns()
    w = np.asarray(wavelength_nm, float)
    cw = np.interp(w, lam, c)
    t = float(t)
    return np.where(w <= GREEN2022_SWITCH, np.exp(cw * (t - GREEN2022_T0)), (t / GREEN2022_T0) ** (cw * GREEN2022_T0))


def alpha_green2022(wavelength_nm, t=GREEN2022_T0):
    """Absorption coefficient of lightly doped silicon, cm⁻¹, at the wavelength (nm, 250 to 1450) and temperature
    (K): Green 2022, Table 1 at 25 °C (interpolated in log α), times :func:`alpha_factor_green2022`."""
    lam, a25, _ = _green2022_columns()
    w = np.asarray(wavelength_nm, float)
    return np.exp(np.interp(w, lam, np.log(a25))) * alpha_factor_green2022(w, t)


def f_photon_recycling(model, w_cm, dn=0.0):
    """Fraction of the radiative recombination that is reabsorbed in the wafer (Niewelt et al. 2022):
    "niewelt2022_planar" (Eq. 12, mirror-like planar surfaces; depends on Δn through free-carrier absorption) or
    "niewelt2022_diffuse" (Eq. 13, diffuse scattering at textured surfaces). `w_cm` the wafer thickness, 1e-4 to 0.1 cm."""
    lo, hi = NIEWELT2022_PR["w"]
    if not (lo <= w_cm <= hi):
        raise ValueError(f"photon recycling ({model}): the wafer thickness must lie between {lo:g} and {hi:g} cm, "
                         f"not {w_cm:g} cm")
    lg = math.log10(w_cm)
    if model == "niewelt2022_planar":
        a, b, c, d = NIEWELT2022_PR["planar"]
        dn = np.clip(np.asarray(dn, float), 0.0, NIEWELT2022_PR["dn_max"])
        return a + b * lg - c * dn ** d
    if model == "niewelt2022_diffuse":
        a, b, c, d = NIEWELT2022_PR["diffuse"]
        return a + b * lg ** 3 + c * lg ** 2 + d * lg + 0.0 * np.asarray(dn, float)
    raise ValueError(model)


# ------------------------------------------------------------------ photon recycling of Fell et al. 2021
HC_EV_NM = 1239.841984           #: h c, eV nm


def _tn_lambertian(x):
    """Transmission of Lambertian light through a slab of optical depth x = αW (Fell 2021, Eq. 14):
    e^{−x}(1 − x) − x² Ei(−x), with Ei(−x) = −E1(x)."""
    from scipy.special import exp1
    x = np.asarray(x, float)
    return np.exp(-x) * (1 - x) + x * x * exp1(np.maximum(x, 1e-300))


def _f_reabs_pass(xo, r):
    """Fell 2021, Eq. 16: reabsorbed fraction of light emitted uniformly over the depth along a direction with the
    oblique optical depth `xo` = αW/cos θ and the mean internal reflectance `r` of the two faces."""
    tr = np.exp(-xo)
    one_t = -np.expm1(-xo)
    return 1 - one_t / xo * (1 - r * one_t / (1 - r * tr))


def fell2021_f_lambda(x, n_ref, surfaces="diffuse"):
    """Reabsorption probability f_reabs(λ) of spontaneous emission in a wafer of optical depth `x` = αW (α the total
    absorption coefficient) and refractive index `n_ref` (Fell et al. 2021). "diffuse" (Eq. 17): Lambertian faces,
    the pass transmission T_n of Eq. 14 with its angle (αW/cos θ_n = −ln T_n) and the internal reflectance 1 − 1/n².
    "planar" (Eq. 18): mirror-like faces to air, isotropic emission: the rays outside the escape cone (a share
    (1 − 1/n²)^0.5) are reabsorbed; inside it Eq. 16 with the unpolarised Fresnel reflectance, integrated over
    cos θ by Gauss–Legendre in the cosine of the angle in air (the reflectance is smooth in it)."""
    x = np.asarray(x, float)
    n_ref = np.asarray(n_ref, float) + 0.0 * x
    if surfaces == "diffuse":
        tn = _tn_lambertian(x)
        return _f_reabs_pass(-np.log(tn), 1 - 1 / n_ref ** 2)
    if surfaces != "planar":
        raise ValueError(f"surfaces: 'planar' or 'diffuse', not {surfaces!r}")
    u, wu = np.polynomial.legendre.leggauss(FELL2021["n_gauss"])
    u, wu = 0.5 * (u + 1), 0.5 * wu                      # u = cos θ_air on (0, 1)
    xs, ns = x[..., None], n_ref[..., None]
    mu = np.sqrt(1 - (1 - u * u) / ns ** 2)              # cos θ inside the silicon
    rs = ((ns * mu - u) / (ns * mu + u)) ** 2
    rp = ((ns * u - mu) / (ns * u + mu)) ** 2
    f = _f_reabs_pass(xs / mu, 0.5 * (rs + rp))
    cone = np.sum(wu * f * u / (ns ** 2 * mu), axis=-1)  # ∫ f dμ over the cone, dμ = u du/(n² μ)
    return np.sqrt(1 - 1 / n_ref ** 2) + cone


def f_reabs_fell2021(w_cm, t, n=0.0, p=0.0, surfaces="diffuse", fca_model="baker_finch2014", t_law="linear"):
    """Photon recycling: the fraction f_reabs,bb of the radiative recombination that band-to-band absorption takes
    back in a wafer of thickness `w_cm` at temperature `t` (K) with the carrier densities `n`, `p` (cm⁻³, uniform)
    (Fell et al. 2021, Eq. 19): the average of f_reabs(λ) α_bb/(α_bb + α_FCA) over the spontaneous emission rate
    (ħω)² n² α_bb/(exp(ħω/kT) − 1), with α = α_bb + α_FCA in f_reabs(λ) (:func:`fell2021_f_lambda`). α_bb and the
    refractive index: Green 2022 at T (the paper used Schinke 2015); α_FCA: :func:`alpha_fca`. The radiative rate is
    multiplied by 1 − f."""
    if not w_cm > 0:
        raise ValueError(f"photon recycling (fell2021): the wafer thickness must be > 0 cm, not {w_cm:g} cm")
    lo, hi, step = FELL2021["lam"]
    lam = np.arange(lo, hi + 0.5 * step, step)
    a_bb = alpha_green2022(lam, t)
    nr = n_green2022(lam, t)
    a_f = alpha_fca(lam, float(n), float(p), t, fca_model, t_law)
    e = HC_EV_NM / lam
    r = e * e * nr * nr * a_bb / np.expm1(e / (K_B_EV * float(t)))
    f = fell2021_f_lambda((a_bb + a_f) * w_cm, nr, surfaces) * a_bb / (a_bb + a_f)
    return float(np.trapezoid(f * r, e) / np.trapezoid(r, e))


def fell2021_table(w_cm, t, n0, p0, surfaces, fca_model="baker_finch2014", t_law="linear"):
    """(log10 Δn nodes, f at them) of :func:`f_reabs_fell2021` with n = n_0 + Δn, p = p_0 + Δn, for the
    interpolation of :func:`fell2021_interp`."""
    lo, hi, per = FELL2021["dn"]
    lg = np.linspace(math.log10(lo), math.log10(hi), int(round(per * (math.log10(hi) - math.log10(lo)))) + 1)
    f = np.array([f_reabs_fell2021(w_cm, t, n0 + 10 ** v, p0 + 10 ** v, surfaces, fca_model, t_law) for v in lg])
    return lg, f


def fell2021_interp(table, dn):
    """f at the excess density `dn` (cm⁻³) from a table of :func:`fell2021_table`: linear in log10 Δn, held at the
    ends (below 1e12 cm⁻³ the free carriers injected no longer matter)."""
    lg, f = table
    d = np.maximum(np.asarray(dn, float), 10 ** lg[0])
    return np.interp(np.log10(d), lg, f)


def fullcell_case_at_temperature(case, temperature_c, reference_c=25.0, tcr="Ag", sheet_tcr=0.0):
    """Copy of a :class:`picaflor.fullcell.FullCellCase` with the resistance of its metal lines at another temperature:
    ``rho``, ``r_lin`` and ``r_feed`` of every line are multiplied by [1 + α (T − 20)]/[1 + α (T_ref − 20)], α the
    temperature coefficient of resistance at 20 °C. ``tcr``: a metal of :data:`TCR` ("Ag", "Cu", "Al"), a number
    (1/K), or a mapping from a line's ``family`` to either (families not named keep their values). ``sheet_tcr``: the
    same for the sheets (0: unchanged; emitter and TCO sheets are not metals). Contact resistivities are left as given.
    The unit-cell and edge tables carry the temperature of the silicon (build them from
    ``dev.with_temperature(temperature_c)``)."""
    from dataclasses import replace

    def alpha(x):
        if isinstance(x, str):
            if x not in TCR:
                raise ValueError(f"metal: one of {sorted(TCR)} or a number, not {x!r}")
            return TCR[x]
        return float(x)

    def factor(a):
        return (1 + a * (temperature_c - 20.0)) / (1 + a * (reference_c - 20.0))

    lines = []
    for ln in case.lines:
        if isinstance(tcr, dict):
            if ln.family not in tcr:
                lines.append(ln)
                continue
            f = factor(alpha(tcr[ln.family]))
        else:
            f = factor(alpha(tcr))
        lines.append(replace(ln, rho=ln.rho * f, r_lin=None if ln.r_lin is None else ln.r_lin * f,
                             r_feed=None if ln.r_feed is None else ln.r_feed * f))
    fs = factor(alpha(sheet_tcr))
    sheets = [replace(sh, r_sheet=sh.r_sheet * fs) for sh in case.sheets]
    return replace(case, lines=lines, sheets=sheets, temperature=temperature_c + 273.15)


def n_green2022(wavelength_nm, t=GREEN2022_T0):
    """Real refractive index of lightly doped silicon at the wavelength (nm, 250 to 1450) and temperature (K):
    Green 2022, Table 1 at 25 °C, times exp[c_n (T − 298.15)] with its normalised temperature coefficient c_n;
    interpolated linearly in wavelength."""
    a = np.array(GREEN2022_N, float)
    w = np.asarray(wavelength_nm, float)
    return np.interp(w, a[:, 0], a[:, 1]) * np.exp(np.interp(w, a[:, 0], a[:, 2] * 1e-4) * (float(t) - GREEN2022_T0))


# ------------------------------------------------------------------ free-carrier absorption
def fca_cross_sections(wavelength_nm, t, model="baker_finch2014", t_law="linear"):
    """(σ_n, σ_p), cm²: free-carrier absorption per electron and per hole at the wavelength (nm) and temperature (K).
    "baker_finch2014": 1.68e-6 λ^2.88 and 1.82e-9 λ^2.18 (λ in cm; heavily doped silicon at 300 K), times T/300 with
    ``t_law="linear"`` (the temperature law of Svantesson and Nilsson 1979 applied to it: an assumption) or as it is
    with ``t_law="none"``. "sturm_reaves1992": (1.01e-20, 0.51e-20) T λ² (λ in µm; lightly doped or injected carriers)."""
    w = np.asarray(wavelength_nm, float)
    t = float(t)
    if model == "baker_finch2014":
        b = BAKER_FINCH2014
        if t_law not in ("linear", "none"):
            raise ValueError(f"t_law: 'linear' or 'none', not {t_law!r}")
        f = t / T0 if t_law == "linear" else 1.0
        cm = w * 1e-7
        return f * b["cn"] * cm ** b["en"], f * b["cp"] * cm ** b["ep"]
    if model == "sturm_reaves1992":
        um2 = (w * 1e-3) ** 2
        return STURM_REAVES1992["cn"] * t * um2, STURM_REAVES1992["cp"] * t * um2
    raise ValueError(f"free-carrier absorption: one of {FCA_MODELS}, not {model!r}")


def alpha_fca(wavelength_nm, n, p, t, model="baker_finch2014", t_law="linear"):
    """Free-carrier absorption coefficient σ_n n + σ_p p, cm⁻¹ (:func:`fca_cross_sections`); n, p in cm⁻³."""
    sn, sp = fca_cross_sections(wavelength_nm, t, model, t_law)
    return sn * n + sp * p


def fca_sheet_density(z_cm, density):
    """Sheet density (cm⁻²) of a carrier profile, density (cm⁻³) against depth (cm): its trapezoid integral."""
    z, d = np.asarray(z_cm, float), np.asarray(density, float)
    return float(np.sum(0.5 * (d[1:] + d[:-1]) * np.diff(z)))


def fca_path_factor(tau):
    """Mean path factor g of Lambertian light through a layer of optical thickness τ: (2 + x)/(1 + x) with
    x = 0.935 τ^0.67, the form PC3D's optics use (Basore's extension of Green's approximation); 2 for a thin layer."""
    x = 0.935 * max(float(tau), 0.0) ** 0.67
    return (2 + x) / (1 + x)


def _fca_profile_loss(z_cm, a_f, alpha, g):
    """∫ g α_f(z) exp(−g (α z + τ(z))) dz, τ(z) = ∫_0^z α_f, for α_f linear between the rows: five-point Gauss–Legendre
    on pieces of optical thickness at most 0.5."""
    xg, wg = np.polynomial.legendre.leggauss(5)
    total, tau0 = 0.0, 0.0
    for k in range(len(z_cm) - 1):
        z0, dz = z_cm[k], z_cm[k + 1] - z_cm[k]
        f0, slope = a_f[k], (a_f[k + 1] - a_f[k]) / dz
        m = max(1, int(math.ceil(2 * g * (alpha + max(a_f[k], a_f[k + 1])) * dz)))
        h = dz / m
        for j in range(m):
            s = j * h + 0.5 * h * (xg + 1)                      # distance from z0
            af = f0 + slope * s
            tau = tau0 + f0 * s + 0.5 * slope * s ** 2
            total += 0.5 * h * float(np.sum(wg * g * af * np.exp(-g * (alpha * (z0 + s) + tau))))
        tau0 += 0.5 * (a_f[k] + a_f[k + 1]) * dz
    return total, tau0


def fca_region_transmission(region, wavelength_nm, t, model="baker_finch2014", t_law="linear", alpha=0.0):
    """(t_s, t_d): the fraction of specular and of Lambertian light that one crossing of a heavily doped surface region
    leaves, at one wavelength (nm) and temperature (K). ``region``: () (no region: 1, 1), the sheet densities
    (N_e, N_h) in cm⁻², or its depth profile, rows (z in µm from the surface, n, p in cm⁻³).

    Sheet: τ = σ_n N_e + σ_p N_h, t_s = exp(−τ), t_d = exp(−g τ) with g of :func:`fca_path_factor`. Profile: the
    absorbed fraction is ∫ α_f(z) exp(−α z − τ(z)) dz, the free carriers at depth z seeing what the band-to-band
    absorption ``alpha`` (cm⁻¹) and the carriers above have left (Lambertian light: α and α_f times g); with
    ``alpha`` = 0 it is the sheet of the profile."""
    if region is None or len(region) == 0:
        return 1.0, 1.0
    sn, sp = fca_cross_sections(float(wavelength_nm), t, model, t_law)
    if np.ndim(region[0]) == 0:
        tau = float(sn * region[0] + sp * region[1])
        return math.exp(-tau), math.exp(-fca_path_factor(tau) * tau)
    a = np.asarray(region, float)
    z, a_f = a[:, 0] * 1e-4, sn * a[:, 1] + sp * a[:, 2]
    tau = float(np.sum(0.5 * (a_f[1:] + a_f[:-1]) * np.diff(z)))
    g = fca_path_factor(tau)
    return 1.0 - _fca_profile_loss(z, a_f, float(alpha), 1.0)[0], 1.0 - _fca_profile_loss(z, a_f, float(alpha), g)[0]


def fca_region_sheet(region):
    """(N_e, N_h), cm⁻²: the sheet densities of a surface region given as () , (N_e, N_h) or profile rows
    (z in µm, n, p in cm⁻³)."""
    if region is None or len(region) == 0:
        return 0.0, 0.0
    if np.ndim(region[0]) == 0:
        return float(region[0]), float(region[1])
    a = np.asarray(region, float)
    return fca_sheet_density(a[:, 0] * 1e-4, a[:, 1]), fca_sheet_density(a[:, 0] * 1e-4, a[:, 2])


def _no_pr(physics):
    """`physics` without photon recycling: for the equilibrium of a bulk built without its thickness (photon
    recycling changes a rate, not the equilibrium)."""
    import dataclasses
    return physics if physics.photon_recycling == "none" else dataclasses.replace(physics, photon_recycling="none")


def fca_equilibrium(dev):
    """(n_0, p_0), cm⁻³: the equilibrium carrier densities of the device's bulk with its `Physics`."""
    from .simodels import BulkPhysics
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        eq = BulkPhysics(dev.doping, dev.ni, dev.vt, 1.0, 1.0, 0.0, 1.0, 1.0, _no_pr(dev.physics)).eq
    return float(eq.n0), float(eq.p0)


def fca_coupled_solve(sim, voltage, open_circuit=False, tol=1e-9, max_passes=6):
    """One operating point with the bulk's free-carrier absorption following the solved carrier densities
    (`Physics.fca_model` with `fca_bulk`): solve, take the volume mean of the excess density Γ of the solution, compute
    the generation again with it, and repeat until the terminal current (the open-circuit voltage in Voc mode) moves
    by less than ``tol`` of itself. Returns (result, info) with info = dict(dn: the mean excess density of the last
    solve in cm⁻³, dn_used: the density its generation was computed with, passes, converged, g_tot). The mean and not
    the profile: the pass optics take one absorption coefficient for the wafer. The simulation is left as it was."""
    opt = sim.optics
    start = opt.fca_dn
    if sim.dev.user_generation is not None:
        raise ValueError("fca_coupled_solve: the device has a given generation profile, which the optics do not change")
    last, info = None, {}
    try:
        for k in range(max_passes):
            used = opt.fca_dn
            g_tot, gen = opt.solve()
            res = sim.solve(voltage, open_circuit, gen=gen, g_tot=g_tot)
            val = res.voc_contacts if open_circuit else res.j_terminal
            gam = np.asarray(res.gamma, float)
            w = np.ones(gam.shape)
            for ax in range(gam.ndim):
                sl = [slice(None)] * gam.ndim
                for end in (0, -1):
                    sl[ax] = end
                    w[tuple(sl)] *= 0.5
            dn = max(float((w * gam).sum() / w.sum()), 0.0)
            info = dict(dn=dn, dn_used=used, passes=k + 1, g_tot=g_tot,
                        converged=last is not None and abs(val - last) <= tol * abs(val))
            if info["converged"] or not opt.fca_bulk_on:
                info["converged"] = True
                break
            last = val
            opt.fca_dn = dn
    finally:
        opt.fca_dn = start
    return res, info


def device_with_fca(dev, model="baker_finch2014", front_sheet=(0.0, 0.0), rear_sheet=(0.0, 0.0), bulk=True, dn=0.0,
                    t_law="linear"):
    """Copy of a device with parasitic free-carrier absorption in its optics. Each row of the spectrum table gets the
    absorption coefficient α' = α + α_par and a filter multiplied by α/α' (the fraction of the absorbed light that
    generates carriers), with α_par = α_FCA of the bulk (its equilibrium densities plus the excess density ``dn``,
    when ``bulk``) + (τ_front + τ_rear)/H, τ = σ_n N_e + σ_p N_h for the sheet densities (electrons, holes; cm⁻²) of a
    heavily doped surface region. The surface regions are spread over the wafer thickness H: each pass of the light
    crosses each once, so the loss per pass is exact, and the model is accurate where band-to-band absorption is
    weak (αH below about 0.3), which is where free-carrier absorption matters. Apply ``with_temperature`` before
    this function; the device's temperature sets the temperature law."""
    from dataclasses import replace
    from .simodels import BulkPhysics
    from .units import T_OFFSET
    t = dev.temperature_c + T_OFFSET
    sp = np.array(dev.spectrum, dtype=float)
    ok = sp[:, 0] > 0
    sn, sh = fca_cross_sections(sp[ok, 0], t, model, t_law)
    h = dev.height_um * 1e-4
    par = (sn * (front_sheet[0] + rear_sheet[0]) + sh * (front_sheet[1] + rear_sheet[1])) / h
    if bulk:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            b = BulkPhysics(dev.doping, dev.ni, dev.vt, 1.0, 1.0, 0.0, 1.0, 1.0, _no_pr(dev.physics))
        par = par + sn * (b.eq.n0 + dn) + sh * (b.eq.p0 + dn)
    if not np.any(par > 0):
        return dev
    alpha = sp[ok, 2]
    total = alpha + par
    sp[ok, 3] = sp[ok, 3] * np.where(total > 0, alpha / np.where(total > 0, total, 1.0), 1.0)
    sp[ok, 2] = total
    return replace(dev, spectrum=sp)


# ------------------------------------------------------------------ Fermi–Dirac statistics
_GL_X, _GL_W = np.polynomial.legendre.leggauss(48)
_FD_TABLE = None


def _fd_integrals(eta):
    """(F_1/2(η), F_−1/2(η)) by Gauss–Legendre quadrature of (4/√π)∫ t²/(1 + exp(t² − η)) dt and of its derivative
    with respect to η, on panels of t up to where the integrand has vanished."""
    eta = np.atleast_1d(np.asarray(eta, float))
    tmax = np.sqrt(np.maximum(eta, 0.0) + 60.0)
    f = np.zeros(eta.shape)
    fm = np.zeros(eta.shape)
    panels = 24
    for k in range(panels):
        a, b = tmax * k / panels, tmax * (k + 1) / panels
        t = 0.5 * (b - a)[:, None] * _GL_X[None, :] + 0.5 * (a + b)[:, None]
        z = np.clip(t * t - eta[:, None], -700.0, 700.0)
        e = np.exp(z)
        w = 0.5 * (b - a)[:, None] * _GL_W[None, :]
        f += np.sum(w * t * t / (1.0 + e), axis=1)
        fm += np.sum(w * t * t * e / (1.0 + e) ** 2, axis=1)
    c = 4.0 / math.sqrt(math.pi)
    return c * f, c * fm


def fd_half(eta):
    """Fermi–Dirac integral of order 1/2, F_1/2(η) = (2/√π) ∫ √x/(1 + exp(x − η)) dx (→ exp(η) for η → −∞)."""
    out = _fd_integrals(eta)[0]
    return out if np.ndim(eta) else float(out[0])


def fd_mhalf(eta):
    """Fermi–Dirac integral of order −1/2, F_−1/2(η) = dF_1/2/dη."""
    out = _fd_integrals(eta)[1]
    return out if np.ndim(eta) else float(out[0])


def fd_factors(u):
    """(γ, g) at u = n/N_c (or p/N_v): γ = F_1/2(η) exp(−η), the factor on the Boltzmann product pn = n_i² exp(V/V_t),
    and g = F_1/2(η)/F_−1/2(η), the factor on the Einstein relation D = μ V_t, with F_1/2(η) = u. From a table in η
    (−30 to 30), interpolated in ln u by cubic splines; both are 1 below it."""
    global _FD_TABLE
    if _FD_TABLE is None:
        from scipy.interpolate import CubicSpline
        eta = np.linspace(-30.0, 30.0, 6001)
        f, fm = _fd_integrals(eta)
        _FD_TABLE = (np.log(f[0]), np.log(f[-1]), CubicSpline(np.log(f), np.log(f) - eta), CubicSpline(np.log(f), np.log(f / fm)))
    lo, hi, ln_gamma, ln_g = _FD_TABLE
    lnu = np.log(np.maximum(np.asarray(u, float), 1e-300))
    x = np.clip(lnu, lo, hi)
    inside = lnu >= lo
    return np.where(inside, np.exp(ln_gamma(x)), 1.0), np.where(inside, np.exp(ln_g(x)), 1.0)


def equilibrium_nieff(dev):
    """n_i,eff at equilibrium (cm⁻³) of a device with its `Physics` models at its temperature."""
    from .simodels import BulkPhysics
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        b = BulkPhysics(dev.doping, dev.ni, dev.vt, 1.0, 1.0, 0.0, 1.0, 1.0, _no_pr(dev.physics))
    return b.eq.ni

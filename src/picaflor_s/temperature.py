"""Temperature laws for picaflor-s inputs: published fits of the intrinsic density, densities of states, an Auger
coefficient, SRH lifetime laws and the temperature coefficients of the absorption of silicon.

picaflor-s's own copies (it imports nothing from picaflor). Used by :attr:`picaflor_s.device.PC3SDevice.ni_model` and
:meth:`picaflor_s.device.PC3SDevice.with_temperature`. Sources: Bludau, Onton, Heinke, J. Appl. Phys. 45, 1846 (1974);
Green, J. Appl. Phys. 67, 2944 (1990); Sproul and Green, J. Appl. Phys. 70, 846 (1991) and 73, 1214 (1993); Misiakos
and Tsamakis, J. Appl. Phys. 74, 3293 (1993); Trupke et al., J. Appl. Phys. 94, 4930 (2003); Altermatt et al.,
J. Appl. Phys. 82, 4938 (1997); Rein, Lifetime Spectroscopy (Springer 2005); Green, Prog. Photovolt. 30, 164 (2022)
with its corrigendum, 30, 1144. Temperatures in kelvin."""
from __future__ import annotations

import math

import numpy as np

K_B_EV = 8.617333262e-5          #: eV/K
T25 = 298.15                     #: K, the temperature at which picaflor-s's ``ni25`` is given

#: Green 1990, Table IV: E_g = A + B T + C T² (eV): (upper end in K, A, B, C)
GREEN1990_EG = ((170.0, 1.1700, 1.059e-5, -6.05e-7), (300.0, 1.1785, -9.025e-5, -3.05e-7), (1e9, 1.206, -2.73e-4, 0.0))
#: Green 1990, Eq. (14), (15); 200 to 500 K
GREEN1990_DOS = dict(nc300=2.86e19, ec=1.58, nv300=3.10e19, ev=1.85)
#: n_i = a (T/300)^b exp(−c/T), cm⁻³
NI_FITS = {"sproul1991": (9.15e19, 2.0, 6880.0), "misiakos1993": (5.29e19, 2.54, 6726.0)}
#: n_i = a T^b exp(−E_g/2kT), cm⁻³, with the gap above
NI_GAP_FITS = {"sproul1993": (1.640e15, 1.706), "trupke2003": (2.9135e15, 1.6)}
NI_MODELS = ("PC3S",) + tuple(NI_FITS) + tuple(NI_GAP_FITS)
#: Altermatt et al. 1997, Eq. (6): C_p = a + b T + c T², cm⁶/s (70 to 400 K)
ALTERMATT1997_CP = (7.91e-32, -4.13e-35, 3.59e-37)
#: Green 2022, Table 1 with the corrigendum: wavelength (nm), α at 25 °C (cm⁻¹), normalised temperature coefficient of
#: α at 25 °C (1e-4 K⁻¹)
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
GREEN2022_SWITCH = 1030.0        #: nm: exponential law up to here, power law beyond


#: Auger laws for a rate (C_n g_eeh n + C_p g_ehh p)(pn − n_i,eff²). Niewelt et al. 2022 (300 K); Black et al. 2026
#: (117 to 463 K); Altermatt et al. 1997 (70 to 400 K); Sentaurus Device (Eq. 417 to 419, Table 78)
AUGER_MODELS = ("constant", "niewelt2022", "black2026", "altermatt1997", "sentaurus")
NIEWELT2022 = dict(cn=3.41e-31, cp=1.17e-31, gn=4.38, gp=4.88, nref=4e17)
BLACK2026 = dict(c_dir=1.02e-31, ea=2.8e-3, c_eeh=9.71e-32, hw_eeh=21.2e-3, c_ehh=4.51e-32, hw_ehh=21.0e-3,
                 g_eeh=1.629, g_ehh=1.815, a=880.9, t_ref=17.51, alpha=0.6434, nref=4e17, beta=4.0)
ALTERMATT1997 = dict(cn=2.8e-31, gn=(235548.0, -1.5013), gp=(564812.0, -1.6546), n0=5e16, en=0.34, ep=0.29)
SENTAURUS_AUGER = dict(n=(6.7e-32, 2.45e-31, -2.2e-32, 3.46667, 1e18), p=(7.2e-32, 4.5e-33, 2.63e-32, 8.25688, 1e18))
#: Altermatt, Schenk, Heiser 2006 (part II, Table I) and Steinkemper 2016 (Al): E_dop,0 (eV), N_ref, c, N_b, d, g
ALTERMATT2006 = {"P": (45.5e-3, 3e18, 2.0, 6e18, 2.3, 0.5), "As": (53.7e-3, 4e18, 1.5, 1.4e19, 3.0, 0.5),
                 "B": (44.39e-3, 1.7e18, 1.4, 6e18, 2.4, 0.25), "Al": (69.0e-3, 7.1e18, 2.1, 5.0e18, 2.9, 0.25)}
DONORS, ACCEPTORS = ("P", "As"), ("B", "Al")


def auger_coefficients(model, n, p, t):
    """(C_n g_eeh, C_p g_ehh), cm⁶/s, of the Auger law `model` at the carrier densities n, p (cm⁻³) and temperature T
    (K), for the rate (C_n g_eeh n + C_p g_ehh p)(pn − n_i,eff²). Analytic in n and p (the solver differentiates it by
    complex steps)."""
    t = float(t)
    if model == "niewelt2022":
        m = NIEWELT2022
        x = ((n + p) / m["nref"]) ** 2
        return m["cn"] * (1 + (m["gn"] - 1) / (1 + x)), m["cp"] * (1 + (m["gp"] - 1) / (1 + x))
    if model == "black2026":
        m = BLACK2026
        kt = K_B_EV * t
        cn = m["c_dir"] * math.exp(-m["ea"] / kt) + m["c_eeh"] * (1 + 2 / (math.exp(m["hw_eeh"] / kt) - 1))
        cp = m["c_ehh"] * (1 + 2 / (math.exp(m["hw_ehh"] / kt) - 1))
        boost = 1 + m["a"] * math.exp(-(t / m["t_ref"]) ** m["alpha"])
        x = ((n + p) / (m["nref"] * (t / 300.0) ** m["beta"])) ** 2
        return cn * (1 + (m["g_eeh"] * boost - 1) / (1 + x)), cp * (1 + (m["g_ehh"] * boost - 1) / (1 + x))
    if model == "altermatt1997":
        m = ALTERMATT1997
        gn = 1 + (m["gn"][0] * t ** m["gn"][1] - 1) * (1 - np.tanh((n / m["n0"]) ** m["en"]))
        gp = 1 + (m["gp"][0] * t ** m["gp"][1] - 1) * (1 - np.tanh((p / m["n0"]) ** m["ep"]))
        return m["cn"] * gn, cp_altermatt1997(t) * gp
    if model == "sentaurus":
        tn = t / 300.0
        an, bn, cn_, hn, n0 = SENTAURUS_AUGER["n"]
        ap, bp, cp_, hp, p0 = SENTAURUS_AUGER["p"]
        return ((an + bn * tn + cn_ * tn * tn) * (1 + hn * np.exp(-n / n0)),
                (ap + bp * tn + cp_ * tn * tn) * (1 + hp * np.exp(-p / p0)))
    raise ValueError(f"auger_model: one of {AUGER_MODELS}, not {model!r}")


def altermatt2006_terms(n_dop, dopant, t):
    """(b, E_dop/kT, 1/g) of the dopant-band model of Altermatt, Schenk, Heiser 2006 at the dopant density (cm⁻³)."""
    if dopant not in ALTERMATT2006:
        raise ValueError(f"dopant: one of {sorted(ALTERMATT2006)}, not {dopant!r}")
    e0, nref, c, nb, d, g = ALTERMATT2006[dopant]
    n_dop = np.asarray(n_dop, float)
    safe = np.where(n_dop > 0, n_dop, 1.0)
    return 1.0 / (1.0 + (safe / nb) ** d), e0 / (1.0 + (safe / nref) ** c) / (K_B_EV * float(t)), 1.0 / g


def ionised_fraction_altermatt(n_dop, eta, t, dopant):
    """Ionised fraction 1 − b (1 − 1/(1 + exp(η + E_dop/kT)/g)): η the reduced Fermi energy of the majority band
    ((E_F − E_c)/kT for donors, (E_v − E_F)/kT for acceptors)."""
    b, e_kt, ginv = altermatt2006_terms(n_dop, dopant, t)
    return 1.0 - b * (1.0 - 1.0 / (1.0 + ginv * np.exp(np.minimum(eta + e_kt, 600.0))))


def eg_green1990(t):
    """E_g(T), eV (Green 1990, Table IV; 0 to 415 K)."""
    t = float(t)
    for hi, a, b, c in GREEN1990_EG:
        if t <= hi:
            return a + b * t + c * t * t
    raise ValueError(t)


def ni_fit(t, model):
    """n_i(T), cm⁻³, of the published fit named."""
    t = float(t)
    if model in NI_FITS:
        a, b, c = NI_FITS[model]
        return a * (t / 300.0) ** b * math.exp(-c / t)
    a, b = NI_GAP_FITS[model]
    return a * t ** b * math.exp(-eg_green1990(t) / (2 * K_B_EV * t))


def ni_pinned(t, model, ni25):
    """n_i(T) of a fit, pinned to `ni25` at 25 °C by a rigid offset of the band gap:
    fit(T) [ni25/fit(298.15 K)]^(298.15/T)."""
    return ni_fit(t, model) * (ni25 / ni_fit(T25, model)) ** (T25 / float(t))


def dos(t, model):
    """(N_c, N_v), cm⁻³: "green1990" (Green 1990, Eq. 14, 15) or "t32" (the values of Green at 300 K with T^1.5)."""
    tn = float(t) / 300.0
    g = GREEN1990_DOS
    if model == "green1990":
        return g["nc300"] * tn ** g["ec"], g["nv300"] * tn ** g["ev"]
    if model == "t32":
        return g["nc300"] * tn ** 1.5, g["nv300"] * tn ** 1.5
    raise ValueError(f"densities of states: 'green1990' or 't32', not {model!r}")


def cp_altermatt1997(t):
    """Auger coefficient C_p(T), cm⁶/s (Altermatt et al. 1997, Eq. 6)."""
    a, b, c = ALTERMATT1997_CP
    return a + b * float(t) + c * float(t) ** 2


def srh_tau_factor(t, law, coeff):
    """τ(T)/τ(300 K): "power" (T/300)^coeff; "exp" exp(coeff (T/300 − 1)); "multiphonon"
    (T/300)^−0.5 exp[(coeff/k)(1/T − 1/300)], coeff the capture barrier in eV."""
    tn = float(t) / 300.0
    if law == "power":
        return tn ** coeff
    if law == "exp":
        return math.exp(coeff * (tn - 1.0))
    if law == "multiphonon":
        return tn ** -0.5 * math.exp(coeff / K_B_EV * (1.0 / float(t) - 1.0 / 300.0))
    raise ValueError(f"SRH lifetime law: 'power', 'exp' or 'multiphonon', not {law!r}")


def alpha_factor_green2022(wavelength_nm, t):
    """Factor on the absorption coefficient of silicon at 25 °C for the temperature T: exp[c (T − 298.15)] up to
    1030 nm, (T/298.15)^(298.15 c) beyond; c(λ) of Green 2022, interpolated linearly, held at its end values outside
    250 to 1450 nm."""
    a = np.array(GREEN2022, float)
    w = np.asarray(wavelength_nm, float)
    c = np.interp(w, a[:, 0], a[:, 2] * 1e-4)
    t = float(t)
    return np.where(w <= GREEN2022_SWITCH, np.exp(c * (t - T25)), (t / T25) ** (c * T25))


# ------------------------------------------------------------------ free-carrier absorption (own copies; rule of independence)
#: Baker-Finch et al., J. Appl. Phys. 116, 063106 (2014), Eq. (9), (10): α = c N λ^e, λ in cm (1 to 1.5 µm, 300 K)
BAKER_FINCH2014 = dict(cn=1.68e-6, en=2.88, cp=1.82e-9, ep=2.18)
#: Sturm and Reaves (1992): σ = c T λ², λ in µm, T in K, cm²
STURM_REAVES1992 = dict(cn=1.01e-20, cp=0.51e-20)
FCA_MODELS = ("none", "baker_finch2014", "sturm_reaves1992")


def fca_cross_sections(wavelength_nm, t, model, t_law="linear"):
    """(σ_n, σ_p), cm²: free-carrier absorption per electron and per hole at the wavelength (nm) and temperature (K).
    "baker_finch2014": 1.68e-6 λ^2.88 and 1.82e-9 λ^2.18 (λ in cm; heavily doped silicon at 300 K), times T/300 with
    ``t_law = "linear"`` (an assumption: the law measured by Svantesson and Nilsson 1979 applied to it) or as it is
    with ``"none"``. "sturm_reaves1992": (1.01e-20, 0.51e-20) T λ² (λ in µm)."""
    w = np.asarray(wavelength_nm, float)
    t = float(t)
    if model == "baker_finch2014":
        if t_law not in ("linear", "none"):
            raise ValueError(f"fca_t_law: 'linear' or 'none', not {t_law!r}")
        f = t / 300.0 if t_law == "linear" else 1.0
        lam_cm = w * 1e-7
        return (f * BAKER_FINCH2014["cn"] * lam_cm ** BAKER_FINCH2014["en"],
                f * BAKER_FINCH2014["cp"] * lam_cm ** BAKER_FINCH2014["ep"])
    if model == "sturm_reaves1992":
        lam_um2 = (w * 1e-3) ** 2
        return STURM_REAVES1992["cn"] * t * lam_um2, STURM_REAVES1992["cp"] * t * lam_um2
    raise ValueError(f"fca_model: one of {FCA_MODELS}, not {model!r}")

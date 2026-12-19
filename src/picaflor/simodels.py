"""Radiative recombination and modern silicon models, and the bulk-physics object the solvers use
when any of them is switched on (`picaflor.physics.Physics`).

Models:

- radiative recombination R_rad = B_low·B_rel(n, p, T)·(np − n_i,eff²): B_low 4.73e-15 cm³/s at 300 K (Trupke 2003, as
  quoted by Richter 2012) or the cubic log-log fit to Trupke's Table I; B_rel from Altermatt et al. (NUSOD 2005) with the
  2011 correction;
- Niewelt 2022 intrinsic Auger, Eqs. (8)–(10): (np − n_i,eff²)(C_eeh g_eeh n + C_ehh g_ehh p),
  g = 1 + (g_max − 1)/(1 + ((n + p)/N_ref)^α);
- Klaassen 1992 unified mobility (doping, carrier-carrier and minority-impurity scattering, clustering), with the two
  changes Sentaurus and PV Lighthouse use (r5 = −0.8552; P_CW from N_sc), Part I Eq. (9) as printed (third term
  ((m/m₀)(300/T))^s7, corrected 5 Oct 2026) and Part II §2.3 (G(P) held at its minimum for P below the minimum);
- Schenk 1998 band-gap narrowing (rigid + ionic quasi-particle shifts, injection-dependent);
- n_i,0(T): Couderc 2014 (A T^1.712 exp(−E_g/2kT), E_g(T) from Pässler 2002).

Units: cm, s, eV, K. kT in the BGN and n_i,eff exponents is PC3D's V_t (so that a device's thermal voltage is used
consistently); n_i,0(T) and E_g(T) use the CODATA Boltzmann constant, as the fits were made with it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import materials as mat
from . import srh
from . import tmodels as tm
from .units import VT300

K_B_EV = 8.617333262e-5          #: CODATA 2018, eV/K

# ------------------------------------------------------------------ parameter sets
TRUPKE2003_B300 = 4.73e-15       #: cm³/s, Trupke 2003 at 300 K (Richter 2012, ref. 30)
TRUPKE2003_FIT = dict(a=-2.28765176, b=17.94655444, c=-47.53455728, d=28.07323491)   #: lg B = a lgT³ + b lgT² + c lgT + d
ALTERMATT2005 = dict(bmax=1.0, rmax=0.2, rmin=0.0, r1=320.0, r2=2.5, smax=1.5e18, smin=1e7, s1=550.0, s2=3.0,
                     wmax=4e18, wmin=1e9, w1=365.0, w2=3.54, b2=0.54, b4=1.25)
NIEWELT2022 = dict(ceeh=3.41e-31, cehh=1.17e-31, geeh_max=4.38, gehh_max=4.88, n_ref=4e17, alpha=2.0)
COUDERC2014 = dict(A=1.541e15, power=1.712)
PASSLER2002 = dict(E0=1.17, alpha=3.23e-4, theta=446.0, delta=0.51)
KLAASSEN1992 = dict(umax_e=1414.0, umin_e=68.5, theta_e=2.285, umax_h=470.5, umin_h=44.9, theta_h=2.247,
                    nref_e=9.2e16, nref_h=2.23e17, alpha_e=0.711, alpha_h=0.719, c_e=0.21, c_h=0.5,
                    nref2_e=4e20, nref2_h=7.2e20, mr_e=1.0, mr_h=1.258, fcw=2.459, fbh=3.828,
                    r1=0.7643, r2=2.2999, r3=6.5502, r4=2.367, r5=-0.8552, r6=0.6478,
                    s1=0.89233, s2=0.41372, s3=0.19778, s4=0.28227, s5=0.005978, s6=1.80618, s7=0.72169)
SCHENK1998 = dict(aex=3.719e-7, ryex=0.01655, alpha_e=0.5187, alpha_h=0.4813, b_e=8.0, b_h=1.0, c_e=1.3346,
                  c_h=1.2365, d_e=0.893, d_h=1.153, g_e=12.0, g_h=4.0, h_e=3.91, h_h=4.2, j_e=2.8585, j_h=2.9307,
                  k_e=0.012, k_h=0.19, p_e=7.0 / 30.0, p_h=7.0 / 30.0, q_e=0.75, q_h=0.25)


# ------------------------------------------------------------------ n_i,0(T)
def eg_passler(t):
    """Intrinsic band gap E_g(T), eV (Pässler 2002, parameters as used by Couderc 2014)."""
    p = PASSLER2002
    t = np.asarray(t, float)
    gamma = (1 - 3 * p["delta"] ** 2) / (np.exp(p["theta"] / t) - 1)
    xi = 2 * t / p["theta"]
    s = (1 + np.pi ** 2 * xi ** 2 / (3 * (1 + p["delta"] ** 2)) + (3 * p["delta"] ** 2 - 1) / 4 * xi ** 3
         + 8 / 3 * xi ** 4 + xi ** 6)
    return p["E0"] - p["alpha"] * p["theta"] * (gamma + 3 * p["delta"] ** 2 / 2 * (s ** (1 / 6) - 1))


def ni_couderc(t):
    """n_i,0(T), cm⁻³ (Couderc 2014)."""
    t = np.asarray(t, float)
    return COUDERC2014["A"] * t ** COUDERC2014["power"] * np.exp(-eg_passler(t) / (2 * K_B_EV * t))


# ------------------------------------------------------------------ radiative
def b_low(t, model="trupke2003_300K"):
    if model == "trupke2003_300K":
        return TRUPKE2003_B300 + 0 * np.asarray(t, float)
    if model == "trupke2003_fit":
        lt = np.log10(np.asarray(t, float))
        f = TRUPKE2003_FIT
        return 10 ** (f["a"] * lt ** 3 + f["b"] * lt ** 2 + f["c"] * lt + f["d"])
    if model == "nguyen2014":
        return tm.b_low_nguyen2014(t)
    raise ValueError(model)


def b_rel(n, p, t):
    """Relative radiative coefficient B_rel(n, p, T) (Altermatt 2005)."""
    a = ALTERMATT2005
    t = np.asarray(t, float)
    bmin = a["rmax"] + (a["rmin"] - a["rmax"]) / (1 + (t / a["r1"]) ** a["r2"])
    b1 = 2 * (a["smax"] + (a["smin"] - a["smax"]) / (1 + (t / a["s1"]) ** a["s2"]))
    b3 = 2 * (a["wmax"] + (a["wmin"] - a["wmax"]) / (1 + (t / a["w1"]) ** a["w2"]))
    s = np.asarray(n, float) + np.asarray(p, float)
    return bmin + (a["bmax"] - bmin) / (1 + (s / b1) ** a["b2"] + (s / b3) ** a["b4"])


# ------------------------------------------------------------------ Auger
def auger_niewelt(n, p, nie2, params=None):
    """Niewelt 2022 Auger rate, cm⁻³ s⁻¹ (Eqs. 8, 10)."""
    c = NIEWELT2022 if params is None else {**NIEWELT2022, **params}
    n = np.asarray(n, float)
    p = np.asarray(p, float)
    x = 1 / (1 + ((n + p) / c["n_ref"]) ** c["alpha"])
    geeh = 1 + (c["geeh_max"] - 1) * x
    gehh = 1 + (c["gehh_max"] - 1) * x
    return (n * p - nie2) * (c["ceeh"] * geeh * n + c["cehh"] * gehh * p)


# ------------------------------------------------------------------ Klaassen mobility
def _klaassen_g(P, t, mr):
    """Klaassen Part I Eq. (9): G(P) = 1 − s1/[s2 + ((m₀/m)(T/300))^s4 P]^s3 + s5/[((m/m₀)(300/T))^s7 P]^s6."""
    k = KLAASSEN1992
    return (1 - k["s1"] / (k["s2"] + (t / 300 / mr) ** k["s4"] * P) ** k["s3"]
            + k["s5"] / ((mr * 300 / t) ** k["s7"] * P) ** k["s6"])


_PMIN_CACHE = {}


def _klaassen_pmin(t, mr):
    """P at the minimum of G(P) (Klaassen Part II §2.3: G is taken equal to its minimum value for smaller P).
    Found from dG/dP = 0 by bisection in log P (60 halvings of [1e-4, 1e2]: relative precision ~1e-17)."""
    k = KLAASSEN1992
    t_arr = np.asarray(t, float)
    if t_arr.ndim == 0 and (float(t_arr), mr) in _PMIN_CACHE:
        return _PMIN_CACHE[(float(t_arr), mr)]
    a = (t_arr / 300 / mr) ** k["s4"]
    b = (mr * 300 / t_arr) ** k["s7"]

    def dgdp(P):
        return (k["s1"] * k["s3"] * a * (k["s2"] + a * P) ** (-k["s3"] - 1)
                - k["s5"] * k["s6"] * b ** (-k["s6"]) * P ** (-k["s6"] - 1))
    lo = np.full(t_arr.shape, -4.0)
    hi = np.full(t_arr.shape, 2.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        neg = dgdp(10.0 ** mid) < 0
        lo = np.where(neg, mid, lo)
        hi = np.where(neg, hi, mid)
    pmin = 10.0 ** (0.5 * (lo + hi))
    if t_arr.ndim == 0:
        pmin = float(pmin)
        _PMIN_CACHE[(float(t_arr), mr)] = pmin
    return pmin


def klaassen_mobility(na, nd, n, p, t, params=None):
    """(μ_e, μ_h), cm²/Vs, from ionised acceptor/donor densities and carrier densities (cm⁻³) at T (K). `params`
    replaces entries of the parameter set (the arsenic set of :data:`picaflor.tmodels.KLAASSEN_ARSENIC`)."""
    k = KLAASSEN1992 if params is None else {**KLAASSEN1992, **params}
    na = np.asarray(na, float)
    nd = np.asarray(nd, float)
    n = np.asarray(n, float)
    p = np.asarray(p, float)
    t = np.asarray(t, float)

    def z(c, nn):
        with np.errstate(divide="ignore"):
            zz = 1 + 1 / (k["c_" + c] + (k["nref2_" + c] / nn) ** 2)
        return np.where(nn == 0, 1.0, zz)

    nd_z = nd * z("e", nd)
    na_z = na * z("h", na)
    out = {}
    for c, other_density, opp in (("e", p, "h"), ("h", n, "e")):
        nsc = nd_z + na_z + other_density
        pcw = 3.97e13 * (1 / nsc * (t / 300) ** 3) ** (2 / 3)
        pbh = 1.36e20 / (n + p) * (k["mr_" + c] * (t / 300) ** 2)
        P = 1 / (k["fcw"] / pcw + k["fbh"] / pbh)
        G = _klaassen_g(np.maximum(P, _klaassen_pmin(t, k["mr_" + c])), t, k["mr_" + c])
        ratio = k["mr_" + c] / k["mr_" + opp]
        F = (k["r1"] * P ** k["r6"] + k["r2"] + k["r3"] * ratio) / (P ** k["r6"] + k["r4"] + k["r5"] * ratio)
        if c == "e":
            nsceff = nd_z + G * na_z + other_density / F
        else:
            nsceff = na_z + G * nd_z + other_density / F
        umax, umin, al = k["umax_" + c], k["umin_" + c], k["alpha_" + c]
        u_n = umax ** 2 / (umax - umin) * (t / 300) ** (3 * al - 1.5)
        u_c = umin * umax / (umax - umin) * (300 / t) ** 0.5
        u_dcs = u_n * nsc / nsceff * (k["nref_" + c] / nsc) ** al + u_c * (n + p) / nsceff
        u_l = umax * (300 / t) ** k["theta_" + c]
        out[c] = 1 / (1 / u_dcs + 1 / u_l)
    return out["e"], out["h"]


# ------------------------------------------------------------------ Schenk BGN
def schenk_bgn(na, nd, n, p, kt):
    """Band-gap narrowing ΔE_g (eV, positive = narrower) from ionised dopant and free-carrier densities (cm⁻³);
    kt = kT in eV (Schenk 1998)."""
    s = SCHENK1998
    a3 = s["aex"] ** 3
    ne, nh = a3 * np.asarray(n, float), a3 * np.asarray(p, float)
    nion = a3 * (np.asarray(na, float) + np.asarray(nd, float))
    nsum = ne + nh
    npp = s["alpha_e"] * ne + s["alpha_h"] * nh
    tt = np.asarray(kt, float) / s["ryex"]
    pi = math.pi

    def rigid(nc, c):
        d = -((4 * pi) ** 3 * nsum ** 2 * ((48 * nc / pi / s["g_" + c]) ** (1 / 3)
                                          + s["c_" + c] * np.log(1 + s["d_" + c] * npp ** s["p_" + c]))
              + (8 * pi * s["alpha_" + c] / s["g_" + c]) * nc * tt ** 2 + np.sqrt(8 * pi * nsum) * tt ** 2.5) / \
            ((4 * pi) ** 3 * nsum ** 2 + tt ** 3 + s["b_" + c] * np.sqrt(nsum) * tt ** 2 + 40 * nsum ** 1.5 * tt)
        return -s["ryex"] * d

    def ionic(c):
        u = nsum ** 2 / tt ** 3
        d = -nion * (1 + u) / (np.sqrt(tt * nsum / 2 / pi) * (1 + s["h_" + c] * np.log(1 + np.sqrt(nsum) / tt))
                               + s["j_" + c] * u * npp ** 0.75 * (1 + s["k_" + c] * npp ** s["q_" + c]))
        return -s["ryex"] * d

    return rigid(ne, "e") + ionic("e") + rigid(nh, "h") + ionic("h")


# ------------------------------------------------------------------ bulk physics used by the solvers
@dataclass
class BulkPhysics:
    """The inputs of the solvers from the modern silicon models. Built from a device's inputs and its `Physics`."""
    doping: float
    ni_input: float
    vt: float
    tau_n: float
    tau_p: float
    ca: float
    dn: float                       #: PC3D's (reference) diffusivities
    dp: float
    physics: object
    height: float = 0.0             #: wafer thickness, cm (photon recycling only)

    def __post_init__(self):
        ph = self.physics
        self.t = self.vt / VT300 * 300.0
        self.na = self.doping if self.doping >= 0 else 0.0
        self.nd = -self.doping if self.doping < 0 else 0.0
        self.na_chem, self.nd_chem = self.na, self.nd       # chemical densities; na, nd are the ionised ones
        self.doping_ion = self.doping
        self._bgn_deg0 = ph.bgn if ph.bgn in tm.SENTAURUS_DEG0 else None
        if ph.ni_model == "couderc2014":
            self.ni0 = float(ni_couderc(self.t))
        elif ph.ni_model == "dos":
            self.ni0 = float(tm.ni_dos(self.t, ph.eg_model, ph.dos_model, self._bgn_deg0))
        elif ph.ni_model in tm.NI_FITS or ph.ni_model in tm.NI_GAP_FITS:
            self.ni0 = float(tm.ni_fit(self.t, ph.ni_model))
        else:
            self.ni0 = self.ni_input
        if ph.ni_300 > 0:
            at300 = (float(ni_couderc(tm.T0)) if ph.ni_model == "couderc2014"
                     else float(tm.ni_dos(tm.T0, ph.eg_model, ph.dos_model, self._bgn_deg0)) if ph.ni_model == "dos"
                     else float(tm.ni_fit(tm.T0, ph.ni_model)))
            self.ni0 = float(tm.ni_pinned(self.ni0, at300, ph.ni_300, self.t))
        self.fermi_dirac = getattr(ph, "statistics", "boltzmann") == "fermi_dirac"
        if self.fermi_dirac:
            if ph.dos_model == "none":
                raise ValueError('Physics.statistics = "fermi_dirac" needs Physics.dos_model (N_c, N_v)')
            self._nc, self._nv = (float(x) for x in tm.dos(self.t, ph.dos_model))
        self.bgn_on = ph.bgn != "none" or self.fermi_dirac
        self.skin_ref2 = float(ph.skin_nieff) ** 2 if getattr(ph, "skin_nieff", 0.0) > 0 else None
        self.variable_d = ph.mobility != "pc3d" or self.fermi_dirac
        f_tau = tm.srh_tau_factor(self.t, ph.srh_tau_law, ph.srh_tau_coeff)
        self._tau_n, self._tau_p = self.tau_n * f_tau, self.tau_p * f_tau
        self._range_checks()
        self.eq = self._equilibrium()
        if ph.ionisation != "complete":                     # ionised dopant density at equilibrium, self-consistent
            table = tm.ALTERMATT2006 if ph.ionisation == "altermatt2006" else tm.IONISATION
            if ph.dopant not in table:
                raise ValueError(f"Physics.ionisation = {ph.ionisation!r} has parameters for the dopants "
                                 f"{sorted(table)} only, not for {ph.dopant!r}")
            if (table[ph.dopant][-1] == "donor") != (self.nd_chem > 0):
                raise ValueError(f"Physics.dopant = {ph.dopant!r} does not match the type of the bulk doping")
            band = tm.dos(self.t, ph.dos_model)[0 if self.nd_chem > 0 else 1]
            for _ in range(200):
                ion = tm.ionised_density(self.na_chem + self.nd_chem, ph.dopant, self.eq.ni, float(band), self.t,
                                         ph.ionisation)
                new = math.copysign(ion, self.doping) if self.doping != 0 else 0.0
                done = abs(new - self.doping_ion) <= 1e-14 * abs(self.doping)
                self.doping_ion = new
                self.na, self.nd = (ion, 0.0) if self.doping >= 0 else (0.0, ion)
                self.eq = self._equilibrium()
                if done:
                    break
        self.nie0_sq = self.eq.ni ** 2
        self._pr_table = None                               # Fell 2021: f against Δn, tabulated once (tmodels)
        if getattr(ph, "photon_recycling", "none").startswith("fell2021") and ph.radiative != "off":
            fca = ph.fca_model if getattr(ph, "fca_model", "none") != "none" else "baker_finch2014"
            self._pr_table = tm.fell2021_table(self.height, self.t, float(self.eq.n0), float(self.eq.p0),
                                               ph.photon_recycling.split("_")[1], fca, ph.fca_t_law)
        if self.variable_d:
            self.dn0, self.dp0 = (float(x) for x in self.diffusivities(np.array(0.0)))
        else:
            self.dn0, self.dp0 = self.dn, self.dp
        # Gate F1: the defect levels (E_t - E_i, tau_n0, tau_p0) of Physics.srh_levels and Physics.bo_defect
        levels = [tuple(float(x) for x in row) for row in getattr(ph, "srh_levels", ())]
        if getattr(ph, "bo_defect", ()):
            if self.na <= 0:
                raise ValueError("Physics.bo_defect needs a p-type (boron-doped) bulk")
            lv = srh.bo_level(self.na_chem, *ph.bo_defect, float(tm.band_gap(self.t, ph.eg_model, self._bgn_deg0)))
            if lv is not None:
                levels.append(lv)
        self.srh_levels = tuple((et, tn0 * f_tau, tp0 * f_tau) for et, tn0, tp0 in levels)
        for name, n_t in getattr(ph, "srh_defects", ()):        # the defect library: each level with its own law
            self.srh_levels += (tm.defect_level(name, float(n_t), self.t, ph.eg_model, ph.dos_model, self._bgn_deg0),)

    def _range_checks(self):
        """One :class:`picaflor.robust.ModelRangeWarning` per model used outside the temperature range of its source."""
        ph = self.physics
        tm.check_range(ph.intrinsic, self.t, "Auger")
        if ph.radiative != "off":
            tm.check_range(ph.b_low, self.t, "radiative coefficient")
        tm.check_range(ph.bgn, self.t, "band-gap narrowing")
        tm.check_range(ph.mobility, self.t, "mobility")
        tm.check_range(ph.ni_model, self.t, "intrinsic density")
        if getattr(ph, "photon_recycling", "none") != "none" and ph.radiative != "off":
            if ph.photon_recycling.startswith("fell2021"):
                tm.check_range("fell2021", self.t, "photon recycling")
                if not self.height > 0:
                    raise ValueError("photon recycling (fell2021): the wafer thickness must be > 0 cm")
            else:
                tm.f_photon_recycling(ph.photon_recycling, self.height)      # refuses a thickness outside the fit
        uses_gap = ph.ni_model == "dos" or ph.bo_defect or ph.optics_tlaw == "eg_shift"
        if ph.eg_model == "green1990" and uses_gap:
            tm.check_range("green1990_eg", self.t, "band gap")
        if ph.dos_model == "green1990":
            tm.check_range("green1990", self.t, "densities of states")

    # ---------------------------------------------------------- n_i,eff
    def _bgn(self, n, p):
        """Band-gap narrowing (V) plus, with Fermi–Dirac statistics, the equivalent term V_t ln(γ_n γ_p) ≤ 0, so that
        pn = n_i,0² exp(this/V_t) exp(V/V_t)."""
        if not self.bgn_on:
            return 0.0 * np.asarray(n, float)
        if not self.fermi_dirac:
            return self._bgn_models(n, p)
        gn, gp = tm.fd_factors(np.asarray(n, float) / self._nc)[0], tm.fd_factors(np.asarray(p, float) / self._nv)[0]
        return self._bgn_models(n, p) + self.vt * np.log(gn * gp)

    def _bgn_models(self, n, p):
        if self.physics.bgn == "none":
            return 0.0 * np.asarray(n, float)
        if self.physics.bgn != "schenk1998":            # doping-only models: the chemical dopant density
            return self.physics.bgn_scale * float(tm.bgn_doping(
                self.na_chem + self.nd_chem, self.physics.bgn, "n" if self.nd_chem > 0 else "p")) + 0.0 * np.asarray(n, float)
        return self.physics.bgn_scale * schenk_bgn(self.na, self.nd, n, p, self.vt)

    def _equilibrium(self):
        if not self.bgn_on:
            return mat.equilibrium(self.doping_ion, self.ni0, self.vt)
        nie = self.ni0
        for _ in range(100):
            e = mat.equilibrium(self.doping_ion, nie, self.vt)
            new = self.ni0 * math.exp(float(self._bgn(e.n0, e.p0)) / (2 * self.vt))
            if abs(new / nie - 1) < 1e-15:
                nie = new
                break
            nie = new
        return mat.equilibrium(self.doping_ion, nie, self.vt)

    def nie2(self, gamma):
        """n_i,eff² at excess density Γ (injection-dependent with BGN; n_i,0² otherwise)."""
        if not self.bgn_on:
            return self.eq.ni ** 2 + 0 * np.asarray(gamma, float)
        n, p = self.eq.n0 + gamma, self.eq.p0 + gamma
        return self.ni0 ** 2 * np.exp(self._bgn(n, p) / self.vt)

    # ---------------------------------------------------------- recombination
    def recombination(self, gamma, below=False):
        """Bulk SRH (mid-gap, n1 = p1 = n_i,eff) + Auger (PC3D or Niewelt) + radiative; 0 where Γ <= 0.

        ``below`` (reverse bias, :func:`picaflor.reverse.bulk_rate`): the same laws at every Γ, so that below
        equilibrium (p n < n_i,eff²) the rate is a thermal generation. The densities are kept above 1e-30 of their
        equilibrium values (the bulk series can pass −n_min,0 within its ripple; p n is then far below n_i,eff² and
        the rate saturated either way), and a lifetime table gives Γ/τ with τ at its lowest injection."""
        ph = self.physics
        gamma = np.asarray(gamma, float)
        e = self.eq
        n, p = e.n0 + gamma, e.p0 + gamma
        if below:
            n, p = np.maximum(n, 1e-30 * e.n0), np.maximum(p, 1e-30 * e.p0)
            gamma_n = gamma                       # Γ itself where a law takes it (the tables, the Δn terms)
            gamma = np.maximum(gamma, -(min(e.n0, e.p0) * (1 - 1e-12)))   # n_i,eff² and the Δn laws: densities > 0
        nie2 = self.nie2(gamma)
        if getattr(ph, "bulk_tau_table", ()) and ph.bulk_tau_kind == "total":     # Gate F1: a measured total lifetime
            return srh.table_rate(ph.bulk_tau_table, gamma_n if below else gamma, below=below)
        nie = np.sqrt(nie2)
        if getattr(ph, "srh_device", True):
            r = (p * n - nie2) / ((p + nie) * self._tau_n + (n + nie) * self._tau_p)
        else:
            r = None
        for et, tn0, tp0 in self.srh_levels:          # Gate F1: defect levels and the B-O defect, summed with SRH
            term = srh.srh_rate(n, p, nie2, et, tn0, tp0, self.vt)
            r = term if r is None else r + term
        if r is None:
            r = 0.0 * gamma
        if ph.intrinsic == "pc3d":
            r = r + self.ca * ((p ** 2 * n + n ** 2 * p) - (e.p0 ** 2 * e.n0 + e.n0 ** 2 * e.p0))
        elif ph.intrinsic == "niewelt2022":
            r = r + auger_niewelt(n, p, nie2, dict(ph.niewelt_params) if ph.niewelt_params else None)
        elif ph.intrinsic == "black2026":
            r = r + tm.auger_black2026(n, p, nie2, self.t)
        elif ph.intrinsic == "sentaurus":
            r = r + tm.auger_sentaurus(n, p, nie2, self.t)
        elif ph.intrinsic == "richter2012":
            r = r + tm.auger_richter2012(n, p, nie2, self.eq.n0, self.eq.p0, gamma)
        elif ph.intrinsic == "kerr2002":
            r = r + tm.auger_kerr2002(n, p, nie2, self.eq.n0, self.eq.p0, gamma)
        elif ph.intrinsic == "altermatt1997":
            r = r + tm.auger_altermatt1997(n, p, nie2, self.t)
        pr = 1.0
        if getattr(ph, "photon_recycling", "none") != "none" and ph.radiative != "off":
            pr = 1.0 - (tm.fell2021_interp(self._pr_table, gamma) if self._pr_table is not None
                        else tm.f_photon_recycling(ph.photon_recycling, self.height, gamma))
        if ph.radiative == "altermatt2005":
            r = r + pr * ph.b_scale * b_low(self.t, ph.b_low) * b_rel(n, p, self.t) * (n * p - nie2)
        elif ph.radiative == "blow_constant":
            r = r + pr * ph.b_scale * b_low(self.t, ph.b_low) * (n * p - nie2)
        if getattr(ph, "bulk_tau_table", ()):           # Gate F1, "extrinsic": the table's rate added
            r = r + srh.table_rate(ph.bulk_tau_table, gamma_n if below else gamma, below=below)
        if below:
            return r
        return np.where(gamma > 0, r, 0.0)

    # ---------------------------------------------------------- mobility
    def diffusivities(self, gamma):
        """(D_n, D_p) at excess density Γ, cm²/s; with Fermi–Dirac statistics times F_1/2(η)/F_−1/2(η) of each band
        (the generalised Einstein relation)."""
        dn, dp = self._diffusivities(gamma)
        if not self.fermi_dirac:
            return dn, dp
        gamma = np.asarray(gamma, float)
        return (dn * tm.fd_factors((self.eq.n0 + gamma) / self._nc)[1],
                dp * tm.fd_factors((self.eq.p0 + gamma) / self._nv)[1])

    def _diffusivities(self, gamma):
        gamma = np.asarray(gamma, float)
        if self.physics.mobility in ("pc3d", "pc3d_variable_path"):  # constant D (pc3d_variable_path: test path)
            return self.dn + 0 * gamma, self.dp + 0 * gamma
        if self.physics.mobility in tm.DOPING_ONLY_MOBILITY:        # no dependence on the carrier densities
            ue, uh = tm.mobility_doping_only(self.physics.mobility, self.na_chem, self.nd_chem, self.t,
                                             self.physics.dopant or "As")
            return self.vt * float(ue) + 0 * gamma, self.vt * float(uh) + 0 * gamma
        n, p = self.eq.n0 + gamma, self.eq.p0 + gamma
        if self.physics.mobility == "dorkel1981":
            ue, uh = tm.mobility_dorkel(self.na + self.nd, n, p, self.t)
            return self.vt * ue, self.vt * uh
        ue, uh = klaassen_mobility(self.na, self.nd, n, p, self.t,
                                   tm.KLAASSEN_ARSENIC if self.physics.mobility == "klaassen1992_arsenic" else None)
        return self.vt * ue, self.vt * uh

    def diffusivity_derivatives(self, gamma):
        """(D_n, D_p, dD_n/dΓ, dD_p/dΓ) by central differences (relative step 1e-5)."""
        gamma = np.asarray(gamma, float)
        dn, dp = self.diffusivities(gamma)
        h = 1e-5 * np.maximum(np.abs(gamma), self.eq.n0 + self.eq.p0)
        dn1, dp1 = self.diffusivities(gamma + h)
        dn2, dp2 = self.diffusivities(gamma - h)
        return dn, dp, (dn1 - dn2) / (2 * h), (dp1 - dp2) / (2 * h)

    # ---------------------------------------------------------- generalised Q terms
    def q_terms(self, gamma, rg, grads_g, grads_p, inv_l2):
        """Exact quasi-neutral source terms with D_n(Γ), D_p(Γ):
        returns (QΓ, QΨ). grads_g, grads_p: tuples of gradient components of Γ and Ψ."""
        e = self.eq
        n, p = e.n0 + gamma, e.p0 + gamma
        dn, dp, ddn, ddp = self.diffusivity_derivatives(gamma)
        gg = sum(a * b for a, b in zip(grads_g, grads_p))
        g2 = sum(a * a for a in grads_g)
        # ∇D·(∇Γ + p∇Ψ/Vt) = dD/dΓ (|∇Γ|² + p ∇Γ·∇Ψ/Vt)
        a = (rg - ddp * (g2 + p * gg / e.vt)) / dp
        b = (rg - ddn * (g2 - n * gg / e.vt)) / dn
        q_psi = (e.vt * (a - b) - 2 * gg) / (n + p)
        q_gam = (n * a + p * b - (n - p) * gg / e.vt) / (n + p) - gamma * inv_l2
        return q_gam, q_psi


def bulk_physics(dev_like, physics):
    """BulkPhysics for a solver device (Device1D/2D/3D) if `physics` switches anything on, else None."""
    if physics is None or physics.bulk_is_default:      # Gate 14 skin laws alone do not need the bulk models
        return None
    return BulkPhysics(dev_like.doping, dev_like.ni, dev_like.vt, dev_like.tau_n, dev_like.tau_p, dev_like.ca,
                       dev_like.dn, dev_like.dp, physics, float(getattr(dev_like, "height", 0.0) or 0.0))

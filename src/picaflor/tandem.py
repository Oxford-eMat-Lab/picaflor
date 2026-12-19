"""Two-terminal tandem with a lumped top cell (Quokka3's tandem model).

The top cell is a lumped subcell defined by its absorptance A_gen(λ) and a two-diode junction law; the bottom cell is
picaflor under the light the top cell lets through, T_ext = 1 − R_ext − A_ext − A_gen (Quokka3's Text-Z bookkeeping),
written into the spectrum table's filter column (PC3D's own optical-filter path, front light only). The two cells
are connected in series at equal current. With luminescent coupling, the fraction η_lc = (f_g − 1)/f_g of the top
cell's radiative recombination current, f_g = 1 + n_top², leaves through its rear and is collected by the bottom cell
(Quokka3's assumption: the bottom cell's quantum efficiency is near unity there): the bottom cell carries
J − J_lc.

Top-cell radiative recombination (Quokka3 Modelling Guide, "Tandem: top cell luminescence"):
J01,r = f_g·J01,r,mf, J01,r,mf = q·(2π/(h³c²))∫E²·A_gen(E)·e^{−E/kT} dE; the radiative limit of a step absorptance at
E_g, J01,SQ,mf = q·(2π/(h³c²))·kT·e^{−E_g/kT}·(E_g² + 2kT·E_g + 2(kT)²); with an external radiative efficiency
η_ext,mf, J01 = J01,SQ,mf·(1/(1 − η_lc) + (1 − η_ext,mf)/η_ext,mf).
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass

import numpy as np
from scipy import constants as sc
from scipy.integrate import quad
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq, minimize_scalar

from .units import HC, Q

_PREF = sc.e * 2 * math.pi / (sc.h ** 3 * sc.c ** 2) * 1e-4      # A/cm² per J³ of ∫E²e^{−E/kT}dE


def _table(rows):
    if rows is None:
        return None
    a = np.array(rows, dtype=float)
    if a.ndim != 2 or a.shape[1] != 2 or np.any(np.diff(a[:, 0]) <= 0):
        raise ValueError("optical tables are ((λ nm, fraction), ...) with λ strictly increasing")
    return a


def _interp(tab, lam):
    """Linear in λ inside the table, 0 outside it."""
    if tab is None:
        return np.zeros_like(np.asarray(lam, float))
    lam = np.asarray(lam, float)
    return np.where((lam >= tab[0, 0]) & (lam <= tab[-1, 0]), np.interp(lam, tab[:, 0], tab[:, 1]), 0.0)


def j01_sq_mf(eg_ev, temperature_k):
    """Radiative limit (monofacial) of a step absorptance at E_g, A/cm²."""
    kt = sc.k * temperature_k
    eg = eg_ev * sc.e
    return _PREF * kt * math.exp(-eg / kt) * (eg ** 2 + 2 * kt * eg + 2 * kt ** 2)


def j01_rad_mf(absorptance, temperature_k):
    """J01,r,mf = q(2π/(h³c²))∫E²A_gen(E)e^{−E/kT}dE for an absorptance table ((λ nm, A), ...), linear in λ, A/cm²."""
    tab = _table(absorptance)
    kt = sc.k * temperature_k
    hc = sc.h * sc.c
    total = 0.0
    for (l0, a0), (l1, a1) in zip(tab[:-1], tab[1:]):
        if a0 == 0 and a1 == 0:
            continue

        def f(lam_nm, l0=l0, l1=l1, a0=a0, a1=a1):
            lam = lam_nm * 1e-9
            e = hc / lam
            a = a0 + (a1 - a0) * (lam_nm - l0) / (l1 - l0)
            return e ** 2 * a * math.exp(-e / kt) * hc / lam ** 2 * 1e-9      # dE = hc/λ² dλ (λ in nm)
        val, _ = quad(f, l0, l1, epsabs=0.0, epsrel=1e-13, limit=200)
        total += val
    return _PREF * total


@dataclass(frozen=True)
class TopCell:
    """A lumped top cell. Optical tables ((λ nm, fraction), ...): `absorptance` A_gen (active), `reflectance` R_ext,
    `parasitic` A_ext; linear in λ, 0 outside. Junction law J = Jsc − J01(e^{V_j/(n1 V_t)} − 1) − J02(e^{V_j/(2V_t)} − 1)
    − V_j/R_sh, V_j = V + J·R_s (A/cm², V, Ω cm²). J01: given (`j01`), or from (`eg`, `n_index`, `eta_ext`) through the
    radiative limit. Luminescent coupling needs `n_index` (f_g = 1 + n²); J01,r from the absorptance integral, or the
    step at `eg` when `j01_rad="sq"`. `jsc`: given, or from the absorptance and the bottom device's spectrum."""
    absorptance: tuple
    reflectance: tuple = None
    parasitic: tuple = None
    j01: float = None
    j02: float = 0.0
    n1: float = 1.0
    rs: float = 0.0
    rsh: float = math.inf
    n_index: float = None
    eta_ext: float = None
    eg: float = None
    jsc: float = None
    j01_rad: str = "absorptance"

    def check(self):
        for t in (self.absorptance, self.reflectance, self.parasitic):
            _table(t)
        if self.j01 is None and (self.eg is None or self.n_index is None or self.eta_ext is None):
            raise ValueError("TopCell: give j01, or eg, n_index and eta_ext")
        if self.eta_ext is not None and not (0 < self.eta_ext <= 1):
            raise ValueError("TopCell.eta_ext must be in (0, 1]")
        if self.j01_rad not in ("absorptance", "sq"):
            raise ValueError("TopCell.j01_rad: 'absorptance' or 'sq'")
        return self

    # ---------------------------------------------------------------- radiative bookkeeping
    @property
    def f_g(self):
        return None if self.n_index is None else 1.0 + self.n_index ** 2

    @property
    def eta_lc(self):
        return 0.0 if self.n_index is None else (self.f_g - 1.0) / self.f_g

    def j01_rad_mf(self, temperature_k):
        if self.j01_rad == "sq":
            return j01_sq_mf(self.eg, temperature_k)
        return j01_rad_mf(self.absorptance, temperature_k)

    def j01_r(self, temperature_k):
        """Radiative J01 (both faces), A/cm²; 0 without n_index."""
        return 0.0 if self.n_index is None else self.f_g * self.j01_rad_mf(temperature_k)

    def j01_total(self, temperature_k):
        if self.j01 is not None:
            return float(self.j01)
        sq = j01_sq_mf(self.eg, temperature_k)
        return sq * (1.0 / (1.0 - self.eta_lc) + (1.0 - self.eta_ext) / self.eta_ext)

    # ---------------------------------------------------------------- optics
    def transmission(self, lam):
        """T_ext = 1 − R_ext − A_ext − A_gen at λ (nm), clipped to [0, 1]."""
        t = 1.0 - _interp(_table(self.reflectance), lam) - _interp(_table(self.parasitic), lam) \
            - _interp(_table(self.absorptance), lam)
        return np.clip(t, 0.0, 1.0)

    def jsc_from_spectrum(self, spectrum, suns=1.0):
        """q·Σ_bins Φ_bin·A_gen(λ_bin), Φ_bin = suns·P_bin/10⁴·λ/(q·hc) (picaflor's spectrum table, W/m² per bin)."""
        sp = np.asarray(spectrum, float)
        rows = sp[sp[:, 0] > 0]
        a = _interp(_table(self.absorptance), rows[:, 0])
        return float(Q * np.sum(suns * rows[:, 1] / 10000 * rows[:, 0] / (Q * HC) * a))


class TopJunction:
    """The top cell's J–V at one temperature: V(J), the junction voltage and the luminescent current."""

    def __init__(self, top: TopCell, jsc, vt, temperature_k):
        self.top, self.jsc, self.vt = top.check(), float(jsc), float(vt)
        self.j01 = top.j01_total(temperature_k)
        self.j01r = top.j01_r(temperature_k)
        self.eta_lc = top.eta_lc

    def current(self, vj):
        t = self.top
        g = 0.0 if math.isinf(t.rsh) else vj / t.rsh
        return (self.jsc - self.j01 * math.expm1(vj / (t.n1 * self.vt)) - t.j02 * math.expm1(vj / (2 * self.vt)) - g)

    def vj(self, j):
        """Junction voltage at terminal current j (A/cm²)."""
        f = lambda v: self.current(v) - j
        lo, hi = -5.0, 0.0
        while f(hi) > 0:
            hi += 0.5
        while f(lo) < 0:
            lo -= 5.0
        return brentq(f, lo, hi, xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=500)

    def v(self, j):
        return self.vj(j) - j * self.top.rs

    def j_rad(self, j):
        """Radiative recombination current (both faces) at terminal current j."""
        return self.j01r * math.expm1(self.vj(j) / self.vt)

    def j_lc(self, j):
        """The part of the radiative current emitted through the rear: η_lc·J_rad."""
        return self.eta_lc * self.j_rad(j)


def series_voltage(v_top, v_bottom, j_lc=None):
    """V(J) of two cells in series at equal current: V_top(J) + V_bottom(J − J_lc(J)) (callables of J)."""
    if j_lc is None:
        return lambda j: v_top(j) + v_bottom(j)
    return lambda j: v_top(j) + v_bottom(j - j_lc(j))


def curve_figures(v_of_j, j_lo, j_hi, p_in=None):
    """Voc = V(0); Jsc: V(Jsc) = 0 in [j_lo, j_hi]; Pmax = max J·V(J); FF; efficiency (%) when p_in (W/cm²) is given."""
    voc = v_of_j(0.0)
    jsc = brentq(v_of_j, 0.0, j_hi, xtol=1e-16, rtol=4 * np.finfo(float).eps, maxiter=500) if v_of_j(j_hi) < 0 else None
    hi = jsc if jsc is not None else j_hi
    r = minimize_scalar(lambda j: -j * v_of_j(j), bounds=(0.0, hi), method="bounded",
                        options={"xatol": 1e-14 * max(hi, 1e-30), "maxiter": 500})
    pmax = -float(r.fun)
    out = dict(voc=voc, jsc=jsc, pmax=pmax, jmp=float(r.x), vmp=v_of_j(float(r.x)))
    out["ff"] = pmax / (voc * jsc) if jsc else None
    out["efficiency"] = 100 * pmax / p_in if p_in else None
    return out


def figures_by_junction(tj, v_bottom, coupling=True, p_in=None, n_points=60):
    """The figures and the curve of a series tandem with the top cell's junction voltage u as the variable:
    J(u) = J_top(u), J_lc(u) = η_lc·J01,r·expm1(u/V_t), V(u) = u − J(u)·R_s + V_bottom(J(u) − J_lc(u)), which rises
    with u. For a top cell that limits the current and has no shunt, V(J) is vertical at short circuit (the current
    stays at J_ph + J01 + J02 to the last digit of a double while the junction goes from about −0.2 V to −V_bottom),
    so :func:`curve_figures`, which searches in J, finds no zero; in u the same curve is smooth.

    ``tj``: :class:`TopJunction`; ``v_bottom``: V of the bottom cell at a current (callable). Returns
    (figures as :func:`curve_figures`, rows (V, J, V_top, V_bottom, J_lc) from open circuit to short circuit)."""
    rs, eta = tj.top.rs, (tj.eta_lc if coupling else 0.0)

    def parts(u):
        j = tj.current(u)
        l = eta * tj.j01r * math.expm1(u / tj.vt) if eta > 0 else 0.0
        vb = v_bottom(j - l)
        return u - j * rs + vb, j, u - j * rs, vb, l

    v_of_u = lambda u: parts(u)[0]
    u_oc = tj.vj(0.0)
    u_lo = min(u_oc, 0.0) - 0.5
    while v_of_u(u_lo) > 0:
        u_lo -= 0.5
        if u_lo < -200.0:
            raise ValueError("tandem: no short circuit found down to −200 V on the top junction")
    u_sc = brentq(v_of_u, u_lo, u_oc, xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=500)
    r = minimize_scalar(lambda u: -parts(u)[1] * parts(u)[0], bounds=(u_sc, u_oc), method="bounded",
                        options={"xatol": 1e-13, "maxiter": 500})
    u_mp = float(r.x)
    v_mp, j_mp = parts(u_mp)[:2]
    voc, jsc = v_of_u(u_oc), tj.current(u_sc)
    pmax = j_mp * v_mp
    fig = dict(voc=voc, jsc=jsc, pmax=pmax, jmp=j_mp, vmp=v_mp, ff=pmax / (voc * jsc),
               efficiency=100 * pmax / p_in if p_in else None, u_sc=u_sc, u_oc=u_oc, u_mp=u_mp)
    rows = [parts(u) for u in np.linspace(u_oc, u_sc, n_points)]
    return fig, rows


class BottomTable:
    """The bottom cell's J–V as a table (terminal V, J), inverted by monotone (PCHIP) interpolation."""

    def __init__(self, v, j):
        v, j = np.asarray(v, float), np.asarray(j, float)
        o = np.argsort(v)
        self.v, self.j = v[o], j[o]
        if np.any(np.diff(self.j) >= 0):
            raise ValueError("bottom J(V) must decrease strictly with V")
        self.p = PchipInterpolator(self.v, self.j)

    def v_of_j(self, j):
        """V at current j; above the table's largest current (reverse bias), the line through its first two points."""
        if j > self.j[0]:
            return self.v[0] + (j - self.j[0]) * (self.v[1] - self.v[0]) / (self.j[1] - self.j[0])
        if j < self.j[-1]:
            raise ValueError(f"bottom current {j:g} A/cm² below the table ({self.j[-1]:g})")
        return brentq(lambda v: float(self.p(v)) - j, self.v[0], self.v[-1], xtol=1e-15,
                      rtol=4 * np.finfo(float).eps, maxiter=500)


@dataclass
class TandemIV:
    """A tandem light I–V: the curve (V, J) rows, its figures, and the parts."""
    curve: list                      #: (V, J, V_top, V_bottom, J_lc) rows, A/cm² and V
    voc: float
    jsc: float
    pmax: float
    ff: float
    efficiency: float
    illumination_power: float        #: W/cm², the bottom device's unfiltered incident power
    jsc_top: float
    j01_top: float
    j01r_top: float
    eta_lc: float
    bottom: BottomTable
    bottom_results: list = dataclasses.field(default_factory=list)


class Tandem:
    """Two-terminal tandem: `top` (TopCell) over the picaflor `bottom_device`."""

    def __init__(self, bottom_device, top: TopCell, coupling=True, **sim_kw):
        self.top = top.check()
        self.coupling = bool(coupling)
        self.sim_kw = sim_kw
        self.device0 = bottom_device
        self.device = filtered_device(bottom_device, top)

    @property
    def temperature_k(self):
        return self.device0.temperature_c + 273.15

    def junction(self):
        d = self.device0
        jsc = self.top.jsc if self.top.jsc is not None else \
            self.top.jsc_from_spectrum(d.spectrum, d.illumination.front_suns)
        tj = TopJunction(self.top, jsc, d.vt, self.temperature_k)
        if not self.coupling:
            tj.eta_lc = 0.0
        return tj

    def bottom_table(self, voltages=None):
        """picaflor contact-mode sweep of the bottom cell; terminal V = V − J·Rs. Default voltages: 0 V to its Voc + 30 mV
        in 10 mV steps. The table needs a current that falls strictly with the voltage (:class:`BottomTable`); the
        reverse branch of a cell without a shunt is flat, so voltages below 0 V end with a ValueError for such a cell."""
        from .simulate import Simulation
        sim = Simulation(self.device, **self.sim_kw)
        if voltages is None:
            voc = sim.solve_voc().voc_contacts
            voltages = np.arange(0.0, voc + 0.03, 0.01)
        res = sim.sweep(list(voltages))
        rs = self.device.series_r
        v = [float(x) - r.j_terminal * rs for x, r in zip(voltages, res)]
        self.illumination_power = sim.illumination_power        # the spectrum's power column: unfiltered light
        return BottomTable(v, [r.j_terminal for r in res]), res

    def light_iv(self, voltages=None, n_points=60):
        tj = self.junction()
        bt, res = self.bottom_table(voltages)
        jlc = (lambda j: tj.j_lc(j)) if tj.eta_lc > 0 else None
        vfun = series_voltage(tj.v, bt.v_of_j, jlc)
        # the largest current: the top cell's at −1 V on its junction; the bottom extrapolates linearly beyond 0 V
        j_hi = tj.current(-1.0)
        fig = curve_figures(vfun, 0.0, j_hi * (1 - 1e-12), self.illumination_power)
        if fig["jsc"] is None:
            # a top cell that limits the current and has no shunt: V(J) is vertical at short circuit (OM127)
            fig, curve = figures_by_junction(tj, bt.v_of_j, tj.eta_lc > 0, self.illumination_power, n_points)
        else:
            js = np.linspace(0.0, fig["jsc"], n_points)
            curve = []
            for j in js:
                vt_ = tj.v(j)
                l = jlc(j) if jlc else 0.0
                vb = bt.v_of_j(j - l)
                curve.append((vt_ + vb, j, vt_, vb, l))
        return TandemIV(curve=curve, voc=fig["voc"], jsc=fig["jsc"], pmax=fig["pmax"], ff=fig["ff"],
                        efficiency=fig["efficiency"], illumination_power=self.illumination_power,
                        jsc_top=tj.jsc, j01_top=tj.j01, j01r_top=tj.j01r, eta_lc=tj.eta_lc, bottom=bt,
                        bottom_results=res)


def filtered_device(dev, top: TopCell):
    """The bottom device under the top cell: the spectrum table's filter column multiplied by T_ext (front light; the
    optics apply the column whatever the `optical_filter` flag says, so the flag is left as it is)."""
    sp = np.array(dev.spectrum, dtype=float)
    lit = sp[:, 0] > 0
    sp[lit, 3] = sp[lit, 3] * top.transmission(sp[lit, 0])
    return dataclasses.replace(dev, spectrum=sp)

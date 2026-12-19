"""The three PC3S output macros and the two-diode fit.
[VBA: Macros.MacroRecombination / MacroSheetRho / MacroSpectral / MacroFastSpectral; Functions.TwoDiodeFit]"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .constants import BIPOLAR, LATERAL, MODES, Q
from .materials import exp_power


class MacrosMixin:
    """Macro part of :class:`picaflor_s.PC3S` (its methods are listed under PC3S)."""

    # ------------------------------------------------------------ macros
    def macro_recombination(self):
        """The Recombination macro: dark solves at 0.3, 0.7 and 0.5 V (Floating or FlatBand if selected, otherwise
        Bipolar) and a two-diode fit. Returns dict(J01 in fA/cm², J02 in nA/cm², Gsh in mS/cm², iv=[(V, J in A/cm²)],
        solves, converged: False if any of the three solves reached the iteration limit).
        [VBA: Macros.MacroRecombination]"""
        d = self.dev
        mode = d.contact_mode if d.contact_mode in ("Floating", "FlatBand") else "Bipolar"
        self.dev = d = replace(d, illumination="Dark", contact_mode=mode)
        self.reset()
        js, solves = {}, {}
        for v in (0.3, 0.7, 0.5):
            r = self.solve_nodes(MODES[mode], v)
            js[v] = Q * r.total_recombination
            solves[v] = r
        self.dev = replace(d, voltage=0.5)
        data = [(0.3, js[0.3]), (0.5, js[0.5]), (0.7, js[0.7])]
        ok, j1, j2, gsh = two_diode_fit(data, True, True, True, self.vt)
        if not ok:
            if gsh < 0:
                ok, j1, j2, gsh = two_diode_fit(data, False, True, True, self.vt)
            if j1 < 0:
                ok, j1, j2, gsh = two_diode_fit(data, True, True, False, self.vt)
            if j2 < 0:
                ok, j1, j2, gsh = two_diode_fit(data, True, False, True, self.vt)
        return dict(J01=1e15 * j1, J02=1e9 * j2, Gsh=1000 * gsh, iv=data, solves=solves,
                    converged=all(r.converged for r in solves.values()))

    def dark_jv(self, voltages=(0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7)):
        """Dark recombination current at each voltage, solved as the Recombination macro solves its three points
        (Floating or FlatBand if selected, otherwise Bipolar; Dark; generation zero) -> list of dicts with ``V`` (V),
        ``J`` (q·R_tot, A/cm² per projected area), ``J0`` (J/(exp(V/Vt) − 1), A/cm²), ``converged`` and
        ``iterations``. A reporting helper: each point is the same independent solve as in :meth:`macro_recombination`,
        so at 0.3, 0.5 and 0.7 V the currents equal the macro's (bit for bit with ``Numerics.legacy()``; with the
        default Newton solver to its stop rule, as earlier solves on the object precondition later ones)."""
        d = self.dev
        mode = d.contact_mode if d.contact_mode in ("Floating", "FlatBand") else "Bipolar"
        self.dev = d = replace(d, illumination="Dark", contact_mode=mode)
        self.reset()
        out = []
        for v in voltages:
            r = self.solve_nodes(MODES[mode], v)
            j = Q * r.total_recombination
            out.append(dict(V=v, J=j, J0=j / (float(exp_power(v / self.vt)) - 1), converged=r.converged,
                            iterations=r.iterations))
        return out

    def macro_sheet_rho(self):
        """The Sheet Rho macro: a dark Lateral solve at ``voltage`` mV (0.5 if 0) on the grid of the last reset (PC3S
        does not reset here). Returns dict(sheet_rho in Ω/sq or None, voltage, current in A, solve, converged);
        raises ValueError for a surface of the wafer's type.  [VBA: Macros.MacroSheetRho]"""
        d = self.dev
        if self.surface_type == self.bg_type:
            raise ValueError("Sheet Rho requires a dissimilar-type diffused layer")
        v = d.voltage if d.voltage != 0 else 0.5
        self.dev = replace(d, voltage=v, illumination="Dark", contact_mode="Lateral")
        self.generation = np.zeros((self.nx, self.ny, self.nz))
        self.total_generation = 0.0
        r = self.solve_nodes(LATERAL, v)
        rho = 0.001 * v / r.lateral_current if r.lateral_current > 0 else None
        return dict(sheet_rho=rho, voltage=v, current=r.lateral_current, solve=r, converged=r.converged)

    def macro_spectral(self):
        """The Spectral macro: collection efficiency from a dark Bipolar solve at 0.5 V, then the optics of a 1 mW/cm²
        probe at each of ``spectral_lambdas``, on the grid of the last reset. Returns dict(rows of lam, reflected,
        absorbed, collected, transmission in %; dark_solve; coll_eff; converged).
        [VBA: Macros.MacroSpectral / MacroFastSpectral]"""
        d = self.dev
        self.generation = np.zeros((self.nx, self.ny, self.nz))
        self.total_generation = 0.0
        self.dev = replace(d, contact_mode="Bipolar", voltage=0.5, illumination="Dark")
        r = self.solve_nodes(BIPOLAR, 0.5)
        a = self.A
        ce = np.zeros((self.nx, self.ny, self.nz))
        ce[a] = exp_power((self.phip[a] - self.phin[a]) / self.vt) - 1
        mx = ce[a].max() if len(a[0]) else 0.0
        if mx > 0:
            ce[a] = ce[a] / mx
        rows = []
        for lam in d.spectral_lambdas:
            refl, absb, g = self.photogeneration(lam, 0.001)
            coll = self.volume_average(g * ce) / self.volume_average(g)
            rows.append(dict(lam=lam, reflected=refl, absorbed=absb, collected=coll,
                             transmission=(1 - refl - absb) * coll * 100))
        self.generation = np.zeros((self.nx, self.ny, self.nz))
        return dict(rows=rows, dark_solve=r, coll_eff=ce, converged=r.converged)


def two_diode_fit(data, inc_gsh, inc_jo2, inc_jo1, vt):
    """Weighted (1/J²) least-squares fit of J = Jo1(e^{V/Vt} − 1) + Jo2(e^{V/2Vt} − 1) + Gsh·V to ``data`` =
    [(V, J)], with each term included or not; returns (all three ≥ 0, Jo1, Jo2, Gsh) in A/cm² and S/cm².
    [VBA: Functions.TwoDiodeFit]"""
    x = [0.0] * 7
    y = [0.0] * 4
    n = 0
    for v, ji in data:
        n += 1
        w = 1 / ji ** 2
        e1 = float(exp_power(v / vt)) - 1
        e2 = float(exp_power(v / (2 * vt))) - 1
        x[0] += w; x[1] += w * e1; x[2] += w * e1 ** 2; x[3] += w * (e2 * e1); x[4] += w * v * e1
        x[5] += w * v * e2; x[6] += w * v ** 2
        y[0] += w * ji; y[1] += w * ji * e1; y[2] += w * ji * e2; y[3] += w * ji * v
    jo1 = jo2 = gsh = 0.0
    if n < 3:
        return False, jo1, jo2, gsh
    if inc_gsh and inc_jo2 and inc_jo1:
        m = np.array([[x[2], x[3], x[4]], [x[3], x[1], x[5]], [x[4], x[5], x[6]]])
        jo1, jo2, gsh = np.linalg.inv(m) @ np.array([y[1], y[2], y[3]])
    if not inc_gsh and inc_jo2 and inc_jo1:
        m = np.array([[x[2], x[3]], [x[3], x[1]]])
        jo1, jo2 = np.linalg.inv(m) @ np.array([y[1], y[2]]); gsh = 0.0
    if inc_gsh and not inc_jo2 and inc_jo1:
        m = np.array([[x[2], x[4]], [x[4], x[6]]])
        jo1, gsh = np.linalg.inv(m) @ np.array([y[1], y[3]]); jo2 = 0.0
    if inc_gsh and inc_jo2 and not inc_jo1:
        m = np.array([[x[1], x[5]], [x[5], x[6]]])
        jo2, gsh = np.linalg.inv(m) @ np.array([y[2], y[3]]); jo1 = 0.0
    return bool(gsh >= 0 and jo2 >= 0 and jo1 >= 0), float(jo1), float(jo2), float(gsh)

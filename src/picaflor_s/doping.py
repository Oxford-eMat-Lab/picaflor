"""Dopant diffusion into the texture, band-gap narrowing (with the VBA's double CalculateBGN call), diffusivities and defect masks.
[VBA: Doping.CalculateDoping / SolveTimeStep / DopantIncrease / CalculateBGN; Functions.Point/Line/PlaneDefect]"""
from __future__ import annotations

import math

import numpy as np

from .constants import PI, PTYPE, Q
from .materials import si_electron_diffusivity, si_hole_diffusivity, vba_round


class DopingMixin:
    """Doping part of :class:`picaflor_s.PC3S`: diffusion, band-gap narrowing, diffusivities and defect masks, run by
    :meth:`picaflor_s.PC3S.reset`."""

    def _defect_mask(self, kind):
        d = self.dev
        nx, ny, nz = self.nx, self.ny, self.nz
        pos = d.defect_position
        I, J, K = np.meshgrid(np.arange(1, nx + 1), np.arange(1, ny + 1), np.arange(1, nz + 1), indexing="ij")
        r = lambda v, n: vba_round(v * (n - 1) / 100)
        if kind == "point":
            p = pos[0]
            return (I - 1 == r(p[0], nx)) & (J - 1 == (ny - 1) - r(p[1], ny)) & (K - 1 == r(p[2], nz))
        if kind == "line":
            p, dirn = pos[1], d.line_defect_direction
            m = np.zeros(I.shape, bool)
            if dirn == "Side":
                m = (J - 1 == (ny - 1) - r(p[1], ny)) & (K - 1 == r(p[2], nz)) & (I - 1 <= p[0] / 100 * (nx - 1))
            if dirn == "Face":
                m = (I - 1 == r(p[0], nx)) & (K - 1 == r(p[2], nz)) & (ny - J <= p[1] / 100 * (ny - 1))
            if dirn == "Top":
                m = (I - 1 == r(p[0], nx)) & (J - 1 == (ny - 1) - r(p[1], ny)) & (K - 1 <= p[2] / 100 * (nz - 1))
            return m
        p, dirn = pos[2], d.plane_defect_direction
        m = np.zeros(I.shape, bool)
        if dirn == "Side":
            m = (I - 1 == r(p[0], nx)) & (ny - J <= p[1] / 100 * (ny - 1)) & (K - 1 <= p[2] / 100 * (nz - 1))
        if dirn == "Face":
            m = (J - 1 == (ny - 1) - r(p[1], ny)) & (I - 1 <= p[0] / 100 * (nx - 1)) & (K - 1 <= p[2] / 100 * (nz - 1))
        if dirn == "Top":
            m = (K - 1 == r(p[2], nz)) & (I - 1 <= p[0] / 100 * (nx - 1)) & (ny - J <= p[1] / 100 * (ny - 1))
        return m

    def _doping(self):
        """[VBA: Doping.CalculateDoping, SolveTimeStep, DopantIncrease, CalculateBGN]"""
        d = self.dev
        nx, ny, nz = self.nx, self.ny, self.nz
        shape = d.diffusion_shape
        peak = 0.0 if shape == "none" else d.diffusion_peak
        depth = d.diffusion_depth_um * 1e-4
        dop = np.zeros((nx, ny, nz))
        n_steps = int(vba_round((2 * depth / self.dz) ** 2)) + 10
        dt = (depth ** 2 / 4) / n_steps
        i_s, j_s = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        if shape == "gaussian":
            dop[i_s, j_s, self.ks] = peak * math.sqrt(PI) * depth / (self.cos * self.dz)
        elif shape == "erfc":
            dop[i_s, j_s, self.ks] = peak
        if shape != "none":
            a = self.A
            if shape == "gaussian":
                upd_mask = np.ones(len(a[0]), bool)
            else:
                upd_mask = ~self.surfA
            for _ in range(n_steps):
                inc = ((self.k2x * (dop[self.gL] + dop[self.gR]) + self.k2y * (dop[self.gRe] + dop[self.gF])
                        + self.k2z * (dop[self.gT] + dop[self.gB]) - 2 * self.k2xyz * dop[a]) * dt / self.vfA)
                new = dop[a] + np.where(upd_mask, inc, 0.0)
                new = np.where(new < 0, 0.0, new)
                nd = np.zeros_like(dop)
                nd[a] = new
                dop = nd
            if self.ndim == 1:
                dop[:, :, 0] = peak
        p_dop = dop if d.diffusion_type == "p-type" else np.zeros_like(dop)
        n_dop = dop if d.diffusion_type == "n-type" else np.zeros_like(dop)
        if self.bg_type == PTYPE:
            p_dop = p_dop + np.where(self.active, d.doping, 0.0)
        else:
            n_dop = n_dop + np.where(self.active, d.doping, 0.0)
        self.NA, self.ND = p_dop, n_dop
        self.Dp = si_hole_diffusivity(p_dop, n_dop, self.vt)
        self.Dn = si_electron_diffusivity(p_dop, n_dop, self.vt)
        vp = np.where(p_dop > d.vp_onset, d.vp_slope * np.log(np.where(p_dop > 0, p_dop, 1.0) / d.vp_onset), 0.0)
        vn = np.where(n_dop > d.vn_onset, d.vn_slope * np.log(np.where(n_dop > 0, n_dop, 1.0) / d.vn_onset), 0.0)
        self.defect = np.zeros((nx, ny, nz), bool)
        if self.b_point:
            self.defect |= self._defect_mask("point")
        if self.b_line:
            self.defect |= self._defect_mask("line")
        if self.b_plane:
            self.defect |= self._defect_mask("plane")
        # CalculateDoping calls CalculateBGN twice (holes, then electrons); each call re-assigns the doping BGN where the
        # doping exceeds the onset and adds half the defect BGN to both bands. So a defect node gets the full defect BGN
        # in a band whose doping is at or below the onset, and half of it where the doping is above the onset.
        # (Found in Gate S3 against PC3S in Excel; picaflor 1.0's port added the half once.)
        half = np.where(self.defect, d.defect_bgn / 2, 0.0)
        vp = vp + half                                              # first call
        vn = vn + half
        vp = np.where(p_dop > d.vp_onset, d.vp_slope * np.log(np.where(p_dop > 0, p_dop, 1.0) / d.vp_onset), vp) + half
        vn = np.where(n_dop > d.vn_onset, d.vn_slope * np.log(np.where(n_dop > 0, n_dop, 1.0) / d.vn_onset), vn) + half
        if self.schenk:      # Gate F18: the narrowing is the state's (solver._exponents); Vp, Vn keep the defect half only
            vp = vn = np.where(self.defect, d.defect_bgn / 2, 0.0)
        self.Vp, self.Vn = vp, vn
        if self.klaassen:    # Gate K1: the wafer's resistivity with Klaassen's mobility at its equilibrium densities
            from .klaassen import mobility
            mu_n, mu_p = mobility(abs(d.doping) if self.bg_type == PTYPE else 0.0, abs(d.doping) if self.bg_type != PTYPE else 0.0,
                                  self.bg_n, self.bg_p, self.t_kelvin)
            self.resistivity = float(1 / (Q * (self.bg_p * mu_p + self.bg_n * mu_n)))
            return
        self.resistivity = self.vt / (Q * (self.bg_p * float(si_hole_diffusivity(self.bg_p, self.bg_n, self.vt))
                                           + self.bg_n * float(si_electron_diffusivity(self.bg_p, self.bg_n, self.vt))))

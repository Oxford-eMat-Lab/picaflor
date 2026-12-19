"""A laterally uniform (1D-equivalent) PC3D cell with planar optics: generation, light I–V and EQE.

Ports ScanMacros.MacroLightIV and ScanMacros.MacroSlowEQE ('Accurate' EQE) on top of Solver1D and
optics.solve_generation. Series resistance is the lumped Rs of the Device sheet.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from . import iv as ivmod
from . import optics
from .data import interpolate_columns
from .solver1d import Device1D, Solver1D
from .units import HC, Q


@dataclass
class EQEResult:
    """EQE of a :class:`PlanarCell`."""
    lam: list                #: wavelengths, nm
    eqe: list            #: % (external, as Data!E)
    iqe: list            #: % (Data!F)
    total_current: float
    bias_jsc: float


@dataclass
class PlanarCell:
    """A laterally uniform cell with planar optics: generation, light I–V, EQE."""
    device: Device1D
    optics: optics.PlanarOptics
    spectrum: Sequence[optics.SpectrumRow]
    front_suns: float = 1.0
    rear_suns: float = 0.0
    rs: float = 0.0
    incident_power: float = None     #: W/m² of one sun of the light the rows were cut from; None: the rows' sum
    _solver: Solver1D = field(init=False, repr=False)

    def __post_init__(self):
        self._solver = Solver1D(self.device)

    @property
    def nz(self) -> int:
        """Number of depth nodes."""
        return self.device.mz + 1

    def generation(self, front_suns=None, rear_suns=None):
        """(G_tot in cm⁻² s⁻¹, G(z) in cm⁻³ s⁻¹) for the given suns (defaults: the cell's)."""
        fs = self.front_suns if front_suns is None else front_suns
        rs = self.rear_suns if rear_suns is None else rear_suns
        return optics.solve_generation(self.spectrum, fs, rs, self.device.height, self.nz, self.optics)

    def solve(self, voltage, gen, g_tot, open_circuit=False):
        """One solve with the given generation; returns a :class:`picaflor.solver1d.Solution1D`."""
        return self._solver.solve(voltage, gen, g_total=g_tot, open_circuit=open_circuit)

    def illumination_power(self):
        """W/cm² incident, as MacroLightIV computes it (spectrum rows summed regardless of α), or from
        ``incident_power`` when it is set (the power of the whole light the rows were cut from)."""
        p = (sum(r.power for r in self.spectrum) if self.incident_power is None else float(self.incident_power)) / 10000
        return p * self.front_suns * self.optics.illum_front + p * self.rear_suns * self.optics.illum_rear

    def light_iv(self, n_increments=8):
        """[VBA: ScanMacros.MacroLightIV]"""
        g_tot, gen = self.generation()
        d = self.device
        voc_guess = ivmod.voc_estimate(g_tot, d.j01[0] + d.j01[1], d.eq, d.height, d.tau_n, d.tau_p, d.ca)
        return ivmod.light_iv(lambda v, oc: self.solve(v, gen, g_tot, oc), g_tot, voc_guess,
                              n_increments, self.rs, self.illumination_power())

    def eqe_accurate(self, lam_min=300.0, lam_max=1200.0, increments=18, bias_suns=0.35):
        """'Accurate' EQE: light bias, monochromatic probe at 1% of bias generation, V = 0.
        [VBA: ScanMacros.MacroSlowEQE]"""
        small_power = 0.001
        lam_tab = [r.lam for r in self.spectrum]
        alpha_tab = [r.alpha for r in self.spectrum]
        filt_tab = [r.filter for r in self.spectrum]
        if bias_suns > 0:
            g_bias, gen_bias = self.generation(front_suns=bias_suns, rear_suns=0.0)
            bias_sol = self.solve(0.0, gen_bias, g_bias)
            bias_jsc = bias_sol.j_terminal
        else:
            g_bias, gen_bias, bias_jsc = 0.0, np.zeros(self.nz), 0.0
        last_j = bias_jsc
        out_l, out_e, out_i = [], [], []
        n_steps = increments + 1
        for n in range(1, n_steps + 1):
            lam = lam_min + (lam_max - lam_min) * (n - 1) / (n_steps - 1)
            alpha = interpolate_columns(lam, lam_tab, alpha_tab, log=True)
            filt = 0.01 * interpolate_columns(lam, lam_tab, filt_tab)
            flux = small_power * self.optics.illum_front * lam / (Q * HC)
            photo, vgen = optics.calculate_photogeneration(lam, alpha, small_power, 0.0, self.device.height,
                                                           self.nz, self.optics)
            if photo > 0:
                if g_bias > 0:
                    mono = 0.01 * g_bias
                    vgen = vgen * (mono / photo)
                    flux = flux * mono / photo
                    photo = mono
                    vgen = vgen + gen_bias
                last_j = self.solve(0.0, vgen, photo + g_bias).j_terminal
            current = last_j - bias_jsc
            out_l.append(lam)
            out_e.append(100 * filt * current / (Q * flux) if flux > 0 else 0.0)
            out_i.append(100 * current / (Q * photo) if photo > 0 else 0.0)
        # spectrum-weighted total current
        total = 0.0
        n_max = max(range(len(self.spectrum)), key=lambda k: self.spectrum[k].lam)
        for r in self.spectrum[: n_max + 1]:
            flux = (r.power / 10000) * self.optics.illum_front * r.lam / (Q * HC)
            total += Q * flux * interpolate_columns(r.lam, out_l, out_e, log=False, zero=True) / 100
        return EQEResult(lam=out_l, eqe=out_e, iqe=out_i, total_current=total, bias_jsc=bias_jsc)

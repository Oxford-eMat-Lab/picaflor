"""2D PC3D cell with supplied photogeneration fields (decision D5): light I–V and 'Accurate' EQE.

Ports ScanMacros.MacroLightIV and ScanMacros.MacroSlowEQE on top of Solver2D. Generation fields G(x, z)
and the totals PC3D reports are inputs (:class:`picaflor.simulate.Simulation` takes them from PC3D's own optics).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from . import iv as ivmod
from .data import interpolate_columns
from .solver2d import Device2D, Solver2D
from .units import HC, Q


@dataclass
class MonoProbe:
    """A monochromatic EQE probe with its generation field (supplied, e.g. from PC3D)."""
    lam: float             #: wavelength, nm
    filter: float          #: fraction (0..1)
    g_tot: float           #: photoGen at the probe power (cm^-2 s^-1)
    gen: np.ndarray        #: (nx, nz) at the probe power


@dataclass
class EQE2D:
    """EQE of a :class:`Cell2D`."""
    lam: list              #: wavelengths, nm
    eqe: list              #: external QE, %
    iqe: list              #: internal QE, %
    bias_jsc: float        #: Jsc of the light bias, A/cm²


class Cell2D:
    """A 2D cell with supplied generation fields: light I–V and accurate EQE."""

    def __init__(self, dev: Device2D, gen, g_tot, rs=0.0, illumination_power=0.1, convergence=1e-3):
        self.solver = Solver2D(dev)
        self.gen = np.asarray(gen, dtype=float)
        self.g_tot = g_tot
        self.rs = rs
        self.p_in = illumination_power
        self.convergence = convergence

    def solve(self, v, open_circuit=False, gen=None, g_tot=None):
        """One 2D solve (default generation: the cell's)."""
        return self.solver.solve(v, self.gen if gen is None else gen, self.g_tot if g_tot is None else g_tot,
                                 open_circuit, self.convergence)

    def light_iv(self, n_increments=8):
        """[VBA: ScanMacros.MacroLightIV]"""
        voc_guess = self.solver.voc_estimate(self.g_tot)
        return ivmod.light_iv(lambda v, oc: self.solve(v, oc), self.g_tot, voc_guess, n_increments, self.rs, self.p_in)

    def eqe_accurate(self, probes: Sequence[MonoProbe], bias_gen, bias_g_tot, small_power=0.001, illum=1.0):
        """[VBA: ScanMacros.MacroSlowEQE] with the probe and bias fields supplied."""
        bias_jsc = self.solve(0.0, False, bias_gen, bias_g_tot).j_terminal if bias_g_tot > 0 else 0.0
        last_j = bias_jsc
        lam, eqe, iqe = [], [], []
        for p in probes:
            flux = small_power * illum * p.lam / (Q * HC)
            photo, gen = p.g_tot, p.gen
            if photo > 0:
                if bias_g_tot > 0:
                    mono = 0.01 * bias_g_tot
                    gen = gen * (mono / photo) + bias_gen
                    flux = flux * mono / photo
                    photo = mono
                last_j = self.solve(0.0, False, gen, photo + bias_g_tot).j_terminal
            cur = last_j - bias_jsc
            lam.append(p.lam)
            eqe.append(100 * p.filter * cur / (Q * flux) if flux > 0 else 0.0)
            iqe.append(100 * cur / (Q * photo) if photo > 0 else 0.0)
        return EQE2D(lam=lam, eqe=eqe, iqe=iqe, bias_jsc=bias_jsc)

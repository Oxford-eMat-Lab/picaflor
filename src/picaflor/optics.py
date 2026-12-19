"""PC3D photogeneration for a laterally uniform device, planar (specular) light only.

Port of Photogeneration.SolveGeneration and Photogeneration.CalculatePhotogeneration for the case
where every surface parameter and the illumination are uniform across x and y. Haze > 0 (diffuse,
Lambertian light; Basore 2019) is handled by :mod:`picaflor.lambertian` and is rejected here.

The node counts of the PC3D run (nx, ny) are parameters because PC3D's small-value cut-off uses the
unweighted node sum of surface fluxes (saveSource), divided by (nx−1)(ny−1).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .data import interpolate_columns
from .units import HC, Q

SMALL_DELTA = 0.001       #: rSmallDelta  [VBA: Photogeneration]
MAX_PASSES = 100          #: nMaxPasses   [VBA: Photogeneration]


@dataclass
class PlanarOptics:
    """Laterally uniform optical surface parameters (fractions, not %)."""
    trans_front: float            #: area transmission into the wafer, front
    trans_rear: float
    spec_ref_front: float         #: internal specular reflectance, front
    spec_ref_rear: float
    haze_front: float = 0.0
    haze_rear: float = 0.0
    diff_ref_front: float = 0.0
    diff_ref_rear: float = 0.0
    spectral_lambda: Sequence[float] = (300.0, 750.0, 1200.0)   #: Device sheet spectral transmission table, nm
    spectral_front: Sequence[float] = (100.0, 100.0, 100.0)     #: %  (>= 3 rows: parabolic interpolation)
    spectral_rear: Sequence[float] = (100.0, 100.0, 100.0)      #: %
    illum_front: float = 1.0      #: uniform illumination factor
    illum_rear: float = 1.0
    nx: int = 21                  #: lateral node counts of the PC3D run (2D: ny = 2)
    ny: int = 2


def calculate_photogeneration(lam: float, alpha: float, front_power: float, rear_power: float,
                              height: float, nz: int, opt: PlanarOptics):
    """Return (photoGen per area cm^-2 s^-1, G(z) on nz nodes cm^-3 s^-1).
    [VBA: Photogeneration.CalculatePhotogeneration]"""
    if opt.haze_front != 0 or opt.haze_rear != 0:
        raise NotImplementedError("diffuse (hazy) light is Gate 7")
    vgen = np.zeros(nz)
    alpha_d = alpha * height
    tf = interpolate_columns(lam, opt.spectral_lambda, opt.spectral_front) / 100
    tr = interpolate_columns(lam, opt.spectral_lambda, opt.spectral_rear) / 100
    n_xy = opt.nx * opt.ny                      # unweighted node count in saveSource / sumSource
    n_el = (opt.nx - 1) * (opt.ny - 1)          # nElementsXY
    top0 = opt.illum_front * opt.trans_front * tf * (1 - opt.haze_front) * front_power * lam / (Q * HC)
    bot0 = opt.illum_rear * opt.trans_rear * tr * (1 - opt.haze_rear) * rear_power * lam / (Q * HC)
    top_out, bot_out = top0, bot0
    # multi-pass light trapping; diffuse fluxes stay zero without haze
    save_source = 0.0
    for _ in range(MAX_PASSES):
        save_source = n_xy * (top_out + bot_out)
        if save_source == 0:
            return 0.0, vgen
        bot_in = top_out * np.exp(-alpha_d) if alpha_d < 10 else 0.0
        bot_out = bot0 + bot_in * opt.spec_ref_rear * (1 - opt.haze_rear)
        top_in = bot_out * np.exp(-alpha_d) if alpha_d < 10 else 0.0
        top_out = top0 + top_in * opt.spec_ref_front * (1 - opt.haze_front)
        sum_source = n_xy * (top_out + bot_out)
        if abs(sum_source - save_source) < SMALL_DELTA * save_source:
            break
    dz = height / (nz - 1)
    zk = dz * np.arange(nz)
    w = np.ones(nz)
    w[0] = w[-1] = 0.5
    cut = SMALL_DELTA * save_source * alpha / n_el
    photo_gen = 0.0
    for flux, depth in ((top_out, zk), (bot_out, (nz - 1 - np.arange(nz)) * dz)):
        absorb_calc = flux * (1 - np.exp(-alpha_d))          # lateral trapezoid average of a uniform flux
        photo_gen += absorb_calc
        active = np.exp(-alpha * depth) > SMALL_DELTA
        raw = np.where(active, flux * alpha * np.exp(-alpha * depth), 0.0)
        raw = np.where(raw < cut, 0.0, raw)
        absorb_sum = float((w * raw).sum() * dz)
        fine_tune = absorb_calc / absorb_sum if absorb_sum > 0 else 1.0
        vgen = vgen + np.where(active, raw * fine_tune, 0.0)
    return photo_gen, vgen


@dataclass
class SpectrumRow:
    """One row of the spectrum table."""
    lam: float        #: nm
    power: float      #: W/m^2 per bin
    alpha: float      #: cm^-1
    filter: float     #: %


def solve_generation(spectrum: Sequence[SpectrumRow], front_suns: float, rear_suns: float,
                     height: float, nz: int, opt: PlanarOptics):
    """Spectrum loop of SolveGeneration: returns (G_tot cm^-2 s^-1, G(z)).
    [VBA: Photogeneration.SolveGeneration]"""
    total = 0.0
    vgen = np.zeros(nz)
    n_max = max(range(len(spectrum)), key=lambda n: spectrum[n].lam)
    for row in spectrum[: n_max + 1]:
        f = 0.01 * row.filter
        front_power = f * front_suns * row.power / 10000
        rear_power = rear_suns * row.power / 10000
        if row.alpha * height * MAX_PASSES > SMALL_DELTA:
            g, v = calculate_photogeneration(row.lam, row.alpha, front_power, rear_power, height, nz, opt)
            total += g
            vgen = vgen + v
    return total, vgen

"""Silicon material functions and VBA numeric helpers of PC3S v1.0.  [VBA: Functions]"""
from __future__ import annotations

import math

import numpy as np

from .constants import T_OFFSET, VT300


def exp_power(x):
    """exp(x) clipped as PC3S does: 1e-100 below −300, 1e100 above 300 (arrays allowed).  [VBA: Functions.ExpPower]"""
    x = np.asarray(x)
    if not (np.iscomplexobj(x) or x.dtype == np.longdouble):
        x = x.astype(float)              # complex and long double: numerics Gate N8a (Jacobian, residual)
    out = np.exp(np.clip(x, -300.0, 300.0))
    out = np.where(x < -300, 1e-100, out)
    out = np.where(x > 300, 1e100, out)
    return out if out.ndim else float(out)


def excel_round(x, digits=0):
    """WorksheetFunction.Round: half away from zero."""
    m = 10 ** digits
    return math.floor(abs(x) * m + 0.5) / m * (1 if x >= 0 else -1)


def vba_round(x, digits=0):
    """VBA Round: banker's rounding."""
    return round(x, digits)


def si_electron_diffusivity(na, nd, vt):
    """Electron diffusivity Vt·μn, cm²/s, of the PC1D silicon mobility model at acceptor and donor densities NA, ND
    (cm⁻³, arrays allowed); majority parameters where ND > NA.  [VBA: Functions.SiElectronDiffusivity]"""
    tn = vt / VT300
    mx, b1, b2, b3, b4 = 1417.0, -0.57, -2.33, 2.4, -0.146
    na, nd = np.asarray(na, float), np.asarray(nd, float)
    maj = 60 * tn ** b1 + (mx - 60) * tn ** b2 / (1 + ((na + nd) / (9.64e16 * tn ** b3)) ** (0.664 * tn ** b4))
    mino = 160 * tn ** b1 + (mx - 160) * tn ** b2 / (1 + ((na + nd) / (5.6e16 * tn ** b3)) ** (0.647 * tn ** b4))
    return vt * np.where(nd > na, maj, mino)


def si_hole_diffusivity(na, nd, vt):
    """Hole diffusivity Vt·μp, cm²/s, of the PC1D silicon mobility model; majority parameters where NA > ND.
    [VBA: Functions.SiHoleDiffusivity]"""
    tn = vt / VT300
    mx, b1, b2, b3, b4 = 470.0, -0.57, -2.23, 2.4, -0.146
    na, nd = np.asarray(na, float), np.asarray(nd, float)
    maj = 37.4 * tn ** b1 + (mx - 37.4) * tn ** b2 / (1 + ((na + nd) / (2.82e17 * tn ** b3)) ** (0.642 * tn ** b4))
    mino = 155 * tn ** b1 + (mx - 155) * tn ** b2 / (1 + ((na + nd) / (1e17 * tn ** b3)) ** (0.9 * tn ** b4))
    return vt * np.where(na > nd, maj, mino)


def si_intrinsic(t_kelvin, ni25):
    """ni(T), cm⁻³: parabola in ln(ni) against 1/T through (200 K, 4.7e4), (298.15 K, ni25) and (400 K, 5.6e12).
    [VBA: Functions.SiIntrinsicConcentration]"""
    x1, x2, x3 = 1 / 200, 1 / (25 + T_OFFSET), 1 / 400
    y1, y2, y3 = math.log(47000.0), math.log(ni25), math.log(5600000000000.0)
    a = ((y3 - y2) * (x2 - x1) - (y2 - y1) * (x3 - x2)) / ((x3 ** 2 - x2 ** 2) * (x2 - x1) - (x2 ** 2 - x1 ** 2) * (x3 - x2))
    b = ((y2 - y1) - a * (x2 ** 2 - x1 ** 2)) / (x2 - x1)
    c = y1 - a * x1 ** 2 - b * x1
    return float(exp_power(a * (1 / t_kelvin) ** 2 + b * (1 / t_kelvin) + c))

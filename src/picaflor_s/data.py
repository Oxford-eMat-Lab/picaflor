"""Default optical tables and the table interpolation used by PC3D v1.7.

Tables are copied verbatim from GlobalVariables.InitializeAll (rLambdaAMg, rSiAlpha, rPowerAMg);
the local test suite re-parses the VBA source to prove they are identical.
"""
from __future__ import annotations

import math
from typing import Sequence

#: Wavelength grid, nm  [VBA: GlobalVariables.InitializeAll rLambdaAMg]
DEFAULT_LAMBDA_NM: tuple[float, ...] = (
    310.0, 320.0, 330.0, 340.0, 350.0, 370.0, 390.0, 410.0, 430.0, 450.0, 470.0, 490.0, 510.0,
    530.0, 550.0, 590.0, 630.0, 670.0, 710.0, 730.0, 750.0, 770.0, 790.0, 810.0, 830.0, 860.0,
    900.0, 920.0, 940.0, 960.0, 990.0, 1070.0, 1120.0, 1140.0, 1180.0, 1220.0, 1280.0, 1360.0,
    1460.0, 1540.0, 1580.0, 1610.0, 1640.0, 1740.0, 1860.0, 1960.0, 2000.0, 2060.0, 2150.0,
    2270.0, 2450.0, 2540.0, 2980.0, 3060.0, 3160.0, 3240.0, 3340.0, 3580.0, 4000.0,
)

#: Silicon absorption coefficient, cm^-1  [VBA: GlobalVariables.InitializeAll rSiAlpha]
DEFAULT_SI_ALPHA_PER_CM: tuple[float, ...] = (
    1440000.0, 1280000.0, 1170000.0, 1090000.0, 1040000.0, 697000.0, 150000.0, 67400.0,
    39200.0, 25500.0, 17200.0, 12700.0, 9700.0, 7850.0, 6390.0, 4490.0, 3270.0, 2390.0, 1780.0,
    1540.0, 1300.0, 1100.0, 927.0, 707.0, 646.0, 480.0, 306.0, 200.0, 183.0, 134.0, 79.2, 8.0,
    2.0, 1.0, 0.065, 0.0082, 0.00012, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06,
    1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06, 1e-06,
    1e-06,
)

#: AM1.5g-type spectral power per bin, W/m^2  [VBA: GlobalVariables.InitializeAll rPowerAMg]
DEFAULT_POWER_W_PER_M2: tuple[float, ...] = (
    0.72, 2.098, 4.137, 4.54, 7.8, 13.24, 14.554, 23.596, 23.964, 29.922, 31.471, 30.971,
    30.34, 30.786, 46.055, 59.071, 57.249, 54.424, 37.318, 22.895, 23.689, 19.435, 22.38,
    19.899, 23.96, 33.649, 23.915, 13.4, 5.945, 12.296, 39.5, 45.457, 5.609, 6.446, 17.074,
    22.693, 27.044, 5.102, 7.075, 15.49, 8.718, 7.067, 14.372, 16.759, 0.149, 1.452, 2.875,
    6.055, 8.367, 9.837, 3.682, 0.058, 0.478, 0.276, 0.611, 0.307, 0.644, 1.5, 1.584,
)


def interpolate_columns(x: float, xs: Sequence[float], ys: Sequence[float],
                        log: bool = False, zero: bool = False) -> float:
    """Parabolic interpolation of ys(xs) at x, exactly as Functions.InterpolateColumns.

    - If ``log``, the parabola is fitted to ln(y) and exp() is returned; ``log`` is switched off
      if a non-positive y is met while scanning the increasing part of xs.
    - Only the leading strictly increasing run of xs is used.
    - Outside the range: 0 if ``zero`` and not ``log``, else the end-point y.
    - The three fit points are chosen around the nearest midpoint, clamped to the table ends.
    - A degenerate parabola returns 0.0 (the VBA function exits with its default value).
    """
    n_values = 0
    if ys[0] <= 0:
        log = False
    for index in range(1, len(xs)):
        if xs[index] > xs[n_values]:
            n_values = index
        else:
            break
        if ys[n_values] <= 0:
            log = False
    if x < xs[0]:
        return 0.0 if (zero and not log) else float(ys[0])
    if x > xs[n_values]:
        return 0.0 if (zero and not log) else float(ys[n_values])
    # VBA uses 1-based index running 1..nValues-1; translate with k = index-1 (0-based)
    last = n_values + 1                       # nValues in VBA (1-based count)
    if last < 3:
        raise ValueError("parabolic interpolation needs >= 3 increasing points (VBA raises an index error)")
    index = 1
    while index <= last - 1:
        if x < (xs[index - 1] + xs[index]) / 2:
            break
        index += 1
    if index == 1:
        index = 2
    if index == last:
        index = last - 1
    x1, x2, x3 = xs[index - 2], xs[index - 1], xs[index]
    y1, y2, y3 = ys[index - 2], ys[index - 1], ys[index]
    if log:
        y1, y2, y3 = math.log(y1), math.log(y2), math.log(y3)
    denominator = (x1 ** 2 - x2 ** 2) * (x2 - x3) - (x2 ** 2 - x3 ** 2) * (x1 - x2)
    if denominator == 0:
        return 0.0
    a = ((x2 - x3) * (y1 - y2) - (x1 - x2) * (y2 - y3)) / denominator
    if x1 == x2:
        return 0.0
    b = ((y1 - y2) - a * (x1 ** 2 - x2 ** 2)) / (x1 - x2)
    c = y1 - b * x1 - a * x1 ** 2
    y = a * x ** 2 + b * x + c
    return math.exp(y) if log else y


def default_alpha(lambda_nm: float) -> float:
    """Si absorption coefficient (cm^-1) from the default table, log-parabolic as PC3D does for Mono."""
    return interpolate_columns(lambda_nm, DEFAULT_LAMBDA_NM, DEFAULT_SI_ALPHA_PER_CM, log=True)

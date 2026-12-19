"""Klaassen's unified mobility model for picaflor-s (opt-in, ``PC3SDevice.mobility = "Klaassen"``).

D. B. M. Klaassen, "A unified mobility model for device simulation", Solid-State Electron. 35, 953 (1992) (Part I,
model) and 961 (Part II, parameters). The mobility of each carrier follows from the ionised donor and acceptor
densities and the electron and hole densities: lattice scattering, ionised-impurity scattering with screening, the
clustering factor Z, and electron–hole scattering. Unlike PC3S's default (PC1D's mobility at the total doping), it depends on the state: on the
free-carrier densities at the node, so on injection and, with statistics or ionisation options, on those.

The parameters (``KLAASSEN1992``) and the arithmetic are those of ``picaflor.simodels.klaassen_mobility``, which picaflor has compared with Quokka3's Klaassen model; this module is its copy for picaflor-s, which imports
nothing from picaflor. Differences from that function, none of which changes a real result: arrays of any floating or
complex type are accepted (picaflor-s's Newton stage takes complex steps and evaluates residuals in long double), the
minimum of G(P) is compared on the real part, and densities of zero are handled without a warning.
"""
from __future__ import annotations

import numpy as np

KLAASSEN1992 = dict(umax_e=1414.0, umin_e=68.5, theta_e=2.285, umax_h=470.5, umin_h=44.9, theta_h=2.247,
                    nref_e=9.2e16, nref_h=2.23e17, alpha_e=0.711, alpha_h=0.719, c_e=0.21, c_h=0.5,
                    nref2_e=4e20, nref2_h=7.2e20, mr_e=1.0, mr_h=1.258, fcw=2.459, fbh=3.828,
                    r1=0.7643, r2=2.2999, r3=6.5502, r4=2.367, r5=-0.8552, r6=0.6478,
                    s1=0.89233, s2=0.41372, s3=0.19778, s4=0.28227, s5=0.005978, s6=1.80618, s7=0.72169)

_PMIN_CACHE: dict = {}


def _g(P, t, mr):
    """Klaassen Part I Eq. (9): G(P) = 1 − s1/[s2 + ((m₀/m)(T/300))^s4 P]^s3 + s5/[((m/m₀)(300/T))^s7 P]^s6."""
    k = KLAASSEN1992
    return (1 - k["s1"] / (k["s2"] + (t / 300 / mr) ** k["s4"] * P) ** k["s3"]
            + k["s5"] / ((mr * 300 / t) ** k["s7"] * P) ** k["s6"])


def _pmin(t, mr):
    """P at the minimum of G(P) (Part II §2.3: G is taken equal to its minimum value for smaller P), from dG/dP = 0 by
    bisection in log P (60 halvings of [1e-4, 1e2])."""
    key = (float(t), mr)
    if key in _PMIN_CACHE:
        return _PMIN_CACHE[key]
    k = KLAASSEN1992
    a = (t / 300 / mr) ** k["s4"]
    b = (mr * 300 / t) ** k["s7"]

    def dgdp(P):
        return (k["s1"] * k["s3"] * a * (k["s2"] + a * P) ** (-k["s3"] - 1)
                - k["s5"] * k["s6"] * b ** (-k["s6"]) * P ** (-k["s6"] - 1))
    lo, hi = -4.0, 2.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if dgdp(10.0 ** mid) < 0:
            lo = mid
        else:
            hi = mid
    _PMIN_CACHE[key] = 10.0 ** (0.5 * (lo + hi))
    return _PMIN_CACHE[key]


def mobility(na, nd, n, p, t):
    """(μ_e, μ_h) in cm²/(V s) from the ionised acceptor and donor densities and the electron and hole densities
    (cm⁻³, arrays of one shape or scalars) at the temperature t (K)."""
    k = KLAASSEN1992
    na, nd, n, p = (np.asarray(x) for x in (na, nd, n, p))

    def z(c, nn):
        pos = nn.real > 0
        zz = 1 + 1 / (k["c_" + c] + (k["nref2_" + c] / np.where(pos, nn, 1.0)) ** 2)
        return np.where(pos, zz, 1.0)

    nd_z = nd * z("e", nd)
    na_z = na * z("h", na)
    out = {}
    for c, other, opp in (("e", p, "h"), ("h", n, "e")):
        mr = k["mr_" + c]
        nsc = nd_z + na_z + other
        pcw = 3.97e13 * (1 / nsc * (t / 300) ** 3) ** (2 / 3)
        pbh = 1.36e20 / (n + p) * (mr * (t / 300) ** 2)
        P = 1 / (k["fcw"] / pcw + k["fbh"] / pbh)
        pm = _pmin(t, mr)
        G = _g(np.where(P.real >= pm, P, pm), t, mr)
        ratio = mr / k["mr_" + opp]
        F = (k["r1"] * P ** k["r6"] + k["r2"] + k["r3"] * ratio) / (P ** k["r6"] + k["r4"] + k["r5"] * ratio)
        nsceff = nd_z + G * na_z + other / F if c == "e" else na_z + G * nd_z + other / F
        umax, umin, al = k["umax_" + c], k["umin_" + c], k["alpha_" + c]
        u_n = umax ** 2 / (umax - umin) * (t / 300) ** (3 * al - 1.5)
        u_c = umin * umax / (umax - umin) * (300 / t) ** 0.5
        u_dcs = u_n * nsc / nsceff * (k["nref_" + c] / nsc) ** al + u_c * (n + p) / nsceff
        u_l = umax * (300 / t) ** k["theta_" + c]
        out[c] = 1 / (1 / u_dcs + 1 / u_l)
    return out["e"], out["h"]

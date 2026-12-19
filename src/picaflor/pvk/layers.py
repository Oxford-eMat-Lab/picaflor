"""Boundary layers of the perovskite cell: the relation between the charge stored in a layer and the potential drop
across it, and the four drops of the surface polarisation model (picaflor.pvk).

For a layer with one mobile species of density N on a fixed neutralising background (Boltzmann statistics), the charge
per unit area is Q(v) = Qs sign(v) sqrt(2 (exp(v/Vt) - v/Vt - 1)), Qs = sqrt(q N eps Vt) (Courtier et al., Eur. J. Appl.
Math. 30 (2019) 427, Eq. 3.16; Clarke et al., J. Appl. Phys. 133 (2023) 095001, Eq. 25). Positive v is accumulation,
negative v depletion."""
import numpy as np
from scipy.optimize import brentq


def _f(u):
    """exp(u) - u - 1 without cancellation for small u."""
    u = np.asarray(u, float)
    small = np.abs(u) < 1e-2
    us = np.where(small, u, 0.0)
    series = us * us * (0.5 + us * (1.0 / 6 + us * (1.0 / 24 + us * (1.0 / 120 + us * (1.0 / 720 + us / 5040)))))
    return np.where(small, series, np.expm1(np.where(small, 1.0, u)) - np.where(small, 1.0, u))


def charge_of_drop(u):
    """Dimensionless Q/Qs for a dimensionless drop u = v/Vt."""
    u = np.asarray(u, float)
    return np.sign(u) * np.sqrt(2.0 * _f(u))


def drop_of_charge(x):
    """Inverse of :func:`charge_of_drop`: the dimensionless drop u for a dimensionless charge x = Q/Qs.
    Safeguarded Newton on exp(u) - u - 1 = x^2/2 in the branch of sign(x)."""
    x = np.asarray(x, float)
    scalar = x.ndim == 0
    x = np.atleast_1d(x)
    y = 0.5 * x * x
    pos = x > 0
    s = np.sqrt(2.0 * y)
    u = np.where(pos, np.log1p(y + s), -(y + s))
    tiny = y < 1e-24
    for _ in range(200):
        f = _f(u) - y
        d = np.expm1(u)
        d = np.where(np.abs(d) < 1e-300, np.where(pos, 1e-300, -1e-300), d)
        du = -f / d
        # keep the iterate in its branch
        un = u + du
        bad = (pos & (un <= 0)) | (~pos & (un >= 0))
        un = np.where(bad, 0.5 * u, un)
        done = np.abs(un - u) <= 1e-15 * np.maximum(1.0, np.abs(un))
        u = un
        if np.all(done | tiny):
            break
    u = np.where(tiny, x, u)
    return float(u[0]) if scalar else u


def ddrop_dcharge(x):
    """du/dx of :func:`drop_of_charge` (1 at x = 0)."""
    x = np.asarray(x, float)
    u = drop_of_charge(x)
    small = np.abs(x) < 1e-6
    return np.where(small, 1.0, x / np.where(small, 1.0, np.expm1(u)))


def layer_profile(zeta, u0):
    """Potential across a boundary layer of the perovskite, relative to the bulk: g(zeta) with g'' = 1 - exp(-g),
    g(0) = u0, g -> 0 far from the interface (zeta in Debye lengths, g in thermal voltages; Courtier et al. 2019, Eq. 3.9
    with theta = g). Positive u0 is a layer depleted of vacancies. From the first integral
    ``g' = -sign(g) sqrt(2 (exp(-g) + g - 1))``, integrated in ``ln|g|`` and inverted by interpolation."""
    zeta = np.asarray(zeta, float)
    if abs(u0) < 1e-13:
        return np.zeros_like(zeta)
    t = np.linspace(0.0, np.log(abs(u0) / 1e-14), 4000)          # g = u0 exp(-t)
    g = u0 * np.exp(-t)
    if u0 > 0:
        f = np.expm1(-g) + g
        w = np.abs(g) / np.sqrt(2.0 * f)
    else:                                                        # exp(-g) may be very large: scale it out
        small = np.abs(g) < 1e-3
        gs = np.where(small, -1.0, g)
        e = np.exp(0.5 * gs)
        w = np.where(small, np.abs(g) / np.sqrt(2.0 * (np.expm1(-g) + g)),
                     np.abs(gs) * e / np.sqrt(2.0 * (1.0 + (gs - 1.0) * e * e)))
    zt = np.concatenate(([0.0], np.cumsum(0.5 * (w[1:] + w[:-1]) * np.diff(t))))
    return np.interp(zeta, zt, g, right=0.0)


def depletion_width(device, Q):
    """Equivalent width ``|Q| / (q N0)`` of the vacancy-depleted layer (cm): at the ETL side for Q > 0, the HTL side for Q < 0."""
    from .device import Q_E
    return abs(Q) / (Q_E * device.absorber.vacancy_density)


def drops(device, Q):
    """The four potential drops V1..V4 (V) in the direction ETL to HTL for the charge Q (C/cm2) of the right-hand
    boundary layer of the perovskite: ETL layer, perovskite left, perovskite right, HTL layer."""
    x = Q / device.Qs
    vt = device.Vt
    return vt * np.array([-drop_of_charge(-device.omega_E * x), -drop_of_charge(-x),
                          drop_of_charge(x), -drop_of_charge(-device.omega_H * x)])


def dsum_drops_dQ(device, Q):
    """d(V1 + V2 + V3 + V4)/dQ, V cm2/C."""
    x = Q / device.Qs
    oe, oh = device.omega_E, device.omega_H
    s = oe * ddrop_dcharge(-oe * x) + ddrop_dcharge(-x) + ddrop_dcharge(x) + oh * ddrop_dcharge(-oh * x)
    return device.Vt * float(s) / device.Qs


def stabilised_charge(device, V):
    """The charge Q at which the bulk is field-free at the voltage V: V1 + V2 + V3 + V4 = Vbi - V."""
    target = device.Vbi - V

    def f(x):
        return float(np.sum(drops(device, x * device.Qs))) - target
    if abs(target) < 1e-15:
        return 0.0
    lo, hi = (0.0, 1.0) if target > 0 else (-1.0, 0.0)
    for _ in range(200):
        if f(lo) * f(hi) <= 0:
            break
        if target > 0:
            hi *= 2.0
        else:
            lo *= 2.0
    else:
        raise RuntimeError("stabilised_charge: no bracket found")
    return brentq(f, lo, hi, xtol=1e-15, rtol=1e-14) * device.Qs

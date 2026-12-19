"""Node fields of a solved PC3S state that PC3S computes for its plots: current density (with or without the Gamma
correction), the Gamma correction itself, Q-gamma, the electric field and the top/bottom z currents.

They change no solver output; they match PC3S v1.0 in Excel. Indices here are 0-based (VBA's minus
one); `carrier` is HOLES (1) or ELECTRONS (2), `axis` 1, 2, 3 (x, y, z) or 4 (magnitude).

[VBA: Calculations.CalculateGamma; Functions.CurrentDensity / Qgamma / ElectricField / TopCurrent / BottomCurrent]
"""
from __future__ import annotations

import math

import numpy as np

from .constants import BIPOLAR, ELECTRONS, FLATBAND, FLOATING, GROOVES, HOLES, INVERTED, LATERAL, NTYPE, PLANAR, \
    PTYPE, PYRAMIDS, Q

X_AXIS, Y_AXIS, Z_AXIS, VECTOR = 1, 2, 3, 4


def _near(s, i, j, k):
    """Near-node indices of CurrentDensity/ElectricField: out-of-volume nodes repositioned onto the boundaries (no
    symmetry), void nodes back onto the surface."""
    nl = i if i == 0 else i - 1
    nr = i if i == s.nx - 1 else i + 1
    nre = j if j == 0 else j - 1
    nf = j if j == s.ny - 1 else j + 1
    nt = k if k == 0 else k - 1
    nb = k if k == s.nz - 1 else k + 1
    if k == s.ks[i, j]:
        nt = k
        I, J = i + 1, j + 1
        if s.tex == GROOVES:
            nr = i
        elif s.tex == PYRAMIDS:
            if J >= s.ny - I + 1:
                nr = i
            if J <= s.ny - I + 1:
                nre = j
        elif s.tex == INVERTED:
            if J >= I:
                nr = i
            if J <= I:
                nre = j
    return nl, nr, nre, nf, nt, nb


def current_density(s, gamma, carrier, axis, i, j, k, grad_gamma=None):
    """Current density (A/cm²) of ``carrier`` at node (i, j, k) along ``axis`` (or its magnitude), Gamma-corrected
    when ``gamma`` is True with ``grad_gamma`` = (3, nx, ny, nz) from :func:`calculate_gamma`.
    [VBA: Functions.CurrentDensity]"""
    if k < s.ks[i, j]:
        return 0.0
    nl, nr, nre, nf, nt, nb = _near(s, i, j, k)
    S = s.sigp if carrier == HOLES else s.sign
    P = s.phip if carrier == HOLES else s.phin
    c = S[i, j, k]
    jx = (S[nl, j, k] * c * (P[nl, j, k] - P[i, j, k]) + S[nr, j, k] * c * (P[i, j, k] - P[nr, j, k])) / (2 * s.dx)
    jy = (S[i, nre, k] * c * (P[i, nre, k] - P[i, j, k]) + S[i, nf, k] * c * (P[i, j, k] - P[i, nf, k])) / (2 * s.dy)
    jz = (S[i, j, nt] * c * (P[i, j, nt] - P[i, j, k]) + S[i, j, nb] * c * (P[i, j, k] - P[i, j, nb])) / (2 * s.dz)
    if nl == i or nr == i:
        jx = 2 * jx
    if nre == j or nf == j:
        jy = 2 * jy
    if nt == k or nb == k:
        jz = 2 * jz
    if gamma:
        jx = jx - grad_gamma[0, i, j, k]
        jy = jy - grad_gamma[1, i, j, k]
        jz = jz - grad_gamma[2, i, j, k]
    if axis == X_AXIS:
        return float(jx)
    if axis == Y_AXIS:
        return float(jy)
    if axis == Z_AXIS:
        return float(jz)
    return math.sqrt(jx ** 2 + jy ** 2 + jz ** 2)


def electric_field(s, axis, i, j, k):
    """Electric field −∇ψ (V/cm) at node (i, j, k) along ``axis`` (or its magnitude).  [VBA: Functions.ElectricField]"""
    if k < s.ks[i, j]:
        return 0.0
    nl, nr, nre, nf, nt, nb = _near(s, i, j, k)
    p = s.psi
    ex = ((p[nl, j, k] - p[i, j, k]) + (p[i, j, k] - p[nr, j, k])) / (2 * s.dx)
    ey = ((p[i, nre, k] - p[i, j, k]) + (p[i, j, k] - p[i, nf, k])) / (2 * s.dy)
    ez = ((p[i, j, nt] - p[i, j, k]) + (p[i, j, k] - p[i, j, nb])) / (2 * s.dz)
    if nl == i or nr == i:
        ex = 2 * ex
    if nre == j or nf == j:
        ey = 2 * ey
    if nt == k or nb == k:
        ez = 2 * ez
    return float({X_AXIS: ex, Y_AXIS: ey, Z_AXIS: ez}.get(axis, math.sqrt(ex ** 2 + ey ** 2 + ez ** 2)))


def _contact(s, carrier, i, j, k):
    """[VBA: Functions.Contact] for the solver's current mode."""
    mode = s.mode
    own = PTYPE if carrier == HOLES else NTYPE
    if mode == BIPOLAR:
        if k == s.nz - 1 and s.bg_type == own:
            return True
        if k == s.ks[i, j] and s.bg_type != own:
            return True
    elif mode == FLOATING:
        if k == s.nz - 1:
            return True
    elif mode == LATERAL:
        if i == 0 or i == s.nx - 1:
            return True
    return False


def qgamma(s, carrier, i, j, k):
    """Residual (A/cm³) of the discrete continuity equation of ``carrier`` at node (i, j, k): the error between the
    local G − R and the divergence of the approximate current; zero on the top and bottom planes, in the void and at
    contacts.  [VBA: Functions.Qgamma]"""
    if carrier not in (HOLES, ELECTRONS):
        return 0.0
    if k == 0 or k == s.nz - 1 or k < s.ks[i, j] or _contact(s, carrier, i, j, k):
        return 0.0
    nl = i + 1 if i == 0 else i - 1
    nr = i - 1 if i == s.nx - 1 else i + 1
    nre = j + 1 if j == 0 else j - 1
    nf = j - 1 if j == s.ny - 1 else j + 1
    nb = k - 1 if k == s.nz - 1 else k + 1
    gr = s.generation[i, j, k] - s.R[i, j, k]
    if k == s.ks[i, j]:
        nt = k
        nb_ = [nl + 1, nr + 1, nre + 1, nf + 1]
        vf = s._volume_fraction(i + 1, j + 1, nb_)
        nl, nr, nre, nf = (v - 1 for v in nb_)
        surf = s.sR[i, j] / (s.dz * s.cos)
    else:
        nt = k - 1
        vf = 1.0
        surf = 0.0
    S = s.sigp if carrier == HOLES else s.sign
    P = s.phip if carrier == HOLES else s.phin
    div = -S[i, j, k] * (s.k2x * S[nl, j, k] * (P[nl, j, k] - P[i, j, k]) + s.k2x * S[nr, j, k] * (P[nr, j, k] - P[i, j, k])
                         + s.k2y * S[i, nre, k] * (P[i, nre, k] - P[i, j, k]) + s.k2y * S[i, nf, k] * (P[i, nf, k] - P[i, j, k])
                         + s.k2z * S[i, j, nt] * (P[i, j, nt] - P[i, j, k]) + s.k2z * S[i, j, nb] * (P[i, j, nb] - P[i, j, k]))
    if carrier == HOLES:
        return float(div - Q * gr * vf + Q * surf)
    return float(div + Q * gr * vf - Q * surf)


def _z_current(s, carrier, k):
    tot = 0.0
    for i in range(s.nx):
        for j in range(s.ny):
            f = 1.0
            if i == 0 or i == s.nx - 1:
                f = f / 2
            if j == 0 or j == s.ny - 1:
                f = f / 2
            tot += f * current_density(s, False, carrier, Z_AXIS, i, j, k)
    return tot / (s.nx - 1) / (s.ny - 1)


def top_current(s, carrier):
    """Mean z current density (A/cm²) of ``carrier`` through the top plane k = 0, without Gamma correction.
    [VBA: Functions.TopCurrent]"""
    return _z_current(s, carrier, 0)


def bottom_current(s, carrier):
    """Mean z current density (A/cm²) of ``carrier`` through the bottom plane, without Gamma correction.
    [VBA: Functions.BottomCurrent]"""
    return _z_current(s, carrier, s.nz - 1)


def _transform(a, b, c, v):
    """MTrans3Dback(MMult3D(c, MTrans3Drp(MMult3D(b, MTrans3Drc(MMult3D(a, v)))))) = Σ a[r,i] b[s,j] c[t,k] v[i,j,k]."""
    return np.einsum("ri,sj,tk,ijk->rst", a, b, c, v)


def calculate_gamma(s, carrier, result):
    """The Gamma correction of ``carrier``'s current: (Γ (nx, ny, nz), ∇Γ (3, nx, ny, nz)) for the state of the solve
    whose :class:`SolveResult` is ``result`` (its totals are used); zeros in Lateral mode, as PC3S returns.
    [VBA: Calculations.CalculateGamma]"""
    shp = (s.nx, s.ny, s.nz)
    if s.mode == LATERAL or carrier not in (HOLES, ELECTRONS):
        return np.zeros(shp), np.zeros((3,) + shp)
    vq = np.zeros(shp)
    for i in range(s.nx):
        for j in range(s.ny):
            for k in range(s.ks[i, j], s.nz):
                vq[i, j, k] = qgamma(s, carrier, i, j, k)
    fq = _transform(s.r2fX, s.r2fY, s.r2fZ, vq)
    fg = np.zeros_like(fq)
    pos = s.kmnp2 > 0
    fg[pos] = -fq[pos] / s.kmnp2[pos]
    gamma = _transform(s.f2rX, s.f2rY, s.f2rZ, fg)
    grad = np.stack([_transform(s.f2gX, s.f2rY, s.f2rZ, fg), _transform(s.f2rX, s.f2gY, s.f2rZ, fg),
                     _transform(s.f2rX, s.f2rY, s.f2gZ, fg)])
    jtop, jbot = top_current(s, carrier), bottom_current(s, carrier)
    if s.tex == PLANAR:
        srec = result.surface_recombination
    elif s.tex == GROOVES:
        srec = 0.5 * s.sR[0, 0] / s.cos / (s.nx - 1)
    else:
        srec = 0.25 * s.sR[0, 0] / s.cos / ((s.nx - 1) * (s.ny - 1))
    H, gr = s.H, result.total_generation - result.total_recombination
    if carrier == HOLES:
        g1 = H * (jtop + Q * srec)
        if s.mode == BIPOLAR and s.bg_type == NTYPE:
            g1 = g1 + H * Q * gr
        g2 = H * jbot - g1
        if s.mode in (FLOATING, FLATBAND) or (s.mode == BIPOLAR and s.bg_type == PTYPE):
            g2 = g2 - H * Q * gr
    else:
        g1 = H * (jtop - Q * srec)
        if s.mode == BIPOLAR and s.bg_type == PTYPE:
            g1 = g1 - H * Q * gr
        g2 = H * jbot - g1
        if s.mode in (FLOATING, FLATBAND) or (s.mode == BIPOLAR and s.bg_type == NTYPE):
            g2 = g2 + H * Q * gr
    zf = np.arange(s.nz) / (s.nz - 1)
    gamma = gamma + (g1 * zf + 0.5 * g2 * zf ** 2)[None, None, :]
    grad[2] = grad[2] + (g1 / H + g2 * zf / H)[None, None, :]
    return gamma, grad

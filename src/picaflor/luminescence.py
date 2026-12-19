"""Luminescence (PL/EL spectra and images) from converged picaflor solutions.

Post-processing only; no solver changes.

Reciprocity (Rau 2007; Donolato): the photon flux escaping through a side, per wavelength and unit area, is

    φ(λ) = φ_bb(λ) · (1/A) ∫ K(λ, r) · (exp(Δη(r)/kT) − 1) dV,

with K(λ, r) the generation at r per unit incident photon flux at λ from that side (picaflor's own optics, the call the
Accurate EQE makes, including the spectrum table's optical-filter column), Δη = Vt·ln(n·p/n_i,eff²) from the converged
Γ field, and φ_bb(λ) = 2πc/λ⁴/(exp(hc/λkT) − 1) the hemispherical blackbody photon flux. Images integrate the same
integrand over z only, at each lateral node (lateral photon spreading in the wafer is neglected).

Emission bookkeeping (and the optional photon-recycling factor): the spontaneous emission at a node is the electrical
model's radiative rate R_rad = B·(np − n_i,eff²), spread over λ as s(λ) ∝ α(λ)·φ_bb(λ) (van Roosbroeck–Shockley shape,
constant refractive index); the escape probabilities are f(λ, r) = K(λ, r)/(4·n_r²·α(λ)), and the rest is reabsorbed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .data import interpolate_columns
from .device import surface_average
from .units import HC, Q

H_PLANCK = 6.62607015e-34            #: J s
C_CM = 2.99792458e10                 #: cm/s
K_B_EV = 8.617333262e-5
N_R = 3.6                            #: Si refractive index near the band edge (constant over the emission band)


def bb_flux(lam_nm, vt):
    """Hemispherical blackbody photon flux per nm, photons/(cm² s nm), at thermal voltage vt (kT/q)."""
    lam = np.asarray(lam_nm, float) * 1e-7                   # cm
    e_over_kt = (HC / (np.asarray(lam_nm, float))) / vt        # HC in eV·nm (units.HC), /vt -> E/kT
    return 2 * math.pi * C_CM / lam ** 4 / np.expm1(e_over_kt) * 1e-7


def _alpha(dev, lam):
    sp = dev.spectrum
    return interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)


def _filter(dev, lam):
    sp = dev.spectrum
    return 0.01 * interpolate_columns(lam, sp[:, 0], sp[:, 3])


def escape_kernel(sim, lam, side="front"):
    """K(λ, nodes) in cm⁻¹ per unit incident photon flux (cm⁻² s⁻¹), shape of sim.gen; the EQE's optics call."""
    small = 0.001
    fp, rp = (small, 0.0) if side == "front" else (0.0, small)
    avg = surface_average(sim.front_illum if side == "front" else sim.rear_illum)
    flux = (fp + rp) * avg * lam / (Q * HC)
    alpha = _alpha(sim.dev, lam)
    photo, gen = sim.optics.calculate(lam, alpha, fp, rp, sim.front_illum, sim.rear_illum)
    return gen * _filter(sim.dev, lam) / flux


def _lam_weights(lam):
    """Trapezoid weights (nm) on a wavelength grid; 1 for a single wavelength."""
    lam = np.asarray(lam, float)
    if len(lam) == 1:
        return np.ones(1)
    d = np.diff(lam)
    w = np.zeros(len(lam))
    w[:-1] += d / 2
    w[1:] += d / 2
    return w


def _trap_w(n):
    w = np.ones(n)
    w[[0, -1]] = 0.5
    return w / (n - 1)


def _ni2_nodes(sim, gamma):
    b = sim.solver.bulk
    if b is not None and b.bgn_on:
        return b.nie2(gamma)
    return sim.solver.eq.ni ** 2 + 0 * gamma


def delta_eta_factor(sim, result):
    """exp(Δη/kT) − 1 on the nodes of a converged result (2D: (nx, nz); 3D: (nx, ny, nz))."""
    e = sim.solver.eq
    g = np.asarray(result.gamma, float)
    return (e.p0 + g) * (e.n0 + g) / _ni2_nodes(sim, g) - 1.0


def _as3d(sim, a):
    a = np.asarray(a, float)
    return a if a.ndim == 3 else a[:, None, :]


def _kernel3d(sim, k):
    """Optics node fields are (nx, ny, nz) even in 2D (ny = 2, identical rows); use row 0 in 2D."""
    return k if sim.b3d else k[:, :1, :]


@dataclass
class Spectrum:
    lam: np.ndarray            #: nm
    flux: np.ndarray           #: photons/(cm² s nm), area average
    image: np.ndarray          #: per wavelength, (nλ, nx[, ny]) photons/(cm² s nm) at each lateral node


def spectrum(sim, result, lams, side="front"):
    """Escaping luminescence spectrum (area average) and its laterally resolved per-wavelength images."""
    fac = _as3d(sim, delta_eta_factor(sim, result))
    H = sim.dev.height
    wz = _trap_w(fac.shape[2]) * H
    nx, ny = fac.shape[0], fac.shape[1]
    wx, wy = _trap_w(nx) * (nx - 1), (_trap_w(ny) * (ny - 1) if ny > 1 else np.ones(1))
    vt = sim.solver.eq.vt
    flux, imgs = [], []
    for lam in lams:
        k = _kernel3d(sim, escape_kernel(sim, lam, side))
        col = (k * fac * wz[None, None, :]).sum(-1) * bb_flux(lam, vt)          # (nx, ny) per lateral node
        avg = float((wx[:, None] * wy[None, :] * col).sum()) / ((nx - 1) * (max(ny - 1, 1)))
        flux.append(avg)
        imgs.append(col if sim.b3d else col[:, 0])
    return Spectrum(np.asarray(lams, float), np.asarray(flux), np.asarray(imgs))


def image(sim, result, lams, response=None, side="front"):
    """Luminescence image: Σ over the wavelength grid (trapezoid) of response(λ)·per-node spectral flux.
    response: callable λ -> weight (camera QE × filter), default 1."""
    sp = spectrum(sim, result, lams, side)
    r = np.array([1.0 if response is None else float(response(l)) for l in sp.lam])
    w = _lam_weights(sp.lam)
    img = np.tensordot(r * w, sp.image, axes=(0, 0))
    total = float(np.dot(r * w, sp.flux))
    return img, total, sp


# ------------------------------------------------------------------ emission bookkeeping and photon recycling
def emission_balance(sim, result, lams):
    """Photon bookkeeping with photon recycling off. Returns dict with R_rad·H (area average, cm⁻² s⁻¹), escaped
    front, escaped rear, reabsorbed, and the largest f_front + f_rear found."""
    b = sim.solver.bulk
    if b is None or b.physics.radiative == "off":
        raise ValueError("emission bookkeeping needs a radiative model (Physics.radiative)")
    g = _as3d(sim, result.gamma)
    e = sim.solver.eq
    n, p = e.n0 + g, e.p0 + g
    ph = b.physics
    from .simodels import b_low, b_rel
    bl = ph.b_scale * b_low(b.t, ph.b_low)
    rrad = bl * (b_rel(n, p, b.t) if ph.radiative == "altermatt2005" else 1.0) * (n * p - b.nie2(g))
    H = sim.dev.height
    nx, ny, nz = g.shape
    wz = _trap_w(nz) * H
    wx, wy = _trap_w(nx) * (nx - 1), (_trap_w(ny) * (ny - 1) if ny > 1 else np.ones(1))
    wl = wx[:, None, None] * wy[None, :, None] * wz[None, None, :] / ((nx - 1) * max(ny - 1, 1))
    vt = e.vt
    lam = np.asarray(lams, float)
    alpha = np.array([_alpha(sim.dev, l) for l in lam])
    shape = alpha * bb_flux(lam, vt)
    dl = _lam_weights(lam)
    s = shape * dl / float((shape * dl).sum())                       # emission spectrum weights, sum 1
    esc_f = esc_r = 0.0
    fmax = 0.0
    for kk, l in enumerate(lam):
        kf = _kernel3d(sim, escape_kernel(sim, l, "front")) / (4 * N_R ** 2 * alpha[kk])
        kr = _kernel3d(sim, escape_kernel(sim, l, "rear")) / (4 * N_R ** 2 * alpha[kk])
        fmax = max(fmax, float((kf + kr).max()))
        esc_f += s[kk] * float((wl * rrad * kf).sum())
        esc_r += s[kk] * float((wl * rrad * kr).sum())
    total = float((wl * rrad).sum())
    return {"R_rad": total, "escaped_front": esc_f, "escaped_rear": esc_r, "reabsorbed": total - esc_f - esc_r,
            "max_f_escape": fmax}


def photon_recycling_factor(sim, result, lams):
    """R_rad-weighted reabsorbed fraction f_PR; Physics(b_scale = 1 − f_PR) is the effective radiative rate."""
    bal = emission_balance(sim, result, lams)
    return bal["reabsorbed"] / bal["R_rad"]

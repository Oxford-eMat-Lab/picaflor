"""User-defined photogeneration: G(z) in 1D or G(x, z) in 2D, replacing picaflor's optics in the electrical
solve. This lets a comparison with Quokka3 ("defined-generation" mode) isolate the electrical solver.

Mapping onto PC3D's nodes (`projection`):

- "spectral" (default): the depth profile, taken as piecewise linear on its own grid, is projected
  exactly onto PC3D's cosine basis cos(pπz/H), p = 0..Mz (analytic integrals), and the node values are the truncated
  series at the nodes, so the solver's DCT-I (r2f) recovers exactly those coefficients. A steep near-surface profile is
  then represented without the node-sampling error of the linear mapping (up to 0.6 % in the
  collected current at 20-160 harmonics, against 1e-4 to 4e-6 with the projection);
- "linear": the profile is interpolated linearly onto the node positions (z_k = k·H/Mz);
- in 2D G(x, z) the lateral direction is interpolated linearly onto x_i = i·W/Mx; in 3D the profile is used for
  every y;
- with `conserve=True` (default) the node field is then scaled so that its trapezoid integral, the one PC3D uses for
  G_tot and R_tot (Functions.VolumeAverage × H), equals the integral of the profile on its own grid (trapezoid in z,
  and x-average in 2D). Both codes then see the same total generation, as PC3D's own optics guarantee for its
  photoGen (Photogeneration.CalculatePhotogeneration rescaling);
- with `conserve=False` the interpolated node values are used as they are and G_tot is their trapezoid integral.

The profile grid must cover [0, H] in depth (and [0, W] laterally in 2D).
Saved in the device file as picaflor.Generation.* lines (ignored by PC3D).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

KEY_PREFIX = "picaflor.Generation."


def _trap_weights(n):
    w = np.ones(n)
    w[[0, -1]] = 0.5
    return w


@dataclass(frozen=True)
class UserGeneration:
    z_um: tuple                       #: depth positions from the front surface, µm (increasing)
    g: tuple                          #: cm^-3 s^-1; 1D: len(z); 2D: row-major [ix, iz], len(x)·len(z)
    x_um: Optional[tuple] = None      #: lateral positions, µm (2D profile); None for G(z)
    conserve: bool = True
    projection: str = "spectral"      #: "spectral" or "linear" (see module docstring)
    optics: object = field(default=None, compare=False, repr=False)   #: the Text-Z optics this profile came from (None for a profile given by the user); not saved

    def __post_init__(self):
        object.__setattr__(self, "z_um", tuple(float(v) for v in self.z_um))
        object.__setattr__(self, "g", tuple(float(v) for v in np.asarray(self.g, float).ravel()))
        if self.x_um is not None:
            object.__setattr__(self, "x_um", tuple(float(v) for v in self.x_um))
        nz = len(self.z_um)
        nx = 1 if self.x_um is None else len(self.x_um)
        if len(self.g) != nx * nz:
            raise ValueError(f"generation table has {len(self.g)} values, expected {nx}×{nz}")
        if np.any(np.diff(self.z_um) <= 0) or (self.x_um is not None and np.any(np.diff(self.x_um) <= 0)):
            raise ValueError("generation grid must be strictly increasing")

    # ------------------------------------------------------------------ constructors
    @classmethod
    def uniform(cls, g, height_um):
        return cls(z_um=(0.0, float(height_um)), g=(float(g), float(g)))

    @property
    def table(self) -> np.ndarray:
        """(nx, nz) array (nx = 1 for G(z))."""
        nx = 1 if self.x_um is None else len(self.x_um)
        return np.asarray(self.g, float).reshape(nx, len(self.z_um))

    def profile_integral(self, width_cm: float, height_cm: float) -> float:
        """∫ G dz (cm^-2 s^-1) on the profile's own grid; in 2D averaged over x (trapezoid) across [0, W]."""
        z = np.asarray(self.z_um) * 1e-4
        self._check_cover(width_cm, height_cm)
        per_x = np.trapezoid(self.table, z, axis=1)
        if self.x_um is None:
            return float(per_x[0])
        x = np.asarray(self.x_um) * 1e-4
        return float(np.trapezoid(per_x, x) / (x[-1] - x[0]))

    def _check_cover(self, width_cm, height_cm):
        z = np.asarray(self.z_um) * 1e-4
        if z[0] > 1e-12 or z[-1] < height_cm * (1 - 1e-12):
            raise ValueError(f"generation profile covers {z[0]*1e4:g}–{z[-1]*1e4:g} µm, device is 0–{height_cm*1e4:g} µm")
        if self.x_um is not None:
            x = np.asarray(self.x_um) * 1e-4
            if x[0] > 1e-12 or x[-1] < width_cm * (1 - 1e-12):
                raise ValueError("2D generation profile must cover the device width")

    def nodes(self, width_cm, height_cm, nx, ny, nz):
        """(G_tot per area, G on the (nx, ny, nz) solver nodes)."""
        self._check_cover(width_cm, height_cm)
        zn = np.arange(nz) * height_cm / (nz - 1) * 1e4           # µm
        tab = self.table
        if self.projection == "spectral":
            from . import fourier as fz
            coef = np.array([cosine_coefficients(self.z_um, row, height_cm * 1e4, nz - 1) for row in tab])
            gz = coef @ fz.f2r(nz - 1).T                                       # (n_profile_x, nz)
        elif self.projection == "linear":
            gz = np.array([np.interp(zn, self.z_um, row) for row in tab])      # (n_profile_x, nz)
        else:
            raise ValueError(f"unknown projection {self.projection!r}")
        if self.x_um is None:
            g2 = np.repeat(gz, nx, axis=0)
        else:
            xn = np.arange(nx) * width_cm / (nx - 1) * 1e4
            g2 = np.array([np.interp(xn, self.x_um, gz[:, k]) for k in range(nz)]).T   # (nx, nz)
        g3 = np.repeat(g2[:, None, :], ny, axis=1)
        wx, wy, wz = _trap_weights(nx), _trap_weights(ny), _trap_weights(nz)
        avg = float(np.einsum("i,j,k,ijk->", wx, wy, wz, g3)) / ((nx - 1) * max(ny - 1, 1) * (nz - 1))
        node_total = avg * height_cm
        if self.conserve:
            target = self.profile_integral(width_cm, height_cm)
            if node_total > 0:
                g3 = g3 * (target / node_total)
            return target, g3
        return node_total, g3

    # ------------------------------------------------------------------ device-file keys
    def to_kv(self) -> dict:
        kv = {KEY_PREFIX + "Z_um": ",".join(repr(v) for v in self.z_um),
              KEY_PREFIX + "G": ",".join(repr(v) for v in self.g),
              KEY_PREFIX + "Conserve": "1" if self.conserve else "0",
              KEY_PREFIX + "Projection": self.projection}
        if self.x_um is not None:
            kv[KEY_PREFIX + "X_um"] = ",".join(repr(v) for v in self.x_um)
        return kv

    @classmethod
    def from_kv(cls, kv: dict):
        if KEY_PREFIX + "G" not in kv:
            return None
        nums = lambda k: tuple(float(v) for v in kv[k].split(",") if v.strip() != "")
        x = nums(KEY_PREFIX + "X_um") if KEY_PREFIX + "X_um" in kv else None
        return cls(z_um=nums(KEY_PREFIX + "Z_um"), g=nums(KEY_PREFIX + "G"), x_um=x,
                   conserve=kv.get(KEY_PREFIX + "Conserve", "1").strip() != "0",
                   projection=kv.get(KEY_PREFIX + "Projection", "spectral").strip())


def cosine_coefficients(z_um, g, height_um, m):
    """Coefficients c_p (p = 0..m) of the cosine series of a piecewise-linear profile g(z) on [0, H] in PC3D's DCT-I
    convention, g(z) ≈ Σ c_p cos(pπz/H): c_0 = (1/H)∫g, c_p = (2/H)∫g cos(pπz/H) for 0 < p < m, c_m = (1/H)∫g cos(mπz/H).
    Integrals are exact for the piecewise-linear profile (π = PC3D's truncated value, as the solver's basis)."""
    from .units import PI
    z = np.asarray(z_um, float) * 1e-4
    g = np.asarray(g, float)
    H = height_um * 1e-4
    keep = z <= H * (1 + 1e-12)
    z, g = z[keep], g[keep]
    if z[-1] < H:
        z = np.append(z, H)
        g = np.append(g, g[-1])
    z0, z1, g0, g1 = z[:-1], z[1:], g[:-1], g[1:]
    slope = (g1 - g0) / (z1 - z0)
    out = np.zeros(m + 1)
    out[0] = np.sum((g0 + g1) / 2 * (z1 - z0)) / H
    for p in range(1, m + 1):
        k = p * PI / H
        # ∫ (g0 + s (z - z0)) cos(kz) dz = [ (g0 + s (z - z0)) sin(kz)/k + s cos(kz)/k² ]
        f = lambda zz, gg: gg * np.sin(k * zz) / k + slope * np.cos(k * zz) / k ** 2
        val = np.sum(f(z1, g1) - f(z0, g0)) / H
        out[p] = val if p == m else 2 * val
    return out


def beer_lambert_profile(dev, n_points: int = 241, rear_reflectance: float = 0.9, suns: float | None = None):
    """A synthetic, laterally uniform G(z) for code-to-code comparisons: planar two-pass Beer–Lambert
    absorption of the device's spectrum table (λ, W/m² per bin, α) through the front spectral transmission column,
    G(z) = Σ_λ Φ_λ T_f(λ) α [exp(-αz) + R_b exp(-α(2H - z))], on a grid refined towards the front.
    It is an input shared by both codes, not a model of the device's optics."""
    from .data import interpolate_columns
    from .units import HC, Q
    H_um = float(dev.height_um)
    H = H_um * 1e-4
    suns = dev.illumination.front_suns if suns is None else suns
    z_um = np.unique(np.concatenate([[0.0], np.geomspace(1e-3, H_um, n_points - 1), [H_um]]))
    z = z_um * 1e-4
    g = np.zeros_like(z)
    sp = dev.spectrum
    n_max = int(np.argmax(sp[:, 0]))
    for k in range(n_max + 1):
        lam, power, alpha, filt = sp[k]
        if power <= 0 or alpha <= 0:
            continue
        t = interpolate_columns(lam, dev.spectral[:, 0], dev.spectral[:, 1]) / 100
        flux = suns * 0.01 * filt * power / 10000 * lam / (Q * HC) * t
        g += flux * alpha * (np.exp(-alpha * z) + rear_reflectance * np.exp(-alpha * (2 * H - z)))
    return UserGeneration(z_um=tuple(z_um), g=tuple(g))

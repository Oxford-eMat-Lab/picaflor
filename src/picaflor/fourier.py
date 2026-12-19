"""Fourier machinery of PC3D along one axis (spec §6–7).

PC3D uses a DCT-I on M+1 evenly spaced nodes that include both ends, with the truncated π of
GlobalVariables.Pi (decision D2).  The inverse is the numerical matrix inverse, as in
Calculations.CalculateTransforms (Application.MInverse).
"""
from __future__ import annotations

import numpy as np

from .units import PI


def sinh_c(x):
    """Sinh with the argument clamped to ±100.  [VBA: Functions.Sinh]"""
    x = np.clip(x, -100.0, 100.0)
    return (np.exp(x) - np.exp(-x)) / 2


def cosh_c(x):
    """Cosh with the argument clamped to ±100.  [VBA: Functions.Cosh]"""
    x = np.clip(x, -100.0, 100.0)
    return (np.exp(x) + np.exp(-x)) / 2


def node_positions(m: int, length: float) -> np.ndarray:
    """x_i = L·(i−1)/(N−1) for i = 1..N, N = M+1.  [VBA: Calculations.CalculateSinhTerms]"""
    return length * np.arange(m + 1) / m


def f2r(m: int) -> np.ndarray:
    """Harmonic -> real matrix, f2r[i, p] = cos(π·p·i/M).  [VBA: Calculations.CalculateTransforms]"""
    i = np.arange(m + 1)
    return np.cos(PI * np.outer(i, i) / m)


def r2f(m: int) -> np.ndarray:
    """Real -> harmonic matrix, the matrix inverse of f2r.  [VBA: Calculations.CalculateTransforms]"""
    return np.linalg.inv(f2r(m))


def sin_terms(m: int, length: float) -> np.ndarray:
    """Low-pass-filtered derivative matrix: (pπ/L)·sin(pπx/L)·sinc(p), sinc = sin(πp/M)/(πp/M); column p=0 is 0.
    [VBA: Calculations.CalculateSinTerms]"""
    x = node_positions(m, length)
    out = np.zeros((m + 1, m + 1))
    for p in range(1, m + 1):
        out[:, p] = (p * PI / length) * np.sin(p * PI * x / length) * np.sin(p * PI / m) / (p * PI / m)
    return out


def depth_terms(k: float, height: float, z: np.ndarray):
    """sinh/cosh depth functions of one lateral mode with decay constant k.
    Returns (SA, SB, CA, CB): SA = sinh(k(H−z))/sinh(kH), SB = sinh(kz)/sinh(kH),
    CA = k·cosh(k(H−z))/sinh(kH), CB = k·cosh(kz)/sinh(kH); for k = 0: (H−z)/H, z/H, 1/H, 1/H.
    [VBA: Calculations.CalculateSinhTerms; Calculations.CalculateCoshTerms]"""
    if k > 0:
        s = sinh_c(k * height)
        return (sinh_c(k * (height - z)) / s, sinh_c(k * z) / s,
                k * cosh_c(k * (height - z)) / s, k * cosh_c(k * z) / s)
    return ((height - z) / height, z / height,
            np.full_like(z, 1 / height), np.full_like(z, 1 / height))

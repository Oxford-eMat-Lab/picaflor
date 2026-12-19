"""Injection-dependent skin J0 and surface SRH (opt-in).

`SkinLaws.from_physics(physics)` is None unless a `Physics.skin_*` switch is set, and the solvers then run PC3D's
code unchanged. Otherwise, at a skin node with excess density Γ:

    R_s = J01·F(x)·(exp(V/Vt) − 1)/q + J02·(...) + Gsh·V/q            (PC3D's law, J01 scaled by F)
        + (n·p − n_i,eff²) / ((n + n_i,eff)/S_p0 + (p + n_i,eff)/S_n0)   (surface SRH, mid-gap)

on the selected nodes (`skin_j0_apply`: nodes without a contact, or all). x is Γ (F linear in ln Γ) or the local
splitting V (F linear in V). F is held constant beyond the table's ends. n_i,eff² is the value the J01 law uses.

With a fixed charge Q_f (`Physics.skin_charge_*`) the surface densities are
those at the surface of a space-charge region in quasi-equilibrium (Girisch et al. 1988; Aberle et al. 1992):
n_s = n e^u, p_s = p e^{−u}, u = ψ_s/V_t from Gauss's law
Q_f = sign(u)·√(2ε V_t/q)·√(p·φ(−u) + n·φ(u)), φ(x) = e^x − x − 1, and the surface SRH becomes
(n·p − n_i,eff²) / ((n_s + n_i,eff)/S_p0 + (p_s + n_i,eff)/S_n0).
"""
from __future__ import annotations

import numpy as np

from .units import Q

FRONT, REAR = 0, 1
Q_C = 1.602176634e-19        #: C (Gauss's law of the space-charge region)
EPS0_F_CM = 8.8541878128e-14  #: F/cm


def phi_m1(x):
    """φ(x) = e^x − x − 1, without cancellation for small ``abs(x)`` (Taylor series below 0.1)."""
    x = np.asarray(x, float)
    small = np.abs(x) < 0.1
    xs = np.where(small, x, 0.0)
    ser = np.zeros_like(xs)
    term = xs * xs / 2
    for k in range(3, 20):
        ser = ser + term
        term = term * xs / k
    return np.where(small, ser, np.expm1(np.where(small, 0.0, x)) - np.where(small, 0.0, x))


def band_bending(qf, p, n, vt, eps_r):
    """u = ψ_s/V_t at the surface of a quasi-equilibrium space-charge region with fixed charge qf (cm⁻², units of q)
    and bulk-edge densities p, n (arrays), and du/dΓ for p = p0 + Γ, n = n0 + Γ. Gauss's law
    qf = sign(u)·√(2ε V_t/q)·√(p·φ(−u) + n·φ(u)) is solved by Newton's method on ln f(u) = ln(qf²q/(2εV_t)),
    safeguarded by a bracket."""
    p = np.asarray(p, float)
    n = np.asarray(n, float)
    target = qf * qf * Q_C / (2 * eps_r * EPS0_F_CM * vt)
    sg = 1.0 if qf > 0 else -1.0
    f = lambda u: p * phi_m1(-u) + n * phi_m1(u)
    lo = np.zeros_like(p)
    hi = np.ones_like(p)
    for _ in range(200):                                   # grow the bracket: f(sg·|u|) increases with |u|
        short = f(sg * hi) < target
        if not short.any():
            break
        hi = np.where(short, 2 * hi, hi)
    a = np.minimum(np.sqrt(2 * target / (p + n)), hi)      # small-|u| start, inside the bracket
    a = np.where(a > lo, a, 0.5 * hi)
    for _ in range(200):
        u = sg * a
        fu = f(u)
        fp = -p * np.expm1(-u) + n * np.expm1(u)            # df/du
        step = (np.log(fu) - np.log(target)) * fu / (fp * sg)
        lo = np.where(fu < target, a, lo)
        hi = np.where(fu > target, a, hi)
        a_new = a - step
        bad = ~((a_new > lo) & (a_new < hi)) | ~np.isfinite(a_new)
        a_new = np.where(bad, 0.5 * (lo + hi), a_new)
        done = np.all(np.abs(a_new - a) <= 1e-15 * np.maximum(1.0, a))
        a = a_new
        if done:
            break
    u = sg * a
    fp = -p * np.expm1(-u) + n * np.expm1(u)
    du = -(phi_m1(-u) + phi_m1(u)) / fp
    return u, du


class SkinLaws:
    def __init__(self, physics):
        self.ph = physics
        self.x_kind = physics.skin_j0_x
        self.apply_all = physics.skin_j0_apply == "all"
        self.tables = []
        for rows in (physics.skin_j0_front, physics.skin_j0_rear):
            if rows:
                x = np.array([float(a) for a, _ in rows])
                f = np.array([float(b) for _, b in rows])
                self.tables.append((np.log(x) if self.x_kind == "dn" else x, f))
            else:
                self.tables.append(None)
        self.srh_s = [tuple(float(v) for v in s) if s else None for s in (physics.skin_srh_front, physics.skin_srh_rear)]
        self.charge = [float(physics.skin_charge_front), float(physics.skin_charge_rear)]     # Gate F11
        self.eps_r = float(physics.skin_charge_eps_r)

    @classmethod
    def from_physics(cls, physics):
        if physics is None or not getattr(physics, "has_skin_laws", False):
            return None
        return cls(physics)

    def mask(self, contact_any):
        """Node selection from a boolean 'node has a contact' array (or scalar)."""
        c = np.asarray(contact_any, bool)
        return np.ones_like(c) if self.apply_all else ~c

    def factor(self, side, g, p, n, vt, ni2):
        """(F, dF/dΓ) on `side` at excess density g (arrays). F = 1, dF = 0 without a table."""
        tab = self.tables[side]
        g = np.asarray(g, float)
        if tab is None:
            return np.ones_like(g), np.zeros_like(g)
        xs, fs = tab
        if self.x_kind == "dn":
            x = np.log(np.maximum(g, 1e-300))
            dx_dg = 1.0 / np.maximum(g, 1e-300)
        else:
            x = vt * np.log(p * n / ni2)
            dx_dg = vt * (p + n) / (p * n)
        f = np.interp(x, xs, fs)
        k = np.clip(np.searchsorted(xs, x, side="right") - 1, 0, len(xs) - 2)
        slope = (fs[k + 1] - fs[k]) / (xs[k + 1] - xs[k])
        inside = (x > xs[0]) & (x < xs[-1])
        return f, np.where(inside, slope * dx_dg, 0.0)

    def srh(self, side, g, p, n, ni2, vt=None):
        """(R_srh, dR/dΓ) in cm^-2 s^-1 on `side`; zeros without an S-model. With a fixed charge the
        surface densities of the space-charge region enter the denominator."""
        s = self.srh_s[side]
        g = np.asarray(g, float)
        if s is None:
            return np.zeros_like(g), np.zeros_like(g)
        sn0, sp0 = s
        nie = np.sqrt(ni2)
        if sn0 == 0 or sp0 == 0:
            return np.zeros_like(g), np.zeros_like(g)
        if self.charge[side] != 0:
            return self._srh_charge(side, sn0, sp0, nie, p, n, ni2, vt)
        num = p * n - ni2
        den = (n + nie) / sp0 + (p + nie) / sn0
        dnum = p + n
        dden = 1 / sp0 + 1 / sn0
        return num / den, (dnum * den - num * dden) / den ** 2

    def _srh_charge(self, side, sn0, sp0, nie, p, n, ni2, vt):
        """Surface SRH with the band bending u of the fixed charge; (R, dR/dΓ)."""
        p = np.asarray(p, float) * np.ones_like(np.asarray(n, float))
        n = np.asarray(n, float) * np.ones_like(p)
        u, du = band_bending(self.charge[side], p, n, vt, self.eps_r)
        eu, emu = np.exp(u), np.exp(-u)
        ns, ps = n * eu, p * emu
        num = p * n - ni2
        den = (ns + nie) / sp0 + (ps + nie) / sn0
        dns = eu * (1 + n * du)
        dps = emu * (1 - p * du)
        dden = dns / sp0 + dps / sn0
        return num / den, ((p + n) * den - num * dden) / den ** 2

    def rate_and_derivative(self, side, g, p, n, vt, ni2, jo1, mask):
        """Extra terms for one side: (ΔR, ΔdR/dΓ) to add to PC3D's skin law with the node J01 `jo1`.
        ΔR = J01·(F − 1)·(exp(V/Vt) − 1)/q + R_srh on the selected nodes."""
        f, df = self.factor(side, g, p, n, vt, ni2)
        ev = p * n / ni2
        dv_dg = vt * (p + n) / (p * n)
        rsrh, drsrh = self.srh(side, g, p, n, ni2, vt)
        dr = jo1 * (f - 1.0) * (ev - 1) / Q + rsrh
        ddr = jo1 * ((f - 1.0) * ev / (Q * vt) * dv_dg + df * (ev - 1) / Q) + drsrh
        return np.where(mask, dr, 0.0), np.where(mask, ddr, 0.0)

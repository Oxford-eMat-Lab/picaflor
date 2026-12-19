"""Electrons and holes in the bulk of the perovskite at a given ionic state (picaflor.pvk): the fast problem.

In the surface polarisation model the bulk potential is linear, with a uniform field E, and the carriers are
quasi-steady (Courtier et al., Eur. J. Appl. Math. 30 (2019) 427, Eqs. 3.24 to 3.26):

    dF_n/dz = G - R,  F_n = -D_n (n' + n E / Vt);      dF_p/dz = G - R,  F_p = -D_p (p' - p E / Vt)
    n(0) = n_edge exp(-(V1 + V2)/Vt),   F_p(0) = -R_l;      p(b) = p_edge exp(-(V3 + V4)/Vt),   F_n(b) = R_r

The interface recombination R_l, R_r takes the densities at the interface planes, which differ from the bulk-edge
densities by the Boltzmann factors of the boundary-layer drops. Node-centred finite volumes with the Scharfetter-Gummel
flux on a grid graded towards both faces; Newton in ln n, ln p with the analytic Jacobian (block tridiagonal)."""
from dataclasses import dataclass

import numpy as np
from scipy.linalg import solve_banded

from .device import Q_E
from .limits import limit_of


def bernoulli(x):
    """B(x) = x / (exp(x) - 1)."""
    x = np.asarray(x, float)
    small = np.abs(x) < 1e-6
    xs = np.where(small, 1.0, x)
    return np.where(small, 1.0 - x / 2.0 + x * x / 12.0, xs / np.expm1(xs))


def graded_grid(thickness, nodes, debye):
    """``nodes`` + 1 points on [0, thickness], a fifth of them within one Debye length of each face (tanh grid, the rule
    of Courtier et al., J. Comput. Electron. 18 (2019) 1435)."""
    from scipy.optimize import brentq
    lam = min(max(debye / thickness, 1e-6), 0.19)
    s = brentq(lambda s: 0.5 * (1.0 - np.tanh(0.6 * s) / np.tanh(s)) - lam, 1e-6, 60.0)
    i = np.arange(nodes + 1)
    return thickness * 0.5 * (np.tanh(s * (2.0 * i / nodes - 1.0)) / np.tanh(s) + 1.0)


class PVKSolveError(RuntimeError):
    """The carrier problem has no converged solution at this state; the message says why in a plain sentence."""

    @property
    def limit(self):
        """The identifier of the limitation that the message names (``"LP19"``), or None."""
        return limit_of(self)


@dataclass
class CarrierSolution:
    z: np.ndarray
    n: np.ndarray
    p: np.ndarray
    J: float                 # carrier current density from the balance q (int G - int R - R_l - R_r), A/cm2
    J_flux: float            # the same from the fluxes, q (F_p - F_n) at the middle of the bulk
    generation: float        # integral of G, cm-2 s-1
    bulk: float              # integral of R, cm-2 s-1
    left: float              # R_l, cm-2 s-1
    right: float             # R_r, cm-2 s-1
    iterations: int


class CarrierSolver:
    def __init__(self, device, nodes=300):
        self.dev = device
        a = device.absorber
        self.z = graded_grid(a.thickness, nodes, device.debye_length)
        self.h = np.diff(self.z)
        self.vol = np.zeros(nodes + 1)
        self.vol[:-1] += self.h / 2
        self.vol[1:] += self.h / 2
        self.G = np.zeros(nodes + 1) if device.generation is None else np.asarray(device.generation(self.z), float)
        self.gscale = 1.0

    # ---- recombination laws and their derivatives
    def _bulk(self, n, p):
        a, ni = self.dev.absorber, self.dev.ni
        x = n * p - ni * ni
        R = a.radiative * x
        dn, dp = a.radiative * p, a.radiative * n
        if np.isfinite(a.tau_n) and np.isfinite(a.tau_p):
            den = a.tau_n * (p + ni) + a.tau_p * (n + ni)
            R = R + x / den
            dn = dn + p / den - x * a.tau_p / den ** 2
            dp = dp + n / den - x * a.tau_n / den ** 2
        return R, dn, dp

    def _surface(self, rec, k_n, k_p, n, p):
        """(np - ni^2) / (k_p/v_n (p + ni) + k_n/v_p (n + ni)) with its derivatives; 0 without recombination."""
        if rec is None or not (rec.v_n > 0 and rec.v_p > 0):
            return 0.0, 0.0, 0.0
        ni = self.dev.ni
        ap, an = k_p / rec.v_n, k_n / rec.v_p
        x = n * p - ni * ni
        den = ap * (p + ni) + an * (n + ni)
        return x / den, p / den - x * an / den ** 2, n / den - x * ap / den ** 2

    # ---- residual and Jacobian in (ln n, ln p)
    def _system(self, u, w, prob):
        """prob: dict with the nodal potential ``phi`` (V), the Dirichlet values ``nL``, ``pR``, the fixed interface
        densities ``nsL``, ``psR`` and the factors ``fL``, ``fR`` from the bulk-edge to the interface densities."""
        dev, a = self.dev, self.dev.absorber
        vt, h, vol = dev.Vt, self.h, self.vol
        N = len(self.z) - 1
        n, p = np.exp(u), np.exp(w)
        d = np.diff(prob["phi"]) / vt
        bp, bm = bernoulli(d), bernoulli(-d)
        cn, cp = a.Dn / h, a.Dp / h
        Fn = -cn * (bp * n[1:] - bm * n[:-1])
        Fp = -cp * (bm * p[1:] - bp * p[:-1])
        R, Rn, Rp = self._bulk(n, p)
        src = vol * (R - self.gscale * self.G)
        rn = np.zeros(N + 1)
        rp = np.zeros(N + 1)
        rn[:-1] += Fn
        rn[1:] -= Fn
        rp[:-1] += Fp
        rp[1:] -= Fp
        rn += src
        rp += src
        fL, fR = prob["fL"], prob["fR"]
        Rl, _, Rl_p = self._surface(dev.recombination_etl, 1.0, dev.kE, prob["nsL"], p[0] * fL)
        Rr, Rr_n, _ = self._surface(dev.recombination_htl, dev.kH, 1.0, n[N] * fR, prob["psR"])
        rp[0] += Rl            # F_p(0) = -R_l
        rn[N] += Rr            # F_n(b) = R_r
        # Jacobian, unknown order (u0, w0, u1, w1, ...), band (3, 3)
        M = 2 * (N + 1)
        ab = np.zeros((7, M))

        def add(row, col, val):
            ab[3 + row - col, col] += val
        iu = 2 * np.arange(N + 1)
        iw = iu + 1
        add(iu[:-1], iu[1:], -cn * bp * n[1:])
        add(iu[:-1], iu[:-1], cn * bm * n[:-1])
        add(iu[1:], iu[1:], cn * bp * n[1:])
        add(iu[1:], iu[:-1], -cn * bm * n[:-1])
        add(iu, iu, vol * Rn * n)
        add(iu, iw, vol * Rp * p)
        add(iw[:-1], iw[1:], -cp * bm * p[1:])
        add(iw[:-1], iw[:-1], cp * bp * p[:-1])
        add(iw[1:], iw[1:], cp * bm * p[1:])
        add(iw[1:], iw[:-1], -cp * bp * p[:-1])
        add(iw, iw, vol * Rp * p)
        add(iw, iu, vol * Rn * n)
        add(iw[0], iw[0], Rl_p * fL * p[0])
        add(iu[N], iu[N], Rr_n * fR * n[N])
        for row in (iu[0], iw[N]):                   # Dirichlet rows
            for col in range(max(0, row - 3), min(M, row + 4)):
                ab[3 + row - col, col] = 0.0
            ab[3, row] = 1.0
        rn[0] = u[0] - np.log(prob["nL"])
        rp[N] = w[N] - np.log(prob["pR"])
        res = np.empty(M)
        res[0::2], res[1::2] = rn, rp
        return res, ab, (Fn, Fp, R, Rl, Rr)

    def _newton(self, u, w, prob, tol, maxit):
        polish = 0
        for it in range(maxit):
            res, ab, parts = self._system(u, w, prob)
            M = len(res)
            rowmax = np.zeros(M)                     # row scaling: divide each row by its largest entry
            for k in range(7):
                off = k - 3
                cols = np.arange(max(0, -off), min(M, M - off))
                np.maximum.at(rowmax, cols + off, np.abs(ab[k, cols]))
            rowmax[rowmax == 0] = 1.0
            for k in range(7):
                off = k - 3
                cols = np.arange(max(0, -off), min(M, M - off))
                ab[k, cols] /= rowmax[cols + off]
            try:
                dx = solve_banded((3, 3), ab, -res / rowmax)
            except Exception:
                return None
            if not np.all(np.isfinite(dx)):
                return None
            m = np.max(np.abs(dx))
            if m > 3.0:
                dx *= 3.0 / m
            u = u + dx[0::2]
            w = w + dx[1::2]
            if m < tol:
                polish += 1                          # two more steps: the fluxes then balance to round-off
                if polish == 3 or m < 1e-15:
                    return u, w, it + 1
        return None

    def solve(self, prob, guess=None, tol=1e-11, maxit=60):
        """Solve for the problem ``prob`` (see :meth:`_system`). ``guess``: (n, p) of a nearby state."""
        vt, z = self.dev.Vt, self.z
        phi = prob["phi"]
        target = self.gscale

        def cold(pr):
            """Quasi-equilibrium profiles in the potential of ``pr``, then the generation raised in stages."""
            ph = pr["phi"]
            u = np.log(pr["nL"]) + (ph - ph[0]) / vt
            w = np.log(pr["pR"]) - (ph - ph[-1]) / vt
            stages = [0.0] + ([target * f for f in (1e-8, 1e-6, 1e-4, 1e-3, 1e-2, 0.1, 0.3, 1.0)] if target > 0 else [])
            its = 0
            try:
                for g in stages:
                    self.gscale = g
                    with np.errstate(all="ignore"):
                        o = self._newton(u, w, pr, tol, maxit)
                    if o is None:
                        return None
                    u, w, k = o
                    its += k
            finally:
                self.gscale = target
            return u, w, its

        out = None
        if guess is not None:
            with np.errstate(all="ignore"):
                out = self._newton(np.log(np.maximum(guess[0], 1e-300)), np.log(np.maximum(guess[1], 1e-300)), prob, tol,
                                   maxit)
        if out is None:
            out = cold(prob)
        if out is None:
            # the bulk field switched on in steps from the field-free state, each from the previous solution
            phi0 = prob.get("phi0", np.zeros_like(phi))
            out = cold(dict(prob, phi=phi0))
            s, ds, its = 0.0, 0.25, 0 if out is None else out[2]
            while out is not None and s < 1.0:
                sn = min(1.0, s + ds)
                with np.errstate(all="ignore"):
                    o = self._newton(out[0], out[1], dict(prob, phi=phi0 + sn * (phi - phi0)), tol, maxit)
                if o is None:
                    ds /= 2.0
                    if ds < 1e-3:
                        out = None
                    continue
                out, s, its = (o[0], o[1], its + o[2]), sn, its + o[2]
                ds = min(0.25, ds * 1.5)
        if out is None:
            raise PVKSolveError("picaflor.pvk: the carrier solve did not converge at this state. The bulk field is "
                                f"{-(phi[-1] - phi[0]) / (z[-1] - z[0]):.3g} V/cm on average; a field that opposes "
                                "collection by more than about 0.4 V across the perovskite makes the carriers pile up "
                                "beyond the vacancy density, which the reduced model does not describe. "
                                "See limitation LP25 on the Limits page of the perovskite part of the picaflor manual.")
        u, w, its = out
        res, ab, (Fn, Fp, R, Rl, Rr) = self._system(u, w, prob)
        jc = Fp - Fn
        mid = len(jc) // 2
        gen, bulk = float(np.sum(self.vol * self.gscale * self.G)), float(np.sum(self.vol * R))
        # terminal current from the balance, as PC3D's J = q (G_tot - R_tot); the flux value is kept for checks
        return CarrierSolution(z=z, n=np.exp(u), p=np.exp(w), J=float(Q_E * (gen - bulk - Rl - Rr)),
                               J_flux=float(Q_E * jc[mid]), generation=gen, bulk=bulk, left=float(Rl), right=float(Rr),
                               iterations=its)

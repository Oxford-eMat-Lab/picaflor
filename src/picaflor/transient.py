"""Small-signal transients of a laterally uniform (1D) device —
photoconductance decay (PCD), transient photovoltage (TPV) and transient photocurrent (TPC).

Around a steady state of :class:`picaflor.solver1d.Solver1D`, PC3D's quasi-neutral equations are linearised and
integrated in time per Fourier mode of PC3D's z series. With PC3D's fluxes towards the front,
f_p = D_p(Γ' + pΨ'/V_t), f_n = D_n(Γ' − nΨ'/V_t), and ∂Γ/∂t = f_p' − R + G = f_n' − R + G, the difference
f_p − f_n = c(t) is uniform in z, so that

    Ψ' = V_t (c − (D_p − D_n)Γ') / (D_p p + D_n n),   f_p = D_a Γ' + c t_p,
    D_a = D_p D_n (p + n)/(D_p p + D_n n),   t_p = D_p p/(D_p p + D_n n).

Linearised: δf_p = D_a δΓ' + (∂D_a/∂Γ Γ'_s + c_s ∂t_p/∂Γ) δΓ + t_p δc, the bulk term κ δΓ with κ = ∂R/∂Γ of the
device's bulk model, the surfaces' ∂R_s/∂Γ of its skin law, the contacts g_c(V − φ) with V held
(δφ_p = δΨ + V_t δΓ/p, δφ_n = δΨ − V_t δΓ/n; PC3D's open-circuit rule drops the contacts of one polarity) and
δΨ(H) − δΨ(0) = ∫δΨ' dz. δΓ(z, t) = Σ_k a_k(t) cos(kπz/H), k = 0..Mz, by Galerkin's method with the boundary fluxes
from the linearised hole balances; the electron balances give δc and δΨ(0). Inner products: the trapezoid rule on
PC3D's Mz + 1 nodes. The system M ȧ = A x + b(t), x = (a, δc, δΨ(0)), is integrated by BDF2 (the first step BDF1).

The generation steps from G + δG to G at t = 0; the outputs are per unit δG (linear response).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import materials as mat
from .solver1d import Solver1D
from .units import Q


@dataclass
class TransientResult:
    """A small-signal transient: times (s) and the response to the step-off of δG at t = 0."""
    t: np.ndarray                 #: times, s (t[0] = 0, the steady state under G + δG)
    gamma: np.ndarray             #: δΓ on the nodes, (len(t), Mz + 1), cm⁻³
    dn_av: np.ndarray             #: δΔn averaged over the thickness, cm⁻³
    sigma: np.ndarray             #: photoconductance change q∫δ(μ_n n + μ_p p) dz, S (per cm²)
    v: np.ndarray                 #: δV by picaflor's Voc convention (φ_p at hole contacts − φ_n at electron contacts), V
    j_p: np.ndarray               #: change of the hole current leaving through the hole contacts, A/cm²
    c: np.ndarray                 #: δc = δ(f_p − f_n), cm⁻² s⁻¹
    steady: object = None         #: the steady state (Solution1D)

    def tau_eff(self):
        """τ_eff(t) = −δΔn_av/(dδΔn_av/dt) by central differences on the time grid (interior points), s."""
        d = np.gradient(self.dn_av, self.t)
        return -self.dn_av / d


def _basis(z, H, n_cos):
    """(values, z-derivatives) of the basis at depths z: cos(kπz/H), k < n_cos, then the sinh pair."""
    k = np.arange(n_cos)
    c = np.cos(np.pi * np.outer(z, k) / H)
    cp = -(np.pi * k / H)[None, :] * np.sin(np.pi * np.outer(z, k) / H)
    q = np.pi / H
    sa, sb = np.sinh(q * (H - z)) / np.sinh(q * H), np.sinh(q * z) / np.sinh(q * H)
    da, db = -q * np.cosh(q * (H - z)) / np.sinh(q * H), q * np.cosh(q * z) / np.sinh(q * H)
    return np.column_stack([c, sa, sb]), np.column_stack([cp, da, db])


def _deriv(f, x, h):
    """f'(x) by central differences, or a two-step forward difference with Richardson where x − h ≤ 0 (PC3D's
    recombination is zero for Γ ≤ 0)."""
    x = np.asarray(x, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        cen = (f(x + h) - f(x - h)) / (2 * h)
        fwd1 = (f(x + h) - f(x)) / h
        fwd2 = (f(x + 2 * h) - f(x)) / (2 * h)
    return np.where(x - h > 0, cen, 2 * fwd1 - fwd2)


class SmallSignal1D:
    """Linearised transient of a 1D device around its steady state at `voltage` (or open circuit) under the nodal
    `generation`. `contacts=False` makes a wafer for photoconductance decay: the contacts are removed and one
    majority-carrier contact on the rear anchors the potential; it carries no current (open circuit, 1D)."""

    def __init__(self, dev, generation, voltage=0.0, open_circuit=False, contacts=True):
        if not contacts:
            import dataclasses
            maj = (0.0, 1e3)
            p_type = dev.doping >= 0
            dev = dataclasses.replace(dev, gc_p=maj if p_type else (0.0, 0.0), gc_n=(0.0, 0.0) if p_type else maj)
            open_circuit = True
        self.dev = dev
        self.solver = s = Solver1D(dev)
        if s.claws is not None:
            raise ValueError("SmallSignal1D: MIS, MS, TLS and contact_rv contacts are not linearised (PC3D's contact "
                             "law only)")
        self.gen = np.broadcast_to(np.asarray(generation, float), s.z.shape).copy()
        self.steady = sol = s.solve(voltage, self.gen, open_circuit=open_circuit)
        if not sol.converged:
            raise RuntimeError("SmallSignal1D: the steady state did not converge")
        self.open_circuit = open_circuit
        e = s.eq
        self.vt = vt = e.vt
        z = sol.z
        self.z, self.H = z, dev.height
        N = len(z)
        self.N = N
        k = np.arange(N)
        cos_n = np.cos(np.pi * np.outer(z, k) / self.H)                         # cosine modes on PC3D's nodes
        # products are integrated on a 4× finer grid, where the trapezoid rule is exact for every product of three
        # cosine series of PC3D's order (the coefficient fields are interpolated by their cosine series)
        zf = np.linspace(0.0, self.H, 4 * (N - 1) + 1)
        w = np.full(len(zf), zf[1] - zf[0])
        w[[0, -1]] *= 0.5
        self.zf, self.w = zf, w
        interp = lambda nodal: np.cos(np.pi * np.outer(zf, k) / self.H) @ np.linalg.solve(cos_n, np.asarray(nodal, float))
        self.interp = interp
        # the basis: PC3D's cosine modes k = 0..Mz and, as PC3D's own solution, the pair sinh(q(H − z))/sinh(qH),
        # sinh(qz)/sinh(qH) (q = π/H), which carry the boundary slopes the cosines lack
        self.C, self.Cp = _basis(zf, self.H, N)
        self.Cn, _ = _basis(z, self.H, N)
        self.nb = self.C.shape[1]
        g = interp(sol.gamma)
        dg = interp(sol.dgamma)
        dpsi = interp(sol.dpsi)
        # bulk coefficients at the steady state
        if s.bulk is not None and s.bulk.variable_d:
            dfun = lambda x: s.bulk.diffusivities(x)
        else:
            dfun = lambda x: (np.full_like(np.asarray(x, float), dev.dn), np.full_like(np.asarray(x, float), dev.dp))
        rfun = ((lambda x: s.bulk.recombination(x)) if s.bulk is not None
                else (lambda x: mat.bulk_recombination(x, e, dev.tau_n, dev.tau_p, dev.ca)))
        h = 1e-5 * np.maximum(np.abs(g), 1e10)

        def parts(x):
            dn, dp = dfun(x)
            p, n = e.p0 + x, e.n0 + x
            sig = dp * p + dn * n
            return dn, dp, p, n, sig, dp * dn * (p + n) / sig, dp * p / sig

        dn, dp, p, n, sig, da, tp = parts(g)
        dda = _deriv(lambda x: parts(x)[5], g, h)
        dtp = _deriv(lambda x: parts(x)[6], g, h)
        ddn = _deriv(lambda x: dfun(x)[0], g, h)
        ddp = _deriv(lambda x: dfun(x)[1], g, h)
        self.kappa = _deriv(rfun, g, h)
        self.c_s = float(np.sum(w * ((dp - dn) * dg + sig * dpsi / vt)) / self.H)
        self.da, self.tp, self.p, self.n, self.sig = da, tp, p, n, sig
        self.beta = dda * dg + self.c_s * dtp
        self.mu_sum = ((dn + dp) + n * ddn + p * ddp) / vt                       # ∂(μ_n n + μ_p p)/∂Γ
        # δΨ' = vt[δc − ΔD δΓ' − ΔD' Γ'_s δΓ]/Σ − vt (c_s − ΔD Γ'_s) Σ' δΓ / Σ²
        dD, ddD = dp - dn, ddp - ddn
        dsig = dp + dn + ddp * p + ddn * n
        self.psi_c = vt / sig                                                   # coefficient of δc
        self.psi_g1 = -vt * dD / sig                                            # of δΓ'
        self.psi_g0 = -vt * ddD * dg / sig - vt * (self.c_s - dD * dg) * dsig / sig ** 2   # of δΓ
        # surfaces and contacts
        self.rs_d = [float(_deriv(lambda x, sd=sd: np.vectorize(lambda y: s._r_surf(float(y), sd))(x),
                                  np.array(sol.gamma_surf[sd]), 1e-5 * max(abs(sol.gamma_surf[sd]), 1e10)))
                     for sd in (0, 1)]
        keep_p = not (open_circuit and not s.p_type)
        keep_n = not (open_circuit and s.p_type)
        self.gp = [dev.gc_p[sd] if keep_p else 0.0 for sd in (0, 1)]
        self.gn = [dev.gc_n[sd] if keep_n else 0.0 for sd in (0, 1)]
        self.hole_sides = [sd for sd in (0, 1) if dev.gc_p[sd] > 0]
        self.el_sides = [sd for sd in (0, 1) if dev.gc_n[sd] > 0]
        self._assemble()

    # ------------------------------------------------------------------ assembly
    # unknowns x = (a_0..a_{nb−1}, δc, δΨ(0), κ_{front,p}, κ_{front,n}, κ_{rear,p}, κ_{rear,n}); κ = g·δφ/q is the
    # contact inflow, with the equation (q/g)κ − δφ = 0 (κ = 0 where there is no contact), so that ideal contacts
    # (g → ∞) do not enter the matrix as a penalty
    def _rows(self):
        """Rows over x of δΓ(0), δΓ(H) and δφ_p, δφ_n at both faces."""
        N = self.nb
        C, Cp, w = self.C, self.Cp, self.w
        nx = N + 6
        gam0 = np.zeros(nx); gam0[:N] = C[0]
        gamH = np.zeros(nx); gamH[:N] = C[-1]
        psi0 = np.zeros(nx); psi0[N + 1] = 1.0
        integ = np.zeros(nx)                                                    # ∫δΨ' dz
        integ[:N] = (w * self.psi_g1) @ Cp + (w * self.psi_g0) @ C
        integ[N] = float(np.sum(w * self.psi_c))
        psiH = psi0 + integ
        vt = self.vt
        php = [psi0 + vt * gam0 / self.p[0], psiH + vt * gamH / self.p[-1]]
        phn = [psi0 - vt * gam0 / self.n[0], psiH - vt * gamH / self.n[-1]]
        return gam0, gamH, php, phn

    def _assemble(self):
        N = self.nb
        C, Cp, w = self.C, self.Cp, self.w
        nx = N + 6
        kap = lambda side, carrier: N + 2 + 2 * side + carrier
        gam0, gamH, php, phn = self._rows()
        self.php_rows, self.phn_rows = php, phn
        unit = lambda i: np.eye(nx)[i]
        # boundary fluxes (rows over x): front δf_p = R_s'δΓ + κ_p; rear δf_p = −R_s'δΓ − κ_p
        fp0 = self.rs_d[0] * gam0 + unit(kap(0, 0))
        fpH = -self.rs_d[1] * gamH - unit(kap(1, 0))
        A = np.zeros((nx, nx))
        # Galerkin rows: φ_j(H) δf_p(H) − φ_j(0) δf_p(0) − Σ w φ_j' δf_p − Σ w φ_j κ δΓ
        A[:N] += np.outer(C[-1], fpH) - np.outer(C[0], fp0)
        A[:N, :N] -= Cp.T @ (w[:, None] * (self.da[:, None] * Cp + self.beta[:, None] * C))
        A[:N, N] -= Cp.T @ (w * self.tp)
        A[:N, :N] -= C.T @ (w[:, None] * self.kappa[:, None] * C)
        # electron balances: δc = κ_p + κ_n at the front, δc = −(κ_p + κ_n) at the rear
        A[N] = unit(N) - unit(kap(0, 0)) - unit(kap(0, 1))
        A[N + 1] = unit(N) + unit(kap(1, 0)) + unit(kap(1, 1))
        g = {(0, 0): self.gp[0], (0, 1): self.gn[0], (1, 0): self.gp[1], (1, 1): self.gn[1]}
        phi = {(0, 0): php[0], (0, 1): phn[0], (1, 0): php[1], (1, 1): phn[1]}
        for (sd, cr), gg in g.items():
            A[kap(sd, cr)] = (Q / gg * unit(kap(sd, cr)) - phi[(sd, cr)]) if gg > 0 else unit(kap(sd, cr))
        if not any(g.values()):                                                  # no contacts: δΨ(0) = 0
            A[N + 1] = unit(N + 1)
        M = np.zeros((nx, nx))
        M[:N, :N] = C.T @ (w[:, None] * C)
        self.A, self.M = A, M
        self.Bg = C.T * w                                                        # b = Bg @ δG (fine grid)
        self.kap = kap

    def _b(self, dg):
        b = np.zeros(self.nb + 6)
        b[:self.nb] = self.Bg @ self.interp(np.broadcast_to(np.asarray(dg, float), self.z.shape))
        return b

    @staticmethod
    def _solver(mat):
        """A solve with mat by row and column equilibration (the unknowns span densities, fluxes and volts)."""
        import scipy.linalg as sla
        cs = 1.0 / np.maximum(np.abs(mat).max(axis=0), 1e-300)
        m1 = mat * cs[None, :]
        rs = 1.0 / np.maximum(np.abs(m1).max(axis=1), 1e-300)
        lu = sla.lu_factor(m1 * rs[:, None])
        return lambda b: cs * sla.lu_solve(lu, rs * b)

    # ------------------------------------------------------------------ outputs
    def rates(self):
        """Decay rates (1/s) of the semi-discrete operator, slowest first (the algebraic unknowns eliminated)."""
        N = self.nb
        A, M = self.A, self.M
        aa, ab, ba, bb = A[:N, :N], A[:N, N:], A[N:, :N], A[N:, N:]
        sb = self._solver(bb)
        red = aa - ab @ np.column_stack([sb(ba[:, j]) for j in range(N)])
        lam = np.linalg.eigvals(np.linalg.solve(M[:N, :N], red))
        return np.sort(-lam.real)

    def _outputs(self, x):
        N = self.nb
        gam = self.C @ x[:N]
        dn_av = float(np.sum(self.w * gam) / self.H)
        sigma = float(Q * np.sum(self.w * self.mu_sum * gam))
        gam = self.Cn @ x[:N]
        side = lambda rows: [float(r @ x) for r in rows]
        dphp, dphn = side(self.php_rows), side(self.phn_rows)
        v = (np.mean([dphp[s] for s in self.hole_sides]) - np.mean([dphn[s] for s in self.el_sides])
             if self.hole_sides and self.el_sides else np.nan)
        jp = float(Q * (x[self.kap(0, 0)] + x[self.kap(1, 0)]))                 # q·Σ κ_p: holes leaving
        return gam, dn_av, sigma, v, jp, float(x[N])

    def run(self, dt, n_steps, dg=None):
        """The response to δG stepping off at t = 0, by BDF2 with step dt (s) for n_steps steps. δG: nodal
        (cm⁻³ s⁻¹), default 1e-3 of the steady generation (1e15 cm⁻³ s⁻¹ where that is zero everywhere). The
        response is linear in δG."""
        if dg is None:
            dg = 1e-3 * self.gen if np.any(self.gen) else np.full(self.N, 1e15)
        A, M = self.A, self.M
        x0 = self._solver(A)(-self._b(dg))
        xs = [x0]
        s1 = self._solver(M / dt - A)
        s2 = self._solver(1.5 * M / dt - A)
        xs.append(s1(M @ x0 / dt))
        for _ in range(n_steps - 1):
            xs.append(s2(M @ (2.0 * xs[-1] - 0.5 * xs[-2]) / dt))
        outs = [self._outputs(x) for x in xs]
        t = dt * np.arange(len(xs))
        return TransientResult(t=t, gamma=np.array([o[0] for o in outs]), dn_av=np.array([o[1] for o in outs]),
                               sigma=np.array([o[2] for o in outs]), v=np.array([o[3] for o in outs]),
                               j_p=np.array([o[4] for o in outs]), c=np.array([o[5] for o in outs]),
                               steady=self.steady)


def pcd(dev, generation, dt, n_steps, dg=None):
    """Photoconductance decay of the device without contacts (a wafer) around its steady state under `generation`."""
    return SmallSignal1D(dev, generation, contacts=False).run(dt, n_steps, dg)


def tpv(dev, generation, dt, n_steps, dg=None, v_start=0.65):
    """Transient photovoltage: open circuit (the steady solve started at v_start), δV(t) in `.v`."""
    return SmallSignal1D(dev, generation, voltage=v_start, open_circuit=True).run(dt, n_steps, dg)


def tpc(dev, generation, dt, n_steps, voltage=0.0, dg=None):
    """Transient photocurrent at contact voltage `voltage` (0: short circuit), δJ(t) in `.j_p`."""
    return SmallSignal1D(dev, generation, voltage=voltage).run(dt, n_steps, dg)

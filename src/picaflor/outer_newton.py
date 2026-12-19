"""PC3D's discrete equations solved by Newton's method after PC3D's outer iteration
(``Numerics(outer="newton")``).

PC3D's solution is the fixed point of its outer iteration: the surface flux balance at every surface node (the
nodal flux errors of ``_nodal_flux_errors`` vanish for holes and electrons on both faces) with the bulk given by the
Fourier series of the surface values and of the bulk source terms, and those source terms (``_calc_c``: the Fourier
coefficients fGC, fPC and ψ_co of the recombination, generation and gradient-product sources) consistent with the
bulk Γ they produce (``_real_gamma``). PC3D approaches it by local and element-wise corrections and stops when the
total recombination changes by less than ``convergence``; this option takes PC3D's result as the start and solves
the same equations by Newton's method:

- unknowns: ln Γ and Ψ/Vt on the surface nodes of both faces, fGC/Γ_ref, fPC/Vt and ψ_co·H²/Vt (Γ_ref the largest Γ
  of the start); residuals: the nodal flux errors (rows scaled by the largest entry of PC3D's surface Jacobian in these
  units) and the change of the source coefficients one ``_calc_c`` would make, in the same units;
- the residual is evaluated by the solver's own routines (``_calc_ab``, ``_surface_grad``, ``_surface_recombination``,
  ``_nodal_flux_errors``, ``_real_gamma``, ``_grad_gamma_psi``, ``_recombination``, ``_calc_c``), so the equations are
  PC3D's for every physics option (the modern bulk models, skins, contact laws). Two points where PC3D's iteration is
  not a function of the state are treated as follows: PC3D's clip of a bulk Γ ≤ 0 (half the previous value) takes its
  fixed point, Γ = 0; the damped bulk-defect states are unknowns of their own (``Numerics.defect_unknowns``):
  v = ln(p n / ni²) at every defect node, the rate io·geo·expm1(v/n) in the sources, and one more row per node,
  (Γ of the series − Γ(v)) / d, with d = max(dΓ/dv, the resolution of Γ at a bulk node / ``VERIFY_TOL``), the unknown
  scaled by sqrt((dΓ/dv)/d) and limited like ln Γ, started by one undamped step of PC3D's own defect update. Near a
  strong defect Γ is a small remainder of the series (6e-7 of its terms for the line defect of the ER1 test), so with
  the states at their fixed point (``defect_unknowns=False``) the source rows carry that remainder: a residual floor at
  round-off and a Newton step whose second-order term changes the defect rate by percents;
- Jacobian-free Newton–Krylov: directional derivatives by finite differences, GMRES (tolerance η = min(1e-3,
  max(``ETA_MIN``, residual)), or a scaled residual of ``GMRES_ATOL``) preconditioned by :func:`picaflor.newton_precond.build`: block upper
  triangular with −1 on the source coefficients, the surface equations' coupling to them, and a model of the surface
  Jacobian with the bulk's exact response to the surface values (dense in 2D; its Fourier-mode diagonal plus one
  correction with PC3D's surface Jacobian in 3D). A simpler preconditioner (PC3D's surface Jacobian of each face,
  sparse LU, −1 on the coefficients) is the fallback and ``PRECONDITIONER = "surface"``;
- each step limited componentwise (``abs(Δ ln Γ)`` ≲ 1, ``abs(ΔΨ)`` ≲ 5 Vt), or, if that direction does not descend, the Newton
  direction scaled to the same largest component; backtracking on the 2-norm of the scaled residual. The scaling and
  the preconditioner are rebuilt at the present state when GMRES stops short above ``GMRES_BAD`` (or above
  ``GMRES_POOR`` after a step that gained < 10 %), when no step descends, and before
  convergence is accepted (all needed for MIS contacts near saturation); the
  solve stops after a step whose largest component is at most ``STEP_TOL`` (relative Γ, Ψ in Vt, source terms in
  those units) or a residual ≤ ``RES_TOL``, confirmed by a residual ≤ ``VERIFY_TOL`` with the scaling of the final
  state; or a residual ≤ ``STALL_TOL`` (also at the final scaling) once a step gains less than 10 %, or once no step
  descends even with a fresh scaling (round-off reached on ill-conditioned systems); it gives up after ``STALL_STEPS`` steps in a row that reduce the residual's 2-norm by
  less than 1 % once the residual is below ``STALL_ZONE``, or after ``MAX_STEPS``. A second, longer GMRES runs in the
  same cases as the rescale. If Newton does not converge, PC3D's own result is
  kept and an :class:`~picaflor.numerics.OuterNewtonWarning` issued. The record of the solve gives ``clipped``, the number of
  bulk nodes where the series of PC3D's state gives Γ ≤ 0 (:func:`clipped_nodes`): with such nodes and no step
  taken, no restart is tried (:func:`picaflor.continuation.recoverable`). In contact mode the Newton stage is not run at
  all when PC3D's own iteration did not meet its stop test (record ``not_run``); the solve counts as
  failed, so the restarts start it again from a converged state.
"""
from __future__ import annotations

import warnings

import numpy as np
from scipy.sparse import csr_matrix, diags
from scipy.sparse.linalg import LinearOperator, gmres, splu

from .numerics import OuterNewtonWarning
from .robust import with_reference

FRONT, REAR = 0, 1
HOLES, ELECTRONS = 0, 1
MAX_STEPS = 60                       #: Newton steps (MIS contacts far from PC3D's start can need about 40)
MAX_HALVINGS = 12
LIMIT = np.array([1.0, 5.0])         #: soft step limits for ln Γ and Ψ/Vt on the surfaces
LIMIT_W = np.array([5.0, 5.0])       #: reverse bias: step limits for w and Ψ/Vt (w is a voltage in V_t, as Ψ/Vt)
GMRES_RESTART = 40
GMRES_MAXITER = 5
GMRES_LONG = (100, 10)               #: (restart, cycles) of a second GMRES when the first stops short ...
GMRES_BAD = 1e-3                     #: ... with a relative residual above this, ...
GMRES_POOR = 1e-6                    #: ... or above this after a step that gained < 10 %; also a rescale
FD_EPS = 1e-7
STEP_TOL = 1e-9                      #: stop after a step whose largest scaled component is at most this
RES_TOL = 1e-12                      #: ... or when the largest scaled residual is at most this
VERIFY_TOL = 1e-10                   #: a converged state must have a freshly scaled residual at most this ...
STALL_TOL = 1e-9                     #: ... or when it is at most this and a step gains < 10 % in the 2-norm
STALL_STEPS = 5                      #: give up after this many steps in a row that reduce the 2-norm by < 1 % ...
STALL_ZONE = 1e-6                    #: ... with the residual already below this (far from it slow progress is progress)
STALL_NO_DESCENT = True              #: no descent, freshly scaled, at a residual ≤ STALL_TOL is the stall stop
#: a dark state at 0 V counts as the equilibrium when its largest excess carrier density is at most this fraction of the
#: equilibrium minority density (a quasi-Fermi splitting of 26 nV at 300 K)
EQUILIBRIUM_TOL = 1e-6
ETA_MIN = 1e-6                       #: floor of GMRES's tolerance: finite-difference products
                                     #: limit the attainable accuracy to 1e-8–1e-7
GMRES_ATOL = 1e-13                   #: GMRES stops at this 2-norm of the scaled residual: a tenth of
                                     #: RES_TOL, below which a step's residual is noise
PRECONDITIONER = "bulk"              #: the bulk-coupled preconditioner (:mod:`picaflor.newton_precond`); "surface": the basic one




def _below_v(e, g):
    """Gate TR5 part F, reverse bias: v = V_t ln(p n / n_i²) of bulk nodes at any Γ, the densities kept above 1e-30 of
    their equilibrium values (below equilibrium v < 0 and a defect's rate io·geo·expm1(v/(n V_t)) is a generation,
    bounded by io·geo)."""
    p, n = np.maximum(e.p0 + g, 1e-30 * e.p0), np.maximum(e.n0 + g, 1e-30 * e.n0)
    return e.vt * np.log(p * n / e.ni ** 2), p, n


def _pure_defect_rates(bd, gamma, below=False):
    """BulkDefects.rates with each damped state at its fixed point (state = rate). ``below`` (Gate TR5, reverse bias):
    at every defect node, also where Γ < 0."""
    e = bd.eq
    total = np.zeros(gamma.shape)
    for it in bd.items:
        m = it["mask"]
        upd = m if below else m & (gamma >= 0)        # at Γ = 0 (PC3D's clip) the rate and the state are 0
        if upd.any():
            g = gamma[upd]
            if below:
                v = _below_v(e, g)[0]
            else:
                p, n = e.p0 + g, e.n0 + g
                v = e.vt * np.log(p * n / e.ni ** 2)
            it["state"][upd] = it["io_r"][upd] * (np.exp(v / (it["n"] * e.vt)) - 1) * it["geo"]
        total = total + np.where(m, it["state"], 0.0)
    return total


def _state_rates(bd, gamma):
    """BulkDefects.rates with each state as it stands (the Newton unknowns of Gate ER12 have set it)."""
    total = np.zeros(gamma.shape)
    for it in bd.items:
        total = total + np.where(it["mask"], it["state"], 0.0)
    return total


def _gamma_of_v(e, v):
    """Γ with (p0 + Γ)(n0 + Γ) = ni² e^v (the root that is 0 at equilibrium, in a form without cancellation) and dΓ/dv."""
    x = e.ni ** 2 * np.exp(v)
    root = np.sqrt((e.p0 - e.n0) ** 2 + 4.0 * x)
    return 2.0 * (x - e.p0 * e.n0) / (e.p0 + e.n0 + root), x / root


def reverse_w_on(sv):
    """True when the surface unknown w = ln(n_min/n_min,0) is used: a contact-mode solve below 0 V
    (``Numerics.reverse_bias``, on by default) of a solver that has none of the options :func:`reverse_w_supported`
    names (none in this version: PC3D's surface laws, the non-ideal skins, the newer bulk models, contact laws, the MS
    minority path, vertical skin resistance, resistive metal and bulk defects are covered); every solve at 0 V and
    above and every open-circuit solve keeps ln Γ."""
    if getattr(sv, "open_circuit", True) or not getattr(sv, "voltage", 0.0) < 0.0:
        return False
    if not bool(getattr(getattr(sv, "numerics", None), "reverse_bias", True)):
        return False
    return reverse_w_supported(sv) is None


def reverse_w_supported(sv):
    """None when the reverse-bias unknown can be used on this solver, else the option that prevents it."""
    for name, label in REVERSE_UNSUPPORTED:
        if getattr(sv, name, None) is not None:
            return label
    if not (hasattr(sv, "sW") and hasattr(sv, "_jacobian_entries")):
        return "this solver"
    return None


#: Options with which a solve below 0 V keeps the old surface unknown: none (contact laws, the MS minority path, the
#: newer bulk models, vertical skin resistance, resistive metal and bulk defects are covered); the fallback stays for an
#: option added later without a reverse-bias form
REVERSE_UNSUPPORTED = ()


def defect_unknowns_on(sv):
    """True when the Newton system keeps the bulk-defect states as unknowns (``Numerics.defect_unknowns``)."""
    return sv.bulk_defects is not None and bool(getattr(getattr(sv, "numerics", None), "defect_unknowns", False))


def _defect_start(sv, gen):
    """Gate ER12: the start of the defect unknowns, one undamped step of PC3D's own defect update from its states,
    s <- s + (R(Γ) - s) / (1 - c dgdr R'), with Γ the series of the present state (PC3D's self-response ``dgdr``; at a
    node whose state PC3D's damping has left far from its rate this lands near the rate, at a strong sink, where Γ
    responds to the rate, it stays near PC3D's state). Nodes where the series gives Γ <= 0 keep PC3D's state (in reverse
    bias, Gate TR5 part F: every node takes the step, from v of the series at any Γ)."""
    bd = sv.bulk_defects
    saved = [it["state"].copy() for it in bd.items]
    plain = _System(sv, gen, defects=False)
    plain.residual(plain.get())                    # the series Γ of the present state (and the states at their rates)
    e = bd.eq
    g_all = sv.vGamma
    below = getattr(sv, "sW", None) is not None          # Gate TR5 part F: in reverse bias every defect node
    for it, s0 in zip(bd.items, saved):
        m = it["mask"] if below else it["mask"] & (g_all > 0)
        new = s0.copy()
        if m.any():
            g = g_all[m]
            if below:
                v, p, n = _below_v(e, g)
            else:
                p, n = e.p0 + g, e.n0 + g
                v = e.vt * np.log(p * n / e.ni ** 2)
            nd = it["n"]
            r = it["io_r"][m] * np.expm1(v / (nd * e.vt)) * it["geo"]
            drdg = (it["io_d"][m] / nd * it["geo"] / e.ni ** 2 * (p + n) * np.exp(v / (nd * e.vt)) / np.exp(v / e.vt))
            new[m] = s0[m] + (r - s0[m]) / (1 - it["c"] * bd.dgdr * drdg)
        it["state"][...] = new


class _System:
    """Unknowns, residual and preconditioner of PC3D's discrete equations for one solver state."""

    def __init__(self, sv, gen, defects=None):
        self.sv, self.gen = sv, gen
        self.b3d = hasattr(sv, "kmnp2")
        self.kp = sv.kmnp2 if self.b3d else sv.kmp2
        self.pmask = self.kp > 0
        e = sv.eq
        self.vt = e.vt
        self.H = sv.dev.height
        self.gref = float(max(np.max(sv.sGamma), np.max(sv.vGamma), 1.0))
        # Gate TR2: in contact mode below 0 V the surface unknown is w = ln(n_min/n_min,0) (Γ = n_min,0 expm1(w)), which
        # reaches a reverse-biased junction; ln Γ cannot (Γ < 0 there)
        self.wmode = reverse_w_on(sv)
        self.m0 = e.n0 if e.p_type else e.p0
        if self.wmode:
            self.gref = max(self.gref, float(self.m0))   # in the dark below 0 V the excess density is of the order -n_min,0
        self.nsurf = sv.sGamma.size                    # per variable: 2 faces × nx × ny
        self.ng, self.np_ = sv.fGC.size, int(self.pmask.sum())
        self.size = 2 * self.nsurf + self.ng + self.np_ + 1
        self.rscale = None
        # Gate ER12: one more unknown and one more row per node of every bulk-defect item (defect_unknowns_on)
        self.size0 = self.size
        self.dmap = []
        if defect_unknowns_on(sv) if defects is None else defects:
            for it in sv.bulk_defects.items:
                idx = np.flatnonzero(it["mask"])
                if idx.size:
                    self.dmap.append((it, idx))
        self.nd = sum(idx.size for _, idx in self.dmap)
        self.size += self.nd
        self.dscale = self.db = None

    def dgamma(self):
        """dΓ/du of the surface unknown: Γ for u = ln Γ; n_min = n_min,0 e^w for the reverse-bias unknown w."""
        return self.m0 * np.exp(np.maximum(self.sv.sW, -500.0)) if self.wmode else self.sv.sGamma

    # -------------------------------------------------------- unknowns
    def get(self):
        sv = self.sv
        if self.wmode:
            w = getattr(sv, "sW", None)
            if w is None or w.shape != sv.sGamma.shape or not np.array_equal(self.m0 * np.expm1(w), sv.sGamma):
                w = np.log1p(np.maximum(sv.sGamma / self.m0, -1.0 + 1e-300))
                w = np.maximum(w, sv.voltage / self.vt - 5.0)        # no junction lies far below the contacts
            sv.sW = w
            surf = np.stack([w, sv.sPsi / self.vt], axis=-1)
        else:
            surf = np.stack([np.log(sv.sGamma), sv.sPsi / self.vt], axis=-1)     # (2, nx, ny, 2)
        u = np.concatenate([surf.ravel(), (sv.fGC / self.gref).ravel(), (sv.fPC[self.pmask] / self.vt),
                            [sv.psi_co * self.H ** 2 / self.vt]])
        if not self.nd:
            return u
        # Gate ER12: v_d = ln(p n / ni²) of each defect node, read back from its state (rate = io_r geo expm1(v_d/n))
        vd = np.concatenate([it["n"] * np.log1p(np.maximum(it["state"].ravel()[idx] / (it["io_r"].ravel()[idx] * it["geo"]),
                                                           -1.0 + 1e-300))
                             for it, idx in self.dmap])
        if self.dscale is None:
            # row (Γ_series - Γ_R(v_d)) / d with d = max(Γ_R'(v_d), Γ_res / VERIFY_TOL): the mismatch relative to Γ at
            # the node, but not finer than the resolution of Γ at a bulk node, Γ_res = ε Γ_ref max|u_s| sqrt(n_s) (the
            # series sums n_s surface values each known to ε |u_s|); unknown w_d = b v_d, b = sqrt(Γ_R'(v_d) / d) <= 1,
            # so that neither the finite-difference steps in v_d nor the preconditioned Krylov vectors become large
            slope = _gamma_of_v(sv.eq, vd)[1]
            ns = 2 * self.nsurf
            res = self.gref * np.finfo(float).eps * max(1.0, float(np.max(np.abs(u[:ns])))) * np.sqrt(ns)
            self.dscale = np.maximum(slope, res / VERIFY_TOL)
            self.db = np.sqrt(np.maximum(slope, 1e-300) / self.dscale)
        return np.concatenate([u, self.db * vd])

    def _split(self, u):
        n = 2 * self.nsurf
        surf = u[:n].reshape(self.sv.sGamma.shape + (2,))
        g = u[n:n + self.ng].reshape(self.sv.fGC.shape)
        p = u[n + self.ng:n + self.ng + self.np_]
        return surf, g, p, u[n + self.ng + self.np_]

    def set(self, u):
        sv = self.sv
        surf, g, p, q = self._split(u)
        if self.wmode:
            sv.sW = np.array(surf[..., 0])
            sv.sGamma = self.m0 * np.expm1(sv.sW)
        else:
            sv.sGamma = np.exp(surf[..., 0])
        sv.sPsi = surf[..., 1] * self.vt
        self._set_c(g * self.gref, p, q)
        self._update_phi()
        if self.nd:                                      # Gate ER12: the defect states from their unknowns
            vd = u[self.size0:] / self.db
            k = 0
            for it, idx in self.dmap:
                st = it["state"].ravel()                 # a view: the state arrays are contiguous
                st[idx] = it["io_r"].ravel()[idx] * it["geo"] * np.expm1(vd[k:k + idx.size] / it["n"])
                k += idx.size

    def _set_c(self, fgc, p_scaled, q_scaled):
        sv = self.sv
        sv.fGC = fgc
        fpc = np.zeros(self.kp.shape)
        fpc[self.pmask] = p_scaled * self.vt
        sv.fPC = fpc
        sv.psi_co = q_scaled * self.vt / self.H ** 2
        cp = sv.cos_pi_p.reshape((1,) * (fgc.ndim - 1) + (-1,))
        sv.csum = {"gF": fgc.sum(-1), "gR": (fgc * cp).sum(-1), "pF": fpc.sum(-1), "pR": (fpc * cp).sum(-1)}

    def _update_phi(self):
        sv = self.sv
        if hasattr(sv, "_update_phi_all"):
            sv._update_phi_all()
        elif hasattr(sv, "_update_phi"):
            sv._update_phi()
        else:
            for i in range(sv.nx):
                for j in range(sv.ny):
                    sv._update_phi_node(i, j)

    def _flux_errors(self):
        sv = self.sv
        return sv._nodal_flux_errors() if self.b3d else sv._nodal_flux_errors(sv.nx, sv.ny)

    # -------------------------------------------------------- residual
    def residual(self, u):
        """Scaled residual at u (the state is left at u, with the bulk and recombination derived from it)."""
        sv = self.sv
        self.set(u)
        sv._calc_ab()
        sv._surface_grad()
        sv._surface_recombination()
        err = self._flux_errors()                                    # (2 faces, 2 carriers, nx, ny)
        fs = np.moveaxis(err, 1, -1).ravel()                         # (face, i, j, carrier)
        if self.rscale is not None:
            fs = fs * self.rscale
        # the bulk: Γ from the surfaces and the source coefficients, then the sources it implies
        sv.vGamma = np.zeros(sv.vGamma.shape)                        # PC3D's clip (Γ ≤ 0 -> half the old) at its
        sv._real_gamma()                                             # fixed point: Γ = 0 where the series gives ≤ 0
        sv._grad_gamma_psi()
        bd = sv.bulk_defects
        if bd is not None:
            orig = bd.rates
            bd.rates = ((lambda gamma: _state_rates(bd, gamma)) if self.nd
                        else (lambda gamma: _pure_defect_rates(bd, gamma, below=self.wmode)))
        try:
            sv._recombination()
        finally:
            if bd is not None:
                bd.rates = orig
        old = (sv.fGC, sv.fPC, sv.psi_co, sv.csum)
        sv._calc_c(self.gen)
        fc = np.concatenate([((sv.fGC - old[0]) / self.gref).ravel(), (sv.fPC - old[1])[self.pmask] / self.vt,
                             [(sv.psi_co - old[2]) * self.H ** 2 / self.vt]])
        sv.fGC, sv.fPC, sv.psi_co, sv.csum = old
        if not self.nd:
            return np.concatenate([fs, fc])
        g = sv.vGamma.ravel()                            # Gate ER12: Γ of the series against the defect's own law
        vd = u[self.size0:] / self.db
        rows, k = [], 0
        for it, idx in self.dmap:
            gr = _gamma_of_v(sv.eq, vd[k:k + idx.size])[0]
            rows.append((g[idx] - gr) / self.dscale[k:k + idx.size])
            k += idx.size
        return np.concatenate([fs, fc] + rows)

    # -------------------------------------------------------- preconditioner
    def preconditioner(self, bulk=True):
        """See :meth:`_preconditioner`; with the defect unknowns of Gate ER12 their block (the row's derivative in its
        own unknown, -b) enters by scaling the input by 1/b before the base preconditioner, whose block for the
        non-surface unknowns is -1."""
        M = self._preconditioner(bulk)
        if not self.nd:
            return M
        inv = 1.0 / self.db

        def apply(v):
            w = np.array(v, dtype=float)
            w[self.size0:] *= inv
            return M.matvec(w)
        return LinearOperator((self.size, self.size), apply)

    def _preconditioner(self, bulk=True):
        """The basic preconditioner: PC3D's surface Jacobian of each face in the scaled unknowns (rows scaled to
        largest entry 1; sets the row scaling of the flux residuals), −1 on the source coefficients; with ``bulk`` and
        ``PRECONDITIONER == "bulk"`` the bulk-coupled one (:func:`picaflor.newton_precond.build`: the bulk's response to the surface
        values and the surface equations' coupling to the coefficients), which falls back to the basic one if it cannot
        be built. Needs the surface state of residual()."""
        from .sparse_surface import sparse_surface_matrix
        sv = self.sv
        nface = sv.nx * sv.ny * 2
        lus, scales = [], []
        for s in (FRONT, REAR):
            if hasattr(sv, "_jacobian_entries"):
                m = sparse_surface_matrix(sv, s).tocsr()            # rows (node, carrier), cols (node, Γ/Ψ)
            else:                                                   # PC3D's own path (Numerics.legacy()): dense
                m = csr_matrix(sv._surface_jacobian(s))
            col = np.empty(nface)
            col[0::2] = self.dgamma()[s].ravel()                     # ∂/∂ln Γ = Γ ∂/∂Γ (reverse bias: ∂/∂w = n_min ∂/∂Γ)
            col[1::2] = self.vt                                      # ∂/∂(Ψ/Vt) = Vt ∂/∂Ψ
            a = m @ diags(col)
            r = 1.0 / np.maximum(abs(a).max(axis=1).toarray().ravel(), 1e-300)
            lus.append(splu((diags(r) @ a).tocsc()))
            scales.append(r)
        self.rscale = np.concatenate(scales)
        n = 2 * self.nsurf
        nf = nface

        def apply(v):
            y = v.copy()
            y[:nf] = lus[0].solve(v[:nf])
            y[nf:n] = lus[1].solve(v[nf:n])
            y[n:] = -v[n:]
            return y
        surface = LinearOperator((self.size, self.size), apply)
        if not (bulk and PRECONDITIONER == "bulk"):
            return surface
        from . import newton_precond

        def surface_lu(r):
            return np.concatenate([lus[0].solve(r[:nf]), lus[1].solve(r[nf:])])
        try:
            return newton_precond.build(self, surface_lu, FD_EPS)
        except (FloatingPointError, ArithmeticError, np.linalg.LinAlgError, ValueError, RuntimeError, MemoryError):
            return surface


def newton_solve(sv, gen, tol=STEP_TOL, stats=None):
    """Polish the converged PC3D state of solver ``sv`` by Newton's method. Returns True if converged; on failure
    the state is restored to PC3D's."""
    names = ("sGamma", "sPsi", "fGC", "fPC", "psi_co", "csum", "vGamma", "phi", "vRecomb", "sRecomb", "r_tot",
             "r_defect", "fGA", "fGB", "fPA", "fPB", "sGradG", "sGradP")
    saved = {k: _copy(getattr(sv, k, None)) for k in names}
    bd = sv.bulk_defects
    saved_bd = [it["state"].copy() for it in bd.items] if bd is not None else None
    st = {} if stats is None else stats
    st.update(steps=0, gmres=0, residual=None)
    st["clipped"] = clipped_nodes(sv)
    try:
        if bd is not None and defect_unknowns_on(sv):
            _defect_start(sv, gen)                       # Gate ER12 (the states are restored below on failure)
        ok = _newton(sv, gen, tol, st)
    except (FloatingPointError, np.linalg.LinAlgError, RuntimeError, ValueError):
        ok = False
    if not ok:
        for k, v in saved.items():
            if v is not None:
                setattr(sv, k, v)
        if hasattr(sv, "sW"):
            sv.sW = None                                 # PC3D's state has no reverse-bias surface state
        if bd is not None:
            for it, s in zip(bd.items, saved_bd):
                it["state"][...] = s
    return ok


def _copy(v):
    if isinstance(v, np.ndarray):
        return v.copy()
    if isinstance(v, dict):
        return {k: _copy(x) for k, x in v.items()}
    return v


def _start(sv, gen):
    """A system scaled at the solver's present state: unknowns, preconditioner (which fixes the row scaling) and the
    scaled residual; the state is left at that residual."""
    sysn = _System(sv, gen)
    u = sysn.get()
    sysn.residual(u)                       # surface state for the preconditioner
    M = sysn.preconditioner()
    F = sysn.residual(u)
    return sysn, u, M, F


def _newton(sv, gen, tol, st):
    sysn, u, M, F = _start(sv, gen)
    merit = float(np.max(np.abs(F)))          # largest scaled residual: reported, and the stop rule
    norm = float(np.linalg.norm(F))            # 2-norm: the line search's merit (smooth; entry 47)
    if not np.isfinite(merit):
        return False
    ns = 2 * sysn.nsurf
    lim_w = np.array([max(LIMIT_W[0], abs(getattr(sv, "voltage", 0.0)) / sysn.vt / 8.0), LIMIT_W[1]])   # the junctions reach V in about 8 steps
    lim = np.concatenate([np.tile(lim_w if sysn.wmode else LIMIT, sysn.nsurf), np.full(sysn.size0 - ns, np.inf),
                          np.full(sysn.nd, LIMIT[0])])       # Gate ER12: the defect unknowns (logarithms) as ln Γ
    lm = slice(0, ns) if not sysn.nd else np.isfinite(lim)
    st["refreshes"] = 0
    rescaled = False                       # the last line search failed and the system was rescaled for it
    stalls = 0                             # steps in a row that reduced the 2-norm by less than 1 %
    stalled = False                        # the last step gained less than 10 %

    def refresh():
        """Rescale at the present state: the row scaling and the preconditioner come from PC3D's surface
        Jacobian, which near a saturating MIS contact changes along the way, so a stale scaling can both slow the
        solve and make an unconverged state look converged."""
        sysn.residual(u)
        st["refreshes"] += 1
        return _start(sv, gen)

    for step in range(1, MAX_STEPS + 1):
        h = FD_EPS * (1.0 + float(np.max(np.abs(u))))

        def jv(v):
            nv = float(np.max(np.abs(v)))
            if nv == 0:
                return np.zeros_like(v)
            eps = h / nv
            return (sysn.residual(u + eps * v) - F) / eps
        J = LinearOperator((sysn.size, sysn.size), jv)
        eta = min(1e-3, max(ETA_MIN, merit))
        its, rel = [0], [1.0]

        def counted(r):
            its[0] += 1
            rel[0] = r                     # relative (preconditioned) residual of the linear solve
        du, info = gmres(J, -F, M=M, rtol=eta, atol=GMRES_ATOL, restart=GMRES_RESTART, maxiter=GMRES_MAXITER,
                         callback=counted, callback_type="pr_norm")
        # stopped short of a usable step (not just of a very tight eta, where the step is still good: entry 47)
        poor = info != 0 and (rel[0] > GMRES_BAD or (rel[0] > GMRES_POOR and stalled))
        if poor and np.all(np.isfinite(du)):        # nearly singular systems (Voc with a saturating MIS contact)
            du, info = gmres(J, -F, x0=du, M=M, rtol=eta, atol=GMRES_ATOL, restart=GMRES_LONG[0], maxiter=GMRES_LONG[1],
                             callback=counted, callback_type="pr_norm")
            poor = info != 0 and (rel[0] > GMRES_BAD or (rel[0] > GMRES_POOR and stalled))
        st["gmres"] += its[0]
        if not np.all(np.isfinite(du)):
            return False
        soft = du.copy()
        soft[lm] = du[lm] * lim[lm] / (np.abs(du[lm]) + lim[lm])      # soft limits on the surface unknowns
        uniform = du * min(1.0, float(np.min(lim[lm] / np.maximum(np.abs(du[lm]), 1e-300))))
        found = False
        for d in (soft, uniform):          # the limits per component can turn the step away from descent (entry 47):
            alpha = 1.0                    # then the Newton direction itself, scaled to the same largest component
            for _ in range(MAX_HALVINGS):
                Ft = sysn.residual(u + alpha * d)
                nt = float(np.linalg.norm(Ft))
                if np.isfinite(nt) and nt <= norm * (1 - 1e-4 * alpha) + 1e-14:     # Armijo on the 2-norm
                    found = True
                    break
                alpha /= 2
            if found:
                du = d
                break
        if not found:
            if rescaled:                    # no descent even with a fresh scaling:
                if merit <= STALL_TOL and STALL_NO_DESCENT:
                    sysn.residual(u)        # round-off reached (entry 49: the stall stop); the state back at u
                    return True
                return False
            sysn, u, M, F = refresh()       # no descent with this scaling: rescale and try again
            merit, norm = float(np.max(np.abs(F))), float(np.linalg.norm(F))
            rescaled = True
            continue
        rescaled = False
        u = u + alpha * du
        stalled = nt > 0.9 * norm         # less than 10 % progress
        F, merit, norm_old, norm = Ft, float(np.max(np.abs(Ft))), norm, nt
        stalls = stalls + 1 if (nt > 0.99 * norm_old and merit <= STALL_ZONE) else 0
        big = alpha * float(np.max(np.abs(du)))
        st["steps"], st["residual"] = step, merit
        converged = big <= tol or merit <= RES_TOL
        stall_stop = not converged and merit <= STALL_TOL and stalled
        if converged or stall_stop or poor:
            sysn, u, M, F = refresh()       # converged? check with the scaling of the present state
            merit, norm = float(np.max(np.abs(F))), float(np.linalg.norm(F))
            st["residual"] = merit
            if (converged and merit <= VERIFY_TOL) or (stall_stop and merit <= STALL_TOL):
                return True                 # the state is at u (refresh evaluated the residual there)
        if stalls >= STALL_STEPS:
            return False                    # no progress left to make
    return False


def discrete_residual(sv, gen):
    """Largest scaled residual of PC3D's discrete equations at the solver's current state (the measure Newton drives
    to zero; flux rows scaled by PC3D's surface Jacobian, source rows in Γ_ref, Vt units). The state is unchanged."""
    names = ("sGamma", "sPsi", "fGC", "fPC", "psi_co", "csum", "vGamma", "phi", "vRecomb", "sRecomb", "r_tot",
             "r_defect", "fGA", "fGB", "fPA", "fPB", "sGradG", "sGradP")
    saved = {k: _copy(getattr(sv, k, None)) for k in names}
    bd = sv.bulk_defects
    saved_bd = [it["state"].copy() for it in bd.items] if bd is not None else None
    try:
        sysn = _System(sv, gen)
        u = sysn.get()
        sysn.residual(u)
        sysn.preconditioner(bulk=False)
        return float(np.max(np.abs(sysn.residual(u))))
    finally:
        for k, v in saved.items():
            if v is not None:
                setattr(sv, k, v)
        if bd is not None:
            for it, s in zip(bd.items, saved_bd):
                it["state"][...] = s


def equilibrium_deviation(sv):
    """How far the solver's present state is from equilibrium: the largest excess carrier density (bulk nodes and both
    surfaces) against the equilibrium minority density. In low injection this is exp(ΔE_F / kT) − 1 of the largest
    quasi-Fermi splitting; 0 at equilibrium."""
    return float(max(np.max(np.abs(sv.vGamma)), np.max(np.abs(sv.sGamma))) / sv.eq.n_min_eq)


def polish(sv, gen, voltage, pc3d_converged=True):
    """Hook of ``Solver2D.solve`` / ``Solver3D.solve`` (``Numerics(outer="newton")``): Newton from PC3D's
    final state. Returns the record stored in the result's ``newton`` field (``converged``, ``steps``, ``gmres``,
    ``residual``); on failure warns and leaves PC3D's state. ``pc3d_converged``: PC3D's own iteration met its stop
    test; in contact mode, if it did not, the Newton stage is not run from its state (record ``not_run``: from such
    states it failed in 11 of 14 measured cases, at 25 to 180 s each) and the solve counts as failed, so that the
    restarts of :mod:`picaflor.continuation` start it again from a converged state. A failed record also holds ``hint`` and
    ``limit`` (:func:`failure_cause`), and the warning carries ``limit`` and ends with the sentence that names the
    limitation on the manual's Limits page. A dark solve at 0 V in contact mode is skipped (the answer is equilibrium,
    which the unknown ln Γ cannot represent); its record then holds ``deviation`` (:func:`equilibrium_deviation` of
    PC3D's final state) and ``equilibrium`` (True when it is at most ``EQUILIBRIUM_TOL``), and the solvers count a solve
    with ``equilibrium`` as converged."""
    if not hasattr(sv, "_jacobian_entries"):
        raise ValueError('Numerics(outer="newton") needs the vectorised solvers (Simulation chooses them)')
    if not np.any(gen) and (voltage == 0 or getattr(sv, "open_circuit", False)):
        # the solves PC3D refuses (no light, at 0 V or in Voc mode): the answer is equilibrium, Γ = 0, which the
        # unknown ln Γ cannot represent; PC3D's own result is kept, without a warning (gate log entry 48)
        st = {"converged": False, "skipped": "no light at 0 V or open circuit: equilibrium", "steps": 0, "gmres": 0,
              "residual": None}
        if voltage == 0 and not getattr(sv, "open_circuit", False):
            # the dark point at 0 V of a sweep: PC3D's stop test compares round-off with round-off there, so the record
            # says whether its final state is the equilibrium, and the solvers count such a solve as converged
            st["deviation"] = equilibrium_deviation(sv)
            st["equilibrium"] = bool(np.isfinite(st["deviation"]) and st["deviation"] <= EQUILIBRIUM_TOL)
        return st
    # below 0 V with the reverse-bias unknown PC3D's state is only a start (its own iteration cannot reach reverse bias
    # and often does not meet its stop test there, in the dark above all), so the Newton stage runs from it
    if not pc3d_converged and not getattr(sv, "open_circuit", False) and not reverse_w_on(sv):
        st = {"converged": False, "not_run": "PC3D's own iteration did not converge", "steps": 0, "gmres": 0,
              "residual": None,
              "hint": (" (PC3D's own iteration did not converge, so its state is too far from the solution to start "
                       "the Newton solve; in a voltage sweep the point is solved again from a converged neighbouring "
                       "voltage)"), "limit": "L35"}
        warnings.warn(OuterNewtonWarning(with_reference(f"picaflor: the Newton solve at {voltage:.6g} V was not started; "
                                                        "PC3D's own result is kept" + st["hint"], st["limit"]),
                                         limit=st["limit"]), stacklevel=3)
        return st
    st = {}
    ok = newton_solve(sv, gen, STEP_TOL, st)
    st["converged"] = bool(ok)
    if not ok:
        st["hint"], st["limit"] = failure_cause(sv)
        warnings.warn(OuterNewtonWarning(with_reference(f"picaflor: the Newton solve at {voltage:.6g} V did not converge; "
                                                        "PC3D's own result is kept" + st["hint"], st["limit"]),
                                         limit=st["limit"]), stacklevel=3)
    return st


def clipped_mask(sv):
    """The bulk nodes (an array of the shape of ``vGamma``) where the Fourier series of the solver's present state gives
    Γ ≤ 0 (PC3D's clip acts there). The state is unchanged."""
    save = sv.vGamma
    try:
        sv.vGamma = np.zeros(save.shape)
        sv._real_gamma()
        return sv.vGamma <= 0
    finally:
        sv.vGamma = save


def clipped_nodes(sv):
    """Number of bulk nodes where the Fourier series of the solver's present state gives Γ ≤ 0 (PC3D's clip acts there).
    The state is unchanged."""
    return int(np.count_nonzero(clipped_mask(sv)))


def clipped_next_to_defect(sv, mask=None):
    """True if a clipped node (``mask``, default :func:`clipped_mask`) lies within one node of a bulk-defect node, in every
    direction including the diagonals: the clip of limitation L9 on the manual's Limits page."""
    bd = getattr(sv, "bulk_defects", None)
    if bd is None or not bd.items:
        return False
    mask = clipped_mask(sv) if mask is None else mask
    near = np.zeros(mask.shape, bool)
    for it in bd.items:
        near |= np.asarray(it["mask"], bool).reshape(mask.shape)
    grown = near.copy()
    for axis in range(near.ndim):                        # dilate by one node along each axis in turn: a cube of 3^d
        g = grown.copy()
        sl_lo = [slice(None)] * near.ndim
        sl_hi = [slice(None)] * near.ndim
        sl_lo[axis], sl_hi[axis] = slice(0, -1), slice(1, None)
        g[tuple(sl_lo)] |= grown[tuple(sl_hi)]
        g[tuple(sl_hi)] |= grown[tuple(sl_lo)]
        grown = g
    return bool(np.any(mask & grown))


def failure_cause(sv):
    """Why the Newton stage could not help, as far as the state tells: (hint, limit), ``limit`` the identifier of the
    limitation on the manual's Limits page (:data:`picaflor.robust.LIMITS`). A contact-mode solve below 0 V with an
    option that keeps the old surface unknown (:func:`reverse_w_supported`) names L77."""
    hint, limit = _failure_cause(sv)
    if not getattr(sv, "open_circuit", True) and getattr(sv, "voltage", 0.0) < 0.0:
        why = reverse_w_supported(sv)
        if why is not None and bool(getattr(getattr(sv, "numerics", None), "reverse_bias", True)):
            hint += (f" (reverse bias: the junction-voltage unknown of picaflor.reverse is not used with {why}, so the "
                     "junctions of this solve do not go below 0 V and the current is that of short circuit)")
            limit = "L77"
    return hint, limit


def _failure_cause(sv):
    mask = clipped_mask(sv)
    clipped = int(np.count_nonzero(mask))
    if clipped and clipped_next_to_defect(sv, mask):
        return (f" (the bulk Fourier series gives Γ ≤ 0 at {clipped} nodes, next to a strong bulk defect, where the "
                "equations are not smooth)", "L9")
    if clipped:
        return (f" (the bulk Fourier series gives Γ ≤ 0 at {clipped} nodes, where the equations are not smooth)", "L36")
    if getattr(sv, "open_circuit", False):
        return " (open circuit: behind a strongly limiting contact the system is nearly singular)", "L37"
    return (" (PC3D's own iteration is probably far from the solution; in a voltage sweep the point is solved again "
            "from a converged neighbouring voltage)", "L35")


def failure_hint(sv):
    """Why the Newton stage could not help, as far as the state tells (the first item of :func:`failure_cause`)."""
    return failure_cause(sv)[0]


def pc3d_pass(sv, gen):
    """Check: one pass of PC3D's own outer iteration body (grad Γψ, calc C, calc A/B,
    adjust surfaces, the local refinements, real Γ, recombination) on a copy of the solver. Returns the relative
    changes of r_tot and of the surface Γ (largest); a fixed point of PC3D's iteration changes neither."""
    import copy
    t = copy.deepcopy(sv)
    t._real_gamma(); t._recombination()
    r0, g0 = t.r_tot, t.sGamma.copy()
    n_loops = 8 if hasattr(t, "kmnp2") else 4
    t._grad_gamma_psi(); t._calc_c(gen); t._calc_ab()
    t._adjust_surfaces(); t._calc_ab()
    for _ in range(n_loops):
        t._surface_grad(); t._surface_recombination(); t._refine_local(True); t._calc_ab()
    t._real_gamma(); t._recombination()
    return abs(t.r_tot / r0 - 1), float(np.max(np.abs(t.sGamma / g0 - 1)))

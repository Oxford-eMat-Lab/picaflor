"""PC3S's discrete equations solved by Newton's method (``Numerics(solver="newton")``, the default).

The equations are PC3S's own: the fixed point of its relaxation, i.e. the update ``PC3S._update(var)`` is zero for ψ at
every active node and, for each carrier the solve relaxes, for φ at every active node outside that carrier's contact
mask, with σp, σn, R and the surface recombination evaluated from the same state by the solver's own ``_sigma`` and
``_recombination`` (Debye adjustments included). Only the way the fixed point is found differs:

- the flat-band stage is PC3S's own loop, unchanged, and the solve returns after it where PC3S does (FlatBand mode;
  no generation at 0 V), so those results are PC3S's bit for bit. (PC3S's loop stops when the signed largest ψ update
  is below the goal, i.e. as soon as that update is negative, so its flat-band ψ is in general not converged; that is
  PC3S's definition of the FlatBand result, which this option keeps. For the other modes the stage only provides the
  starting point of the coupled stage);
- the coupled stage solves ψ, φp and φn together (in Lateral mode ψ and the contacted carrier, with R and the surface
  recombination left at zero as PC3S leaves them). In Open mode nothing is contacted: the state is fixed only up to a
  common shift of ψ, φp and φn, and the weighted sum of the two continuity equations vanishes identically, so the
  majority carrier's φ is pinned at one bulk node of each independent part of the grid and its equation there dropped;
- each Newton step uses the analytic Jacobian of the residual (the stencil couplings by
  hand, the pointwise derivatives by complex steps; equal to the full complex-step Jacobian to round-off) and
  solves it by GMRES — tolerance 1e-4 far from the solution, tightened to the residual/Vt near it (≥ 1e-10) —
  preconditioned by a factorisation: the whole matrix by SciPy's SuperLU on 1D and 2D grids up to 20 000 unknowns,
  otherwise block Gauss–Seidel over ψ, φp, φn with an exact SuperLU factor of each diagonal block in a geometric
  nested-dissection ordering. The factorisation is rebuilt only when GMRES needs more than 30 iterations, and kept on
  the PC3S object for the next solve with the same grid, mode and unknowns (a voltage sweep factorises once or twice);
- a cold start with generation on a 3D grid above 20 000 unknowns first solves the device at half the resolution and
  starts from its φp, φn (interpolated; ψ from PC3S's start with them, then the flat-band loop);
- the step is scaled so that no potential moves by more than 5 Vt (componentwise). The solve stops after a full step
  whose largest change is at most ``convergence`` × Vt.
- A result can therefore depend, at the level of that stop rule, on the solves before it on the same object (the
  kept factorisation); ``Numerics.legacy()`` keeps PC3S's history-independent results.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import LinearOperator, gmres, splu

from .constants import ELECTRONS, FLATBAND, HOLES, LATERAL, N_PSI_LOOPS, OPEN, PSI, PTYPE, Q
from .device import SolveResult

MAX_STEP_VT = 5.0           #: largest change of any potential in one Newton step, in units of Vt
MAX_HALVINGS = 30


# ---------------------------------------------------------------- grid helpers (cached on the PC3S object)
def _stencil(s):
    """(N × 7) active-node indices of each active node's stencil: itself, then L, R, Re, F, T, B (PC3S's neighbour
    indices, symmetry planes and surface repositioning included), and a distance-2 colouring of the nodes."""
    cache = s.__dict__.get("_newton_grid")
    if cache is not None and cache[0] == s._resets:
        return cache[1], cache[2]
    a = s.A
    n = len(a[0])
    idx = -np.ones((s.nx, s.ny, s.nz), dtype=np.int64)
    idx[a] = np.arange(n)
    cols = [np.arange(n)] + [idx[g] for g in (s.gL, s.gR, s.gRe, s.gF, s.gT, s.gB)]
    nbr = np.stack(cols, axis=1)
    if (nbr < 0).any():
        raise RuntimeError("a stencil neighbour is not an active node")
    # colours: only neighbours coupled by a nonzero k² matter (1D and 2D grids keep uncoupled copies)
    eff = nbr.copy()
    for m, k2 in zip(range(1, 7), (s.k2x, s.k2x, s.k2y, s.k2y, s.k2z, s.k2z)):
        if k2 == 0:
            eff[:, m] = eff[:, 0]
    if s.k2x > 0 and s.k2y > 0:
        color = (a[0] + 2 * a[1] + 3 * a[2]) % 7
    elif s.k2x > 0:
        color = (a[0] + 2 * a[2]) % 5
    elif s.k2y > 0:
        color = (a[1] + 2 * a[2]) % 5
    else:
        color = a[2] % 3
    if not _valid_colouring(eff, color):
        color = _greedy_colouring(eff)
    nbr = eff
    s._newton_grid = (s._resets, nbr, color)
    return nbr, color


def _valid_colouring(nbr, color):
    c = color[nbr]
    same = (c[:, :, None] == c[:, None, :]) & (nbr[:, :, None] != nbr[:, None, :])
    return not same.any()


def _greedy_colouring(nbr):
    n = nbr.shape[0]
    rows_of = [[] for _ in range(n)]
    for r in range(n):
        for c in set(nbr[r].tolist()):
            rows_of[c].append(r)
    color = -np.ones(n, dtype=np.int64)
    for c in range(n):
        used = set()
        for r in rows_of[c]:
            used.update(color[nbr[r]].tolist())
        k = 0
        while k in used:
            k += 1
        color[c] = k
    return color


def _components_bottom_nodes(s):
    """For each connected part of the grid (neighbours coupled by a nonzero k²), its bottom node of the smallest
    (i, j): the gauge pins of Open mode."""
    from scipy.sparse.csgraph import connected_components
    nbr, _ = _stencil(s)
    n = nbr.shape[0]
    coef = (0.0, s.k2x, s.k2x, s.k2y, s.k2y, s.k2z, s.k2z)
    r, c = [], []
    for m in range(1, 7):
        if coef[m] > 0:
            r.append(np.arange(n))
            c.append(nbr[:, m])
    adj = coo_matrix((np.ones(sum(len(x) for x in r)), (np.concatenate(r), np.concatenate(c))), shape=(n, n))
    ncomp, lab = connected_components(adj, directed=False)
    a = s.A
    pins = []
    for comp in range(ncomp):
        nodes = np.nonzero(lab == comp)[0]
        bottom = nodes[a[2][nodes] == a[2][nodes].max()]
        pins.append(int(bottom[np.lexsort((a[1][bottom], a[0][bottom]))[0]]))
    return np.array(sorted(pins), dtype=np.int64)


# ---------------------------------------------------------------- the system of one stage
class _System:
    """Unknowns, equations, residual and Jacobian of one Newton stage."""

    def __init__(self, s, carriers, pin_open):
        self.s = s
        a = s.A
        self.n = n = len(a[0])
        self.carriers = carriers
        self.coupled = bool(carriers)
        self.recombine = self.coupled and s.mode != LATERAL
        # unknown and equation blocks: (variable, active-node indices)
        ub = [(PSI, np.arange(n))]
        eb = [(PSI, np.arange(n))]
        for c in carriers:
            free = np.nonzero(~s._cmask[c][a])[0]
            ub.append((c, free))
            eb.append((c, free))
        if pin_open:
            # Open mode: the common shift of ψ, φp, φn is free, and the weighted sum of the two continuity equations
            # vanishes identically. In each independent part of the grid (1D and 2D grids keep 2 or 4 uncoupled
            # copies) the majority carrier's φ is pinned at the bulk bottom node and its equation there dropped.
            pins = _components_bottom_nodes(s)
            maj = HOLES if s.bg_type == PTYPE else ELECTRONS
            ub = [(v, nodes[~np.isin(nodes, pins)]) if v == maj else (v, nodes) for v, nodes in ub]
            eb = [(v, nodes[~np.isin(nodes, pins)]) if v == maj else (v, nodes) for v, nodes in eb]
        self.ublocks, self.eblocks = ub, eb
        self.uoff = np.cumsum([0] + [len(b[1]) for b in ub])
        self.eoff = np.cumsum([0] + [len(b[1]) for b in eb])
        self.size = int(self.uoff[-1])
        if self.size != int(self.eoff[-1]):
            raise RuntimeError("unknowns and equations differ in number")
        self.upos, self.epos = {}, {}
        for blocks, offs, pos in ((ub, self.uoff, self.upos), (eb, self.eoff, self.epos)):
            for (v, nodes), off in zip(blocks, offs):
                p = -np.ones(n, dtype=np.int64)
                p[nodes] = off + np.arange(len(nodes))
                pos[v] = p

    def _array(self, var):
        s = self.s
        return s.psi if var == PSI else (s.phip if var == HOLES else s.phin)

    def get(self):
        a = self.s.A
        return np.concatenate([self._array(v)[a][nodes] for v, nodes in self.ublocks])

    def set(self, x):
        a = self.s.A
        for (v, nodes), off in zip(self.ublocks, self.uoff):
            arr = self._array(v)
            vals = arr[a]
            vals[nodes] = x[off:off + len(nodes)]
            arr[a] = vals

    def residual_full(self):
        """The residual of every equation at every active node, per variable (the solver's own expressions)."""
        s = self.s
        out = {}
        if self.coupled:
            for c in self.carriers:
                s._sigma(c)
            if self.recombine:
                s._recombination()
        # ψ: the Poisson residual itself (Σ k2 (ψ_nb − ψ) + q/ε·charge) / (2·k2xyz), in volts; PC3S's update is this
        # divided by 1 + q/ε·(p + n)·vf/(2·Vt·k2xyz) > 0 (same zeros), a factor that makes its rows vanish under
        # strong accumulation. φ: PC3S's update (its denominator Σ k2·σ_nb > 0 does not depend on the node's φ).
        out[PSI] = s._equation_terms(PSI)[0] / (2 * s.k2xyz)
        for c in self.carriers:
            out[c] = s._update(c)
        return out

    def residual(self):
        """The residual vector, evaluated in long double (the equations' terms cancel to round-off near the solution,
        and on nearly singular modes — a floating emitter, Open mode's split — double-precision noise would set the
        accuracy), rounded to double."""
        s = self.s
        names = ("psi", "phip", "phin", "sigp", "sign", "R", "sR")
        saved = {k: getattr(s, k) for k in names}
        try:
            for k in names:
                setattr(s, k, saved[k].astype(np.longdouble))
            full = {v: np.asarray(r, dtype=float) for v, r in self.residual_full().items()}
        finally:
            for k in ("psi", "phip", "phin"):
                setattr(s, k, getattr(s, k).astype(float) if getattr(s, k).dtype != float else getattr(s, k))
            for k in ("sigp", "sign", "R", "sR"):
                setattr(s, k, np.asarray(getattr(s, k), dtype=float))
        return np.concatenate([full[v][nodes] for v, nodes in self.eblocks]), full

    def jacobian_complex_step(self, nbr, color):
        """The Jacobian of the residual vector by complex steps (kept as the reference of the analytic one; exact to round-off: the residual's expressions are
        analytic in the state, comparisons act on the real part), one evaluation per colour and variable."""
        s = self.s
        a = s.A
        names = ("psi", "phip", "phin", "sigp", "sign", "R", "sR")
        saved = {k: getattr(s, k) for k in names}
        for k in names:
            setattr(s, k, saved[k].astype(complex))
        rows, cols, vals = [], [], []
        ncol = int(color.max()) + 1
        cn = color[nbr]                                        # (N, 7) colours of each row's stencil nodes
        h = 1e-30
        try:
            for v, nodes in self.ublocks:
                if not len(nodes):
                    continue
                posv = self.upos[v]
                name = "psi" if v == PSI else ("phip" if v == HOLES else "phin")
                base = getattr(s, name)
                for k in range(ncol):
                    pert = nodes[color[nodes] == k]
                    if not len(pert):
                        continue
                    pm = np.zeros(self.n, bool)
                    pm[pert] = True
                    arr = base.copy()
                    vals_ = arr[a]
                    vals_[pert] = vals_[pert] + 1j * h
                    arr[a] = vals_
                    setattr(s, name, arr)
                    full1 = self.residual_full()
                    setattr(s, name, base)
                    # the perturbed node in each row's stencil (at most one of colour k)
                    hit = (cn == k) & pm[nbr]
                    has = hit.any(axis=1)
                    rr = np.nonzero(has)[0]
                    cnode = nbr[rr, np.argmax(hit[rr], axis=1)]
                    ccol = posv[cnode]
                    for ve, _ in self.eblocks:
                        pe = self.epos[ve]
                        ok = pe[rr] >= 0
                        r_ok = rr[ok]
                        rows.append(pe[r_ok])
                        cols.append(ccol[ok])
                        vals.append(full1[ve][r_ok].imag / h)
        finally:
            for k in names:
                setattr(s, k, saved[k])
        self.residual_full()                                  # σ, R of the real state
        m = self.size
        return coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(m, m)).tocsc()



    jacobian = jacobian_complex_step

    # ------------------------------------------------------------ Gate N9: the analytic Jacobian
    def _pointwise(self):
        """Derivatives of the pointwise quantities with respect to the node's own ψ, φp, φn, by complex steps (each
        quantity depends on its own node only, so one evaluation per variable perturbs every node at once):
        σp, σn, R, the surface recombination sR (per column, with respect to the column's surface node), and the
        Poisson numerator's source q/ε·charge. Returns {var: dict(sigp, sign, R, sR, chg)} on the active nodes (sR on
        the active surface nodes' columns, as arrays over the active nodes)."""
        s = self.s
        a = s.A
        names = ("psi", "phip", "phin", "sigp", "sign", "R", "sR")
        saved = {k: getattr(s, k) for k in names}
        h = 1e-30
        col = (a[0], a[1])
        out = {}
        try:
            for v, name in ((PSI, "psi"), (HOLES, "phip"), (ELECTRONS, "phin")):
                for k in names:
                    setattr(s, k, saved[k].astype(complex))
                arr = getattr(s, name)
                arr[a] = arr[a] + 1j * h
                s._sigma(HOLES)
                s._sigma(ELECTRONS)
                d = dict(sigp=s.sigp[a].imag / h, sign=s.sign[a].imag / h)
                if self.recombine:
                    s._recombination()
                    d["R"] = s.R[a].imag / h
                    d["sR"] = s.sR[col].imag / h
                else:
                    d["R"] = d["sR"] = np.zeros(self.n)
                d["chg"] = s._equation_terms(PSI)[0].imag / h          # neighbour differences cancel
                out[v] = d
        finally:
            for k in names:
                setattr(s, k, saved[k])
        return out

    def jacobian_analytic(self, nbr):
        """The Jacobian of the residual vector: the stencil couplings of ``_update`` / ``_equation_terms`` assembled
        by hand, the pointwise derivatives from :meth:`_pointwise`. Needs σp, σn, R and sR of the
        current (real) state, which :meth:`residual` leaves behind."""
        s = self.s
        a = s.A
        n = self.n
        K = 2 * s.k2xyz
        coef = np.array((0.0, s.k2x, s.k2x, s.k2y, s.k2y, s.k2z, s.k2z))
        loc = self._pointwise()
        own = np.arange(n)
        ents = []                                              # (eq var, row nodes, col var, col nodes, values)
        # ψ rows: Σ k (ψ_m − ψ_i)/(2K) + q/ε·charge/(2K)
        for m in range(1, 7):
            if coef[m] == 0:
                continue
            ents.append((PSI, own, PSI, nbr[:, m], np.full(n, coef[m] / K)))
            ents.append((PSI, own, PSI, own, np.full(n, -coef[m] / K)))
        for v in (PSI, HOLES, ELECTRONS):
            ents.append((PSI, own, v, own, loc[v]["chg"] / K))
        # φ rows: num/den − P_i
        vf = s.vfA
        L = s.dz * s.cos
        surf = s.surfA
        for c in self.carriers:
            S = (s.sigp if c == HOLES else s.sign)[a]
            P = (s.phip if c == HOLES else s.phin)[a]
            dS = {v: loc[v]["sigp" if c == HOLES else "sign"] for v in (PSI, HOLES, ELECTRONS)}
            sign = 1.0 if c == HOLES else -1.0
            surf_term = np.where(surf, s.sR[a[0], a[1]] / L, 0.0)
            gr = (s.generation[a] - s.R[a]) * vf - surf_term
            src = sign * Q * gr / S
            num = src.copy()
            den = np.zeros(n)
            for m in range(1, 7):
                if coef[m] == 0:
                    continue
                j = nbr[:, m]
                num += coef[m] * S[j] * P[j]
                den += coef[m] * S[j]
            u = num / den
            for m in range(1, 7):
                if coef[m] == 0:
                    continue
                j = nbr[:, m]
                w = coef[m] / den
                ents.append((c, own, c, j, w * (S[j] + (P[j] - u) * dS[c][j])))
                ents.append((c, own, PSI, j, w * (P[j] - u) * dS[PSI][j]))
                if s.schenk or s.klaassen:                     # F18, K1: σ also depends on the other carrier's φ (the shift; the mobility)
                    o = ELECTRONS if c == HOLES else HOLES
                    ents.append((c, own, o, j, w * (P[j] - u) * dS[o][j]))
            ents.append((c, own, c, own, np.full(n, -1.0)))
            for v in (PSI, HOLES, ELECTRONS):
                dgr = -loc[v]["R"] * vf - np.where(surf, loc[v]["sR"] / L, 0.0)
                dsrc = sign * Q * (dgr / S - gr * dS[v] / S ** 2)
                ents.append((c, own, v, own, dsrc / den))
        rows, cols, vals = [], [], []
        for ve, rn, vc, cn, val in ents:
            if vc not in self.upos:
                continue
            pe, pu = self.epos[ve][rn], self.upos[vc][cn]
            ok = (pe >= 0) & (pu >= 0)
            rows.append(pe[ok])
            cols.append(pu[ok])
            vals.append(np.asarray(val, dtype=float)[ok])
        m = self.size
        return coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(m, m)).tocsr()


# ---------------------------------------------------------------- Gate N9: the linear solver
DIRECT_LIMIT = 20_000       #: unknowns above which the block preconditioner replaces the full LU (any grid)
GMRES_RESTART = 60
GMRES_ETA_MAX = 1e-4        #: GMRES relative tolerance of a Newton step far from the solution (inexact Newton) …
GMRES_ETA_MIN = 1e-10       #: … tightened to merit/Vt near it, but not below this
GMRES_MAXITER = 3           #: GMRES restart cycles per Newton step
GMRES_ACCEPT = 1e-3         #: a GMRES result stopping short of its tolerance is still an inexact Newton step if its
                            #: relative residual is below this (on nearly singular systems, e.g. a floating
                            #: surface, GMRES can stall a little above a tight tolerance)
REFRESH_ITS = 30            #: GMRES iterations above which the preconditioner is rebuilt from the current Jacobian
COARSE_MIN = 20_000         #: unknowns above which a cold start with generation on a 3D grid first solves at
                            #: half the resolution
ND_LEAF = 32


def _nd_order(xyz, leaf=ND_LEAF):
    """A geometric nested-dissection ordering of grid nodes (rows of ``xyz``, integer (i, j, k)): split the box at the
    middle plane of its longest extent, order both halves recursively, the plane last."""
    out = []
    stack = [(np.arange(len(xyz)), False)]
    # iterative post-order: (indices, expanded)
    while stack:
        idx, done = stack.pop()
        if done or len(idx) <= leaf:
            out.append(idx)
            continue
        pts = xyz[idx]
        ext = pts.max(axis=0) - pts.min(axis=0)
        ax = int(np.argmax(ext))
        if ext[ax] == 0:
            out.append(idx)
            continue
        vals = np.unique(pts[:, ax])
        mid = vals[len(vals) // 2]
        # pushed in reverse: left, right, then the separator plane
        stack.append((idx[pts[:, ax] == mid], True))
        stack.append((idx[pts[:, ax] > mid], False))
        stack.append((idx[pts[:, ax] < mid], False))
    return np.concatenate(out) if out else np.arange(0)


class _Precond:
    """A factorised Newton matrix used as GMRES preconditioner. Rows and columns equilibrated from
    the matrix it was built from (largest |entry| 1). ``block``: block Gauss–Seidel over the variables (ψ, φp, φn), each
    diagonal block an exact SuperLU factor in a geometric nested-dissection ordering, the coupling blocks below the
    diagonal applied exactly; otherwise SciPy's SuperLU of the whole matrix (COLAMD)."""

    def __init__(self, J, sys_, block):
        from scipy.sparse import diags
        J = J.tocsr()
        self.r = 1.0 / np.maximum(abs(J).max(axis=1).toarray().ravel(), 1e-300)
        Jr = diags(self.r) @ J
        self.c = 1.0 / np.maximum(abs(Jr).max(axis=0).toarray().ravel(), 1e-300)
        A = (Jr @ diags(self.c)).tocsr()
        self.J0 = J
        self.n = A.shape[0]
        self.block = block
        if not block:
            self.lu = splu(A.tocsc())
            return
        xyz = np.stack(sys_.s.A, axis=1)
        self.sl, self.perm, self.diag = [], [], []
        for (v, nodes), off in zip(sys_.ublocks, sys_.uoff):
            if not len(nodes):
                continue
            sl = slice(int(off), int(off) + len(nodes))
            perm = _nd_order(xyz[nodes])
            B = A[sl, sl][perm][:, perm].tocsc()
            self.sl.append(sl)
            self.perm.append(perm)
            self.diag.append(splu(B, permc_spec="NATURAL"))
        self.low = {(i, j): A[self.sl[i], self.sl[j]] for i in range(len(self.sl)) for j in range(i)}

    def _apply(self, v):
        if not self.block:
            return self.lu.solve(v)
        y = np.zeros_like(v)
        for i, sl in enumerate(self.sl):
            rhs = v[sl].copy()
            for j in range(i):
                rhs -= self.low[(i, j)] @ y[self.sl[j]]
            perm = self.perm[i]
            z = np.empty_like(rhs)
            z[perm] = self.diag[i].solve(rhs[perm])
            y[sl] = z
        return y

    def solve(self, J, rhs, eta=GMRES_ETA_MIN):
        """Solve J·x = rhs: directly if J is the matrix factorised, else by GMRES with relative tolerance ``eta``
        (a stop short of it with a relative residual below GMRES_ACCEPT is accepted) preconditioned by the
        factorisation. Returns (x, GMRES iterations, converged)."""
        from scipy.sparse import diags
        b = self.r * rhs
        if J is self.J0 and not self.block:
            y = self.lu.solve(b)
            return self.c * y, 0, bool(np.all(np.isfinite(y)))
        A = diags(self.r) @ J.tocsr() @ diags(self.c)
        M = LinearOperator(A.shape, self._apply)
        its = [0]
        y, info = gmres(A, b, M=M, rtol=eta, atol=0.0, restart=GMRES_RESTART, maxiter=GMRES_MAXITER,
                        callback=lambda _: its.__setitem__(0, its[0] + 1), callback_type="pr_norm")
        ok = bool(np.all(np.isfinite(y)))
        if ok and info != 0:                       # stagnated short of the tolerance: accept an inexact Newton step
            nb = float(np.linalg.norm(b))
            ok = nb == 0 or float(np.linalg.norm(A @ y - b)) <= GMRES_ACCEPT * nb
        return self.c * y, its[0], ok


def _is_3d(s):
    return s.nx > 1 and s.ny > 1 and s.k2x > 0 and s.k2y > 0


def _cache_key(s, sys_):
    import hashlib
    h = hashlib.sha256()
    for v, nodes in sys_.ublocks:
        h.update(str(v).encode())
        h.update(np.ascontiguousarray(nodes).tobytes())
    return (s._resets, s.mode, h.hexdigest())


def _newton(s, carriers, pin_open, tol, n_max, hist=None):
    """Newton iterations of one stage: a fresh analytic Jacobian every step, solved by GMRES preconditioned by the
    last factorisation (rebuilt when GMRES needs more than REFRESH_ITS iterations or fails), kept on the PC3S object
    for the next solve with the same grid, mode and unknowns. Returns (steps, converged)."""
    nbr, _ = _stencil(s)
    sys_ = _System(s, carriers, pin_open)
    vt = s.vt
    x = sys_.get()
    sys_.set(x)
    g, full = sys_.residual()
    merit = float(np.max(np.abs(g))) if len(g) else 0.0
    if sys_.size == 0:
        return 0, True
    block = sys_.size > DIRECT_LIMIT or _is_3d(s)
    key = _cache_key(s, sys_)
    cache = s.__dict__.get("_newton_prec")
    prec = cache[1] if cache is not None and cache[0] == key else None
    s.newton_stats = st = dict(factorisations=0, gmres_iterations=0, steps=0)
    for step in range(1, n_max + 1):
        if not np.isfinite(merit):
            return step, False
        J = sys_.jacobian_analytic(nbr)
        fresh = prec is None
        if fresh:
            prec = _Precond(J, sys_, block)
            st["factorisations"] += 1
        eta = min(GMRES_ETA_MAX, max(GMRES_ETA_MIN, merit / vt))      # inexact Newton, exact near the solution
        dx, its, ok = prec.solve(J, -g, eta)
        st["gmres_iterations"] += its
        if (not ok or its > REFRESH_ITS) and not fresh:
            prec = _Precond(J, sys_, block)
            st["factorisations"] += 1
            dx, its, ok = prec.solve(J, -g, eta)
            st["gmres_iterations"] += its
        if not ok:
            s._newton_prec = None
            return step, False
        s._newton_prec = (key, prec)
        big = float(np.max(np.abs(dx)))
        # componentwise limiting (as PC3S's RefineLocal limits its updates, with a wider bound): a change of
        # Δ becomes Δ·c/(|Δ| + c), c = MAX_STEP_VT·Vt; small steps are the plain Newton step
        c = MAX_STEP_VT * vt
        step_ = dx * c / (np.abs(dx) + c)
        x = x + step_
        sys_.set(x)
        g, full = sys_.residual()
        merit = float(np.max(np.abs(g)))
        alpha = float(np.max(np.abs(step_))) / big if big > 0 else 1.0
        st["steps"] = step
        if hist is not None:
            hist.append((merit, alpha * big, alpha))
        if big <= tol * vt or merit <= 1e-3 * tol * vt:
            return step, True
    return n_max, False


# ---------------------------------------------------------------- Gate N9: starting points
def _apply_start(s, carriers, phip, phin):
    """Set the free φ of ``carriers`` on the active nodes from the given arrays (over the active nodes); the
    contacted nodes keep the values PC3S's initialisation gave them for this solve."""
    a = s.A
    for c, src in ((HOLES, phip), (ELECTRONS, phin)):
        if c not in carriers:
            continue
        arr = s.phip if c == HOLES else s.phin
        free = ~s._cmask[c][a]
        vals = arr[a]
        vals[free] = src[free]
        arr[a] = vals


def _coarse_state(s, mode, voltage):
    """Solve the same device at half the resolution (same mode, voltage, generation mapped to the nearest coarse
    node) and interpolate φp, φn trilinearly onto this grid's active nodes: (φp, φn), ψ being left to PC3S's
    start from these φ (an interpolated ψ is a poor start at the junction); None if that fails."""
    from dataclasses import replace
    from scipy.interpolate import RegularGridInterpolator
    from scipy.ndimage import distance_transform_edt
    res = s.hz // 2
    if res < 10:
        return None
    try:
        c = type(s)(replace(s.dev, resolution=res), s.numerics)
        xf, yf, zf = s.coordinates()
        xc, yc, zc = c.coordinates()
        near = lambda fine, coarse: np.clip(np.searchsorted(fine, coarse), 0, len(fine) - 1)
        ix, iy, iz = near(xf, xc), near(yf, yc), near(zf, zc)
        c.generation = np.where(c.active, s.generation[np.ix_(ix, iy, iz)], 0.0)
        c.total_generation = s.total_generation
        r = solve_nodes_newton(c, mode, voltage)
        if not r.converged:
            return None
        _, inds = distance_transform_edt(~c.active, return_indices=True)
        a = s.A
        pts = np.stack([xf[a[0]], yf[a[1]], zf[a[2]]], axis=1)
        out = []                                        # ψ: PC3S's start from these φ (see solve_nodes_newton)
        for arr in (c.phip, c.phin):
            filled = arr[tuple(inds)]
            f = RegularGridInterpolator((xc, yc, zc), filled, bounds_error=False, fill_value=None)
            out.append(f(pts))
        return tuple(out)
    except Exception:                                   # a start only: on any failure, PC3S's own start
        return None


def _flat_band(s):
    conv, n_max = s.dev.convergence, s.dev.max_iterations
    fb = 0
    for fb in range(1, n_max + 1):
        for _ in range(N_PSI_LOOPS):
            mdp = s._refine_local(PSI)
        if mdp < conv:
            break
    return fb


def solve_nodes_newton(s, mode=None, voltage=None):
    """PC3S's SolveNodes with the fixed point found by Newton's method."""
    d = s.dev
    s.mode = s.mode if mode is None else mode
    v = d.voltage if voltage is None else voltage
    s.voltage = v * 0.001 if s.mode == LATERAL else (0.0 if s.mode == OPEN else v)
    shp = (s.nx, s.ny, s.nz)
    s._cmask = {HOLES: s._contact_mask(HOLES), ELECTRONS: s._contact_mask(ELECTRONS)}
    s.sS = s._surface_velocity()
    s.sQ = s._surface_charge()
    conv, n_max = d.convergence, d.max_iterations

    def init():
        s.sigp, s.sign, s.R = np.zeros(shp), np.zeros(shp), np.zeros(shp)
        s.sR = np.zeros((s.nx, s.ny))
        s._init_phi()
        s._init_psi()

    g = s.total_generation
    early = s.mode == FLATBAND or (g == 0 and s.voltage == 0)
    if s.mode == LATERAL:
        carriers = (HOLES,) if s.surface_type == PTYPE else (ELECTRONS,)
    else:
        carriers = (HOLES, ELECTRONS)
    starts = []
    if not early and _is_3d(s) and 3 * len(s.A[0]) > COARSE_MIN and g > 0:   # dark: PC3S's start is as good
        starts.append("coarse")
    starts.append("pc3s")
    it, ok, fb, hist = 0, False, 0, []
    for start in starts:
        init()
        state = None
        if start == "coarse":
            state = _coarse_state(s, s.mode, v)
            if state is None:
                continue
        if state is not None:                            # coarse start: φ interpolated, ψ from PC3S's start
            _apply_start(s, carriers, *state)
            s._init_psi()
        fb = _flat_band(s)                               # PC3S's flat-band loop, unchanged (module docstring)
        s.flat_band_loops = fb
        if early:
            break
        hist = []
        try:
            it, ok = _newton(s, carriers, s.mode == OPEN, conv, n_max, hist)
        except Exception:
            if start == "pc3s":
                raise
            ok = False
        if ok:
            break
    s.flat_band_loops = fb
    rb = rs = rt = 0.0
    lat = 0.0
    if s.mode != LATERAL:
        s._recombination()
        rb = s.volume_average(s.R) * s.H
        rs = s.surface_average(s.sR) / s.cos
        rt = rb + rs
    if early:
        return SolveResult(s.mode, s.voltage, True, 0, fb, rt, rb, rs, 0.0, g, residuals=s.residuals(psi_only=True))
    for c in carriers:
        s._sigma(c)
    if s.mode != LATERAL:
        s._recombination()
        rb = s.volume_average(s.R) * s.H
        rs = s.surface_average(s.sR) / s.cos
        rt = rb + rs
        if not np.isfinite(rt) or abs(Q * rt) > 1000.0:
            ok = False
    else:
        lat = s.lateral_current((s.nx - 1) // 2)
    return SolveResult(s.mode, s.voltage, ok, it, fb, rt, rb, rs, lat, g, tuple(hist), residuals=s.residuals())

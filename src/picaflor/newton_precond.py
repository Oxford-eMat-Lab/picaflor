"""The preconditioner of the Newton stage
(:mod:`picaflor.outer_newton`) with the bulk coupling.

The Newton stage's unknowns are the surface values (ln Γ, Ψ/Vt on both faces) and the bulk source coefficients; its
Jacobian has the blocks J_ss (surface equations / surface values), J_sc (surface equations / coefficients), J_cs and
J_cc. The basic preconditioner is PC3D's surface Jacobian on J_ss and −1 on J_cc. PC3D's surface Jacobian replaces the
bulk's response to the surface values — a Dirichlet-to-Neumann map, diagonal in the lateral Fourier modes — by its
diagonal in real space on the same face, and the coupling J_sc is left out; GMRES then needs many iterations, more on
finer grids. This preconditioner is block upper triangular:

- coefficients: −1 (J_cc is close to −1 on its diagonal);
- the coupling J_sc applied exactly, as a finite difference of the *surface* residual alone (the nodal flux errors at
  fixed coefficients, which needs no bulk evaluation);
- the surface block, from a model of J_ss: PC3D's own surface Jacobian with its diagonal approximation of the bulk
  terms replaced by the exact bulk terms (both faces, in Fourier form):

  - 2D: the model as a dense matrix, LU-factorised. PC3D's 2D surfaces have a second column of nodes, a mirror copy
    of the first whose gradients come from the first column's transform: its own Γ and Ψ enter its equations only
    through local terms. An unknown no equation depends on (its Ψ where it has neither lateral conduction nor a
    contact) keeps PC3D's diagonal entry, as PC3D's matrix does, so the model is regular;
  - 3D: the model's part diagonal in the lateral Fourier modes (a 4 × 4 block per mode), then one correction with
    PC3D's surface Jacobian (sparse LU) on the residual of the exact J_ss (finite difference of the surface residual).

The model works in the columns Γ/Γ_ref and Ψ/Vt (balanced 4 × 4 blocks; ln Γ is Γ/Γ_ref scaled by Γ_ref/Γ) and the
rows scaled as the Newton stage scales them. Everything is evaluated at the state where the preconditioner is built,
so it is a fixed linear operator for GMRES.
"""
from __future__ import annotations

import numpy as np
from scipy.linalg import lu_factor, lu_solve
from scipy.sparse.linalg import LinearOperator

FRONT, REAR = 0, 1
HOLES, ELECTRONS = 0, 1
GAMMA, PSI = 0, 1
DENSE_2D_MAX = 6000                 #: largest 2D surface system factorised densely (4·nx·2; 750 harmonics)
CHUNK = 20000                       #: matrix entries per batch in the 3D mode-diagonal weights


def surface_residual(sysn, u):
    """The scaled nodal flux errors at u with the coefficients of u: the surface rows of the Newton residual, without
    the bulk (the solver state is left at u's surface values)."""
    sv = sysn.sv
    sysn.set(u)
    sv._calc_ab()
    sv._surface_grad()
    sv._surface_recombination()
    return np.moveaxis(sysn._flux_errors(), 1, -1).ravel() * sysn.rscale


def _local_entries(sysn, s):
    """PC3D's surface Jacobian of face s minus its diagonal approximation of the bulk terms, in the model's units:
    rows (node, carrier) scaled by the Newton row scaling, columns (node, Γ/Γ_ref | Ψ/Vt). Returns rows, cols, values
    (face-local indices 2·node + carrier / var) and the removed approximation (scaled) per diagonal entry."""
    sv = sysn.sv
    e = sv.eq
    rows, cols, vals = [], [], []

    def put(r, c, v):
        rows.append(np.asarray(r).ravel())
        cols.append(np.asarray(c).ravel())
        vals.append(np.asarray(v, dtype=float).ravel())
    sv._jacobian_entries(s, put, put)                  # duplicates are summed below (as the sparse matrix sums them)
    g = sv.sGamma[s]
    dn, dp = sv._dnp(g)
    dn, dp = np.broadcast_to(dn, g.shape), np.broadcast_to(dp, g.shape)
    p, n = e.p0 + g, e.n0 + g
    a_g, a_p = sv.abs_dgrad_gamma, sv.abs_dgrad_psi
    nn = g.size
    idx = np.arange(nn)
    # PC3D's diagonal approximations of the bulk terms (solver._diag_terms), natural units
    for c, v, arr in ((HOLES, GAMMA, dp * -a_g), (HOLES, PSI, dp * p * -a_p / e.vt),
                      (ELECTRONS, GAMMA, dn * -a_g), (ELECTRONS, PSI, dn * n * a_p / e.vt)):
        rows.append(2 * idx + c)
        cols.append(2 * idx + v)
        vals.append(-np.ravel(arr))
    R, C, V = np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)
    r = sysn.rscale.reshape(2, -1, 2)[s]                # (node, carrier)
    scale = r[R // 2, R % 2] * np.where(C % 2 == PSI, e.vt, sysn.gref)
    V = V * scale
    approx = np.zeros(2 * nn)
    np.add.at(approx, R[-4 * nn:], -V[-4 * nn:])
    return R, C, V, approx


def _bulk_terms(sysn):
    """The exact bulk terms of the surface equations: for face s, carrier c and source face s2, the row coefficients
    (scaled) of the Γ and Ψ columns and the Fourier symbols T^G, T^P of ∂(grad Γ, grad Ψ)_s/∂(Γ, Ψ)_s2."""
    sv = sysn.sv
    e = sv.eq
    b3d = sysn.b3d
    end = (lambda a, k: a[:, :, k]) if b3d else (lambda a, k: a[:, k])
    TG = {(FRONT, FRONT): -end(sv.CgA, 0), (FRONT, REAR): end(sv.CgB, 0),
          (REAR, FRONT): -end(sv.CgA, -1), (REAR, REAR): end(sv.CgB, -1)}
    TP = {(FRONT, FRONT): -end(sv.CpA, 0), (FRONT, REAR): end(sv.CpB, 0),
          (REAR, FRONT): -end(sv.CpA, -1), (REAR, REAR): end(sv.CpB, -1)}
    r = sysn.rscale.reshape(sv.sGamma.shape + (2,))
    out = []
    for s in (FRONT, REAR):
        g = sv.sGamma[s]
        dn, dp = sv._dnp(g)
        dn, dp = np.broadcast_to(dn, g.shape), np.broadcast_to(dp, g.shape)
        sign = 1.0 if s == FRONT else -1.0
        aG = {HOLES: sign * dp * r[s][..., HOLES] * sysn.gref, ELECTRONS: sign * dn * r[s][..., ELECTRONS] * sysn.gref}
        aP = {HOLES: sign * dp * (e.p0 + g) * r[s][..., HOLES], ELECTRONS: -sign * dn * (e.n0 + g) * r[s][..., ELECTRONS]}
        for c in (HOLES, ELECTRONS):
            for s2 in (FRONT, REAR):
                out.append((s, c, s2, aG[c], TG[(s, s2)], aP[c], TP[(s, s2)]))
    return out


# ---------------------------------------------------------------- 2D: the dense model
def dense_model_2d(sysn):
    """The surface Jacobian model of a 2D solver, reduced to the first column of nodes: the dense matrix (rows: each
    node's equations averaged over the columns; columns: the first column's unknowns, which the mirror columns copy),
    the row-averaging matrix and, for every unknown, its column-0 index. Full layout (face, i, j, carrier/var)."""
    sv = sysn.sv
    nx, ny = sv.nx, sv.ny
    nn = nx * ny
    ns = 4 * nn
    m = np.zeros((ns, ns))
    approx = np.zeros(ns)
    for s in (FRONT, REAR):
        R, C, V, a = _local_entries(sysn, s)
        np.add.at(m, (s * 2 * nn + R, s * 2 * nn + C), V)
        approx[s * 2 * nn:(s + 1) * 2 * nn] = a
    ii = np.arange(nx)
    for s, c, s2, aG, tG, aP, tP in _bulk_terms(sysn):
        og = sv.f2rX @ (tG[:, None] * sv.r2fX)            # (i, i'), acting on the transformed column j = 0
        op = sv.f2rX @ (tP[:, None] * sv.r2fX)
        for j in range(ny):
            rw = s * 2 * nn + 2 * (ii * ny + j) + c
            m[np.ix_(rw, s2 * 2 * nn + 2 * (ii * ny) + GAMMA)] += aG[:, j][:, None] * og
            m[np.ix_(rw, s2 * 2 * nn + 2 * (ii * ny) + PSI)] += aP[:, j][:, None] * op
    # tie the mirror columns to the first one (entry 50): the reduced model acts on column 0's unknowns (each
    # column's entries summed into it) with each node's rows averaged over the columns
    k = np.arange(ns)
    face, local = k // (2 * nn), k % (2 * nn)
    node, var = local // 2, local % 2
    i, j = node // ny, node % ny
    tie = face * 2 * nn + 2 * (i * ny) + var            # the same unknown / equation in column 0
    keep = np.flatnonzero(j == 0)
    pos = np.full(ns, -1)
    pos[keep] = np.arange(keep.size)
    red = np.zeros((keep.size, ns))
    red[pos[tie], k] = 1.0 / ny                        # each node's rows averaged over the columns
    rm = red @ m
    m0 = np.zeros((keep.size, keep.size))
    np.add.at(m0.T, pos[tie], rm.T)                    # the mirror unknowns' columns summed into column 0's
    free = np.flatnonzero(np.abs(m0).max(axis=0) == 0)
    m0[free, free] = approx[keep][free]
    return m0, red, pos[tie]


# ---------------------------------------------------------------- 3D: the mode-diagonal model
def mode_blocks_3d(sysn):
    """The 4 × 4 blocks (rows (face, carrier), columns (face, var)) of the 3D surface Jacobian model on its lateral
    Fourier modes' diagonal, shape (nx·ny, 4, 4). PC3D's local terms enter through their exact mode-diagonal weights
    (Σ r2f[m, i]·f2r[i', m] over the matrix entries), the bulk terms exactly (row coefficients weighted likewise)."""
    sv = sysn.sv
    nx, ny = sv.nx, sv.ny
    blocks = np.zeros((nx, ny, 4, 4))
    for s in (FRONT, REAR):
        R, C, V, _ = _local_entries(sysn, s)
        nr, car, nc, var = R // 2, R % 2, C // 2, C % 2
        ir, jr, ic, jc = nr // ny, nr % ny, nc // ny, nc % ny
        for c in (HOLES, ELECTRONS):
            for v in (GAMMA, PSI):
                sel = np.flatnonzero((car == c) & (var == v))
                for k in range(0, sel.size, CHUNK):
                    q = sel[k:k + CHUNK]
                    U = sv.r2fX[:, ir[q]] * sv.f2rX[ic[q], :].T
                    W = sv.r2fY[:, jr[q]] * sv.f2rY[jc[q], :].T
                    blocks[:, :, 2 * s + c, 2 * s + v] += (U * V[q]) @ W.T
    wx = sv.r2fX * sv.f2rX.T
    wy = sv.r2fY * sv.f2rY.T
    for s, c, s2, aG, tG, aP, tP in _bulk_terms(sysn):
        blocks[:, :, 2 * s + c, 2 * s2 + GAMMA] += (wx @ aG @ wy.T) * tG
        blocks[:, :, 2 * s + c, 2 * s2 + PSI] += (wx @ aP @ wy.T) * tP
    return blocks.reshape(nx * ny, 4, 4)


def _mode_solver(sysn, blocks):
    sv = sysn.sv
    nx, ny = sv.nx, sv.ny
    binv = np.linalg.inv(blocks)
    to_ln = sysn.gref / sysn.dgamma()

    def solve(r):
        rr = r.reshape(2, nx, ny, 2)
        rh = np.stack([sv.r2fX @ rr[f, :, :, c] @ sv.r2fY.T for f in (FRONT, REAR) for c in (HOLES, ELECTRONS)], -1)
        x = np.einsum("kab,kb->ka", binv, rh.reshape(nx * ny, 4)).reshape(nx, ny, 4)
        out = np.empty((2, nx, ny, 2))
        for a, (f, v) in enumerate(((FRONT, GAMMA), (FRONT, PSI), (REAR, GAMMA), (REAR, PSI))):
            out[f, :, :, v] = sv.f2rX @ x[:, :, a] @ sv.f2rY.T
        out[..., GAMMA] *= to_ln
        return out.ravel()
    return solve


# ---------------------------------------------------------------- the preconditioner
def build(sysn, surface_lu, fd_eps):
    """The block upper-triangular preconditioner at the solver's present state (the Newton unknowns ``sysn.get()``).
    ``surface_lu(r)``: the basic surface solve (PC3D's surface Jacobian of each face). Returns a LinearOperator; raises
    if the model is not usable (the caller then keeps the basic preconditioner)."""
    n, ns = sysn.size, 2 * sysn.nsurf
    u0 = sysn.get()
    f0 = surface_residual(sysn, u0)
    h = fd_eps * (1.0 + float(np.max(np.abs(u0))))

    def jsurf(v):
        """Surface rows of J v at u0 (finite difference of the surface residual)."""
        nv = float(np.max(np.abs(v)))
        if nv == 0:
            return np.zeros(ns)
        eps = h / nv
        return (surface_residual(sysn, u0 + eps * v) - f0) / eps

    if sysn.b3d:
        blocks = mode_blocks_3d(sysn)
        if not np.all(np.isfinite(blocks)):
            raise FloatingPointError("non-finite mode blocks")
        modes = _mode_solver(sysn, blocks)
        zc = np.zeros(n - ns)

        def ssolve(r):
            x1 = modes(r)
            return x1 + surface_lu(r - jsurf(np.concatenate([x1, zc])))
    else:
        if 4 * sysn.sv.nx * sysn.sv.ny > DENSE_2D_MAX:
            raise ValueError("2D surface system too large for the dense model")
        m0, red, tie = dense_model_2d(sysn)
        if not np.all(np.isfinite(m0)):
            raise FloatingPointError("non-finite model")
        lu = lu_factor(m0, check_finite=False)
        if not np.all(np.isfinite(lu[0])) or np.min(np.abs(np.diag(lu[0]))) == 0:
            raise np.linalg.LinAlgError("singular model")
        back = np.ones(ns)
        back[GAMMA::2] = sysn.gref / sysn.dgamma().ravel()

        def ssolve(r):
            return lu_solve(lu, red @ r, check_finite=False)[tie] * back

    def apply(v):
        xc = -v[ns:]
        r = v[:ns] - jsurf(np.concatenate([np.zeros(ns), xc]))
        return np.concatenate([ssolve(r), xc])
    return LinearOperator((n, n), apply)

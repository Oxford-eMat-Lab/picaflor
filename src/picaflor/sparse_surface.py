"""Alternative linear algebra for the final surface Newton step (PC3D's RefineSurfaces).

The matrix is always PC3D's (CalculateSurfaceJacobian): the solvers emit its entries (diagonal 2×2 blocks, then the
eight neighbour terms of the 9-point lateral stencil) through ``_jacobian_entries(s, put, add)``.

- ``surface_solver="banded"``: the entries go into row band storage and PC3D's unpivoted banded
  Doolittle runs on it with the same operations in the same order as on the dense matrix: bit-identical results with
  n·(4·ny + 7) numbers instead of n².
- ``surface_solver="sparse"`` (experimental): the entries go into a CSC matrix
  and SciPy's SuperLU (partial pivoting) solves it. It is more accurate than PC3D's unpivoted elimination on
  ill-conditioned surfaces, which is why it can differ from it by more than 1e-10 there.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu


def sparse_surface_matrix(solver, s):
    """The surface Jacobian of face ``s`` as a CSC matrix (duplicates summed)."""
    rows, cols, vals = [], [], []

    def put(r, c, v):
        rows.append(np.asarray(r).ravel())
        cols.append(np.asarray(c).ravel())
        vals.append(np.asarray(v, dtype=float).ravel())
    solver._jacobian_entries(s, put, put)
    n = 2 * solver.nx * solver.ny
    r, c, v = np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)
    return coo_matrix((v, (r, c)), shape=(n, n)).tocsc()


def sparse_surface_solve(solver, s, rhs):
    """Solve PC3D's surface Newton system of face ``s`` for the right-hand side ``rhs`` (sparse LU)."""
    return splu(sparse_surface_matrix(solver, s)).solve(np.asarray(rhs, dtype=float))


# ---------------------------------------------------------------- band storage (numerics Gate N2, "banded")
def band_surface_matrix(solver, s):
    """The surface Jacobian of face ``s`` in row band storage ``D[r, c − r + h]`` (h = 2·ny + 3, the half bandwidth
    PC3D uses), built with the same assignments and additions, in the same order, as the dense matrix."""
    ny, n = solver.ny, 2 * solver.nx * solver.ny
    h = (4 * ny + 7 - 1) // 2
    D = np.zeros((n, 2 * h + 1))

    def put(r, c, v):
        D[np.asarray(r), np.asarray(c) - np.asarray(r) + h] = v

    def add(r, c, v):
        np.add.at(D, (np.asarray(r), np.asarray(c) - np.asarray(r) + h), v)
    solver._jacobian_entries(s, put, add)
    return D, h


def lu_solve_band(D, h, v):
    """PC3D's banded LU without pivoting (Solver.LUSolve, as ``solver3d.lu_solve_banded`` performs it: Doolittle in
    place, each row update an outer product, then forward and back substitution) on row band storage. Every element
    receives the same operations in the same order as on the dense matrix, so the result is bit-identical; the
    storage is n·(2h + 1) numbers instead of n²."""
    from numpy.lib.stride_tricks import as_strided
    D = D.copy()
    v = np.array(v, dtype=float)
    n = D.shape[0]
    L = 2 * h + 1
    rs, es = D.strides
    for i in range(n):
        nmax = min(n - 1, i + h)
        w = nmax - i
        if w > 0:
            # column i below the diagonal: m[i+1+t, i] = D[i+1+t, h-1-t]
            colv = as_strided(D[i + 1:, h - 1:], shape=(w,), strides=(rs - es,))
            nzm = colv != 0
            if nzm.any():
                col = np.where(nzm, colv / D[i, h], 0.0)
                colv[...] = np.where(nzm, col, colv)
                # window m[i+1+t, i+1+u] = D[i+1+t, h+u-t]
                win = as_strided(D[i + 1:, h:], shape=(w, w), strides=(rs - es, es))
                win -= np.outer(col, D[i, h + 1:h + 1 + w])
    for i in range(n):
        nmin = max(0, i - h)
        v[i] -= D[i, h - (i - nmin):h] @ v[nmin:i]
    for i in range(n - 1, -1, -1):
        nmax = min(n - 1, i + h)
        v[i] -= D[i, h + 1:h + 1 + (nmax - i)] @ v[i + 1:nmax + 1]
        v[i] /= D[i, h]
    return v


def band_surface_solve(solver, s, rhs):
    D, h = band_surface_matrix(solver, s)
    return lu_solve_band(D, h, rhs)

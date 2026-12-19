"""Fast path of the 2D solver.

`Solver2DFast` follows Solver2D's iteration step for step. It replaces only the Python loops over surface nodes by
NumPy array operations that carry out, for every node, the same floating-point operations in the same order (sums
over the four quadrants are accumulated one quadrant at a time, as the loops do). On the development machine
NumPy's array and scalar exp/log give identical bits, so the fast path reproduces the PC3D path exactly there; on other
machines it agrees to at least 1e-10.
"""
from __future__ import annotations

import numpy as np

from . import state as st
from . import reverse as _rev
from .solver2d import (BL, BR, ELECTRONS, FRONT, GAMMA, HOLES, N_ELEMENT_NODES, N_ELEMENTS, PSI, REAR, TL, TR,
                       Solver2D)
from .units import Q
from .contacts import fold_minority_slopes, solver_has_minority, solver_minority     # Gate F2
from . import metal as _mtl                                                           # Gate F6
from . import skinrv as _srv                                                         # Gate F3


class Solver2DFast(Solver2D):
    def __init__(self, dev):
        super().__init__(dev)
        nx, ny = self.nx, self.ny
        i = np.arange(nx)
        j = np.arange(ny)
        self._il = np.where(i == 0, i + 1, i - 1)
        self._ir = np.where(i == nx - 1, i - 1, i + 1)
        self._jt = np.where(j == 0, j + 1, j - 1)
        self._jb = np.where(j == ny - 1, j - 1, j + 1)

    def _nodal_conductances(self, open_circuit):
        super()._nodal_conductances(open_circuit)
        self._quad_version = getattr(self, "_quad_version", 0) + 1

    # ---------------------------------------------------------- Phase F Gate F3 hooks
    def _lateral_of(self, s, c, ph):
        save = self.phi[s, c].copy()
        try:
            self.phi[s, c] = ph
            return self._lateral_all(s, c)
        finally:
            self.phi[s, c] = save

    def _surface_flux_face(self, s, c):
        return self._flux_all(s, c)

    # ---------------------------------------------------------- vectorised node functions
    def _lateral_tables(self):
        """Gather indices and coefficients per (surface, carrier), rebuilt when the conductances change. The
        coefficients qk·dx/dy and qk·dy/dx are formed exactly as the inline expression forms them."""
        key = self._quad_version
        if getattr(self, "_lat_key", None) == key:
            return self._lat
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        I, J = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        flat = lambda a, b: (a * ny + b).ravel()
        tab = {}
        for s in (FRONT, REAR):
            for c in (HOLES, ELECTRONS):
                q = self.quad[s, c]
                rows = []
                for k, ix, jy in ((TR, self._ir, self._jt), (TL, self._il, self._jt), (BL, self._il, self._jb),
                                  (BR, self._ir, self._jb)):
                    IX, JY = ix[:, None] + 0 * J, jy[None, :] + 0 * I
                    qk = q[:, :, k].ravel()
                    nz = qk != 0
                    if not nz.any():
                        continue
                    rows.append((flat(I, JY), flat(IX, JY), flat(IX, J), qk * dx / dy, qk * dy / dx, nz))
                tab[(s, c)] = rows
        self._lat_key, self._lat = key, tab
        return tab

    def _lateral_all(self, s, c):
        """Functions.LateralNodeFlowIn for every node: quadrants accumulated in the loop's order."""
        ph = self.phi[s, c].ravel()
        out = np.zeros(ph.shape)
        for i_jy, ix_jy, ix_j, ca, cb, nz in self._lateral_tables()[(s, c)]:
            p_ijy, p_ixjy, p_ixj = ph[i_jy], ph[ix_jy], ph[ix_j]
            a = ca * (3 * (p_ijy - ph) + (p_ixjy - p_ixj)) / 8
            b = cb * (3 * (p_ixj - ph) + (p_ixjy - p_ijy)) / 8
            out = np.where(nz, out + a, out)
            out = np.where(nz, out + b, out)
        return (out / (Q * self.dx * self.dy)).reshape(self.nx, self.ny)

    def _flux_all(self, s, c):
        e = self.eq
        g, gg, gp = self.sGamma[s], self.sGradG[s], self.sGradP[s]
        dn, dp = self._dnp(g)
        sign = 1.0 if s == FRONT else -1.0
        if c == HOLES:
            return sign * dp * (gg + (e.p0 + g) * gp / e.vt)
        return sign * dn * (gg - (e.n0 + g) * gp / e.vt)

    def _lateral_cached(self, s, c):
        """_lateral_all, reused while φ of that surface and carrier is unchanged (bit-identical by construction)."""
        cache = self.__dict__.setdefault("_lat_cache", {})
        ph = self.phi[s, c]
        hit = cache.get((s, c))
        if hit is not None and hit[0] == self._lat_key and np.array_equal(hit[1], ph):
            return hit[2]
        val = self._lateral_all(s, c)
        cache[(s, c)] = (self._lat_key, ph.copy(), val)
        return val

    def _nodal_flux_errors(self, nx, ny):
        vp, vn = self._contact_potentials()
        err = np.zeros((2, 2, nx, ny))
        for s in (FRONT, REAR):
            th, te = self._cterms(s, (slice(None), slice(None)), vp, vn)
            eh = self._flux_all(s, HOLES) - self.sRecomb[s] + self._lateral_cached(s, HOLES)
            if not (self.n_type and self.open_circuit):
                eh = eh + th / Q
            ee = self._flux_all(s, ELECTRONS) - self.sRecomb[s] + self._lateral_cached(s, ELECTRONS)
            if not (self.p_type and self.open_circuit):
                ee = ee - te / Q
            if solver_has_minority(self):                # Gate F2: kept in open circuit
                mh, me = solver_minority(self, s, (slice(None), slice(None)))[:2]
                eh = eh + mh / Q
                ee = ee - me / Q
            if self.skinrv is not None:                  # Gate F3: skin nodes take the vertical inflow
                self._skinrv_ensure()
                if self.skinrv.active(s, HOLES):
                    eh = _srv.flux_error_patch(self, s, HOLES, eh)
                if self.skinrv.active(s, ELECTRONS):
                    ee = _srv.flux_error_patch(self, s, ELECTRONS, ee)
            err[s, HOLES], err[s, ELECTRONS] = eh[:nx, :ny], ee[:nx, :ny]
        return err

    def _update_phi_all(self, mask_i=None):
        """state.phi_p / phi_n inlined (same operations: Γ <= 0 -> n_min,eq; Ψ ± Vt·ln((x0 + Γ)/x0))."""
        e = self.eq
        sl = slice(None) if mask_i is None else mask_i
        g = self.sGamma[:, sl]
        if self.sW is not None:                          # reverse bias (picaflor.reverse)
            lp, ln_, _, _ = _rev.logs(self, g, (slice(None), sl))
            self.phi[:, HOLES, sl] = self.sPsi[:, sl] + e.vt * lp
            self.phi[:, ELECTRONS, sl] = self.sPsi[:, sl] - e.vt * ln_
            return
        g = np.where(g <= 0, e.n_min_eq, g)
        psi = self.sPsi[:, sl]
        self.phi[:, HOLES, sl] = psi + e.vt * np.log((e.p0 + g) / e.p0)
        self.phi[:, ELECTRONS, sl] = psi - e.vt * np.log((e.n0 + g) / e.n0)

    def _dnp_nodes(self, g):
        """D_n, D_p on the surface nodes as Solver2D._diag_terms forms them: PC3D's constants, or (variable D) the model evaluated node by node, because NumPy's array and scalar transcendental functions may
        differ in the last bit."""
        if self.bulk is None or not self.bulk.variable_d:
            return self._dnp(g)
        pairs = [self._dnp(x) for x in g.ravel()]
        return (np.array([a for a, _ in pairs]).reshape(g.shape), np.array([b for _, b in pairs]).reshape(g.shape))

    def _diag_all(self, s):
        e = self.eq
        g = self.sGamma[s]
        dn, dp = self._dnp_nodes(g)
        if self.sW is not None:                          # reverse bias (picaflor.reverse)
            _, _, p, n = _rev.logs(self, g, s)
            v = _rev.junction(self, g, s)
        else:
            p, n = e.p0 + g, e.n0 + g
            v = e.vt * np.log(p * n / self._ni2(g))
        gp = self.sGradP[s]
        a_g, a_p = self.abs_dgrad_gamma, self.abs_dgrad_psi
        if s == FRONT:
            dfp_dg = dp * (-a_g + gp / e.vt); dfn_dg = dn * (-a_g - gp / e.vt)
        else:
            dfp_dg = dp * (-a_g - gp / e.vt); dfn_dg = dn * (-a_g + gp / e.vt)
        dfp_dp = dp * p * -a_p / e.vt
        dfn_dp = dn * n * a_p / e.vt
        dr_dg = ((self.jo1[s] / (Q * e.vt) * np.exp(v / e.vt) + self.jo2[s] / (2 * Q * e.vt) * np.exp(v / (2 * e.vt))
                  + self.gsh[s] / Q) * e.vt * (p + n) / (p * n))
        x = self._skin_extra(s, g)
        if x is not None:
            dr_dg = dr_dg + x[1]
        dfp_dg, dfn_dg, dfp_dp, dfn_dp = fold_minority_slopes(self, s, (slice(None), slice(None)), p, n, dfp_dg,
                                                              dfn_dg, dfp_dp, dfn_dp, Q)
        if self.skinrv is not None:                      # Gate F3
            self._skinrv_ensure()
            cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
            dfp_dg, dfn_dg, dfp_dp, dfn_dp = _srv.fold_slopes(self, s, (slice(None), slice(None)), p, n, dfp_dg,
                                                              dfn_dg, dfp_dp, dfn_dp, cf)
        return p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg

    def _local_jacobian_all(self, s):
        e = self.eq
        cf = -1 / (8 * Q) * (3 / self.dx ** 2 + 3 / self.dy ** 2)
        p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_all(s)
        gph, gpe = self._cslopes(s, (slice(None), slice(None)))
        dfl = cf * self.quad[s, HOLES].sum(-1)
        a = dfp_dg - dr_dg + dfl * e.vt / p
        if not (self.n_type and self.open_circuit):
            a = a - gph / Q * e.vt / p
        b = dfp_dp + dfl
        if not (self.n_type and self.open_circuit):
            b = b - gph / Q
        dfl = cf * self.quad[s, ELECTRONS].sum(-1)
        c = dfn_dg - dr_dg - dfl * e.vt / n
        if not (self.p_type and self.open_circuit):
            c = c - gpe / Q * e.vt / n
        d = dfn_dp + dfl
        if not (self.p_type and self.open_circuit):
            d = d + gpe / Q
        return a, b, c, d

    # ---------------------------------------------------------- Solver.RefineLocal
    def _refine_local(self, update_psi):
        damping = 0.7
        err = self._nodal_flux_errors(self.nx, self.ny)
        for s in (FRONT, REAR):
            a, b, c, dd = self._local_jacobian_all(s)
            v1, v2 = err[s, HOLES], err[s, ELECTRONS]
            det = a * dd - b * c
            dg = (-dd * v1 + b * v2) / det
            dps = (c * v1 - a * v2) / det
            ng = self.sGamma[s] + damping * dg
            self.sGamma[s] = np.where(ng <= 0, self.sGamma[s] / 2, ng)
            if update_psi:
                self.sPsi[s] = self.sPsi[s] + damping * dps
        self._update_phi_all()

    # ---------------------------------------------------------- Solver.RefineSurfaces (numerics Gate N1)
    def _surface_jacobian(self, s):
        """[VBA: Calculations.CalculateSurfaceJacobian] with arrays: every entry is formed by the same operations,
        in the same order, as Solver2D._surface_jacobian's double loop (the diagonal terms first, then the eight
        neighbour terms added one neighbour at a time with ``np.add.at``, as Solver3D does)."""
        n = 2 * self.nx * self.ny
        m = np.zeros((n, n))
        self._jacobian_entries(s, lambda r, c, v: m.__setitem__((r, c), v),
                               lambda r, c, v: np.add.at(m, (r, c), v))
        return m

    def _jacobian_entries(self, s, put, add):
        """Emit the surface Jacobian of face s: ``put(rows, cols, values)`` for the diagonal 2×2 blocks, then
        ``add(rows, cols, values)`` for each of the eight neighbour terms, in Solver2D's order."""
        e = self.eq
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        cf = -1 / (8 * Q) * (3 / dx ** 2 + 3 / dy ** 2)
        xe = 1 / (8 * Q) * (3 / dx ** 2 - 1 / dy ** 2)
        ye = 1 / (8 * Q) * (3 / dy ** 2 - 1 / dx ** 2)
        co = 1 / (8 * Q) * (1 / dx ** 2 + 1 / dy ** 2)
        G = self.sGamma[s]
        ii, jj = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        base = 2 * (ii * ny + jj)
        IL, IR, JT, JB = self._il[ii], self._ir[ii], self._jt[jj], self._jb[jj]
        p, nn, dfp_dg, dfn_dg, dfp_dp, dfn_dp, dr_dg = self._diag_all(s)
        gph, gpe = self._cslopes(s, (slice(None), slice(None)))
        for c in (HOLES, ELECTRONS):
            qq = self.quad[s, c]
            row = (base + c).ravel()
            dfl = cf * qq.sum(-1)
            if c == HOLES:
                dgg = dfp_dg - dr_dg + dfl * e.vt / p
                if not (self.n_type and self.open_circuit):
                    dgg = dgg - gph / Q * e.vt / p
                dpp = dfp_dp + dfl
                if not (self.n_type and self.open_circuit):
                    dpp = dpp - gph / Q
            else:
                dgg = dfn_dg - dr_dg - dfl * e.vt / nn
                if not (self.p_type and self.open_circuit):
                    dgg = dgg - gpe / Q * e.vt / nn
                dpp = dfn_dp + dfl
                if not (self.p_type and self.open_circuit):
                    dpp = dpp + gpe / Q
            put(row, (base + GAMMA).ravel(), dgg.ravel())
            put(row, (base + PSI).ravel(), dpp.ravel())
            nbrs = ((xe * (qq[..., TL] + qq[..., BL]), IL, jj), (xe * (qq[..., TR] + qq[..., BR]), IR, jj),
                    (ye * (qq[..., TL] + qq[..., TR]), ii, JT), (ye * (qq[..., BL] + qq[..., BR]), ii, JB),
                    (co * qq[..., TR], IR, JT), (co * qq[..., TL], IL, JT), (co * qq[..., BL], IL, JB),
                    (co * qq[..., BR], IR, JB))
            if self.skinrv is not None and self.skinrv.active(s, c):     # Gate F3: the inflow's own couplings
                nm = self.skinrv.mask(s, c)
                nbrs = tuple((np.where(nm, 0.0, f), ni, nj) for f, ni, nj in nbrs)
            eq0 = e.p0 if c == HOLES else e.n0
            dens = None if self.sW is None else (p if c == HOLES else nn)     # reverse bias (picaflor.reverse): from the state
            for f, ni, nj in nbrs:
                col = 2 * (ni * ny + nj)
                g_term = f * e.vt / (eq0 + G[ni, nj]) if dens is None else f * e.vt / dens[ni, nj]
                add(row, (col + GAMMA).ravel(), (g_term if c == HOLES else -g_term).ravel())
                add(row, (col + PSI).ravel(), f.ravel())
            if self.skinrv is not None and self.skinrv.active(s, c):
                ri, cj, f = _srv.neighbour_entries(self, s, c)
                gj = G.ravel()[cj]
                g_term = f * e.vt / ((eq0 + gj) if dens is None else dens.ravel()[cj])     # Gate TR5 part D
                add(2 * ri + c, 2 * cj + GAMMA, g_term if c == HOLES else -g_term)
                add(2 * ri + c, 2 * cj + PSI, f)
            if self.metal is not None:                   # Gate F6: the metal term's couplings
                _mtl.ensure(self)
                if self.metal.active(s, c):
                    ri, cj, f = _mtl.neighbour_entries(self, s, c)
                    g_term = f * e.vt / ((eq0 + G.ravel()[cj]) if dens is None else dens.ravel()[cj])   # TR5 part E
                    add(2 * ri + c, 2 * cj + GAMMA, g_term if c == HOLES else -g_term)
                    add(2 * ri + c, 2 * cj + PSI, f)

    def _surface_solve(self, s, v, n, bw, lu):
        """PC3D's dense surface matrix and banded LU; the same elimination on band storage (Numerics.surface_solver =
        "banded", bit-identical); or the same matrix sparse with SuperLU ("sparse", experimental: it can differ from PC3D's
        result by more than 1e-10 on ill-conditioned surfaces)."""
        num = getattr(self, "numerics", None)
        if num is not None and num.surface_solver == "banded":
            from .sparse_surface import band_surface_solve
            return band_surface_solve(self, s, v)
        if num is not None and num.surface_solver == "sparse":
            from .sparse_surface import sparse_surface_solve
            return sparse_surface_solve(self, s, v)
        return lu(self._surface_jacobian(s), n, bw, v)

    # ---------------------------------------------------------- final step updates
    def _refine_surfaces(self):
        nx, ny = self.nx, self.ny
        n = 2 * nx * ny
        bw = 4 * ny + 7
        from .solver3d import lu_solve_banded      # row-vectorised Doolittle, same operations (numerics Gate N1)
        err = self._nodal_flux_errors(nx, ny)
        delta = np.zeros((2, 2, nx, ny))
        for s in (FRONT, REAR):
            v = np.stack([err[s, HOLES], err[s, ELECTRONS]], axis=-1).reshape(n)
            v = self._surface_solve(s, v, n, bw, lu_solve_banded)
            v = v.reshape(nx, ny, 2)
            delta[s, GAMMA], delta[s, PSI] = -v[:, :, 0], -v[:, :, 1]
        for s in (FRONT, REAR):
            ng = self.sGamma[s] + delta[s, GAMMA]
            self.sGamma[s] = np.where(ng <= 0, self.sGamma[s] / 2, ng)
            self.sPsi[s] = self.sPsi[s] + delta[s, PSI]
        self._update_phi_all()

    # ---------------------------------------------------------- Adjust2D
    def _interpolate_deltas(self, s, var, elem, edelta, damping):
        b = self.el["boundaries"]
        e = self.eq
        if elem == 0:
            x0, dX = b[0] / 2, b[0]
        else:
            x0, dX = (b[elem - 1] + b[elem]) / 2, b[elem] - b[elem - 1]
        c0 = (edelta[s, var, elem + 1] + edelta[s, var, elem]) / 2
        c1 = (edelta[s, var, elem + 1] - edelta[s, var, elem]) / dX
        lo, hi = self.el["el_lo"][elem], self.el["el_hi"][elem] + 1
        i = np.arange(lo, hi)
        dxm = i * 10 * self.dev.width / (self.nx - 1) - x0
        local = (c0 + c1 * dxm)[:, None]
        if var == GAMMA:
            ng = self.sGamma[s, lo:hi] + local
            self.sGamma[s, lo:hi] = np.where(ng <= 0, self.sGamma[s, lo:hi] / 2, ng)
        else:
            if damping:
                local = local * e.vt / (e.vt + np.abs(local))
            self.sPsi[s, lo:hi] = self.sPsi[s, lo:hi] + local
        self._update_phi_all(slice(lo, hi))

    def _update_element_recomb(self, s, elem):
        lo, hi = self.el["el_lo"][elem], self.el["el_hi"][elem] + 1
        e = self.eq
        g = self.sGamma[s, lo:hi, 0]
        v = e.vt * np.log(((e.p0 + g) * (e.n0 + g)) / self._ni2(g))
        self.sRecomb[s, lo:hi, 0] = (self.jo1[s, lo:hi, 0] * (np.exp(v / e.vt) - 1) / Q
                                     + self.jo2[s, lo:hi, 0] * (np.exp(v / (2 * e.vt)) - 1) / Q
                                     + self.gsh[s, lo:hi, 0] * v / Q)
        x = self._skin_extra(s, g, (slice(lo, hi), 0))
        if x is not None:
            self.sRecomb[s, lo:hi, 0] = self.sRecomb[s, lo:hi, 0] + x[0]

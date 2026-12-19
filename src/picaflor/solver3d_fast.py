"""Fast path of the 3D solver. `Solver3DFast` follows Solver3D's iteration step for step; it
replaces LateralNodeFlowIn by gathers from precomputed flat indices (coefficients formed as the inline expression forms
them) and reuses a surface's lateral flow while that surface's φ is unchanged (e.g. in the finite-difference Jacobian
columns that perturb the other surface). Arithmetic per node is unchanged."""
from __future__ import annotations

import numpy as np

from .solver3d import BL, BR, ELECTRONS, FRONT, HOLES, REAR, TL, TR, Solver3D
from .units import Q


class Solver3DFast(Solver3D):
    def _nodal_conductances(self, open_circuit):
        super()._nodal_conductances(open_circuit)
        self._quad_version = getattr(self, "_quad_version", 0) + 1

    def _lateral_tables(self):
        if getattr(self, "_lat_key", None) == self._quad_version:
            return self._lat
        nx, ny, dx, dy = self.nx, self.ny, self.dx, self.dy
        I, J = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        flat = lambda a, b: (a * ny + b).ravel()
        tab = {}
        for s in (FRONT, REAR):
            for c in (HOLES, ELECTRONS):
                q = self.quad[s, c]
                rows = []
                for k, ix, jy in ((TR, self.IR, self.JT), (TL, self.IL, self.JT), (BL, self.IL, self.JB),
                                  (BR, self.IR, self.JB)):
                    IX, JY = ix[:, None] + 0 * J, jy[None, :] + 0 * I
                    qk = q[:, :, k].ravel()
                    nz = qk != 0
                    if not nz.any():
                        continue
                    rows.append((flat(I, JY), flat(IX, JY), flat(IX, J), qk * dx / dy, qk * dy / dx, nz))
                tab[(s, c)] = rows
        self._lat_key, self._lat = self._quad_version, tab
        return tab

    def _lateral_compute(self, s, c):
        ph = self.phi[s, c].ravel()
        out = np.zeros(ph.shape)
        for i_jy, ix_jy, ix_j, ca, cb, nz in self._lateral_tables()[(s, c)]:
            p_ijy, p_ixjy, p_ixj = ph[i_jy], ph[ix_jy], ph[ix_j]
            term = (ca * (3 * (p_ijy - ph) + (p_ixjy - p_ixj)) / 8
                    + cb * (3 * (p_ixj - ph) + (p_ixjy - p_ijy)) / 8)
            out = out + np.where(nz, term, 0.0)
        return (out / (Q * self.dx * self.dy)).reshape(self.nx, self.ny)

    def _lateral_flow_in(self, s, c):
        cache = self.__dict__.setdefault("_lat_cache", {})
        ph = self.phi[s, c]
        self._lateral_tables()
        hit = cache.get((s, c))
        if hit is not None and hit[0] == self._lat_key and np.array_equal(hit[1], ph):
            return hit[2]
        val = self._lateral_compute(s, c)
        cache[(s, c)] = (self._lat_key, ph.copy(), val)
        return val

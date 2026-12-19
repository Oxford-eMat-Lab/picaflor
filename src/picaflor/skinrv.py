"""Vertical resistance between the bulk edge and the skin, at every skin node (contacted or not).

`Physics.skin_rv_front`, `skin_rv_rear` = ρ_v (Ω cm², 0 = off). On such a face, every node whose skin conducts
(sheet conductance σ ≠ 0) gets a skin potential φ_s for the skin's majority carrier c (holes where σ > 0, electrons
where σ < 0). With g_v = 1/ρ_v, the skin balance at every skin node i is (current densities)

    Q·Lat_c(φ_s)_i · sgn_c + g_v·(φ_c,i − φ_s,i) + g_c,i·(V_c − φ_s,i) = 0

with Lat_c PC3D's lateral flow-in operator (``LateralNodeFlowIn``: the same stencil and quadrant conductances, which
include the open-circuit shortcut), sgn_c = +1 for holes and −1 for electrons, and g_c the node's contact conductance
for carrier c (PC3D's G_c; with ``contact_rv_*`` the series value; 0 for the polarity disconnected in open circuit).
In the bulk-edge balance of carrier c at a skin node, PC3D's lateral and contact terms are replaced by the vertical
inflow sgn_c·g_v·(φ_s,i − φ_c,i)/q.

The solvers' Jacobians take, at skin nodes, the derivative of the vertical inflow, g_v·(g_v·A⁻¹ − I) with A the
skin matrix, probed on PC3D's 3×3 neighbour pattern (nine solves; row sums exact), in place of PC3D's lateral
terms and contact slope: the Newton direction only; the residual is exact.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import csc_matrix, diags
from scipy.sparse.linalg import splu

from .units import Q

HOLES, ELECTRONS = 0, 1
SIGN = (1.0, -1.0)


def has_skin_rv(physics):
    return physics is not None and (getattr(physics, "skin_rv_front", 0.0) > 0 or getattr(physics, "skin_rv_rear", 0.0) > 0)


def probe_3x3(apply, shape, cols_mask=None):
    """The entries on the 3×3 neighbourhood pattern of a linear map ``apply(x) -> y`` (arrays of `shape`), by
    probing with the nine colours of the 3×3 stencil. Exact for a map with that stencil; for a wider map each entry
    collects the same-coloured columns beyond the neighbourhood (row sums stay exact). Returns COO (rows, cols, vals)
    in flat node indices. `cols_mask`: probe only these columns."""
    nx, ny = shape
    n = nx * ny
    ii, jj = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
    cm = np.ones(shape, bool) if cols_mask is None else np.asarray(cols_mask, bool)
    rows, cols, vals = [], [], []
    for a in range(3):
        for b in range(3):
            colour = ((ii % 3) == a) & ((jj % 3) == b) & cm
            if not colour.any():
                continue
            d = np.asarray(apply(colour.astype(float))).ravel()
            src = np.full(n, -1)
            ci, cj = ii[colour], jj[colour]
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    ti, tj = ci + di, cj + dj
                    ok = (ti >= 0) & (ti < nx) & (tj >= 0) & (tj < ny)
                    src[ti[ok] * ny + tj[ok]] = ci[ok] * ny + cj[ok]
            nz = (d != 0) & (src >= 0)
            rows.append(np.nonzero(nz)[0]); cols.append(src[nz]); vals.append(d[nz])
    if not rows:
        return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
    return np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)


def lateral_matrix(lateral, shape):
    """The matrix of PC3D's lateral operator ``lateral(phi) -> flow-in`` (a 3×3 stencil: exact)."""
    n = shape[0] * shape[1]
    r, c, v = probe_3x3(lateral, shape)
    return csc_matrix((v, (r, c)), shape=(n, n))


class SkinRV:
    """The skin networks of one 2D/3D solver."""

    def __init__(self, physics, sigma, vt):
        self.rv = (float(physics.skin_rv_front), float(physics.skin_rv_rear))
        self.gv = tuple(1.0 / r if r > 0 else 0.0 for r in self.rv)
        self.vt = vt
        self.masks = {}
        for s in (0, 1):
            if self.gv[s] <= 0:
                continue
            for c, m in ((HOLES, np.asarray(sigma[s]) > 0), (ELECTRONS, np.asarray(sigma[s]) < 0)):
                if m.any():
                    self.masks[(s, c)] = m
        self.net = {}
        self.mode = None                                 # open_circuit of the assembled systems (None: not yet)

    def __deepcopy__(self, memo):
        """Copies (solver snapshots) re-assemble on first use: a SuperLU factor cannot be copied."""
        import copy
        new = copy.copy(self)
        new.masks = {k: v.copy() for k, v in self.masks.items()}
        new.net, new.mode = {}, None
        return new

    def ensure(self, sv):
        mode = bool(getattr(sv, "open_circuit", False))  # the conductances depend on the mode only
        if self.mode != mode or not self.net:
            self.setup(sv, mode)

    @classmethod
    def from_physics(cls, physics, sigma, vt):
        if not has_skin_rv(physics):
            return None
        for side in ("front", "rear"):
            if getattr(physics, f"skin_rv_{side}") > 0 and (getattr(physics, f"mis_{side}") or getattr(physics, f"ms_{side}")):
                raise ValueError(f"Physics.skin_rv_{side} cannot be combined with an MIS or MS contact on that face")
        return cls(physics, sigma, vt)

    def active(self, s, c):
        return (s, c) in self.masks

    def mask(self, s, c):
        return self.masks.get((s, c))

    # -------------------------------------------------------------- set-up (after the nodal conductances)
    def setup(self, sv, open_circuit):
        """Assemble and factorise the skin systems for the solver's present conductances and mode."""
        self.net = {}
        self.mode = bool(open_circuit)
        for (s, c), m in self.masks.items():
            lat = lateral_matrix(lambda ph: sv._lateral_of(s, c, ph), m.shape)
            lm = (SIGN[c] * Q) * lat                                     # current units, PC3D's sign
            gc = contact_conductance(sv, s, c, open_circuit)
            idx = np.nonzero(m.ravel())[0]
            g = self.gv[s]
            a = (-lm[idx][:, idx] + diags(g + gc.ravel()[idx])).tocsc()
            lu = splu(a)
            nt = dict(idx=idx, lu=lu, gc=gc, lm=lm, a=a)
            self.net[(s, c)] = nt
            # Jacobian of the vertical inflow T = g_v(φ_s − φ_c) in φ_c (current units): g_v(g_v A⁻¹ − I) on the skin
            # nodes, probed on the 3×3 pattern (row sums exact)
            def jt(x, idx=idx, lu=lu, g=g, m=m):
                out = np.zeros(m.size)
                xs = np.asarray(x, float).ravel()
                out[idx] = g * (g * lu.solve(xs[idx]) - xs[idx])
                return out.reshape(m.shape)
            r, cc, v = probe_3x3(jt, m.shape, cols_mask=m)
            keep = m.ravel()[r]
            r, cc, v = r[keep], cc[keep], v[keep]
            diag = np.zeros(m.size)
            on = r == cc
            diag[r[on]] = v[on]
            nt["k"] = np.where(m, -diag.reshape(m.shape), 0.0)              # K = −dT_i/dφ_c,i ≥ 0
            nt["off"] = (r[~on], cc[~on], v[~on])                          # off-diagonal entries

    def skin_delta(self, sv, s, c, phi_c, v_c):
        """δ = φ_s − φ_c on the skin nodes of (s, c) (0 elsewhere). Solved as A·δ = sgn·q·Lat(φ_c) + g_c·(V_c − φ_c)
        (the skin balance minus A·φ_c), with Lat(φ_c) from the solver's own difference form of the lateral flow: no
        cancellation of absolute potentials."""
        nt = self.net[(s, c)]
        idx = nt["idx"]
        phi_c = np.asarray(phi_c, float)
        rhs = (SIGN[c] * Q) * np.asarray(sv._lateral_of(s, c, phi_c), float) + nt["gc"] * (v_c - phi_c)
        d = np.zeros(phi_c.size)
        d[idx] = nt["lu"].solve(rhs.ravel()[idx])
        return d.reshape(phi_c.shape)

    def skin_phi(self, sv, s, c, phi_c, v_c):
        """φ_s on the skin nodes of (s, c) (φ_c elsewhere)."""
        return np.asarray(phi_c, float) + self.skin_delta(sv, s, c, phi_c, v_c)

    def inflow(self, sv, s, c, phi_c, v_c):
        """Vertical inflow into the bulk edge (carrier flux, cm⁻² s⁻¹) on the skin nodes, 0 elsewhere; and φ_s."""
        d = self.skin_delta(sv, s, c, phi_c, v_c)
        return SIGN[c] * self.gv[s] * d / Q, np.asarray(phi_c, float) + d


def contact_conductance(sv, s, c, open_circuit):
    """g_c of the skin balance: PC3D's node conductance, with the contact vertical resistance in series; 0 for the
    polarity PC3D disconnects in open circuit."""
    g = np.asarray(sv.contact[s, c], float).copy()
    if open_circuit and ((c == HOLES and sv.n_type) or (c == ELECTRONS and sv.p_type)):
        return np.zeros_like(g)
    cl = sv.claws
    if cl is not None and cl.active(s):
        f = cl.face[s]
        gfull = f["gc_full"][c]
        if gfull > 0 and f["rv"] > 0:
            g = g / (1.0 + gfull * f["rv"])
    return g


# ---------------------------------------------------------------------- solver hooks (2D and 3D solvers)
def flux_error_patch(sv, s, c, err_sc):
    """Replace, on the skin nodes of (s, c), PC3D's lateral and contact terms in the flux error by the vertical
    inflow: err = surface flux − R_s + inflow. `err_sc` has the face's full node shape."""
    srv = sv.skinrv
    vp, vn = sv._contact_potentials()
    inflow, _ = srv.inflow(sv, s, c, sv.phi[s, c], vp if c == HOLES else vn)
    base = sv._surface_flux_face(s, c) - sv.sRecomb[s]
    return np.where(srv.mask(s, c), base + inflow, err_sc)


def fold_slopes(sv, s, sl, p, n, dfp_dg, dfn_dg, dfp_dp, dfn_dp, cf):
    """At skin nodes: PC3D's lateral diagonal and contact slope → −K/q (holes) or +K/q (electrons) on dφ/dvar."""
    srv = sv.skinrv
    for c in (HOLES, ELECTRONS):
        if not srv.active(s, c):
            continue
        m = srv.mask(s, c)[sl]
        k = srv.net[(s, c)]["k"][sl]
        dfl = cf * sv.quad[s, c][sl].sum(-1)
        if c == HOLES:
            add = np.where(m, -k / Q - dfl, 0.0)
            dfp_dg = dfp_dg + add * sv.eq.vt / p
            dfp_dp = dfp_dp + add
        else:
            add = np.where(m, k / Q - dfl, 0.0)
            dfn_dg = dfn_dg - add * sv.eq.vt / n
            dfn_dp = dfn_dp + add
    return dfp_dg, dfn_dg, dfp_dp, dfn_dp


def zero_contact_slopes(sv, s, sl, gh, ge):
    srv = sv.skinrv
    if srv.active(s, HOLES):
        gh = np.where(srv.mask(s, HOLES)[sl], 0.0, gh)
    if srv.active(s, ELECTRONS):
        ge = np.where(srv.mask(s, ELECTRONS)[sl], 0.0, ge)
    return gh, ge


def phi_for_contacts(sv, s, c):
    """φ of carrier c on face s for PC3D's contact averages (Voc): in open circuit, the contacts of the disconnected
    polarity float, so their metal sits at the skin potential φ_s; the kept polarity keeps PC3D's convention, its
    carriers' quasi-Fermi level at the bulk edge. In contact mode the bulk-edge φ."""
    srv = sv.skinrv
    if srv is None or not srv.active(s, c) or not getattr(sv, "open_circuit", False):
        return sv.phi[s, c]
    if (c == HOLES and sv.p_type) or (c == ELECTRONS and sv.n_type):
        return sv.phi[s, c]
    vp, vn = sv._contact_potentials()
    return srv.skin_phi(sv, s, c, sv.phi[s, c], vp if c == HOLES else vn)


def fela_skin(sv):
    """For the loss analysis: s -> (φ_p, φ_n with φ_s on skin nodes, vertical loss per node W/cm²), or None."""
    srv = sv.skinrv
    if srv is None:
        return None

    def f(s):
        from . import state as st
        g, psi = sv.sGamma[s], sv.sPsi[s]
        phis = ([sv.phi[s, HOLES], sv.phi[s, ELECTRONS]] if getattr(sv, "sW", None) is not None   # Gate TR5
                else [st.phi_p(g, psi, sv.eq), st.phi_n(g, psi, sv.eq)])
        vp, vn = sv._contact_potentials()
        loss = np.zeros(np.shape(g))
        for c in (HOLES, ELECTRONS):
            if srv.active(s, c):
                ph_c = phis[c]
                d = srv.skin_delta(sv, s, c, ph_c, vp if c == HOLES else vn)
                phs = ph_c + d
                loss = loss + np.where(srv.mask(s, c), srv.gv[s] * d ** 2, 0.0)
                phis[c] = phs
        return phis[0], phis[1], loss
    return f


def neighbour_mask(sv, s, c):
    """True where PC3D's lateral neighbour terms of carrier c are replaced (the skin rows)."""
    srv = sv.skinrv
    if srv is None or not srv.active(s, c):
        return None
    return srv.mask(s, c)


def neighbour_entries(sv, s, c):
    """Off-diagonal Jacobian entries of the vertical inflow at the skin rows, in PC3D's neighbour form:
    (row node, column node, f) with f = d(inflow_i)/dφ_c,j in carrier flux per volt (sgn·J_ij/q)."""
    r, cc, v = sv.skinrv.net[(s, c)]["off"]
    return r, cc, SIGN[c] * v / Q

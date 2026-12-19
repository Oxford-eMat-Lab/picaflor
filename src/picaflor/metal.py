"""Resistive metal in the unit cell (Quokka3's 'finite-differences' metal model).

`Physics.metal_front`, `metal_rear` = R_sh (Ω/sq; 0 = off = PC3D's equipotential metal). The metal of carrier c on
face s covers that face's contact nodes of c (PC3D's G_c > 0). Links join neighbouring metal nodes along the axes
of `metal_links_*` ("x", "y": one line per row or column; "xy": a sheet), each with conductance
(node width across the link)/(R_sh · node spacing). Node areas carry PC3D's half weights at the cell edges (mirror
boundaries). The metal nodes on the pad edge (`metal_pad_*`: "x0", "x1", "y0", "y1", or "a/b" for holes/electrons)
are held at the terminal potential V_c of PC3D's contact term; every other metal node is free, with the balance
(current densities)

    Lat_met(φ_m)_i + g_i·(φ_c,i − φ_m,i) = 0,

g_i PC3D's contact conductance (with ``contact_rv_*`` in series; 0 for the polarity PC3D disconnects in open circuit).
The bulk edge's contact term g·(V_c − φ_c) becomes g·(φ_m − φ_c) at the free nodes. The system is linear in φ_c and
is solved for the metal's offset from its pad, u = φ_m − V_c: M·u = g·(φ_c − V_c) on the free nodes (M = −L + diag g,
L the links' lateral operator), so that link currents G·(u_a − u_b) keep their precision. The metal lines run from
the pad edge to the farthest contact node of each line; a sheet ("xy") covers the whole face.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix, csc_matrix, diags
from scipy.sparse.linalg import splu

from .skinrv import probe_3x3, contact_conductance
from .units import Q

HOLES, ELECTRONS = 0, 1
SIGN = (1.0, -1.0)
EDGES = ("x0", "x1", "y0", "y1")


def has_metal(physics):
    return physics is not None and (getattr(physics, "metal_front", 0.0) > 0 or getattr(physics, "metal_rear", 0.0) > 0)


def pad_edges(pad):
    """(holes edge, electrons edge) of a `metal_pad_*` value."""
    parts = str(pad).split("/")
    if len(parts) == 1:
        parts = parts * 2
    if len(parts) != 2 or any(p not in EDGES for p in parts):
        raise ValueError(f"metal pad {pad!r}: an edge {EDGES} or 'a/b' (holes/electrons)")
    return parts[0], parts[1]


def check_physics(physics):
    for side in ("front", "rear"):
        r = getattr(physics, f"metal_{side}")
        if r < 0:
            raise ValueError(f"Physics.metal_{side} must be >= 0 (ohm/sq; 0 = equipotential metal)")
        if getattr(physics, f"metal_links_{side}") not in ("x", "y", "xy"):
            raise ValueError(f"Physics.metal_links_{side} must be 'x', 'y' or 'xy'")
        links = getattr(physics, f"metal_links_{side}")
        if links in ("x", "y") and any(p[0] != links for p in pad_edges(getattr(physics, f"metal_pad_{side}"))):
            raise ValueError(f"Physics.metal_pad_{side}: lines along {links} need pad edges {links}0 or {links}1")
        if r > 0 and (getattr(physics, f"mis_{side}") or getattr(physics, f"ms_{side}")
                      or getattr(physics, f"skin_rv_{side}") > 0):
            raise ValueError(f"Physics.metal_{side} cannot be combined with an MIS or MS contact or skin_rv_{side} "
                             "on that face")


def metal_mask(contacted, links, pad):
    """The metal's nodes: for lines ("x", "y"), each line holding contact nodes is metal from the pad edge to its
    farthest contact node (a finger running to its busbar); for a sheet ("xy"), the whole face."""
    contacted = np.asarray(contacted, bool)
    if not contacted.any():
        return contacted.copy()
    if links == "xy":
        return np.ones_like(contacted)
    axis = 0 if links == "x" else 1
    if pad[0] != links:
        raise ValueError(f"metal lines along {links} need a pad edge {links}0 or {links}1, not {pad!r}")
    n = contacted.shape[axis]
    pos = np.arange(n).reshape((-1, 1) if axis == 0 else (1, -1))
    if pad.endswith("0"):
        far = np.where(contacted, pos, -1).max(axis=axis, keepdims=True)
        return (pos <= far) & (far >= 0)
    near = np.where(contacted, pos, n).min(axis=axis, keepdims=True)
    return (pos >= near) & (near < n)


def _weights(n):
    w = np.ones(n)
    if n > 1:
        w[[0, -1]] = 0.5
    return w


class MetalNet:
    """One metal (a face's contact nodes of one carrier): links, pads and the factorised free-node system."""

    def __init__(self, mask, g, dx, dy, r_sheet, links, pad):
        mask = np.asarray(mask, bool)
        self.shape = nx, ny = mask.shape
        self.mask = mask
        wx, wy = _weights(nx), _weights(ny)
        self.area = (dx * wx)[:, None] * (dy * wy)[None, :]
        a_list, b_list, g_list = [], [], []
        idx = np.arange(nx * ny).reshape(nx, ny)
        if "x" in links and nx > 1:
            both = mask[:-1, :] & mask[1:, :]
            gx = np.broadcast_to((dy * wy)[None, :] / (r_sheet * dx), (nx - 1, ny))
            a_list.append(idx[:-1, :][both]); b_list.append(idx[1:, :][both]); g_list.append(gx[both])
        if "y" in links and ny > 1:
            both = mask[:, :-1] & mask[:, 1:]
            gy = np.broadcast_to((dx * wx)[:, None] / (r_sheet * dy), (nx, ny - 1))
            a_list.append(idx[:, :-1][both]); b_list.append(idx[:, 1:][both]); g_list.append(gy[both])
        cat = lambda L, dt: np.concatenate(L).astype(dt) if L else np.zeros(0, dt)
        self.ea, self.eb, self.eg = cat(a_list, int), cat(b_list, int), cat(g_list, float)
        pad_m = np.zeros(mask.shape, bool)
        if pad == "x0":
            pad_m[0, :] = True
        elif pad == "x1":
            pad_m[-1, :] = True
        elif pad == "y0":
            pad_m[:, 0] = True
        elif pad == "y1":
            pad_m[:, -1] = True
        self.pad = mask & pad_m
        self.free = mask & ~pad_m
        self.fidx = np.nonzero(self.free.ravel())[0]
        n = nx * ny
        A = self.area.ravel()
        # L (current density per volt): L_ab = G/A_a, L_aa = −Σ G/A_a
        r = np.concatenate([self.ea, self.eb, self.ea, self.eb])
        c = np.concatenate([self.eb, self.ea, self.ea, self.eb])
        v = np.concatenate([self.eg / A[self.ea], self.eg / A[self.eb], -self.eg / A[self.ea], -self.eg / A[self.eb]])
        self.L = csc_matrix(coo_matrix((v, (r, c)), shape=(n, n)))
        self.set_g(g)

    def set_g(self, g):
        self.g = np.asarray(g, float).copy()
        self.lu = None
        if self.fidx.size:
            f = self.fidx
            m = (-self.L[f][:, f] + diags(self.g.ravel()[f])).tocsc()
            self.M = m
            self.lu = splu(m)

    # -------------------------------------------------------------- the metal solve
    def lateral(self, phi):
        """Lat_met(φ) (current density) in difference form over the links."""
        phi = np.asarray(phi, float).ravel()
        A = self.area.ravel()
        d = self.eg * (phi[self.eb] - phi[self.ea])
        out = np.zeros(phi.size)
        np.add.at(out, self.ea, d / A[self.ea])
        np.add.at(out, self.eb, -d / A[self.eb])
        return out.reshape(self.shape)

    def offset(self, phi_c, v_c):
        """u = φ_m − V_c on the metal nodes (0 at the pads and off the metal). Solved as M·u = g·(φ_c − V_c) on the
        free nodes (the pads at u = 0): small numbers, so link currents G·(u_a − u_b) keep their precision."""
        w = np.asarray(phi_c, float) - v_c
        u = np.zeros(w.size)
        if self.fidx.size:
            u[self.fidx] = self.lu.solve(self.g.ravel()[self.fidx] * w.ravel()[self.fidx])
        return u.reshape(w.shape)

    def delta(self, phi_c, v_c):
        """δ = φ_m − φ_c on the metal nodes (V_c − φ_c at pads; 0 off the metal)."""
        w = np.asarray(phi_c, float) - v_c
        return np.where(self.mask, self.offset(phi_c, v_c) - w, 0.0)

    def phi_metal(self, phi_c, v_c):
        return np.where(self.mask, np.asarray(phi_c, float) + self.delta(phi_c, v_c), np.nan)

    def term(self, phi_c, v_c):
        """The contact current term g·(φ_m − φ_c) (A/cm², PC3D's sign of g·(V − φ)) on every node (0 off the metal)."""
        return self.g * self.delta(phi_c, v_c)

    def pad_current(self, phi_c, v_c):
        """Current leaving the metal through its pads (A): Σ over metal nodes of the contact current g·(φ_c − φ_m)·A
        at free nodes, plus the pad nodes' own contact current. Equals −Σ_metal term·A (Kirchhoff)."""
        return float(-(self.term(phi_c, v_c) * self.area)[self.mask].sum())

    def link_loss(self, phi_c, v_c):
        """Σ_links G·(Δφ_m)² (W) for the metal potentials."""
        u = self.offset(phi_c, v_c).ravel()
        return float((self.eg * (u[self.eb] - u[self.ea]) ** 2).sum())

    def jacobian(self):
        """(k, off): k = −dT_i/dφ_c,i on the free nodes (0 elsewhere), off = (rows, cols, values) of dT_i/dφ_c,j,
        j ≠ i, on the free nodes, probed on the 3×3 pattern (row sums exact). T = g·δ in current units."""
        k = np.zeros(self.shape)
        if not self.fidx.size:
            return k, (np.zeros(0, int), np.zeros(0, int), np.zeros(0))
        f, g = self.fidx, self.g.ravel()

        def jt(x):
            xs = np.asarray(x, float).ravel()
            out = np.zeros(xs.size)
            out[f] = g[f] * self.lu.solve(g[f] * xs[f]) - g[f] * xs[f]
            return out.reshape(self.shape)
        r, c, v = probe_3x3(jt, self.shape, cols_mask=self.free)
        keep = self.free.ravel()[r]
        r, c, v = r[keep], c[keep], v[keep]
        on = r == c
        diag = np.zeros(k.size)
        diag[r[on]] = v[on]
        k = np.where(self.free, -diag.reshape(self.shape), 0.0)
        return k, (r[~on], c[~on], v[~on])


class Metal:
    """The metals of one 2D/3D solver: one MetalNet per (face, carrier) with contact nodes, per mode."""

    def __init__(self, physics, contact, dx, dy, b3d):
        self.rs = (float(physics.metal_front), float(physics.metal_rear))
        self.links = (physics.metal_links_front, physics.metal_links_rear)
        self.pads = (pad_edges(physics.metal_pad_front), pad_edges(physics.metal_pad_rear))
        if not b3d:
            for s in (0, 1):
                if self.rs[s] > 0 and ("y" in self.links[s] or any(p.startswith("y") for p in self.pads[s])):
                    raise ValueError("metal links and pads along y need a 3D device (2D: links 'x', pads 'x0'/'x1')")
        self.dx, self.dy = dx, dy
        self.masks = {}
        for s in (0, 1):
            if self.rs[s] <= 0:
                continue
            both = all((np.asarray(contact[s, c]) > 0).any() for c in (HOLES, ELECTRONS))
            if self.links[s] == "xy" and both:
                raise ValueError("metal links 'xy' (a sheet over the whole face) on a face with contacts of both "
                                 "polarities: use lines ('x' or 'y')")
            for c in (HOLES, ELECTRONS):
                m = metal_mask(np.asarray(contact[s, c]) > 0, self.links[s], self.pads[s][c])
                if m.any():
                    self.masks[(s, c)] = m
        self.net, self.jac, self.mode = {}, {}, None
        self._cache = {}

    @classmethod
    def from_physics(cls, physics, contact, dx, dy, b3d):
        if not has_metal(physics):
            return None
        check_physics(physics)
        return cls(physics, contact, dx, dy, b3d)

    def __deepcopy__(self, memo):
        import copy
        new = copy.copy(self)
        new.masks = {k: v.copy() for k, v in self.masks.items()}
        new.net, new.jac, new.mode, new._cache = {}, {}, None, {}
        return new

    def ensure(self, sv):
        mode = bool(getattr(sv, "open_circuit", False))  # the conductances depend on the mode only
        if self.mode != mode:
            self.setup(sv, mode)

    def setup(self, sv, open_circuit):
        self.net, self.jac, self._cache = {}, {}, {}
        self.mode = bool(open_circuit)
        for (s, c), m in self.masks.items():
            g = contact_conductance(sv, s, c, open_circuit)
            if not (g[m] > 0).any():
                continue                                  # disconnected polarity in open circuit: PC3D's treatment
            edge = self.pads[s][c]
            self.net[(s, c)] = MetalNet(m, g, self.dx, self.dy, self.rs[s], self.links[s], edge)

    def active(self, s, c):
        return (s, c) in self.net

    def free(self, s, c):
        return self.net[(s, c)].free

    def term(self, s, c, phi_c, v_c):
        """g·δ on the face (cached on φ_c and V_c)."""
        key = (s, c)
        hit = self._cache.get(key)
        phi_c = np.asarray(phi_c, float)
        if hit is not None and hit[0] == v_c and np.array_equal(hit[1], phi_c):
            return hit[2]
        val = self.net[key].term(phi_c, v_c)
        self._cache[key] = (v_c, phi_c.copy(), val)
        return val

    def jacobian(self, s, c):
        if (s, c) not in self.jac:
            self.jac[(s, c)] = self.net[(s, c)].jacobian()
        return self.jac[(s, c)]


# ---------------------------------------------------------------------- solver hooks (2D and 3D solvers)
def ensure(sv):
    if sv.metal is not None:
        sv.metal.ensure(sv)


def patch_terms(sv, s, sl, vp, vn, th, te):
    """At free metal nodes, PC3D's contact terms g·(V − φ) → g·(φ_m − φ)."""
    mt = sv.metal
    ensure(sv)
    out = []
    for c, t, v in ((HOLES, th, vp), (ELECTRONS, te, vn)):
        if mt.active(s, c):
            full = mt.term(s, c, sv.phi[s, c], v)
            t = np.where(mt.free(s, c)[sl], full[sl], t)
        out.append(t)
    return out[0], out[1]


def patch_slopes(sv, s, sl, gh, ge):
    """At free metal nodes, the contact slope g → k = g − g²(M⁻¹)_ii (the diagonal of −dT/dφ_c)."""
    mt = sv.metal
    ensure(sv)
    out = []
    for c, gg in ((HOLES, gh), (ELECTRONS, ge)):
        if mt.active(s, c):
            k = mt.jacobian(s, c)[0]
            gg = np.where(mt.free(s, c)[sl], k[sl], gg)
        out.append(gg)
    return out[0], out[1]


def neighbour_entries(sv, s, c):
    """Off-diagonal Jacobian entries of the metal's contact term in PC3D's neighbour form (as skinrv's): (row node,
    column node, f) with f = sgn·dT_i/dφ_c,j / q."""
    r, cc, v = sv.metal.jacobian(s, c)[1]
    return r, cc, SIGN[c] * v / Q


def fela_metal(sv):
    """For the loss analysis: s -> ({c: (free mask, g, δ)}, metal link loss per cell area W/cm²), or None."""
    mt = sv.metal
    if mt is None:
        return None
    ensure(sv)

    def f(s):
        from . import state as st
        g, psi = sv.sGamma[s], sv.sPsi[s]
        phis = ((sv.phi[s, HOLES], sv.phi[s, ELECTRONS]) if getattr(sv, "sW", None) is not None   # Gate TR5
                else (st.phi_p(g, psi, sv.eq), st.phi_n(g, psi, sv.eq)))
        vp, vn = sv._contact_potentials()
        out, loss = {}, 0.0
        for c, v in ((HOLES, vp), (ELECTRONS, vn)):
            if mt.active(s, c):
                net = mt.net[(s, c)]
                out[c] = (net.free, net.g, net.delta(phis[c], v))
                loss += net.link_loss(phis[c], v)
        cell = float(net_area_total(sv))
        return out, loss / cell
    return f


def net_area_total(sv):
    nx, ny = sv.nx, sv.ny
    return sv.dx * sv.dy * (nx - 1) * (ny - 1)

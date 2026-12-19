"""Full-cell network layer (opt-in; nothing else in picaflor uses it).

A whole cell is a front grid of fingers and busbars. Each grid node stands for one patch of the cell and draws that
patch's unit-cell current J(V, s)·A from a table computed by picaflor. Here V is the node's front-grid voltage against
the equipotential rear (0 V), and s is the local illumination in suns. Busbars collect the finger currents and
deliver them to pads at the terminal voltage. Perimeter edges add a recombination current per unit length. The
network is solved by Newton's method on the node voltages, with a sparse Jacobian.

Geometry (cm). The cell is Lx × Ly. Fingers run along x at y_j = (j + 1/2)·p (p = Ly / n_fingers). Each finger is
split into nx columns of width Δx = Lx / nx, with a node at each column centre (midpoint rule). Busbars run along y
at x positions that must lie on column boundaries. A finger node next to a busbar joins it through half a column of
finger. Busbar nodes sit where fingers cross. Neighbouring busbar nodes are joined through one pitch of busbar, and a
pad at a cell end through half a pitch. A link of zero resistance merges its two nodes into one unknown.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np

K_B_EV = 8.617333262e-5          #: Boltzmann constant, eV/K


# ====================================================================== unit-cell table
class UnitCellTable:
    """Terminal current density J(V, s) of a unit cell (A/cm², positive = delivered), tabulated at voltages `v` (V)
    and illumination levels `suns` (s = 0 is dark), interpolated by PCHIP in V and linearly in s. At a tabulated
    (V, s) the table returns the stored value exactly."""

    def __init__(self, v: Sequence[float], suns: Sequence[float], j: np.ndarray, vt: float = 0.025693):
        from scipy.interpolate import PchipInterpolator
        self.v = np.asarray(v, float)
        self.suns = np.asarray(suns, float)
        self.j = np.asarray(j, float).reshape(len(self.suns), len(self.v))
        if np.any(np.diff(self.v) <= 0) or np.any(np.diff(self.suns) <= 0):
            raise ValueError("table voltages and suns must be strictly increasing")
        self.vt = vt
        self.series_r = None          #: the unit cell's series resistance, Ω·cm² (from_simulation: 0.0; None: not known)
        self._f = [PchipInterpolator(self.v, row, extrapolate=True) for row in self.j]
        self._d = [f.derivative() for f in self._f]

    @classmethod
    def from_simulation(cls, sim, voltages, suns=(0.0, 0.5, 1.0, 1.2)):
        """Solve picaflor's unit cell at each terminal voltage and illumination level (generation scaled by s). The
        device's own series resistance should be 0: the grid supplies it."""
        if getattr(sim.dev, "series_r", 0.0):
            raise ValueError("set the unit cell's series_r to 0; the network supplies the grid resistance")
        j = np.zeros((len(suns), len(voltages)))
        conv = np.ones_like(j, bool)
        pts = [(float(v), False, sim.gen * s, sim.g_tot * s) for s in suns for v in voltages]
        many = getattr(sim, "solve_many", None)        # in parallel with Numerics(workers > 1): Gate N3
        res = iter(many(pts) if many is not None else [sim.solve(*p) for p in pts])
        for a, s in enumerate(suns):
            for b, v in enumerate(voltages):
                r = next(res)
                j[a, b] = r.j_terminal
                conv[a, b] = bool(getattr(r, "converged", True))
        t = cls(voltages, suns, j, sim.dev.vt)
        t.converged = conv
        t.series_r = float(getattr(sim.dev, "series_r", 0.0) or 0.0)
        return t

    @classmethod
    def constant(cls, j0: float, v=(-1.0, 0.0, 1.0), suns=(0.0, 1.0)):
        """A current source: J = j0·s, independent of V."""
        return cls(v, suns, np.outer(suns, np.ones(len(v))) * j0)

    def _weights(self, s):
        s = np.asarray(s, float)
        k = np.clip(np.searchsorted(self.suns, s, side="right") - 1, 0, len(self.suns) - 2)
        w = (s - self.suns[k]) / (self.suns[k + 1] - self.suns[k])
        return k, w

    def j_and_dj(self, v, s):
        """J(V, s) and ∂J/∂V for arrays v, s (same shape)."""
        v = np.asarray(v, float)
        s = np.broadcast_to(np.asarray(s, float), v.shape)
        k, w = self._weights(s)
        jv = np.empty_like(v)
        dj = np.empty_like(v)
        for kk in np.unique(k):
            m = k == kk
            lo, hi = self._f[kk](v[m]), self._f[kk + 1](v[m])
            dlo, dhi = self._d[kk](v[m]), self._d[kk + 1](v[m])
            ww = w[m]
            jv[m] = np.where(ww == 0.0, lo, (1 - ww) * lo + ww * hi)
            dj[m] = (1 - ww) * dlo + ww * dhi
        return jv, dj

    def __call__(self, v, s=1.0):
        return self.j_and_dj(np.atleast_1d(v), s)[0]


# ====================================================================== the rear grid (Phase F, Gate F5)
@dataclass
class RearGrid:
    """A rear metal grid on the front grid's patches: one rear finger per patch row
    (along x, at the front fingers' y positions), the same columns. A rear with k fingers per patch row enters
    through its per-row resistance r_single/k. The rear pads are at 0 V."""
    r_finger: float                         #: rear finger resistance per length and patch row (Ω/cm)
    busbars_x: Sequence[float]              #: rear busbar positions (cm), on column boundaries
    r_busbar: float = 0.0                   #: rear busbar resistance per length (Ω/cm)
    pads: str = "both ends"                 #: as FullCell.pads


def _grid(nf, nx, dx, p, busbars_x, r_finger, r_busbar, pads):
    """Nodes, links and unknowns of a finger/busbar grid on nf × nx patches (FullCell's rules). Returns dict(n, idx,
    links, m): idx maps each node to its unknown (−1: the pads' voltage), links (a, b, R) with b = −1 the pads."""
    cols = []
    for xb in busbars_x:
        c = xb / dx
        if abs(c - round(c)) > 1e-9:
            raise ValueError(f"busbar at x = {xb} cm is not on a column boundary (Δx = {dx} cm)")
        cols.append(int(round(c)))
    fid = lambda j, i: j * nx + i
    nb = len(cols)
    bid = lambda b, j: nf * nx + b * nf + j
    n = nf * nx + nb * nf
    links = []
    for j in range(nf):
        for i in range(nx - 1):
            if (i + 1) in cols:
                continue
            links.append((fid(j, i), fid(j, i + 1), r_finger * dx))
        for b, c in enumerate(cols):
            if c > 0:
                links.append((fid(j, c - 1), bid(b, j), r_finger * dx / 2))
            if c < nx:
                links.append((fid(j, c), bid(b, j), r_finger * dx / 2))
    for b in range(nb):
        for j in range(nf - 1):
            links.append((bid(b, j), bid(b, j + 1), r_busbar * p))
        if pads in ("both ends", "start"):
            links.append((bid(b, 0), -1, r_busbar * p / 2))
        if pads in ("both ends", "end"):
            links.append((bid(b, nf - 1), -1, r_busbar * p / 2))
        if pads == "all":
            links += [(bid(b, j), -1, 0.0) for j in range(nf)]
    parent = list(range(n + 1))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, r in links:
        if r == 0.0:
            ra, rb = root(a), root(n if b < 0 else b)
            if ra != rb:
                if rb == n:
                    parent[ra] = rb
                else:
                    parent[rb] = ra
    groups = {}
    for a in range(n + 1):
        groups.setdefault(root(a), []).append(a)
    term_root = root(n)
    unknown = {r: k for k, r in enumerate(sorted(g for g in groups if g != term_root))}
    idx = np.array([-1 if root(a) == term_root else unknown[root(a)] for a in range(n)])
    res_links = [(idx[a], -1 if (b < 0 or root(b) == term_root) else idx[b], r) for a, b, r in links if r > 0]
    res_links = [(b, a, r) if a < 0 else (a, b, r) for a, b, r in res_links]
    res_links = [(a, b, r) for a, b, r in res_links if a >= 0 and a != b]
    return dict(n=n, idx=idx, links=res_links, m=len(unknown))


def _conductance(links, m):
    """Link conductance matrix (m × m) and the conductances to the pads (vector)."""
    from scipy.sparse import coo_matrix
    rows, cols, gs = [], [], []
    tvec = np.zeros(m)
    for a, c, r in links:
        g = 1.0 / r
        rows += [a]; cols += [a]; gs += [g]
        if c >= 0:
            rows += [c, a, c]; cols += [c, c, a]; gs += [g, -g, -g]
        else:
            tvec[a] += g
    return coo_matrix((np.array(gs, float), (np.array(rows, int), np.array(cols, int))), shape=(m, m)).tocsr(), tvec


# ====================================================================== the full cell
@dataclass
class FullCell:
    lx: float                               #: cell size along the fingers (cm)
    ly: float                               #: cell size along the busbars (cm)
    n_fingers: int
    nx: int                                 #: finger nodes (columns) across lx
    busbars_x: Sequence[float]              #: busbar positions (cm), on column boundaries (0 and lx allowed)
    r_finger: float                         #: finger resistance per length (Ω/cm)
    r_busbar: float = 0.0                   #: busbar resistance per length (Ω/cm)
    pads: str = "both ends"                 #: "both ends" | "start" | "end" | "all": where busbars meet the terminal
    table: Optional[UnitCellTable] = None
    illumination: Optional[np.ndarray] = None   #: suns per node, shape (n_fingers, nx); default 1
    shading: Optional[np.ndarray] = None        #: fraction of light removed per node, shape (n_fingers, nx)
    j0_edge: float = 0.0                    #: edge J0 per unit length (A/cm)
    n_edge: float = 2.0                     #: edge ideality factor
    edges: str = "all"                      #: "all" | "x" (finger ends only) | "y" (outer finger rows only) | "none"
    temperature: float = 298.15
    rear_grid: Optional[RearGrid] = None    #: a rear grid (None: the rear is equipotential at 0 V)
    edge_table: Optional[object] = None     #: a :class:`picaflor.edge.EdgeTable` (I_e(V, s), A/cm); replaces ``j0_edge``
    _built: dict = field(default_factory=dict, repr=False)

    # ------------------------------------------------------------------ geometry
    @property
    def dx(self):
        return self.lx / self.nx

    @property
    def pitch(self):
        return self.ly / self.n_fingers

    @property
    def area(self):
        return self.lx * self.ly

    def suns_map(self):
        s = np.ones((self.n_fingers, self.nx)) if self.illumination is None else np.asarray(self.illumination, float)
        if self.shading is not None:
            s = s * (1 - np.asarray(self.shading, float))
        return s

    def edge_lengths(self):
        """Edge length per node (cm), shape (n_fingers, nx)."""
        e = np.zeros((self.n_fingers, self.nx))
        if self.edges in ("all", "x"):
            e[:, 0] += self.pitch
            e[:, -1] += self.pitch
        if self.edges in ("all", "y"):
            e[0, :] += self.dx
            e[-1, :] += self.dx
        return e

    def _build(self):
        if self._built:
            return self._built
        nf, nx, dx, p = self.n_fingers, self.nx, self.dx, self.pitch
        cols = []
        for xb in self.busbars_x:
            c = xb / dx
            if abs(c - round(c)) > 1e-9:
                raise ValueError(f"busbar at x = {xb} cm is not on a column boundary (Δx = {dx} cm)")
            cols.append(int(round(c)))
        # node indices: finger nodes 0 .. nf*nx-1; busbar nodes after; terminal = -1
        fid = lambda j, i: j * nx + i
        nb = len(cols)
        bid = lambda b, j: nf * nx + b * nf + j
        n = nf * nx + nb * nf
        links = []                        # (a, b, R) with b = -1 for the terminal
        for j in range(nf):
            for i in range(nx - 1):
                if (i + 1) in cols:       # a busbar between columns i and i+1: both join it, no direct link
                    continue
                links.append((fid(j, i), fid(j, i + 1), self.r_finger * dx))
            for b, c in enumerate(cols):
                if c > 0:
                    links.append((fid(j, c - 1), bid(b, j), self.r_finger * dx / 2))
                if c < nx:
                    links.append((fid(j, c), bid(b, j), self.r_finger * dx / 2))
        for b in range(nb):
            for j in range(nf - 1):
                links.append((bid(b, j), bid(b, j + 1), self.r_busbar * p))
            if self.pads in ("both ends", "start"):
                links.append((bid(b, 0), -1, self.r_busbar * p / 2))
            if self.pads in ("both ends", "end"):
                links.append((bid(b, nf - 1), -1, self.r_busbar * p / 2))
            if self.pads == "all":
                links += [(bid(b, j), -1, 0.0) for j in range(nf)]
        # merge zero-resistance links (union-find; the terminal is node n)
        parent = list(range(n + 1))

        def root(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        for a, b, r in links:
            if r == 0.0:
                ra, rb = root(a), root(n if b < 0 else b)
                if ra != rb:
                    if rb == n:
                        parent[ra] = rb
                    else:
                        parent[rb] = ra
        groups = {}
        for a in range(n + 1):
            groups.setdefault(root(a), []).append(a)
        term_root = root(n)
        unknown = {r: k for k, r in enumerate(sorted(g for g in groups if g != term_root))}
        idx = np.array([-1 if root(a) == term_root else unknown[root(a)] for a in range(n)])
        res_links = [(idx[a], -1 if (b < 0 or root(b) == term_root) else idx[b], r) for a, b, r in links if r > 0]
        res_links = [(b, a, r) if a < 0 else (a, b, r) for a, b, r in res_links]   # the terminal (-1) second
        res_links = [(a, b, r) for a, b, r in res_links if a >= 0 and a != b]
        area = np.zeros(n)
        area[: nf * nx] = dx * p
        suns = np.zeros(n)
        suns[: nf * nx] = self.suns_map().ravel()
        edge = np.zeros(n)
        edge[: nf * nx] = self.edge_lengths().ravel()
        self._built = dict(n=n, idx=idx, links=res_links, area=area, suns=suns, edge=edge, m=len(unknown),
                           finger_ids=np.arange(nf * nx).reshape(nf, nx))
        return self._built

    # ------------------------------------------------------------------ currents
    def node_currents(self, v_node):
        """Current delivered by each node's patch (A) and its derivative, for node voltages v_node (length n)."""
        b = self._build()
        j, dj = self.table.j_and_dj(v_node, b["suns"])
        i = j * b["area"]
        di = dj * b["area"]
        if self.edge_table is not None:
            if self.j0_edge:
                raise ValueError("give either j0_edge or edge_table, not both")
            ie, die = self.edge_table.i_and_di(v_node, b["suns"])
            i = i + ie * b["edge"]
            di = di + die * b["edge"]
        elif self.j0_edge:
            nvt = self.n_edge * K_B_EV * self.temperature
            ex = np.exp(np.minimum(v_node / nvt, 200.0))
            i = i - self.j0_edge * b["edge"] * (ex - 1)
            di = di - self.j0_edge * b["edge"] * ex / nvt
        return i, di

    def _rear(self):
        """The rear grid's nodes and links (over the front grid's nf × nx patches), or None."""
        if self.rear_grid is None:
            return None
        if "rear" not in self._built:
            g = self.rear_grid
            self._build()
            self._built["rear"] = _grid(self.n_fingers, self.nx, self.dx, self.pitch, g.busbars_x, g.r_finger,
                                        g.r_busbar, g.pads)
        return self._built["rear"]

    def solve(self, v_term, v0=None, tol=1e-12, max_iter=100):
        """Node voltages at terminal voltage v_term. Returns (v_node array of length n, terminal current A).
        With a rear grid that has unknowns the front and rear grids are solved together; the rear node
        voltages are then in ``self.last_rear_v``."""
        rr = self._rear()
        if rr is not None and rr["m"] > 0:
            return self._solve_two(v_term, v0, tol, max_iter)
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import spsolve
        b = self._build()
        m, idx = b["m"], b["idx"]
        x = np.full(m, float(v_term)) if v0 is None else np.array(v0, float)
        rows, cols, gs = [], [], []
        for a, c, r in b["links"]:
            g = 1.0 / r
            rows += [a]; cols += [a]; gs += [g]
            if c >= 0:
                rows += [c, a, c]; cols += [c, c, a]; gs += [g, -g, -g]
        rows, cols, gs = np.array(rows), np.array(cols), np.array(gs)
        G = coo_matrix((gs, (rows, cols)), shape=(m, m)).tocsr() if m else None
        tvec = np.zeros(m)
        for a, c, r in b["links"]:
            if c < 0:
                tvec[a] += 1.0 / r
        agg = coo_matrix((np.ones(b["n"]), (np.where(idx >= 0, idx, 0), np.arange(b["n"]))),
                         shape=(max(m, 1), b["n"])).tocsr()
        mask = (idx >= 0).astype(float)

        def full_v(xx):
            return np.where(idx >= 0, xx[np.maximum(idx, 0)] if m else 0.0, v_term)

        for it in range(max_iter):
            if m == 0:
                break
            vn = full_v(x)
            i, di = self.node_currents(vn)
            F = agg @ (i * mask) - (G @ x - tvec * v_term)
            Jm = G - coo_matrix((agg @ (di * mask), (np.arange(m), np.arange(m))), shape=(m, m)).tocsr()
            dx = spsolve(Jm.tocsc(), F)
            # damped step: limit any node change to 2 thermal voltages
            lim = 2 * K_B_EV * self.temperature
            s = min(1.0, lim / max(np.max(np.abs(dx)), 1e-300))
            x = x + s * dx
            if np.max(np.abs(dx)) < tol and s == 1.0:
                break
        else:
            raise RuntimeError(f"network Newton did not converge at V = {v_term}")
        vn = full_v(x)
        i, _ = self.node_currents(vn)
        # terminal current = all patch currents (KCL over the whole network)
        return vn, float(np.sum(i)), x

    def _solve_two(self, v_term, v0, tol, max_iter):
        """Front and rear grids together: patch n delivers i_n = I(V_f,n − V_r,n) into the front grid and
        draws it from the rear grid; front pads at v_term, rear pads at 0."""
        from scipy.sparse import bmat, coo_matrix
        from scipy.sparse.linalg import spsolve
        b, rr = self._build(), self._rear()
        mf, mr = b["m"], rr["m"]
        idf = b["idx"]
        npatch = self.n_fingers * self.nx
        # patch nodes are the first nf·nx nodes of both grids; busbar nodes carry no patch
        idr_all = rr["idx"]
        Gf, tf = _conductance(b["links"], mf)
        Gr, _ = _conductance(rr["links"], mr)
        x = np.concatenate([np.full(mf, float(v_term)), np.zeros(mr)]) if v0 is None else np.array(v0, float)
        nb_f = b["n"]
        aggf = coo_matrix((np.ones(nb_f), (np.where(idf >= 0, idf, 0), np.arange(nb_f))), shape=(max(mf, 1), nb_f)).tocsr()
        maskf = (idf >= 0).astype(float)
        pr = np.arange(npatch)
        idr_p = idr_all[:npatch]
        aggr = coo_matrix((np.ones(npatch), (np.where(idr_p >= 0, idr_p, 0), pr)), shape=(mr, npatch)).tocsr()
        maskr = (idr_p >= 0).astype(float)

        def volts(xx):
            vf = np.where(idf >= 0, xx[:mf][np.maximum(idf, 0)] if mf else 0.0, v_term)
            vr = np.zeros(nb_f)
            vr[:npatch] = np.where(idr_p >= 0, xx[mf:][np.maximum(idr_p, 0)], 0.0)
            return vf, vr

        lim = 2 * K_B_EV * self.temperature
        for it in range(max_iter):
            vf, vr = volts(x)
            i, di = self.node_currents(vf - vr)
            Ff = aggf @ (i * maskf) - (Gf @ x[:mf] - tf * v_term) if mf else np.zeros(0)
            Fr = -(aggr @ (i[:npatch] * maskr)) - Gr @ x[mf:]
            F = np.concatenate([Ff, Fr])
            dp = di[:npatch]
            both = (idf[:npatch] >= 0) & (idr_p >= 0)
            Df = coo_matrix((aggf @ (di * maskf), (np.arange(mf), np.arange(mf))), shape=(mf, mf)).tocsr() if mf else None
            Dr = coo_matrix((aggr @ (dp * maskr), (np.arange(mr), np.arange(mr))), shape=(mr, mr)).tocsr()
            Cfr = coo_matrix((dp[both], (idf[:npatch][both], idr_p[both])), shape=(mf, mr)).tocsr() if mf else None
            # Jm = −∂F/∂x (the present solve's convention: dx = Jm⁻¹ F)
            if mf:
                Jm = bmat([[Gf - Df, Cfr], [Cfr.T, Gr - Dr]]).tocsc()
            else:
                Jm = (Gr - Dr).tocsc()
            dx = spsolve(Jm, F)
            s = min(1.0, lim / max(np.max(np.abs(dx)), 1e-300))
            x = x + s * dx
            if np.max(np.abs(dx)) < tol and s == 1.0:
                break
        else:
            raise RuntimeError(f"network Newton (two grids) did not converge at V = {v_term}")
        vf, vr = volts(x)
        i, _ = self.node_currents(vf - vr)
        self.last_rear_v = vr
        self.last_rear_x = x[mf:].copy()
        return vf, float(np.sum(i)), x

    def rear_link_losses(self, x_rear=None):
        """Ohmic power dissipated in the rear grid's links (W), for the rear unknowns (default: the last solve's)."""
        rr = self._rear()
        xr = self.last_rear_x if x_rear is None else np.asarray(x_rear, float)
        p = 0.0
        for a, c, r in rr["links"]:
            p += (xr[a] - (0.0 if c < 0 else xr[c])) ** 2 / r
        return p

    def current(self, v_term, v0=None):
        return self.solve(v_term, v0)[1]

    def link_losses(self, v_node, v_term):
        """Ohmic power dissipated in the grid links (W)."""
        b = self._build()
        idx = b["idx"]
        # voltages per unknown: take any node of each group
        vu = {}
        for a in range(b["n"]):
            if idx[a] >= 0:
                vu[idx[a]] = v_node[a]
        p = 0.0
        for a, c, r in b["links"]:
            va = vu[a]
            vc = v_term if c < 0 else vu[c]
            p += (va - vc) ** 2 / r
        return p

    def light_iv(self, p_in=0.1):
        """Isc (A), Voc (V), Pmax (W), FF, efficiency (%) of the whole cell; p_in = W/cm² at 1 sun."""
        from scipy.optimize import brentq, minimize_scalar
        isc = self.current(0.0)
        hi = 0.5
        while self.current(hi) > 0:
            hi += 0.05
            if hi > 1.5:
                raise RuntimeError("no Voc below 1.5 V")
        voc = brentq(self.current, 0.0, hi, xtol=1e-12)
        r = minimize_scalar(lambda v: -v * self.current(v), bounds=(0.5 * voc, voc), method="bounded",
                            options={"xatol": 1e-9})
        vmp = float(r.x)
        pmax = vmp * self.current(vmp)
        ff = pmax / (voc * isc)
        return {"Isc": isc, "Jsc": isc / self.area, "Voc": voc, "Vmp": vmp, "Pmax": pmax, "FF": ff,
                "Eff": 100 * pmax / (p_in * self.area)}

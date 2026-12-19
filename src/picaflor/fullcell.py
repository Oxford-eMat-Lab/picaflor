"""Geometry-driven full-cell integrator (opt-in; ``FullCell`` and ``RearGrid`` stay as they are).

The cell is a lattice of patches (cell centres on a possibly non-uniform grid). Each patch owns an area, an
illumination, a junction node and draws J(V, s)·A from a :class:`picaflor.network.UnitCellTable` (the unit cell's
lateral conduction across one pitch is inside the table). Everything the table does not contain comes from the
geometry description: lines (fingers, busbars, wires, ribbons; uniform or tapered), sheets (TCO, emitter, rear metal),
pads and the outline. Edge elements along the outline draw I_e(V, s)·ℓ from a
:class:`picaflor.edge.EdgeTable` (or a diode with J0 per length). The network is solved by Newton on the node voltages,
sparse, damped to 2 V_t; zero-resistance links are merged (union-find) as in ``network._grid``.

Descriptions are plain dataclasses with ``to_dict`` / ``from_dict`` (JSON). Lengths cm, resistances Ω, sheet Ω/sq,
resistivities Ω·cm, contact resistivities Ω·cm², currents A, J in A/cm².
"""
from __future__ import annotations

import dataclasses
import json
import math
import warnings
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np

K_B_EV = 8.617333262e-5


# ====================================================================== description
def _to(o):
    if dataclasses.is_dataclass(o):
        return {f.name: _to(getattr(o, f.name)) for f in dataclasses.fields(o)}
    if isinstance(o, (list, tuple)):
        return [_to(x) for x in o]
    if isinstance(o, dict):
        return {k: _to(v) for k, v in o.items()}
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


@dataclass
class Outline:
    """Rectangle lx × ly; ``chamfer`` cuts the four corners by that leg (pseudo-square); ``polygon`` (list of (x, y))
    overrides both. A half, third or segmented cell is a smaller outline (its own ``lx``, ``ly`` and lattice)."""
    lx: float
    ly: float
    chamfer: float = 0.0
    polygon: Optional[List[List[float]]] = None

    def polygon_vertices(self):
        """The vertices (x, y), cm: ``polygon`` if given, else the rectangle or its chamfered form."""
        if self.polygon:
            return [tuple(p) for p in self.polygon]
        c, lx, ly = self.chamfer, self.lx, self.ly
        if c <= 0:
            return [(0, 0), (lx, 0), (lx, ly), (0, ly)]
        return [(c, 0), (lx - c, 0), (lx, c), (lx, ly - c), (lx - c, ly), (c, ly), (0, ly - c), (0, c)]

    def perimeter(self):
        """Length of the outline, cm."""
        v = self.polygon_vertices()
        return sum(math.dist(v[i], v[(i + 1) % len(v)]) for i in range(len(v)))

    def inside(self, x, y):
        """Boolean array: whether the points (``x``, ``y``), cm (arrays of one shape), are inside the outline."""
        v = self.polygon_vertices()
        xs, ys = np.array([p[0] for p in v]), np.array([p[1] for p in v])
        inside = np.zeros(np.shape(x), bool)
        j = len(v) - 1
        for i in range(len(v)):
            cond = ((ys[i] > y) != (ys[j] > y)) & (x < (xs[j] - xs[i]) * (y - ys[i]) / (ys[j] - ys[i] + 1e-300) + xs[i])
            inside ^= cond
            j = i
        return inside


@dataclass
class Line:
    """An axis-aligned metal line from (x0, y0) to (x1, y1). Width ``w0`` at the start, ``w1`` at the end (taper).
    Resistance per length: ``r_lin`` if given, else rho/(area) with ``area`` (wire cross-section) or c·w·height.
    ``contact``: "table" (the unit-cell table contains the contact; the line node is the patch node), "tlm" (contact
    to the sheet through the transmission-line impedance, ρc and the sheet resistance), "rho_c" (ρc/(w·ℓ)), "none".
    ``on_boundary``: a line along y placed on a column boundary (as FullCell's busbars); it shades each neighbouring
    column by half of ``shade_width`` (its width when ``shade_width`` is None), as lines inside cells shade theirs.
    ``in_edge_zone``: a frame line whose contact, recombination and shading next to the edge are described by
    the edge table's :class:`picaflor.edge.EdgeZone`; the line keeps its resistance and position in the network and adds
    no shading, so the shading is counted once (in the zone's ``transmission``)."""
    family: str
    x0: float
    y0: float
    x1: float
    y1: float
    w0: float = 0.0
    w1: Optional[float] = None
    height: float = 0.0
    area: Optional[float] = None
    rho: float = 0.0
    c: float = 1.0
    r_lin: Optional[float] = None
    contact: str = "table"
    rho_c: float = 0.0
    one_sided: bool = False
    grid: str = "front"
    feed: str = "none"
    r_feed: Optional[float] = None
    shade_width: Optional[float] = None
    on_boundary: bool = False
    in_edge_zone: bool = False       #: the shading of this line is in the edge table's zone (its transmission): none here

    def vertical(self):
        """True if the line runs more along y than along x."""
        return abs(self.x1 - self.x0) < abs(self.y1 - self.y0)

    def width_at(self, t):
        """Width, cm, at the fraction ``t`` (0 to 1) of the length from the start; linear taper from ``w0`` to ``w1``."""
        w1 = self.w0 if self.w1 is None else self.w1
        return self.w0 + (w1 - self.w0) * t

    def r_between(self, t0, t1):
        """Resistance of the part of the line between fractions t0 < t1 (exact for a linear taper)."""
        length = math.hypot(self.x1 - self.x0, self.y1 - self.y0) * (t1 - t0)
        if self.r_lin is not None:
            return self.r_lin * length
        w1 = self.w0 if self.w1 is None else self.w1
        if self.area is not None:
            return self.rho / self.area * length
        wa, wb = self.width_at(t0), self.width_at(t1)
        k = self.rho / (self.c * self.height)
        if abs(wb - wa) < 1e-12 * max(wa, wb, 1e-300):
            return k * length / wa
        return k * length * math.log(wb / wa) / (wb - wa)


@dataclass
class Sheet:
    """A conducting sheet (TCO, emitter, rear metal) over the rectangle (x0, y0)–(x1, y1), cm, with sheet resistance
    ``r_sheet`` (Ω/sq) on the front or rear grid (``grid``)."""
    x0: float
    y0: float
    x1: float
    y1: float
    r_sheet: float
    grid: str = "front"
    directions: str = "xy"                          #: conduction directions: "xy", "x" or "y" ("y" = no lateral coupling along the lines)
    feed: List[str] = field(default_factory=list)   #: sides ("left", "right", "bottom", "top") held at the plus terminal through half a cell


@dataclass
class Pad:
    """A cell node held at a terminal: ``terminal`` "plus" (V_term) or "minus" (0 V), on ``grid``."""
    x: float
    y: float
    grid: str = "front"
    terminal: str = "plus"


@dataclass
class Maps:
    """Maps over the lattice: the illumination (suns) and the extra shading (the fraction of the light removed by
    shading that the unit-cell table does not contain). Each is a scalar or an array of shape ny × nx."""
    illumination: object = 1.0        #: suns, scalar or ny × nx
    extra_shading: object = 0.0       #: fraction removed, scalar or ny × nx (shading the table does not contain)


@dataclass
class EdgeLaw:
    """``kind`` "none", "diode" (j0 A/cm, n) or "table" (an EdgeTable object, not serialised)."""
    kind: str = "none"
    j0: float = 0.0
    n: float = 2.0
    sides: str = "all"                #: "all" | "x" | "y"


@dataclass
class FullCellCase:
    """The description of a whole cell: ``outline`` and a lattice of ``nx`` × ``ny`` cells (uniform, or bounded by
    ``x_edges`` and ``y_edges``), with ``lines``, ``sheets``, ``pads``, ``maps`` and the ``edge`` law. Lengths cm,
    resistances Ω, sheet resistances Ω/sq, resistivities Ω·cm, contact resistivities Ω·cm². Serialised to JSON by
    ``to_json`` and read back by ``from_json`` (the edge table object is not serialised)."""
    outline: Outline
    nx: int
    ny: int
    lines: List[Line] = field(default_factory=list)
    sheets: List[Sheet] = field(default_factory=list)
    pads: List[Pad] = field(default_factory=list)
    maps: Maps = field(default_factory=Maps)
    edge: EdgeLaw = field(default_factory=EdgeLaw)
    x_edges: Optional[List[float]] = None       #: non-uniform lattice (length nx + 1), else uniform
    y_edges: Optional[List[float]] = None
    temperature: float = 298.15
    tables: Dict[str, str] = field(default_factory=dict)   #: region -> table name (documentation / excludes)
    name: str = ""
    edge_table: object = field(default=None, repr=False, compare=False)
    ibc: bool = False       #: interdigitated back contact: lattice rows come in pairs (p-line row, n-line row); a patch joins them

    def to_dict(self):
        """The case as nested dicts and lists (JSON types); the edge table is left out."""
        d = _to(self)
        d.pop("edge_table", None)
        return d

    def to_json(self):
        """The case as a JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_dict(cls, d):
        """A case from the dict of ``to_dict``. A non-empty ``cuts`` list is refused (cuts were removed)."""
        d = dict(d)
        if d.pop("cuts", None):          # an empty list (cases saved before cuts were removed) is accepted
            raise ValueError("cuts were removed from the full-cell description: a half, third or segmented cell is a "
                             "smaller outline; give it its own lx, ly, lattice and lines")
        return cls(outline=Outline(**d.pop("outline")), lines=[Line(**x) for x in d.pop("lines", [])],
                   sheets=[Sheet(**x) for x in d.pop("sheets", [])], pads=[Pad(**x) for x in d.pop("pads", [])],
                   maps=Maps(**d.pop("maps", {})), edge=EdgeLaw(**d.pop("edge", {})), **d)

    @classmethod
    def from_json(cls, s):
        """A case from the JSON string of ``to_json``."""
        return cls.from_dict(json.loads(s))


# ====================================================================== network
class Network:
    """Graph built from a case. Use :func:`build`."""

    def __init__(self):
        self.n = 0
        self.fixed = {}                 # node -> "plus" | "minus"
        self.links = []                 # (a, b, R, ((family, R_part), ...))
        self.elems = []                 # (kind, top, bot, size, suns_or_edge_len)
        self.cell_node = None

    def new(self):
        """Add a node and return its index."""
        self.n += 1
        return self.n - 1


def _centres(e):
    e = np.asarray(e, float)
    return 0.5 * (e[1:] + e[:-1])


def build(case: FullCellCase, table, edge_table=None):
    """Turn a case into a solved-ready :class:`Solver`."""
    o = case.outline
    xe = np.asarray(case.x_edges, float) if case.x_edges is not None else np.linspace(0, o.lx, case.nx + 1)
    ye = np.asarray(case.y_edges, float) if case.y_edges is not None else np.linspace(0, o.ly, case.ny + 1)
    nx, ny = len(xe) - 1, len(ye) - 1
    xc, yc = _centres(xe), _centres(ye)
    dx, dy = np.diff(xe), np.diff(ye)
    X, Y = np.meshgrid(xc, yc)                  # shape (ny, nx)
    active = o.inside(X, Y)
    g = Network()
    # ---- node ids: junction (front) node per active cell, row-major in (j, i): j*nx + i keeps FullCell's numbering
    F = -np.ones((ny, nx), int)
    for j in range(ny):
        for i in range(nx):
            if active[j, i]:
                F[j, i] = g.new()
    # ---- metal nodes per (grid, i, j)
    M = {}
    rear_nodes = {}
    shade = np.zeros((ny, nx))
    metal_cell = np.zeros((ny, nx), bool)

    def cell_of(x, y):
        return int(np.clip(np.searchsorted(xe, x, side="right") - 1, 0, nx - 1)), \
            int(np.clip(np.searchsorted(ye, y, side="right") - 1, 0, ny - 1))
    # first pass: lines that live in cells
    line_cells = []
    for ln in case.lines:
        if ln.on_boundary:
            line_cells.append(None)
            continue
        cells = []
        if ln.vertical():
            i, _ = cell_of(ln.x0, ln.y0)
            lo, hi = sorted((ln.y0, ln.y1))
            for j in range(ny):
                if lo - 1e-12 <= yc[j] <= hi + 1e-12:
                    cells.append((i, j))
            if ln.y1 < ln.y0:
                cells.reverse()
        else:
            _, j = cell_of(ln.x0, ln.y0)
            lo, hi = sorted((ln.x0, ln.x1))
            for i in range(nx):
                if lo - 1e-12 <= xc[i] <= hi + 1e-12:
                    cells.append((i, j))
            if ln.x1 < ln.x0:
                cells.reverse()
        line_cells.append(cells)
    for ln, cells in zip(case.lines, line_cells):
        if cells is None:
            continue
        for (i, j) in cells:
            if F[j, i] < 0:
                continue
            key = (ln.grid, i, j)
            if key not in M:
                if ln.grid == "front" and ln.contact in ("table", "tlm"):
                    M[key] = F[j, i]
                else:
                    M[key] = g.new()
            if ln.contact == "tlm" and ln.grid == "front":
                metal_cell[j, i] = True
            sw = ln.shade_width if ln.shade_width is not None else ln.width_at(0.5)
            if ln.in_edge_zone:
                sw = 0.0
            if ln.vertical():
                shade[j, i] += sw * dy[j] / (dx[i] * dy[j])
            else:
                shade[j, i] += sw * dx[i] / (dx[i] * dy[j])
    # on-boundary lines: one node per row at a column boundary
    bnodes = {}
    for k, ln in enumerate(case.lines):
        if not ln.on_boundary:
            continue
        c = int(round(np.searchsorted(xe, ln.x0 - 1e-12)))
        if abs(xe[c] - ln.x0) > 1e-9 * o.lx:
            raise ValueError(f"line at x = {ln.x0} cm is not on a column boundary")
        lo, hi = sorted((ln.y0, ln.y1))
        rows = [j for j in range(ny) if lo - 1e-12 <= yc[j] <= hi + 1e-12 and (F[j, :] >= 0).any()]
        bnodes[k] = (c, rows, {j: g.new() for j in rows})
        # shading of a line on a column boundary: half its width on each neighbouring column (as the lines inside cells)
        sw = ln.shade_width if ln.shade_width is not None else ln.width_at(0.5)
        if ln.in_edge_zone:
            sw = 0.0
        for j in rows:
            for i in (c - 1, c):
                if 0 <= i < nx and F[j, i] >= 0:
                    shade[j, i] += 0.5 * sw / dx[i]
    # ---- links
    def add(a, b, r, fam):
        if a == b:
            return
        g.links.append((a, b, r, tuple(fam)))
    broken = set()      # (j, i): x-link between cells i-1 and i is replaced by a busbar node
    for k, (c, rows, ids) in bnodes.items():
        for j in rows:
            broken.add((case.lines[k].grid, j, c))
    for ln, cells in zip(case.lines, line_cells):
        if cells is None:
            continue
        cells = [c_ for c_ in cells if F[c_[1], c_[0]] >= 0]
        n = len(cells)
        if n == 0:
            continue
        # positions of the node centres along the line, as fractions of the line
        if ln.vertical():
            pos = np.array([(yc[j] - ln.y0) / (ln.y1 - ln.y0) for (_, j) in cells])
            horiz = False
        else:
            pos = np.array([(xc[i] - ln.x0) / (ln.x1 - ln.x0) for (i, _) in cells])
            horiz = True
        for a in range(n - 1):
            (i0, j0), (i1, j1) = cells[a], cells[a + 1]
            if horiz and (ln.grid, j0, i1) in broken:
                continue
            r = ln.r_between(pos[a], pos[a + 1])
            add(M[(ln.grid, i0, j0)], M[(ln.grid, i1, j1)], r, [(ln.family, r)])
        # contact to the sheet / the cell
        for idx, (i, j) in enumerate(cells):
            w = ln.width_at(pos[idx])
            length = dx[i] if horiz else dy[j]
            if ln.contact == "rho_c" and ln.grid == "front":
                r = ln.rho_c / (w * length)
                add(F[j, i], M[(ln.grid, i, j)], r, [("contact", r)])
            elif ln.contact == "tlm" and ln.grid == "front":
                for (ii, jj) in ((i, j - 1), (i, j + 1)) if horiz else ((i - 1, j), (i + 1, j)):
                    if not (0 <= ii < nx and 0 <= jj < ny and F[jj, ii] >= 0):
                        continue
                    rs = _sheet_at(case, xc[ii], yc[jj])
                    if rs is None:
                        continue
                    if ln.rho_c <= 0:
                        z = 0.0
                    else:
                        lt = math.sqrt(ln.rho_c / rs)
                        z = (math.sqrt(ln.rho_c * rs) / math.tanh(w / lt) if ln.one_sided
                             else math.sqrt(ln.rho_c * rs) / math.tanh(w / (2 * lt)))
                    half = (dy[jj] / 2 / dx[i]) * rs if horiz else (dx[ii] / 2 / dy[j]) * rs
                    rc = z / length
                    add(F[jj, ii], M[(ln.grid, i, j)], half + rc, [("sheet", half), ("contact", rc)])
        # feeds
        if ln.feed != "none":
            term = "plus" if ln.grid in ("front", "rear_p") else "minus"
            ends = {"start": [0], "end": [n - 1], "both": [0, n - 1]}[ln.feed]
            for e in ends:
                i, j = cells[e]
                length = dx[i] if horiz else dy[j]
                r = ln.r_feed if ln.r_feed is not None else ln.r_between(0, 0.5 * length / math.hypot(ln.x1 - ln.x0, ln.y1 - ln.y0))
                node = M[(ln.grid, i, j)]
                t = g.new()
                g.fixed[t] = term
                add(node, t, r, [(ln.family, r)])
    # busbars on boundaries: half-links to the x-lines on either side, chain between rows, feed
    for k, (c, rows, ids) in bnodes.items():
        ln = case.lines[k]
        for j in rows:
            for (iL, iR) in ((c - 1, c), ):
                for side, i in (("L", c - 1), ("R", c)):
                    if 0 <= i < nx and (ln.grid, i, j) in M:
                        # the x-line through this cell: its resistance per length at the cell
                        xl = next((q for q, cs in zip(case.lines, line_cells) if cs is not None and not q.vertical()
                                   and (i, j) in cs and q.grid == ln.grid), None)
                        if xl is None:
                            continue
                        t = ((xc[i] - xl.x0) / (xl.x1 - xl.x0))
                        r = xl.r_lin * dx[i] / 2 if xl.r_lin is not None else \
                            xl.r_between(t, t + 0.5 * dx[i] / abs(xl.x1 - xl.x0)) if side == "L" else \
                            xl.r_between(t - 0.5 * dx[i] / abs(xl.x1 - xl.x0), t)
                        add(M[(ln.grid, i, j)], ids[j], r, [(xl.family, r)])
        for a in range(len(rows) - 1):
            r = ln.r_lin * dy[rows[a]] if ln.r_lin is not None else ln.rho / (ln.c * ln.height * ln.w0) * dy[rows[a]]
            add(ids[rows[a]], ids[rows[a + 1]], r, [(ln.family, r)])
        if ln.feed != "none":
            term = "plus" if ln.grid in ("front", "rear_p") else "minus"
            ends = {"start": [rows[0]], "end": [rows[-1]], "both": [rows[0], rows[-1]]}.get(ln.feed, [])
            for j in ends:
                r = (ln.r_lin * dy[j] / 2) if ln.r_lin is not None else ln.rho / (ln.c * ln.height * ln.w0) * dy[j] / 2
                t = g.new()
                g.fixed[t] = term
                if ln.feed == "all":
                    pass
                add(ids[j], t, r, [(ln.family, r)])
            if ln.feed == "all":
                for j in rows:
                    t = g.new(); g.fixed[t] = term
                    add(ids[j], t, 0.0, [(ln.family, 0.0)])
    # ---- sheets
    for sh in case.sheets:
        inside = (X >= sh.x0) & (X <= sh.x1) & (Y >= sh.y0) & (Y <= sh.y1) & active & ~metal_cell
        for j in range(ny):
            for i in range(nx):
                if not inside[j, i]:
                    continue
                if i + 1 < nx and inside[j, i + 1] and "x" in sh.directions:
                    r = sh.r_sheet * (xc[i + 1] - xc[i]) / (0.5 * (dy[j] + dy[j]))
                    add(F[j, i], F[j, i + 1], r, [("sheet", r)])
                if j + 1 < ny and inside[j + 1, i] and "y" in sh.directions:
                    r = sh.r_sheet * (yc[j + 1] - yc[j]) / (0.5 * (dx[i] + dx[i]))
                    add(F[j, i], F[j + 1, i], r, [("sheet", r)])
        for side in sh.feed:
            term = "plus" if sh.grid == "front" else "minus"
            for j in range(ny):
                for i in range(nx):
                    if not inside[j, i]:
                        continue
                    if side == "left" and not (i > 0 and inside[j, i - 1]):
                        r = sh.r_sheet * (dx[i] / 2) / dy[j]
                    elif side == "right" and not (i + 1 < nx and inside[j, i + 1]):
                        r = sh.r_sheet * (dx[i] / 2) / dy[j]
                    elif side == "bottom" and not (j > 0 and inside[j - 1, i]):
                        r = sh.r_sheet * (dy[j] / 2) / dx[i]
                    elif side == "top" and not (j + 1 < ny and inside[j + 1, i]):
                        r = sh.r_sheet * (dy[j] / 2) / dx[i]
                    else:
                        continue
                    t = g.new(); g.fixed[t] = term
                    add(F[j, i], t, r, [("sheet", r)])
    # ---- pads at cells
    for p in case.pads:
        i, j = cell_of(p.x, p.y)
        node = M.get((p.grid, i, j), F[j, i] if p.grid == "front" else None)
        if node is None or node < 0:
            raise ValueError("pad is not on an active cell / line")
        t = g.new(); g.fixed[t] = p.terminal
        add(node, t, 0.0, [("pad", 0.0)])
    # ---- elements: cells and edges
    illum = np.broadcast_to(np.asarray(case.maps.illumination, float), (ny, nx))
    extra = np.broadcast_to(np.asarray(case.maps.extra_shading, float), (ny, nx))
    suns = illum * (1.0 - np.minimum(shade, 0.99)) * (1.0 - extra)
    ground = g.new(); g.fixed[ground] = "minus"
    # edge lengths per active cell
    edge_len = np.zeros((ny, nx))
    stair = 0.0
    for j in range(ny):
        for i in range(nx):
            if not active[j, i]:
                continue
            for (ii, jj, ln_) in ((i - 1, j, dy[j]), (i + 1, j, dy[j]), (i, j - 1, dx[i]), (i, j + 1, dx[i])):
                exposed = not (0 <= ii < nx and 0 <= jj < ny and active[jj, ii])
                if exposed:
                    side_x = ii != i
                    stair += ln_                 # every exposed side: the staircase of the whole outline (OM33)
                    if case.edge.sides == "all" or (case.edge.sides == "x" and side_x) or (case.edge.sides == "y" and not side_x):
                        edge_len[j, i] += ln_
    if case.outline.polygon or case.outline.chamfer > 0:
        if stair > 0:
            edge_len *= o.perimeter() / stair
    rear_ids = {}
    if case.ibc:
        # one patch per (column, row pair): between the p line's node (even row) and the n line's node (odd row)
        for j in range(0, ny - 1, 2):
            for i in range(nx):
                tp, bn = M.get(("rear_p", i, j)), M.get(("rear_n", i, j + 1))
                if tp is None or bn is None:
                    continue
                area = dx[i] * (dy[j] + dy[j + 1])
                s_ = 0.5 * (suns[j, i] + suns[j + 1, i])
                g.elems.append(("cell", tp, bn, area, s_))
                if edge_len[j, i] + edge_len[j + 1, i] > 0 and case.edge.kind != "none":
                    g.elems.append(("edge", tp, bn, edge_len[j, i] + edge_len[j + 1, i], s_))
        for f_ in F.ravel():
            if f_ >= 0:
                g.fixed[f_] = "minus"            # unused junction nodes: inert
        g.cell_node = F
        g.geom = dict(xe=xe, ye=ye, xc=xc, yc=yc, dx=dx, dy=dy, active=active, shade=shade, edge_len=edge_len, suns=suns)
        return _solver(g, case, table, edge_table)
    for j in range(ny):
        for i in range(nx):
            if F[j, i] < 0:
                continue
            bot = M.get(("rear", i, j), ground)
            area = dx[i] * dy[j]
            g.elems.append(("cell", F[j, i], bot, area, suns[j, i]))
            if edge_len[j, i] > 0 and case.edge.kind != "none":
                g.elems.append(("edge", F[j, i], bot, edge_len[j, i], suns[j, i]))
    g.cell_node = F
    g.geom = dict(xe=xe, ye=ye, xc=xc, yc=yc, dx=dx, dy=dy, active=active, shade=shade, edge_len=edge_len, suns=suns)
    return _solver(g, case, table, edge_table)


def _solver(g, case, table, edge_table):
    """The :class:`Solver` of a built network, with the warnings of an edge law "table" without a table and of a unit-cell
    table whose device had a series resistance (the latter names limitation L47 of the manual's Limits page)."""
    et = edge_table if edge_table is not None else case.edge_table
    if case.edge.kind == "table" and et is None and any(e[0] == "edge" for e in g.elems):
        warnings.warn('the edge law EdgeLaw("table") needs an edge table: give it as the edge_table argument of build, as '
                      'case.edge_table, or give the wall to full_cell, which builds it. Without a table the edge current is '
                      'zero and no edge loss is computed; the run continues.', UserWarning, stacklevel=3)
    rs = getattr(table, "series_r", None)
    if rs is not None and rs != 0:
        from .robust import with_reference
        w = UserWarning(with_reference(
            f"the unit-cell table was made from a device with series_r = {rs} ohm cm2: that series resistance is in the "
            "table and the network adds the grid's resistance (fingers, busbars, contacts, sheets) again, so the lateral "
            "resistance of the unit cell is counted twice. Rebuild the table from a device with series_r = 0.", "L47"))
        w.limit = "L47"                                # limitation L47: the split between the table and the geometry
        warnings.warn(w, stacklevel=3)
    return Solver(g, case, table, et)


def _sheet_at(case, x, y):
    for sh in case.sheets:
        if sh.x0 <= x <= sh.x1 and sh.y0 <= y <= sh.y1:
            return sh.r_sheet
    return None


# ====================================================================== solver
class Solver:
    """The network of a case, solved by Newton's method on the node voltages (returned by :func:`build`). ``table`` is
    the unit-cell table, ``edge_table`` the optional edge table; the results of the last solve stay in ``last``."""

    def __init__(self, g: Network, case: FullCellCase, table, edge_table):
        self.g, self.case, self.table, self.etable = g, case, table, edge_table
        n = g.n
        parent = list(range(n))

        def root(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        self._root = root
        for a, b, r, _ in g.links:
            if r == 0.0:
                ra, rb = root(a), root(b)
                if ra != rb:
                    parent[rb] = ra
        # fixed nodes: all "plus" nodes share the plus terminal, all "minus" the minus one
        groups = {}
        for a in range(n):
            groups.setdefault(root(a), []).append(a)
        self.kind = np.zeros(n, int)            # 0 unknown, 1 plus, 2 minus
        for f, t in g.fixed.items():
            self.kind[f] = 1 if t == "plus" else 2
        grp_kind = {}
        for r_, members in groups.items():
            ks = {self.kind[a] for a in members} - {0}
            if len(ks) > 1:
                raise ValueError("a zero-resistance link joins the plus and minus terminals")
            grp_kind[r_] = ks.pop() if ks else 0
        unknown = {r_: k for k, r_ in enumerate(sorted(r_ for r_, kd in grp_kind.items() if kd == 0))}
        self.idx = np.array([unknown.get(root(a), -1) for a in range(n)])
        self.nodekind = np.array([grp_kind[root(a)] for a in range(n)])
        self.m = len(unknown)
        self.links = [(self.idx[a], self.idx[b], a, b, r, fam) for a, b, r, fam in g.links if r > 0]
        self.elems = g.elems
        self.top = np.array([e[1] for e in g.elems]); self.bot = np.array([e[2] for e in g.elems])
        self.size = np.array([e[3] for e in g.elems]); self.s = np.array([e[4] for e in g.elems])
        self.is_edge = np.array([e[0] == "edge" for e in g.elems])
        self.last = None

    # voltage of every node from the unknown vector
    def volts(self, x, v_term):
        """Voltage of every node, V, from the vector ``x`` of the unknown nodes; nodes on the plus terminal get ``v_term``."""
        v = np.zeros(self.g.n)
        u = self.idx >= 0
        v[u] = x[self.idx[u]]
        v[self.nodekind == 1] = v_term
        return v

    def _currents(self, v):
        vv = v[self.top] - v[self.bot]
        i = np.zeros(len(self.elems)); di = np.zeros(len(self.elems))
        c = ~self.is_edge
        j, dj = self.table.j_and_dj(vv[c], self.s[c])
        i[c] = j * self.size[c]; di[c] = dj * self.size[c]
        e = self.is_edge
        if e.any():
            if self.etable is not None:
                ie, die = self.etable.i_and_di(vv[e], self.s[e])
                i[e] = ie * self.size[e]; di[e] = die * self.size[e]
            else:
                ed = self.case.edge
                nvt = ed.n * K_B_EV * self.case.temperature
                ex = np.exp(np.minimum(vv[e] / nvt, 200.0))
                i[e] = -ed.j0 * self.size[e] * (ex - 1)
                di[e] = -ed.j0 * self.size[e] * ex / nvt
        return i, di

    def solve(self, v_term, x0=None, tol=1e-12, max_iter=100, damp=True):
        """Solve at the terminal voltage ``v_term`` (V), starting from ``x0`` (the unknown nodes) if given; with ``damp``
        no step exceeds 2 V_t. Returns (node voltages, terminal current in A, unknown-node vector) and keeps them in
        ``last``. Raises ``RuntimeError`` if Newton's method has not converged after ``max_iter`` steps."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import spsolve
        m = self.m
        n = self.g.n
        x = np.full(m, float(v_term)) if x0 is None else np.array(x0, float)
        rows, cols, gs = [], [], []
        for ia, ib, a, b, r, _ in self.links:
            gg = 1.0 / r
            if ia >= 0 and ib >= 0 and ia != ib:
                rows += [ia, ib, ia, ib]; cols += [ia, ib, ib, ia]; gs += [gg, gg, -gg, -gg]
            elif ia >= 0 and ib < 0:
                rows.append(ia); cols.append(ia); gs.append(gg)
            elif ib >= 0 and ia < 0:
                rows.append(ib); cols.append(ib); gs.append(gg)
        G = coo_matrix((gs, (rows, cols)), shape=(m, m)).tocsr() if m else None
        # source vector for the terminal: b_k = sum g*V_fixed over links to fixed nodes
        bvec = np.zeros(m)
        for ia, ib, a, b, r, _ in self.links:
            gg = 1.0 / r
            if ia >= 0 and ib < 0 and self.nodekind[b] == 1:
                bvec[ia] += gg * v_term
            if ib >= 0 and ia < 0 and self.nodekind[a] == 1:
                bvec[ib] += gg * v_term
        lim = 2 * K_B_EV * self.case.temperature
        tu = np.where(self.idx[self.top] >= 0, self.idx[self.top], 0); bu = np.where(self.idx[self.bot] >= 0, self.idx[self.bot], 0)
        mt = self.idx[self.top] >= 0; mb = self.idx[self.bot] >= 0
        for it in range(max_iter):
            if m == 0:
                break
            v = self.volts(x, v_term)
            i, di = self._currents(v)
            Fv = np.zeros(m)
            np.add.at(Fv, tu[mt], i[mt]); np.add.at(Fv, bu[mb], -i[mb])
            F = Fv - (G @ x - bvec)
            dg = np.zeros(m)
            np.add.at(dg, tu[mt], di[mt]); np.add.at(dg, bu[mb], di[mb])
            Jm = G - coo_matrix((dg, (np.arange(m), np.arange(m))), shape=(m, m)).tocsr()
            both = mt & mb
            if both.any():
                off = coo_matrix((np.concatenate([-di[both], -di[both]]),
                                  (np.concatenate([tu[both], bu[both]]), np.concatenate([bu[both], tu[both]]))), shape=(m, m)).tocsr()
                Jm = Jm - off
            dxv = spsolve(Jm.tocsc(), F)
            s = min(1.0, lim / max(np.max(np.abs(dxv)), 1e-300)) if damp else 1.0
            x = x + s * dxv
            if np.max(np.abs(dxv)) < tol * max(1.0, float(np.max(np.abs(x)))) and s == 1.0:
                break
        else:
            raise RuntimeError(f"full-cell Newton did not converge at V = {v_term}")
        v = self.volts(x, v_term)
        i, _ = self._currents(v)
        self.last = dict(x=x, v=v, i=i, v_term=v_term)
        return v, float(np.sum(i)), x

    # ------------------------------------------------------------------ results
    def current(self, v_term, x0=None):
        """Terminal current, A, at ``v_term`` (V)."""
        return self.solve(v_term, x0)[1]

    def residual(self, v_term=None):
        """Kirchhoff residual at every unknown node (A) for the last solve: junction currents against links."""
        L = self.last
        v, i = L["v"], L["i"]
        net = np.zeros(self.g.n)
        np.add.at(net, self.top, i); np.add.at(net, self.bot, -i)
        for a, b, r, _ in self.g.links:
            if r > 0:
                f = (v[a] - v[b]) / r
                net[a] -= f; net[b] += f
        # merged (zero-resistance) groups: sum over each group's unknown
        out = np.zeros(self.m)
        for a in range(self.g.n):
            if self.idx[a] >= 0:
                out[self.idx[a]] += net[a]
        return out

    def losses(self):
        """Power (W) of the last solve: terminal, junction (cells), edge, link families, closure."""
        L = self.last
        v, i = L["v"], L["i"]
        p_el = i * (v[self.top] - v[self.bot])
        fam = {}
        for a, b, r, parts in self.g.links:
            if r <= 0:
                continue
            cur = (v[a] - v[b]) / r
            for f, rp in parts:
                fam[f] = fam.get(f, 0.0) + cur * cur * rp
        p_cells = float(np.sum(p_el[~self.is_edge])); p_edge = float(np.sum(p_el[self.is_edge]))
        p_term = L["v_term"] * float(np.sum(i))
        total_links = sum(fam.values())
        return dict(terminal=p_term, cells=p_cells, edge=p_edge, links=fam, links_total=total_links,
                    closure=p_term - (p_cells + p_edge - total_links))

    def map(self, name="voltage"):
        """Junction-node voltage, V, of the last solve on the lattice (shape ny × nx; NaN outside the outline). ``name`` is not used."""
        v = self.last["v"]
        F = self.g.cell_node
        out = np.full(F.shape, np.nan)
        out[F >= 0] = v[F[F >= 0]]
        return out

    def light_iv(self, p_in=0.1, v_hi=1.5):
        """Light I–V figures of the whole cell: dict with Isc (A), Voc and Vmp (V), Pmax (W), FF and Eff (%). ``p_in`` is
        the incident power, W/cm² (0.1 at one sun); the area is that of the cell elements (edge elements excluded). Raises
        ``RuntimeError`` if no Voc is found below ``v_hi``."""
        from scipy.optimize import brentq, minimize_scalar
        area = float(np.sum(self.size[~self.is_edge]))
        isc = self.current(0.0)
        hi = 0.5
        while self.current(hi) > 0:
            hi += 0.05
            if hi > v_hi:
                raise RuntimeError("no Voc")
        voc = brentq(self.current, 0.0, hi, xtol=1e-12)
        r = minimize_scalar(lambda v: -v * self.current(v), bounds=(0.5 * voc, voc), method="bounded", options={"xatol": 1e-9})
        vmp = float(r.x)
        pmax = vmp * self.current(vmp)
        return {"Isc": isc, "Voc": voc, "Vmp": vmp, "Pmax": pmax, "FF": pmax / (voc * isc), "Eff": 100 * pmax / (p_in * area)}


# ====================================================================== generators
def from_fullcell(fc):
    """The pattern of :class:`picaflor.network.FullCell` (fingers along x on nf rows × nx columns, busbars on column
    boundaries, pads, rear grid excluded) as a case. Returns (case, table); the case reproduces ``FullCell``."""
    nf, nx = fc.n_fingers, fc.nx
    case = FullCellCase(Outline(fc.lx, fc.ly), nx, nf, name="gate19",
                        maps=Maps(fc.illumination if fc.illumination is not None else 1.0,
                                  fc.shading if fc.shading is not None else 0.0))
    for j in range(nf):
        y = (j + 0.5) * fc.pitch
        case.lines.append(Line("finger", 0.0, y, fc.lx, y, r_lin=fc.r_finger, contact="table", shade_width=0.0))
    for xb in fc.busbars_x:
        case.lines.append(Line("busbar", xb, 0.0, xb, fc.ly, r_lin=fc.r_busbar, contact="none", on_boundary=True,
                               feed={"both ends": "both", "start": "start", "end": "end", "all": "all"}[fc.pads],
                               shade_width=0.0))
    if fc.j0_edge:
        case.edge = EdgeLaw("diode", fc.j0_edge, fc.n_edge, "all" if fc.edges == "all" else fc.edges)
    elif fc.edges == "none":
        case.edge = EdgeLaw("none")
    rg = fc.rear_grid
    if rg is not None:
        feed = {"both ends": "both", "start": "start", "end": "end", "all": "all"}[rg.pads]
        for j in range(nf):
            y = (j + 0.5) * fc.pitch
            case.lines.append(Line("rear finger", 0.0, y, fc.lx, y, r_lin=rg.r_finger, contact="table", grid="rear", shade_width=0.0))
        for xb in rg.busbars_x:
            case.lines.append(Line("rear busbar", xb, 0.0, xb, fc.ly, r_lin=rg.r_busbar, contact="none", on_boundary=True,
                                   grid="rear", feed=feed, shade_width=0.0))
    case.temperature = fc.temperature
    return case, fc.table


# ====================================================================== design units (uniform-current reference units)
def _const(j0=0.01):
    from .network import UnitCellTable
    return UnitCellTable.constant(j0)


def finger_unit(r_sheet, l, f, length, rho_c, rho_m, c, t, m=8, nx=40):
    """One finger and the TCO between it and its neighbours (pitch l, finger width f, free length ``length`` fed at its
    far end), symmetry planes at mid-gap. Series terms of P1, P2, P4, P7: sheet, contact, finger."""
    a2 = (l - f) / 2.0
    ye = np.concatenate([np.linspace(0, a2, m + 1), a2 + f * np.array([1.0]), a2 + f + np.linspace(0, a2, m + 1)[1:]])
    case = FullCellCase(Outline(length, ye[-1]), nx, len(ye) - 1, y_edges=list(ye), name="finger unit")
    case.sheets.append(Sheet(0, 0, length, ye[-1], r_sheet, directions="y"))
    ill = np.full((len(ye) - 1, nx), l / (l - f))         # only the opening generates; J_open = J_pitch·l/a
    ill[m, :] = 0.0
    case.maps = Maps(ill)
    yf = a2 + f / 2
    case.lines.append(Line("finger", 0, yf, length, yf, w0=f, height=t, rho=rho_m, c=c, contact="tlm", rho_c=rho_c,
                           feed="end", shade_width=0.0))
    return case


def bus_unit(r_lin, strip, length, n=40):
    """A line of length ``length`` fed at one end that collects the current of a strip of width ``strip``."""
    case = FullCellCase(Outline(strip, length), 1, n, name="bus unit")
    case.lines.append(Line("busbar", strip / 2, 0.0, strip / 2, length, r_lin=r_lin, contact="table", feed="start",
                           shade_width=0.0))
    return case


def edge_strip(r_sheet, a, fc, rho_c, edges=1, n=40):
    """P5: a TCO strip of width a contacted along one (or two) edges by pads of width fc. Returns the case; the strip
    is generated uniformly (the pads are dark)."""
    nxx = n + (2 if edges == 2 else 1)
    xe = [0.0, fc] + list(fc + np.linspace(0, a, n + 1)[1:]) + ([fc + a + fc] if edges == 2 else [])
    case = FullCellCase(Outline(xe[-1], a / n), len(xe) - 1, 1, x_edges=xe, y_edges=[0.0, a / n], name="edge strip")
    ill = np.ones((1, len(xe) - 1)); ill[0, 0] = 0.0
    if edges == 2:
        ill[0, -1] = 0.0
    case.maps = Maps(ill)
    case.sheets.append(Sheet(fc, 0, fc + a, a / n, r_sheet))
    case.lines.append(Line("pad", fc / 2, 0, fc / 2, a / n, w0=fc, r_lin=0.0, contact="tlm", rho_c=rho_c, one_sided=True, feed="start", shade_width=0.0))
    if edges == 2:
        xr = fc + a + fc / 2
        case.lines.append(Line("pad", xr, 0, xr, a / n, w0=fc, r_lin=0.0, contact="tlm", rho_c=rho_c, one_sided=True, feed="start", shade_width=0.0))
    return case


def opening_rect(r_sheet, a, b, n=32, ny=None):
    """A rectangular opening a × b collected on all four edges (E3): sheet only. ``ny`` fixes the rows (default
    round(n·b/a)); give it as a multiple of the coarse level's rows so that every mesh level has the same cell shape."""
    case = FullCellCase(Outline(a, b), n, ny if ny is not None else max(1, int(round(n * b / a))), name="opening")
    case.sheets.append(Sheet(0, 0, a, b, r_sheet, feed=["left", "right", "bottom", "top"]))
    return case


def ibc_case(lx, ly, n_pairs, nx, r_finger_p, r_finger_n, r_bus_p, r_bus_n, edge=None):
    """Interdigitated back contact: p fingers on even rows, n fingers on odd rows (along x), the p busbar along y on the
    left edge and the n busbar on the right edge. A patch joins the neighbouring p and n lines (the unit-cell table
    holds the lateral transport between them)."""
    case = FullCellCase(Outline(lx, ly), nx, 2 * n_pairs, ibc=True, name="ibc")
    dy = ly / (2 * n_pairs)
    for k in range(n_pairs):
        yp, yn = (2 * k + 0.5) * dy, (2 * k + 1.5) * dy
        case.lines.append(Line("finger p", 0, yp, lx, yp, r_lin=r_finger_p, contact="none", grid="rear_p", shade_width=0.0))
        case.lines.append(Line("finger n", 0, yn, lx, yn, r_lin=r_finger_n, contact="none", grid="rear_n", shade_width=0.0))
    case.lines.append(Line("busbar p", 0.0, 0.0, 0.0, ly, r_lin=r_bus_p, contact="none", grid="rear_p", on_boundary=True, feed="start", shade_width=0.0))
    case.lines.append(Line("busbar n", lx, 0.0, lx, ly, r_lin=r_bus_n, contact="none", grid="rear_n", on_boundary=True, feed="start", shade_width=0.0))
    if edge is not None:
        case.edge = edge
    return case

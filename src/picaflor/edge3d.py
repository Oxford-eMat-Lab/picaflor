"""The edge of a 3D cell (opt-in; nothing else in picaflor imports this module).

:mod:`picaflor.edge` solves a 2D cross-section of a 2D device. This module does the same for a device whose surfaces depend on
x and on y (the 5 x 5 tables of a 3D :class:`picaflor.device.PC3DDevice`: rear point contacts, interdigitated back contacts
with a finite length of the fingers): a strip of ``n_periods`` periods of the unit cell in x, with the recombining wall at
x = 0 or a mirror there, one period L of the unit cell in y with mirror planes at y = 0 and y = L (the symmetry of the unit
cell is kept in y, the wall breaks it in x only), and the wafer thickness in z.

The equations are those of :mod:`picaflor.edge`: Γ and Ψ at the centres of a graded finite-volume mesh, one node per cell
face on the front, the rear and the wall, the conductive-boundary surface laws (J01, J02, Gsh, sheet resistance in x and in
y, contact resistance) and the bulk recombination. Newton's method with a sparse Jacobian. The edge current is
(I(wall) − I(mirror)) / L in A per cm of edge (:func:`edge_current`); :func:`edge_table` gives it as a table of voltage
and illumination.

The strip takes the device's :class:`picaflor.physics.Physics`, with the same code as the 2D cell and as picaflor's own solvers
(:mod:`picaflor.simodels`, :mod:`picaflor.skins`, :mod:`picaflor.contacts`): radiative recombination, the intrinsic (Auger) model,
Klaassen mobility at every cell face, Schenk band-gap narrowing and the n_i model in the cells and at the surface and wall
nodes, bulk SRH levels, the boron-oxygen defect and lifetime tables, the skin laws (``skin_nieff``, the J01 factor table,
surface SRH with a fixed charge) and the contact laws (MIS, MS, vertical resistance under the contacts). With ``Physics()``
it uses PC3D's own formulas. The edge table of a 3D unit cell therefore describes the same device as its unit cell.

The strip also takes what the 2D cell takes next to the wall and inside the unit cell:

- the damage strip of the wall (``Wall.damage_width``, ``damage_tau``): the cells closer to the wall than its width, over
  the whole length and thickness, have the damage lifetime;
- the edge zone (:class:`picaflor.edge.EdgeZone`, as ``EdgeDevice3D.zone`` or the ``zone`` argument of :func:`edge_table`):
  its columns lie between the wall and the first period and are uniform along the edge; the mirror strip has no zone and
  is scaled to the area of the strip with the zone;
- surface layouts (:class:`picaflor.layout.SurfaceLayout` with rectangles and circles, :class:`LayoutRegions3D`): every
  surface node takes the average of the surface properties over 16 x 16 sample points of its rectangle, each sample with
  the feature that the layout's own lookup gives it. The mesh has points at the edges of rectangles, so rectangles are
  exact; the area of a circle is right to 0.1 % at mesh level 0;
- the point, line and plane defects of the device (:class:`picaflor.edge.EdgeDefects`), as picaflor's own solver realises
  them at the device's resolution: on the nodes of the solver's grid, each node standing for a box of one node spacing.

For an edge along x (``edge_along="x"``) the unit cell is transposed with its layouts and defects; the wall, its damage
strip and the zone belong to the edge.

Refused, each with a message that names it: the options that the 2D cell also refuses (``tls_*``, an MS minority path,
``skin_rv_*``, ``metal_*``; limitation L40 of the manual's Limits page).
Known limit (limitation L41): very small rear contacts are not solved at the default meshes; the Newton iteration fails at
V = 0 under light (the carrier densities would go below the floor) and the solve ends with ``RuntimeError`` after a long
continuation in the illumination. Measured on a PERC cell with rear points in the edge columns of the first row, as the
width of the columns x the length of the row in % of W x % of L: 2 x 2, 2.5 x 2, 3 x 2, 4 x 2 and 2 x 2.5 give no result
at 0 V under one sun; 6 x 2, 2 x 3 and larger solve. The same error ends a solve far above the open-circuit voltage.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from . import edge as _e
from .edge import Q, Wall, _graded, richardson


# ====================================================================== surface regions in x and y
@dataclass
class SurfaceRegions3D:
    """The regions of one surface for one period of the unit cell, in solver units: ``x_edges`` (cm, 0 to W) bound the
    columns, ``y_edges`` (cm, 0 to L) the rows; every table has shape (rows, columns). Units as in
    :class:`picaflor.edge.SurfaceRegions` (``contact`` mΩ·cm², ``sheet`` Ω/sq, ``j01``/``j02`` A/cm², ``gsh`` S/cm²)."""
    x_edges: np.ndarray
    y_edges: np.ndarray
    contact: np.ndarray
    sheet: np.ndarray
    j01: np.ndarray
    j02: np.ndarray
    gsh: np.ndarray

    def __post_init__(self):
        self.x_edges = np.asarray(self.x_edges, float)
        self.y_edges = np.asarray(self.y_edges, float)
        shape = (len(self.y_edges) - 1, len(self.x_edges) - 1)
        for n in ("contact", "sheet", "j01", "j02", "gsh"):
            a = np.asarray(getattr(self, n), float)
            if a.shape != shape:
                raise ValueError(f"{n}: shape {a.shape}, expected (rows, columns) = {shape}")
            setattr(self, n, a)

    @classmethod
    def uniform(cls, width, length, j01=0.0, j02=0.0, gsh=0.0, contact=0.0, sheet=0.0):
        one = lambda v: np.full((1, 1), float(v))
        return cls([0.0, width], [0.0, length], one(contact), one(sheet), one(j01), one(j02), one(gsh))

    @classmethod
    def from_surface_spec(cls, spec, width_cm, length_cm):
        """The 5 x 5 tables of a :class:`picaflor.device.SurfaceSpec` (call on ``dev.fitted()``: the "fit mm" entries then
        carry their widths). Regions of zero width are dropped."""
        def edges(values, units, dim_cm):
            w = []
            for v, u in zip(values, units):
                if u == "%":
                    w.append(v * dim_cm / 100.0)
                elif u in ("mm", "fit mm"):
                    w.append(v * 0.1)
                else:
                    raise ValueError("unknown unit %r" % (u,))
            e = np.concatenate([[0.0], np.cumsum(w)])
            return e * (dim_cm / e[-1]) if abs(e[-1] - dim_cm) > 1e-9 * dim_cm else e
        ex = edges(spec.col_widths, spec.col_units, width_cm)
        ey = edges(spec.row_lengths, spec.row_units, length_cm)
        tabs = dict(contact=np.asarray(spec.contact, float), sheet=np.asarray(spec.sheet_rho, float),
                    j01=np.asarray(spec.jo1, float) * 1e-15, j02=np.asarray(spec.jo2, float) * 1e-9,
                    gsh=np.asarray(spec.gsh, float) * 1e-3)
        return cls._compress(ex, ey, tabs)

    def transposed(self):
        """The same regions with x and y exchanged (the tables transposed)."""
        return SurfaceRegions3D(self.y_edges.copy(), self.x_edges.copy(), self.contact.T.copy(), self.sheet.T.copy(),
                                self.j01.T.copy(), self.j02.T.copy(), self.gsh.T.copy())

    @classmethod
    def _compress(cls, ex, ey, tabs):
        keep_x = [i for i in range(len(ex) - 1) if ex[i + 1] - ex[i] > 1e-12]
        keep_y = [j for j in range(len(ey) - 1) if ey[j + 1] - ey[j] > 1e-12]
        t = {k: v[np.ix_(keep_y, keep_x)] for k, v in tabs.items()}
        ex = np.concatenate([[0.0], ex[np.array(keep_x) + 1]])
        ey = np.concatenate([[0.0], ey[np.array(keep_y) + 1]])
        return cls(ex, ey, **t)


#: sample points per side of a surface node for a layout (the midpoints of an S x S sub-grid of the node's rectangle)
LAYOUT_SAMPLES = 16


@dataclass
class LayoutRegions3D:
    """One surface of the unit cell given as a :class:`picaflor.layout.SurfaceLayout` (features in mm; later features override
    earlier ones), with the unit cell's ``width`` W and ``length`` L in cm. The strip reads the five electrical columns
    (contact, sheet resistance, J01, J02, Gsh), as :meth:`picaflor.edge.SurfaceRegions.from_layout` does in 2D."""
    layout: object
    width: float
    length: float

    def transposed(self):
        """The surface with x and y exchanged."""
        from . import layout as _lay
        feats = []
        for f in self.layout.features:
            if isinstance(f, _lay.Circle):
                feats.append(_lay.Circle(f.cy, f.cx, f.r, f.props, f.name))
            else:
                feats.append(_lay.Rect(f.y0, f.y1, f.x0, f.x1, f.props, f.name))
        return LayoutRegions3D(_lay.SurfaceLayout(self.layout.background, feats), self.length, self.width)

    def _breaks(self, axis):
        """Mesh breakpoints (cm) along ``axis`` inside one period, the two ends included: the edges of rectangles and the
        ends and the centre of circles."""
        from . import layout as _lay
        dim = self.width if axis == "x" else self.length
        pts = [0.0, dim]
        for f in self.layout.features:
            if isinstance(f, _lay.Circle):
                c = f.cx if axis == "x" else f.cy
                vals = (c - f.r, c, c + f.r)
            else:
                vals = (f.x0, f.x1) if axis == "x" else (f.y0, f.y1)
            pts.extend(0.1 * v for v in vals if math.isfinite(v) and 1e-12 < 0.1 * v < dim - 1e-12)
        return np.array(sorted(set(np.round(pts, 15))))

    @property
    def y_edges(self):
        return self._breaks("y")

    def circle_spans(self, axis="y"):
        """The extents (cm) of the circles along ``axis``, clipped to the period."""
        from . import layout as _lay
        dim = self.width if axis == "x" else self.length
        out = []
        for f in self.layout.features:
            if isinstance(f, _lay.Circle):
                c = f.cx if axis == "x" else f.cy
                out.append((max(0.0, 0.1 * (c - f.r)), min(dim, 0.1 * (c + f.r))))
        return out

    def strip_x_edges(self, n_periods, flip):
        """x breakpoints (cm) over ``n_periods`` periods that tile with mirror symmetry (``flip`` starts reflected)."""
        w, b = self.width, self._breaks("x")
        edges = [0.0]
        for m in range(n_periods):
            reflected = (m % 2 == 1) != flip
            loc = (w - b[::-1]) if reflected else b
            edges.extend(m * w + loc[1:])
        return np.array(edges)

    def node_tables(self, xl, xr, yl, yr, n_periods, flip, p_type, x0=0.0, samples=None):
        """Area averages over the node rectangles [xl_i, xr_i] x [yl_j, yr_j] (cm, strip coordinates; the periods start at
        ``x0``) of J01, J02, Gsh (solver units), the signed sheet conductance and the contact conductances of the electron and
        the hole side: dict of arrays (nx, ny). Nodes left of ``x0`` get zeros. Each of S x S sample points per node takes
        the feature that the layout's own lookup gives it at its position in the period (reflected in every second one)."""
        S = LAYOUT_SAMPLES if samples is None else samples
        lay, w = self.layout, self.width
        t = (np.arange(S) + 0.5) / S
        xs = xl[:, None] + (xr - xl)[:, None] * t[None, :] - x0              # (nx, S), from the start of the periods
        ys = yl[:, None] + (yr - yl)[:, None] * t[None, :]                   # (ny, S)
        inside = (0.5 * (xl + xr) > x0)
        m = np.clip(np.floor(xs / w).astype(int), 0, n_periods - 1)
        loc = xs - m * w
        reflected = (m % 2 == 1) != flip
        loc = np.where(reflected, w - loc, loc)
        fid = lay._feature_index(10.0 * loc[:, :, None, None], 10.0 * ys[None, None, :, :])       # (nx, S, ny, S)
        rho, con = lay._table("sheet_rho"), lay._table("contact")
        sig = np.where(rho != 0, 1.0 / np.where(rho != 0, rho, 1.0), 0.0)
        gc = np.where(con > 0, 1000.0 / np.where(con > 0, con, 1.0), 0.0)
        to_e = (rho < 0) if p_type else (rho <= 0)
        per_feature = dict(j01=lay._table("jo1") * 1e-15, j02=lay._table("jo2") * 1e-9, gsh=lay._table("gsh") * 1e-3, sigma=sig,
                           gc_n=np.where(to_e, gc, 0.0), gc_p=np.where(~to_e, gc, 0.0))
        return {k: np.where(inside[:, None], v[fid].mean(axis=(1, 3)), 0.0) for k, v in per_feature.items()}


@dataclass
class EdgeDevice3D:
    """Everything the 3D strip needs, in solver units (cm, s, V, cm⁻³); ``width`` W and ``length`` L are the periods of
    the unit cell in x and y."""
    width: float
    length: float
    height: float
    vt: float
    ni: float
    n0: float
    p0: float
    dn: float
    dp: float
    tau_n: float
    tau_p: float
    ca: float
    p_type: bool
    front: SurfaceRegions3D
    rear: SurfaceRegions3D
    gen: float = 0.0                 #: uniform photogeneration at 1 sun, cm⁻³ s⁻¹
    gen_fn: Optional[object] = None  #: or a callable (x, y, z) -> G at 1 sun (arrays)
    physics: Optional[object] = None  #: :class:`picaflor.physics.Physics` (None: PC3D's own formulas)
    rho_c: Optional[object] = None   #: (front, rear) contact resistivity, Ω cm², for the contact laws
    bulk: Optional[object] = None    #: :class:`picaflor.simodels.BulkPhysics` (None: PC3D's bulk formulas)
    zone: Optional[object] = None    #: :class:`picaflor.edge.EdgeZone` between the wall and the first period (None: no zone)
    defects: Optional[object] = None  #: :class:`picaflor.edge.EdgeDefects`: the bulk defects on the solver's node grid (None: none)

    def with_physics(self, physics, doping=None, rho_c=None):
        """Copy that uses the models of ``physics`` (as :meth:`picaflor.edge.EdgeDevice.with_physics`): the bulk models
        (n_0, p_0, n_i become their equilibrium), the skin laws and the contact laws. ``doping`` (cm⁻³, signed as
        ``PC3DDevice.doping``) defaults to p_0 − n_0. ``Physics()`` (or None) gives the PC3D formulas."""
        return _e._with_physics(self, physics, doping, rho_c)

    @classmethod
    def from_pc3d(cls, dev, gen=0.0, gen_fn=None):
        """Take the bulk, the two surfaces (5 x 5 tables) and the :class:`picaflor.physics.Physics` of a
        :class:`picaflor.device.PC3DDevice`."""
        d = dev.fitted()
        from .physics import Physics
        eq = d.eq
        fr, rr = (LayoutRegions3D(lay, d.width, d.length) if lay is not None
                  else SurfaceRegions3D.from_surface_spec(spec, d.width, d.length)
                  for spec, lay in ((d.front, d.front_layout), (d.rear, d.rear_layout)))
        dfc = _e.EdgeDefects.from_device(d) if any(d.defects_enabled) else None
        if dfc is not None and dfc.yn is None:          # a device that picaflor solves in 2D: its defects are uniform along y
            dfc = _e.EdgeDefects(dfc.xn, np.array([0.0, d.length]), dfc.zn,
                                 [(np.repeat(c[:, None, :], 2, axis=1), n) for c, n in dfc.items])
        base = cls(d.width, d.length, d.height, d.vt, d.ni, eq.n0, eq.p0, d.dn, d.dp, d.tau_n, d.tau_p, d.ca, d.p_type,
                   fr, rr, gen, gen_fn, defects=dfc)
        if d.physics == Physics():
            return base
        from .simulate import _contact_rho
        _e._refuse_unsupported(d.physics, "L40")
        rho = _contact_rho(d) if d.physics.has_contact_laws else None
        return base.with_physics(d.physics, doping=d.doping, rho_c=rho)

    def transposed(self):
        """The unit cell with x and y exchanged: width and length, the column and row tables of both surfaces, and the
        arguments of ``gen_fn``; the physics is kept (no model has a direction in x or y). The strip of the transposed cell runs along the original y, so its wall is the edge that
        runs along the original x."""
        fn = None
        if self.gen_fn is not None:
            f0 = self.gen_fn
            fn = lambda x, y, z: f0(y, x, z)
        return dataclasses.replace(self, width=self.length, length=self.width, front=self.front.transposed(),
                                   rear=self.rear.transposed(), gen_fn=fn,
                                   defects=None if self.defects is None else self.defects.transposed())


# ====================================================================== mesh helpers
def _tile3(reg: SurfaceRegions3D, n_periods, flip):
    """Columns over the strip: the periods tile with mirror symmetry in x (every second one reflected; ``flip`` starts with
    the reflected one). Returns (x edges, tables of shape (rows, columns of the strip))."""
    w = reg.x_edges[-1]
    edges = [0.0]
    cols = {k: [] for k in ("contact", "sheet", "j01", "j02", "gsh")}
    nc = len(reg.x_edges) - 1
    for m in range(n_periods):
        reflected = (m % 2 == 1) != flip
        idx = range(nc - 1, -1, -1) if reflected else range(nc)
        for r in idx:
            hi = (w - reg.x_edges[r]) if reflected else reg.x_edges[r + 1]
            edges.append(m * w + hi)
            for k in cols:
                cols[k].append(getattr(reg, k)[:, r])
    return np.array(edges), {k: np.stack(v, axis=1) for k, v in cols.items()}


def _cell_average(ex, ey, tab, xl, xr, yl, yr):
    """Area average of a piecewise-constant table over the rectangles [xl_i, xr_i] x [yl_j, yr_j]: shape (nx, ny)."""
    def weights(edges, lo, hi):
        w = np.zeros((len(lo), len(edges) - 1))
        for i, (a, b) in enumerate(zip(lo, hi)):
            floor = _e._overlap_floor(a, b)        # a region counts only if it covers more than 1e-9 of the cell
            for r in range(len(edges) - 1):
                seg = min(b, edges[r + 1]) - max(a, edges[r])
                if seg > floor:
                    w[i, r] = seg / (b - a)
        return w
    wx, wy = weights(ex, xl, xr), weights(ey, yl, yr)
    return wx @ tab.T @ wy.T


# ====================================================================== the 3D strip
def _point_rows(reg):
    """The rows (y_lo, y_hi) of a table surface that hold a contact which does not run through every row of its column: the
    rows of point contacts, where the current crowds in y as well as in x (a finger along y is not one)."""
    c = np.asarray(reg.contact) > 0
    point = c & ~c.all(axis=0)[None, :]
    return [(reg.y_edges[r], reg.y_edges[r + 1]) for r in range(c.shape[0]) if point[r].any()]


class EdgeCell3D:
    """A strip of ``n_periods`` periods of the 3D unit cell with the wall at x = 0 and a mirror at x = n_periods·W; one
    period L in y with mirrors at both ends. ``level`` doubles the cells per segment in x, y and z with the same mapping
    (levels h, h/2 can be compared). ``dx_target`` and ``dy_target`` (cm) set the cells of a region at level 0; the y cells
    are uniform per region unless ``beta_y`` > 0 (the grading of x) and at least ``ny_min`` per region (``beta_y = 1.2`` and
    ``ny_min = 3`` with ``dy_target = dx_target`` give the 2D strip's x mesh along y). ``ny_contact`` is the least number
    of y cells of a row of a table surface that holds a point contact (a contact that does not run through every row of
    its column); 1 leaves the rows as they are, the edge table takes 3."""

    def __init__(self, dev: EdgeDevice3D, wall: Wall, n_periods: int = 1, level: int = 0, dx_target: Optional[float] = None,
                 dy_target: Optional[float] = None, nz: int = 24, beta_x: float = 1.2, beta_z: float = 1.6,
                 beta_y: float = 0.0, ny_min: int = 1, ny_contact: int = 1):
        wall.check()
        self.dev, self.wall, self.n_periods, self.level = dev, wall, n_periods, level
        self.length_x = n_periods * dev.width
        f = 2 ** level
        is_layout = lambda reg: isinstance(reg, LayoutRegions3D)
        fe, fv = (dev.front.strip_x_edges(n_periods, wall.flip), None) if is_layout(dev.front) else _tile3(dev.front, n_periods, wall.flip)
        re, rv = (dev.rear.strip_x_edges(n_periods, wall.flip), None) if is_layout(dev.rear) else _tile3(dev.rear, n_periods, wall.flip)
        # ---- the edge zone in front of the periods (its columns uniform along y) and the strip of damaged lifetime
        zf, zr, self.zone_t, w_z, dmw, dmt = _e._zone_and_damage(dev, wall)
        if w_z > 0.0:
            def _join(z, e, v, rows):
                zt = dict(contact=z.contact, sheet=z.sheet, j01=z.j01, j02=z.j02, gsh=z.gsh)
                if v is None:                  # a layout behind the zone: the zone's columns alone, nothing behind them
                    return (np.concatenate([z.x_edges, w_z + e[1:]]),
                            {k: np.concatenate([zt[k], np.zeros(len(e) - 1)])[None, :] for k in zt})
                return (np.concatenate([z.x_edges, w_z + e[1:]]),
                        {k: np.concatenate([np.tile(zt[k], (rows, 1)), v[k]], axis=1) for k in v})
            fe, fv = _join(zf, fe, fv, len(dev.front.y_edges) - 1)
            re, rv = _join(zr, re, rv, len(dev.rear.y_edges) - 1)
            self.length_x = w_z + n_periods * dev.width
        self.w_z = w_z
        # ---- x mesh: breakpoints at the region edges of both surfaces, graded like the 2D strip
        brk = set(np.round(np.concatenate([fe, re, [0.0, self.length_x]]), 15))
        if dmw > 0:
            brk.add(round(dmw, 15))
        dfc = dev.defects
        if dfc is not None:                             # the ends of each bulk defect's node boxes, in every period
            if dfc.yn is None:
                raise ValueError("the defects of a 2D device are given to a 3D strip: build the 3D device with "
                                 "EdgeDevice3D.from_pc3d, which takes the defects on the 3D node grid")
            brk.update(np.round(dfc.strip_breaks(n_periods, wall.flip, w_z), 15))
        brk = np.array(sorted(b for b in brk if b <= self.length_x + 1e-15))
        dxt = dx_target if dx_target else dev.width / 12.0
        xs = [brk[0]]
        for a, b in zip(brk[:-1], brk[1:]):
            xs.extend(_graded(a, b, max(3, int(math.ceil((b - a) / dxt))) * f, beta_x)[1:])
        self.xf = np.array(xs)
        # ---- y mesh: uniform per segment, breakpoints at the row edges of both surfaces
        ysup = [] if dfc is None else dfc.support("y")
        bry = np.array(sorted(set(np.round(np.concatenate([dev.front.y_edges, dev.rear.y_edges] + [list(sp[:2]) for sp in ysup]), 15))))
        dyt = dy_target if dy_target else dev.length / 4.0
        ys = [bry[0]]
        spans = [sp for reg in (dev.front, dev.rear) if is_layout(reg) for sp in reg.circle_spans("y")]
        spans += [(lo, hi) for lo, hi, h in ysup if hi - lo <= 1.01 * h and hi - lo < dev.length * (1 - 1e-12)]   # one node box thick in y
        cspans = [sp for reg in (dev.front, dev.rear) if not is_layout(reg) for sp in _point_rows(reg)] if ny_contact > 1 else []
        for a, b in zip(bry[:-1], bry[1:]):
            n_min = max(ny_min, 3) if any(lo - 1e-12 <= a and b <= hi + 1e-12 for lo, hi in spans) else ny_min
            if any(lo - 1e-12 <= a and b <= hi + 1e-12 for lo, hi in cspans):
                n_min = max(n_min, ny_contact)
            ys.extend(_graded(a, b, max(n_min, int(math.ceil((b - a) / dyt - 1e-9))) * f, beta_y)[1:])
        self.yf = np.array(ys)
        self.zf = _graded(0.0, dev.height, nz * f, beta_z)
        self.nx, self.ny, self.nz = len(self.xf) - 1, len(self.yf) - 1, len(self.zf) - 1
        self.dx, self.dy, self.dz = np.diff(self.xf), np.diff(self.yf), np.diff(self.zf)
        self.xc, self.yc, self.zc = (0.5 * (a[1:] + a[:-1]) for a in (self.xf, self.yf, self.zf))
        nx, ny, nz_ = self.nx, self.ny, self.nz
        # ---- node numbering: cell (i, j, k) = (i·ny + j)·nz + k; surface nodes (i, j) = i·ny + j
        self.nb = nx * ny * nz_
        self.nxy = nx * ny
        self.n_nodes = self.nb + 2 * self.nxy + ny * nz_
        self.id_front = self.nb + np.arange(self.nxy)
        self.id_rear = self.nb + self.nxy + np.arange(self.nxy)
        self.id_wall = self.nb + 2 * self.nxy + np.arange(ny * nz_)
        # ---- surface properties per node (area averages over the node's rectangle)
        xl, xr, yl, yr = self.xf[:-1], self.xf[1:], self.yf[:-1], self.yf[1:]
        self.area_s = np.outer(self.dx, self.dy)                          # (nx, ny)
        self.surf = {}
        for name, (e, v, reg) in (("front", (fe, fv, dev.front)), ("rear", (re, rv, dev.rear))):
            if is_layout(reg):                 # the layout's periods, sampled; the zone's columns (if any) by the table code
                tab = reg.node_tables(xl, xr, yl, yr, n_periods, wall.flip, dev.p_type, x0=w_z)
                if v is not None:
                    ez = np.array([0.0, dev.length])
                    sig = np.where(v["sheet"] != 0, 1.0 / np.where(v["sheet"] != 0, v["sheet"], 1.0), 0.0)
                    gc = np.where(v["contact"] > 0, 1000.0 / np.where(v["contact"] > 0, v["contact"], 1.0), 0.0)
                    to_e = (v["sheet"] < 0) if dev.p_type else (v["sheet"] <= 0)
                    zone_cols = (e[:-1] < w_z - 1e-15)[None, :]
                    av = lambda t: _cell_average(e, ez, np.where(zone_cols, t, 0.0), xl, xr, yl, yr)
                    for k, t in (("j01", v["j01"]), ("j02", v["j02"]), ("gsh", v["gsh"]), ("sigma", sig),
                                 ("gc_n", np.where(to_e, gc, 0.0)), ("gc_p", np.where(~to_e, gc, 0.0))):
                        tab[k] = tab[k] + av(t)
                self.surf[name] = tab
                continue
            ey = reg.y_edges
            sheet = v["sheet"]
            sig = np.where(sheet != 0, 1.0 / np.where(sheet != 0, sheet, 1.0), 0.0)
            con = v["contact"]
            gc = np.where(con > 0, 1000.0 / np.where(con > 0, con, 1.0), 0.0)
            to_e = (sheet < 0) if dev.p_type else (sheet <= 0)
            av = lambda t: _cell_average(e, ey, t, xl, xr, yl, yr)
            self.surf[name] = dict(j01=av(v["j01"]), j02=av(v["j02"]), gsh=av(v["gsh"]), sigma=av(sig),
                                   gc_n=av(np.where(to_e, gc, 0.0)), gc_p=av(np.where(~to_e, gc, 0.0)))
        # ---- the models of the device's Physics (None everywhere for Physics(): PC3D's own formulas); node tables as
        # one value per surface node (i·ny + j), the form the shared model functions of picaflor.edge take
        self.sflat = {name: {k: self.surf[name][k].ravel() for k in ("j01", "j02", "gsh", "gc_p", "gc_n")}
                      for name in ("front", "rear")}
        # ---- lifetimes per cell (the damage strip: the cells whose centre is closer to the wall than its width, all y, z)
        dmg = np.repeat(_e._damage_mask(self.xc, dmw), ny * nz_) if dmw > 0 else None
        self.tau_n = np.full(self.nb, dev.tau_n)
        self.tau_p = np.full(self.nb, dev.tau_p)
        if dmg is not None:
            self.tau_n[dmg] = dmt
            self.tau_p[dmg] = dmt
        _e._setup_models(self, self.sflat, dmg, dmt)
        self.defect_coef = None if dfc is None else dfc.cell_coefficients(
            xl, xr, self.zf[:-1], self.zf[1:], n_periods, wall.flip, w_z, yl, yr)
        # ---- generation per cell
        X, Y, Z = np.meshgrid(self.xc, self.yc, self.zc, indexing="ij")
        if dev.gen_fn is not None:
            self.g1 = np.asarray(dev.gen_fn(X, Y, Z), float).ravel()
        else:
            self.g1 = np.full(self.nb, float(dev.gen))
        if self.zone_t is not None and np.any(self.zone_t != 1.0):          # shading of the zone's front columns
            self.g1 = self.g1 * np.repeat(_e._zone_shading(self.xc, zf, self.zone_t, w_z), ny * nz_)
        self.vol = (self.dx[:, None, None] * self.dy[None, :, None] * self.dz[None, None, :]).ravel()
        # ---- faces (a, b, distance, area, kind): flux from a to b
        I, Jj, K = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz_), indexing="ij")
        cid = lambda i, j, k: (i * ny + j) * nz_ + k
        fa, fb, fd, fA, fk = [], [], [], [], []

        def add(a, b, d, A, kind):
            fa.append(np.ravel(a)); fb.append(np.ravel(b)); fk.append(np.full(np.size(a), kind))
            fd.append(np.ravel(d) * np.ones(np.size(a))); fA.append(np.ravel(A) * np.ones(np.size(a)))
        i, j, k = I[:-1], Jj[:-1], K[:-1]
        add(cid(i, j, k), cid(i + 1, j, k), 0.5 * (self.dx[i] + self.dx[i + 1]), self.dy[j] * self.dz[k], 0)
        i, j, k = I[:, :-1], Jj[:, :-1], K[:, :-1]
        add(cid(i, j, k), cid(i, j + 1, k), 0.5 * (self.dy[j] + self.dy[j + 1]), self.dx[i] * self.dz[k], 0)
        i, j, k = I[:, :, :-1], Jj[:, :, :-1], K[:, :, :-1]
        add(cid(i, j, k), cid(i, j, k + 1), 0.5 * (self.dz[k] + self.dz[k + 1]), self.dx[i] * self.dy[j], 0)
        ii, jj = np.meshgrid(np.arange(nx), np.arange(ny), indexing="ij")
        add(self.id_front, cid(ii, jj, 0), 0.5 * self.dz[0], self.dx[ii] * self.dy[jj], 1)
        add(self.id_rear, cid(ii, jj, nz_ - 1), 0.5 * self.dz[-1], self.dx[ii] * self.dy[jj], 1)
        if wall.kind != "mirror":
            jw, kw = np.meshgrid(np.arange(ny), np.arange(nz_), indexing="ij")
            add(self.id_wall, cid(0, jw, kw), 0.5 * self.dx[0], self.dy[jw] * self.dz[kw], 1)
        self.fa, self.fb = np.concatenate(fa), np.concatenate(fb)
        self.fd, self.fA, self.fk = np.concatenate(fd), np.concatenate(fA), np.concatenate(fk)
        # ---- lateral faces of the two surfaces: x neighbours (i, i + 1) and y neighbours (j, j + 1) with their conductance
        for name in ("front", "rear"):
            s = self.surf[name]["sigma"]
            for tag, (a, b) in (("x", (s[:-1, :], s[1:, :])), ("y", (s[:, :-1], s[:, 1:]))):
                self.surf[name]["sig_p" + tag] = np.where((a > 0) & (b > 0), 0.5 * (a + b), 0.0)
                self.surf[name]["sig_n" + tag] = np.where((a < 0) & (b < 0), 0.5 * (a + b), 0.0)
        # conductance factors: width of the face over the distance between the nodes
        self.lat_x = (self.dy[None, :] / (0.5 * (self.dx[:-1] + self.dx[1:]))[:, None])      # (nx - 1, ny)
        self.lat_y = (self.dx[:, None] / (0.5 * (self.dy[:-1] + self.dy[1:]))[None, :])      # (nx, ny - 1)
        self.surf_id = np.arange(self.nxy).reshape(nx, ny)
        self.state = None

    # ------------------------------------------------------------------ physics pieces
    # With a Physics the rates are the shared functions of picaflor.edge (the models of picaflor.simodels, skins, contacts) and
    # their Γ derivatives difference quotients, as in the 2D cell; with Physics() PC3D's own formulas, analytic.
    #: reverse bias: below 0 V the unknown of every node is w = ln(n_min/n_min,0) (False: the behaviour before)
    reverse_bias = True
    _wfull = None                 #: w of every node during a reverse-bias solve (Gate TR6), else None

    def _bulk_r(self, g, deriv=True, w=None):
        """(R, dR/dΓ) per cell: the bulk rate and, on a device with bulk defects, their rate (``edge._defect_rate``).
        ``w``: the reverse-bias unknown of the cells (Gate TR6)."""
        r, dr = self._bulk_r0(g, deriv, w)
        if self.defect_coef is not None:
            rd, drd = _e._defect_rate(self, g, w)
            r, dr = r + rd, (dr + drd if deriv else None)
        return r, dr

    def _bulk_r0(self, g, deriv=True, w=None):
        d = self.dev
        if w is not None:                                 # Gate TR6, reverse bias
            return _e._bulk_r0_below(self, g, deriv, w)
        if self.bulk is not None:
            r = _e._bulk_rate(self, g)
            if not deriv:
                return r, None
            return r, np.where(g > 0, _e._dquot(d, lambda x: _e._bulk_rate(self, x), g), 0.0)
        p, n = d.p0 + g, d.n0 + g
        tn, tp = self.tau_n, self.tau_p
        num = p * n - d.ni ** 2
        den = (p + d.ni) * tn + (n + d.ni) * tp
        r = num / den + d.ca * (p * p * n + n * n * p - (d.p0 ** 2 * d.n0 + d.n0 ** 2 * d.p0))
        pos = g > 0                         # spec §4: bulk R only where Γ > 0
        if not deriv:
            return np.where(pos, r, 0.0), None
        dr = ((p + n) * den - num * (tn + tp)) / den ** 2 + d.ca * (4 * p * n + p * p + n * n)
        return np.where(pos, r, 0.0), np.where(pos, dr, 0.0)

    def _skin(self, name, g, w=None):
        d, s = self.dev, self.surf[name]
        if self.modern_skin:
            return _e._skin_rate_d(self, name, self.sflat[name], g, w)
        if w is None:
            p, n = d.p0 + g, d.n0 + g
            vloc = d.vt * np.log(p * n / d.ni ** 2)
        else:                                             # Gate TR6, reverse bias
            p, n, lp, ln = _e._rev_dens(d, g, w)
            vloc = d.vt * (lp + ln - 2 * math.log(d.ni))
        e1, e2 = np.exp(vloc / d.vt), np.exp(vloc / (2 * d.vt))
        j01, j02, gsh = s["j01"].ravel(), s["j02"].ravel(), s["gsh"].ravel()
        r = j01 / Q * (e1 - 1) + j02 / Q * (e2 - 1) + gsh * vloc / Q
        dr = (j01 / (Q * d.vt) * e1 + j02 / (2 * Q * d.vt) * e2 + gsh / Q) * d.vt * (p + n) / (p * n)
        return r, dr

    def _wall_r(self, g, wv=None):
        return _e._wall_r_pc3d(self, g, wv)

    def _phi(self, g, psi, w=None):
        return _e._phi_of(self.dev, g, psi, w)

    def _contacts(self, v):
        return (0.0, -v) if self.dev.p_type else (v, 0.0)

    # ------------------------------------------------------------------ residual and Jacobian
    def residual_jacobian(self, x, v, s):
        d = self.dev
        N = self.n_nodes
        g, psi = x[0::2], x[1::2]
        wf = self._wfull                                  # Gate TR6: w of every node in a reverse-bias solve
        F = np.zeros(2 * N)
        rows, cols, vals = [], [], []

        def add(r, c, val):
            rows.append(np.atleast_1d(r)); cols.append(np.atleast_1d(c)); vals.append(np.atleast_1d(val))

        def sub(idx):
            return None if wf is None else wf[idx]

        a, b, dd, A, kind = self.fa, self.fb, self.fd, self.fA, self.fk
        Ga, Gb, Pa, Pb = g[a], g[b], psi[a], psi[b]
        dG, dP = Gb - Ga, Pb - Pa
        if wf is None:
            pm, nm = d.p0 + 0.5 * (Ga + Gb), d.n0 + 0.5 * (Ga + Gb)
        else:                                             # the same means, the minority density from w
            P_, N_ = _e._rev_dens(d, g, wf)[:2]
            pm, nm = 0.5 * (P_[a] + P_[b]), 0.5 * (N_[a] + N_[b])
        if self.var_d:                                    # D(Γ) at the face (the mean of its two nodes), on the x, y and z faces
            gm = 0.5 * (Ga + Gb)
            Dn, Dp, dDn, dDp = _e._face_d(self, gm)
        else:
            Dn, Dp = d.dn, d.dp
        Fp = -Dp * (dG / dd + pm * dP / (d.vt * dd))
        Fn = Dn * (dG / dd - nm * dP / (d.vt * dd))
        dp_ = [-Dp * (-1 / dd + 0.5 * dP / (d.vt * dd)), Dp * pm / (d.vt * dd),
               -Dp * (1 / dd + 0.5 * dP / (d.vt * dd)), -Dp * pm / (d.vt * dd)]
        dn_ = [Dn * (-1 / dd - 0.5 * dP / (d.vt * dd)), Dn * nm / (d.vt * dd),
               Dn * (1 / dd - 0.5 * dP / (d.vt * dd)), -Dn * nm / (d.vt * dd)]
        if self.var_d:
            fp_g = dG / dd + pm * dP / (d.vt * dd)
            fn_g = dG / dd - nm * dP / (d.vt * dd)
            dp_[0] = dp_[0] - 0.5 * dDp * fp_g
            dp_[2] = dp_[2] - 0.5 * dDp * fp_g
            dn_[0] = dn_[0] + 0.5 * dDn * fn_g
            dn_[2] = dn_[2] + 0.5 * dDn * fn_g
        sgn_a_h = np.where(kind == 1, -1.0, 1.0)          # a is a surface or wall node: arrival = −Fp
        ca = [2 * a, 2 * a + 1, 2 * b, 2 * b + 1]
        for eq, flux, der, sa in ((0, Fp, dp_, sgn_a_h), (1, Fn, dn_, np.ones_like(Fn))):
            np.add.at(F, 2 * a + eq, sa * flux * A)
            np.add.at(F, 2 * b + eq, -flux * A)
            for j in range(4):
                add(2 * a + eq, ca[j], sa * der[j] * A)
                add(2 * b + eq, ca[j], -der[j] * A)

        # ---- bulk cells: ±(R − G)·V
        ids = np.arange(self.nb)
        r, dr = self._bulk_r(g[:self.nb], w=sub(slice(0, self.nb)))
        src = (r - s * self.g1) * self.vol
        np.add.at(F, 2 * ids, src)
        np.add.at(F, 2 * ids + 1, -src)
        add(2 * ids, 2 * ids, dr * self.vol)
        add(2 * ids + 1, 2 * ids, -dr * self.vol)

        # ---- surfaces: recombination, lateral sheet flow in x and y, contacts
        vp, vn = self._contacts(v)
        w_ = self.area_s.ravel()
        for name, idn in (("front", self.id_front), ("rear", self.id_rear)):
            sf = self.surf[name]
            gs, ps = g[idn], psi[idn]
            rs, drs = self._skin(name, gs, sub(idn))
            php, phn, dphp, dphn = self._phi(gs, ps, sub(idn))
            for eq, ph, dph, gc, vc, tag in ((0, php, dphp, sf["gc_p"].ravel(), vp, "p"), (1, phn, dphn, sf["gc_n"].ravel(), vn, "n")):
                sign_c = 1.0 if eq == 0 else -1.0
                row = 2 * idn + eq
                np.add.at(F, row, -rs * w_)
                add(row, 2 * idn, -drs * w_)
                side = 0 if name == "front" else 1
                if self.claws is not None and self.claws.active(side):      # the contact laws in place of g_c·(V − φ)
                    term = self.claws.term(side, eq, vc - ph, gc)[0]
                    gsl = self.claws.jacobian_slope(side, eq, vc - ph, gc)
                    np.add.at(F, row, sign_c * term * w_ / Q)
                    add(row, 2 * idn, -sign_c * gsl * dph * w_ / Q)
                    add(row, 2 * idn + 1, -sign_c * gsl * w_ / Q)
                else:
                    cc = sign_c * gc * (vc - ph) * w_ / Q
                    np.add.at(F, row, cc)
                    add(row, 2 * idn, -sign_c * gc * dph * w_ / Q)
                    add(row, 2 * idn + 1, -sign_c * gc * w_ / Q)
                phg = ph.reshape(self.nx, self.ny)
                dpg = dph.reshape(self.nx, self.ny)
                for axis, lat, sig in ((0, self.lat_x, sf["sig_" + tag + "x"]), (1, self.lat_y, sf["sig_" + tag + "y"])):
                    i0 = self.surf_id[:-1, :] if axis == 0 else self.surf_id[:, :-1]
                    i1 = self.surf_id[1:, :] if axis == 0 else self.surf_id[:, 1:]
                    base = self.nb if name == "front" else self.nb + self.nxy
                    i0, i1 = (base + i0).ravel(), (base + i1).ravel()
                    p0g = phg[:-1, :] if axis == 0 else phg[:, :-1]
                    p1g = phg[1:, :] if axis == 0 else phg[:, 1:]
                    d0 = (dpg[:-1, :] if axis == 0 else dpg[:, :-1]).ravel()
                    d1 = (dpg[1:, :] if axis == 0 else dpg[:, 1:]).ravel()
                    cf = (sig * lat / Q).ravel()
                    flow = cf * (p1g - p0g).ravel()
                    np.add.at(F, 2 * i0 + eq, flow)
                    np.add.at(F, 2 * i1 + eq, -flow)
                    add(2 * i0 + eq, 2 * i0, -cf * d0); add(2 * i0 + eq, 2 * i0 + 1, -cf)
                    add(2 * i0 + eq, 2 * i1, cf * d1); add(2 * i0 + eq, 2 * i1 + 1, cf)
                    add(2 * i1 + eq, 2 * i1, -cf * d1); add(2 * i1 + eq, 2 * i1 + 1, -cf)
                    add(2 * i1 + eq, 2 * i0, cf * d0); add(2 * i1 + eq, 2 * i0 + 1, cf)

        # ---- wall: arrival − R_w = 0 for both carriers
        idw = self.id_wall
        if self.wall.kind != "mirror":
            rw, drw = self._wall_r(g[idw], sub(idw))
            wa = np.outer(self.dy, self.dz).ravel()
            for eq in (0, 1):
                np.add.at(F, 2 * idw + eq, -rw * wa)
                add(2 * idw + eq, 2 * idw, -drw * wa)
        else:                                             # unused wall nodes: pin them
            F[2 * idw] = g[idw]; F[2 * idw + 1] = psi[idw]
            add(2 * idw, 2 * idw, np.ones(len(idw))); add(2 * idw + 1, 2 * idw + 1, np.ones(len(idw)))
        J = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(2 * N, 2 * N)).tocsc()
        return F, J

    # ------------------------------------------------------------------ initial state and Newton
    def _guess(self, v):
        d = self.dev
        vp, vn = self._contacts(v)
        e = math.exp((vp - vn) / d.vt) - 1.0
        h = (d.p0 + d.n0) / 2
        gam = (-h + math.sqrt(h * h + d.ni ** 2 * e)) if e > 0 else 0.0
        a = (d.p0 - d.n0) / (2 * d.ni) if d.p_type else (d.n0 - d.p0) / (2 * d.ni)
        ee = math.exp((vp - vn) / d.vt)
        psi = (vp - d.vt * math.log(a + math.sqrt(a * a + ee))) if d.p_type else (vn + d.vt * math.log(a + math.sqrt(a * a + ee)))
        psi0 = (-d.vt * math.log(a + math.sqrt(a * a + 1.0))) if d.p_type else (d.vt * math.log(a + math.sqrt(a * a + 1.0)))
        x = np.zeros(2 * self.n_nodes)
        x[0::2] = gam
        x[1::2] = psi - psi0
        return x

    def solve(self, v, s=1.0, x0=None, tol=1e-12, max_iter=80):
        """Newton at contact voltage v (V) and illumination s (suns); returns the state dict (``residual``: the largest
        absolute entry of the balance residual at the solution, in carriers/s). A solve that does not converge from the
        start state is repeated with the illumination raised in adaptive steps from the dark guess."""
        try:
            st = self._newton(v, s, x0, tol, max_iter)
        except RuntimeError:
            if s == 0.0:
                raise
            x, sc, ds = None, 0.0, 0.01 * s            # from the dark state, with the step doubled after a success
            while sc < s:
                try:
                    st = self._newton(v, min(sc + ds, s), x, tol, max_iter)
                except RuntimeError:
                    ds *= 0.5
                    if ds < 1e-6 * s:
                        raise
                    continue
                x, sc, ds = st["x"], st["s"], 2 * ds
        self._wfull = st.get("w")                         # Gate TR6: the residual of a reverse-bias state in its own laws
        try:
            F, _ = self.residual_jacobian(st["x"], v, s)
        finally:
            self._wfull = None
        st["residual"] = float(np.max(np.abs(F)))
        self._summarise(st)
        return st

    def _newton(self, v, s, x0, tol, max_iter):
        if v < 0.0 and self.reverse_bias:                 # Gate TR6: below 0 V the unknowns are w and Ψ
            return _e.reverse_solve(self, v, s, x0, tol, max_iter,
                                    lambda msg: _e._limit_error(msg.replace("edge", "edge3d (reverse bias)"), "L41",
                                                                RuntimeError),
                                    old_newton=self._newton_forward)
        return self._newton_forward(v, s, x0, tol, max_iter)

    def _newton_forward(self, v, s, x0, tol, max_iter):
        d = self.dev
        x = self._guess(v) if x0 is None else x0.copy()
        floor = -0.5 * min(d.n0, d.p0)
        res = np.inf
        for it in range(max_iter):
            F, J = self.residual_jacobian(x, v, s)
            dx = spsolve(J, -F)
            if not np.all(np.isfinite(dx)):
                raise _e._limit_error(f"edge3d Newton: singular step at V = {v}", "L41", RuntimeError)
            dg, dpsi = dx[0::2], dx[1::2]
            lam = min(1.0, 2 * d.vt / max(np.max(np.abs(dpsi)), 1e-300) if np.max(np.abs(dpsi)) > 2 * d.vt else 1.0)
            xn = x + lam * dx
            low = xn[0::2] < floor            # a node that the step would take below the floor goes a tenth of the way instead
            if np.any(low):
                xg = xn[0::2]
                xg[low] = floor + 0.1 * (x[0::2][low] - floor)
                xn[0::2] = xg
            x = xn
            ref = np.maximum(np.abs(x[0::2]), min(d.n0, d.p0) * 1e-3 + 1.0)
            res = max(np.max(np.abs(dpsi)), np.max(np.abs(dg) / ref) * d.vt)
            if res < tol and lam == 1.0 and not np.any(low):
                break
        else:
            raise _e._limit_error(f"edge3d Newton did not converge at V = {v}, s = {s} (update {res:.2e})", "L41", RuntimeError)
        return dict(x=x, v=v, s=s, update=res, iterations=it + 1)

    def _summarise(self, st):
        d = self.dev
        x, v, s = st["x"], st["v"], st["s"]
        g = x[0::2]
        wf = st.get("w")                                  # Gate TR6: the reverse-bias unknowns of the state

        def sub(idx):
            return None if wf is None else wf[idx]
        r, _ = self._bulk_r(g[:self.nb], deriv=False, w=sub(slice(0, self.nb)))
        gen_cell = s * self.g1 * self.vol
        rec_cell = r * self.vol
        w_ = self.area_s.ravel()
        rf, _ = self._skin("front", g[self.id_front], sub(self.id_front))
        rr, _ = self._skin("rear", g[self.id_rear], sub(self.id_rear))
        wall_rec = 0.0
        if self.wall.kind != "mirror":
            rw, _ = self._wall_r(g[self.id_wall], sub(self.id_wall))
            wall_rec = float(np.sum(rw * np.outer(self.dy, self.dz).ravel()))
        # terminal current of the strip, A (total over x in [0, n W] and y in [0, L])
        st["i_balance"] = Q * (gen_cell.sum() - rec_cell.sum() - np.sum(rf * w_) - np.sum(rr * w_) - wall_rec)
        vp, vn = self._contacts(v)
        i_p = i_n = 0.0
        for name, idn in (("front", self.id_front), ("rear", self.id_rear)):
            sf = self.surf[name]
            php, phn, _, _ = self._phi(g[idn], x[1::2][idn], sub(idn))
            side = 0 if name == "front" else 1
            if self.claws is not None and self.claws.active(side):
                i_p += -np.sum(self.claws.term(side, 0, vp - php, sf["gc_p"].ravel())[0] * w_)
                i_n += np.sum(self.claws.term(side, 1, vn - phn, sf["gc_n"].ravel())[0] * w_)
            else:
                i_p += -np.sum(sf["gc_p"].ravel() * (vp - php) * w_)
                i_n += np.sum(sf["gc_n"].ravel() * (vn - phn) * w_)
        st["i_contact_p"], st["i_contact_n"] = float(i_p), float(i_n)
        st["wall_recombination"] = Q * wall_rec
        st["area"] = self.length_x * d.length

    def current(self, v, s=1.0, x0=None):
        """Terminal current of the strip, A, positive = delivered."""
        return self.solve(v, s, x0)["i_balance"]

    def density(self, v, s=1.0, x0=None):
        """Terminal current density over the strip's area, A/cm²."""
        st = self.solve(v, s, x0)
        return st["i_balance"] / st["area"]

    def voc(self, s=1.0, v_hi=0.95, v_lo=0.0, xtol=1e-9):
        """Voltage at zero terminal current (Brent on I(V); every solve starts from the previous state, which is much
        cheaper than a fresh start on a 3D mesh)."""
        from scipy.optimize import brentq
        last = {}

        def f(v):
            try:
                st = self.solve(v, s, last.get("x"))
            except RuntimeError:
                st = self.solve(v, s)
            last["x"] = st["x"]
            return st["i_balance"]
        return brentq(f, v_lo, v_hi, xtol=xtol)


# ====================================================================== the edge current
def edge_current(dev: EdgeDevice3D, wall: Wall, v, s=1.0, n_periods=1, level=0, **mesh):
    """I_e(V, s) = (I(wall) − I(mirror)) / L, A per cm of edge, on one mesh level. With an edge zone (``dev.zone``) the
    mirror strip has no zone and is scaled to the area of the strip with the zone, as in :func:`picaflor.edge.edge_current`."""
    cw = EdgeCell3D(dev, wall, n_periods, level, **mesh)
    cm = EdgeCell3D(_e._no_zone(dev), Wall(kind="mirror", flip=wall.flip), n_periods, level, **mesh)
    return (cw.current(v, s) - cm.current(v, s) * _e._zone_factor(cw, n_periods)) / dev.length


# ====================================================================== the edge table
#: defaults of the 3D edge table: 4 periods, mesh level 0, 8 cells in z, voltage nodes 0.025 V apart, at least 3 y cells
#: in a row with a point contact
TABLE_PERIODS, TABLE_LEVEL, TABLE_NZ, TABLE_V_STEP = 4, 0, 8, 0.025
TABLE_NY_CONTACT = 3


def table_voltages(voltages, v_step=None):
    """The voltage nodes of a 3D edge table: ``voltages`` as given when ``v_step`` is 0, otherwise steps of ``v_step`` V
    (0.025 V when None) from the lowest to the highest of ``voltages``, both ends included (the last step shortened)."""
    v = np.asarray(voltages, float)
    if v_step == 0:
        return v
    h = TABLE_V_STEP if v_step is None else float(v_step)
    lo, hi = float(np.min(v)), float(np.max(v))
    n = max(1, int(math.ceil((hi - lo) / h - 1e-9)))
    nodes = lo + h * np.arange(n + 1)
    nodes[-1] = hi
    return np.round(nodes, 12)


def edge_table(dev: EdgeDevice3D, wall: Wall, voltages, suns=(0.0, 1.0), n_periods=None, level=None, edge_along="y",
               v_step=None, zone=None, **mesh):
    """:class:`picaflor.edge.EdgeTable` of a 3D unit cell: I_e(V, s) = (I(wall) − I(mirror)) / L in A per cm of edge, the wall
    cell and the mirror cell on the same mesh, each solved along the voltage nodes (:func:`table_voltages`) from the state
    of the previous node, for every illumination ``suns``. ``edge_along`` "y" is the strip of this module (the wall at
    x = 0, the edge along y); "x" is the strip of :meth:`EdgeDevice3D.transposed`. ``n_periods``, ``level`` and ``nz``
    default to 4, 0 and 8, and a row with a point contact has at least 3 cells in y (``ny_contact``). Against mesh level 1
    the default table of a cell with rear point contacts (6 % x 10 % of the unit cell) differs by up to 1.9 % up to 0.6 V
    and 3.5 % at 0.65 V, that of an IBC cell by up to 1.1 %; ``nz=12`` brings these to 1.4 %, 2.8 % and 0.6 % at 2.5 times
    the time."""
    from .edge import EdgeTable
    if edge_along not in ("x", "y"):
        raise ValueError("edge_along must be 'x' or 'y'")
    d = dev.transposed() if edge_along == "x" else dev
    if zone is not None:                       # the zone belongs to the edge: it is put on the cell that is solved
        d = dataclasses.replace(d, zone=zone)
    n_periods = TABLE_PERIODS if n_periods is None else n_periods
    level = TABLE_LEVEL if level is None else level
    mesh = dict(mesh)
    mesh.setdefault("nz", TABLE_NZ)
    mesh.setdefault("ny_contact", 1 if _e._LEGACY_OVERLAP[0] else TABLE_NY_CONTACT)   # 1: tables stored before 22 Nov 2026
    vs = table_voltages(voltages, v_step)
    cw = EdgeCell3D(d, wall, n_periods, level, **mesh)
    cm = EdgeCell3D(_e._no_zone(d), Wall(kind="mirror", flip=wall.flip), n_periods, level, **mesh)
    fac = _e._zone_factor(cw, n_periods)
    rows = []
    for s in suns:
        xw = xm = None
        row = []
        for v in vs:
            sw = cw.solve(v, s, xw); sm = cm.solve(v, s, xm)
            xw, xm = sw["x"], sm["x"]
            row.append((sw["i_balance"] - sm["i_balance"] * fac) / d.length)
        rows.append(row)
    return EdgeTable(vs, suns, np.array(rows))

"""The edge of a cell (opt-in; nothing else in picaflor imports this module).

A cut, sawn or laser-damaged edge breaks the mirror symmetry that PC3D's unit cell has on its side faces. This module
solves a 2D cross-section (x across the edge, z through the wafer) of a PC3D 2D device with a finite-volume code, once
with a recombining wall at x = 0 and once with a mirror there. The difference of the two terminal currents is the edge
current I_e(V, s) in A per cm of edge length (:class:`EdgeTable`), which :class:`picaflor.network.FullCell` can take in
place of the single number ``j0_edge``.

The code does not use the Fourier solvers (their cosine basis forces zero flux at the side faces). It is written for
the same variables and equations as PC3D: the quasi-neutral bulk in (Γ, Ψ), PC3D's bulk SRH and Auger recombination
and its conductive-boundary surfaces (J01, J02, Gsh, sheet resistance, contact resistance), so that
the unit cell and the edge cell are the same device with one boundary changed.

Unknowns: Γ and Ψ at the cell centres of a graded mesh, and at one node per cell face on the front, the rear and the
wall. Each node has a hole and an electron balance. Newton's method with an analytic sparse Jacobian.

The edge cell takes the modern physics (the models of :mod:`picaflor.simodels`, :mod:`picaflor.skins` and
:mod:`picaflor.contacts`, imported, not copied) through :class:`picaflor.physics.Physics`, and 2D surface layouts; with
``Physics()`` it uses PC3D's own formulas. :class:`EdgeZone` describes the cell next to the wall (frame, margin, groove).
The line and plane defects that a 2D device can carry are taken as picaflor's own solver realises them at the device's
resolution (:class:`EdgeDefects`): on the nodes of the solver's grid, each node standing for a box of one node spacing.
Options without a cross-section form (``tls_*``, an MS minority path, ``skin_rv_*``, ``metal_*``) are refused with a
message that names them; the edge of a 3D device is computed by :mod:`picaflor.edge3d` (:func:`edge_table_from_device` takes
a 3D device and uses it).

A region of a surface enters the average of a mesh cell only if it covers more than 1e-9 of the cell (``OVERLAP_MIN``):
every region edge is a mesh point, and the round-off of the two against each other must not make a cell a part of the
neighbouring region.
"""
from __future__ import annotations

import contextlib
import dataclasses
import math
import types
from dataclasses import dataclass, field
from typing import Optional, Sequence

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

Q = 1.6021773e-19                      #: elementary charge, C (as PC3D)


# ====================================================================== surface regions
@dataclass
class SurfaceRegions:
    """The regions of one surface along x for one period of the layout, in solver units.

    ``x_edges`` (cm, length m + 1, from 0 to the period W) bound m regions. ``contact`` is ρc in mΩ·cm² (0: none),
    ``sheet`` the signed sheet resistance in Ω/sq (> 0 p-type layer, < 0 n-type layer, 0 none), ``j01`` in A/cm²,
    ``j02`` in A/cm² and ``gsh`` in S/cm² (PC3D's input units converted)."""
    x_edges: np.ndarray
    contact: np.ndarray
    sheet: np.ndarray
    j01: np.ndarray
    j02: np.ndarray
    gsh: np.ndarray

    def __post_init__(self):
        self.x_edges = np.asarray(self.x_edges, float)
        for n in ("contact", "sheet", "j01", "j02", "gsh"):
            setattr(self, n, np.asarray(getattr(self, n), float))
        m = len(self.x_edges) - 1
        if any(len(getattr(self, n)) != m for n in ("contact", "sheet", "j01", "j02", "gsh")):
            raise ValueError("each region table needs one value per region")

    @classmethod
    def uniform(cls, width, j01=0.0, j02=0.0, gsh=0.0, contact=0.0, sheet=0.0):
        """One region over the whole period ``width`` (cm); the other arguments are the region's values, in the units above."""
        return cls([0.0, width], [contact], [sheet], [j01], [j02], [gsh])

    @classmethod
    def from_surface_spec(cls, spec, width_cm):
        """Row 1 of a :class:`picaflor.device.SurfaceSpec` (a 2D device): widths in % of W or in mm; "fit mm" columns
        share the remainder equally (call on ``dev.fitted()`` so that they are already fitted)."""
        w = []
        for v, u in zip(spec.col_widths, spec.col_units):
            if u == "%":
                w.append(v * width_cm / 100.0)
            elif u in ("mm", "fit mm"):      # after dev.fitted() a "fit mm" column carries its fitted width in mm
                w.append(v * 0.1)
            else:
                raise ValueError("unknown column unit %r" % (u,))
        edges = np.concatenate([[0.0], np.cumsum(w)])
        if abs(edges[-1] - width_cm) > 1e-9 * width_cm:
            edges = edges * (width_cm / edges[-1])
        return cls(edges, spec.contact[0], spec.sheet_rho[0], np.asarray(spec.jo1[0]) * 1e-15,
                   np.asarray(spec.jo2[0]) * 1e-9, np.asarray(spec.gsh[0]) * 1e-3)


    @classmethod
    def from_layout(cls, layout, width_cm, length_mm):
        """The runs of a y-uniform 2D :class:`picaflor.layout.SurfaceLayout` along x (``layout._segments``, the runs
        ``layout.check`` uses), in the solver units of :meth:`from_surface_spec`. A layout with a ``Circle`` or one that
        depends on y is a 3D case."""
        from . import layout as _lay
        if any(isinstance(f, _lay.Circle) for f in layout.features) or layout.y_dependent(length_mm):
            raise ValueError("a layout with a circle or with a dependence on y is a 3D surface: the 2D edge cross-section "
                             "cannot represent it; the edge of a 3D cell is computed by picaflor.edge3d, and "
                             "edge_table_from_device builds its table from a 3D device")
        dim = 10.0 * width_cm
        runs = _lay._segments(layout, "x", dim, 0.5 * length_mm, length_mm)
        edges = np.array([0.0] + [0.1 * b for _, b, _ in runs])
        edges[-1] = width_cm
        k = {n: i for i, n in enumerate(_lay.PROPS)}
        col = lambda name, scale: np.array([pr[k[name]] * scale for _, _, pr in runs], float)
        return cls(edges, col("contact", 1.0), col("sheet_rho", 1.0), col("jo1", 1e-15), col("jo2", 1e-9), col("gsh", 1e-3))

    def area_average(self):
        """One uniform region with the area-weighted surface properties (contacts and shunts add as conductances,
        sheet conductances add in parallel across the strips, recombination currents average): the surfaces seen by a
        cross-section along the fingers (``perpendicular`` orientation, an approximation)."""
        w = np.diff(self.x_edges); tot = w.sum()
        avg = lambda a: float(np.sum(w * np.asarray(a, float)) / tot)
        gc = np.where(np.asarray(self.contact) > 0, 1000.0 / np.where(np.asarray(self.contact) > 0, self.contact, 1.0), 0.0)
        gc_avg = avg(gc)
        contact = 1000.0 / gc_avg if gc_avg > 0 else 0.0
        sg = np.where(np.asarray(self.sheet) != 0, 1.0 / np.where(np.asarray(self.sheet) != 0, self.sheet, 1.0), 0.0)
        sg_avg = avg(sg)
        sheet = 1.0 / sg_avg if sg_avg != 0 else 0.0
        return SurfaceRegions([0.0, tot], [contact], [sheet], [avg(self.j01)], [avg(self.j02)], [avg(self.gsh)])


# ====================================================================== wall and damage
@dataclass
class Wall:
    """The cut face at x = 0. ``kind``: "mirror" (no wall: the unit cell), "srh" (surface recombination velocity S,
    cm/s, mid-gap) or "j0" (J0 law per wall area: j01·(np/n_i² − 1) + j02·(exp(V_loc/2V_t) − 1), A/cm²).
    ``damage_width`` (cm) and ``damage_tau`` (s): a strip of that width from the wall, through the full thickness,
    whose SRH lifetimes (both carriers) are ``damage_tau``; ``damage_width = 0`` is no damage."""
    kind: str = "mirror"
    s: float = 0.0
    j01: float = 0.0
    j02: float = 0.0
    damage_width: float = 0.0
    damage_tau: Optional[float] = None
    flip: bool = False               #: True: the wall is at the layout's x = W side (the layout is reflected)

    def check(self):
        """Raise ``ValueError`` for an unknown ``kind`` or a damage strip without a positive ``damage_tau``."""
        if self.kind not in ("mirror", "srh", "j0"):
            raise ValueError("wall kind must be 'mirror', 'srh' or 'j0'")
        if self.damage_width > 0 and not (self.damage_tau and self.damage_tau > 0):
            raise ValueError("a damage strip needs a positive damage_tau")


# ====================================================================== the edge zone (Gate FC8)
@dataclass
class ZoneColumn:
    """One column of an edge zone, in the units of the unit cell's ``SurfaceSpec`` columns: ``width`` in ``unit``
    ("mm", or "%" of the unit cell's period W), ``contact`` in mΩ·cm² (0: none), ``sheet_rho`` in Ω/sq (> 0 p-type layer,
    < 0 n-type layer, 0 none), ``jo1`` in fA/cm², ``jo2`` in nA/cm², ``gsh`` in mS/cm². ``transmission`` (0..1) is the
    fraction of the generation that reaches the column (the shading of a frame; front only)."""
    width: float
    unit: str = "mm"
    contact: float = 0.0
    sheet_rho: float = 0.0
    jo1: float = 0.0
    jo2: float = 0.0
    gsh: float = 0.0
    transmission: float = 1.0


@dataclass
class EdgeZone:
    """The strip between the wall and the first full unit cell: its own front and rear columns, listed from
    the wall inwards, and optionally its own bulk lifetime ``tau`` (s, both carriers). The two lists must have the same
    total width. In the strip of a 3D cell (:mod:`picaflor.edge3d`) the columns are uniform along the edge. The edge table
    made with a zone is the loss against the same area of unit cell:
    I_e = I(wall, zone, n periods) − I(mirror, n periods)·(w_z + nW)/(nW)."""
    front: list
    rear: list
    tau: Optional[float] = None

    def _widths_cm(self, cols, width_cm, side):
        w = []
        for c in cols:
            if c.width < 0:
                raise ValueError(f"edge zone {side}: a column has a negative width")
            if c.unit == "mm":
                w.append(c.width * 0.1)
            elif c.unit == "%":
                w.append(c.width * width_cm / 100.0)
            else:
                raise ValueError(f"edge zone {side}: unknown column unit {c.unit!r} (use 'mm' or '%')")
        return w

    def regions(self, width_cm):
        """(front, rear, transmission, w_z): the zone as :class:`SurfaceRegions` in solver units, the front transmission
        per front column, and the zone width (cm). ``(None, None, None, 0.0)`` for a zone of width 0."""
        wf = self._widths_cm(self.front, width_cm, "front")
        wr = self._widths_cm(self.rear, width_cm, "rear")
        sf, sr = float(np.sum(wf)), float(np.sum(wr))
        if abs(sf - sr) > 1e-9 * max(sf, sr, 1e-300):
            raise ValueError(f"edge zone: the front columns add to {sf * 10:.6g} mm and the rear columns to "
                             f"{sr * 10:.6g} mm; both must give the zone width")
        if any(abs(c.transmission - 1.0) > 0 for c in self.rear):
            raise ValueError("edge zone: a transmission other than 1 is supported on the front columns only")
        if any(not (0.0 <= c.transmission <= 1.0) for c in self.front):
            raise ValueError("edge zone: a transmission must lie between 0 and 1")
        if self.tau is not None and not self.tau > 0:
            raise ValueError("edge zone: tau must be positive")
        if sf <= 0.0:
            return None, None, None, 0.0
        def build(cols, w):
            keep = [i for i, x in enumerate(w) if x > 0]
            edges = np.concatenate([[0.0], np.cumsum([w[i] for i in keep])])
            g = lambda name, s: np.array([getattr(cols[i], name) * s for i in keep], float)
            return SurfaceRegions(edges, g("contact", 1.0), g("sheet_rho", 1.0), g("jo1", 1e-15), g("jo2", 1e-9), g("gsh", 1e-3)), keep
        fr, kf = build(self.front, wf)
        rr, _ = build(self.rear, wr)
        t = np.array([self.front[i].transmission for i in kf], float)
        return fr, rr, t, sf


# ====================================================================== the device
@dataclass
class EdgeDevice:
    """Everything the cross-section needs, in solver units (cm, s, V, cm⁻³)."""
    width: float                     #: period W of the layout (cm)
    height: float                    #: wafer thickness H (cm)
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
    front: SurfaceRegions
    rear: SurfaceRegions
    gen: float = 0.0                 #: uniform photogeneration at 1 sun, cm⁻³ s⁻¹
    gen_fn: Optional[object] = None  #: or a callable (x_cm, z_cm) -> G at 1 sun (arrays), in strip coordinates
    physics: Optional[object] = None  #: :class:`picaflor.physics.Physics` (None: PC3D's own formulas)
    rho_c: Optional[object] = None   #: (front, rear) contact resistivity, Ω cm², for the contact laws
    bulk: Optional[object] = None    #: :class:`picaflor.simodels.BulkPhysics` (None: PC3D's bulk formulas)
    zone: Optional[object] = None    #: :class:`EdgeZone` between the wall and the first unit cell (None: no zone)
    defects: Optional[object] = None  #: :class:`EdgeDefects`: the device's bulk defects on its solver's node grid (None: none)

    def perpendicular(self):
        """Copy with both surfaces replaced by their area averages (cross-section along a finger)."""
        return dataclasses.replace(self, front=self.front.area_average(), rear=self.rear.area_average())

    def with_physics(self, physics, doping=None, rho_c=None):
        """Copy that uses the models of ``physics``: the bulk models of :class:`picaflor.simodels.BulkPhysics`
        (n_0, p_0, n_i become its equilibrium), the skin laws and the contact laws. ``doping`` (cm⁻³, signed as
        ``PC3DDevice.doping``) defaults to p_0 − n_0. ``Physics()`` (or None) gives the PC3D formulas."""
        return _with_physics(self, physics, doping, rho_c)

    @classmethod
    def from_pc3d(cls, dev, gen=0.0, gen_fn=None):
        """Take the bulk and the two surfaces of a 2D :class:`picaflor.device.PC3DDevice`: the columns of row 1 or, for a
        device with surface layouts, their runs along x; the device's :class:`picaflor.physics.Physics`; its bulk defects
        (:class:`EdgeDefects`)."""
        d = dev.fitted()
        if d.requires_3d():
            raise ValueError("the edge cross-section needs a 2D device; the edge of a 3D device is computed by picaflor.edge3d, "
                             "and edge_table_from_device builds its table from a 3D device")
        eq = d.eq
        regions = []
        for spec, lay in ((d.front, d.front_layout), (d.rear, d.rear_layout)):
            regions.append(SurfaceRegions.from_layout(lay, d.width, d.length_mm) if lay is not None
                           else SurfaceRegions.from_surface_spec(spec, d.width))
        base = cls(d.width, d.height, d.vt, d.ni, eq.n0, eq.p0, d.dn, d.dp, d.tau_n, d.tau_p, d.ca, d.p_type,
                   regions[0], regions[1], gen, gen_fn,
                   defects=EdgeDefects.from_device(d) if any(d.defects_enabled) else None)
        from .physics import Physics
        if d.physics == Physics():
            return base
        from .simulate import _contact_rho
        rho = _contact_rho(d) if d.physics.has_contact_laws else None
        return base.with_physics(d.physics, doping=d.doping, rho_c=rho)


def _limit_error(text, limit, kind=NotImplementedError):
    """An exception of class ``kind`` that comes from a limitation of the manual's Limits page: its message ends with
    the sentence of :func:`picaflor.robust.limit_reference` and it carries the identifier as the attribute ``limit``."""
    from .robust import with_reference
    err = kind(with_reference(text, limit))
    err.limit = limit
    return err


def _refuse_unsupported(physics, limit="L39"):
    """Options that have no cross-section equivalent: each is refused with a plain message that names the option and
    the limitation ``limit`` (L39 for the 2D cell; the 3D strip passes its own)."""
    if physics is None:
        return
    for name in ("tls_front", "tls_rear", "tls_n_front", "tls_n_rear"):
        if getattr(physics, name, ()):
            raise _limit_error(f"Physics.{name}: the thin-layer stack's blocked paths are not in the edge cell", limit)
    for name in ("ms_front", "ms_rear"):
        v = getattr(physics, name, ())
        if v and float(v[2]) > 0:
            raise _limit_error(f"Physics.{name}: the MS minority path (A*_min > 0) is not in the edge cell", limit)
    for name in ("skin_rv_front", "skin_rv_rear"):
        if getattr(physics, name, 0.0) > 0:
            raise _limit_error(f"Physics.{name}: the skin's vertical resistance network is not in the edge cell", limit)
    for name in ("metal_front", "metal_rear"):
        if getattr(physics, name, 0.0) > 0:
            raise _limit_error(f"Physics.{name}: the resistive metal network is not in the edge cell", limit)


# ====================================================================== mesh
def _damage_mask(xc, width):
    """Cells of the damage strip: centres closer to the wall than ``width``."""
    return xc < width


def _graded(a, b, n, beta=1.2):
    """n cells from a to b, clustered at both ends (tanh stretching); beta = 0 is uniform."""
    t = np.linspace(0.0, 1.0, n + 1)
    if beta <= 0:
        return a + (b - a) * t
    return a + (b - a) * 0.5 * (1.0 + np.tanh(beta * (2 * t - 1)) / np.tanh(beta))


def _tile(reg: SurfaceRegions, n_periods, flip):
    """Region boundaries and values over the strip: periods tile with mirror symmetry (the layout is reflected in
    every second period, so the unit cell's side faces stay mirror planes). ``flip`` starts with the reflected layout."""
    w = reg.x_edges[-1]
    edges, cols = [0.0], [[] for _ in range(5)]
    vals = (reg.contact, reg.sheet, reg.j01, reg.j02, reg.gsh)
    for m in range(n_periods):
        reflected = (m % 2 == 1) != flip
        xe = reg.x_edges
        idx = range(len(xe) - 2, -1, -1) if reflected else range(len(xe) - 1)
        for r in idx:
            lo, hi = (w - xe[r + 1], w - xe[r]) if reflected else (xe[r], xe[r + 1])
            edges.append(m * w + hi - (0.0 if not reflected else 0.0))
            for c in range(5):
                cols[c].append(vals[c][r])
    return np.array(edges), [np.array(c) for c in cols]


#: A region enters the average of a mesh cell only if it covers more than this fraction of the cell. Every region edge is a
#: mesh breakpoint, so a cell lies in one region; an overlap of the order of 1e-16 with the neighbouring region is the
#: round-off of a mesh point against a region edge and must not make the cell a part of that region (a cell with a sheet
#: conductance or a contact conductance of 1e-16 of its neighbour's would be joined to its layer or masked as a contact).
OVERLAP_MIN = 1e-9
_LEGACY_OVERLAP = [False]


@contextlib.contextmanager
def _legacy_overlap():
    """Development tests only: inside this context the region averages count every positive overlap and the derivatives
    of the surface and wall laws with the newer models are difference quotients (:func:`_skin_rate_d`), and the 3D edge table
    takes one y cell in a row with a point contact: the rules of the code before 21 and 22 Nov 2026, so that values stored
    by that code can be compared bit for bit. Not an option of the
    package."""
    old = _LEGACY_OVERLAP[0]
    _LEGACY_OVERLAP[0] = True
    try:
        yield
    finally:
        _LEGACY_OVERLAP[0] = old


def _overlap_floor(a, b):
    """The smallest overlap of a region with the cell [a, b] that counts (0 inside :func:`_legacy_overlap`)."""
    return 0.0 if _LEGACY_OVERLAP[0] else OVERLAP_MIN * (b - a)


def _overlap_average(edges, values, xl, xr, harmonic=False):
    """Average of a piecewise-constant function over each cell [xl, xr]."""
    out = np.zeros(len(xl))
    for i, (a, b) in enumerate(zip(xl, xr)):
        lo = np.searchsorted(edges, a, side="right") - 1
        hi = np.searchsorted(edges, b, side="left")
        acc = 0.0
        floor = _overlap_floor(a, b)
        for r in range(max(lo, 0), min(hi, len(values))):
            seg = min(b, edges[r + 1]) - max(a, edges[r])
            if seg > floor:
                acc += seg * values[r]
        out[i] = acc / (b - a)
    return out


# ====================================================================== bulk defects in an edge cell
# One implementation for the 2D cross-section and the 3D strip.
@dataclass
class EdgeDefects:
    """The point, line and plane defects of a device as picaflor's own solver realises them at the device's resolution
    (:class:`picaflor.defects.BulkDefects`): each defect is lumped on nodes of the solver's grid, a node stands for the box of
    half a node spacing to each side (cut at the faces of the unit cell), and on its nodes the defect recombines at
    c·((pn/n_i²)^(1/n) − 1) per volume. ``items``: (c on the node grid, cm⁻³ s⁻¹, zero off the defect; ideality n) per
    defect; the arrays have the shape (x nodes, y nodes, z nodes), or (x nodes, z nodes) for a 2D device. ``xn``, ``yn``,
    ``zn``: the node positions (cm); ``yn`` is None for a 2D device."""
    xn: np.ndarray
    yn: Optional[np.ndarray]
    zn: np.ndarray
    items: list

    @classmethod
    def from_device(cls, dev):
        """The enabled defects of a fitted :class:`picaflor.device.PC3DDevice` on the node grid of
        ``Simulation(dev)`` with the default numerics (``dev.harmonics(table=True)``)."""
        from .defects import DefectSpec
        b3d = dev.requires_3d()
        hx, hy, hz = dev.harmonics(table=True)
        return cls.from_spec(DefectSpec.from_device(dev), dev.width, dev.length, dev.height, hx, hy, hz, b3d)

    @classmethod
    def from_spec(cls, spec, width, length, height, hx, hy, hz, b3d=True):
        """The defects of a :class:`picaflor.defects.DefectSpec` on the node grid of a solver with ``hx``, ``hy``, ``hz``
        harmonics (nodes at k·W/hx and so on; a 2D solver, ``b3d`` False, has one row)."""
        from .defects import BulkDefects
        nx, ny, nz = hx + 1, (hy + 1 if b3d else 2), hz + 1
        bd = BulkDefects(spec, width, length, height, nx, ny, nz, None, 0.0, row2d=not b3d)
        items = [(np.where(it["mask"], it["io_r"] * it["geo"], 0.0), float(it["n"])) for it in bd.items]
        return cls(np.linspace(0.0, width, nx), np.linspace(0.0, length, ny) if b3d else None,
                   np.linspace(0.0, height, nz), items)

    def transposed(self):
        """The defects of the unit cell with x and y exchanged (3D)."""
        return EdgeDefects(self.yn, self.xn, self.zn, [(c.transpose(1, 0, 2), n) for c, n in self.items])

    @staticmethod
    def _boxes(nodes):
        """(lower, upper) ends of the node boxes: half a spacing to each side, cut at the two ends."""
        h = 0.5 * (nodes[1] - nodes[0])
        return np.maximum(nodes - h, nodes[0]), np.minimum(nodes + h, nodes[-1])

    @staticmethod
    def _fractions(lo, hi, nodes):
        """φ[cell, node]: the fraction of the cell [lo, hi] that lies in the node's box."""
        bl, bu = EdgeDefects._boxes(nodes)
        ov = np.minimum(hi[:, None], bu[None, :]) - np.maximum(lo[:, None], bl[None, :])
        return np.clip(ov, 0.0, None) / (hi - lo)[:, None]

    def support(self, axis):
        """The ends (cm) of each defect's support along "x" or "y": the union of the boxes of its nodes, as a list of
        (lower, upper, node spacing)."""
        nodes = self.xn if axis == "x" else self.yn
        ax = 0 if axis == "x" else 1
        bl, bu = self._boxes(nodes)
        out = []
        for c, _ in self.items:
            on = np.any(c != 0, axis=tuple(k for k in range(c.ndim) if k != ax))
            idx = np.flatnonzero(on)
            if len(idx):
                for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
                    out.append((float(bl[run[0]]), float(bu[run[-1]]), float(nodes[1] - nodes[0])))
        return out

    def strip_breaks(self, n_periods, flip, x0=0.0):
        """x breakpoints (cm, strip coordinates) at the ends of the supports in every period (reflected in every second)."""
        w = self.xn[-1]
        pts = []
        for m in range(n_periods):
            reflected = (m % 2 == 1) != flip
            for lo, hi, _ in self.support("x"):
                for v in (lo, hi):
                    pts.append(x0 + m * w + ((w - v) if reflected else v))
        return pts

    def cell_coefficients(self, xl, xr, zl, zr, n_periods, flip, x0=0.0, yl=None, yr=None):
        """[(A per cell, n)]: the rate coefficient of each defect in every cell of a strip of ``n_periods`` periods that
        start at ``x0`` (cm⁻³ s⁻¹; cells ordered x, (y,) z, flattened), A = Σ_nodes c·φx·φy·φz."""
        w = self.xn[-1]
        fx = np.zeros((len(xl), len(self.xn)))
        mid = 0.5 * (xl + xr) - x0
        for m in range(n_periods):
            sel = (mid > m * w) & (mid < (m + 1) * w)
            lo, hi = xl[sel] - x0 - m * w, xr[sel] - x0 - m * w
            if (m % 2 == 1) != flip:
                lo, hi = w - hi, w - lo
            fx[sel] = self._fractions(lo, hi, self.xn)
        fz = self._fractions(zl, zr, self.zn)
        out = []
        for c, n in self.items:
            if c.ndim == 3:
                fy = self._fractions(yl, yr, self.yn)
                a = np.einsum("ia,jb,kc,abc->ijk", fx, fy, fz, c)
            else:
                a = np.einsum("ia,kc,ac->ik", fx, fz, c)
                if yl is not None:                       # a 2D set of defects in a strip with y cells: uniform along y
                    a = np.repeat(a[:, None, :], len(yl), axis=1)
            out.append((a.ravel(), n))
        return out


def _defect_rate(cell, g, w=None):
    """(R, dR/dΓ) of the bulk defects of the cell (``cell.defect_coef``: [(A per cell, n)]) at the excess density g per
    cell: R = Σ A·((pn/n_i²)^(1/n) − 1), the diode law of the defect on both sides of Γ = 0 (below it the defect generates,
    by at most A; PC3D's iteration leaves a defect's rate unchanged where Γ ≤ 0). A rate cut off at Γ = 0 has a kink there
    that Newton's method does not pass at a few tens of mV in the dark, where Γ at a strong defect is close to zero."""
    d = cell.dev
    if w is not None:                                     # Gate TR6, reverse bias: the densities from w
        p, n, lp, ln = _rev_dens(d, g, w)
        ok = np.ones(len(g), bool)
        ratio = np.exp(lp + ln - 2 * math.log(d.ni))
    else:
        p, n = d.p0 + g, d.n0 + g
        ok = (p > 0) & (n > 0)
        ratio = np.where(ok, p * n / d.ni ** 2, 1.0)
    r = np.zeros(len(g))
    dr = np.zeros(len(g))
    for a, ideal in cell.defect_coef:
        e = ratio ** (1.0 / ideal)
        r += a * (e - 1.0)
        dr += a * e / ideal * (p + n) / np.where(ok, p * n, 1.0)
    return np.where(ok, r, 0.0), np.where(ok, dr, 0.0)


# ====================================================================== the zone and the damage strip of an edge cell
# One implementation for the 2D cross-section and the 3D strip.
def _zone_and_damage(dev, wall):
    """(zone front regions, zone rear regions, front transmissions, zone width w_z, damage width, damage lifetime) of an
    edge cell: the zone of ``dev.zone`` (None, None, None, 0.0 without one) and the strip of damaged lifetime next to the
    wall, which is the wall's damage strip or, for a zone with its own ``tau``, the zone."""
    zf = zr = zt = None
    w_z = 0.0
    dmw, dmt = wall.damage_width, wall.damage_tau
    if getattr(dev, "zone", None) is not None:
        zf, zr, zt, w_z = dev.zone.regions(dev.width)
    if w_z > 0.0 and dev.zone.tau is not None:
        if wall.damage_width > 0:
            raise ValueError("an edge zone with its own lifetime and a damage strip of the wall are both given: "
                             "give the damaged strip as the zone's tau")
        dmw, dmt = w_z, dev.zone.tau
    return zf, zr, zt, w_z, dmw, dmt


def _zone_shading(xc, zf, zt, w_z):
    """Factor on the generation per x column: the transmission of the front zone column above it, 1 behind the zone."""
    tcol = np.ones(len(xc))
    ze = zf.x_edges
    for i in range(len(xc)):
        if xc[i] < w_z:
            tcol[i] = zt[np.searchsorted(ze, xc[i], side="right") - 1]
    return tcol


# ====================================================================== the models of picaflor.physics in an edge cell
# One implementation for the 2D cross-section (EdgeCell) and the 3D strip (picaflor.edge3d.EdgeCell3D). ``cell`` is either of
# them: it carries ``dev`` (with n0, p0, ni, vt, physics, rho_c, bulk, p_type), ``wall`` and, after ``_setup_models``,
# ``bulk``, ``var_d``, ``bulk_dmg``, ``dmg_cell``, ``skins``, ``skin_mask``, ``claws``, ``modern_skin``.
def _with_physics(dev, physics, doping=None, rho_c=None):
    """Copy of an edge device (:class:`EdgeDevice` or :class:`picaflor.edge3d.EdgeDevice3D`) that uses the models of
    ``physics``; see :meth:`EdgeDevice.with_physics`."""
    from .physics import Physics
    from .simodels import bulk_physics
    _refuse_unsupported(physics)
    if physics is None or physics == Physics():
        return dataclasses.replace(dev, physics=None, rho_c=None, bulk=None)
    like = types.SimpleNamespace(doping=(dev.p0 - dev.n0) if doping is None else doping, ni=dev.ni, vt=dev.vt,
                                 tau_n=dev.tau_n, tau_p=dev.tau_p, ca=dev.ca, dn=dev.dn, dp=dev.dp,
                                 height=dev.height)      # the wafer thickness: Physics.photon_recycling needs it
    bulk = bulk_physics(like, physics)
    out = dataclasses.replace(dev, physics=physics, rho_c=rho_c, bulk=bulk)
    if bulk is not None:
        out = dataclasses.replace(out, n0=bulk.eq.n0, p0=bulk.eq.p0, ni=bulk.eq.ni)
    return out


def _setup_models(cell, surf, dmg_cell=None, dmt=None):
    """Build the model objects of ``cell.dev`` on the cell: the bulk models (and, for a damage strip on the cells
    ``dmg_cell``, their copy with the damage lifetime ``dmt``), the skin laws with their node masks and the contact laws.
    ``surf``: {"front": {...}, "rear": {...}} with the node tables ``gc_p``, ``gc_n`` (one value per surface node). All are
    None for ``Physics()``: the cell then uses PC3D's own formulas."""
    dev = cell.dev
    cell.bulk = dev.bulk
    cell.var_d = cell.bulk is not None and cell.bulk.variable_d
    cell.dmg_cell = dmg_cell
    cell.bulk_dmg = None
    if cell.bulk is not None and dmg_cell is not None:
        cell.bulk_dmg = dataclasses.replace(cell.bulk, tau_n=dmt, tau_p=dmt)
    from .skins import SkinLaws
    from .contacts import ContactLaws
    cell.skins = SkinLaws.from_physics(dev.physics)
    cell.skin_mask = {}
    if cell.skins is not None:
        for name in ("front", "rear"):
            sf = surf[name]
            cell.skin_mask[name] = cell.skins.mask((sf["gc_p"] > 0) | (sf["gc_n"] > 0))
    cell.claws = ContactLaws.from_physics(dev.physics, (surf["front"]["gc_p"], surf["rear"]["gc_p"]),
                                          (surf["front"]["gc_n"], surf["rear"]["gc_n"]), dev.vt, dev.rho_c, dev.p_type)
    cell.modern_skin = cell.bulk is not None or cell.skins is not None


# ====================================================================== reverse bias (Gate TR6)
def _m0(dev):
    """The equilibrium minority density of the bulk."""
    return dev.n0 if dev.p_type else dev.p0


def _rev_dens(dev, g, w):
    """Gate TR6, reverse bias: (p, n, ln p, ln n) at nodes with excess density ``g`` and unknown w = ln(n_min/n_min,0)
    (the same shapes): the minority density n_min,0 e^w and its logarithm from w, without forming n_min,0 + Γ
    (whose digits are gone below a junction voltage of about −0.9 V)."""
    g, w = np.asarray(g, float), np.asarray(w, float)
    ew = np.exp(np.maximum(w, -700.0))
    if dev.p_type:
        return dev.p0 + g, dev.n0 * ew, np.log1p(g / dev.p0) + math.log(dev.p0), w + math.log(dev.n0)
    return dev.p0 * ew, dev.n0 + g, w + math.log(dev.p0), np.log1p(g / dev.n0) + math.log(dev.n0)


def _dquot_w(dev, f, w):
    """dR/dΓ of a rate function ``f`` of Γ by a difference quotient in w (steps ±1e-4), so that it holds at every Γ
    down to −n_min,0 (Gate TR6)."""
    m0 = _m0(dev)
    gp, gm = m0 * np.expm1(w + 1e-4), m0 * np.expm1(w - 1e-4)
    return (f(gp) - f(gm)) / (gp - gm)


def _pair(dev, g):
    """(g_lo, g_hi) of a difference quotient: relative step 1e-5 as ``diffusivity_derivatives``, the lower
    point kept above −0.9·min(n_0, p_0) so that both carrier densities stay positive in the models."""
    h = 1e-5 * np.maximum(np.abs(g), dev.n0 + dev.p0)
    return np.maximum(g - h, -0.9 * min(dev.n0, dev.p0)), g + h


def _dquot(dev, f, g):
    """Difference quotient of the rate function ``f`` at Γ = ``g`` over the two points of :func:`_pair`."""
    lo, hi = _pair(dev, g)
    return (f(hi) - f(lo)) / (hi - lo)


def _bulk_rate(cell, g, below=False):
    """The bulk recombination of :class:`picaflor.simodels.BulkPhysics` (damage strip: the same call with the
    damage lifetime in place of the device's SRH lifetimes), zero for Γ ≤ 0 as in the 2D solver; ``below`` (Gate TR6,
    reverse bias): the laws at every Γ (a generation below equilibrium)."""
    r = cell.bulk.recombination(g, below=below) if below else cell.bulk.recombination(g)
    if cell.bulk_dmg is not None:
        r = np.where(cell.dmg_cell, cell.bulk_dmg.recombination(g, below=below) if below
                     else cell.bulk_dmg.recombination(g), r)
    return r


def _ni2(cell, g):
    """n_i,eff² of the skin laws (the rule of ``Solver2D._ni2``): ``skin_nieff²`` if set, the local n_i,eff² with
    band-gap narrowing, else n_i²."""
    b = cell.bulk
    if b is not None and b.skin_ref2 is not None:
        return b.skin_ref2 + 0.0 * np.asarray(g, float)
    if b is None or not b.bgn_on:
        return cell.dev.ni ** 2 + 0.0 * np.asarray(g, float)
    return b.nie2(g)


def _skin_rate(cell, name, s, g, w=None):
    """Skin recombination rate at the nodes of the surface ``name`` with the node tables ``s`` (``j01``, ``j02``, ``gsh``):
    PC3D's J01, J02, Gsh terms at n_i,eff² plus ``SkinLaws`` (J01 factor table, surface SRH, fixed charge) on the nodes of
    its mask. ``w``: the reverse-bias unknown of the nodes (Gate TR6)."""
    d = cell.dev
    ni2 = _ni2(cell, g)
    if w is None:
        p, n = d.p0 + g, d.n0 + g
        vloc = d.vt * np.log(p * n / ni2)
    else:
        p, n, lp, ln = _rev_dens(d, g, w)
        vloc = d.vt * (lp + ln - np.log(ni2))
    e1, e2 = np.exp(vloc / d.vt), np.exp(vloc / (2 * d.vt))
    r = s["j01"] / Q * (e1 - 1) + s["j02"] / Q * (e2 - 1) + s["gsh"] * vloc / Q
    if cell.skins is not None:
        side = 0 if name == "front" else 1
        r = r + cell.skins.rate_and_derivative(side, g, p, n, d.vt, ni2, s["j01"], cell.skin_mask[name])[0]
    return r


def _skin_rate_d(cell, name, s, g, w=None):
    """(rate, d rate/dΓ) of :func:`_skin_rate`. The J01, J02 and Gsh terms are differentiated in closed form (the J02 and
    Gsh terms are not linear in the minority density, so a difference quotient over the step of :func:`_pair`, which is
    set by the doping, is not their tangent in the dark at low voltage), the ``SkinLaws`` terms by the laws' own
    derivative; only n_i,eff²(Γ), which varies on the scale of the doping, keeps the difference quotient."""
    d = cell.dev
    if _LEGACY_OVERLAP[0] and w is None:
        return _skin_rate(cell, name, s, g), _dquot(d, lambda x: _skin_rate(cell, name, s, x), g)
    ni2 = _ni2(cell, g)
    b = cell.bulk
    dni2 = _dquot(d, lambda x: _ni2(cell, x), g) if (b is not None and b.skin_ref2 is None and b.bgn_on) else 0.0
    if w is None:
        p, n = d.p0 + g, d.n0 + g
        vloc = d.vt * np.log(p * n / ni2)
    else:                                                 # Gate TR6, reverse bias
        p, n, lp, ln = _rev_dens(d, g, w)
        vloc = d.vt * (lp + ln - np.log(ni2))
    e1, e2 = np.exp(vloc / d.vt), np.exp(vloc / (2 * d.vt))
    r = s["j01"] / Q * (e1 - 1) + s["j02"] / Q * (e2 - 1) + s["gsh"] * vloc / Q
    dr = (s["j01"] / (Q * d.vt) * e1 + s["j02"] / (2 * Q * d.vt) * e2 + s["gsh"] / Q) * d.vt * ((p + n) / (p * n) - dni2 / ni2)
    if cell.skins is not None:
        side = 0 if name == "front" else 1
        ex, dex = cell.skins.rate_and_derivative(side, g, p, n, d.vt, ni2, s["j01"], cell.skin_mask[name])
        r, dr = r + ex, dr + dex
        if np.ndim(dni2):                                 # the laws' dependence on n_i,eff²(Γ), at fixed densities
            dr = dr + _dquot(d, lambda x: cell.skins.rate_and_derivative(side, g, p, n, d.vt, _ni2(cell, x), s["j01"],
                                                                       cell.skin_mask[name])[0], g)
    return r, dr


def _wall_rate_d(cell, g, wv=None):
    """(rate, d rate/dΓ) of :func:`_wall_rate`: the J0 wall in closed form apart from n_i,eff² (as
    :func:`_skin_rate_d`), the SRH wall by the difference quotient (linear in the minority density at low injection).
    ``wv``: the reverse-bias unknown of the wall nodes (Gate TR6; the SRH wall's quotient is then taken in w)."""
    d, w = cell.dev, cell.wall
    if wv is not None and w.kind == "srh":
        return _wall_rate(cell, g, wv), _dquot_w(d, lambda x: _wall_rate(cell, x, np.log1p(x / _m0(d))), wv)
    if (w.kind == "srh" or _LEGACY_OVERLAP[0]) and wv is None:
        return _wall_rate(cell, g), _dquot(d, lambda x: _wall_rate(cell, x), g)
    ni2 = _ni2(cell, g)
    b = cell.bulk
    dni2 = _dquot(d, lambda x: _ni2(cell, x), g) if (b is not None and b.skin_ref2 is None and b.bgn_on) else 0.0
    if wv is None:
        p, n = d.p0 + g, d.n0 + g
        u = p * n / ni2
    else:
        p, n, lp, ln = _rev_dens(d, g, wv)
        u = np.exp(lp + ln - np.log(ni2))
    e2 = np.sqrt(u)
    du = u * ((p + n) / (p * n) - dni2 / ni2)
    return _wall_rate(cell, g, wv), (w.j01 / Q + w.j02 / (2 * Q * e2)) * du


def _wall_rate(cell, g, wv=None):
    """Recombination rate of the wall with the models: the SRH wall at the bulk's n_i,eff², the J0 wall at the n_i,eff² of
    the skin laws. ``wv``: the reverse-bias unknown of the wall nodes (Gate TR6)."""
    d, w = cell.dev, cell.wall
    if wv is None:
        p, n = d.p0 + g, d.n0 + g
    else:
        p, n, lp, ln = _rev_dens(d, g, wv)
    if w.kind == "srh":
        ni2 = d.ni ** 2 + 0.0 * g if cell.bulk is None else cell.bulk.nie2(g)
        num = p * n - ni2
        return w.s * num / (p + n + 2 * np.sqrt(ni2))
    ni2 = _ni2(cell, g)
    vloc = d.vt * np.log(p * n / ni2) if wv is None else d.vt * (lp + ln - np.log(ni2))
    return w.j01 / Q * (p * n / ni2 - 1) + w.j02 / Q * (np.exp(vloc / (2 * d.vt)) - 1)


def _face_d(cell, gm):
    """(D_n, D_p, dD_n/dΓ, dD_p/dΓ) of the mobility model at the face value ``gm`` of Γ (the mean of the face's two
    nodes); the derivatives are difference quotients over :func:`_pair`."""
    Dn, Dp = cell.bulk.diffusivities(gm)
    lo, hi = _pair(cell.dev, gm)
    (dn_lo, dp_lo), (dn_hi, dp_hi) = cell.bulk.diffusivities(lo), cell.bulk.diffusivities(hi)
    return Dn, Dp, (dn_hi - dn_lo) / (hi - lo), (dp_hi - dp_lo) / (hi - lo)


def _bulk_r0_below(cell, g, deriv, w):
    """Gate TR6, reverse bias: (R, dR/dΓ) of the bulk at every Γ (no cut at Γ = 0): the newer models with
    ``below=True`` and their derivative by a quotient in w; PC3D's law with the densities from w."""
    d = cell.dev
    if cell.bulk is not None:
        r = _bulk_rate(cell, g, below=True)
        return r, (_dquot_w(d, lambda x: _bulk_rate(cell, x, below=True), w) if deriv else None)
    p, n = _rev_dens(d, g, w)[:2]
    tn, tp = cell.tau_n, cell.tau_p
    num = p * n - d.ni ** 2
    den = (p + d.ni) * tn + (n + d.ni) * tp
    r = num / den + d.ca * (p * p * n + n * n * p - (d.p0 ** 2 * d.n0 + d.n0 ** 2 * d.p0))
    if not deriv:
        return r, None
    return r, ((p + n) * den - num * (tn + tp)) / den ** 2 + d.ca * (4 * p * n + p * p + n * n)


def _wall_r_pc3d(cell, g, wv=None):
    """(R, dR/dΓ) of the wall: the models' laws (:func:`_wall_rate_d`) or PC3D's; ``wv``: the reverse-bias unknown of
    the wall nodes (Gate TR6)."""
    d, w = cell.dev, cell.wall
    if cell.modern_skin:
        return _wall_rate_d(cell, g, wv)
    if wv is None:
        p, n = d.p0 + g, d.n0 + g
    else:
        p, n, lp, ln = _rev_dens(d, g, wv)
    if w.kind == "srh":
        num = p * n - d.ni ** 2
        den = p + n + 2 * d.ni
        return w.s * num / den, w.s * ((p + n) * den - 2 * num) / den ** 2
    vloc = d.vt * np.log(p * n / d.ni ** 2) if wv is None else d.vt * (lp + ln - 2 * math.log(d.ni))
    e1, e2 = np.exp(vloc / d.vt), np.exp(vloc / (2 * d.vt))
    r = w.j01 / Q * (np.exp(vloc / d.vt) - 1 if wv is not None else p * n / d.ni ** 2 - 1) + w.j02 / Q * (e2 - 1)
    dr = w.j01 / Q * (p + n) / d.ni ** 2 + w.j02 / (2 * Q * d.vt) * e2 * d.vt * (p + n) / (p * n)
    return r, dr


def _phi_of(d, g, psi, w=None):
    """(φ_p, φ_n, dφ_p/dΓ, dφ_n/dΓ); ``w``: the reverse-bias unknown (Gate TR6: the minority logarithm from w)."""
    if w is None:
        p, n = d.p0 + g, d.n0 + g
        return psi + d.vt * np.log(p / d.p0), psi - d.vt * np.log(n / d.n0), d.vt / p, -d.vt / n
    p, n, lp, ln = _rev_dens(d, g, w)
    return psi + d.vt * (lp - math.log(d.p0)), psi - d.vt * (ln - math.log(d.n0)), d.vt / p, -d.vt / n


def _newton_w(cell, v, s, x0, w0, tol, max_iter, fail):
    """Gate TR6: Newton's method below 0 V in the unknowns (w, Ψ) of every node, w = ln(n_min/n_min,0),
    Γ = n_min,0 expm1(w). The residual and Jacobian are the cell's own (its laws take the densities from w through
    ``cell._wfull``); the Γ columns are multiplied by dΓ/dw = n_min. Steps: w at most max(5, |V|/(8 V_t)) per node, Ψ
    at most 2 V_t (as the cell's own Newton). Converged when the step of Ψ and of Γ (relative, as the cell's own test) is
    below ``tol``. Returns the state dict with ``x`` (Γ, Ψ) and ``w``."""
    from scipy.sparse import diags
    d = cell.dev
    m0, vt = _m0(d), d.vt
    xs = cell._guess(v) if x0 is None else np.asarray(x0, float)
    psi = xs[1::2].copy()
    if w0 is not None:
        w = np.array(w0, float)
    else:
        w = np.log1p(np.maximum(xs[0::2] / m0, -1.0 + 1e-300))
        w = np.maximum(w, v / vt - 5.0)                   # no node lies far below the contacts
    lim = max(5.0, abs(v) / vt / 8.0)
    res = np.inf
    x = xs.copy()
    for it in range(max_iter):
        g = m0 * np.expm1(w)
        x = np.empty(2 * len(w))
        x[0::2], x[1::2] = g, psi
        cell._wfull = w
        try:
            F, J = cell.residual_jacobian(x, v, s)
        finally:
            cell._wfull = None
        sc = np.ones(2 * len(w))
        sc[0::2] = m0 * np.exp(np.maximum(w, -700.0))
        dx = spsolve((J @ diags(sc)).tocsc(), -F)
        if not np.all(np.isfinite(dx)):
            raise fail(f"edge Newton: singular step at V = {v}")
        dw, dpsi = dx[0::2], dx[1::2]
        lam = min(1.0, 2 * vt / max(np.max(np.abs(dpsi)), 1e-300))
        w = w + lam * np.clip(dw, -lim, lim)
        psi = psi + lam * dpsi
        ref = np.maximum(np.abs(g), m0 * 1e-3 + 1.0)
        res = max(np.max(np.abs(dpsi)), np.max(np.abs(dw * sc[0::2]) / ref) * vt)
        if res < tol and lam == 1.0:
            break
    else:
        raise fail(f"edge Newton did not converge at V = {v}, s = {s} (update {res:.2e})")
    x[0::2], x[1::2] = m0 * np.expm1(w), psi
    return dict(x=x, w=w, v=v, s=s, update=res, iterations=it + 1)


def reverse_solve(cell, v, s, x0, tol, max_iter, fail, old_newton=None):
    """The state at a contact voltage v < 0 (:func:`_newton_w`); when it fails from ``x0`` (or the cell's
    guess), it is reached from the state at 0 V in voltage steps (at most 1 V, halved on failure)."""
    try:
        return _newton_w(cell, v, s, x0, None, tol, max_iter, fail)
    except RuntimeError as first:
        err = first
    st0 = (old_newton or cell.solve)(0.0, s, None, tol, max_iter)
    x, w, v0, h = st0["x"], None, 0.0, min(1.0, abs(v))
    while v0 > v:
        vn = max(v, v0 - h)
        try:
            st = _newton_w(cell, vn, s, x, w, tol, max_iter, fail)
        except RuntimeError:
            h *= 0.5
            if h < 1e-3:
                raise err
            continue
        x, w, v0 = st["x"], st["w"], vn
    return st


# ====================================================================== the cross-section solver
class EdgeCell:
    """A strip of ``n_periods`` periods of the device with the wall at x = 0 and a mirror at x = n_periods·W.

    ``level`` doubles the mesh: cells per segment are ``base_cells · 2**level`` in x and ``nz · 2**level`` in z, with
    the same mapping, so that levels h, h/2, h/4 can be extrapolated (Richardson)."""

    def __init__(self, dev: EdgeDevice, wall: Wall, n_periods: int = 1, level: int = 0, dx_target: Optional[float] = None,
                 nz: int = 24, beta_x: float = 1.2, beta_z: float = 1.6, srh_tau_override=None):
        wall.check()
        self.dev, self.wall, self.n_periods, self.level = dev, wall, n_periods, level
        self.length = n_periods * dev.width
        f = 2 ** level
        # ---- tiled regions and the x mesh
        fe, fv = _tile(dev.front, n_periods, wall.flip)
        re, rv = _tile(dev.rear, n_periods, wall.flip)
        # ---- Gate FC8: the edge zone in front of the unit-cell periods
        zf, zr, self.zone_t, w_z, dmw, dmt = _zone_and_damage(dev, wall)
        if w_z > 0.0:
            def _join(z, e, v):
                return (np.concatenate([z.x_edges, w_z + e[1:]]),
                        [np.concatenate([a, b]) for a, b in zip((z.contact, z.sheet, z.j01, z.j02, z.gsh), v)])
            fe, fv = _join(zf, fe, fv)
            re, rv = _join(zr, re, rv)
            self.length = w_z + n_periods * dev.width
        self.w_z = w_z
        brk = set(np.round(np.concatenate([fe, re, [0.0, self.length]]), 15))
        if dmw > 0:
            brk.add(round(dmw, 15))
        if dev.defects is not None:                     # the ends of each bulk defect's node boxes, in every period
            brk.update(np.round(dev.defects.strip_breaks(n_periods, wall.flip, w_z), 15))
        brk = np.array(sorted(b for b in brk if b <= self.length + 1e-15))
        dxt = dx_target if dx_target else dev.width / 12.0
        xs = [brk[0]]
        for a, b in zip(brk[:-1], brk[1:]):
            n = max(3, int(math.ceil((b - a) / dxt))) * f
            xs.extend(_graded(a, b, n, beta_x)[1:])
        self.xf = np.array(xs)
        self.nx = len(self.xf) - 1
        self.zf = _graded(0.0, dev.height, nz * f, beta_z)
        self.nz = len(self.zf) - 1
        self.dx, self.dz = np.diff(self.xf), np.diff(self.zf)
        self.xc, self.zc = 0.5 * (self.xf[1:] + self.xf[:-1]), 0.5 * (self.zf[1:] + self.zf[:-1])
        # ---- node numbering
        nx, nz_ = self.nx, self.nz
        self.nb = nx * nz_
        self.n_nodes = self.nb + 2 * nx + nz_
        self.id_front = self.nb + np.arange(nx)
        self.id_rear = self.nb + nx + np.arange(nx)
        self.id_wall = self.nb + 2 * nx + np.arange(nz_)
        # ---- surface properties per node (area averages over the node cell, spec §5.3-5.5)
        xl, xr = self.xf[:-1], self.xf[1:]
        self.surf = {}
        for name, (e, v) in (("front", (fe, fv)), ("rear", (re, rv))):
            contact, sheet, j01, j02, gsh = v
            sig = np.where(sheet != 0, 1.0 / np.where(sheet != 0, sheet, 1.0), 0.0)
            gc = np.where(contact > 0, 1000.0 / np.where(contact > 0, contact, 1.0), 0.0)
            # carrier of a contacted region (spec §5.5)
            to_e = (sheet < 0) if dev.p_type else (sheet <= 0)
            self.surf[name] = dict(
                j01=_overlap_average(e, j01, xl, xr), j02=_overlap_average(e, j02, xl, xr),
                gsh=_overlap_average(e, gsh, xl, xr), sigma=_overlap_average(e, sig, xl, xr),
                gc_n=_overlap_average(e, np.where(to_e, gc, 0.0), xl, xr),
                gc_p=_overlap_average(e, np.where(~to_e, gc, 0.0), xl, xr))
        # ---- lifetimes per x column (damage strip) and the generation per cell
        tn = np.full(nx, dev.tau_n)
        tp = np.full(nx, dev.tau_p)
        if dmw > 0:
            m = _damage_mask(self.xc, dmw)
            tn[m] = dmt
            tp[m] = dmt
        self.tau_n = np.repeat(tn, nz_)        # cell id = i·nz + k
        self.tau_p = np.repeat(tp, nz_)
        # ---- Gate FC6: the models of picaflor's own solvers (None everywhere for Physics(): the FC1 formulas)
        _setup_models(self, self.surf, np.repeat(_damage_mask(self.xc, dmw), nz_) if dmw > 0 else None, dmt)
        self.defect_coef = None if dev.defects is None else dev.defects.cell_coefficients(
            self.xf[:-1], self.xf[1:], self.zf[:-1], self.zf[1:], n_periods, wall.flip, w_z)
        X, Z = np.meshgrid(self.xc, self.zc, indexing="ij")
        if dev.gen_fn is not None:
            self.g1 = np.asarray(dev.gen_fn(X, Z), float).ravel()
        else:
            self.g1 = np.full(self.nb, float(dev.gen))
        if self.zone_t is not None and np.any(self.zone_t != 1.0):          # Gate FC8: shading of the zone's front columns
            self.g1 = self.g1 * np.repeat(_zone_shading(self.xc, zf, self.zone_t, w_z), nz_)
        self.vol = np.outer(self.dx, self.dz).ravel()
        # ---- faces: (a, b, distance, area, kind); flux from a to b
        ii, kk = np.meshgrid(np.arange(nx), np.arange(nz_), indexing="ij")
        cid = lambda i, k: i * nz_ + k
        fa, fb, fd, fA, fk = [], [], [], [], []
        m = ii[:-1, :]; k_ = kk[:-1, :]
        fa.append(cid(m, k_).ravel()); fb.append(cid(m + 1, k_).ravel())
        fd.append((0.5 * (self.dx[m] + self.dx[m + 1])).ravel()); fA.append(self.dz[k_].ravel()); fk.append(np.zeros(m.size, int))
        m = ii[:, :-1]; k_ = kk[:, :-1]
        fa.append(cid(m, k_).ravel()); fb.append(cid(m, k_ + 1).ravel())
        fd.append((0.5 * (self.dz[k_] + self.dz[k_ + 1])).ravel()); fA.append(self.dx[m].ravel()); fk.append(np.zeros(m.size, int))
        i = np.arange(nx)
        fa.append(self.id_front); fb.append(cid(i, 0)); fd.append(0.5 * self.dz[0] * np.ones(nx)); fA.append(self.dx); fk.append(np.ones(nx, int))
        fa.append(self.id_rear); fb.append(cid(i, nz_ - 1)); fd.append(0.5 * self.dz[-1] * np.ones(nx)); fA.append(self.dx); fk.append(np.ones(nx, int))
        k = np.arange(nz_)
        if wall.kind != "mirror":
            fa.append(self.id_wall); fb.append(cid(0, k)); fd.append(0.5 * self.dx[0] * np.ones(nz_)); fA.append(self.dz); fk.append(np.ones(nz_, int))
        self.fa, self.fb = np.concatenate(fa), np.concatenate(fb)
        self.fd, self.fA, self.fk = np.concatenate(fd), np.concatenate(fA), np.concatenate(fk)
        # lateral faces of the two surfaces (nodes i, i+1)
        dl = 0.5 * (self.dx[:-1] + self.dx[1:])
        self.lat_d = dl
        for name in ("front", "rear"):
            s = self.surf[name]["sigma"]
            a, b = s[:-1], s[1:]
            self.surf[name]["sig_p"] = np.where((a > 0) & (b > 0), 0.5 * (a + b), 0.0)
            self.surf[name]["sig_n"] = np.where((a < 0) & (b < 0), 0.5 * (a + b), 0.0)
        self.state = None

    # ------------------------------------------------------------------ physics pieces
    def _pair(self, g):
        return _pair(self.dev, g)

    def _dquot(self, f, g):
        return _dquot(self.dev, f, g)

    def _bulk_rate(self, g):
        return _bulk_rate(self, g)

    #: reverse bias: below 0 V the unknown of every node is w = ln(n_min/n_min,0) (False: the behaviour before)
    reverse_bias = True
    _wfull = None                 #: w of every node during a reverse-bias solve (Gate TR6), else None

    def _bulk_r(self, g, deriv=True, w=None):
        """(R, dR/dΓ) per cell: the bulk rate and, on a device with bulk defects, their rate (:func:`_defect_rate`).
        ``w``: the reverse-bias unknown of the cells (Gate TR6)."""
        r, dr = self._bulk_r0(g, deriv, w)
        if self.defect_coef is not None:
            rd, drd = _defect_rate(self, g, w)
            r, dr = r + rd, (dr + drd if deriv else None)
        return r, dr

    def _bulk_r0(self, g, deriv=True, w=None):
        d = self.dev
        if w is not None:                                 # Gate TR6, reverse bias: every Γ, densities from w
            return _bulk_r0_below(self, g, deriv, w)
        if self.bulk is not None:
            r = self._bulk_rate(g)
            if not deriv:
                return r, None
            return r, np.where(g > 0, self._dquot(self._bulk_rate, g), 0.0)
        p, n = d.p0 + g, d.n0 + g
        tn, tp = self.tau_n, self.tau_p
        num = p * n - d.ni ** 2
        den = (p + d.ni) * tn + (n + d.ni) * tp
        r = num / den + d.ca * (p * p * n + n * n * p - (d.p0 ** 2 * d.n0 + d.n0 ** 2 * d.p0))
        dr = ((p + n) * den - num * (tn + tp)) / den ** 2 + d.ca * (4 * p * n + p * p + n * n)
        pos = g > 0                         # spec §4: bulk R only where Γ > 0
        return np.where(pos, r, 0.0), np.where(pos, dr, 0.0)

    def _ni2(self, g):
        return _ni2(self, g)

    def _skin_rate(self, name, g):
        return _skin_rate(self, name, self.surf[name], g)

    def _skin(self, name, g, w=None):
        d, s = self.dev, self.surf[name]
        if self.modern_skin:
            return _skin_rate_d(self, name, s, g, w)
        if w is None:
            p, n = d.p0 + g, d.n0 + g
            vloc = d.vt * np.log(p * n / d.ni ** 2)
        else:                                             # Gate TR6, reverse bias
            p, n, lp, ln = _rev_dens(d, g, w)
            vloc = d.vt * (lp + ln - 2 * math.log(d.ni))
        e1, e2 = np.exp(vloc / d.vt), np.exp(vloc / (2 * d.vt))
        r = s["j01"] / Q * (e1 - 1) + s["j02"] / Q * (e2 - 1) + s["gsh"] * vloc / Q
        dr = (s["j01"] / (Q * d.vt) * e1 + s["j02"] / (2 * Q * d.vt) * e2 + s["gsh"] / Q) * d.vt * (p + n) / (p * n)
        return r, dr

    def _wall_rate(self, g):
        return _wall_rate(self, g)

    def _wall_r(self, g, wv=None):
        return _wall_r_pc3d(self, g, wv)

    def _phi(self, g, psi, w=None):
        return _phi_of(self.dev, g, psi, w)

    # ------------------------------------------------------------------ residual and Jacobian
    def _contacts(self, v):
        d = self.dev
        return (0.0, -v) if d.p_type else (v, 0.0)

    def residual_jacobian(self, x, v, s):
        """Residual vector and sparse Jacobian of the finite-volume equations at the unknowns ``x`` (Γ and Ψ at every
        node, interleaved), terminal voltage ``v`` (V) and illumination ``s`` (suns)."""
        d = self.dev
        N = self.n_nodes
        g, psi = x[0::2], x[1::2]
        wf = self._wfull                                  # Gate TR6: w of every node in a reverse-bias solve
        F = np.zeros(2 * N)
        rows, cols, vals = [], [], []

        def add(r, c, val):
            rows.append(r); cols.append(c); vals.append(val)

        def sub(idx):
            return None if wf is None else wf[idx]

        # ---- face fluxes
        a, b, dd, A, kind = self.fa, self.fb, self.fd, self.fA, self.fk
        Ga, Gb, Pa, Pb = g[a], g[b], psi[a], psi[b]
        dG, dP = Gb - Ga, Pb - Pa
        if wf is None:
            pm, nm = d.p0 + 0.5 * (Ga + Gb), d.n0 + 0.5 * (Ga + Gb)
        else:                                             # the same means, the minority density from w
            P_, N_ = _rev_dens(d, g, wf)[:2]
            pm, nm = 0.5 * (P_[a] + P_[b]), 0.5 * (N_[a] + N_[b])
        if self.var_d:                                    # Gate FC6: D(Γ) at the face (mean of the two cells)
            gm = 0.5 * (Ga + Gb)
            Dn, Dp, dDn, dDp = _face_d(self, gm)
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

        # ---- surfaces: recombination, lateral sheet flow, contacts
        vp, vn = self._contacts(v)
        for name, idn in (("front", self.id_front), ("rear", self.id_rear)):
            sf = self.surf[name]
            gs, ps = g[idn], psi[idn]
            rs, drs = self._skin(name, gs, sub(idn))
            php, phn, dphp, dphn = self._phi(gs, ps, sub(idn))
            w_ = self.dx
            for eq, ph, dph, gc, sig, vc in ((0, php, dphp, sf["gc_p"], sf["sig_p"], vp), (1, phn, dphn, sf["gc_n"], sf["sig_n"], vn)):
                sign_c = 1.0 if eq == 0 else -1.0
                row = 2 * idn + eq
                # recombination (removed from both balances)
                np.add.at(F, row, -rs * w_)
                add(row, 2 * idn, -drs * w_)
                # contacts: hole  +Gc(Vp − φp)·w/q ; electron  −Gc(Vn − φn)·w/q
                if self.claws is not None and self.claws.active(0 if name == "front" else 1):   # Gate FC6
                    sf_ = 0 if name == "front" else 1
                    term = self.claws.term(sf_, eq, vc - ph, gc)[0]
                    gsl = self.claws.jacobian_slope(sf_, eq, vc - ph, gc)
                    np.add.at(F, row, sign_c * term * w_ / Q)
                    add(row, 2 * idn, -sign_c * gsl * dph * w_ / Q)
                    add(row, 2 * idn + 1, -sign_c * gsl * w_ / Q)
                else:
                    cc = sign_c * gc * (vc - ph) * w_ / Q
                    np.add.at(F, row, cc)
                    add(row, 2 * idn, -sign_c * gc * dph * w_ / Q)
                    add(row, 2 * idn + 1, -sign_c * gc * w_ / Q)
                # lateral flow between node i and i+1 with face conductance sig (S)
                flow = sig * (ph[1:] - ph[:-1]) / (Q * self.lat_d)
                np.add.at(F, row[:-1], flow)
                np.add.at(F, row[1:], -flow)
                cf = sig / (Q * self.lat_d)
                i0, i1 = idn[:-1], idn[1:]
                # d flow / d (Γ_i, Ψ_i) = −cf·dφ_i ; d flow / d (Γ_{i+1}, Ψ_{i+1}) = +cf·dφ_{i+1}
                add(2 * i0 + eq, 2 * i0, -cf * dph[:-1]); add(2 * i0 + eq, 2 * i0 + 1, -cf)
                add(2 * i0 + eq, 2 * i1, cf * dph[1:]); add(2 * i0 + eq, 2 * i1 + 1, cf)
                add(2 * i1 + eq, 2 * i1, -cf * dph[1:]); add(2 * i1 + eq, 2 * i1 + 1, -cf)
                add(2 * i1 + eq, 2 * i0, cf * dph[:-1]); add(2 * i1 + eq, 2 * i0 + 1, cf)

        # ---- wall: arrival − R_w = 0 for both carriers (the arrival terms are in the face loop)
        if self.wall.kind != "mirror":
            idw = self.id_wall
            rw, drw = self._wall_r(g[idw], sub(idw))
            for eq in (0, 1):
                np.add.at(F, 2 * idw + eq, -rw * self.dz)
                add(2 * idw + eq, 2 * idw, -drw * self.dz)
        else:                                             # unused wall nodes: pin them
            idw = self.id_wall
            F[2 * idw] = g[idw]; F[2 * idw + 1] = psi[idw]
            add(2 * idw, 2 * idw, np.ones(len(idw))); add(2 * idw + 1, 2 * idw + 1, np.ones(len(idw)))
        J = coo_matrix((np.concatenate([np.atleast_1d(v_) for v_ in vals]),
                        (np.concatenate([np.atleast_1d(r_) for r_ in rows]), np.concatenate([np.atleast_1d(c_) for c_ in cols]))),
                       shape=(2 * N, 2 * N)).tocsc()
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
        # equilibrium potential shift cancels in Ψ (excess potential)
        psi = (vp - d.vt * math.log(a + math.sqrt(a * a + ee))) if d.p_type else (vn + d.vt * math.log(a + math.sqrt(a * a + ee)))
        psi0 = (-d.vt * math.log(a + math.sqrt(a * a + 1.0))) if d.p_type else (d.vt * math.log(a + math.sqrt(a * a + 1.0)))
        x = np.zeros(2 * self.n_nodes)
        x[0::2] = gam
        x[1::2] = psi - psi0
        return x

    def solve(self, v, s=1.0, x0=None, tol=1e-12, max_iter=80):
        """Newton at contact voltage v (V) and illumination s (suns). Returns the state dict. Below 0 V
        (``reverse_bias``) the unknowns are w = ln(n_min/n_min,0) and Ψ (:func:`reverse_solve`)."""
        if v < 0.0 and self.reverse_bias:
            st = reverse_solve(self, v, s, x0, tol, max_iter,
                               lambda msg: RuntimeError(msg.replace("edge", "edge (reverse bias)")))
            self._summarise(st)
            return st
        d = self.dev
        x = self._guess(v) if x0 is None else x0.copy()
        floor = -0.5 * min(d.n0, d.p0)
        res = np.inf
        for it in range(max_iter):
            F, J = self.residual_jacobian(x, v, s)
            dx = spsolve(J, -F)
            if not np.all(np.isfinite(dx)):
                raise RuntimeError(f"edge Newton: singular step at V = {v}")
            dg, dpsi = dx[0::2], dx[1::2]
            lam = 1.0
            neg = dg < 0
            if np.any(neg):
                lam = min(lam, float(np.min(0.9 * (x[0::2][neg] - floor) / (-dg[neg] + 1e-300))))
            lam = min(lam, 2 * d.vt / max(np.max(np.abs(dpsi)), 1e-300) if np.max(np.abs(dpsi)) > 2 * d.vt else 1.0)
            lam = max(lam, 1e-6)
            x = x + lam * dx
            ref = np.maximum(np.abs(x[0::2]), min(d.n0, d.p0) * 1e-3 + 1.0)
            res = max(np.max(np.abs(dpsi)), np.max(np.abs(dg) / ref) * d.vt)
            if res < tol and lam == 1.0:
                break
        else:
            raise RuntimeError(f"edge Newton did not converge at V = {v}, s = {s} (update {res:.2e})")
        st = dict(x=x, v=v, s=s, update=res, iterations=it + 1)
        self._summarise(st)
        return st

    # ------------------------------------------------------------------ results
    def _summarise(self, st):
        d = self.dev
        x, v, s = st["x"], st["v"], st["s"]
        g = x[0::2]
        wf = st.get("w")                                  # Gate TR6: the reverse-bias unknowns of the state

        def sub(idx):
            return None if wf is None else wf[idx]
        r, _ = self._bulk_r(g[:self.nb], deriv=False, w=sub(slice(0, self.nb)))
        ids = np.arange(self.nb)
        gen_cell = s * self.g1 * self.vol
        rec_cell = r * self.vol
        rf, _ = self._skin("front", g[self.id_front], sub(self.id_front))
        rr, _ = self._skin("rear", g[self.id_rear], sub(self.id_rear))
        wall_rec = 0.0
        if self.wall.kind != "mirror":
            rw, _ = self._wall_r(g[self.id_wall], sub(self.id_wall))
            wall_rec = float(np.sum(rw * self.dz))
        # current per cm of strip depth (A/cm): q (G − R) integrated
        st["i_balance"] = Q * (gen_cell.sum() - rec_cell.sum() - np.sum(rf * self.dx) - np.sum(rr * self.dx) - wall_rec)
        # current through the contacts (holes leaving into the metal)
        vp, vn = self._contacts(v)
        i_p = 0.0
        i_n = 0.0
        for name, idn in (("front", self.id_front), ("rear", self.id_rear)):
            sf = self.surf[name]
            gs, ps = g[idn], x[1::2][idn]
            php, phn, _, _ = self._phi(gs, ps, sub(idn))
            if self.claws is not None and self.claws.active(0 if name == "front" else 1):
                sf_ = 0 if name == "front" else 1
                i_p += -np.sum(self.claws.term(sf_, 0, vp - php, sf["gc_p"])[0] * self.dx)
                i_n += np.sum(self.claws.term(sf_, 1, vn - phn, sf["gc_n"])[0] * self.dx)
            else:
                i_p += -np.sum(sf["gc_p"] * (vp - php) * self.dx)
                i_n += np.sum(sf["gc_n"] * (vn - phn) * self.dx)
        st["i_contact_p"], st["i_contact_n"] = float(i_p), float(i_n)
        # profile along x of the net current generated in each column (A/cm per cm of x)
        col = (gen_cell - rec_cell).reshape(self.nx, self.nz).sum(axis=1) * Q
        col -= Q * (rf + rr) * self.dx
        st["column_current"] = col
        st["wall_recombination"] = Q * wall_rec

    def current(self, v, s=1.0, x0=None):
        """Terminal current of the strip (A per cm of depth), positive = delivered."""
        return self.solve(v, s, x0)["i_balance"]

    def voc(self, s=1.0, v_hi=0.95, v_lo=0.0, xtol=1e-12):
        """Voltage at zero terminal current (Brent on I(V); a bracket [v_lo, v_hi] may be given)."""
        from scipy.optimize import brentq
        return brentq(lambda v: self.current(v, s), v_lo, v_hi, xtol=xtol)


# ====================================================================== the edge current
def richardson(values, ratio=2.0):
    """Three values at h, h/2, h/4 -> (extrapolated, observed order, difference of the two finest)."""
    a, b, c = values
    d1, d2 = b - a, c - b
    if abs(d2) <= 1e-13 * max(abs(c), 1e-300):       # converged to round-off
        return c, float("nan"), abs(c - b)
    if d1 == 0 or d2 == 0 or (d1 / d2) <= 0:
        return c, float("nan"), abs(c - b)
    p = math.log(abs(d1 / d2)) / math.log(ratio)
    if abs(ratio ** p - 1.0) < 1e-12:
        return c, p, abs(c - b)
    ext = c + d2 / (ratio ** p - 1.0)
    return ext, p, abs(c - b)


def edge_current(dev: EdgeDevice, wall: Wall, v, s=1.0, n_periods=1, level=0, **mesh):
    """I_e(V, s) = I(wall) − I(mirror), A per cm of edge, on one mesh level."""
    cw = EdgeCell(dev, wall, n_periods, level, **mesh)
    cm = EdgeCell(_no_zone(dev), Wall(kind="mirror", flip=wall.flip), n_periods, level, **mesh)
    return cw.current(v, s) - cm.current(v, s) * _zone_factor(cw, n_periods)


def _no_zone(dev):
    return dev if dev.zone is None else dataclasses.replace(dev, zone=None)


def _zone_factor(cell, n_periods):
    """(w_z + nW)/(nW): the mirror strip is scaled to the area of the strip with the zone (exactly 1, and not applied,
    without a zone)."""
    if cell.w_z <= 0.0:
        return 1.0
    return (cell.w_z + n_periods * cell.dev.width) / (n_periods * cell.dev.width)


@dataclass
class EdgeTable:
    """Edge current I_e(V, s) in A per cm of edge length (negative: the edge loses current), on a grid of voltages
    ``v`` (V) and illumination levels ``suns``; PCHIP in V, linear in s, like :class:`picaflor.network.UnitCellTable`."""
    v: np.ndarray
    suns: np.ndarray
    i_e: np.ndarray

    def __post_init__(self):
        self.v = np.asarray(self.v, float)
        self.suns = np.asarray(self.suns, float)
        self.i_e = np.asarray(self.i_e, float).reshape(len(self.suns), len(self.v))
        if np.any(np.diff(self.v) <= 0) or np.any(np.diff(self.suns) <= 0):
            raise ValueError("table voltages and suns must be strictly increasing")
        self._f = [PchipInterpolator(self.v, row, extrapolate=True) for row in self.i_e]
        self._d = [f.derivative() for f in self._f]

    def _weights(self, s):
        s = np.asarray(s, float)
        if len(self.suns) == 1:
            return np.zeros(s.shape, int), np.zeros(s.shape)
        k = np.clip(np.searchsorted(self.suns, s, side="right") - 1, 0, len(self.suns) - 2)
        return k, (s - self.suns[k]) / (self.suns[k + 1] - self.suns[k])

    def i_and_di(self, v, s):
        """I_e and ∂I_e/∂V for arrays v, s."""
        v = np.asarray(v, float)
        s = np.broadcast_to(np.asarray(s, float), v.shape)
        k, w = self._weights(s)
        iv, di = np.empty_like(v), np.empty_like(v)
        for kk in np.unique(k):
            m = k == kk
            if len(self.suns) == 1:
                iv[m], di[m] = self._f[0](v[m]), self._d[0](v[m])
                continue
            lo, hi = self._f[kk](v[m]), self._f[kk + 1](v[m])
            iv[m] = np.where(w[m] == 0.0, lo, (1 - w[m]) * lo + w[m] * hi)
            di[m] = (1 - w[m]) * self._d[kk](v[m]) + w[m] * self._d[kk + 1](v[m])
        return iv, di

    def __call__(self, v, s=1.0):
        return self.i_and_di(np.atleast_1d(v), s)[0]

    def fit_dark(self, v_lo=0.4, v_hi=0.7, vt=0.025693, n_grid=25):
        """J0e (A/cm) and n_e of the dark edge current, I_e = −J0e·(exp(V/(n_e·V_t)) − 1), fitted in the log of the
        magnitude over [v_lo, v_hi]. Returns (j0e, n_e, max relative residual)."""
        vv = np.linspace(v_lo, v_hi, n_grid)
        y = -self._f[0](vv)
        if np.any(y <= 0):
            raise ValueError("the dark edge current is not a loss over the fit range")
        slope, icpt = np.polyfit(vv, np.log(y), 1)
        ne = 1.0 / (slope * vt)
        j0e = math.exp(icpt)
        model = j0e * (np.exp(vv / (ne * vt)) - 1)
        return j0e, ne, float(np.max(np.abs(model / y - 1)))

    def fit_dark_window(self, width=0.2, vt=0.025693, min_points=4):
        """The fit of :meth:`fit_dark`'s model, I_e = −J0e·(exp(V/(n_e·V_t)) − 1), on the window of ``width`` V where it
        fits best. The windows [v_k, v_k + width] start at each table voltage v_k > 0 and end inside the table; each is
        fitted at the table's own nodes in it (at least ``min_points``; windows where the dark current is not a loss at
        every node are skipped), with the −1 of the model included (a straight line through log|I_e| − log(1 −
        exp(−V/(n_e V_t))), repeated until n_e changes by less than 1e-14). Returns (j0e, n_e, max relative residual,
        (v_lo, v_hi)) of the window with the smallest residual; ``ValueError`` if no window qualifies. :meth:`fit_dark`
        and its defaults are unchanged."""
        v, dark = self.v, self.i_e[0]
        best = None
        for k in range(len(v)):
            lo = v[k]
            if lo <= 0 or lo + width > v[-1] + 1e-12:
                continue
            m = (v >= lo - 1e-12) & (v <= lo + width + 1e-12)
            if m.sum() < min_points:
                continue
            vv, y = v[m], -dark[m]
            if np.any(y <= 0):
                continue
            slope, icpt = np.polyfit(vv, np.log(y), 1)
            ne = 1.0 / (slope * vt)
            for _ in range(50):
                slope, icpt = np.polyfit(vv, np.log(y) - np.log(-np.expm1(-vv / (ne * vt))), 1)
                ne_new = 1.0 / (slope * vt)
                done = abs(ne_new - ne) <= 1e-14 * abs(ne)
                ne = ne_new
                if done:
                    break
            j0e = math.exp(icpt)
            res = float(np.max(np.abs(j0e * np.expm1(vv / (ne * vt)) / y - 1)))
            if best is None or res < best[2]:
                best = (j0e, ne, res, (float(lo), float(lo + width)))
        if best is None:
            raise ValueError("no window of %g V with at least %d nodes where the dark edge current is a loss" % (width, min_points))
        return best


def edge_table_from_device(dev, wall: Wall, voltages, suns=(0.0, 1.0), n_periods=None, level=None, gen=0.0, zone=None,
                           edge_along="y", v_step=None, **mesh):
    """Compute an :class:`EdgeTable` for a picaflor device (``dev`` with ``series_r = 0`` and a uniform user generation
    ``gen`` in cm⁻³ s⁻¹ at 1 sun): I_e(V, s) = I(wall) − I(mirror) of an ``n_periods``-period strip, A per cm of edge.

    A 2D device: the cross-section of this module on the nodes ``voltages`` (``n_periods`` 4 and ``level`` 1 when not
    given); ``zone`` (an :class:`EdgeZone`) puts the edge zone between the wall and the unit-cell periods, and the mirror
    strip is then scaled to the area of the strip with the zone. The edge runs along y (across the columns of the unit
    cell); for an edge along x use :meth:`EdgeDevice.perpendicular`.

    A 3D device: the strip of :mod:`picaflor.edge3d` (:func:`picaflor.edge3d.edge_table`), with ``n_periods`` 4, ``level`` 0 and
    ``nz`` 8 when not given, on voltage nodes of step ``v_step`` (0.025 V when not given; 0 takes ``voltages`` as the
    nodes) over the range of ``voltages``; ``edge_along`` "y" (the strip runs along x) or "x" (the strip of the unit
    cell with x and y exchanged). The strip takes the device's :class:`picaflor.physics.Physics`, its surface layouts and its
    bulk defects, the damage strip of ``wall`` and the edge zone ``zone`` (uniform along the edge), as the 2D
    cross-section does."""
    d = dev.fitted()
    if d.requires_3d():
        from . import edge3d
        ed3 = edge3d.EdgeDevice3D.from_pc3d(dev, gen=gen)
        return edge3d.edge_table(ed3, wall, voltages, suns, n_periods, level, edge_along=edge_along, v_step=v_step,
                                 zone=zone, **mesh)
    if edge_along != "y":
        raise ValueError("a 2D device's edge table runs along y; for an edge along x use EdgeDevice.perpendicular() and "
                         "the functions of this module")
    n_periods = 4 if n_periods is None else n_periods
    level = 1 if level is None else level
    ed = EdgeDevice.from_pc3d(dev, gen=gen)
    if zone is not None:
        ed = dataclasses.replace(ed, zone=zone)
    cw = EdgeCell(ed, wall, n_periods, level, **mesh)
    cm = EdgeCell(_no_zone(ed), Wall(kind="mirror", flip=wall.flip), n_periods, level, **mesh)
    fac = _zone_factor(cw, n_periods)
    rows = []
    for s in suns:
        xw = xm = None
        row = []
        for v in voltages:
            sw = cw.solve(v, s, xw); sm = cm.solve(v, s, xm)
            xw, xm = sw["x"], sm["x"]
            row.append(sw["i_balance"] - sm["i_balance"] * fac)
        rows.append(row)
    return EdgeTable(voltages, suns, np.array(rows))

"""General surface layouts.

A `SurfaceLayout` describes one face as background properties plus an ordered list of features (rectangles, or
circles approximated on PC3D's sub-grid samples). Later features override earlier ones. A point (x, y) (mm) is inside
a rectangle if x0 < x ≤ x1 and y0 < y ≤ y1 — PC3D's IDelement rule (a point on a boundary belongs to the lower
region); an edge at 0 (or below) is open, so x = 0 is included.

Mapping onto solution nodes repeats PC3D's MapSurfaceParameters: 10 × 10 sub-grid samples per node cell, reflected at
the edges, values averaged. There are two kernels, each repeating the arithmetic of existing code exactly, so a PC3D
5 × 5 table expressed as a layout gives bit-identical node arrays:
- `map_nodes` — the vectorised `device.map_surface` (optics, 3D solver);
- `map_nodes_2d` — the loop of `solver2d.map_surface` (2D solver).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

N_GRID = 10
PROPS = ("contact", "sheet_rho", "trans", "haze", "spec_ref", "diff_ref", "jo1", "jo2", "gsh")
INF = float("inf")


@dataclass
class Props:
    """PC3D surface properties in the sheet units: ρc mΩ·cm² (0 = none), sheet ρ Ω/sq (signed), %, %, %, %,
    J01 fA/cm², J02 nA/cm², Gsh mS/cm²."""
    contact: float = 0.0
    sheet_rho: float = 0.0
    trans: float = 0.0
    haze: float = 0.0
    spec_ref: float = 0.0
    diff_ref: float = 0.0
    jo1: float = 0.0
    jo2: float = 0.0
    gsh: float = 0.0


@dataclass
class Rect:
    x0: float
    x1: float
    y0: float
    y1: float
    props: Props
    name: str = ""

    def contains(self, x, y):
        x0 = -INF if self.x0 <= 0 else self.x0
        y0 = -INF if self.y0 <= 0 else self.y0
        return (x > x0) & (x <= self.x1) & (y > y0) & (y <= self.y1)

    def x_extent(self):
        return max(self.x0, 0.0), self.x1

    def y_extent(self):
        return max(self.y0, 0.0), self.y1


@dataclass
class Circle:
    cx: float
    cy: float
    r: float
    props: Props
    name: str = ""

    def contains(self, x, y):
        return (x - self.cx) ** 2 + (y - self.cy) ** 2 <= self.r ** 2

    def x_extent(self):
        return self.cx - self.r, self.cx + self.r

    def y_extent(self):
        return self.cy - self.r, self.cy + self.r


@dataclass
class SurfaceLayout:
    background: Props
    features: list = field(default_factory=list)
    #: set by from_table: the PC3D column/row geometry, so Auto resolution follows MinHarmonics exactly
    table_geometry: Optional[dict] = None

    # ---------------------------------------------------------------- construction
    @classmethod
    def from_table(cls, spec, width_cm, length_cm, enable3d):
        """A PC3D 5 × 5 surface table (device.SurfaceSpec, already fitted) as a layout of up to 25 rectangles."""
        from .device import _boundaries
        cb = _boundaries(spec.col_widths, spec.col_units, width_cm)
        rb = _boundaries(spec.row_lengths, spec.row_units, length_cm)
        tabs = {p: np.asarray(getattr(spec, p), float) for p in PROPS}
        uniform_rows = all(np.all(tabs[p] == tabs[p][0:1, :]) for p in PROPS)
        rows = range(5) if (enable3d and not uniform_rows) else range(1)
        feats = []
        for r in rows:
            if len(rows) == 1:
                y0, y1 = -INF, INF
            else:
                y0 = -INF if r == 0 else rb[r - 1]
                y1 = INF if r == 4 else rb[r]
            for c in range(5):
                x0 = -INF if c == 0 else cb[c - 1]
                x1 = INF if c == 4 else cb[c]
                feats.append(Rect(x0, x1, y0, y1, Props(**{p: float(tabs[p][r, c]) for p in PROPS}),
                                  name=f"r{r + 1}c{c + 1}"))
        geom = dict(col_widths=list(spec.col_widths), col_units=list(spec.col_units),
                    row_lengths=list(spec.row_lengths), row_units=list(spec.row_units))
        return cls(background=Props(), features=feats, table_geometry=geom)

    def scaled(self, jo1=1.0, jo2=1.0, gsh=1.0):
        """Copy with the J01, the J02 and the shunt conductance of the background and of every feature multiplied by
        the factors; the other properties, the geometry and ``table_geometry`` are kept. It applies to a layout what a
        change of temperature does to the surface tables (:meth:`picaflor.device.PC3DDevice.with_temperature`)."""
        from dataclasses import replace

        def props(p):
            return replace(p, jo1=p.jo1 * jo1, jo2=p.jo2 * jo2, gsh=p.gsh * gsh)
        return replace(self, background=props(self.background),
                       features=[replace(f, props=props(f.props)) for f in self.features])

    @property
    def n_regions(self):
        return len(self.features) + (0 if self.table_geometry else 1)

    def y_dependent(self, length_mm):
        for f in self.features:
            y0, y1 = f.y_extent()
            if y0 > 0 or y1 < length_mm:
                return True
        return False

    # ---------------------------------------------------------------- lookup
    def _feature_index(self, x, y):
        fid = np.zeros(np.broadcast(x, y).shape, dtype=int)
        for k, f in enumerate(self.features):
            fid = np.where(f.contains(x, y), k + 1, fid)
        return fid

    def _table(self, prop):
        return np.array([getattr(self.background, prop)] + [getattr(f.props, prop) for f in self.features], float)

    # ---------------------------------------------------------------- kernel 1: device.map_surface
    def map_nodes(self, width_cm, length_cm, nx, ny, p_type):
        from .device import SurfaceNodes
        dx = 10 * width_cm / (nx - 1)
        dy = 10 * length_cm / (ny - 1)

        def coords(n_nodes, delta, dim_mm):
            r = np.zeros((n_nodes, N_GRID))
            for i in range(n_nodes):
                for m in range(1, N_GRID + 1):
                    v = i * delta + (m - (N_GRID + 1) / 2) * delta / N_GRID
                    if v < 0:
                        v = -v
                    if v > dim_mm:
                        v = 2 * dim_mm - v
                    r[i, m - 1] = v
            return r

        rx = coords(nx, dx, 10 * width_cm)
        ry = coords(ny, dy, 10 * length_cm)
        fid = self._feature_index(rx[:, :, None, None], ry[None, None, :, :])       # (nx, 10, ny, 10)
        g2 = N_GRID ** 2
        t = {p: self._table(p) for p in PROPS}

        def avg(vals):
            return vals.sum(axis=(1, 3))

        out = {}
        out["trans"] = avg((0.01 * t["trans"])[fid] / g2)
        out["haze"] = avg((0.01 * t["haze"])[fid] / g2)
        out["spec_ref"] = avg((0.01 * t["spec_ref"])[fid] / g2)
        out["diff_ref"] = avg((0.01 * t["diff_ref"])[fid] / g2)
        out["jo1"] = avg((1e-15 * t["jo1"])[fid] / g2)
        out["jo2"] = avg((1e-9 * t["jo2"])[fid] / g2)
        out["gsh"] = avg((0.001 * t["gsh"])[fid] / g2)
        rho = t["sheet_rho"]
        inv = np.where(rho != 0, 1 / np.where(rho != 0, rho, 1.0), 0.0)
        out["sigma"] = avg(inv[fid] / g2)
        con = t["contact"]
        gc = np.where(con > 0, 1000 / np.where(con > 0, con, 1.0), 0.0)
        to_e = (rho < 0) if p_type else (rho <= 0)
        out["gcn"] = avg(np.where(to_e, gc, 0.0)[fid] / g2)
        out["gcp"] = avg(np.where(to_e, 0.0, gc)[fid] / g2)
        return SurfaceNodes(**out)

    # ---------------------------------------------------------------- kernel 2: solver2d.map_surface
    def map_nodes_2d(self, width_cm, nx, ny, p_type):
        """(jo1, jo2, gsh, sigma, gcp, gcn) as solver2d.map_surface builds them (y-uniform layouts only)."""
        dx_mm = 10 * width_cm / (nx - 1)
        jo1 = np.zeros((nx, ny)); jo2 = np.zeros((nx, ny)); gsh = np.zeros((nx, ny))
        sig = np.zeros((nx, ny)); gcp = np.zeros((nx, ny)); gcn = np.zeros((nx, ny))
        w = 1.0 / N_GRID ** 2
        t = {p: self._table(p) for p in PROPS}
        for i in range(nx):
            for m in range(1, N_GRID + 1):
                rx = i * dx_mm + (m - (N_GRID + 1) / 2) * dx_mm / N_GRID
                if rx < 0:
                    rx = -rx
                if rx > 10 * width_cm:
                    rx = 20 * width_cm - rx
                e = int(self._feature_index(np.array(rx), np.array(0.0)))
                for _n in range(N_GRID):
                    jo1[i, :] += 1e-15 * t["jo1"][e] * w
                    jo2[i, :] += 1e-9 * t["jo2"][e] * w
                    gsh[i, :] += 1e-3 * t["gsh"][e] * w
                    if t["sheet_rho"][e] != 0:
                        sig[i, :] += (1 / t["sheet_rho"][e]) * w
                    if t["contact"][e] > 0:
                        to_electrons = t["sheet_rho"][e] < 0 if p_type else t["sheet_rho"][e] <= 0
                        if to_electrons:
                            gcn[i, :] += (1000 / t["contact"][e]) * w
                        else:
                            gcp[i, :] += (1000 / t["contact"][e]) * w
        return jo1, jo2, gsh, sig, gcp, gcn

    # ---------------------------------------------------------------- Auto resolution help
    def min_feature(self, width_mm, length_mm, axis):
        """Smallest feature extent along an axis (mm), doubled for features touching a mirror edge."""
        dim = width_mm if axis == "x" else length_mm
        out = INF
        for f in self.features:
            a, b = f.x_extent() if axis == "x" else f.y_extent()
            a, b = max(a, 0.0), min(b, dim)
            if b <= a:
                continue
            d = b - a
            if a <= 0 or b >= dim:
                d = 2 * d
            out = min(out, d)
        return out


# ====================================================================== layout check
#: Warning ranks. A contact narrower than the node spacing is
#: SERIOUS: its current crowding and contact resistance are not resolved by the nodes. Everything else is ADVISORY: an
#: edge between nodes, or a non-contact feature narrower than the spacing, only shifts where a property changes, and
#: the 10 x 10 sub-grid mapping still carries the feature's area-averaged J01, J02, Gsh and optics.
SERIOUS = "serious"
ADVISORY = "advisory"


@dataclass
class LayoutWarning:
    face: str
    feature: str
    kind: str          #: "edge between nodes" | "narrower than node spacing"
    detail: str
    severity: str = ADVISORY   #: SERIOUS | ADVISORY

    def __str__(self):
        return f"[{self.severity.upper()}] {self.face} {self.feature}: {self.kind} ({self.detail})"


def serious(warnings):
    """The SERIOUS warnings of a list from `check` / `check_device`."""
    return [w for w in warnings if w.severity == SERIOUS]


def _props_at(layout, x, y):
    k = int(layout._feature_index(np.array(x), np.array(y)))
    f = layout.background if k == 0 else layout.features[k - 1].props
    return tuple(getattr(f, p) for p in PROPS)


def _dedupe(values, tol=1e-12):
    out = []
    for v in sorted(values):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def _segments(layout, axis, dim, other, other_dim):
    """Runs of identical properties along `axis` at fixed position `other` on the other axis:
    [(start, end, props)], merged where neighbouring intervals have the same properties."""
    cuts = {0.0, dim}
    for f in layout.features:
        a, b = f.x_extent() if axis == "x" else f.y_extent()
        for e in (a, b):
            if 0 < e < dim:
                cuts.add(e)
    cuts = _dedupe(cuts)
    runs = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        mid = 0.5 * (a + b)
        pr = _props_at(layout, mid, other) if axis == "x" else _props_at(layout, other, mid)
        if runs and runs[-1][2] == pr:
            runs[-1] = (runs[-1][0], b, pr)
        else:
            runs.append((a, b, pr))
    return runs


def check(layout: SurfaceLayout, width_mm, length_mm, hx, hy=None, face="", b3d=False, tol=1e-9):
    """Warnings for property boundaries (feature edges) that fall between nodes and for features narrower than the
    node spacing (width doubled for a feature touching a mirror edge, as MinHarmonics does). A boundary between
    regions with identical properties is not a feature edge. hy: harmonics in y (3D only).
    Ranks: a contact (ρc > 0) narrower than the node spacing is SERIOUS; every other warning is ADVISORY."""
    out = []
    seen = set()
    axes = [("x", width_mm, hx, length_mm)] + ([("y", length_mm, hy, width_mm)] if (b3d and hy) else [])
    for axis, dim, h, odim in axes:
        spacing = dim / h
        # probe lines across every band of the other axis
        ocuts = {0.0, odim}
        for f in layout.features:
            a, b = f.y_extent() if axis == "x" else f.x_extent()
            for e in (a, b):
                if 0 < e < odim:
                    ocuts.add(e)
        ocuts = _dedupe(ocuts)
        for oa, ob in zip(ocuts[:-1], ocuts[1:]):
            other = 0.5 * (oa + ob)
            runs = _segments(layout, axis, dim, other, odim)
            for a, b, pr in runs:
                tag = f"{axis} {a:g}–{b:g} mm"
                for edge in (a, b):
                    if edge in (0.0, dim):
                        continue
                    k = edge / spacing
                    key = (axis, round(edge, 12), "edge")
                    if abs(k - round(k)) * spacing > tol and key not in seen:
                        seen.add(key)
                        out.append(LayoutWarning(face, tag, "edge between nodes",
                                                 f"{axis} = {edge:g} mm; nodes every {spacing:g} mm"))
                width = b - a
                if a <= 0 or b >= dim:
                    width = 2 * width
                key = (axis, round(a, 12), round(b, 12), "width")
                if width < spacing - tol and key not in seen:
                    seen.add(key)
                    contact = pr[PROPS.index("contact")] > 0
                    out.append(LayoutWarning(face, tag + (" (contact)" if contact else ""), "narrower than node spacing",
                                             f"{axis} width {width:g} mm < {spacing:g} mm",
                                             SERIOUS if contact else ADVISORY))
    for f in layout.features:
        if isinstance(f, Circle):
            out.append(LayoutWarning(face, f.name or "circle", "edge between nodes",
                                     "circle: its edge is approximated on the 10 × 10 sub-grid samples"))
            if f.props.contact > 0:
                for axis, dim, h, c in axes_c(width_mm, length_mm, hx, hy, b3d, f):
                    d = 2 * f.r * (2 if (c - f.r <= 0 or c + f.r >= dim) else 1)
                    if d < dim / h - tol:
                        out.append(LayoutWarning(face, (f.name or "circle") + " (contact)", "narrower than node spacing",
                                                 f"{axis} diameter {d:g} mm < {dim / h:g} mm", SERIOUS))
    return out


def axes_c(width_mm, length_mm, hx, hy, b3d, f):
    """(axis, dimension, harmonics, centre) of a circle for the width test (y only in 3D)."""
    return [("x", width_mm, hx, f.cx)] + ([("y", length_mm, hy, f.cy)] if (b3d and hy) else [])


def device_layouts(dev):
    """(front, rear) layouts of a fitted device: its own layouts if set, else its tables as layouts."""
    d = dev.fitted()
    f = d.front_layout or SurfaceLayout.from_table(d.front, d.width, d.length, d.enable3d)
    r = d.rear_layout or SurfaceLayout.from_table(d.rear, d.width, d.length, d.enable3d)
    return f, r


def check_device(dev):
    """Layout check of both faces of a device at its Auto (or fixed) resolution."""
    d = dev.fitted()
    hx, hy, _ = d.harmonics()
    b3d = d.requires_3d()
    f, r = device_layouts(d)
    return (check(f, d.width_mm, d.length_mm, hx, hy, "front", b3d)
            + check(r, d.width_mm, d.length_mm, hx, hy, "rear", b3d))

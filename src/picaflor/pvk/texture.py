"""Ray paths and polarisation of light on upright pyramids, for conformal layers on a textured cell.

The front of a textured cell is modelled as the upper envelope of square-based pyramids of one facet angle (54.74° for
the (111) facets of etched silicon). The layers of the top cell follow the facets and are far thinner than a pyramid, so
at each point a ray meets a planar stack at the local angle of incidence (transfer matrices of
:mod:`picaflor.pvk.optics`); between the facets the light travels as rays. A ray is followed along its specular
reflections until it leaves upwards; the part transmitted at each incidence enters the silicon, whose own optics
continue it.

Paths. The facets have five orientations (four facets and the floor), and reflections are specular, so the directions
of a ray depend only on the sequence of orientations it meets: rays are grouped by sequence into paths with weights
(:class:`Path`). On regular pyramids with (111) facets at normal incidence the paths are known in closed form
(:func:`regular_paths`): 8/9 of the rays meet two facets (54.74°, 15.79°) and 1/9 three (54.74°, 15.79°, 86.32°), all
in one plane. For other facet angles and for a random texture they come from the ray tracer (:func:`trace`).

Polarisation (:func:`path_optics`). ``"tracked"``: the field is carried as a vector for two orthogonal input
polarisations of half the power each. At a facet with outward normal n and ray direction d: s = d × n / ‖d × n‖,
p = d × s; the powers abs(E·s)² and abs(E·p)² are transmitted and absorbed with the stack's s and p values (no cross term:
the two fields are orthogonal everywhere in a planar isotropic stack); the reflected field is
r_s (E·s) s + r_p (E·p) p′ with p′ = d′ × s, d′ = d − 2 (d·n) n (Fresnel's convention: r_p = −r_s at normal incidence,
as the amplitudes of :class:`picaflor.pvk.optics.TransferMatrix`). ``"mean"``: each incidence with the mean of s and p.

Not covered: diffraction and interference between facets (pyramids far larger than the wavelength are assumed), light
at oblique incidence on the cell, the light that returns from the silicon (the silicon's own optics), layers that are
not conformal. Equations: :doc:`/perovskite/modelling/tandem`. Limitation LP30.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

__all__ = ["PyramidTexture", "Path", "regular_paths", "trace", "path_optics", "reflect_field", "THETA_111"]

#: the angle between a (111) facet and the (100) wafer surface, degrees: arctan(sqrt 2)
THETA_111 = float(np.degrees(np.arctan(np.sqrt(2.0))))
FLOOR = 4                                                       # the orientation index of the floor


@dataclass(frozen=True)
class PyramidTexture:
    """Upright pyramids under conformal layers, for :func:`picaflor.pvk.tandem.tandem_optics` (``texture=``).

    ``kind``: "regular" (a square lattice of equal pyramids that touch at their bases) or "random" (a model of a
    random texture: apex positions uniform in a periodic box, heights uniform between ``1 - height_spread`` and 1 of
    the largest, ``pyramids`` of them, sized so that their bases cover the box four times over; these are inputs of
    the model, illustrative by default). ``angle``: the facet angle in degrees (default (111) facets). ``polarisation``:
    "tracked" or "mean" (module text). ``rays``: the number of rays of the tracer (a square grid of starts; not used
    for regular (111) pyramids, whose paths are exact). ``seed``: of the random texture. ``positions``: one's own
    pyramids as rows (x, y, height) in units of the box, in place of the random draw. ``max_hits``: a ray that has met
    this many facets is counted as leaving (its share is ``Paths.unfinished``)."""
    kind: str = "regular"
    angle: float = THETA_111
    polarisation: str = "tracked"
    rays: int = 40000
    pyramids: int = 200
    height_spread: float = 0.5
    seed: int = 0
    positions: Optional[tuple] = None
    max_hits: int = 16

    def check(self):
        if self.kind not in ("regular", "random"):
            raise ValueError('PyramidTexture: kind is "regular" or "random"')
        if not (0.0 < self.angle < 80.0):
            raise ValueError("PyramidTexture: a facet angle between 0 and 80 degrees")
        if self.polarisation not in ("tracked", "mean"):
            raise ValueError('PyramidTexture: polarisation is "tracked" or "mean"')
        if self.rays < 100 or self.pyramids < 8 or not (0.0 <= self.height_spread < 1.0) or self.max_hits < 2:
            raise ValueError("PyramidTexture: rays >= 100, pyramids >= 8, 0 <= height_spread < 1, max_hits >= 2")
        return self

    @property
    def area_factor(self):
        """The facets' area per cell area, 1/cos(angle) (the square root of 3 for (111) facets)."""
        return float(1.0 / np.cos(np.radians(self.angle)))

    def normals(self):
        """The outward normals of the five orientations: facets facing +x, −x, +y, −y, and the floor."""
        s, c = np.sin(np.radians(self.angle)), np.cos(np.radians(self.angle))
        return np.array([[s, 0.0, c], [-s, 0.0, c], [0.0, s, c], [0.0, -s, c], [0.0, 0.0, 1.0]])

    def paths(self):
        """The ray paths of this texture at normal incidence (:class:`Paths`)."""
        self.check()
        if self.kind == "regular" and self.positions is None and abs(self.angle - THETA_111) < 1e-9:
            return regular_paths()
        return trace(self)


@dataclass(frozen=True)
class Path:
    """One ray path: the sequence of orientations met (indices of :meth:`PyramidTexture.normals`), its share of the
    rays, and the angles of incidence (degrees) along it."""
    sequence: tuple
    weight: float
    angles: tuple


@dataclass
class Paths:
    """The paths of a texture: ``paths`` (by falling weight), ``floor`` (the share of the rays whose first incidence
    is on the floor), ``unfinished`` (the share cut at ``max_hits``), ``rays`` (rays traced; 0 for the closed form)."""
    paths: list
    floor: float = 0.0
    unfinished: float = 0.0
    rays: int = 0
    surface: dict = field(default_factory=dict, repr=False)

    @property
    def mean_incidences(self):
        return float(sum(p.weight * len(p.sequence) for p in self.paths))


def _angles(sequence, normals):
    d = np.array([0.0, 0.0, -1.0])
    out = []
    for k in sequence:
        n = normals[k]
        c = -float(d @ n)
        if not (0.0 < c <= 1.0 + 1e-12):
            raise ValueError("picaflor.pvk.texture: a path meets a facet from behind")
        out.append(float(np.degrees(np.arccos(min(c, 1.0)))))
        d = d - 2.0 * (d @ n) * n
    return tuple(out)


def regular_paths():
    """Regular upright pyramids with (111) facets at normal incidence, in closed form: path A,
    two incidences, 8/9 of the rays; path B, three incidences, 1/9. The four facets are equivalent; the sequences are
    written for a ray that first meets the facet facing +x."""
    nr = PyramidTexture().normals()
    return Paths(paths=[Path((0, 1), 8.0 / 9.0, _angles((0, 1), nr)), Path((0, 1, 0), 1.0 / 9.0, _angles((0, 1, 0), nr))])


def _surface(tex):
    """The pyramids of the periodic unit box: rows (x, y, height), heights in units of the box."""
    t = np.tan(np.radians(tex.angle))
    if tex.positions is not None:
        pos = np.asarray(tex.positions, float).reshape(-1, 3)
    elif tex.kind == "regular":
        pos = np.array([[0.5, 0.5, 0.5 * t]])
    else:
        rng = np.random.default_rng(tex.seed)
        n, s = tex.pyramids, tex.height_spread
        u2 = 1.0 if s == 0 else (1.0 - (1.0 - s) ** 3) / (3.0 * s)           # mean of u², u uniform on [1 − s, 1]
        h_max = t / np.sqrt(n * u2)                                         # bases cover the box four times over
        pos = np.column_stack([rng.random(n), rng.random(n), h_max * (1.0 - s * rng.random(n))])
    if np.any(pos[:, 2] / t > 0.5 + 1e-12):
        raise ValueError("picaflor.pvk.texture: a pyramid's base is wider than the box")
    return pos, t


def trace(tex, chunk=2_000_000):
    """The ray paths of ``tex`` at normal incidence by geometric ray tracing (:class:`Paths`). Each pyramid is the
    intersection of four half-spaces, the surface their upper envelope over the floor z = 0, periodic in the unit box.
    Rays start on a square grid, travel along −z and are followed along specular reflections until they rise above the
    highest apex. A segment is at most half a box wide, so that the pyramids of the box and its eight neighbours hold
    every facet it can meet."""
    tex.check()
    pos, t = _surface(tex)
    nr = tex.normals()
    shifts = np.array([[i, j] for i in (-1, 0, 1) for j in (-1, 0, 1)], float)
    cx = (pos[:, 0][None, :] + shifts[:, 0][:, None]).ravel()
    cy = (pos[:, 1][None, :] + shifts[:, 1][:, None]).ravel()
    ch = np.tile(pos[:, 2], len(shifts))
    z_top = float(pos[:, 2].max())
    n = max(10, int(round(np.sqrt(tex.rays))))
    g = (np.arange(n) + 0.5) / n
    px, py = [a.ravel() for a in np.meshgrid(g, g, indexing="ij")]
    p = np.column_stack([px, py, np.full(n * n, z_top * (1.0 + 1e-9) + 1e-9)])
    d = np.tile(np.array([0.0, 0.0, -1.0]), (n * n, 1))
    code = np.zeros(n * n, np.int64)
    hits = np.zeros(n * n, np.int64)
    active = np.ones(n * n, bool)
    per = max(1, int(chunk // max(1, len(cx))))
    signs = np.array([1.0, -1.0, 1.0, -1.0])                                # facets facing +x, −x, +y, −y
    guard = 0
    while active.any():
        guard += 1
        if guard > 50 * tex.max_hits:
            raise RuntimeError("picaflor.pvk.texture: the ray tracer does not end")
        idx = np.flatnonzero(active)
        for lo in range(0, len(idx), per):
            ii = idx[lo:lo + per]
            pp, dd = p[ii], d[ii]
            lat = np.maximum(np.abs(dd[:, 0]), np.abs(dd[:, 1]))
            t_seg = np.where(lat > 0, 0.5 / np.where(lat > 0, lat, 1.0), np.inf)
            # the four planes of every pyramid along the ray: l_k(t) = a_k + b_k t <= 0 inside
            t_in = np.full((len(ii), len(cx)), -np.inf)
            t_out = np.full((len(ii), len(cx)), np.inf)
            k_in = np.zeros((len(ii), len(cx)), np.int64)
            ok = np.ones((len(ii), len(cx)), bool)
            for k in range(4):
                u = (pp[:, 0][:, None] - cx[None, :]) if k < 2 else (pp[:, 1][:, None] - cy[None, :])
                du = dd[:, 0] if k < 2 else dd[:, 1]
                a = pp[:, 2][:, None] + signs[k] * t * u - ch[None, :]
                b = (dd[:, 2] + signs[k] * t * du)[:, None] * np.ones((1, len(cx)))
                with np.errstate(divide="ignore", invalid="ignore"):
                    tk = -a / b
                neg, posb = b < 0, b > 0
                better = neg & (tk > t_in)
                t_in = np.where(better, tk, t_in)
                k_in = np.where(better, k, k_in)
                t_out = np.where(posb & (tk < t_out), tk, t_out)
                ok &= ~((b == 0) & (a > 0))
            hit = ok & (t_in < t_out) & (t_in > 1e-12) & (t_in <= t_seg[:, None] * (1.0 + 1e-12))
            t_hit = np.where(hit, t_in, np.inf)
            j = np.argmin(t_hit, axis=1)
            rows = np.arange(len(ii))
            th = t_hit[rows, j]
            kh = k_in[rows, j]
            with np.errstate(divide="ignore", invalid="ignore"):
                t_floor = np.where(dd[:, 2] < 0, -pp[:, 2] / dd[:, 2], np.inf)
            floor = (t_floor > 1e-12) & (t_floor < th) & (t_floor <= t_seg * (1.0 + 1e-12))
            th = np.where(floor, t_floor, th)
            kh = np.where(floor, FLOOR, kh)
            got = np.isfinite(th)
            # rays without a hit in this segment: leave if they are above the texture and rising, else move on
            t_move = np.where(got, th, t_seg)
            up = (~got) & (dd[:, 2] > 0) & (pp[:, 2] + np.where(np.isfinite(t_seg), t_seg, 0.0) * dd[:, 2] >= z_top)
            up |= (~got) & ~np.isfinite(t_seg) & (dd[:, 2] > 0)
            moved = pp + np.where(np.isfinite(t_move), t_move, 0.0)[:, None] * dd
            nn = nr[np.where(got, kh, 0)]
            refl = dd - 2.0 * np.sum(dd * nn, axis=1)[:, None] * nn
            dd_new = np.where(got[:, None], refl, dd)
            moved[:, :2] -= np.floor(moved[:, :2])                              # back into the box
            p[ii], d[ii] = moved, dd_new
            code[ii] = np.where(got, code[ii] * 6 + (kh + 1), code[ii])
            hits[ii] += got
            done = up | (hits[ii] >= tex.max_hits)
            if np.any((~got) & ~up & ~np.isfinite(t_seg)):
                raise RuntimeError("picaflor.pvk.texture: a ray travels straight down without meeting the texture")
            active[ii] = ~done
    total = float(n * n)
    values, counts = np.unique(code, return_counts=True)
    paths, floor_first = [], 0.0
    for v, c in zip(values, counts):
        seq = []
        while v > 0:
            seq.append(int(v % 6) - 1)
            v //= 6
        seq = tuple(seq[::-1])
        if not seq:
            raise RuntimeError("picaflor.pvk.texture: a ray met no facet")
        if seq[0] == FLOOR:
            floor_first += c / total
        paths.append(Path(seq, c / total, _angles(seq, nr)))
    paths.sort(key=lambda q: (-q.weight, q.sequence))
    unfinished = float(np.count_nonzero(hits >= tex.max_hits)) / total
    return Paths(paths=paths, floor=floor_first, unfinished=unfinished, rays=n * n,
                 surface=dict(positions=pos, tan=t))


def reflect_field(E, d, n, r_s, r_p):
    """The reflection of the field E (a complex 3-vector transverse to the direction d, or rows of them per
    wavelength) at a surface with outward normal n and amplitude coefficients r_s, r_p in Fresnel's convention
    (r_p = −r_s at normal incidence). Returns (E′, d′, abs(E·s)², abs(E·p)²): the reflected field and direction and the
    powers in s and p before the reflection."""
    d, n = np.asarray(d, float), np.asarray(n, float)
    s = np.cross(d, n)
    ns = np.linalg.norm(s)
    if ns < 1e-12:                                                   # normal incidence: any s transverse to d
        a = np.array([1.0, 0.0, 0.0]) if abs(d[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        s = np.cross(d, a)
        ns = np.linalg.norm(s)
    s = s / ns
    p_in = np.cross(d, s)
    d2 = d - 2.0 * (d @ n) * n
    p_out = np.cross(d2, s)
    E = np.asarray(E, complex)
    es, ep = E @ s, E @ p_in
    out = (np.asarray(r_s) * es)[..., None] * s + (np.asarray(r_p) * ep)[..., None] * p_out
    return out, d2, np.abs(es) ** 2, np.abs(ep) ** 2


def path_optics(paths, normals, layers, wavelengths, n_in=1.0, n_out=1.0, polarisation="tracked"):
    """The optics of conformal ``layers`` (first met by the light first) on the facets, summed over ``paths`` (a
    :class:`Paths` or a list of :class:`Path`). Returns a dict: ``R`` (the power that leaves), ``T`` (into the exit
    medium), ``A`` (layers x wavelengths), all per incident power, and ``parts``: a list of (weight per wavelength,
    TransferMatrix of one angle and polarisation) whose weighted profiles add up to the absorption profile along the
    facets' normal. ``unfinished`` paths are closed by counting what is left of the beam as leaving."""
    from .optics import TransferMatrix
    plist = paths.paths if isinstance(paths, Paths) else list(paths)
    lam = np.atleast_1d(np.asarray(wavelengths, float))
    nl, L = len(lam), len(layers)
    cache = {}

    def stack(angle):
        key = round(float(angle), 9)
        if key not in cache:
            if key == 0.0:
                tm = TransferMatrix(layers, lam, n_in=n_in, n_out=n_out)
                cache[key] = (tm, tm, tm.r, -tm.r)
            else:                                                    # the angle itself; the rounded one is only the key
                ts = TransferMatrix(layers, lam, n_in=n_in, n_out=n_out, angle=float(angle), polarisation="s")
                tp = TransferMatrix(layers, lam, n_in=n_in, n_out=n_out, angle=float(angle), polarisation="p")
                cache[key] = (ts, tp, ts.r, tp.r)
        return cache[key]

    R, T, A = np.zeros(nl), np.zeros(nl), np.zeros((L, nl))
    weights = {}                                                     # (angle, polarisation) -> weight spectrum

    def add(angle, pol, tm, w):
        nonlocal T, A
        T = T + w * tm.T
        for j in range(L):
            A[j] += w * tm.absorption(j + 1, points=128)
        key = (round(float(angle), 9), pol)
        weights[key] = weights.get(key, 0.0) + w

    for path in plist:
        d = np.array([0.0, 0.0, -1.0])
        if polarisation == "mean":
            P = np.ones(nl)
            for k, ang in zip(path.sequence, path.angles):
                ts, tp, _, _ = stack(ang)
                add(ang, "s", ts, path.weight * 0.5 * P)
                add(ang, "p", tp, path.weight * 0.5 * P)
                P = P * 0.5 * (ts.R + tp.R)
            R = R + path.weight * P
            continue
        fields = [np.tile(np.array([1.0, 0.0, 0.0], complex), (nl, 1)), np.tile(np.array([0.0, 1.0, 0.0], complex), (nl, 1))]
        for k, ang in zip(path.sequence, path.angles):
            ts, tp, rs, rp = stack(ang)
            new = []
            for E in fields:
                E2, d2, ps, pp = reflect_field(E, d, normals[k], rs, rp)
                add(ang, "s", ts, path.weight * 0.5 * ps)
                add(ang, "p", tp, path.weight * 0.5 * pp)
                new.append(E2)
            fields, d = new, d2
        R = R + path.weight * 0.5 * sum(np.sum(np.abs(E) ** 2, axis=1) for E in fields)
    parts = []
    for (ang, pol), w in sorted(weights.items()):
        ts, tp, _, _ = stack(ang)
        parts.append((w, ts if pol == "s" else tp))
    return dict(R=R, T=T, A=A, parts=parts, angles=sorted({a for a, _ in weights}))

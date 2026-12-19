"""Surface layouts of the example cells (IBC with line contacts in 2D, IBC with point contacts in 3D).

This module imports only picaflor, so the Python script exported by the interface can carry its text and run without
the interface. The cells are those of example notebook 4; the numbers are illustrative, typical-order values.
Lengths in mm unless a name ends in _um; J01 in fA/cm2.
"""
import dataclasses

import numpy as np

from picaflor.layout import Circle, Props, Rect, SurfaceLayout

LAYOUT_KINDS = {
    "ibc2d": {
        "title": "IBC, line contacts (2D)",
        "text": "Interdigitated back-contact cell. The simulated box is half a pitch wide, from the middle of a p contact "
                "(x = 0) to the middle of the neighbouring n contact (x = W); the side faces are mirror planes. "
                "Rear, from x = 0: p emitter, gap, n back-surface field (BSF). The front is a uniform n+ layer.",
        "fields": [
            {"key": "pitch_mm", "label": "Pitch", "unit": "mm", "default": 1.0, "lo": 0.1, "hi": 5.0,
             "help": "Distance between two neighbouring p contacts. The simulated cell width is half of it."},
            {"key": "emitter_fraction", "label": "Emitter fraction", "unit": "", "default": 0.6, "lo": 0.1, "hi": 0.9,
             "help": "Share of the half-pitch (from the p contact) covered by the p emitter. The rest is gap and BSF."},
            {"key": "gap_um", "label": "Gap between emitter and BSF", "unit": "µm", "default": 50.0, "lo": 5.0, "hi": 500.0,
             "help": "Width of the undiffused strip that separates the emitter from the BSF."},
            {"key": "contact_um", "label": "Contact width", "unit": "µm", "default": 100.0, "lo": 5.0, "hi": 1000.0,
             "help": "Metal width of each contact, counted over the full contact (the box holds half of it)."},
            {"key": "halo_um", "label": "Halo width", "unit": "µm", "default": 200.0, "lo": 0.0, "hi": 2000.0,
             "help": "Width of the heavily recombining region around each contact. 0 switches the halos off."},
            {"key": "jo1_front", "label": "J01 front", "unit": "fA/cm²", "default": 10.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the front n+ layer (ideality 1)."},
            {"key": "jo1_emitter", "label": "J01 emitter", "unit": "fA/cm²", "default": 20.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the passivated rear p emitter."},
            {"key": "jo1_bsf", "label": "J01 BSF", "unit": "fA/cm²", "default": 20.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the passivated rear n back-surface field."},
            {"key": "jo1_gap", "label": "J01 gap", "unit": "fA/cm²", "default": 5.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the undiffused gap."},
            {"key": "jo1_contact", "label": "J01 under contacts", "unit": "fA/cm²", "default": 400.0, "lo": 0.0, "hi": 1e7,
             "help": "Recombination current under the metal."},
            {"key": "jo1_halo", "label": "J01 halo", "unit": "fA/cm²", "default": 80.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current in the halo around each contact."},
        ],
    },
    "ibc3d": {
        "title": "IBC, point contacts (3D)",
        "text": "The same cell with point contacts: the simulated box is a quarter of the lattice cell, a square of side "
                "half a pitch. A p point contact sits at the corner (0, 0) and an n point contact at the opposite corner "
                "(W, L); a circle on a corner is a quarter circle in the box and a full circle once mirrored. The stripes "
                "of emitter, gap and BSF run along x as in the 2D cell. A 3D solve takes longer than 2D; raise the resolution with care.",
        "fields": [
            {"key": "pitch_mm", "label": "Lattice pitch", "unit": "mm", "default": 1.0, "lo": 0.2, "hi": 3.0,
             "help": "Spacing of the contact lattice. The box is half of it on each side."},
            {"key": "emitter_fraction", "label": "Emitter fraction", "unit": "", "default": 0.6, "lo": 0.1, "hi": 0.9,
             "help": "Share of the half-pitch (along x from the p corner) covered by the p emitter stripe."},
            {"key": "gap_um", "label": "Gap between emitter and BSF", "unit": "µm", "default": 50.0, "lo": 5.0, "hi": 500.0,
             "help": "Width of the undiffused strip between the emitter and the BSF stripes."},
            {"key": "radius_um", "label": "Contact radius", "unit": "µm", "default": 60.0, "lo": 5.0, "hi": 500.0,
             "help": "Radius of the circular point contacts."},
            {"key": "jo1_front", "label": "J01 front", "unit": "fA/cm²", "default": 10.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the front n+ layer (ideality 1)."},
            {"key": "jo1_emitter", "label": "J01 emitter", "unit": "fA/cm²", "default": 20.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the passivated rear p emitter."},
            {"key": "jo1_bsf", "label": "J01 BSF", "unit": "fA/cm²", "default": 20.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the passivated rear n back-surface field."},
            {"key": "jo1_gap", "label": "J01 gap", "unit": "fA/cm²", "default": 5.0, "lo": 0.0, "hi": 1e6,
             "help": "Recombination current of the undiffused gap."},
            {"key": "jo1_contact", "label": "J01 under contacts", "unit": "fA/cm²", "default": 400.0, "lo": 0.0, "hi": 1e7,
             "help": "Recombination current under the metal points."},
        ],
    },
}


def default_params(kind):
    return {f["key"]: f["default"] for f in LAYOUT_KINDS[kind]["fields"]}


def _region_props(p):
    fsf = Props(sheet_rho=-150.0, trans=97.0, haze=80.0, spec_ref=50.0, diff_ref=92.0, jo1=p["jo1_front"])
    emitter = Props(sheet_rho=100.0, haze=20.0, spec_ref=90.0, diff_ref=95.0, jo1=p["jo1_emitter"])
    gap = Props(sheet_rho=0.0, haze=20.0, spec_ref=90.0, diff_ref=95.0, jo1=p["jo1_gap"])
    bsf = Props(sheet_rho=-60.0, haze=20.0, spec_ref=90.0, diff_ref=95.0, jo1=p["jo1_bsf"])
    return fsf, emitter, gap, bsf


def _contact(base, jo1):
    return dataclasses.replace(base, contact=1.0, jo1=jo1, haze=80.0, spec_ref=70.0, diff_ref=70.0)


def ibc2d_layouts(p, length_mm):
    """Front and rear layouts of the half-pitch IBC unit cell: p contact centred at x = 0, n contact at x = W."""
    W = p["pitch_mm"] / 2
    fsf, emitter, gap, bsf = _region_props(p)
    e_end = p["emitter_fraction"] * W
    g = p["gap_um"] / 1000
    c, h = p["contact_um"] / 2000, p["halo_um"] / 2000
    feats = [Rect(0.0, e_end, 0.0, length_mm, emitter, "emitter"),
             Rect(e_end, e_end + g, 0.0, length_mm, gap, "gap"),
             Rect(e_end + g, W, 0.0, length_mm, bsf, "BSF")]
    if h > 0:
        feats += [Rect(0.0, h, 0.0, length_mm, dataclasses.replace(emitter, jo1=p["jo1_halo"]), "p halo"),
                  Rect(W - h, W, 0.0, length_mm, dataclasses.replace(bsf, jo1=p["jo1_halo"]), "n halo")]
    feats += [Rect(0.0, c, 0.0, length_mm, _contact(emitter, p["jo1_contact"]), "p contact"),
              Rect(W - c, W, 0.0, length_mm, _contact(bsf, p["jo1_contact"]), "n contact")]
    return SurfaceLayout(background=fsf), SurfaceLayout(background=gap, features=feats)


def ibc3d_layouts(p):
    """Front and rear layouts of the square IBC point-contact box (side W = L = half the pitch)."""
    W = L = p["pitch_mm"] / 2
    fsf, emitter, gap, bsf = _region_props(p)
    e_end = p["emitter_fraction"] * W
    g = p["gap_um"] / 1000
    r = p["radius_um"] / 1000
    feats = [Rect(0.0, e_end, 0.0, L, emitter, "emitter"),
             Rect(e_end, e_end + g, 0.0, L, gap, "gap"),
             Rect(e_end + g, W, 0.0, L, bsf, "BSF"),
             Circle(0.0, 0.0, r, _contact(emitter, p["jo1_contact"]), "p point"),
             Circle(W, L, r, _contact(bsf, p["jo1_contact"]), "n point")]
    return SurfaceLayout(background=fsf), SurfaceLayout(background=gap, features=feats)


# ---------------------------------------------------------------- the free layout (Gate G40): features written by the user
PROPS_FIELDS = ("contact", "sheet_rho", "trans", "haze", "spec_ref", "diff_ref", "jo1", "jo2", "gsh")


def _props(d):
    return Props(**{k: float(d.get(k, 0.0)) for k in PROPS_FIELDS})


def free_layouts(spec):
    """``(front, rear)`` ``SurfaceLayout``s of a checked free layout: background and features exactly as written."""
    out = []
    for side in ("front", "rear"):
        face = spec[side]
        feats = []
        for f in face["features"]:
            if f["shape"] == "circle":
                feats.append(Circle(float(f["cx"]), float(f["cy"]), float(f["r"]), _props(f["props"]), f.get("name", "")))
            else:
                feats.append(Rect(float(f["x0"]), float(f["x1"]), float(f["y0"]), float(f["y1"]), _props(f["props"]), f.get("name", "")))
        out.append(SurfaceLayout(background=_props(face["background"]), features=feats))
    return tuple(out)


def free_is_3d(spec):
    """A free layout needs the 3D cell when a feature does not span the whole length (a circle never does)."""
    L = float(spec["length_mm"])
    for side in ("front", "rear"):
        for f in spec[side]["features"]:
            if f["shape"] == "circle" or float(f["y0"]) > 0.0 or float(f["y1"]) < L:
                return True
    return False


def spec_of_layouts(front, rear, width_mm, length_mm):
    """The free-layout description of two ``SurfaceLayout``s (the inverse of ``free_layouts``)."""
    def props(pr):
        return {k: float(getattr(pr, k)) for k in PROPS_FIELDS}

    def cl(v, hi):                       # the engine's open edges (±inf) as the cell's own: an edge at 0 or below is open
        return 0.0 if v <= 0.0 else (float(hi) if v >= hi else float(v))

    def face(lay):
        feats = []
        for f in lay.features:
            if isinstance(f, Circle):
                feats.append({"shape": "circle", "name": f.name, "cx": float(f.cx), "cy": float(f.cy), "r": float(f.r), "props": props(f.props)})
            else:
                feats.append({"shape": "rect", "name": f.name, "x0": cl(f.x0, width_mm), "x1": cl(f.x1, width_mm), "y0": cl(f.y0, length_mm),
                              "y1": cl(f.y1, length_mm),
                              "props": props(f.props)})
        return {"background": props(lay.background), "features": feats}
    return {"width_mm": float(width_mm), "length_mm": float(length_mm), "front": face(front), "rear": face(rear)}


def apply_layout(dev, kind, p):
    """The device ``dev`` with the surface layouts of kind ``kind`` and parameters ``p`` (dict as in default_params; for the
    kind "free", the checked free layout)."""
    if kind == "free":
        front, rear = free_layouts(p)
        if free_is_3d(p):
            return dataclasses.replace(dev.expand_3d(), width_mm=float(p["width_mm"]), length_mm=float(p["length_mm"]),
                                       front_layout=front, rear_layout=rear)
        return dataclasses.replace(dev, width_mm=float(p["width_mm"]), length_mm=float(p["length_mm"]), front_layout=front, rear_layout=rear)
    if kind == "ibc2d":
        front, rear = ibc2d_layouts(p, dev.length_mm)
        return dataclasses.replace(dev, width_mm=p["pitch_mm"] / 2, front_layout=front, rear_layout=rear)
    if kind == "ibc3d":
        W = p["pitch_mm"] / 2
        front, rear = ibc3d_layouts(p)
        base = dev.expand_3d()
        return dataclasses.replace(base, width_mm=W, length_mm=W, front_layout=front, rear_layout=rear)
    raise ValueError("unknown layout kind %r" % (kind,))


# ---------------------------------------------------------------- the IBC cells as 5 x 5 region tables (the examples of the interface)
TABLE_KEYS = ("contact", "sheet_rho", "trans", "haze", "spec_ref", "diff_ref", "jo1", "jo2", "gsh")


def _surface_from_props(spec, widths, props, row_lengths=None):
    """``spec`` with column widths (mm) and, for each of the 5 columns, the properties of one region type (a list of 5
    ``Props``, used for every row), or a 5 x 5 list of lists of ``Props`` ([row][column]) with ``row_lengths`` (mm)."""
    grid = props if isinstance(props[0], (list, tuple)) else [list(props)] * 5
    arr = {}
    for k in TABLE_KEYS:
        a = np.array(getattr(spec, k), dtype=float, copy=True)
        for j in range(5):
            for i in range(5):
                a[j, i] = getattr(grid[j][i], k)
        arr[k] = a
    extra = {} if row_lengths is None else {"row_lengths": list(row_lengths), "row_units": ["mm"] * 5}
    return dataclasses.replace(spec, col_widths=list(widths), col_units=["mm"] * 5, **extra, **arr)


def ibc2d_table_device(dev, p):
    """The IBC half-pitch cell as five columns on the rear (p contact, emitter, gap, BSF, n contact) and a uniform front.
    The halos of the layout cell need seven stripes and are not part of this version."""
    W = p["pitch_mm"] / 2
    fsf, emitter, gap, bsf = _region_props(p)
    c, e_end, g = p["contact_um"] / 2000, p["emitter_fraction"] * W, p["gap_um"] / 1000
    rear = [_contact(emitter, p["jo1_contact"]), emitter, gap, bsf, _contact(bsf, p["jo1_contact"])]
    return dataclasses.replace(
        dev, width_mm=W,
        front=_surface_from_props(dev.front, [W / 5] * 5, [fsf] * 5),
        rear=_surface_from_props(dev.rear, [c, e_end - c, g, W - e_end - g - c, c], rear))


def ibc3d_table_device(dev, p):
    """The IBC point-contact cell (a quarter lattice cell, side W = L) as 5 x 5 regions on the rear. A round contact
    of radius r is a square region of equal area (side r*sqrt(pi)/2); the stripes of emitter, gap and BSF run along x."""
    W = L = p["pitch_mm"] / 2
    fsf, emitter, gap, bsf = _region_props(p)
    e_end, g = p["emitter_fraction"] * W, p["gap_um"] / 1000
    s = p["radius_um"] / 1000 * np.sqrt(np.pi) / 2
    cols = [emitter, emitter, gap, bsf, bsf]
    grid = [list(cols) for _ in range(5)]
    grid[0][0] = _contact(emitter, p["jo1_contact"])
    grid[4][4] = _contact(bsf, p["jo1_contact"])
    widths = [s, e_end - s, g, W - e_end - g - s, s]
    rows = [s] + [(L - 2 * s) / 3] * 3 + [s]
    base = dev.expand_3d()
    return dataclasses.replace(
        base, enable3d=True, width_mm=W, length_mm=L,
        front=_surface_from_props(base.front, [W / 5] * 5, [[fsf] * 5] * 5, [L / 5] * 5),
        rear=_surface_from_props(base.rear, widths, grid, rows))

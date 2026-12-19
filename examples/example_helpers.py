"""Small helpers for the picaflor example notebooks: chart style, parameter tables and a few standard plots.

Nothing here does physics - every simulation call in the notebooks goes to the `picaflor` package itself.
These functions only format a device's parameters as tables and draw the results.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np


# ------------------------------------------------------------------ locating the project
def project_root() -> Path:
    """The picaflor folder (the one holding `src/picaflor` and `examples/`), found by walking up from the current folder.
    If picaflor is not installed (`pip install -e .`), its `src` folder is put on the import path."""
    here = Path.cwd().resolve()
    for p in [here, *here.parents]:
        if (p / "src" / "picaflor").is_dir():
            try:
                import picaflor  # noqa: F401
            except ImportError:
                sys.path.insert(0, str(p / "src"))
            return p
    raise FileNotFoundError("Run the notebook from inside the picaflor folder (e.g. picaflor/examples).")


# ------------------------------------------------------------------ chart style
#: Tableau 10 (matplotlib's "tab10"), in its standard order
SERIES = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"]
INK = "black"
CMAP = "gist_earth"             #: colour map for maps and other colour-scaled figures


def apply_style():
    """Publication style: Arial, 12-16 pt text, black frame on all four sides with inward ticks on every side,
    Tableau colours, gist_earth colour map, no grid; vector exports keep text editable (TrueType fonts)."""
    import matplotlib as mpl
    from cycler import cycler
    mpl.rcParams.update({
        # text: Arial (Liberation Sans and Helvetica are metric-identical fall-backs); maths in the same font
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"],
        "mathtext.fontset": "custom", "mathtext.rm": "sans", "mathtext.it": "sans:italic", "mathtext.bf": "sans:bold",
        "mathtext.sf": "sans", "mathtext.cal": "sans:italic",
        "mathtext.default": "regular",
        "font.size": 12, "axes.labelsize": 14, "axes.titlesize": 14, "axes.titleweight": "normal",
        "xtick.labelsize": 12, "ytick.labelsize": 12, "legend.fontsize": 12, "figure.titlesize": 16,
        # frame: black, solid, all four sides
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "axes.edgecolor": INK, "axes.linewidth": 1.0, "axes.labelcolor": INK, "axes.titlecolor": INK,
        "axes.spines.top": True, "axes.spines.right": True, "axes.grid": False, "axes.titlepad": 8,
        # ticks: inward, on all four sides, with minor ticks
        "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
        "xtick.major.size": 5, "ytick.major.size": 5, "xtick.minor.size": 2.5, "ytick.minor.size": 2.5,
        "xtick.major.width": 1.0, "ytick.major.width": 1.0, "xtick.minor.width": 0.8, "ytick.minor.width": 0.8,
        "xtick.minor.visible": True, "ytick.minor.visible": True, "xtick.color": INK, "ytick.color": INK,
        # data
        "axes.prop_cycle": cycler(color=SERIES), "lines.linewidth": 1.8, "lines.markersize": 6,
        "image.cmap": CMAP, "legend.frameon": False, "legend.handlelength": 1.8,
        # output: 300 dpi bitmaps, editable text in PDF/EPS/SVG
        "figure.dpi": 110, "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42, "ps.fonttype": 42,
        "svg.fonttype": "none",
    })


def panel_labels(axes, start="a"):
    """Bold lower-case panel letters (a, b, c, ...) at the top left of each axes, outside the frame."""
    for k, ax in enumerate(np.ravel(axes)):
        ax.text(-0.02, 1.02, chr(ord(start) + k), transform=ax.transAxes, fontsize=16, fontweight="bold",
                ha="right", va="bottom")


def save_figure(fig, path):
    """Save a figure for a manuscript: PDF/SVG keep text editable, PNG/TIFF at 300 dpi (set by apply_style)."""
    fig.savefig(path)


# ------------------------------------------------------------------ parameter tables
def bulk_table(dev):
    """The Device- and Recombination-sheet scalars, with units and meaning, as a pandas DataFrame."""
    import pandas as pd
    from picaflor.units import Q
    e = dev.eq
    rho = dev.vt / (Q * (e.p0 * dev.dp + e.n0 * dev.dn))            # MapInputParameters / ResetElectrical
    minority = "electrons" if dev.p_type else "holes"
    tau_min = dev.tau_n if dev.p_type else dev.tau_p
    d_min = dev.dn if dev.p_type else dev.dp
    rows = [
        ("width_mm", "W", dev.width_mm, "mm", "Width of the simulated unit cell (x). x = 0 and x = W are mirror planes, "
                                              "so a finger drawn at x = 0 repeats with a pitch of 2W."),
        ("length_mm", "L", dev.length_mm, "mm", "Length along y; only used in 3D (2D cells are uniform along y)."),
        ("height_um", "H", dev.height_um, "µm", "Wafer thickness (z, from the front surface down)."),
        ("temperature_c", "T", dev.temperature_c, "°C", "Sets the thermal voltage Vt = kT/q."),
        ("doping", "N", dev.doping, "cm⁻³", "Bulk doping. Sign = type: N ≥ 0 is p-type, N < 0 is n-type."),
        ("ni", "ni", dev.ni, "cm⁻³", "Intrinsic carrier density (an input, not computed)."),
        ("si_diffusivities", "Si model", dev.si_diffusivities, "", "True: Dn, Dp from PC1D's Si mobility model at this "
                                                                    "doping and T; False: the entered Dn, Dp."),
        ("dn", "Dn", dev.dn, "cm²/s", "Electron diffusivity used by the solver."),
        ("dp", "Dp", dev.dp, "cm²/s", "Hole diffusivity used by the solver."),
        ("tau_n", "τn", dev.tau_n * 1e6, "µs", "SRH electron lifetime (mid-gap trap)."),
        ("tau_p", "τp", dev.tau_p * 1e6, "µs", "SRH hole lifetime (mid-gap trap)."),
        ("ca", "Ca", dev.ca, "cm⁶/s", "Auger coefficient: R_Auger = Ca·(p²n + n²p − equilibrium)."),
        ("series_r", "Rs", dev.series_r, "Ω·cm²", "External series resistance (busbars, finger length, ... "
                                                   "anything outside the unit cell)."),
        ("(derived)", "ρ", rho, "Ω·cm", "Base resistivity from N, Dn, Dp."),
        ("(derived)", f"L_{minority[0]}", 1e4 * math.sqrt(d_min * tau_min), "µm",
         f"Minority-carrier ({minority}) SRH diffusion length √(D·τ)."),
    ]
    fmt = lambda v: str(v) if isinstance(v, (bool, np.bool_)) else f"{float(v):.4g}"
    rows = [(f, sym, fmt(v), u, m) for f, sym, v, u, m in rows]
    return pd.DataFrame(rows, columns=["picaflor field", "symbol", "value", "unit", "meaning"]).set_index("picaflor field")


SURFACE_ROWS = [
    ("width", "mm", "Column width; the unit row tells how it was entered (% of W, mm, or 'fit mm' = share of the "
                    "width left over)."),
    ("contact", "mΩ·cm²", "Contact resistivity of metal on this region; 0 = no metal."),
    ("sheet_rho", "Ω/sq", "Sheet resistance of the diffused layer. Sign = layer type: < 0 n-type (conducts electrons), "
                          "> 0 p-type (holes); 0 = undiffused, no lateral conduction. A contact on a layer collects "
                          "that layer's carrier."),
    ("jo1", "fA/cm²", "Saturation current density with ideality 1 (recombination in the layer and at its surface)."),
    ("jo2", "nA/cm²", "Saturation current density with ideality 2 (e.g. edge or depletion recombination)."),
    ("gsh", "mS/cm²", "Shunt conductance through this region."),
    ("trans", "%", "Area transmission: share of incident light that enters here (0 under opaque metal). "
                   "Multiplied by the spectral transmission table."),
    ("haze", "%", "Share of the light passing or reflecting here that is scattered into a Lambertian (diffuse) "
                  "distribution; the rest stays specular."),
    ("spec_ref", "%", "Internal reflectance for light that stays specular when it reaches this region from inside."),
    ("diff_ref", "%", "Internal reflectance for light that is scattered (diffuse) at this region."),
]


def surface_table(dev, side):
    """One surface (front or rear), row 1 of each table (the row a 2D layout uses), after 'fit mm' resizing."""
    import pandas as pd
    s = getattr(dev.fitted(), side)
    raw = getattr(dev, side)
    data = {}
    for k in range(5):
        col = [f"{s.col_widths[k]:.4g} mm" if raw.col_units[k] != "%" else f"{raw.col_widths[k]:.4g} % "
               f"(= {raw.col_widths[k] * dev.width_mm / 100:.4g} mm)"]
        if raw.col_units[k] == "fit mm":
            col[0] = f"{s.col_widths[k]:.4g} mm (fit)"
        for name, _, _ in SURFACE_ROWS[1:]:
            col.append(float(np.asarray(getattr(s, name))[0, k]))
        data[f"column {k + 1}"] = col
    df = pd.DataFrame(data, index=[f"{n} [{u}]" for n, u, _ in SURFACE_ROWS])
    return df


def surface_glossary():
    import pandas as pd
    return pd.DataFrame([(n, u, m) for n, u, m in SURFACE_ROWS], columns=["row", "unit", "meaning"]).set_index("row")


# ------------------------------------------------------------------ plots
def _region_edges(dev, side):
    s = getattr(dev.fitted(), side)
    edges, x = [0.0], 0.0
    for w, u in zip(s.col_widths, s.col_units):
        x += w * dev.width_mm / 100 if u == "%" else w
        edges.append(x)
    return edges


def _row_edges(dev, side):
    s = getattr(dev.fitted(), side)
    edges, y = [0.0], 0.0
    for w, u in zip(s.row_lengths, s.row_units):
        y += w * dev.length_mm / 100 if u == "%" else w
        edges.append(y)
    return edges


def draw_surface_map(dev, side, ax=None, title=None, unfold=False):
    """Top view of one surface's 5 x 5 regions (3D layout): colour = layer type from the sheet-resistance sign,
    hatched dark cells = metal contacts. Row 1 starts at y = 0, column 1 at x = 0; both are mirror planes.
    unfold=True also draws the mirror images across x = 0 and y = 0, so that contacts cut by the mirror planes
    appear whole; the simulated unit cell is then outlined in black."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle
    if ax is None:
        _, ax = plt.subplots(figsize=(7.5, 5.5) if not unfold else (8, 6))
    s = getattr(dev.fitted(), side)
    xe = [1000 * v for v in _region_edges(dev, side)]
    ye = [1000 * v for v in _row_edges(dev, side)]
    rho = np.asarray(s.sheet_rho, float)
    con = np.asarray(s.contact, float)
    colours = {"n": SERIES[0], "p": SERIES[1], "u": "#c7c7c7"}
    W, L = 1000 * dev.width_mm, 1000 * dev.length_mm
    images = [(1, 1), (-1, 1), (1, -1), (-1, -1)] if unfold else [(1, 1)]
    for sx, sy in images:
        for r in range(5):
            for c in range(5):
                if xe[c + 1] <= xe[c] or ye[r + 1] <= ye[r]:
                    continue
                x0, x1 = sorted((sx * xe[c], sx * xe[c + 1]))
                y0, y1 = sorted((sy * ye[r], sy * ye[r + 1]))
                kind = "n" if rho[r, c] < 0 else ("p" if rho[r, c] > 0 else "u")
                ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=colours[kind], edgecolor="none"))
                if con[r, c] > 0:
                    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor="#404040", edgecolor="white",
                                           linewidth=0.8, hatch="///"))
    if unfold:
        ax.add_patch(Rectangle((0, 0), W, L, facecolor="none", edgecolor=INK, linewidth=2.2))
        ax.text(W / 2, L * 0.5, "simulated\nunit cell", ha="center", va="center", fontsize=12, color="white",
                fontweight="bold")
        ax.set_xlim(-W, W)
        ax.set_ylim(-L, L)
    else:
        ax.set_xlim(0, W)
        ax.set_ylim(0, L)
    ax.set_aspect("equal")
    ax.set_xlabel("$\\mathit{x}$ (µm)")
    ax.set_ylabel("$\\mathit{y}$ (µm)")
    ax.set_title(title or f"{side.capitalize()} surface, top view")
    ax.legend(handles=[Patch(facecolor=SERIES[0], label="n$^+$ layer"), Patch(facecolor=SERIES[1], label="p$^+$ layer"),
                       Patch(facecolor="#c7c7c7", label="undiffused"),
                       Patch(facecolor="#404040", hatch="///", edgecolor="white", label="metal contact")],
              loc="upper left", bbox_to_anchor=(1.02, 1.0))
    return ax


def surface_field_map(ax, dev, field, title, log=True, label=None):
    """A surface quantity on the (x, y) nodes, e.g. Γ at the rear surface of a 3D solution (gist_earth)."""
    from matplotlib.colors import LogNorm
    nx, ny = field.shape
    x = np.linspace(0, dev.width_mm * 1000, nx)
    y = np.linspace(0, dev.length_mm * 1000, ny)
    norm = LogNorm(vmin=float(field.min()), vmax=float(field.max())) if log else None
    m = ax.pcolormesh(x, y, field.T, shading="gouraud", cmap=CMAP, norm=norm, rasterized=True)
    ax.set_aspect("equal")
    ax.set_xlabel("$\\mathit{x}$ (µm)")
    ax.set_ylabel("$\\mathit{y}$ (µm)")
    ax.tick_params(which="both", color="white")
    ax.set_title(title)
    return m


def draw_layout(dev, ax=None, title="Unit cell cross-section (2D, row 1)"):
    """Sketch of the cell: wafer, the five regions of each surface coloured by layer type, metal contacts."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 3.4))
    W, H = dev.width_mm * 1000, dev.height_um
    t = 0.07 * H
    ax.add_patch(Rectangle((0, 0), W, H, facecolor="#eeeeee", edgecolor="none"))
    mant, expo = f"{abs(dev.doping):.1e}".split("e")
    ax.text(W / 2, H / 2, f"{'p' if dev.p_type else 'n'}-type wafer, $|\\mathit{{N}}|$ = {float(mant):g}$\\times$10$^{{{int(expo)}}}$"
            f" cm$^{{-3}}$, {H:.0f} µm", ha="center", va="center", color=INK, fontsize=12)
    used = set()
    for side, z0, zm in (("front", -t, -2.2 * t), ("rear", H, H + t)):
        s = getattr(dev.fitted(), side)
        edges = _region_edges(dev, side)
        for k in range(5):
            x0, x1 = edges[k] * 1000, edges[k + 1] * 1000
            if x1 <= x0:
                continue
            rho = float(np.asarray(s.sheet_rho)[0, k])
            kind = "n$^+$ layer" if rho < 0 else ("p$^+$ layer" if rho > 0 else "undiffused")
            color = {"n$^+$ layer": SERIES[0], "p$^+$ layer": SERIES[1], "undiffused": "#c7c7c7"}[kind]
            ax.add_patch(Rectangle((x0, z0), x1 - x0, t, facecolor=color, edgecolor="white", linewidth=1,
                                   label=None if kind in used else kind))
            used.add(kind)
            if float(np.asarray(s.contact)[0, k]) > 0:
                ax.add_patch(Rectangle((x0, zm), x1 - x0, 1.2 * t, facecolor="#404040", edgecolor="white", linewidth=1,
                                       label=None if "metal" in used else "metal contact"))
                used.add("metal")
    ax.set_xlim(-0.01 * W, 1.01 * W)
    ax.set_ylim(H + 2.6 * t, -2.6 * t)
    ax.set_xlabel("$\\mathit{x}$ (µm); mirror planes at $\\mathit{x}$ = 0 and $\\mathit{x}$ = $\\mathit{W}$")
    ax.set_ylabel("$\\mathit{z}$ (µm)")
    ax.set_title(title)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
    return ax


def _layout_kind(props):
    """Layer type of a layout region from the sign of its sheet resistance."""
    rho = props.sheet_rho
    return "n$^+$ layer" if rho < 0 else ("p$^+$ layer" if rho > 0 else "undiffused")


_KIND_COLOR = {"n$^+$ layer": SERIES[0], "p$^+$ layer": SERIES[1], "undiffused": "#c7c7c7"}


def _layout_runs(layout, width_mm, y_mm):
    """Runs (x0, x1, props) of a SurfaceLayout along x at height y (mm), merged where the properties repeat."""
    from picaflor.layout import _segments
    out = []
    for a, b, _ in _segments(layout, "x", width_mm, y_mm, None):
        k = int(layout._feature_index(np.array(0.5 * (a + b)), np.array(y_mm)))
        out.append((a, b, layout.background if k == 0 else layout.features[k - 1].props))
    return out


def draw_layout_2d(dev, ax=None, title="Unit cell cross-section (2D layouts)", y_mm=None):
    """Like `draw_layout`, for a device whose surfaces are `picaflor.layout.SurfaceLayout` objects (Phase E): the
    regions along x at height y (default: mid-length), coloured by layer type, with the metal contacts and the J01 of
    each region written under it."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    from picaflor.layout import device_layouts
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 3.6))
    d = dev.fitted()
    W, H = d.width_mm * 1000, d.height_um
    y = d.length_mm / 2 if y_mm is None else y_mm
    t = 0.07 * H
    ax.add_patch(Rectangle((0, 0), W, H, facecolor="#eeeeee", edgecolor="none"))
    mant, expo = f"{abs(d.doping):.1e}".split("e")
    ax.text(W / 2, H / 2, f"{'p' if d.p_type else 'n'}-type wafer, $|\\mathit{{N}}|$ = {float(mant):g}$\\times$10$^{{{int(expo)}}}$"
            f" cm$^{{-3}}$, {H:.0f} µm", ha="center", va="center", color=INK, fontsize=12)
    used = set()
    for layout, z0, zm, ztxt in ((device_layouts(d)[0], -t, -2.2 * t, -3.1 * t),
                                 (device_layouts(d)[1], H, H + t, H + 3.0 * t)):
        for a, b, pr in _layout_runs(layout, d.width_mm, y):
            x0, x1 = a * 1000, b * 1000
            kind = _layout_kind(pr)
            ax.add_patch(Rectangle((x0, z0), x1 - x0, t, facecolor=_KIND_COLOR[kind], edgecolor="white", linewidth=1,
                                   label=None if kind in used else kind))
            used.add(kind)
            if pr.contact > 0:
                ax.add_patch(Rectangle((x0, zm), x1 - x0, 1.2 * t, facecolor="#404040", edgecolor="white",
                                       linewidth=1, label=None if "metal" in used else "metal contact"))
                used.add("metal")
            if x1 - x0 > 0.06 * W:
                ax.text(0.5 * (x0 + x1), ztxt, f"{pr.jo1:g}", ha="center", va="center", fontsize=9, color="#555555")
    ax.plot([], [], " ", label="numbers: J$_{01}$ (fA cm$^{-2}$)")
    ax.set_xlim(-0.01 * W, 1.01 * W)
    ax.set_ylim(H + 3.8 * t, -3.8 * t)
    ax.set_xlabel("$\\mathit{x}$ (µm); mirror planes at $\\mathit{x}$ = 0 and $\\mathit{x}$ = $\\mathit{W}$")
    ax.set_ylabel("$\\mathit{z}$ (µm)")
    ax.set_title(title)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0))
    return ax


def draw_layout_top(layout, width_mm, length_mm, ax=None, title="Top view", unfold=False):
    """Top view of a `SurfaceLayout` (3D): regions coloured by layer type, contacts in dark grey. With unfold=True
    the unit cell is mirrored into its 2 × 2 neighbourhood, which shows the implications of the mirror planes."""
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap
    if ax is None:
        _, ax = plt.subplots(figsize=(5, 5))
    n = 400
    x = (np.arange(n) + 0.5) * width_mm / n
    y = (np.arange(n) + 0.5) * length_mm / n
    X, Y = np.meshgrid(x, y)
    k = layout._feature_index(X, Y)
    props = [layout.background] + [f.props for f in layout.features]
    code = np.array([3 if p.contact > 0 else {"n$^+$ layer": 0, "p$^+$ layer": 1, "undiffused": 2}[_layout_kind(p)]
                     for p in props])[k]
    ext = [0, width_mm, 0, length_mm]
    if unfold:
        code = np.block([[code, code[:, ::-1]], [code[::-1, :], code[::-1, ::-1]]])
        ext = [0, 2 * width_mm, 0, 2 * length_mm]
    cmap = ListedColormap([SERIES[0], SERIES[1], "#c7c7c7", "#404040"])
    ax.imshow(code, origin="lower", extent=ext, cmap=cmap, vmin=-0.5, vmax=3.5, interpolation="nearest")
    if unfold:
        ax.axvline(width_mm, color="white", lw=1, ls="--")
        ax.axhline(length_mm, color="white", lw=1, ls="--")
    ax.set_xlabel("$\\mathit{x}$ (mm)")
    ax.set_ylabel("$\\mathit{y}$ (mm)")
    ax.set_title(title)
    return ax


def gamma_map(ax, dev, gamma, title, vmin=None, vmax=None):
    """Excess carrier density Γ(x, z) of a 2D solution on a log colour scale (gist_earth)."""
    from matplotlib.colors import LogNorm
    nx, nz = gamma.shape
    x = np.linspace(0, dev.width_mm * 1000, nx)
    z = np.linspace(0, dev.height_um, nz)
    g = np.clip(gamma, 1e8, None)
    # default scale: below the front-surface row, whose Γ can drop to ~1e3 cm⁻³ at short circuit and would
    # otherwise flatten the rest of the map (those nodes then show in the lowest colour)
    lo = vmin or float(g[:, 1:].min())
    m = ax.pcolormesh(x, z, np.clip(g, lo, None).T, shading="gouraud", cmap=CMAP,
                      norm=LogNorm(vmin=lo, vmax=vmax or g.max()), rasterized=True)
    ax.set_ylim(dev.height_um, 0)
    ax.set_xlabel("$\\mathit{x}$ (µm)")
    ax.set_ylabel("$\\mathit{z}$ (µm)")
    ax.tick_params(which="both", color="white")
    ax.set_title(title)
    return m


FELA_LABELS = [("recombination_front", "Front recombination"), ("recombination_rear", "Rear recombination"),
               ("recombination_bulk", "Bulk recombination"), ("transport_front", "Front lateral transport"),
               ("transport_rear", "Rear lateral transport"), ("transport_bulk", "Bulk transport"),
               ("resistance_front", "Front contact resistance"), ("resistance_rear", "Rear contact resistance"),
               ("resistance_series", "External series resistance")]


def fela_table(results: dict):
    """FELA components in mW/cm² and as % of the generated free energy, one column pair per labelled result."""
    import pandas as pd
    cols = {}
    for label, f in results.items():
        cols[(label, "mW/cm²")] = [1000 * f[k] for k, _ in FELA_LABELS] + [1000 * f["total"], 1000 * f["generation"]]
        cols[(label, "% of generation")] = [100 * f[k] / f["generation"] for k, _ in FELA_LABELS] + \
                                           [100 * f["total"] / f["generation"], 100.0]
    idx = [n for _, n in FELA_LABELS] + ["Total losses", "Generation (free energy delivered by light)"]
    return pd.DataFrame(cols, index=idx).round(3)


def fela_bars(ax, results: dict, title="Free-energy losses at the maximum-power point"):
    """Horizontal bars of each loss in % of generation; one colour per labelled result (legend if more than one)."""
    labels = [n for _, n in FELA_LABELS][::-1]
    keys = [k for k, _ in FELA_LABELS][::-1]
    n = len(results)
    h = 0.75 / n
    y = np.arange(len(keys))
    for i, (label, f) in enumerate(results.items()):
        v = np.array([100 * f[k] / f["generation"] for k in keys])
        pos = y + (n - 1 - 2 * i) * h / 2
        ax.barh(pos, v, height=h * 0.9, color=SERIES[i], label=label, edgecolor=INK, linewidth=0.6)
        for yy, vv in zip(pos, v):
            ax.text(vv + 0.04, yy, f"{vv:.2f}", va="center", fontsize=11 if n > 1 else 12, color=INK)
    ax.set_yticks(y, labels)
    ax.tick_params(axis="y", which="minor", left=False, right=False)
    ax.set_xlim(0, 1.12 * max(100 * f[k] / f["generation"] for f in results.values() for k in keys))
    ax.set_xlabel("Loss (% of the free energy generated)")
    ax.set_title(title)
    if n > 1:
        ax.legend(loc="lower right")
    return ax


# ------------------------------------------------------------------ current loss analysis (Phase F, Gate F4)
#: the terms of picaflor.analysis.current_losses, in the order J_ideal − optical − recombination = J_terminal
CLA_OPTICAL = [("R_ext_front", "Front reflection and shading"), ("escape_front", "Escape and parasitic, front"),
               ("R_ext_rear", "Rear external reflection"), ("escape_rear", "Escape and parasitic, rear"),
               ("in_flight", "Optics: light in flight"), ("dropped", "Optics: dropped"),
               ("unbooked", "Optics: unbooked")]
CLA_RECOMBINATION = [("bulk", "Bulk recombination"), ("front_skin", "Front surface recombination"),
                     ("front_shunt", "Front shunt"), ("rear_skin", "Rear surface recombination"),
                     ("rear_shunt", "Rear shunt"), ("contact_minority", "Contact minority path")]


def cla_gap(c):
    """J_ideal − Σ optical − Σ recombination − J_terminal of one current_losses dict (A/cm²): zero when it balances."""
    return c["J_ideal"] - sum(c[k] for k, _ in CLA_OPTICAL + CLA_RECOMBINATION) - c["J_terminal"]


def cla_table(losses: dict):
    """Current losses in mA/cm², one column per labelled current_losses dict (e.g. short circuit, maximum power)."""
    import pandas as pd
    rows = [("J_ideal", "Ideal current (every photon one electron)")] + CLA_OPTICAL + \
           [("J_generation", "Generation current q·G")] + CLA_RECOMBINATION + [("J_terminal", "Terminal current")]
    return pd.DataFrame({label: [1000 * c[k] for k, _ in rows] for label, c in losses.items()},
                        index=[n for _, n in rows]).round(4)


def cla_bars(ax, c, title="Current losses at the maximum-power point", min_ma=1e-3):
    """Horizontal bars of the current losses of one current_losses dict, mA/cm² (terms below `min_ma` left out)."""
    terms = [(k, n) for k, n in CLA_OPTICAL + CLA_RECOMBINATION if abs(1000 * c[k]) >= min_ma][::-1]
    y = np.arange(len(terms))
    v = np.array([1000 * c[k] for k, _ in terms])
    colours = [SERIES[0] if k in dict(CLA_OPTICAL) else SERIES[1] for k, _ in terms]
    ax.barh(y, v, color=colours, edgecolor=INK, linewidth=0.6)
    for yy, vv in zip(y, v):
        ax.text(vv + 0.02 * v.max(), yy, f"{vv:.3f}", va="center", fontsize=11, color=INK)
    ax.set_yticks(y, [n for _, n in terms])
    ax.tick_params(axis="y", which="minor", left=False, right=False)
    ax.set_xlim(0, 1.2 * v.max())
    ax.set_xlabel("Current loss (mA cm$^{-2}$)")
    ax.set_title(title)
    return ax

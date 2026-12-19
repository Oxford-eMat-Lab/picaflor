"""Quokka3 bridge (syntax checked against Quokka3 3.1.2, 5 Oct 2026).

- `to_quokka3(dev)` writes a Quokka3 settings file ('generic' syntax) for the physics PC3D and Quokka3 share:
  geometry, temperature, bulk doping, constant mobilities (PC3D's D / Vt), mid-gap SRH with PC3D's τn and τp,
  ni, a single Auger coefficient, lumped "skins" (sheet resistance + J0) for every surface region, ohmic contacts
  (ρc) on equipotential metal, the lumped series resistance, and a defined generation profile. Tabular inputs
  (generation profile, ni(T), Auger coefficient) go into CSV files written next to the settings file.
- `parse_quokka3(text, files=..., base_dir=...)` reads such a file back (tables included); `shared_parameters(...)`
  extracts the shared parameters from a device or from a parsed file, in Quokka3's units, so the two can be compared
  exactly.
- `read_results(path)` reads Quokka3 results: the .xlsx Quokka3 writes (sheets 'Scalars' and 'Curves': a row of
  names, a row of units, then values), a CSV, or the .h5 file (h5py, else the vendored pyfive). `read_log(path)` reads the
  `<name>_results.log` (Voc, Jsc, FF, eta to 4 digits, or the error that stopped the run).

Provenance of the syntax (5 Oct 2026). Confirmed by settings files by A. Fell that run in Quokka3 3.1.2 or ship with
it: Syntax 'generic'; Domain.*; Bulk.BackgroundDoping.* (directly under Bulk);
Bulk.Electrical.Recombination.SRH(1).*; Thermal.T; ExternalCircuit.*; Solver.SolutionType, Solver.JVCurve.
VtermStepSize, Solver.Electrical.MetalModelType, Solver.Electrical.SkinJ0nieff.Type/'user-const'/Const;
SkinFeature(i).Geometry.Plane/Shape ('full', 'rectangle')/PositionX/PositionY/SizeX/SizeY — Position is the CENTRE
and Size the FULL width, the domain edges being mirror planes (as in PC3D); SkinFeature(i).ElectricalModelType
'lumped', .Lumped.Electrical.RsheetEnable/Rsheet/ConductionType, .ContactedRecombination / .NonContactedRecombination
.ModelType 'J0' and .J0 (A/cm2); ContactFeature(i).Geometry.* and .OhmicResistivity (no polarity); MetalFeature(i)
.Geometry.* and .Electrical.Polarity; tabular data as <key>.Type = 'file' with <key>.File. Confirmed by a Quokka3
error message: SaveMaps (values 1/0). From quokka3.com/docs/settings only (marked `% [unverified key]` until a run
confirms them): Material.Mobility.*, Material.IntrinsicCarrierDensity.*, Material.BGN.*, Material.Auger.*,
Material.Radiative.*, Optical.DefinedGeneration.Profile.*, Bulk.Mesh.Quality, SaveSpatial, CoordinateOutputUnit.

Quokka3 3.1.2 FREE (5 Oct 2026): refuses the generic syntax and silently drops Material.*. `to_quokka3_unitcell` /
`write_quokka3(..., syntax="unit-cell")` writes the 'front and rear contact unit cell' syntax it runs; its physics is
Quokka3's default model set, which picaflor reproduces with Physics.quokka3_free (see that docstring).
"""
from __future__ import annotations

import csv
import math
import os
import re
from dataclasses import dataclass, field

import numpy as np

from .device import PC3DDevice, _boundaries
from .generation import UserGeneration

RSHEET_UNDOPED = 1e5          #: Ω/sq used for a PC3D region with sheet ρ = 0 (no lateral conduction) in `regions`
MESH_QUALITIES = ("coarse", "standard", "fine", "very-fine")

#: keys whose names are taken from the online settings reference only (not yet seen in a file that ran)
UNVERIFIED = (
    "Material.Mobility.", "Material.IntrinsicCarrierDensity.", "Material.BGN.", "Material.Auger.",
    "Material.Radiative.", "Optical.DefinedGeneration.Profile.", "Bulk.Mesh.Quality", "SaveSpatial",
    "CoordinateOutputUnit",
)


def _is_unverified(key):
    return any(key.startswith(u) or key == u for u in UNVERIFIED)


# ============================================================== formatting
def _num(v):
    """Quokka3 number: integral values without a decimal point (flags must read 1 / 0), otherwise repr()."""
    v = float(v)
    if v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return repr(v)


def _val(v):
    if isinstance(v, str):
        return "'" + v + "'"
    if isinstance(v, (list, tuple, np.ndarray)):
        return "[" + " ".join(_num(x) for x in v) + "]"
    return _num(v)


def _table_text(rows):
    """Tab-separated table, no header (the format of Fell's example tables, e.g. Text.csv)."""
    return "".join("\t".join(_num(x) for x in r) + "\n" for r in rows)


def _read_table(text):
    rows = []
    for line in text.splitlines():
        parts = [p for p in re.split(r"[\t,; ]+", line.strip()) if p]
        if not parts:
            continue
        try:
            rows.append([float(p) for p in parts])
        except ValueError:
            continue                                   # header line
    return rows


def _centre_size(a, b, lo, hi):
    """PC3D extent [a, b] inside a cell [lo, hi] with mirror edges -> Quokka3 (Shape, centre, full size).
    A feature touching an edge is the half of a feature centred on that edge; touching both, it is 'full'."""
    eps = 1e-6 * max(1.0, abs(hi))                 # region edges carry round-off (e.g. 999.9999999999999 um)
    ta, tb = a <= lo + eps, b >= hi - eps
    if ta and tb:
        return "full", None, None
    if ta:
        return "rectangle", lo, 2.0 * (b - lo)
    if tb:
        return "rectangle", hi, 2.0 * (hi - a)
    return "rectangle", 0.5 * (a + b), b - a



# ============================================================== regions
@dataclass
class Region:
    plane: str            #: 'front' or 'rear'
    row: int
    col: int
    x0: float             #: µm
    x1: float
    y0: float
    y1: float
    rsheet: float         #: Ω/sq as written (positive)
    conduction: str       #: 'n-type' / 'p-type'
    j0: float             #: A/cm2
    contact_rho: float    #: Ω cm2 (0 = not contacted)
    contact_polarity: str  #: 'n-type' / 'p-type' / ''
    j02: float = 0.0      #: A/cm2 (not shared)
    gsh: float = 0.0      #: S/cm2 (not shared)


def regions(dev: PC3DDevice):
    """Surface regions of a (fitted) PC3D device: one per table cell that PC3D uses (row 1 in a 2D layout)."""
    d = dev.fitted()
    b3d = d.requires_3d()
    base = "p-type" if d.p_type else "n-type"
    out = []

    def add(plane, r, c, x0, x1, y0, y1, rho, rc, jo1, jo2, gsh):
        cond = ("n-type" if rho < 0 else "p-type") if rho != 0 else base
        if rc > 0:
            to_e = rho < 0 if d.p_type else rho <= 0          # MapSurfaceParameters polarity rule
            pol = "n-type" if to_e else "p-type"
        else:
            pol = ""
        out.append(Region(plane, r, c, x0, x1, y0, y1, abs(rho) if rho != 0 else RSHEET_UNDOPED, cond,
                          jo1 * 1e-15, rc * 1e-3 if rc > 0 else 0.0, pol, jo2 * 1e-9, gsh * 1e-3))

    for plane, s, lay in (("front", d.front, d.front_layout), ("rear", d.rear, d.rear_layout)):
        if lay is not None:                       # Phase E layout: non-overlapping rectangles on the edge grid
            _layout_regions(lay, plane, d, b3d, add)
            continue
        xb = [0.0] + [1000.0 * v for v in _boundaries(s.col_widths, s.col_units, d.width)]
        if b3d:
            yb = [0.0] + [1000.0 * v for v in _boundaries(s.row_lengths, s.row_units, d.length)]
            rows = range(5)
        else:
            yb = [0.0, 1000.0 * d.length_mm]
            rows = range(1)
        for r in rows:
            for c in range(5):
                x0, x1, y0, y1 = xb[c], xb[c + 1], yb[r], yb[r + 1]
                if x1 - x0 <= 0 or y1 - y0 <= 0:
                    continue
                add(plane, r, c, x0, x1, y0, y1, float(s.sheet_rho[r, c]), float(s.contact[r, c]),
                    float(s.jo1[r, c]), float(s.jo2[r, c]), float(s.gsh[r, c]))
    return out, b3d


def _layout_regions(lay, plane, d, b3d, add):
    from .layout import Circle, _dedupe, _props_at
    if any(isinstance(f, Circle) for f in lay.features):
        raise ValueError("the Quokka3 bridge writes rectangles only; circles are not supported")
    W, L = d.width_mm, d.length_mm
    xc = {0.0, W}
    yc = {0.0, L}
    for f in lay.features:
        for e in f.x_extent():
            if 0 < e < W:
                xc.add(e)
        for e in f.y_extent():
            if 0 < e < L:
                yc.add(e)
    xc = _dedupe(xc)
    yc = _dedupe(yc) if b3d else [0.0, L]
    for r, (y0, y1) in enumerate(zip(yc[:-1], yc[1:])):
        runs = []
        for a, b in zip(xc[:-1], xc[1:]):
            pr = _props_at(lay, 0.5 * (a + b), 0.5 * (y0 + y1))
            if runs and runs[-1][2] == pr:
                runs[-1] = (runs[-1][0], b, pr)
            else:
                runs.append((a, b, pr))
        for c, (a, b, pr) in enumerate(runs):
            p = dict(zip(("contact", "sheet_rho", "trans", "haze", "spec_ref", "diff_ref", "jo1", "jo2", "gsh"), pr))
            add(plane, r, c, 1000.0 * a, 1000.0 * b, 1000.0 * y0, 1000.0 * y1, p["sheet_rho"], p["contact"],
                p["jo1"], p["jo2"], p["gsh"])




# ============================================================== writer
@dataclass
class Quokka3Settings:
    text: str
    not_shared: list = field(default_factory=list)      #: PC3D inputs the file cannot carry
    unverified: list = field(default_factory=list)      #: keys written whose names are not confirmed
    files: dict = field(default_factory=dict)           #: table file name -> text (written next to the .m file)


def _geometry(rg, d, b3d):
    """(Shape, cx, sx, cy, sy) of a region in Quokka3's convention (centre, full size; µm)."""
    W, L = d.width_mm * 1000.0, d.length_mm * 1000.0
    shx, cx, sx = _centre_size(rg.x0, rg.x1, 0.0, W)
    if not b3d:
        return (shx, cx, sx, None, None)
    shy, cy, sy = _centre_size(rg.y0, rg.y1, 0.0, L)
    if shx == "full" and shy == "full":
        return ("full", None, None, None, None)
    if shx == "full":
        cx, sx = 0.5 * W, W
    if shy == "full":
        cy, sy = 0.5 * L, L
    return ("rectangle", cx, sx, cy, sy)


def to_quokka3(dev: PC3DDevice, *, generation: UserGeneration | None = None, mesh: str = "standard",
               solution: str = "light JV-curve", title: str = "", extra: dict | None = None,
               stem: str = "picaflor") -> Quokka3Settings:
    """Quokka3 settings (generic syntax) for the physics PC3D v1.7 and Quokka3 share. `generation` defaults to
    dev.user_generation; it must be a depth profile G(z) (Quokka3's defined generation is 1D). Tables are named
    `<stem>_<what>.csv` and returned in `.files`."""
    from .simodels import ni_couderc
    d = dev.fitted()
    gen = generation if generation is not None else d.user_generation
    regs, b3d = regions(d)
    lines, unver, not_shared, files = [], [], [], {}

    def put(key, value, note=""):
        com = ""
        if _is_unverified(key):
            unver.append(key)
            com = "  % [unverified key]"
        if note:
            com += ("  % " if not com else " ") + note
        lines.append(f"{key} = {_val(value)};{com}")

    def table(key, name, rows, note=""):
        fn = f"{stem}_{name}.csv"
        files[fn] = _table_text(rows)
        put(key + ".Type", "file")
        put(key + ".File", fn, note)

    vt = d.vt
    T_K = d.temperature_c + 273.15
    lines += [f"% Quokka3 settings written by the picaflor Quokka3 bridge (picaflor.quokka3), Phase E.",
              f"% {title or d.description[:100]}",
              "% Physics matched to PC3D v1.7: constant mobilities, mid-gap SRH (tau), constant ni, one Auger",
              "% coefficient, no BGN, no radiative recombination, lumped J0 skins, ohmic contacts, equipotential metal.",
              "% Keep the .csv files written with this file in the same folder.",
              "% Lines marked [unverified key] are taken from the online settings reference only.",
              ""]
    put("Syntax", "generic")
    put("SaveMaps", 1)
    put("SaveSpatial", 1)
    put("CoordinateOutputUnit", "um")
    lines.append("")
    put("Domain.DeviceType", "semiconductor device")
    put("Domain.Dimensions", 3 if b3d else 2)
    put("Domain.Wx", d.width_mm * 1000.0, "um")
    if b3d:
        put("Domain.Wy", d.length_mm * 1000.0, "um")
    put("Domain.Wz", d.height_um, "um")
    lines.append("")
    put("Thermal.T", T_K, "K")
    lines.append("")
    put("Solver.SolutionType", solution)
    put("Solver.JVCurve.VtermStepSize", "standard")
    put("Solver.Electrical.MetalModelType", "constant-potential")
    ph = d.physics
    if ph.ni_model == "couderc2014" or ph.bgn == "schenk1998":
        put("Solver.Electrical.SkinJ0nieff.Type", "user-T")
        put("Solver.Electrical.SkinJ0nieff.T", T_K, "K")
    else:
        put("Solver.Electrical.SkinJ0nieff.Type", "user-const")
        put("Solver.Electrical.SkinJ0nieff.Const", d.ni, "cm-3: skin J0 refer to PC3D's ni")
    lines.append("")
    put("ExternalCircuit.Enable", 1)
    put("ExternalCircuit.Rseries", d.series_r, "ohm cm2 (PC3D lumped Rs)")
    put("ExternalCircuit.Rshunt", 1e10, "ohm cm2 (PC3D has no shunt)")
    put("ExternalCircuit.DiodeJ0", 0)
    put("ExternalCircuit.DiodeIdeality", 1)
    lines.append("")
    if mesh not in MESH_QUALITIES:
        raise ValueError(f"mesh must be one of {MESH_QUALITIES}")
    put("Bulk.Mesh.Quality", mesh)
    put("Bulk.BackgroundDoping.SettingType", "NA-ND")
    put("Bulk.BackgroundDoping.NA", d.doping if d.p_type else 0.0, "cm-3")
    put("Bulk.BackgroundDoping.ND", 0.0 if d.p_type else -d.doping, "cm-3")
    put("Bulk.Electrical.Recombination.Type", "intrinsic plus SRH")
    put("Bulk.Electrical.Recombination.SRH(1).Type", "tau-Et")
    put("Bulk.Electrical.Recombination.SRH(1).Et_Ei", 0.0, "eV, mid-gap as PC3D")
    put("Bulk.Electrical.Recombination.SRH(1).taun", d.tau_n * 1e6, "us")
    put("Bulk.Electrical.Recombination.SRH(1).taup", d.tau_p * 1e6, "us")
    lines.append("")
    if ph.mobility == "klaassen1992":
        put("Material.Mobility.Type", "Klaassen")
    else:
        put("Material.Mobility.Type", "constant")
        put("Material.Mobility.mun", d.dn / vt, "cm2/Vs = Dn/Vt")
        put("Material.Mobility.mup", d.dp / vt, "cm2/Vs = Dp/Vt")
    put("Material.IntrinsicCarrierDensity.Type", "user-T")
    if ph.ni_model == "couderc2014":
        ts = np.arange(250.0, 350.0 + 1e-9, 5.0)
        table("Material.IntrinsicCarrierDensity.UserT", "ni", [(t, float(ni_couderc(t))) for t in ts],
              "T (K), ni (cm-3): Couderc 2014 as in picaflor")
    else:
        table("Material.IntrinsicCarrierDensity.UserT", "ni", [(250.0, d.ni), (T_K, d.ni), (350.0, d.ni)],
              "T (K), ni (cm-3): PC3D's constant ni")
    if ph.bgn == "schenk1998":
        put("Material.BGN.Enable", 1)
        put("Material.BGN.Type", "Schenk")
    else:
        put("Material.BGN.Enable", 0)
    put("Material.Auger.Enable", 1)
    if ph.intrinsic == "niewelt2022":
        put("Material.Auger.Type", "Niewelt", "(model name not in the readable docs)")
    else:
        put("Material.Auger.Type", "user")
        table("Material.Auger.User", "auger", [(dn, d.ca) for dn in (1e8, 1e10, 1e12, 1e14, 1e15, 1e16, 1e17, 1e18, 1e19)],
              "excess carriers (cm-3), coefficient (cm6/s): PC3D's single Ca")
    if ph.radiative == "altermatt2005":
        put("Material.Radiative.Enable", 1)
        put("Material.Radiative.Type", "constant")
        put("Material.Radiative.Brad", 4.73e-15, "cm3/s, B_low (Trupke 2003, 300 K)")
        not_shared.append("radiative B_rel(n, p, T) (Altermatt 2005): Quokka3 takes a constant coefficient here")
    else:
        put("Material.Radiative.Enable", 0)
    lines.append("")
    # generation
    if gen is not None:
        if gen.x_um is not None:
            raise ValueError("Quokka3's defined generation is a depth profile; a G(x, z) table cannot be written")
        put("Optical.GenerationModelType", "defined-generation")
        put("Optical.DefinedGeneration.Type", "profile")
        table("Optical.DefinedGeneration.Profile", "generation", list(zip(gen.z_um, gen.g)),
              "depth from the front (um), G (cm-3 s-1)")
        put("Optical.DefinedGeneration.IlluminationSide", "front")
        put("Optical.DefinedGeneration.IlluminationIntensity", 100, "mW/cm2 (for the efficiency)")
    else:
        not_shared.append("generation: no user profile given; Quokka3 optics are not matched to PC3D's")
    lines.append("")
    # skins, contacts, metal (features in the order of the region table; regions do not overlap)
    ks = kc = km = 0
    dropped = {}

    def geom(p, g):
        shape, cx, sx, cy, sy = g
        put(p + ".Geometry.Plane", rg.plane)
        put(p + ".Geometry.Shape", shape)
        if shape == "rectangle":
            put(p + ".Geometry.PositionX", cx, "um, centre")
            if cy is not None:
                put(p + ".Geometry.PositionY", cy, "um, centre")
            put(p + ".Geometry.SizeX", sx, "um, full width")
            if sy is not None:
                put(p + ".Geometry.SizeY", sy, "um, full width")

    for rg in regs:
        g = _geometry(rg, d, b3d)
        ks += 1
        p = f"SkinFeature({ks})"
        lines.append(f"% {rg.plane} region row {rg.row + 1} col {rg.col + 1}: x {rg.x0:.6g}-{rg.x1:.6g} um")
        put(p + ".Name", f"{rg.plane} r{rg.row + 1}c{rg.col + 1}")
        geom(p, g)
        put(p + ".ElectricalModelType", "lumped")
        if rg.rsheet == RSHEET_UNDOPED:
            put(p + ".Lumped.Electrical.RsheetEnable", 0, "PC3D: undoped, no lateral conduction")
        else:
            put(p + ".Lumped.Electrical.ConductionType", rg.conduction)
            put(p + ".Lumped.Electrical.RsheetEnable", 1)
            put(p + ".Lumped.Electrical.Rsheet", rg.rsheet, "ohm/sq")
        if rg.contact_rho > 0:
            put(p + ".Lumped.Electrical.ContactedRecombination.ModelType", "J0")
            put(p + ".Lumped.Electrical.ContactedRecombination.J0", rg.j0, "A/cm2 (PC3D J01)")
        put(p + ".Lumped.Electrical.NonContactedRecombination.ModelType", "J0")
        put(p + ".Lumped.Electrical.NonContactedRecombination.J0", rg.j0, "A/cm2 (PC3D J01)")
        if rg.j02 != 0:
            dropped.setdefault((rg.plane, "J02", "A/cm2"), []).append(rg.j02)
        if rg.gsh != 0:
            dropped.setdefault((rg.plane, "Gsh", "S/cm2"), []).append(rg.gsh)
        if rg.contact_rho > 0:
            kc += 1
            c = f"ContactFeature({kc})"
            put(c + ".Name", f"contact {rg.plane} r{rg.row + 1}c{rg.col + 1}")
            geom(c, g)
            put(c + ".OhmicResistivity", rg.contact_rho, "ohm cm2 (PC3D rho_c)")
            km += 1
            m = f"MetalFeature({km})"
            put(m + ".Name", f"metal {rg.plane} r{rg.row + 1}c{rg.col + 1}")
            geom(m, g)
            put(m + ".Electrical.Polarity", rg.contact_polarity)
    for (plane, what, unit), vals in dropped.items():
        not_shared.append(f"{plane} {what} in {len(vals)} region(s), up to {max(vals):.3g} {unit}: not written")
    for k, v in (extra or {}).items():
        put(k, v)
    if d.illumination.front.shape != "Uniform" or d.illumination.rear.shape != "Uniform":
        not_shared.append("non-uniform illumination shape")
    if any(d.defects_enabled):
        not_shared.append("bulk defects")
    if d.enable_temperature_model == "Enable" or d.enable_doping_model == "Enable":
        not_shared.append("PC3D temperature/doping models (cells already edited are written as they are)")
    lines += ["", "% Not carried over from the PC3D device:"] + [f"%   {x}" for x in (not_shared or ["(nothing)"])]
    return Quokka3Settings(text="\n".join(lines) + "\n", not_shared=not_shared, unverified=sorted(set(unver)),
                           files=files)


def write_quokka3(dev: PC3DDevice, path: str, syntax: str = "generic", **kw) -> Quokka3Settings:
    """Write the settings file and its tables (`<stem>_*.csv`, stem = file name without extension) side by side.
    syntax: "generic" (full Quokka3) or "unit-cell" ('front and rear contact unit cell', the free core)."""
    kw.setdefault("stem", os.path.splitext(os.path.basename(path))[0])
    if syntax == "unit-cell":
        s = to_quokka3_unitcell(dev, **kw)
    elif syntax == "ibc":
        s = to_quokka3_ibc(dev, **kw)
    elif syntax == "generic":
        s = to_quokka3(dev, **kw)
    else:
        raise ValueError(f"syntax must be 'generic', 'unit-cell' or 'ibc', not {syntax!r}")
    folder = os.path.dirname(os.path.abspath(path))
    with open(path, "w", encoding="ascii", newline="\r\n") as f:
        f.write(s.text)
    for fn, txt in s.files.items():
        with open(os.path.join(folder, fn), "w", encoding="ascii", newline="\r\n") as f:
            f.write(txt)
    return s


# ============================================================== 'front and rear contact unit cell' syntax
# The Quokka3 3.1.2 FREE core accepts only this simplified syntax ("not included in this free version: generic
# syntax") and silently drops Material.* settings, so it always uses its default silicon models (identified in
# gate11/identify_quokka3_physics.py: compare with Physics.quokka3_free). Keys below are those of Fell's 2014 unit-cell
# examples and of the settings record Quokka3 3.1.2 stored for PERC_2D_quokka3_simple.m (5 Oct 2026); numbers are
# written bare in Quokka3's default units (um, ohm cm2, A/cm2, K), as in Fell's PERC_unitcell.m. Geometry checked from
# that run's Jterm_front(X) / Jterm_rear(X): the cell is half the larger pitch wide, the front finger centred on x = 0
# and the rear lines on x = 0 and x = rear pitch (mirror edges), i.e. PC3D's layout.
UNITCELL_UNVERIFIED = ("Optical.DefinedGeneration.CorrectToKnownJgen", "Optical.DefinedGeneration.Jgen")


def _side_pattern(regs, W, side):
    """A PC3D surface (2D) as the unit-cell syntax describes it: contacted strips at the mirror edges, one property
    set for the contacted strips and one for the rest. Raises ValueError when that is not possible."""
    c = [r for r in regs if r.contact_rho > 0]
    nc = [r for r in regs if r.contact_rho == 0]
    if not c:
        raise ValueError(f"{side}: no contact")
    props = lambda r: (r.rsheet, r.conduction, r.j0)
    for grp, what in ((c, "contacted"), (nc, "non-contacted")):
        if len({props(r) for r in grp}) > 1:
            raise ValueError(f"{side}: {what} regions differ in Rsheet / type / J0")
    if len({(r.contact_rho, r.contact_polarity) for r in c}) > 1:
        raise ValueError(f"{side}: contacts differ in rho_c or polarity")
    out = {"rho_c": c[0].contact_rho, "polarity": c[0].contact_polarity, "c": props(c[0]),
           "nc": props(nc[0]) if nc else None}
    if not nc:
        out.update(shape="full")
        return out
    eps = 1e-6 * max(1.0, W)                        # region edges carry round-off (e.g. 999.9999999999999 um)
    left = [r for r in c if r.x0 <= eps]
    right = [r for r in c if r.x1 >= W - eps]
    if len(c) == 1 and left:
        out.update(shape="line", pitch=2 * W, width=2 * (left[0].x1 - left[0].x0))
    elif len(c) == 2 and left and right and abs((left[0].x1 - left[0].x0) - (right[0].x1 - right[0].x0)) < eps:
        out.update(shape="line", pitch=W, width=2 * (left[0].x1 - left[0].x0))
    else:
        raise ValueError(f"{side}: contacts must be one strip at x = 0, or equal strips at x = 0 and x = W")
    return out


def to_quokka3_unitcell(dev: PC3DDevice, *, generation: UserGeneration | None = None, mesh: str = "standard",
                        title: str = "", stem: str = "picaflor", skin_nieff: float | None = None,
                        extra: dict | None = None) -> Quokka3Settings:
    """Quokka3 settings in the 'front and rear contact unit cell' syntax (the only one the free core runs) for a 2D
    PC3D device with line contacts at the mirror edges. Skin J0 refer to `skin_nieff` (default: the device's n_i) via
    SkinJ0nieff 'user-const'; picaflor's matching physics is Physics.quokka3_free(skin_nieff=...)."""
    d = dev.fitted()
    gen = generation if generation is not None else d.user_generation
    regs, b3d = regions(d)
    if b3d:
        raise ValueError("the unit-cell syntax writer handles 2D devices only (the free core has no 3D)")
    W = d.width_mm * 1000.0
    fr = _side_pattern([r for r in regs if r.plane == "front"], W, "front")
    rr = _side_pattern([r for r in regs if r.plane == "rear"], W, "rear")
    if fr["shape"] != "line":
        raise ValueError("front: line contacts required")
    if fr["nc"] and fr["c"][:2] != fr["nc"][:2]:
        raise ValueError("front: contacted and non-contacted Rsheet / type differ (one front skin in this syntax)")
    if mesh not in MESH_QUALITIES:
        raise ValueError(f"mesh must be one of {MESH_QUALITIES}")
    skin_nieff = d.ni if skin_nieff is None else float(skin_nieff)
    lines, unver, not_shared, files = [], [], [], {}

    def put(key, value, note=""):
        com = ""
        if key in UNITCELL_UNVERIFIED:
            unver.append(key)
            com = "  % [unverified key]"
        if note:
            com += ("  % " if not com else " ") + note
        lines.append(f"{key} = {_val(value)};{com}")

    lines += ["% Quokka3 settings written by the picaflor Quokka3 bridge (picaflor.quokka3), 'front and rear contact unit cell'",
              f"% syntax (Quokka3 3.1.2 free). {title or d.description[:100]}",
              "% The free core uses its default Si models (Material.* is ignored); picaflor's matching physics is",
              f"% Physics.quokka3_free(skin_nieff={_num(skin_nieff)}). Keep the .csv files with this file.", ""]
    put("Syntax", "front and rear contact unit cell")
    put("UnitCellType", "standard")
    put("CellThickness", d.height_um, "um")
    put("FrontMetalPolarity", fr["polarity"])
    put("RearMetalPolarity", rr["polarity"])
    lines.append("")
    put("Thermal.T", d.temperature_c + 273.15, "K")
    put("Bulk.Mesh.Quality", mesh)
    put("Bulk.BackgroundDoping.SettingType", "NA-ND")
    put("Bulk.BackgroundDoping.NA", d.doping if d.p_type else 0.0, "cm-3")
    put("Bulk.BackgroundDoping.ND", 0.0 if d.p_type else -d.doping, "cm-3")
    put("Bulk.Electrical.Recombination.Type", "intrinsic plus SRH")
    put("Bulk.Electrical.Recombination.SRH(1).Type", "tau-Et")
    put("Bulk.Electrical.Recombination.SRH(1).Et_Ei", 0.0, "eV, mid-gap as PC3D")
    put("Bulk.Electrical.Recombination.SRH(1).taun", d.tau_n * 1e6, "us")
    put("Bulk.Electrical.Recombination.SRH(1).taup", d.tau_p * 1e6, "us")
    lines.append("")
    put("ExternalCircuit.Enable", 1)
    put("ExternalCircuit.Rseries", d.series_r, "ohm cm2 (PC3D lumped Rs)")
    put("ExternalCircuit.Rshunt", 1e10, "ohm cm2 (PC3D has no shunt)")
    put("ExternalCircuit.DiodeJ0", 0)
    put("ExternalCircuit.DiodeIdeality", 1)
    lines.append("")
    put("Solver.SolutionType", "light JV-curve")
    put("Solver.JVCurve.VtermStepSize", "standard")
    put("Solver.Electrical.MetalModelType", "constant-potential")
    put("Solver.Electrical.SkinJ0nieff.Type", "user-const")
    put("Solver.Electrical.SkinJ0nieff.Const", skin_nieff, "cm-3: skin J0 refer to this n_i,eff")
    lines.append("")
    for side, pat, Side in (("Front", fr, "Front"), ("Rear", rr, "Rear")):
        put(f"{Side}ContactShape", pat["shape"])
        put(f"{Side}MetalShape", "full" if pat["shape"] == "full" else "H-pattern")
        if pat["shape"] == "line":
            put(f"{Side}ContactPitch", pat["pitch"], "um")
            put(f"{Side}ContactWidth", pat["width"], "um, full width")
            put(f"{Side}FingerWidth", pat["width"], "um (metal = contact, as PC3D)")
            put(f"{Side}FingerShadingFraction", 0, "generation is defined directly")
        put(f"{Side}Contact.OhmicResistivity", pat["rho_c"], "ohm cm2 (PC3D rho_c)")
        lines.append("")

    ph = d.physics
    j0_tables = {"Front": ph.skin_j0_front, "Rear": ph.skin_j0_rear}

    def j0_law(prefix, w, jj):
        """J0, or the J0(dn) table (absolute: J0 x factor) on the selected nodes."""
        side = "Front" if "Front" in prefix else "Rear"
        rows = j0_tables[side]
        use = rows and (w == "NonContacted" or ph.skin_j0_apply == "all")
        key = f"{prefix}.Lumped.Electrical.{w}Recombination"
        if not use:
            put(key + ".ModelType", "J0")
            put(key + ".J0", jj, "A/cm2 (PC3D J01)")
            return
        # 'J0(V)': the free core's option (3.1.2 lists 'J0', 'Seff', 'J0(V)', 'Seff(deltan)', 'off'); 'J0(dn)': full
        model = "J0(dn)" if ph.skin_j0_x == "dn" else "J0(V)"
        put(key + ".ModelType", model)
        fn = f"{stem}_{side.lower()}_{w.lower()}_J0.csv"
        files[fn] = _table_text([(float(x), jj * float(f)) for x, f in rows])
        # The table is the tabular-data key named after the model (settings reference: '<...>Recombination.J0(V)',
        # tabular data, V 0..1, J0 0..1e-11 A/cm2), given as <key>.Type = 'file' / <key>.File, the form Quokka3
        # accepted for Optical.DefinedGeneration.Profile. The free core asked for '...J0(V).Type' by name (11 Oct
        # 2026, gate log entry (30)); the earlier '.J0Table.*' keys were wrong.
        put(f"{key}.{model}.Type", "file")             # both keys confirmed by the 11 Oct runs (entry (31))
        put(f"{key}.{model}.File", fn, ("dn (cm-3)" if ph.skin_j0_x == "dn" else "V (V)")
            + ", J0 (A/cm2) = PC3D J01 x Physics.skin_j0 factor")

    def skin(prefix, props, which):
        rs, cond, j0 = props
        put(prefix + ".ElectricalModelType", "lumped")
        if rs == RSHEET_UNDOPED:
            put(prefix + ".Lumped.Electrical.RsheetEnable", 0, "PC3D: undoped, no lateral conduction")
        else:
            put(prefix + ".Lumped.Electrical.RsheetEnable", 1)
            put(prefix + ".Lumped.Electrical.Rsheet", rs, f"ohm/sq ({cond})")
        for w, jj in which:
            j0_law(prefix, w, jj)

    skin("FullFrontSkin", fr["c"], [("Contacted", fr["c"][2])] + ([("NonContacted", fr["nc"][2])] if fr["nc"] else []))
    lines.append("")
    if rr["nc"] is None:
        skin("FullRearSkin", rr["c"], [("Contacted", rr["c"][2])])
    elif rr["c"][:2] == rr["nc"][:2]:
        skin("FullRearSkin", rr["nc"], [("Contacted", rr["c"][2]), ("NonContacted", rr["nc"][2])])
    else:                                     # a different skin under the rear contacts (PC3D's local BSF)
        skin("FullRearSkin", rr["nc"], [("NonContacted", rr["nc"][2])])
        put("LocalRearContactSkin.Enable", 1)
        skin("LocalRearContactSkin", rr["c"], [("Contacted", rr["c"][2])])
    lines.append("")
    if gen is not None:
        if gen.x_um is not None:
            raise ValueError("Quokka3's defined generation is a depth profile; a G(x, z) table cannot be written")
        fn = f"{stem}_generation.csv"
        files[fn] = _table_text(list(zip(gen.z_um, gen.g)))
        jgen = float(np.trapezoid(np.asarray(gen.g), np.asarray(gen.z_um) * 1e-4)) * 1.602176634e-19 * 1e3
        put("Optical.GenerationModelType", "defined-generation")
        put("Optical.DefinedGeneration.Type", "profile")
        put("Optical.DefinedGeneration.Profile.Type", "file")
        put("Optical.DefinedGeneration.Profile.File", fn, "depth from the front (um), G (cm-3 s-1)")
        put("Optical.DefinedGeneration.CorrectToKnownJgen", 1, "Quokka3 re-integrates the profile on its mesh")
        put("Optical.DefinedGeneration.Jgen", jgen, "mA/cm2 = trapezoid integral of the table")
        put("Optical.DefinedGeneration.IlluminationSide", "front")
        put("Optical.DefinedGeneration.IlluminationIntensity", 100, "mW/cm2 (for the efficiency)")
    else:
        not_shared.append("generation: no user profile given; Quokka3 optics are not matched to PC3D's")
    for r in regs:
        if r.j02 != 0:
            not_shared.append(f"{r.plane} J02 (up to {max(x.j02 for x in regs if x.plane == r.plane):.3g} A/cm2): not written")
            break
    for r in regs:
        if r.gsh != 0:
            not_shared.append("skin shunt conductance Gsh: not written")
            break
    not_shared.append("bulk physics: Quokka3 free uses its defaults (compare with Physics.quokka3_free)")
    if ph.skin_srh_front or ph.skin_srh_rear:
        not_shared.append("surface SRH S-model (Physics.skin_srh_*): not written")
    for k, v in (extra or {}).items():
        put(k, v)
    lines += ["", "% Not carried over from the PC3D device:"] + [f"%   {x}" for x in not_shared]
    return Quokka3Settings(text="\n".join(lines) + "\n", not_shared=not_shared, unverified=sorted(set(unver)),
                           files=files)


def _shared_unitcell_from_device(dev, skin_nieff=None):
    d = dev.fitted()
    regs, _ = regions(d)
    W = d.width_mm * 1000.0
    out = {"Wz_um": d.height_um, "T_K": d.temperature_c + 273.15, "NA": d.doping if d.p_type else 0.0,
           "ND": 0.0 if d.p_type else -d.doping, "taun_us": d.tau_n * 1e6, "taup_us": d.tau_p * 1e6,
           "Rseries": d.series_r, "skin_nieff": d.ni if skin_nieff is None else float(skin_nieff)}
    for side in ("front", "rear"):
        pat = _side_pattern([r for r in regs if r.plane == side], W, side)
        s = {"shape": pat["shape"], "rho_c": pat["rho_c"], "polarity": pat["polarity"],
             "j0_c": pat["c"][2], "rsheet_c": None if pat["c"][0] == RSHEET_UNDOPED else pat["c"][0]}
        if pat["shape"] == "line":
            s.update(pitch=pat["pitch"], width=pat["width"])
        if pat["nc"]:
            s.update(j0_nc=pat["nc"][2], rsheet_nc=None if pat["nc"][0] == RSHEET_UNDOPED else pat["nc"][0])
        rows = d.physics.skin_j0_front if side == "front" else d.physics.skin_j0_rear
        if rows:                                            # Gate 14: J0(dn) / J0(V) tables, absolute
            for k in (["j0_nc"] if "j0_nc" in s else []) + (["j0_c"] if d.physics.skin_j0_apply == "all" else []):
                s[k + "_table"] = [[float(x), s[k] * float(f)] for x, f in rows]
                s[k + "_table_x"] = d.physics.skin_j0_x
                del s[k]
        out[side] = s
    g = d.user_generation
    if g is not None:
        out["gen_z_um"] = list(g.z_um)
        out["gen_G"] = list(g.g)
    return out


def _shared_unitcell_from_settings(kv):
    out = {"Wz_um": kv["CellThickness"], "T_K": kv["Thermal.T"], "NA": kv["Bulk.BackgroundDoping.NA"],
           "ND": kv["Bulk.BackgroundDoping.ND"], "taun_us": kv["Bulk.Electrical.Recombination.SRH(1).taun"],
           "taup_us": kv["Bulk.Electrical.Recombination.SRH(1).taup"], "Rseries": kv["ExternalCircuit.Rseries"],
           "skin_nieff": kv["Solver.Electrical.SkinJ0nieff.Const"]}

    def rs(prefix):
        return kv[prefix + ".Lumped.Electrical.Rsheet"] if kv.get(prefix + ".Lumped.Electrical.RsheetEnable") == 1.0 else None

    for side, Side in (("front", "Front"), ("rear", "Rear")):
        s = {"shape": kv[f"{Side}ContactShape"], "rho_c": kv[f"{Side}Contact.OhmicResistivity"],
             "polarity": kv[f"{Side}MetalPolarity"]}
        if s["shape"] == "line":
            s.update(pitch=kv[f"{Side}ContactPitch"], width=kv[f"{Side}ContactWidth"])
        full = f"Full{Side}Skin"

        def j0(prefix, w, name):
            key = f"{prefix}.Lumped.Electrical.{w}Recombination"
            if kv.get(key + ".ModelType") in ("J0(dn)", "J0(V)"):
                s[name + "_table"] = [list(r) for r in kv[f"{key}.{kv[key + '.ModelType']}.Table"]]
                s[name + "_table_x"] = "dn" if kv[key + ".ModelType"] == "J0(dn)" else "v"
            else:
                s[name] = kv[key + ".J0"]

        if side == "rear" and kv.get("LocalRearContactSkin.Enable") == 1.0:
            j0("LocalRearContactSkin", "Contacted", "j0_c")
            s.update(rsheet_c=rs("LocalRearContactSkin"))
        else:
            j0(full, "Contacted", "j0_c")
            s.update(rsheet_c=rs(full))
        if f"{full}.Lumped.Electrical.NonContactedRecombination.ModelType" in kv:
            j0(full, "NonContacted", "j0_nc")
            s.update(rsheet_nc=rs(full))
        out[side] = s
    gt = kv.get("Optical.DefinedGeneration.Profile.Table")
    if kv.get("Optical.GenerationModelType") == "defined-generation" and gt:
        out["gen_z_um"] = [r[0] for r in gt]
        out["gen_G"] = [r[1] for r in gt]
    return out


# ============================================================== parser
_LINE = re.compile(r"^\s*([A-Za-z][\w.()]*)\s*=\s*(.*?)\s*;?\s*$")
_UNITS = {"um": 1.0, "mm": 1e3, "nm": 1e-3, "cm": 1e4}       # lengths -> µm (only lengths are scaled here)


def _strip_comment(line):
    out, q = [], False
    for ch in line:
        if ch == "'":
            q = not q
        if ch == "%" and not q:
            break
        out.append(ch)
    return "".join(out)


def _parse_value(v):
    v = v.strip().rstrip(";").strip()
    if v.startswith("'") and v.endswith("'"):
        return v[1:-1]
    m = re.match(r"^(lin|log)\[([^\]]*)\]$", v)
    if m:
        a, b, n = (float(x) for x in m.group(2).split(","))
        return list(np.linspace(a, b, int(n)) if m.group(1) == "lin" else np.logspace(math.log10(a), math.log10(b), int(n)))
    if v.startswith("["):
        body = v[1:v.index("]")]
        if ":" in body:
            a, s, b = (float(x) for x in body.split(":"))
            return list(np.arange(a, b + s / 2, s))
        return [float(x) for x in re.split(r"[\s,]+", body.strip()) if x]
    m = re.match(r"^([-+0-9.eE]+)\s*([A-Za-z/0-9]+)$", v)       # number with a unit, e.g. '180 um'
    if m and m.group(2) in _UNITS:
        return float(m.group(1)) * _UNITS[m.group(2)]
    return float(v)


def parse_quokka3(text: str, files: dict | None = None, base_dir: str | None = None) -> dict:
    """{key: value} from a Quokka3 settings file (strings, floats, lists of floats). Later keys override earlier.
    For every tabular input `<key>.Type = 'file'`, the table is loaded (from `files` {name: text}, else from
    `base_dir`) into `<key>.Table` as a list of rows."""
    kv = {}
    for raw in text.splitlines():
        line = _strip_comment(raw).strip()
        if not line:
            continue
        m = _LINE.match(line)
        if not m:
            raise ValueError(f"cannot parse settings line: {raw!r}")
        kv[m.group(1)] = _parse_value(m.group(2))
    for k in [k for k in kv if k.endswith(".Type") and kv[k] == "file"]:
        base = k[:-len(".Type")]
        fn = kv.get(base + ".File")
        if fn is None:
            continue
        if files and fn in files:
            kv[base + ".Table"] = _read_table(files[fn])
        elif base_dir and os.path.exists(os.path.join(base_dir, fn)):
            with open(os.path.join(base_dir, fn), encoding="utf-8-sig") as f:
                kv[base + ".Table"] = _read_table(f.read())
    return kv


# ============================================================== shared parameters
def shared_parameters(source, syntax: str = "generic", skin_nieff: float | None = None) -> dict:
    """The parameters both codes share, in Quokka3's units, from a PC3DDevice (for the given syntax) or from a parsed
    settings dict (syntax read from the file)."""
    if isinstance(source, PC3DDevice):
        if syntax == "ibc":
            return _shared_ibc_from_device(source, skin_nieff)
        return _shared_unitcell_from_device(source, skin_nieff) if syntax == "unit-cell" else _shared_from_device(source)
    if source.get("Syntax") == "front and rear contact unit cell":
        return _shared_unitcell_from_settings(source)
    if source.get("Syntax") == "IBC":
        return _shared_ibc_from_settings(source)
    return _shared_from_settings(source)


def _shared_from_device(dev):
    d = dev.fitted()
    regs, b3d = regions(d)
    vt = d.vt
    T_K = d.temperature_c + 273.15
    out = {"dims": 3.0 if b3d else 2.0, "Wx_um": d.width_mm * 1000.0, "Wz_um": d.height_um,
           "T_K": T_K, "NA": d.doping if d.p_type else 0.0, "ND": 0.0 if d.p_type else -d.doping,
           "taun_us": d.tau_n * 1e6, "taup_us": d.tau_p * 1e6, "Rseries": d.series_r}
    ph = d.physics
    if ph.mobility != "klaassen1992":
        out.update(mun=d.dn / vt, mup=d.dp / vt)
    if ph.ni_model == "input":
        out["ni"] = d.ni
    if ph.intrinsic == "pc3d":
        out["Ca"] = d.ca
    out["models"] = [ph.mobility == "klaassen1992", ph.ni_model == "couderc2014", ph.bgn == "schenk1998",
                     ph.intrinsic == "niewelt2022", ph.radiative == "altermatt2005"]
    if b3d:
        out["Wy_um"] = d.length_mm * 1000.0
    skins = []
    for rg in regs:
        shape, cx, sx, cy, sy = _geometry(rg, d, b3d)
        sk = {"plane": rg.plane, "shape": shape, "cx": cx, "sx": sx, "j0": rg.j0}
        if rg.rsheet != RSHEET_UNDOPED:
            sk.update(rsheet=rg.rsheet, type=rg.conduction)
        if b3d:
            sk.update(cy=cy, sy=sy)
        if rg.contact_rho > 0:
            sk.update(rho_c=rg.contact_rho, polarity=rg.contact_polarity)
        skins.append(sk)
    out["skins"] = skins
    g = d.user_generation
    if g is not None:
        out["gen_z_um"] = list(g.z_um)
        out["gen_G"] = list(g.g)
    return out


def _shared_from_settings(kv):
    g = lambda k: kv[k]
    b3d = g("Domain.Dimensions") == 3.0
    out = {"dims": float(g("Domain.Dimensions")), "Wx_um": g("Domain.Wx"), "Wz_um": g("Domain.Wz"),
           "T_K": g("Thermal.T"), "NA": g("Bulk.BackgroundDoping.NA"), "ND": g("Bulk.BackgroundDoping.ND"),
           "taun_us": g("Bulk.Electrical.Recombination.SRH(1).taun"),
           "taup_us": g("Bulk.Electrical.Recombination.SRH(1).taup"),
           "Rseries": g("ExternalCircuit.Rseries")}
    if kv.get("Material.Mobility.Type") == "constant":
        out.update(mun=g("Material.Mobility.mun"), mup=g("Material.Mobility.mup"))
    nit = kv.get("Material.IntrinsicCarrierDensity.UserT.Table")
    if nit and len({r[1] for r in nit}) == 1:
        out["ni"] = nit[0][1]
    at = kv.get("Material.Auger.User.Table")
    if kv.get("Material.Auger.Type") == "user" and at and len({r[1] for r in at}) == 1:
        out["Ca"] = at[0][1]
    out["models"] = [kv.get("Material.Mobility.Type") == "Klaassen",
                     bool(nit) and len({r[1] for r in nit}) > 1,
                     kv.get("Material.BGN.Enable") == 1.0 and kv.get("Material.BGN.Type") == "Schenk",
                     kv.get("Material.Auger.Type") == "Niewelt",
                     kv.get("Material.Radiative.Enable") == 1.0]
    if b3d:
        out["Wy_um"] = g("Domain.Wy")

    def geo(p):
        shape = kv[p + ".Geometry.Shape"]
        return (kv[p + ".Geometry.Plane"], shape, kv.get(p + ".Geometry.PositionX"), kv.get(p + ".Geometry.SizeX"),
                kv.get(p + ".Geometry.PositionY"), kv.get(p + ".Geometry.SizeY"))

    contacts, metals = {}, {}
    k = 1
    while f"ContactFeature({k}).Geometry.Plane" in kv:
        contacts[geo(f"ContactFeature({k})")] = kv[f"ContactFeature({k}).OhmicResistivity"]
        k += 1
    k = 1
    while f"MetalFeature({k}).Geometry.Plane" in kv:
        metals[geo(f"MetalFeature({k})")] = kv[f"MetalFeature({k}).Electrical.Polarity"]
        k += 1
    skins = []
    k = 1
    while f"SkinFeature({k}).Geometry.Plane" in kv:
        p = f"SkinFeature({k})"
        key = geo(p)
        sk = {"plane": key[0], "shape": key[1], "cx": key[2], "sx": key[3],
              "j0": kv[p + ".Lumped.Electrical.NonContactedRecombination.J0"]}
        if kv.get(p + ".Lumped.Electrical.RsheetEnable") == 1.0:
            sk.update(rsheet=kv[p + ".Lumped.Electrical.Rsheet"], type=kv[p + ".Lumped.Electrical.ConductionType"])
        cj = kv.get(p + ".Lumped.Electrical.ContactedRecombination.J0")
        if cj is not None and cj != sk["j0"]:
            sk["j0_contacted"] = cj
        if b3d:
            sk.update(cy=key[4], sy=key[5])
        if key in contacts:
            sk.update(rho_c=contacts[key], polarity=metals.get(key))
        skins.append(sk)
        k += 1
    out["skins"] = skins
    gt = kv.get("Optical.DefinedGeneration.Profile.Table")
    if kv.get("Optical.GenerationModelType") == "defined-generation" and gt:
        out["gen_z_um"] = [r[0] for r in gt]
        out["gen_G"] = [r[1] for r in gt]
    return out


# ============================================================== results reader
@dataclass
class Quokka3Results:
    voc: float | None = None          #: V
    jsc: float | None = None          #: A/cm2
    ff: float | None = None           #: fraction
    eff: float | None = None          #: %
    jv: tuple | None = None           #: (V [V], J [A/cm2], delivered current positive) arrays
    fields: dict = field(default_factory=dict)   #: name -> array (spatial outputs found in an .h5 file)
    source: str = ""
    raw: dict = field(default_factory=dict)      #: every scalar found: name -> (value, unit)
    error: str | None = None                     #: the error line of a results log


_SCALARS = {"voc": ("voc",), "jsc": ("jsc",), "ff": ("ff", "fillfactor"), "eff": ("eff", "efficiency", "eta")}
_TO_SI = {"v": 1.0, "mv": 1e-3, "ma/cm2": 1e-3, "a/cm2": 1.0, "%": None, "": None}


def _match_scalar(label):
    lab = re.sub(r"[^a-z]", "", re.split(r"[\[\(\s]", str(label).strip().lower())[0])
    for k, names in _SCALARS.items():
        if lab in names:
            return k
    return None


def _unit_in(label):
    m = re.search(r"[\[\(]\s*([^\]\)]*)[\]\)]", str(label))
    return m.group(1).strip().lower() if m else None


def _set(r, k, value, unit):
    """Store in V, A/cm2, fraction (FF) and % (eff), using the unit when given, else the magnitude heuristics."""
    u = (unit or "").strip().lower()
    v = float(value)
    if k == "voc":
        v = v * 1e-3 if (u == "mv" or (not u and v > 5)) else v
    elif k == "jsc":
        v = abs(v) * (1e-3 if (u == "ma/cm2" or (not u and abs(v) > 1)) else 1.0)
    elif k == "ff":
        v = v * 1e-2 if (u == "%" or (not u and v > 1.5)) else v
    setattr(r, k, v)


def _xlsx_cells(path):
    from .xlsm import load, col2n
    book = load(path)
    out = {}
    for sheet, refs in book.items():
        cells = {}
        for ref, val in refs.items():
            m = re.match(r"([A-Z]+)(\d+)$", ref)
            cells[(int(m.group(2)), col2n(m.group(1)))] = val
        out[sheet] = cells
    return out


def _column(cells, row, col):
    """Numbers below (row, col) until the first empty cell (Quokka3 'Curves' columns)."""
    vals, r = [], row + 1
    while isinstance(cells.get((r, col)), (int, float)):
        vals.append(float(cells[(r, col)]))
        r += 1
    return vals


def read_results(path: str) -> Quokka3Results:
    """Quokka3 results from:

    - the .xlsx Quokka3 writes next to the .h5 (3.1.2): sheet 'Scalars' = a row of names (Voc, Jsc, FF, eta, ...), a
      row of units, a row of values; sheet 'Curves' holds the JV curve in columns 'Vterm' / 'Jterm' (units row below
      the names). Other layouts: a label with its value to the right, or below (optionally after a units cell);
    - a CSV ('name,value' rows and/or a JV table with columns V and J);
    - the .h5 file (h5py, or the vendored pyfive): 'Scalars/Voc' etc.; 2D/3D datasets (Spatial maps) in `fields`."""
    ext = os.path.splitext(path)[1].lower()
    r = Quokka3Results(source=path)
    if ext == ".csv":
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = [row for row in csv.reader(f) if row]
        jv_v, jv_j, in_jv = [], [], False
        for row in rows:
            if len(row) >= 2 and _match_scalar(row[0]):
                try:
                    _set(r, _match_scalar(row[0]), float(row[1]), _unit_in(row[0]))
                except ValueError:
                    pass
            elif len(row) >= 2 and re.sub(r"[^a-z]", "", row[0].lower()).startswith("v") and \
                    re.sub(r"[^a-z]", "", row[1].lower()).startswith("j"):
                in_jv = True
            elif in_jv:
                try:
                    jv_v.append(float(row[0])); jv_j.append(float(row[1]))
                except ValueError:
                    in_jv = False
        if jv_v:
            v, j = np.array(jv_v), np.array(jv_j)
            r.jv = (v * 1e-3 if np.nanmax(np.abs(v)) > 5 else v, j * 1e-3 if np.nanmax(np.abs(j)) > 1 else j)
    elif ext in (".xlsx", ".xlsm"):
        book = _xlsx_cells(path)
        order = sorted(book, key=lambda s: (s != "Scalars", s))
        for sheet in order:
            cells = book[sheet]
            for (row, col), val in sorted(cells.items()):
                k = _match_scalar(val) if isinstance(val, str) else None
                if not k or getattr(r, k) is not None:
                    continue
                unit = _unit_in(val)
                right = cells.get((row, col + 1))
                if isinstance(right, (int, float)):
                    _set(r, k, right, unit)
                    r.raw[val] = (float(right), unit)
                    continue
                for dr in (1, 2, 3):
                    below = cells.get((row + dr, col))
                    if isinstance(below, str) and dr == 1:
                        unit = unit or below
                    elif isinstance(below, (int, float)):
                        _set(r, k, below, unit)
                        r.raw[val] = (float(below), unit)
                        break
        cv = book.get("Curves", {})
        hv = [(rc, v) for rc, v in cv.items() if v == "Vterm"]
        hj = [(rc, v) for rc, v in cv.items() if v == "Jterm"]
        if hv and hj:
            (rv, cvn), (rj, cj) = hv[0][0], hj[0][0]
            uv, uj = str(cv.get((rv + 1, cvn), "V")).lower(), str(cv.get((rj + 1, cj), "mA/cm2")).lower()
            v = np.array(_column(cv, rv + 1, cvn)) * (1e-3 if uv == "mv" else 1.0)
            j = -np.array(_column(cv, rj + 1, cj)) * (1e-3 if uj == "ma/cm2" else 1.0)
            n = min(len(v), len(j))
            if n:
                r.jv = (v[:n], j[:n])
    elif ext in (".h5", ".hdf5"):
        data = read_h5(path)
        r.raw.update({k: v for k, v in data.items() if np.size(v) == 1})
        for name, v in data.items():
            leaf = name.split("/")[-1]
            k = _match_scalar(leaf)
            if k and np.size(v) == 1 and name.startswith("Scalars/") and getattr(r, k) is None:
                unit = {"voc": "V", "jsc": "mA/cm2", "ff": "%", "eff": "%"}[k]
                _set(r, k, float(np.ravel(v)[0]), unit)
            elif np.ndim(v) >= 2 and np.size(v) > 1:
                r.fields[name] = np.asarray(v)
        if "Curves/Vterm" in data and "Curves/Jterm" in data:
            r.jv = (np.asarray(data["Curves/Vterm"], float), -np.asarray(data["Curves/Jterm"], float) * 1e-3)
    else:
        raise ValueError(f"unsupported Quokka3 results file: {path}")
    return r


def read_log(path: str) -> Quokka3Results:
    """A Quokka3 `<name>_results.log`: the final 'Voc = 0.6222 V', 'Jsc = 35.17 mA/cm2', 'FF = 79.76 %',
    'eta = 17.45 %' lines (4 digits), the core version, and the 'Error: ...' line if the run stopped."""
    r = Quokka3Results(source=path)
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Error"):
            r.error = s
        m = re.match(r"^(Voc|Jsc|FF|eta)\s*=\s*([-+0-9.eE]+)\s*(\S*)\s*$", s)
        if m:
            _set(r, _match_scalar(m.group(1)), float(m.group(2)), m.group(3))
        m = re.match(r"^Quokka3 core version (\S+)(.*)$", s)
        if m:
            r.raw["version"] = (m.group(1) + m.group(2)).strip()
        m = re.match(r"^mesh size = (\d+) elements", s)
        if m:
            r.raw["mesh_elements"] = int(m.group(1))
    return r


def _h5_module():
    """h5py if installed, else the vendored pure-Python reader (picaflor/_vendor/pyfive, BSD-3)."""
    try:
        import h5py
        return h5py
    except ImportError:
        import sys
        vend = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_vendor")
        if vend not in sys.path:
            sys.path.append(vend)
        import pyfive
        return pyfive


def read_h5(path: str) -> dict:
    """Every dataset of a Quokka3 results .h5 as {'Group/name': numpy array} (strings decoded), plus the file
    attributes under '@attrs'. Quokka3 3.1.2 layout: ``Scalars/*``, ``Curves/*``, ``Spatial/*`` (maps indexed [y, x, z]),
    ``PLA/*``, ``CLA/*``, settings (the settings it actually used, one line per entry), ``inputfiles/*``."""
    h5 = _h5_module()
    out = {}
    with h5.File(path, "r") as f:
        def walk(g, prefix):
            for k in g.keys():
                o = g[k]
                name = f"{prefix}{k}"
                if isinstance(o, h5.Group):
                    walk(o, name + "/")
                else:
                    v = o[()]
                    if isinstance(v, np.ndarray) and v.dtype == object:
                        v = [x.decode("utf-8", "replace") if isinstance(x, bytes) else x for x in v]
                    out[name] = v
        walk(f, "")
        out["@attrs"] = {k: (v.decode() if isinstance(v, bytes) else
                             (v.item() if hasattr(v, "item") and np.size(v) == 1 else v))
                         for k, v in f.attrs.items()}
    return out


def used_settings(path: str) -> list:
    """The settings lines Quokka3 stored with its results (keys it did not accept are absent)."""
    return [str(x) for x in read_h5(path).get("settings", [])]


def inspect_h5(path: str) -> list:
    """Names and shapes of every dataset in a Quokka3 .h5 file (to locate outputs the reader misses)."""
    return [(k, np.shape(v)) for k, v in read_h5(path).items() if k != "@attrs"]


if __name__ == "__main__":       # python -m picaflor.quokka3 inspect results.h5 | read results.xlsx | log x.log
    import sys
    if len(sys.argv) >= 3 and sys.argv[1] == "inspect":
        for row in inspect_h5(sys.argv[2]):
            print(*row)
    elif len(sys.argv) >= 3 and sys.argv[1] == "read":
        print(read_results(sys.argv[2]))
    elif len(sys.argv) >= 3 and sys.argv[1] == "log":
        print(read_log(sys.argv[2]))


# ============================================================== simplified 'IBC' syntax (Gate 15-2c, entry (19))
# Keys from Fell's free example IBC_syntax_standard.m (quokka3.com/downloads/examples/IBC_syntax.zip): DomainType
# 'standard' is the symmetry element from the centre of one contact to the centre of the other; one contact per
# region, centred in its skin; a contact's recombination is its skin's 'Contacted' J0.
IBC_LENGTHS = ("CellThickness", "FingerPitch", "NSkin.Width", "NContact.Width", "NFinger.Width", "PContact.Width",
               "PFinger.Width", "GapSkin.Width")
IBC_UNVERIFIED = ("Optical.DefinedGeneration.CorrectToKnownJgen", "Optical.DefinedGeneration.Jgen",
                  "GapSkin.Lumped.Electrical.RsheetEnable")


def _ibc_pattern(d):
    """The device's rear as N skin / gap / P skin with one contact strip at each edge; front uniform, no contact."""
    regs, b3d = regions(d)
    if b3d:
        raise ValueError("the IBC writer handles 2D devices only")
    W = d.width_mm * 1000.0
    eps = 1e-6 * max(1.0, W)
    front = [r for r in regs if r.plane == "front"]
    if any(r.contact_rho > 0 for r in front) or len({(r.rsheet, r.conduction, r.j0) for r in front}) != 1:
        raise ValueError("IBC: the front must be one uncontacted skin")
    rear = sorted([r for r in regs if r.plane == "rear"], key=lambda r: r.x0)
    c = [r for r in rear if r.contact_rho > 0]
    if len(c) != 2 or not (c[0].x0 <= eps and c[1].x1 >= W - eps) or c[0].contact_polarity == c[1].contact_polarity:
        raise ValueError("IBC: one contact strip of each polarity, at x = 0 and at x = W")
    if len({(r.contact_rho) for r in c}) != 1:
        raise ValueError("IBC: both contacts need the same rho_c in this writer")
    out = {"W": W, "front": front[0], "rho_c": c[0].contact_rho}
    for cr, edge in ((c[0], "left"), (c[1], "right")):
        pol = cr.contact_polarity
        skin = [r for r in rear if r.contact_rho == 0 and r.conduction == pol and r.rsheet == cr.rsheet]
        if len(skin) != 1:
            raise ValueError(f"IBC: the {pol} skin must be one region next to its contact")
        sk = skin[0]
        if edge == "left" and abs(sk.x0 - cr.x1) > eps or edge == "right" and abs(sk.x1 - cr.x0) > eps:
            raise ValueError(f"IBC: the {pol} skin must adjoin its contact")
        half = (sk.x1 if edge == "left" else W - sk.x0)
        out["N" if pol == "n-type" else "P"] = dict(width=2 * half, contact_width=2 * (cr.x1 - cr.x0),
                                                     rsheet=cr.rsheet, j0_c=cr.j0, j0_nc=sk.j0, edge=edge)
    gaps = [r for r in rear if r.contact_rho == 0 and r not in
            [x for x in rear if x.rsheet in (out["N"]["rsheet"], out["P"]["rsheet"]) and x.conduction in ("n-type", "p-type")
             and x.rsheet != RSHEET_UNDOPED]]
    if len(gaps) != 1:
        raise ValueError("IBC: exactly one gap region between the skins")
    g = gaps[0]
    out["gap"] = dict(width=g.x1 - g.x0, rsheet=None if g.rsheet == RSHEET_UNDOPED else g.rsheet,
                      conduction=g.conduction, j0=g.j0)
    pitch = 2 * W
    if abs(out["N"]["width"] + out["P"]["width"] + 2 * out["gap"]["width"] - pitch) > 10 * eps:
        raise ValueError("IBC: N + P + 2 gaps must equal the pitch")
    return out


def to_quokka3_ibc(dev: PC3DDevice, *, generation: UserGeneration | None = None, mesh: str = "standard",
                   title: str = "", stem: str = "picaflor", skin_nieff: float | None = None,
                   extra: dict | None = None) -> Quokka3Settings:
    """Quokka3 settings in the simplified 'IBC' syntax (DomainType 'standard') for a 2D PC3D device whose rear is the
    symmetry element: contact of one polarity at x = 0 in its skin, a gap, the other skin with its contact at x = W."""
    d = dev.fitted()
    gen = generation if generation is not None else d.user_generation
    pat = _ibc_pattern(d)
    if mesh not in MESH_QUALITIES:
        raise ValueError(f"mesh must be one of {MESH_QUALITIES}")
    skin_nieff = d.ni if skin_nieff is None else float(skin_nieff)
    lines, unver, not_shared, files = [], [], [], {}

    def put(key, value, note=""):
        com = ""
        if key in IBC_UNVERIFIED or _is_unverified(key) and key != "Bulk.Mesh.Quality":
            unver.append(key)
            com = "  % [unverified key]"
        if note:
            com += ("  % " if not com else " ") + note
        unit = " um" if key in IBC_LENGTHS else ""         # lengths with explicit units: FingerPitch defaults to mm
        lines.append(f"{key} = {_val(value)}{unit};{com}")

    lines += ["% Quokka3 settings written by the picaflor Quokka3 bridge (picaflor.quokka3), simplified 'IBC' syntax,",
              f"% DomainType 'standard' (Quokka3 3.1.2 free). {title or d.description[:100]}",
              "% The free core uses its default Si models (Material.* is ignored); picaflor's matching physics is",
              f"% Physics.quokka3_free(skin_nieff={_num(skin_nieff)}). Keep the .csv files with this file.", ""]
    put("Syntax", "IBC")
    put("DomainType", "standard")
    put("CellThickness", d.height_um, "um")
    put("FingerPitch", 2 * pat["W"], "um")
    N, P, G = pat["N"], pat["P"], pat["gap"]
    put("NSkin.Width", N["width"], "um")
    put("NContact.Width", N["contact_width"], "um")
    put("NContact.OhmicResistivity", pat["rho_c"], "ohm cm2 (PC3D rho_c)")
    put("NFinger.Width", N["contact_width"], "um (metal = contact, as PC3D)")
    put("PSkin.WidthFromPitch", 1, f"P = pitch - N - 2 gaps = {_num(P['width'])} um")
    put("PContact.Width", P["contact_width"], "um")
    put("PContact.OhmicResistivity", pat["rho_c"], "ohm cm2 (PC3D rho_c)")
    put("PFinger.Width", P["contact_width"], "um (metal = contact, as PC3D)")
    put("NPShunt.Enable", 0, "PC3D has no N/P interface shunt")
    lines.append("")
    put("Thermal.T", d.temperature_c + 273.15, "K")
    put("Bulk.Mesh.Quality", mesh)
    put("Bulk.BackgroundDoping.SettingType", "NA-ND")
    put("Bulk.BackgroundDoping.NA", d.doping if d.p_type else 0.0, "cm-3")
    put("Bulk.BackgroundDoping.ND", 0.0 if d.p_type else -d.doping, "cm-3")
    put("Bulk.Electrical.Recombination.Type", "intrinsic plus SRH")
    put("Bulk.Electrical.Recombination.SRH(1).Type", "tau-Et")
    put("Bulk.Electrical.Recombination.SRH(1).Et_Ei", 0.0, "eV, mid-gap as PC3D")
    put("Bulk.Electrical.Recombination.SRH(1).taun", d.tau_n * 1e6, "us")
    put("Bulk.Electrical.Recombination.SRH(1).taup", d.tau_p * 1e6, "us")
    lines.append("")
    put("ExternalCircuit.Enable", 1)
    put("ExternalCircuit.Rseries", d.series_r, "ohm cm2 (PC3D lumped Rs)")
    put("ExternalCircuit.Rshunt", 1e10, "ohm cm2 (PC3D has no shunt)")
    put("ExternalCircuit.DiodeJ0", 0)
    put("ExternalCircuit.DiodeIdeality", 1)
    lines.append("")
    put("Solver.SolutionType", "light JV-curve")
    put("Solver.JVCurve.VtermStepSize", "standard")
    put("Solver.Electrical.MetalModelType", "constant-potential")
    put("Solver.Electrical.SkinJ0nieff.Type", "user-const")
    put("Solver.Electrical.SkinJ0nieff.Const", skin_nieff, "cm-3: skin J0 refer to this n_i,eff")
    lines.append("")
    f = pat["front"]
    put("FullFrontSkin.ElectricalModelType", "lumped")
    if f.rsheet == RSHEET_UNDOPED:
        put("FullFrontSkin.Lumped.Electrical.RsheetEnable", 0, "PC3D: undoped, no lateral conduction")
    else:
        put("FullFrontSkin.Lumped.Electrical.RsheetEnable", 1)
        put("FullFrontSkin.Lumped.Electrical.Rsheet", f.rsheet, "ohm/sq")
        put("FullFrontSkin.Lumped.Electrical.ConductionType", f.conduction)
    put("FullFrontSkin.Lumped.Electrical.NonContactedRecombination.ModelType", "J0")
    put("FullFrontSkin.Lumped.Electrical.NonContactedRecombination.J0", f.j0, "A/cm2 (PC3D J01)")
    for name, sk in (("NSkin", N), ("PSkin", P)):
        lines.append("")
        put(f"{name}.ElectricalModelType", "lumped")
        put(f"{name}.Lumped.Electrical.RsheetEnable", 1)
        put(f"{name}.Lumped.Electrical.Rsheet", sk["rsheet"], "ohm/sq")
        for w, jj in (("NonContacted", sk["j0_nc"]), ("Contacted", sk["j0_c"])):
            put(f"{name}.Lumped.Electrical.{w}Recombination.ModelType", "J0")
            put(f"{name}.Lumped.Electrical.{w}Recombination.J0", jj, "A/cm2 (PC3D J01)")
    lines.append("")
    put("GapSkin.Enable", 1)
    put("GapSkin.Width", G["width"], "um")
    put("GapSkin.ElectricalModelType", "lumped")
    if G["rsheet"] is None:
        put("GapSkin.Lumped.Electrical.RsheetEnable", 0, "PC3D: undoped, no lateral conduction")
    else:
        put("GapSkin.Lumped.Electrical.RsheetEnable", 1)
        put("GapSkin.Lumped.Electrical.Rsheet", G["rsheet"], "ohm/sq")
        put("GapSkin.Lumped.Electrical.ConductionType", G["conduction"])
    put("GapSkin.Lumped.Electrical.NonContactedRecombination.ModelType", "J0")
    put("GapSkin.Lumped.Electrical.NonContactedRecombination.J0", G["j0"], "A/cm2 (PC3D J01)")
    lines.append("")
    if gen is not None:
        if gen.x_um is not None:
            raise ValueError("Quokka3's defined generation is a depth profile; a G(x, z) table cannot be written")
        fn = f"{stem}_generation.csv"
        files[fn] = _table_text(list(zip(gen.z_um, gen.g)))
        jgen = float(np.trapezoid(np.asarray(gen.g), np.asarray(gen.z_um) * 1e-4)) * 1.602176634e-19 * 1e3
        put("Optical.GenerationModelType", "defined-generation")
        put("Optical.DefinedGeneration.Type", "profile")
        put("Optical.DefinedGeneration.Profile.Type", "file")
        put("Optical.DefinedGeneration.Profile.File", fn, "depth from the front (um), G (cm-3 s-1)")
        put("Optical.DefinedGeneration.CorrectToKnownJgen", 1, "Quokka3 re-integrates the profile on its mesh")
        put("Optical.DefinedGeneration.Jgen", jgen, "mA/cm2 = trapezoid integral of the table")
        put("Optical.DefinedGeneration.IlluminationSide", "front")
        put("Optical.DefinedGeneration.IlluminationIntensity", 100, "mW/cm2 (for the efficiency)")
    else:
        not_shared.append("generation: no user profile given; Quokka3 optics are not matched to PC3D's")
    if any(r.j02 for r in regions(d)[0]) or any(r.gsh for r in regions(d)[0]):
        not_shared.append("skin J02 / Gsh: not written")
    not_shared.append("bulk physics: Quokka3 free uses its defaults (compare with Physics.quokka3_free)")
    for k, v in (extra or {}).items():
        put(k, v)
    lines += ["", "% Not carried over from the PC3D device:"] + [f"%   {x}" for x in not_shared]
    return Quokka3Settings(text="\n".join(lines) + "\n", not_shared=not_shared, unverified=sorted(set(unver)),
                           files=files)


def _shared_ibc_from_device(dev, skin_nieff=None):
    d = dev.fitted()
    pat = _ibc_pattern(d)
    f = pat["front"]
    out = {"Wz_um": d.height_um, "T_K": d.temperature_c + 273.15, "NA": d.doping if d.p_type else 0.0,
           "ND": 0.0 if d.p_type else -d.doping, "taun_us": d.tau_n * 1e6, "taup_us": d.tau_p * 1e6,
           "Rseries": d.series_r, "skin_nieff": d.ni if skin_nieff is None else float(skin_nieff),
           "pitch": 2 * pat["W"], "rho_c": pat["rho_c"],
           "front": {"rsheet": None if f.rsheet == RSHEET_UNDOPED else f.rsheet, "j0": f.j0},
           "gap": {"width": pat["gap"]["width"], "rsheet": pat["gap"]["rsheet"], "j0": pat["gap"]["j0"]}}
    for k in ("N", "P"):
        sk = pat[k]
        out[k] = {"width": sk["width"], "contact_width": sk["contact_width"], "rsheet": sk["rsheet"],
                  "j0_c": sk["j0_c"], "j0_nc": sk["j0_nc"]}
    g = d.user_generation
    if g is not None:
        out["gen_z_um"] = list(g.z_um)
        out["gen_G"] = list(g.g)
    return out


def _shared_ibc_from_settings(kv):
    rs = lambda p: kv[p + ".Lumped.Electrical.Rsheet"] if kv.get(p + ".Lumped.Electrical.RsheetEnable") == 1.0 else None
    pitch, gapw, nw = kv["FingerPitch"], kv["GapSkin.Width"], kv["NSkin.Width"]
    pw = pitch - nw - 2 * gapw if kv.get("PSkin.WidthFromPitch") == 1.0 else kv["PSkin.Width"]
    out = {"Wz_um": kv["CellThickness"], "T_K": kv["Thermal.T"], "NA": kv["Bulk.BackgroundDoping.NA"],
           "ND": kv["Bulk.BackgroundDoping.ND"], "taun_us": kv["Bulk.Electrical.Recombination.SRH(1).taun"],
           "taup_us": kv["Bulk.Electrical.Recombination.SRH(1).taup"], "Rseries": kv["ExternalCircuit.Rseries"],
           "skin_nieff": kv["Solver.Electrical.SkinJ0nieff.Const"], "pitch": pitch,
           "rho_c": kv["NContact.OhmicResistivity"],
           "front": {"rsheet": rs("FullFrontSkin"),
                     "j0": kv["FullFrontSkin.Lumped.Electrical.NonContactedRecombination.J0"]},
           "gap": {"width": gapw, "rsheet": rs("GapSkin"),
                   "j0": kv["GapSkin.Lumped.Electrical.NonContactedRecombination.J0"]}}
    for k, w in (("N", nw), ("P", pw)):
        out[k] = {"width": w, "contact_width": kv[f"{k}Contact.Width"], "rsheet": rs(f"{k}Skin"),
                  "j0_c": kv[f"{k}Skin.Lumped.Electrical.ContactedRecombination.J0"],
                  "j0_nc": kv[f"{k}Skin.Lumped.Electrical.NonContactedRecombination.J0"]}
    gt = kv.get("Optical.DefinedGeneration.Profile.Table")
    if kv.get("Optical.GenerationModelType") == "defined-generation" and gt:
        out["gen_z_um"] = [r[0] for r in gt]
        out["gen_G"] = [r[1] for r in gt]
    return out

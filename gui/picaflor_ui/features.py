"""Optical model, illumination shapes and bulk defects of a case.

Three optional blocks of a case, all off in a case that does not have them:

* ``optics_model``: the generation of the front light comes from PC3D's optics (the default), from Text-Z optics
  (``picaflor.textz``) or from a table that the person types (``picaflor.generation.UserGeneration``).
* ``light_shape``: the spatial shape of the light on each face (``picaflor.device.Shape``).
* ``defects``: the bulk point, line and plane defects (the defect fields of ``PC3DDevice``).

Each block is validated here in plain words, turned into engine objects by ``apply_features`` (the one place that
``cases.build_device`` calls) and written out as lines of the exported script by ``script_lines``, which uses the same
dictionaries so that the script and ``build_device`` agree bit for bit. ``run_view`` reduces a case to what changes the
results, so that a feature that is off, or an input that does not matter for the chosen shape, leaves the key of a run alone.
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import numpy as np

from .cases import CaseError, _num

# ---------------------------------------------------------------- defaults (illustrative values, no reference claimed)
SHAPES = ("Uniform", "Point", "Line")
LINE_DIRECTIONS = ("Face", "Side", "Diagonal")
LINE_SHAPES = ("Gaussian", "Box")
AXES = ("Side", "Face", "Top")
TEXTZ_MODELS = ("green", "4n2", "mcintosh", "user", "basore")
BASORE_PASSES = ("diffuse", "specular")
PROJECTIONS = ("spectral", "linear")
MODES = ("pc3d", "textz", "profile")
DEFECT_KINDS = ("point", "line", "plane")
MAX_TABLE = 2000
TEXTZ_POINTS = 400            # depth points of the Text-Z generation (the engine's default)

#: values that "Example values" fills in: typical-order numbers chosen for the illustration
TEXTZ_EXAMPLE = {"t_ext": 0.95, "model": "green", "n": 3.6}
PROFILE_EXAMPLE_DEPTH_UM = 200.0


def default_textz() -> dict:
    return {"t_ext": 0.95, "t_ext_table": [], "model": "green", "n": 3.6, "n_table": [],
            "z_table": [[1.0, 4.0], [100.0, 8.0], [10000.0, 30.0]],
            "z0": 20.0, "zinf": 4.0, "zp": 1.0,
            "basore": {"rf1": 0.05, "rfn": 0.9, "rb1": 0.9, "rbn": 0.9, "rear": "diffuse", "front": "diffuse"},
            "theta1_deg": 0.0, "spectral": False}


def default_profile(height_um: float = 200.0) -> dict:
    """A table that starts uniform (an exponential would suggest a spectrum): two lines, front and rear."""
    return {"table": [[0.0, 1e19], [float(height_um), 1e19]], "x_um": [], "projection": "spectral", "conserve": True}


def default_optics_model(height_um: float = 200.0) -> dict:
    return {"mode": "pc3d", "textz": default_textz(), "profile": default_profile(height_um)}


def default_shape() -> dict:
    return {"shape": "Uniform", "point_x": 50.0, "point_y": 50.0, "point_z": 0.0, "point_diameter": 0.1,
            "line_direction": "Face", "line_shape": "Gaussian", "line_peak": 50.0, "line_width": 0.1}


def default_light_shape() -> dict:
    return {"front": default_shape(), "rear": default_shape()}


def default_defects() -> dict:
    """Illustrative values (typical orders of magnitude chosen for the example, no reference claimed): each one costs a few tens
    of millivolts at most in a cell of about a millimetre. The engine's own defaults (1e-9 A, 1e-8 A/cm, 1e-7 A/cm²) are much
    stronger. Since the engine's Gate ER12 the line at 1e-8 A/cm gives a light I–V on the PERC example, but its dark I–V still
    ends with the engine's sentence (a line in a 2D cell is a point sink of the cross-section, as in OM118), so the weaker line
    value stays (Entry 74, re-statement of G37-2)."""
    return {"point": {"on": False, "x": 50.0, "y": 50.0, "z": 50.0, "io": 1e-16, "n": 1.0},
            "line": {"on": False, "x": 50.0, "y": 100.0, "z": 50.0, "io": 1e-15, "n": 1.0, "direction": "Face"},
            "plane": {"on": False, "x": 50.0, "y": 100.0, "z": 100.0, "io": 1e-13, "n": 1.0, "direction": "Side"}}


def spec() -> dict:
    """What the page needs to build its forms."""
    return {"modes": list(MODES), "textz_models": list(TEXTZ_MODELS), "basore_passes": list(BASORE_PASSES),
            "projections": list(PROJECTIONS), "shapes": list(SHAPES), "line_directions": list(LINE_DIRECTIONS),
            "line_shapes": list(LINE_SHAPES), "axes": list(AXES),
            "defaults": {"optics_model": default_optics_model(), "light_shape": default_light_shape(),
                         "defects": default_defects()},
            "max_table": MAX_TABLE, "eqe_sentences": _eqe_sentences()}


def _eqe_sentences() -> dict:
    """The engine's sentences of a refused quantum efficiency (``picaflor.robust``), for the note of the Problem tab."""
    from picaflor.robust import EQE_PROFILE, EQE_TEXTZ_NOT_SPECTRAL, EQE_TEXTZ_REAR
    return {"profile": EQE_PROFILE, "textz_not_spectral": EQE_TEXTZ_NOT_SPECTRAL, "textz_rear": EQE_TEXTZ_REAR}


# ---------------------------------------------------------------- from a device (a new case) ...
def optics_model_to_case(dev) -> dict:
    return default_optics_model(float(dev.height_um))


def _shape_to_case(sh) -> dict:
    return {"shape": sh.shape, "point_x": float(sh.point_x), "point_y": float(sh.point_y), "point_z": float(sh.point_z),
            "point_diameter": float(sh.point_diameter), "line_direction": sh.line_direction, "line_shape": sh.line_shape,
            "line_peak": float(sh.line_peak), "line_width": float(sh.line_width)}


def light_shape_to_case(dev) -> dict:
    return {"front": _shape_to_case(dev.illumination.front), "rear": _shape_to_case(dev.illumination.rear)}


def defects_to_case(dev) -> dict:
    """The defects of a device; one that is off is shown with the illustrative values (the file's values for an off defect are
    the engine's strong defaults, which a person switching it on would not want)."""
    out = default_defects()
    for i, k in enumerate(DEFECT_KINDS):
        if not dev.defects_enabled[i]:
            continue
        x, y, z = (float(v) for v in dev.defect_position[i])
        d = {"on": True, "x": x, "y": y, "z": z, "io": float(dev.defect_io[i]), "n": float(dev.defect_n[i])}
        if k == "line":
            d["direction"] = dev.line_defect_direction
        if k == "plane":
            d["direction"] = dev.plane_defect_direction
        out[k] = d
    return out


# ---------------------------------------------------------------- validation
def _table(raw, label, cols, lo_rows=1, increasing=0, positive=()):
    """A list of rows of ``cols`` numbers; column ``increasing`` strictly increases; the columns in ``positive`` are above 0."""
    if not isinstance(raw, list):
        raise CaseError(f"{label} must be a list of lines.")
    if len(raw) < lo_rows:
        raise CaseError(f"{label} needs at least {lo_rows} line{'s' if lo_rows > 1 else ''}.")
    if len(raw) > MAX_TABLE:
        raise CaseError(f"{label} has more than {MAX_TABLE} lines.")
    out = []
    for i, r in enumerate(raw):
        if not isinstance(r, list) or len(r) != cols:
            raise CaseError(f"{label}, line {i + 1}: {cols} numbers are needed.")
        out.append([_num(v, f"{label}, line {i + 1}") for v in r])
    if increasing is not None:
        col = [r[increasing] for r in out]
        if any(b <= a for a, b in zip(col, col[1:])):
            raise CaseError(f"{label}: the first column must increase from line to line.")
    for c in positive:
        if any(r[c] <= 0 for r in out):
            raise CaseError(f"{label}: every number in column {c + 1} must be above 0.")
    return out


def optics_model_of(case: dict):
    """The validated optical model of a case, or None when the PC3D optics are used."""
    om = case.get("optics_model")
    if om is None:
        return None
    if not isinstance(om, dict):
        raise CaseError("The optical model must be a JSON object.")
    mode = om.get("mode", "pc3d")
    if mode not in MODES:
        raise CaseError("The optical model must be the PC3D optics, Text-Z or a generation profile.")
    if mode == "pc3d":
        return None
    if mode == "textz":
        return {"mode": "textz", "textz": _textz_of(om.get("textz"))}
    return {"mode": "profile", "profile": _profile_of(om.get("profile"))}


def _textz_of(raw) -> dict:
    if not isinstance(raw, dict):
        raise CaseError("Text-Z needs its settings.")
    s = {}
    if raw.get("t_ext_table"):
        s["t_ext_table"] = _table(raw["t_ext_table"], "External transmission", 2, 1, 0)
        for r in s["t_ext_table"]:
            if not 250 <= r[0] <= 2500:
                raise CaseError("External transmission: wavelengths must lie between 250 and 2500 nm.")
            if not 0 <= r[1] <= 1:
                raise CaseError("External transmission: values must lie between 0 and 1.")
        s["t_ext"] = None
    else:
        s["t_ext"] = _num(raw.get("t_ext"), "External transmission", lo=0, hi=1)
        s["t_ext_table"] = []
    model = raw.get("model")
    if model not in TEXTZ_MODELS:
        raise CaseError("The path-length model must be one of Green, 4n², McIntosh, a table of Z, or the extended Basore model.")
    s["model"] = model
    s["n"], s["n_table"] = None, []
    if model in ("green", "4n2"):
        if raw.get("n_table"):
            s["n_table"] = _table(raw["n_table"], "Refractive index", 2, 1, 0, (1,))
        else:
            s["n"] = _num(raw.get("n"), "Refractive index", lo=1, hi=8)
    s["z_table"] = None
    if model == "user":
        s["z_table"] = _table(raw.get("z_table"), "Z against absorption coefficient", 2, 2, 0, (0, 1))
    s["z0"] = s["zinf"] = s["zp"] = None
    if model == "mcintosh":
        s["z0"] = _num(raw.get("z0"), "Z at zero absorption (Z0)", lo=0, strict_lo=True, hi=500)
        s["zinf"] = _num(raw.get("zinf"), "Z at strong absorption (Z∞)", lo=0, strict_lo=True, hi=500)
        s["zp"] = _num(raw.get("zp"), "Zp", lo=0, strict_lo=True, hi=500)
    s["basore"] = None
    if model == "basore":
        b = raw.get("basore")
        if not isinstance(b, dict):
            raise CaseError("The extended Basore model needs its reflectances.")
        s["basore"] = {k: _num(b.get(k), lab, lo=0, hi=1) for k, lab in (
            ("rf1", "First-pass front reflectance"), ("rfn", "Later-pass front reflectance"),
            ("rb1", "First-pass rear reflectance"), ("rbn", "Later-pass rear reflectance"))}
        for k, lab in (("rear", "rear"), ("front", "front")):
            if b.get(k) not in BASORE_PASSES:
                raise CaseError(f"The {lab} pass of the extended Basore model must be diffuse or specular.")
            s["basore"][k] = b[k]
    s["theta1_deg"] = _num(raw.get("theta1_deg", 0.0), "First-pass angle", lo=0, hi=89.9)
    sp = raw.get("spectral", False)
    if not isinstance(sp, bool):
        raise CaseError("Text-Z: keeping the wavelengths is on or off.")
    if sp:                                  # written only when on, so that a stored case without the entry keeps its key
        s["spectral"] = True
    return s


def _profile_of(raw) -> dict:
    if not isinstance(raw, dict):
        raise CaseError("The generation profile needs its table.")
    x = raw.get("x_um") or []
    if not isinstance(x, list):
        raise CaseError("The lateral positions must be a list of numbers, or empty for a profile of depth only.")
    x = [_num(v, "Lateral position") for v in x]
    if x and len(x) < 2:
        raise CaseError("A profile over the width needs at least two lateral positions, or none for a profile of depth only.")
    if any(b <= a for a, b in zip(x, x[1:])):
        raise CaseError("The lateral positions must increase.")
    cols = 1 + max(1, len(x))
    tab = _table(raw.get("table"), "Generation profile", cols, 2, 0)
    if tab[0][0] < 0:
        raise CaseError("Generation profile: depths cannot be negative.")
    if any(v < 0 for r in tab for v in r[1:]):
        raise CaseError("Generation profile: the generation cannot be negative.")
    if not any(v > 0 for r in tab for v in r[1:]):
        raise CaseError("Generation profile: there is no light in it (all values are zero).")
    proj = raw.get("projection", "spectral")
    if proj not in PROJECTIONS:
        raise CaseError("The projection must be spectral or linear.")
    return {"table": tab, "x_um": x, "projection": proj, "conserve": bool(raw.get("conserve", True))}


def _shape_of(raw, label) -> dict:
    if not isinstance(raw, dict):
        raise CaseError(f"The {label} light shape must be a JSON object.")
    sh = raw.get("shape", "Uniform")
    if sh not in SHAPES:
        raise CaseError(f"The {label} light shape must be uniform, a point or a line.")
    out = {"shape": sh}
    if sh == "Point":
        out["point_x"] = _num(raw.get("point_x"), f"{label} spot position along x", lo=0, hi=100)
        out["point_y"] = _num(raw.get("point_y"), f"{label} spot position along y", lo=0, hi=100)
        out["point_z"] = _num(raw.get("point_z", 0.0), f"{label} spot depth", lo=0, hi=100)
        out["point_diameter"] = _num(raw.get("point_diameter"), f"{label} spot diameter", lo=0, strict_lo=True, hi=1000)
    elif sh == "Line":
        if raw.get("line_direction") not in LINE_DIRECTIONS:
            raise CaseError(f"The {label} line must run along the face, the side or the diagonal.")
        if raw.get("line_shape") not in LINE_SHAPES:
            raise CaseError(f"The {label} line must be Gaussian or a box.")
        out["line_direction"] = raw["line_direction"]
        out["line_shape"] = raw["line_shape"]
        out["line_peak"] = _num(raw.get("line_peak"), f"{label} line position", lo=0, hi=100)
        out["line_width"] = _num(raw.get("line_width"), f"{label} line width", lo=0, strict_lo=True, hi=1000)
    return out


def light_shape_of(case: dict):
    """The validated light shapes (a dict front/rear with only the fields that matter), or None when both are uniform."""
    ls = case.get("light_shape")
    if ls is None:
        return None
    if not isinstance(ls, dict):
        raise CaseError("The light shape must be a JSON object.")
    out = {"front": _shape_of(ls.get("front", {}), "front"), "rear": _shape_of(ls.get("rear", {}), "rear")}
    if out["front"]["shape"] == "Uniform" and out["rear"]["shape"] == "Uniform":
        return None
    return out


def defects_of(case: dict):
    """The validated defects (only the ones that are on), or None when none is on."""
    df = case.get("defects")
    if df is None:
        return None
    if not isinstance(df, dict):
        raise CaseError("The defects must be a JSON object.")
    out = {}
    for k in DEFECT_KINDS:
        d = df.get(k)
        if not isinstance(d, dict):
            raise CaseError(f"The {k} defect needs its settings.")
        if not d.get("on"):
            continue
        s = {"on": True}
        for key, lab in (("x", "along x"), ("y", "along y"), ("z", "in depth")):
            s[key] = _num(d.get(key), f"The {k} defect position {lab}", lo=0, hi=100)
        s["io"] = _num(d.get("io"), f"The {k} defect saturation current", lo=0, strict_lo=True)
        s["n"] = _num(d.get("n"), f"The {k} defect ideality factor", lo=0.5, hi=4)
        if k in ("line", "plane"):
            if d.get("direction") not in AXES:
                raise CaseError(f"The {k} defect direction must be side, face or top.")
            s["direction"] = d["direction"]
        out[k] = s
    return out or None


# ---------------------------------------------------------------- engine objects
def textz_kwargs(s: dict) -> dict:
    """The keyword arguments of ``TextZ`` of validated Text-Z settings (the script prints exactly these)."""
    kw = {"t_ext": tuple(tuple(r) for r in s["t_ext_table"]) if s["t_ext_table"] else s["t_ext"], "model": s["model"],
          "theta1_deg": s["theta1_deg"]}
    if s["model"] in ("green", "4n2"):
        kw["n"] = tuple(tuple(r) for r in s["n_table"]) if s["n_table"] else s["n"]
    if s["model"] == "user":
        kw["z_table"] = tuple(tuple(r) for r in s["z_table"])
    if s["model"] == "mcintosh":
        kw.update(z0=s["z0"], zinf=s["zinf"], zp=s["zp"])
    if s["model"] == "basore":
        kw["basore"] = dict(s["basore"])
    if s.get("spectral"):
        kw["spectral"] = True
    return kw


def profile_kwargs(s: dict) -> dict:
    """The keyword arguments of ``UserGeneration`` of a validated profile."""
    tab = s["table"]
    z = [r[0] for r in tab]
    if s["x_um"]:
        g = [[r[1 + ix] for r in tab] for ix in range(len(s["x_um"]))]      # row-major [ix, iz]
        g = [v for row in g for v in row]
        return {"z_um": tuple(z), "g": tuple(g), "x_um": tuple(s["x_um"]), "conserve": s["conserve"], "projection": s["projection"]}
    return {"z_um": tuple(z), "g": tuple(r[1] for r in tab), "conserve": s["conserve"], "projection": s["projection"]}


def shape_object(d: dict):
    from picaflor.device import Shape
    base = default_shape()
    base.update(d)
    return Shape(**base)


def defect_fields(df) -> dict:
    """The defect fields of ``PC3DDevice`` for validated defects (None: all three off, the engine's own default positions)."""
    base = default_defects()
    enable, pos, io, n = [], [], [], []
    ldir, pdir = "Face", "Side"
    for k in DEFECT_KINDS:
        d = (df or {}).get(k)
        src = d if d else base[k]
        enable.append("Enable" if d else "Disable")
        pos.append((float(src["x"]), float(src["y"]), float(src["z"])))
        io.append(float(src["io"]))
        n.append(float(src["n"]))
        if k == "line":
            ldir = src["direction"]
        if k == "plane":
            pdir = src["direction"]
    return {"enable_defects": tuple(enable), "defect_position": tuple(pos), "defect_io": tuple(io), "defect_n": tuple(n),
            "line_defect_direction": ldir, "plane_defect_direction": pdir}


def needs_3d_reasons(dev) -> list:
    """Which settings need the 3D solver: plain phrases (empty when none)."""
    il = dev.illumination
    out = []
    if il.b_spectrum or il.b_mono:
        for side, sh in (("front", il.front), ("rear", il.rear)):
            if sh.shape == "Point":
                out.append(f"a spot of light on the {side} face")
            if sh.shape == "Line" and sh.line_direction != "Face":
                out.append(f"a line of light along the {sh.line_direction.lower()} on the {side} face")
    point, line, plane = dev.defects_enabled
    if point:
        out.append("a point defect")
    if line and (dev.line_defect_direction != "Face" or dev.defect_position[1][1] < 100):
        out.append("a line defect that is not along the face from edge to edge")
    if plane and (dev.plane_defect_direction == "Face" or dev.defect_position[2][1] < 100):
        out.append("a plane defect that does not span the cell length")
    return out


def apply_features(dev, case: dict):
    """The device with the light shapes, defects and optical model of the case applied (``dev`` is the device built from
    the rest of the case, thickness and width included)."""
    ls = light_shape_of(case)
    f = {} if ls is None else {"front": shape_object(ls["front"]), "rear": shape_object(ls["rear"])}
    il = replace(dev.illumination, front=f.get("front", shape_object({})), rear=f.get("rear", shape_object({})))
    dev = replace(dev, illumination=il, **defect_fields(defects_of(case)))
    om = optics_model_of(case)
    if om is None:
        return dev
    from picaflor.generation import UserGeneration
    from picaflor.textz import TextZ, textz_device
    try:
        if om["mode"] == "textz":
            dev = textz_device(dev, TextZ(**textz_kwargs(om["textz"])).check(), TEXTZ_POINTS)
        else:
            ug = UserGeneration(**profile_kwargs(om["profile"]))
            ug._check_cover(dev.width, dev.height)
            dev = replace(dev, user_generation=ug)
    except ValueError as e:
        raise CaseError(_plain(str(e))) from e
    return dev


def _plain(msg: str) -> str:
    msg = msg.replace("generation profile covers", "The generation profile covers").replace("TextZ: ", "Text-Z: ")
    if msg.startswith("2D generation profile"):
        msg = "The 2D generation profile must cover the device width."
    return msg[0].upper() + msg[1:]


def eqe_unavailable(case: dict) -> bool:
    """True when the engine will refuse the quantum efficiency of this case (``eqe_refusal``)."""
    return eqe_refusal(case) is not None


def eqe_refusal(case: dict):
    """The engine's sentence (``picaflor.robust``) for a quantum efficiency it will refuse, or None. The three conditions are
    those of ``Simulation._eqe_textz``: a generation profile; Text-Z without the wavelengths kept; Text-Z with the
    quantum efficiency on the rear side. The run itself asks the engine; this is for the estimate and the Problem tab."""
    from picaflor.robust import EQE_PROFILE, EQE_TEXTZ_NOT_SPECTRAL, EQE_TEXTZ_REAR
    try:
        om = optics_model_of(case)
    except CaseError:
        return None
    if om is None:
        return None
    if om["mode"] == "profile":
        return EQE_PROFILE
    if not om["textz"].get("spectral"):
        return EQE_TEXTZ_NOT_SPECTRAL
    if ((case.get("tasks") or {}).get("eqe") or {}).get("side", "Front") == "Rear":
        return EQE_TEXTZ_REAR
    return None


# ---------------------------------------------------------------- what changes the results
def run_view(case: dict) -> dict:
    """The case reduced to what changes its results: the features that are off, and the inputs that do not matter for the
    chosen shape, model or direction, are left out (so the keys of stored runs stay, and an input that is hidden does not
    change a key). A case that cannot be validated is returned unchanged; the run refuses it."""
    out = dict(case)
    for k in ("optics_model", "light_shape", "defects"):
        out.pop(k, None)
    try:
        om = optics_model_of(case)
        ls = light_shape_of(case)
        df = defects_of(case)
    except CaseError:
        for k in ("optics_model", "light_shape", "defects"):
            if k in case:
                out[k] = case[k]
        return out
    if om is not None:
        out["optics_model"] = om
    if ls is not None:
        out["light_shape"] = ls
    if df is not None:
        out["defects"] = df
    return out


# ---------------------------------------------------------------- previews
def _textz_object(case):
    from picaflor.textz import TextZ
    om = optics_model_of(case)
    if om is None or om["mode"] != "textz":
        return None
    return TextZ(**textz_kwargs(om["textz"])).check()


def optics_preview(case: dict) -> dict:
    """The generation the optical model gives, for the chart: G(z), J_G, and for Text-Z the absorbed fraction and Z
    against wavelength. Nothing is solved."""
    from . import cases
    dev = cases.build_device(case)
    om = optics_model_of(case)
    out = {"mode": "pc3d" if om is None else om["mode"], "height_um": float(dev.height_um)}
    if om is None:
        return out
    from picaflor.units import Q
    ug = dev.user_generation
    z = np.asarray(ug.z_um, float)
    tab = ug.table
    g = tab[0] if tab.shape[0] == 1 else np.trapezoid(tab, np.asarray(ug.x_um, float), axis=0) / (ug.x_um[-1] - ug.x_um[0])
    out.update(z_um=z.tolist(), g=g.tolist(), two_d=bool(ug.x_um is not None))
    integral = ug.profile_integral(dev.width, dev.height)             # cm⁻² s⁻¹
    out["integral"] = float(integral)
    out["j_g"] = float(Q * integral)
    if om["mode"] == "textz":
        from picaflor.textz import spectrum_rows
        tz = _textz_object(case)
        w = float(dev.height_um) * 1e-4
        rows = spectrum_rows(dev, dev.illumination.front_suns)
        step = max(1, len(rows) // 150)
        lam, ag, zz = [], [], []
        for lm, phi, alpha in rows[::step]:
            lam.append(lm)
            ag.append(float(tz.text(lm)) * float(tz.absorbed(alpha, lm, w)))
            zz.append(float(tz.z(alpha, lm, w)))
        out.update(lam_nm=lam, absorbed=ag, z=zz, j_g_textz=float(tz.jg(dev)))
    return out


def shape_preview(case: dict, nx: int = 41, ny: int = 41) -> dict:
    """The map of each light shape (peak 1) over the face, the average of the map, and the defects, for the drawing."""
    from . import cases
    from picaflor.device import illumination_uniformity
    dev = cases.build_device(case)
    il = dev.illumination
    out = {"width_mm": float(dev.width_mm), "length_mm": float(dev.length_mm), "nx": nx, "ny": ny, "maps": {}}
    for side in ("front", "rear"):
        sh = il.front if side == "front" else il.rear
        a = illumination_uniformity(il, side, dev.width, dev.length, nx, ny)
        lit = (il.front_suns if side == "front" else il.rear_suns) > 0 or (il.front_power if side == "front" else il.rear_power) > 0
        out["maps"][side] = {"shape": sh.shape, "map": a.tolist(), "average": float(a.sum() / a.size) if a.size else 0.0,
                             "peak": float(a.max()), "lit": bool(lit), "buried": bool(sh.shape == "Point" and sh.point_z > 0)}
    df = defects_of(case) or {}
    out["defects"] = df
    out["needs_3d"] = needs_3d_reasons(dev)
    return out


# ---------------------------------------------------------------- the exported script
def script_lines(case: dict) -> list:
    """Lines that apply the features to ``dev`` in the exported script (after the device is built)."""
    L = []
    a = L.append
    ls = light_shape_of(case)
    df = defects_of(case)
    om = optics_model_of(case)
    if ls is None and df is None and om is None:
        return L
    a("# Light shape, bulk defects and optical model of the case.")
    a("from picaflor.device import Shape")
    base = default_shape()
    if ls is None:
        a("dev = replace(dev, illumination=replace(dev.illumination, front=Shape(), rear=Shape()))")
    else:
        for side in ("front", "rear"):
            kw = dict(base)
            kw.update(ls[side])
            a(f"{side}_shape = Shape(**{kw!r})")
        a("dev = replace(dev, illumination=replace(dev.illumination, front=front_shape, rear=rear_shape))")
    fields = defect_fields(df)
    a("dev = replace(dev, **%r)" % fields)
    if om is not None:
        if om["mode"] == "textz":
            a("from picaflor.textz import TextZ, textz_device")
            a("dev = textz_device(dev, TextZ(**%r).check(), %d)" % (textz_kwargs(om["textz"]), TEXTZ_POINTS))
        else:
            a("from picaflor.generation import UserGeneration")
            a("dev = replace(dev, user_generation=UserGeneration(**%r))" % (profile_kwargs(om["profile"]),))
    a("")
    return L

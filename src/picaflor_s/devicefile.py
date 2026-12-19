"""PC3S device files: PC3S v1.0's own text format, read and written without Excel.

PC3S saves a device with its "Save" button (``FileHandling.SaveFileContents``) as lines ``Group.Name=value``::

    Program.Name=PC3S
    Program.Version=Version 1.0  Dec 2020
    Dashboard.ContactVoltage=0.5
    ...
    Illumination.SpectrumData=310,0.72,1440000,5.074,320,...      (a sheet range, row by row, comma-separated)

with the groups Dashboard, Device, Illumination and Data and the names of ``FileHandling.Set*Values`` /
``Set*Ranges``. Its loader (``LoadFileContents``) ignores groups and names it does not know. picaflor-s writes the same
lines, so the file loads in PC3S, and adds a ``picaflor_s`` group for the inputs PC3S does not save (resolution,
convergence goal, iteration limit, damping) and for picaflor-s's own options. Output cells (J01, ρsh, the I-V and
spectral data) are written blank unless results are given.

Values are written so that reading them back gives the same Python values exactly (floats with ``repr``,
upper-case exponent as VBA writes them). Reading also accepts files saved by PC3S (numbers as Excel writes them,
blank cells as 0, as PC3S's arithmetic treats them). A cell holding a formula (starting with "=") cannot be
evaluated outside Excel and is an error.
"""
from __future__ import annotations

import math

import numpy as np

PROGRAM_NAME = "PC3S"
PROGRAM_VERSION = "Version 1.0  Dec 2020"     # Dashboard!J6 of PC3S v1.0; PC3S checks the major version only
picaflor_s_FORMAT = 1

_F, _I, _S = "float", "int", "str"
# (group, PC3S name, PC3SDevice field, kind) in the order of FileHandling.Set*Values
_VALUES = [
    ("Dashboard", "ContactVoltage", "voltage", _F),
    ("Dashboard", "ContactMode", "contact_mode", _S),
    ("Dashboard", "Illumination", "illumination", _S),
    ("Device", "Description", "description", _S),
    ("Device", "TextureType", "texture_type", _S),
    ("Device", "TextureDepth", "texture_depth_um", _F),
    ("Device", "BaseHeight", "base_height_um", _F),
    ("Device", "TextureAngle", "texture_angle_deg", _F),
    ("Device", "DiffusionType", "diffusion_type", _S),
    ("Device", "DiffusionPeak", "diffusion_peak", _F),
    ("Device", "DiffusionDepth", "diffusion_depth_um", _F),
    ("Device", "DiffusionShape", "diffusion_shape", _S),
    ("Device", "BaseDopingType", "doping_type", _S),
    ("Device", "BaseDoping", "doping", _F),
    ("Device", "PeakCharge", "charge_peak", _F),
    ("Device", "ValleyCharge", "charge_valley", _F),
    ("Device", "ChargeShape", "charge_shape", _S),
    ("Device", "Permittivity", "permittivity", _F),
    ("Device", "PeakSRV", "s_peak", _F),
    ("Device", "ValleySRV", "s_valley", _F),
    ("Device", "SRVshape", "s_shape", _S),
    ("Device", "Intrinsic25C", "ni25", _F),
    ("Device", "TauN", "tau_n_us", _F),
    ("Device", "TauP", "tau_p_us", _F),
    ("Device", "AugerP", "auger_p", _F),
    ("Device", "AugerN", "auger_n", _F),
    ("Device", "Temperature", "temperature_c", _F),
    ("Device", "ValenceBGNslope", "vp_slope", _F),
    ("Device", "ValenceBGNonset", "vp_onset", _F),
    ("Device", "ConductionBGNslope", "vn_slope", _F),
    ("Device", "ConductionBGNonset", "vn_onset", _F),
    ("Device", "LineDefectDirection", "line_defect_direction", _S),
    ("Device", "PlaneDefectDirection", "plane_defect_direction", _S),
    ("Device", "DefectTauN", "defect_tau_n_ns", _F),
    ("Device", "DefectTauP", "defect_tau_p_ns", _F),
    ("Device", "DefectBGN", "defect_bgn", _F),
    ("Illumination", "SpectrumSelect", "spectrum_select", _S),
    ("Illumination", "FrontSuns", "front_suns", _F),
    ("Illumination", "FrontPower", "front_power", _F),
    ("Illumination", "MonoWavelength", "mono_lambda", _F),
    ("Illumination", "EncapsulationIndex", "encapsulation_index", _F),
    ("picaflor_s", "Convergence", "convergence", _F),
    ("picaflor_s", "MaxIterations", "max_iterations", _I),
    ("picaflor_s", "Damping", "damping", _F),
]
# Dashboard cells PC3S saves that are not device inputs (plot settings), with the values OnResetAll gives them
_PLOT_VALUES = (("Dashboard", "View", "Face"), ("Dashboard", "Carrier", "Combined"), ("Dashboard", "Position", 0))
# output cells: (group, name, result key)
_OUTPUT_VALUES = (("Dashboard", "Jo1", "J01"), ("Dashboard", "Jo2", "J02"), ("Dashboard", "Gsh", "Gsh"),
                  ("Dashboard", "SheetRho", "sheet_rho"), ("Data", "SheetRhoVoltage", "sheet_rho_voltage"),
                  ("Data", "SheetRhoCurrent", "sheet_rho_current"))
# ranges: (group, name, rows, cols)
_RANGES = {
    "SpectralTransmission": ("Dashboard", 19, 2),
    "DefectEnable": ("Device", 3, 1),
    "DefectPosition": ("Device", 3, 3),
    "SpectrumData": ("Illumination", 59, 4),
    "CoatingData": ("Illumination", 6, 3),
    "IVdata": ("Data", 3, 2),
    "SpectralData": ("Data", 19, 4),
}
_ORDER = ("Dashboard", "Device", "Illumination", "Data", "picaflor_s")
#: picaflor-s-only options, written only when they differ from the defaults
_STAT_KEYS = (("Statistics", "statistics"), ("Ionization", "ionization"), ("Nc", "nc"), ("Nv", "nv"), ("Ed", "ed"),
              ("Ea", "ea"), ("Gd", "gd"), ("Ga", "ga"), ("BGN", "bgn"),      # BGN: Phase F Gate F18
              ("Mobility", "mobility"),                                      # Mobility: Gate K1
              ("NiModel", "ni_model"),                                       # NiModel: Gate TP8
              ("AugerModel", "auger_model"), ("Donor", "donor"), ("Acceptor", "acceptor"),
              ("FcaModel", "fca_model"), ("FcaTLaw", "fca_t_law"))               # free-carrier absorption


# ---------------------------------------------------------------- formatting
def _fmt(v) -> str:
    """A cell value as PC3S writes it (Range.Formula); exact for Python floats."""
    if v is None or (isinstance(v, str) and v == ""):
        return ""
    if isinstance(v, (bool, np.bool_)):
        return "True" if v else "False"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        v = float(v)
        if not math.isfinite(v):
            raise ValueError(f"cannot write {v} to a PC3S file")
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return repr(v).replace("e", "E")
    s = str(v)
    if "\n" in s or "\r" in s:
        raise ValueError("a PC3S file value cannot contain a line break")
    return s


def _num(text: str, key: str) -> float:
    t = text.strip()
    if t == "":
        return 0.0
    if t.startswith("="):
        raise ValueError(f"{key}: the file holds an Excel formula ({t}); enter its value in PC3S and save again")
    return float(t.replace("D", "E").replace("d", "e"))


def _range_split(text: str, n: int):
    """Split a range line as FileHandling.GetRange does: n comma-separated cells, missing ones blank."""
    parts = text.split(",")
    if len(parts) < n:
        parts += [""] * (n - len(parts))
    elif len(parts) > n:
        parts = parts[: n - 1] + [",".join(parts[n - 1:])]
    return parts


# ---------------------------------------------------------------- write
def device_lines(dev, results: dict | None = None) -> list:
    """The lines of a PC3S device file for ``dev`` (a :class:`picaflor_s.PC3SDevice`); ``results`` may carry the macro
    outputs to fill the output cells (keys J01, J02, Gsh, sheet_rho, sheet_rho_voltage, sheet_rho_current, iv,
    spectral_rows)."""
    results = results or {}
    groups = {g: [] for g in _ORDER}
    for g, name, field, kind in _VALUES:
        groups[g].append((name, _fmt(getattr(dev, field))))
    for g, name, val in _PLOT_VALUES:
        groups[g].append((name, _fmt(val)))
    for g, name, key in _OUTPUT_VALUES:
        groups[g].append((name, _fmt(results.get(key))))
    groups["picaflor_s"].insert(0, ("Format", str(picaflor_s_FORMAT)))
    groups["picaflor_s"].append(("Resolution", _fmt(dev.resolution)))

    def rng(name, rows):
        g, nr, nc = _RANGES[name]
        cells = []
        for r in range(nr):
            row = rows[r] if r < len(rows) else []
            cells += [_fmt(row[c]) if c < len(row) else "" for c in range(nc)]
        groups[g].append((name, ",".join(cells)))

    spec_rows = results.get("spectral_rows") or []
    trans = {float(r["lam"]): r["transmission"] for r in spec_rows}
    rng("SpectralTransmission", [[lam, trans.get(float(lam))] for lam in dev.spectral_lambdas])
    if len(dev.spectral_lambdas) > 19:
        raise ValueError("PC3S's spectral output has 19 wavelengths")
    rng("DefectEnable", [[e] for e in dev.defect_enable])
    rng("DefectPosition", [list(p) for p in dev.defect_position])
    sp = np.asarray(dev.spectrum, dtype=float)
    if sp.ndim != 2 or sp.shape[1] != 4 or sp.shape[0] > 59:
        raise ValueError("the spectrum table must be (rows ≤ 59, 4)")
    rng("SpectrumData", sp.tolist())
    co = np.asarray(dev.coating, dtype=float)
    if co.shape != (6, 3):
        raise ValueError("the coating table must be (6, 3)")
    rng("CoatingData", co.tolist())
    rng("IVdata", [list(x) for x in results.get("iv", [])])
    rng("SpectralData", [[r["lam"], r["reflected"], r["absorbed"], r["collected"]] for r in spec_rows])
    lines = [f"Program.Name={PROGRAM_NAME}", f"Program.Version={PROGRAM_VERSION}"]
    for g in _ORDER:
        lines += [f"{g}.{name}={val}" for name, val in groups[g]]
    lines.append("picaflor_s.SpectralLambdas=" + ",".join(_fmt(float(x)) for x in dev.spectral_lambdas))
    for name, fld in _STAT_KEYS:                                  # Phase F Gate F10: only when set
        v = getattr(dev, fld)
        if v != getattr(type(dev)(), fld):
            lines.append(f"picaflor_s.{name}={_fmt(v)}")
    return lines


def write_device(dev, path_or_file, results: dict | None = None) -> None:
    """Write ``dev`` as a PC3S device file (CRLF line ends, as PC3S on Windows writes them)."""
    text = "\r\n".join(device_lines(dev, results)) + "\r\n"
    if hasattr(path_or_file, "write"):
        path_or_file.write(text)
    else:
        with open(path_or_file, "w", encoding="utf-8", newline="") as f:
            f.write(text)


# ---------------------------------------------------------------- read
def _read_text(path_or_file) -> str:
    """File text: UTF-8 (as picaflor-s writes), else Windows-1252 (as VBA's Print # writes on Windows)."""
    if hasattr(path_or_file, "read"):
        return path_or_file.read()
    with open(path_or_file, "rb") as f:
        data = f.read()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def parse_lines(lines) -> dict:
    """{(group, name): raw value string} of a PC3S file; checks the Program line as ReadProgramLine does."""
    lines = [ln.rstrip("\r\n") for ln in lines]
    if not lines or "PC3S" not in lines[0]:
        raise ValueError("That is not a PC3S file.")
    out = {}
    for ln in lines:
        i = ln.find(".")
        j = ln.find("=", i + 1) if i > 0 else -1
        if i <= 0 or j < 0:
            continue
        group = ln[:i].strip()
        if group == "PyC3S":                  # written before the rename to picaflor-s: read for good
            group = "picaflor_s"
        out[(group, ln[i + 1:j].strip())] = ln[j + 1:]
    return out


def read_device(path_or_file, cls=None):
    """A :class:`picaflor_s.PC3SDevice` from a PC3S device file (written by PC3S or by picaflor-s). Inputs PC3S does not save
    keep their PC3SDevice defaults unless the file has a picaflor-s group."""
    if cls is None:
        from .device import PC3SDevice as cls
    raw = parse_lines(_read_text(path_or_file).splitlines())
    kw = {}
    for g, name, field, kind in _VALUES:
        if (g, name) not in raw:
            continue
        t = raw[(g, name)]
        key = f"{g}.{name}"
        if kind == _S:
            kw[field] = t
        elif kind == _I:
            kw[field] = int(round(_num(t, key)))
        else:
            kw[field] = _num(t, key)

    def rng(name):
        g, nr, nc = _RANGES[name]
        if (g, name) not in raw:
            return None
        cells = _range_split(raw[(g, name)], nr * nc)
        return [cells[r * nc:(r + 1) * nc] for r in range(nr)]

    r = rng("DefectEnable")
    if r is not None:
        kw["defect_enable"] = tuple(row[0] for row in r)
    r = rng("DefectPosition")
    if r is not None:
        kw["defect_position"] = tuple(tuple(_num(v, "Device.DefectPosition") for v in row) for row in r)
    r = rng("SpectrumData")
    if r is not None:
        while r and all(v.strip() == "" for v in r[-1]):   # trailing blank rows are unused table space
            r = r[:-1]
        kw["spectrum"] = np.array([[_num(v, "Illumination.SpectrumData") for v in row] for row in r], dtype=float)
    r = rng("CoatingData")
    if r is not None:
        kw["coating"] = np.array([[_num(v, "Illumination.CoatingData") for v in row] for row in r], dtype=float)
    if ("picaflor_s", "SpectralLambdas") in raw:
        kw["spectral_lambdas"] = tuple(_num(v, "picaflor_s.SpectralLambdas")
                                       for v in raw[("picaflor_s", "SpectralLambdas")].split(","))
    else:
        r = rng("SpectralTransmission")
        if r is not None:
            kw["spectral_lambdas"] = tuple(_num(row[0], "Dashboard.SpectralTransmission") for row in r
                                           if row[0].strip() != "")
    if ("picaflor_s", "Resolution") in raw:
        t = raw[("picaflor_s", "Resolution")].strip()
        kw["resolution"] = "Max" if t == "Max" else int(round(_num(t, "picaflor_s.Resolution")))
    for name, fld in _STAT_KEYS:                                  # Phase F Gate F10
        if ("picaflor_s", name) in raw:
            t = raw[("picaflor_s", name)].strip()
            kw[fld] = t if fld in ("statistics", "ionization", "bgn", "mobility", "ni_model", "auger_model", "donor", "acceptor", "fca_model", "fca_t_law") else _num(t, f"picaflor_s.{name}")
    return cls(**kw)


def read_results(path_or_file) -> dict:
    """The output cells of a PC3S file (as PC3S saved them), as floats or None when blank."""
    raw = parse_lines(_read_text(path_or_file).splitlines())
    out = {}
    for g, name, key in _OUTPUT_VALUES:
        t = raw.get((g, name), "").strip()
        out[key] = None if t == "" else _num(t, f"{g}.{name}")
    return out


def same_device(a, b) -> list:
    """Names of the PC3SDevice fields that differ between ``a`` and ``b`` (arrays compared exactly)."""
    import dataclasses
    diff = []
    for f in dataclasses.fields(a):
        x, y = getattr(a, f.name), getattr(b, f.name)
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if x is None or y is None or not np.array_equal(np.asarray(x, float), np.asarray(y, float)) \
                    or np.shape(x) != np.shape(y):
                diff.append(f.name)
        elif type(x) is not type(y) and not (isinstance(x, (int, float)) and isinstance(y, (int, float))
                                               and not isinstance(x, bool) and not isinstance(y, bool)):
            diff.append(f.name)
        elif x != y:
            diff.append(f.name)
    return diff


__all__ = ["write_device", "read_device", "read_results", "device_lines", "parse_lines", "same_device", "save_3d"]


def save_3d(s, path_or_file) -> None:
    """Node CSV of a solved state, as PC3S's "Save 3D" button writes it: header ``x(µm), y(µm), z(µm), PhiP(V),
    PhiN(V), Psi(V)``, then one line per node with x fastest, then y, then z (VBA ``Str`` formatting is replaced by
    ``repr``).  [VBA: FileHandling.Save3Dcontent]"""
    lines = ["x(µm), y(µm), z(µm), PhiP(V), PhiN(V), Psi(V)"]
    for k in range(s.nz):
        for j in range(s.ny):
            for i in range(s.nx):
                x = 10000.0 * i / (s.nx - 1) * s.W
                y = 10000.0 * j / (s.ny - 1) * s.L
                z = 10000.0 * k / (s.nz - 1) * s.H
                lines.append(f"{x!r}, {y!r}, {z!r}, {s.phip[i, j, k]!r}, {s.phin[i, j, k]!r}, {s.psi[i, j, k]!r}")
    text = "\r\n".join(lines) + "\r\n"
    if hasattr(path_or_file, "write"):
        path_or_file.write(text)
    else:
        with open(path_or_file, "w", encoding="utf-8", newline="") as f:
            f.write(text)

"""PC3D device description: the `.txt` file format, the sheet-level rules applied to it, and the mapping of the
surface tables onto solution nodes in 2D and 3D.

Ports:
    FileHandling.LoadFileContents / GetRange / BackwardCompatibility (file format, row-major ranges)
    SpreadsheetInterface.FitFrontDimensions / FitRearDimensions ("fit mm" columns and rows)
    SpreadsheetInterface.MapInputParameters (units, guards), OnDeviceChange (Si diffusivities)
    SpreadsheetInterface.MapSurfaceParameters (10 x 10 sub-grid averaging, edge reflection, contact polarity)
    Functions.Requires3D / UniformRows / MinHarmonics / IDelement
    Calculations.CalculateIlluminationUniformity
    ScanMacros.MacroLightIV illumination power
    SpreadsheetInterface.OnFilterChange (optical filter column of the spectrum table)
    Models.TemperatureModel / Models.DopingModel (the cell edits PC3D makes when temperature or doping is changed)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Optional

import numpy as np

from . import materials as mat
from .data import interpolate_columns
from .generation import UserGeneration
from .physics import Physics
from .units import VT300, T_OFFSET

N_GRID = 10          #: GlobalVariables.nGrid
N_COLUMNS = 5        #: GlobalVariables.nColumns
N_ROWS = 5           #: GlobalVariables.nRows


def _num(s, default=0.0):
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _vba_round_int(x: float) -> int:
    """Assignment of a Double to a VBA Integer: round half to even."""
    return int(round(x))


# ============================================================== data model
@dataclass
class SurfaceSpec:
    """One surface (front or rear) as PC3D's Device and Recombination sheets describe it.

    The surface is divided into a grid of 5 columns (along x) by 5 rows (along y). Every table below is a
    5 x 5 array indexed ``[row, column]``, i.e. ``[y, x]``; column 1 (index 0) starts at x = 0 and row 1 (index 0)
    is the first row of PC3D's surface tables. In a 2D layout only row 1 is read. Values keep PC3D's input units.
    """
    col_widths: list          #: widths of the 5 columns, in the unit given by ``col_units``
    col_units: list           #: unit of each column width: ``"%"`` (of W), ``"mm"`` or ``"fit mm"`` (shares the remainder)
    row_lengths: list         #: lengths of the 5 rows, in the unit given by ``row_units``
    row_units: list           #: unit of each row length: ``"%"`` (of L), ``"mm"`` or ``"fit mm"``
    contact: np.ndarray       #: metal contact resistivity ρc, mΩ·cm²; 0 means no contact in that region
    sheet_rho: np.ndarray     #: signed sheet resistance, Ω/sq: > 0 p-type layer (holes), < 0 n-type layer (electrons), 0 none
    trans: np.ndarray         #: optical transmission into the wafer, % (multiplied by the spectral transmission table)
    haze: np.ndarray          #: fraction of the light that is diffuse (Lambertian) rather than specular, %
    spec_ref: np.ndarray      #: internal reflectance seen by specular light arriving from inside the wafer, %
    diff_ref: np.ndarray      #: internal reflectance seen by diffuse light arriving from inside the wafer, %
    jo1: np.ndarray           #: J01, saturation current density of the ideality-1 recombination term, fA/cm²
    jo2: np.ndarray           #: J02, saturation current density of the ideality-2 recombination term, nA/cm²
    gsh: np.ndarray           #: Gsh, shunt conductance through the surface layer, mS/cm²

    #: names of the nine 5 x 5 tables, in file order
    TABLES = ("contact", "sheet_rho", "trans", "haze", "spec_ref", "diff_ref", "jo1", "jo2", "gsh")


@dataclass
class Shape:
    """Spatial shape of the illumination on one side (PC3D Illumination sheet, front or rear block)."""
    shape: str = "Uniform"            #: ``"Uniform"``, ``"Point"`` (Gaussian spot) or ``"Line"``
    point_x: float = 50.0             #: spot centre, % of W from x = 0
    point_y: float = 50.0             #: spot centre, % of L, from y = L towards row 1 (from y = 0 for a buried spot, as PC3D codes it)
    point_z: float = 0.0              #: spot depth, % of H; > 0 makes it a buried point source inside the wafer
    point_diameter: float = 0.1       #: spot diameter (1/e of the Gaussian), mm
    line_direction: str = "Face"      #: ``"Face"`` (line along y, varies in x), ``"Side"`` (along x) or ``"Diagonal"``
    line_shape: str = "Gaussian"      #: ``"Gaussian"`` or ``"Box"`` (top-hat) profile across the line
    line_peak: float = 50.0           #: line centre, % of W (Face) or % of L from y = L (Side)
    line_width: float = 0.1           #: line width (1/e of the Gaussian, or full width of the box), mm


@dataclass
class Illumination:
    """PC3D Illumination sheet: the applied light, its intensity and its side."""
    spectrum_select: str = "Spectrum"     #: ``"Spectrum"`` (the spectrum table), ``"Mono"``, ``"Both"`` or ``"None"``
    front_suns: float = 1.0               #: multiplier of the spectrum table on the front (1 = the table as given)
    rear_suns: float = 0.0                #: multiplier of the spectrum table on the rear (bifacial operation)
    front_power: float = 0.0              #: monochromatic power on the front, W/cm²
    rear_power: float = 0.0               #: monochromatic power on the rear, W/cm²
    mono_lambda: float = 1000.0           #: monochromatic wavelength, nm
    optical_filter: str = "Disable"       #: ``"Enable"`` applies the filter column of the spectrum table to front light
    filter_bandgap: float = 1.7           #: filter band edge, eV (Illumination!C11), e.g. a top cell's bandgap
    filter_edge: float = 0.3              #: width of the filter's absorption edge, eV (Illumination!C12)
    filter_subgap: float = 5.0            #: sub-gap loss of the filter, % (Illumination!C13)
    front: Shape = field(default_factory=Shape)   #: shape of the front illumination
    rear: Shape = field(default_factory=Shape)    #: shape of the rear illumination

    @property
    def b_spectrum(self):
        """True if the spectrum table is applied (``spectrum_select`` is "Spectrum" or "Both")."""
        return self.spectrum_select in ("Spectrum", "Both")

    @property
    def b_mono(self):
        """True if monochromatic light is applied (``spectrum_select`` is "Mono" or "Both")."""
        return self.spectrum_select in ("Mono", "Both")


@dataclass
class PC3DDevice:
    """A complete PC3D device: everything PC3D reads from its sheets for an optical and electrical solution.

    Fields keep the names and units of PC3D's input cells; the solver units (cm, s, A) are available as
    properties (``width``, ``height``, ``tau_n``, ...). Create one with :func:`load_pc3d_file`, or build it field by
    field (see the user guide), and derive variants with :func:`dataclasses.replace` or the ``with_*`` methods.
    """
    width_mm: float                       #: W, width of the unit cell along x, mm (x = 0 and x = W are mirror planes)
    length_mm: float                      #: L, length of the unit cell along y, mm (only used in 3D)
    height_um: float                      #: H, wafer thickness along z, µm
    temperature_c: float                  #: device temperature, °C (sets Vt; see also the temperature model)
    series_r: float                       #: external lumped series resistance Rs, Ω·cm² (V_terminal = V − J·Rs)
    doping: float                         #: bulk doping, cm⁻³; the sign sets the type: ≥ 0 p-type, < 0 n-type
    si_diffusivities: bool                #: True: Dn, Dp from the PC1D silicon mobility model at ``doping``; False: entered
    dn_entered: float                     #: electron diffusivity entered by the user, cm²/s (used if not ``si_diffusivities``)
    dp_entered: float                     #: hole diffusivity entered by the user, cm²/s
    ni: float                             #: intrinsic carrier density, cm⁻³ (an input; 8.56e9 at 25 °C by default)
    tau_n_entered: float                  #: SRH electron lifetime τn, in ``tau_n_units``
    tau_n_units: str                      #: ``"µs"`` or ``"ms"``
    tau_p_entered: float                  #: SRH hole lifetime τp, in ``tau_p_units``
    tau_p_units: str                      #: ``"µs"`` or ``"ms"``
    ca: float                             #: Auger coefficient, cm⁶/s (one coefficient for both carriers)
    enable3d: bool                        #: True: "3D layout", rows 1–5 of the surface tables are used; False: row 1 only
    front: SurfaceSpec                    #: front surface (z = 0)
    rear: SurfaceSpec                     #: rear surface (z = H)
    spectral: np.ndarray                  #: (19, 3) spectral transmission table: λ (nm), front %, rear %
    spectrum: np.ndarray                  #: (n, 4) spectrum table (PC3D's files: n = 60): λ (nm), power per bin (W/m²), α (cm⁻¹), filter %; empty rows 0
    illumination: Illumination            #: illumination settings
    resolution: object = "Auto"           #: ``"Auto"`` or the number of harmonics per axis, 10, 20 or 40
    convergence: float = 0.001            #: relative convergence goal of the solver (dimensionless)
    iv_increments: int = 8                #: number of voltage points in an I–V sweep
    iv_type: str = "Light IV"             #: ``"Light IV"``, ``"Dark IV"``, ``"Pseudo IV"`` or ``"SunsVoc"``
    dark_iv_max: float = 0.8              #: highest contact voltage of a dark I–V, V
    eqe_fast: str = "Accurate"            #: EQE method: ``"Accurate"`` (light-biased solves) or ``"Fast"`` (reciprocity)
    eqe_side: str = "Front"               #: side illuminated by the EQE probe: ``"Front"`` or ``"Rear"``
    eqe_min_lambda: float = 300.0         #: first EQE wavelength, nm
    eqe_max_lambda: float = 1200.0        #: last EQE wavelength, nm
    eqe_steps: int = 18                   #: number of EQE wavelength steps (steps + 1 points)
    eqe_bias: float = 0.35                #: light bias of the accurate EQE, suns of the spectrum table
    enable_defects: tuple = ("Disable", "Disable", "Disable")     #: (point, line, plane) defect switches, "Enable"/"Disable"
    defect_position: tuple = ((50.0, 50.0, 50.0), (50.0, 100.0, 50.0), (50.0, 100.0, 100.0))  #: positions [type][x, y, z] in % of W, L (from y = L) and H; a line or plane extends from 0 to the given % along its own axes
    defect_io: tuple = (1e-9, 1e-8, 1e-7)                        #: defect saturation currents: point A, line A/cm, plane A/cm²
    defect_n: tuple = (2.0, 2.0, 2.0)                            #: ideality factors of the point, line and plane defects
    defect_damping: tuple = (0.5, 0.5, 0.5)                      #: under-relaxation of the defect rates (Recombination!N15:N17, not in the file)
    line_defect_direction: str = "Face"                          #: line defect axis: ``"Side"`` (x), ``"Face"`` (y) or ``"Top"`` (z)
    plane_defect_direction: str = "Side"                         #: plane defect normal: ``"Side"`` (x), ``"Face"`` (y) or ``"Top"`` (z)
    enable_temperature_model: str = "Disable"                    #: "Enable": :meth:`with_temperature` also updates ni, α, τ, J0
    enable_doping_model: str = "Disable"                         #: "Enable": :meth:`with_doping` also updates τ and J01 of undoped regions
    temp_ni_model: tuple = ((200.0, 47000.0), (300.0, 1e10), (400.0, 5.6e12))   #: three (T in K, ni in cm⁻³) points of the ni(T) fit (Models!A5:B7)
    temp_optics_model: tuple = (0.473, 636.0)                    #: Varshni bandgap parameters β (meV/K) and γ (K) (Models!E4:E5)
    temp_exponent: float = 1.0                                   #: lifetimes scale as (T/T0)^exponent (Models!I4)
    temp_surface_model: tuple = (2.0, 1.0, 0.0)                  #: exponents x of J01, J02, Gsh ∝ ni^x (Models!N4:N6)
    doping_bulk_model: tuple = (5e15, -0.8)                      #: lifetime model: onset doping (cm⁻³) and exponent (Models!B13:B14)
    doping_surface_model: tuple = (9e15, 0.75)                   #: J01 model of undoped surfaces: Nref (cm⁻³) and α (Models!E13:E14)
    description: str = ""                                        #: free text (Device!Description)
    physics: Physics = field(default_factory=Physics)            #: physics options (:class:`picaflor.physics.Physics`); the default reproduces PC3D v1.7 exactly
    user_generation: Optional[UserGeneration] = None             #: user-defined G(z) or G(x, z) replacing the optics in electrical solves (:mod:`picaflor.generation`)
    front_layout: object = None                                  #: :class:`picaflor.layout.SurfaceLayout` replacing the front surface tables (None: PC3D's tables)
    rear_layout: object = None                                   #: :class:`picaflor.layout.SurfaceLayout` replacing the rear surface tables
    filter_function: Optional[object] = None                              #: the optical filter between the spectrum table's wavelengths, for the quantum efficiency: a function of the wavelength (nm) returning a fraction; None: PC3D's parabola through the table's filter column
    incident_power: Optional[float] = None                               #: power of the light the spectrum table was cut from, W/m² of one sun: the reference of the efficiency (:meth:`illumination_power`); set by :meth:`with_spectrum` from the whole spectrum (a standard one at its nominal power); None: the sum of the table's power column, as PC3D

    # ------------------------------------------------------- MapInputParameters
    @property
    def width(self):
        """W in cm."""
        return self.width_mm * 0.1

    @property
    def length(self):
        """L in cm."""
        return self.length_mm * 0.1

    @property
    def height(self):
        """H in cm."""
        return self.height_um * 0.0001

    @property
    def vt(self):
        """Thermal voltage Vt = 0.025851483 V × T/300 K, with T = ``temperature_c`` + 273.15."""
        return VT300 * (self.temperature_c + T_OFFSET) / 300

    @property
    def p_type(self):
        """True for a p-type wafer (``doping`` ≥ 0)."""
        return self.doping >= 0

    @property
    def dn(self):
        """Electron diffusivity used by the solver, cm²/s (silicon model or entered value; ≤ 0 becomes 1)."""
        d = mat.si_electron_diffusivity(self.doping, self.vt) if self.si_diffusivities else self.dn_entered
        return 1.0 if d <= 0 else d

    @property
    def dp(self):
        """Hole diffusivity used by the solver, cm²/s (silicon model or entered value; ≤ 0 becomes 1)."""
        d = mat.si_hole_diffusivity(self.doping, self.vt) if self.si_diffusivities else self.dp_entered
        return 1.0 if d <= 0 else d

    @staticmethod
    def _lifetime(value, units, guard):
        if value <= 0:
            value = guard
        if units == "ms":
            return value * 0.001
        if units in ("µs", "us") or (len(units) == 2 and units.endswith("s") and units != "ms"):
            return value * 1e-6
        return value

    @property
    def tau_n(self):
        """Electron lifetime in s (an entry ≤ 0 becomes 1 in the entered unit)."""
        return self._lifetime(self.tau_n_entered, self.tau_n_units, 1.0)

    @property
    def tau_p(self):
        """Hole lifetime in s (an entry ≤ 0 becomes 1 in the entered unit; decision D1)."""
        # PC3D v1.7 sets an entry <= 0 to 0 here; decision D1 uses the electron guard (1) instead.
        return self._lifetime(self.tau_p_entered, self.tau_p_units, 1.0)

    @property
    def eq(self):
        """Equilibrium state of the bulk (:class:`picaflor.materials.Equilibrium`: n0, p0, ψeq, ...)."""
        return mat.equilibrium(self.doping, self.ni, self.vt)

    def check_supported(self):
        """Everything in PC3D v1.7 is ported; only the defect direction strings are validated."""
        if self.line_defect_direction not in ("Side", "Face", "Top") or \
                self.plane_defect_direction not in ("Side", "Face", "Top"):
            raise ValueError("defect directions must be Side, Face or Top")

    @property
    def defects_enabled(self):
        """(point, line, plane) enable flags.  [VBA: SpreadsheetInterface.MapInputParameters]"""
        return tuple(e == "Enable" for e in self.enable_defects)

    # ------------------------------------------------------- OnFilterChange
    def with_optical_filter(self, enable=True, bandgap=None, edge=None, subgap=None) -> "PC3DDevice":
        """Copy with the optical filter switched on or off and the filter column (4) of the spectrum table
        recomputed, as editing the filter cells does.  [VBA: SpreadsheetInterface.OnFilterChange]"""
        from .units import HC
        il = replace(self.illumination, optical_filter="Enable" if enable else "Disable",
                     filter_bandgap=self.illumination.filter_bandgap if bandgap is None else bandgap,
                     filter_edge=self.illumination.filter_edge if edge is None else edge,
                     filter_subgap=self.illumination.filter_subgap if subgap is None else subgap)
        sp = np.array(self.spectrum, dtype=float)
        for n in range(sp.shape[0]):
            if enable:
                if not sp[n, 0] > 0:
                    break
                ev = HC / sp[n, 0]
                band_edge = il.filter_bandgap
                abs_edge = il.filter_bandgap + il.filter_edge
                max_t = 100 - il.filter_subgap
                if abs_edge - band_edge > 0:
                    f = 100 * (abs_edge - ev) / (abs_edge - band_edge)
                else:
                    f = max_t if ev < band_edge else 0.0
                if f < 0:
                    f = 0.0
                if f > max_t:
                    f = max_t
                sp[n, 3] = f
            elif sp[n, 0] > 0:
                sp[n, 3] = 100.0
        return replace(self, illumination=il, spectrum=sp)

    # ------------------------------------------------------- Models sheet
    def _tau_cell(self, tau_s, units):
        """The lifetime cell value PC3D writes: ms if the units cell says ms, otherwise µs (also for "s")."""
        return vba_round((1000.0 if units == "ms" else 1000000.0) * tau_s, 2)

    def with_spectrum(self, table, step=None, incident_power=None, **options) -> "PC3DDevice":
        """The device with another spectrum table (:func:`picaflor.data.spectrum_table`; rows: wavelength nm, power per bin
        W/m², absorption coefficient 1/cm, filter %), of any number of rows with increasing wavelengths. The spectral
        transmission table and every other input are kept.

        ``table`` can also name a standard spectrum of :mod:`picaflor.spectra` ("AM1.5G", "AM1.5D", "extraterrestrial";
        ASTM G173-03): with ``step`` (nm) the table has bins of that width (``lambda_min``, ``lambda_max``,
        ``absorption``, ``filter``, ``scale`` of :func:`picaflor.spectra.standard_table` as ``options``); without it
        the device keeps its wavelengths, absorption coefficients and filter column, and each row takes the standard
        spectrum's power in its bin.

        The device's :attr:`incident_power`, the reference of its efficiency, is the power of the whole light the table
        was cut from: ``incident_power`` (W/m² of one sun) if given; else, for a named spectrum, that
        spectrum's power times ``scale`` (:func:`picaflor.spectra.incident_power`: 1000 W/m² for AM1.5G, 900 W/m² for
        AM1.5D), whatever the bins; for a :class:`picaflor.data.SpectrumTable`, its own; for a plain array None (the sum
        of the table's power column, as PC3D)."""
        if isinstance(table, str):
            from . import spectra
            if step is None and "wavelengths" not in options:
                sp = np.array(self.spectrum, dtype=float)
                n = int(np.argmax(sp[:, 0])) + 1                 # PC3D's table ends at its largest wavelength
                scale = options.pop("scale", 1.0)
                if options:
                    raise TypeError("with_spectrum: without step only scale is taken")
                sp[:n, 1] = spectra.standard_table(wavelengths=sp[:n, 0], which=table, scale=scale)[:, 1]
                p = spectra.incident_power(table, scale) if incident_power is None else float(incident_power)
                return replace(self, spectrum=sp, incident_power=p)
            table = spectra.standard_table(step=step, which=table, **options)
        elif step is not None or options:
            raise TypeError("with_spectrum: step and options go with the name of a standard spectrum")
        p = getattr(table, "incident_power", None) if incident_power is None else float(incident_power)
        sp = np.array(table, dtype=float)
        if sp.ndim != 2 or sp.shape[1] != 4 or sp.shape[0] < 3 or np.any(np.diff(sp[:, 0]) <= 0):
            raise ValueError("with_spectrum: a table of at least 3 rows (wavelength nm, power W/m2, absorption 1/cm, "
                             "filter %) with increasing wavelengths")
        if p is not None and not p > 0:
            raise ValueError("with_spectrum: incident_power is a power in W/m2 (> 0)")
        return replace(self, spectrum=sp, incident_power=p)

    def with_temperature(self, temperature_c: float) -> "PC3DDevice":
        """Copy at a new temperature. If the temperature model is enabled, ni, the absorption column, the
        lifetimes and the J01/J02/Gsh tables are edited as PC3D does when the temperature cell changes; the J01, J02
        and Gsh of the regions of a surface layout are multiplied by the same factors (without the rounding of the
        sheet's cells).  [VBA: Sheet1.Worksheet_Change -> Models.TemperatureModel]"""
        from .units import HC
        if self.enable_temperature_model != "Enable":
            ph = self.physics
            if ph is not None and (ph.skin_tlaw != "none" or ph.optics_tlaw != "none"):
                from .tmodels import device_at_temperature        # the laws of the device's Physics
                return device_at_temperature(self, temperature_c)
            return replace(self, temperature_c=temperature_c)
        old_t = self.temperature_c + T_OFFSET
        new_t = temperature_c + T_OFFSET
        (t1, n1), (t2, n2), (t3, n3) = self.temp_ni_model
        x1, x2, x3 = 1 / t1, 1 / t2, 1 / t3
        y1, y2, y3 = math.log(n1), math.log(n2), math.log(n3)
        a = ((y3 - y2) * (x2 - x1) - (y2 - y1) * (x3 - x2)) / ((x3 ** 2 - x2 ** 2) * (x2 - x1) - (x2 ** 2 - x1 ** 2) * (x3 - x2))
        b = ((y2 - y1) - a * (x2 ** 2 - x1 ** 2)) / (x2 - x1)
        c = y1 - a * x1 ** 2 - b * x1
        ni_new = math.exp(a * (1 / new_t) ** 2 + b * (1 / new_t) + c)
        beta, gam = self.temp_optics_model
        delta_e = -0.001 * beta * (new_t ** 2 / (new_t + gam) - old_t ** 2 / (old_t + gam))
        sp_old = np.array(self.spectrum, dtype=float)
        sp = sp_old.copy()
        for i in range(sp.shape[0]):
            old_l = sp_old[i, 0]
            if not old_l > 0:
                break
            new_l = old_l / (1 - delta_e * old_l / HC)
            sp[i, 2] = interpolate_columns(new_l, sp_old[:, 0], sp_old[:, 2], log=True)
        k = (new_t / old_t) ** self.temp_exponent
        tau_n = self._tau_cell(self.tau_n * k, self.tau_n_units)
        tau_p = self._tau_cell(self.tau_p * k, self.tau_p_units)
        ratio = ni_new / self.ni
        e1, e2, e3 = self.temp_surface_model
        sides = {}
        for side in ("front", "rear"):
            s = getattr(self, side)
            sides[side] = replace(s, jo1=_model_round(s.jo1, ratio ** e1), jo2=_model_round(s.jo2, ratio ** e2),
                                  gsh=_model_round(s.gsh, ratio ** e3))
            lay = getattr(self, side + "_layout")
            if lay is not None:
                sides[side + "_layout"] = lay.scaled(ratio ** e1, ratio ** e2, ratio ** e3)
        return replace(self, temperature_c=temperature_c, ni=ni_new, spectrum=sp, tau_n_entered=tau_n,
                       tau_p_entered=tau_p, **sides)

    def with_doping(self, doping: float) -> "PC3DDevice":
        """Copy at a new bulk doping. If the doping model is enabled, the lifetimes and the J01 of undoped surface
        regions are edited as PC3D does when the doping cell changes.  [VBA: Sheet1.Worksheet_Change -> Models.DopingModel]"""
        if self.enable_doping_model != "Enable":
            return replace(self, doping=doping)
        old_d, new_d = abs(self.doping), abs(doping)
        onset, exponent = self.doping_bulk_model
        tau_n, tau_p = self.tau_n, self.tau_p
        if old_d > onset:
            tau_n = tau_n * (old_d / onset) ** -exponent
            tau_p = tau_p * (old_d / onset) ** -exponent
        adj = onset if new_d < onset else new_d
        tn = self._tau_cell(tau_n * (adj / onset) ** exponent, self.tau_n_units)
        tp = self._tau_cell(tau_p * (adj / onset) ** exponent, self.tau_p_units)
        nref, alpha = self.doping_surface_model
        f = (1 + (old_d / nref) ** alpha) / (1 + (new_d / nref) ** alpha)
        sides = {}
        for side in ("front", "rear"):
            s = getattr(self, side)
            jo1 = np.array(s.jo1, dtype=float)
            undoped = (np.asarray(s.sheet_rho) == 0) & (jo1 > 0)
            sides[side] = replace(s, jo1=np.where(undoped, _model_round(jo1, f), jo1))
        return replace(self, doping=doping, tau_n_entered=tn, tau_p_entered=tp, **sides)

    # ------------------------------------------------------- FitFront/RearDimensions
    def fitted(self) -> "PC3DDevice":
        """Copy with "fit mm" columns and rows resized as FitFrontDimensions/FitRearDimensions do."""
        def fit(values, units, total_mm, pct_base_mm):
            values = list(values)
            spec, nfit = 0.0, 0
            for v, u in zip(values, units):
                if u == "%":
                    spec += v * pct_base_mm / 100
                elif u == "mm":
                    spec += v
                elif u == "fit mm":
                    nfit += 1
            if nfit > 0:
                each = total_mm - spec
                each = 0.001 if each < 0.001 else each / nfit
                values = [each if u == "fit mm" else v for v, u in zip(values, units)]
            return values
        out = []
        for s in (self.front, self.rear):
            out.append(replace(s, col_widths=fit(s.col_widths, s.col_units, 10 * self.width, 10 * self.width),
                               row_lengths=fit(s.row_lengths, s.row_units, 10 * self.length, 10 * self.length)))
        return replace(self, front=out[0], rear=out[1])

    # ------------------------------------------------------- On3DSelectionChange
    def expand_3d(self) -> "PC3DDevice":
        """Copy switched to "3D layout": row 1 of every surface table copied into rows 2-5 (Expand3D)."""
        def ex(s):
            return replace(s, **{t: np.repeat(np.asarray(getattr(s, t))[0:1, :], N_ROWS, axis=0) for t in SurfaceSpec.TABLES})
        return replace(self, enable3d=True, front=ex(self.front), rear=ex(self.rear))

    # ------------------------------------------------------- Requires3D
    def requires_3d(self) -> bool:
        """[VBA: Functions.Requires3D]; with surface layouts, a y-dependent layout requires 3D."""
        if self.front_layout is not None or self.rear_layout is not None:
            for lay, spec in ((self.front_layout, self.front), (self.rear_layout, self.rear)):
                if lay is not None:
                    if lay.y_dependent(self.length_mm):
                        return True
                elif self.enable3d and any(not np.all(np.asarray(getattr(spec, t)) == np.asarray(getattr(spec, t))[0:1, :])
                                           for t in SurfaceSpec.TABLES):
                    return True
            return self._requires_3d_rest()
        if self.enable3d:
            for s in (self.front, self.rear):
                for t in SurfaceSpec.TABLES:
                    a = getattr(s, t)
                    if not np.all(a == a[0:1, :]):
                        return True
        return self._requires_3d_rest()

    def _requires_3d_rest(self) -> bool:
        il = self.illumination
        if il.b_spectrum or il.b_mono:
            for sh in (il.front, il.rear):
                if sh.shape == "Point":
                    return True
                if sh.shape == "Line" and sh.line_direction != "Face":
                    return True
        point, line, plane = self.defects_enabled
        if point or (line and (self.line_defect_direction != "Face" or self.defect_position[1][1] < 100)) or \
                (plane and (self.plane_defect_direction == "Face" or self.defect_position[2][1] < 100)):
            return True
        return False

    # ------------------------------------------------------- MinHarmonics / InitializeAll
    def harmonics(self, table=False):
        """(nHarmonicsX, nHarmonicsY, nHarmonicsZ) as InitializeAll sets them. ``table``
        (``Numerics.table_resolution``): the "Auto" resolution also takes the diffusion length of a bulk lifetime table
        (:meth:`table_diffusion_length`): PC3D's lateral rule with the shorter of it and the device's diffusion length,
        and 40 harmonics in depth when the depth step at 20 is longer than half of it. A fixed resolution is kept."""
        b3d = self.requires_3d()
        if self.resolution == "Auto":
            lt = self.table_diffusion_length() if table else None
            hx = self._min_harmonics("x", b3d, lt=lt)
            hy = self._min_harmonics("y", b3d, lt=lt)
            hz = self._min_harmonics("z", b3d, hx, hy, lt=lt)
        else:
            hx = hy = hz = int(self.resolution)
        if not b3d:
            hy = 1
        return hx, hy, hz

    def table_diffusion_length(self):
        """Diffusion length (cm) of the bulk lifetime table, √(D·τ_t) with D the minority diffusivity and τ_t the
        lifetime of :func:`picaflor.srh.table_reference_lifetime` (the shortest of the table, combined with the device
        lifetime for ``bulk_tau_kind == "extrinsic"``); None without a table."""
        ph = self.physics
        if not ph.bulk_tau_table:
            return None
        from .srh import table_reference_lifetime
        tau_dev, d = (self.tau_n, self.dn) if self.p_type else (self.tau_p, self.dp)
        return math.sqrt(d * table_reference_lifetime(ph.bulk_tau_table, ph.bulk_tau_kind, tau_dev))

    def _min_harmonics(self, axis, b3d, hx=None, hy=None, lt=None):
        min_delta = math.sqrt(self.dn * self.tau_n) if self.p_type else math.sqrt(self.dp * self.tau_p)
        if lt is not None and lt < min_delta:          # Gate ER9: the table's diffusion length
            min_delta = lt
        il = self.illumination
        lit_front = (il.b_spectrum and il.front_suns > 0) or (il.b_mono and il.front_power > 0)
        lit_rear = (il.b_spectrum and il.rear_suns > 0) or (il.b_mono and il.rear_power > 0)
        if axis in ("x", "y"):
            dim = self.width if axis == "x" else self.length
            out = 10
            for s, lay in ((self.front, self.front_layout), (self.rear, self.rear_layout)):
                if lay is not None and lay.table_geometry is None:       # Phase E general layout
                    d = lay.min_feature(self.width_mm, self.length_mm, axis) / 10
                    if d < min_delta:
                        min_delta = d
                    continue
                vals, units = (s.col_widths, s.col_units) if axis == "x" else (s.row_lengths, s.row_units)
                for k, (v, u) in enumerate(zip(vals, units)):
                    d = v * dim / 100 if u == "%" else v / 10
                    if k == 0 or k == len(vals) - 1:
                        d = 2 * d
                    if d < min_delta:
                        min_delta = d
            if lit_front:
                for sh in (il.front, il.rear):
                    if sh.shape == "Point" and sh.point_diameter / 10 < min_delta:
                        min_delta = sh.point_diameter / 10
            if lit_rear:     # PC3D tests the line widths under the rear-illumination condition
                skip = "Side" if axis == "x" else "Face"
                for sh in (il.front, il.rear):
                    if sh.shape == "Line" and sh.line_direction != skip and sh.line_width / 10 < min_delta:
                        min_delta = sh.line_width / 10
            n = _vba_round_int(round(dim / min_delta, 1))
            point, line, _plane = self.defects_enabled
            if axis == "x" and not b3d:
                out = 20
            if n > 10:
                out = 20
            if point or (line and self.line_defect_direction != ("Side" if axis == "x" else "Face")):
                out = 20
            if n > 25:
                out = 40
            return out
        out = 20
        dz = min(self.width / hx, self.length / hy)
        if math.floor(self.height / dz) > 25:
            out = 40
        if lt is not None and self.height / out > lt / 2:      # Gate ER9: the depth step against the table's length
            out = 40
        return out

    # ------------------------------------------------------- MacroLightIV illumination power
    def illumination_power(self, front_illum, rear_illum):
        """Incident power, W/cm², as MacroLightIV computes it for the efficiency: the spectrum table total (all rows,
        including those beyond the absorption edge) times the suns, plus the monochromatic power, each weighted by the
        surface average of the illumination-shape maps ``front_illum`` and ``rear_illum`` (arrays (nx, ny)). With
        :attr:`incident_power` set, the power of the whole light the table was cut from takes the place of
        the table total; the filter column never enters (the light falling on the device)."""
        il = self.illumination
        pf = pr = 0.0
        if self.incident_power is not None:
            p_spec = float(self.incident_power) / 10000
        else:
            p_spec = float(np.sum(self.spectrum[:, 1])) / 10000
        if il.b_spectrum:
            pf += p_spec * il.front_suns * surface_average(front_illum)
            pr += p_spec * il.rear_suns * surface_average(rear_illum)
        if il.b_mono:
            pf += il.front_power * surface_average(front_illum)
            pr += il.rear_power * surface_average(rear_illum)
        return pf + pr


def vba_round(x, digits=0):
    """VBA Round (banker's rounding on the double)."""
    return round(float(x), digits)


def _model_round(table, factor):
    """unRounded = cell * factor; cells > 0 are rewritten as Round(unRounded, max(0, 4 - Ceiling(ln(unRounded)/2.3)))
    and the others are left as they are.  [VBA: Models.TemperatureModel / DopingModel]"""
    t = np.array(table, dtype=float)
    out = t.copy()
    for idx in np.ndindex(t.shape):
        u = t[idx] * factor
        if u > 0:
            out[idx] = vba_round(u, max(0, 4 - math.ceil(math.log(u) / 2.3)))
    return out


def surface_average(a):
    """[VBA: Functions.SurfaceAverage] over all nodes (half weights on edges)."""
    nx, ny = a.shape
    wx = np.ones(nx); wx[[0, -1]] = 0.5
    wy = np.ones(ny); wy[[0, -1]] = 0.5
    s = float(wx @ a @ wy)
    if nx - 1 > 1:
        s /= nx - 1
    if ny - 1 > 1:
        s /= ny - 1
    return s


# ============================================================== surface mapping
@dataclass
class SurfaceNodes:
    """Node arrays (nx, ny) of one surface in solver units (MapSurfaceParameters)."""
    trans: np.ndarray
    haze: np.ndarray
    spec_ref: np.ndarray
    diff_ref: np.ndarray
    jo1: np.ndarray          #: A/cm2
    jo2: np.ndarray          #: A/cm2
    gsh: np.ndarray          #: S/cm2
    sigma: np.ndarray        #: S, signed
    gcp: np.ndarray          #: S/cm2
    gcn: np.ndarray


def _boundaries(values, units, dim_cm):
    out, s = [], 0.0
    for v, u in zip(values, units):
        if u == "%":
            s = s + v * 10 * dim_cm / 100
        elif u in ("mm", "fit mm"):
            s = s + v
        out.append(s)
    return out


def _id_element(pos, bounds):
    e = 1
    for k in range(len(bounds) - 1):
        if pos > bounds[k]:
            e = k + 2
    return e


def map_surface(spec: SurfaceSpec, width_cm, length_cm, nx, ny, p_type, enable3d) -> SurfaceNodes:
    """[VBA: SpreadsheetInterface.MapSurfaceParameters] for one surface (spec already fitted)."""
    cb = _boundaries(spec.col_widths, spec.col_units, width_cm)
    rb = _boundaries(spec.row_lengths, spec.row_units, length_cm)
    dx = 10 * width_cm / (nx - 1)
    dy = 10 * length_cm / (ny - 1)

    def elements(n_nodes, delta, dim_mm, bounds, use):
        idx = np.zeros((n_nodes, N_GRID), dtype=int)
        for i in range(n_nodes):
            for m in range(1, N_GRID + 1):
                r = i * delta + (m - (N_GRID + 1) / 2) * delta / N_GRID
                if r < 0:
                    r = -r
                if r > dim_mm:
                    r = 2 * dim_mm - r
                idx[i, m - 1] = _id_element(r, bounds) - 1 if use else 0
        return idx

    ex = elements(nx, dx, 10 * width_cm, cb, True)
    ey = elements(ny, dy, 10 * length_cm, rb, enable3d)
    g2 = N_GRID ** 2
    t = {name: np.asarray(getattr(spec, name), dtype=float) for name in SurfaceSpec.TABLES}
    # sample values: [i, m, j, n] -> table[ey[j, n], ex[i, m]]
    def samples(tab):
        return tab[ey[None, None, :, :], ex[:, :, None, None]]
    def avg(vals):
        return vals.sum(axis=(1, 3))
    out = {}
    out["trans"] = avg(samples(0.01 * t["trans"]) / g2)
    out["haze"] = avg(samples(0.01 * t["haze"]) / g2)
    out["spec_ref"] = avg(samples(0.01 * t["spec_ref"]) / g2)
    out["diff_ref"] = avg(samples(0.01 * t["diff_ref"]) / g2)
    out["jo1"] = avg(samples(1e-15 * t["jo1"]) / g2)
    out["jo2"] = avg(samples(1e-9 * t["jo2"]) / g2)
    out["gsh"] = avg(samples(0.001 * t["gsh"]) / g2)
    rho = t["sheet_rho"]
    inv = np.where(rho != 0, 1 / np.where(rho != 0, rho, 1.0), 0.0)
    out["sigma"] = avg(samples(inv) / g2)
    con = t["contact"]
    gc = np.where(con > 0, 1000 / np.where(con > 0, con, 1.0), 0.0)
    to_e = (rho < 0) if p_type else (rho <= 0)
    out["gcn"] = avg(samples(np.where(to_e, gc, 0.0)) / g2)
    out["gcp"] = avg(samples(np.where(to_e, 0.0, gc)) / g2)
    return SurfaceNodes(**out)


# ============================================================== illumination maps
def illumination_uniformity(il: Illumination, side: str, width_cm, length_cm, nx, ny):
    """[VBA: Calculations.CalculateIlluminationUniformity]"""
    a = np.zeros((nx, ny))
    if not (il.b_spectrum or il.b_mono):
        return a
    sh = il.front if side == "front" else il.rear
    for i in range(nx):
        for j in range(ny):
            x = 10 * width_cm * i / (nx - 1)
            y = 10 * length_cm * j / (ny - 1)
            if sh.shape == "Uniform":
                a[i, j] = 1.0
            if sh.shape == "Point" and sh.point_z == 0:
                x0 = sh.point_x * width_cm / 10
                y0 = (100 - sh.point_y) * length_cm / 10
                r0 = sh.point_diameter / 2
                r = math.sqrt((x - x0) ** 2 + (y - y0) ** 2)
                a[i, j] = math.exp(-r ** 2 / r0 ** 2)
            if sh.shape == "Line":
                x0 = sh.line_peak * width_cm / 10
                y0 = (100 - sh.line_peak) * length_cm / 10
                r0 = sh.line_width / 2
                if sh.line_direction == "Side":
                    if sh.line_shape == "Box":
                        if abs(y - y0) <= r0:
                            a[i, j] = 1.0
                    else:
                        a[i, j] = math.exp(-(y - y0) ** 2 / r0 ** 2)
                if sh.line_direction == "Face":
                    if sh.line_shape == "Box":
                        if abs(x - x0) <= r0:
                            a[i, j] = 1.0
                    else:
                        a[i, j] = math.exp(-(x - x0) ** 2 / r0 ** 2)
                if sh.line_direction == "Diagonal":
                    asp = length_cm / width_cm
                    r = math.sqrt((y - asp * x) ** 2 / (asp ** 2 + 1))
                    if sh.line_shape == "Box":
                        if r <= r0:
                            a[i, ny - j - 1] = 1.0
                    else:
                        a[i, ny - j - 1] = math.exp(-r ** 2 / r0 ** 2)
    return a


# ============================================================== file format
def _table(vals, rows, cols):
    """GetRange: row-major fill; empty -> 0 (as the sheet's numeric reads of empty cells)."""
    out = np.zeros((rows, cols))
    for k in range(min(len(vals), rows * cols)):
        out[k // cols, k % cols] = _num(vals[k])
    return out


def _spectrum_table(vals):
    """The spectrum table of a device file: PC3D's 60 rows of 4, or as many rows as the key holds when a table of more
    than 60 rows was written (:meth:`PC3DDevice.with_spectrum`; OM174). Empty values at the end of the key do not
    count, so a file of PC3D gives the (60, 4) table as before. What PC3D itself does with more than 60 rows has not
    been tried."""
    k = len(vals)
    while k > 0 and not str(vals[k - 1]).strip():
        k -= 1
    return _table(vals, max(60, -(-k // 4)), 4)


def _strings(vals, n):
    return [(vals[k].strip() if k < len(vals) else "") for k in range(n)]


#: device-file key of :attr:`PC3DDevice.incident_power` (written only when it is set; PC3D skips keys it does not know)
INCIDENT_POWER_KEY = "picaflor.Illumination.IncidentPower"


def parse_pc3d_text(text: str) -> PC3DDevice:
    """Read a PC3D v1.6/1.7 device file (.txt). Unknown keys are ignored, as LoadFileContents does."""
    kv = {}
    for line in text.splitlines():
        line = line.rstrip("\r\n")
        if "=" not in line or "." not in line.split("=", 1)[0]:
            continue
        key, value = line.split("=", 1)
        kv[key.strip()] = value
    for key in [k for k in kv if k.startswith("PyC3D.")]:      # written before the rename to picaflor: read for good
        kv.setdefault("picaflor." + key[len("PyC3D."):], kv[key])
    if not kv.get("Program.Name", "").startswith("PC3D"):
        raise ValueError("That is not a PC3D file.")
    g = lambda k, d=None: kv.get(k, d)
    lst = lambda k: g(k, "").split(",")

    def bool3d(v):
        return v in ("3D layout", "True", "TRUE")

    def surface(prefix, rprefix):
        return SurfaceSpec(
            col_widths=[_num(v) for v in _strings(lst(f"Device.{prefix}ColWidths"), 5)],
            col_units=_strings(lst(f"Device.{prefix}WidthUnits"), 5),
            row_lengths=[_num(v) for v in _strings(lst(f"Device.{prefix}RowLengths"), 5)],
            row_units=_strings(lst(f"Device.{prefix}LengthUnits"), 5),
            contact=_table(lst(f"Device.{prefix}Contacts"), 5, 5),
            sheet_rho=_table(lst(f"Device.{prefix}SheetRho"), 5, 5),
            trans=_table(lst(f"Device.{prefix}Transmission"), 5, 5),
            haze=_table(lst(f"Device.{prefix}Haze"), 5, 5),
            spec_ref=_table(lst(f"Device.{prefix}SpecularReflectance"), 5, 5),
            diff_ref=_table(lst(f"Device.{prefix}DiffuseReflectance"), 5, 5),
            jo1=_table(lst(f"Recombination.{rprefix}Jo1"), 5, 5),
            jo2=_table(lst(f"Recombination.{rprefix}Jo2"), 5, 5),
            gsh=_table(lst(f"Recombination.{rprefix}Gsh"), 5, 5))

    def shape(p):
        pre = "Illumination." + ("" if p == "front" else "Rear")
        sh = g(f"Illumination.{'Front' if p == 'front' else 'Rear'}Shape", "Uniform").strip()
        line_dir = g(f"{pre}LineDirection", "Face").strip()
        line_dir = {"X-axis": "Side", "Y-axis": "Face"}.get(line_dir, line_dir)
        line_shape = g(f"{pre}LineShape", "Gaussian").strip()
        line_shape = "Box" if line_shape == "Uniform" else line_shape
        return Shape(shape=sh, point_x=_num(g(f"{pre}PointX"), 50), point_y=_num(g(f"{pre}PointY"), 50),
                     point_z=_num(g(f"{pre}PointZ"), 0), point_diameter=_num(g(f"{pre}PointDiameter"), 0.1),
                     line_direction=line_dir, line_shape=line_shape, line_peak=_num(g(f"{pre}LinePeak"), 50),
                     line_width=_num(g(f"{pre}LineWidth"), 0.1))

    si = g("Device.SiDiffusivities", "Silicon").strip()
    il = Illumination(spectrum_select=g("Illumination.SpectrumSelect", "Spectrum").strip(),
                      front_suns=_num(g("Illumination.FrontSuns"), 1), rear_suns=_num(g("Illumination.RearSuns"), 0),
                      front_power=_num(g("Illumination.FrontPower"), 0), rear_power=_num(g("Illumination.RearPower"), 0),
                      mono_lambda=_num(g("Illumination.MonoWavelength"), 1000),
                      optical_filter=_enable(g("Illumination.OpticalFilter", "Disable")),
                      filter_bandgap=_num(g("Illumination.FilterBandgap"), 1.7),
                      filter_edge=_num(g("Illumination.FilterEdge"), 0.3),
                      filter_subgap=_num(g("Illumination.FilterSubgap"), 5.0),
                      front=shape("front"), rear=shape("rear"))
    return PC3DDevice(
        width_mm=_num(g("Device.Width")), length_mm=_num(g("Device.Length")),
        height_um=_num(g("Device.Height", g("Device.Depth"))), temperature_c=_num(g("Device.Temperature"), 25),
        series_r=_num(g("Device.SeriesR")), doping=_num(g("Device.Doping")),
        si_diffusivities=si in ("Silicon", "True", "TRUE"),
        dn_entered=_num(g("Device.Dn")), dp_entered=_num(g("Device.Dp")),
        ni=_num(g("Recombination.IntrinsicConcentration")),
        tau_n_entered=_num(g("Recombination.ElectronLifetime")), tau_n_units=_units(g("Recombination.ElectronLifetimeUnits", "")),
        tau_p_entered=_num(g("Recombination.HoleLifetime")), tau_p_units=_units(g("Recombination.HoleLifetimeUnits", "")),
        ca=_num(g("Recombination.AugerCoefficient")),
        enable3d=bool3d(g("Device.Enable3D", "2D layout").strip()),
        front=surface("Front", "Front"), rear=surface("Rear", "Rear"),
        spectral=_table(lst("Device.SpectralTransmission"), 19, 3),
        spectrum=_spectrum_table(lst("Illumination.SpectrumData")),
        illumination=il,
        iv_increments=int(_num(g("Dashboard.IVincrements"), 8)),
        iv_type=g("Dashboard.IVtype", "Light IV").strip(),
        dark_iv_max=_num(g("Dashboard.DarkIVmax"), 0.8),
        eqe_fast={"True": "Fast", "TRUE": "Fast", "False": "Accurate", "FALSE": "Accurate"}.get(
            g("Dashboard.EQEfast", "Accurate").strip(), g("Dashboard.EQEfast", "Accurate").strip()),
        eqe_side=g("Dashboard.EQEside", "Front").strip(),
        eqe_min_lambda=_num(g("Dashboard.EQEminLambda"), 300), eqe_max_lambda=_num(g("Dashboard.EQEmaxLambda"), 1200),
        eqe_steps=int(_num(g("Dashboard.EQEstepsLambda"), 18)), eqe_bias=_num(g("Dashboard.EQEbias"), 0.35),
        enable_defects=tuple(_enable(v) for v in _strings(lst("Recombination.EnableDefects"), 3)),
        defect_position=_matrix(lst("Recombination.DefectPosition"), ((50, 50, 50), (50, 100, 50), (50, 100, 100))),
        defect_io=_vector(lst("Recombination.DefectIo"), (1e-9, 1e-8, 1e-7)),
        defect_n=_vector(lst("Recombination.DefectN"), (2, 2, 2)),
        line_defect_direction=_axis(g("Recombination.LineDefectDirection", "Face")),
        plane_defect_direction=_axis(g("Recombination.PlaneDefectDirection", "Side")),
        enable_temperature_model=g("Models.EnableTemperature", "Disable").strip(),
        enable_doping_model=g("Models.EnableDoping", "Disable").strip(),
        temp_exponent=_num(g("Models.TemperatureExponent"), 1.0),
        temp_ni_model=tuple(tuple(float(x) for x in r) for r in np.reshape(_vector(lst("Models.IntrinsicTemperatureModel"),
                                                                 (200, 47000, 300, 1e10, 400, 5.6e12)), (3, 2))),
        temp_optics_model=_vector(lst("Models.OpticsTemperatureModel"), (0.473, 636)),
        temp_surface_model=_vector(lst("Models.SurfaceTemperatureModel"), (2, 1, 0)),
        doping_bulk_model=_vector(lst("Models.BulkDopingModel"), (5e15, -0.8)),
        doping_surface_model=_vector(lst("Models.SurfaceDopingModel"), (9e15, 0.75)),
        description=g("Device.Description", ""),
        physics=Physics.from_kv(kv), user_generation=UserGeneration.from_kv(kv),
        incident_power=float(kv[INCIDENT_POWER_KEY]) if kv.get(INCIDENT_POWER_KEY, "").strip() else None)


def _enable(v: str) -> str:
    """BackwardCompatibility: True/False -> Enable/Disable."""
    v = (v or "").strip()
    return {"True": "Enable", "TRUE": "Enable", "False": "Disable", "FALSE": "Disable"}.get(v, v)


def _axis(v: str) -> str:
    """BackwardCompatibility: X-, Y-, Z-axis -> Side, Face, Top."""
    v = (v or "").strip()
    return {"X-axis": "Side", "Y-axis": "Face", "Z-axis": "Top"}.get(v, v)


def _vector(vals, default):
    if len(vals) < len(default) or all(v.strip() == "" for v in vals):
        return tuple(float(x) for x in default)
    return tuple(_num(vals[k], 0.0) for k in range(len(default)))


def _matrix(vals, default):
    flat = _vector(vals, tuple(x for r in default for x in r))
    n = len(default[0])
    return tuple(tuple(flat[r * n:(r + 1) * n]) for r in range(len(default)))


def _units(u: str) -> str:
    u = u.strip()
    if u == "ms":
        return "ms"
    if u == "s":
        return "s"
    if len(u) == 2 and u.endswith("s"):         # "µs" in whatever code page the file was written with
        return "µs"
    return u


def _fmt(v) -> str:
    """Shortest text that reads back as the same double (integers without a decimal point)."""
    v = float(v)
    if v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return repr(v)


def _list(values, template_values=None):
    """Comma list; a zero is written as an empty cell where the template cell was empty (as PC3D saves them)."""
    out = []
    for k, v in enumerate(values):
        t = template_values[k].strip() if template_values is not None and k < len(template_values) else "x"
        if isinstance(v, str):
            out.append(v)
        elif float(v) == 0 and t == "":
            out.append("")
        else:
            out.append(_fmt(v))
    return ",".join(out)


def to_pc3d_text(dev: PC3DDevice, template: str) -> str:
    """A PC3D v1.6/1.7 device file (.txt) for `dev`, written over an existing PC3D file used as a template
    (e.g. "PERC 2D.txt"): every key picaflor models is replaced, everything else (version line, plot settings) is kept
    and the stored results (Data.IVdata, Data.EQEdata and the Dashboard result cells) are cleared.
    The inverse of parse_pc3d_text."""
    il = dev.illumination
    kv, rng = {}, {}
    kv.update({"Device.Description": dev.description, "Device.Enable3D": "3D layout" if dev.enable3d else "2D layout",
               "Device.Width": _fmt(dev.width_mm), "Device.Length": _fmt(dev.length_mm),
               "Device.Depth": _fmt(dev.height_um), "Device.Height": _fmt(dev.height_um),
               "Device.Temperature": _fmt(dev.temperature_c), "Device.SeriesR": _fmt(dev.series_r),
               "Device.Doping": _fmt(dev.doping), "Device.SiDiffusivities": "Silicon" if dev.si_diffusivities else "Manual",
               "Device.Dn": _fmt(dev.dn_entered),
               "Device.Dp": _fmt(dev.dp_entered)})
    for side, pre in ((dev.front, "Front"), (dev.rear, "Rear")):
        rng[f"Device.{pre}ColWidths"] = list(side.col_widths)
        rng[f"Device.{pre}WidthUnits"] = list(side.col_units)
        rng[f"Device.{pre}RowLengths"] = list(side.row_lengths)
        rng[f"Device.{pre}LengthUnits"] = list(side.row_units)
        for t, name in (("contact", "Contacts"), ("sheet_rho", "SheetRho"), ("trans", "Transmission"), ("haze", "Haze"),
                        ("spec_ref", "SpecularReflectance"), ("diff_ref", "DiffuseReflectance")):
            rng[f"Device.{pre}{name}"] = list(np.asarray(getattr(side, t), float).ravel())
        for t, name in (("jo1", "Jo1"), ("jo2", "Jo2"), ("gsh", "Gsh")):
            rng[f"Recombination.{pre}{name}"] = list(np.asarray(getattr(side, t), float).ravel())
    rng["Device.SpectralTransmission"] = list(np.asarray(dev.spectral, float).ravel())
    units = lambda u: "\u00b5s" if u in ("µs", "us") else u
    kv.update({"Recombination.IntrinsicConcentration": _fmt(dev.ni),
               "Recombination.ElectronLifetime": _fmt(dev.tau_n_entered),
               "Recombination.ElectronLifetimeUnits": units(dev.tau_n_units),
               "Recombination.HoleLifetime": _fmt(dev.tau_p_entered),
               "Recombination.HoleLifetimeUnits": units(dev.tau_p_units),
               "Recombination.AugerCoefficient": _fmt(dev.ca),
               "Recombination.LineDefectDirection": dev.line_defect_direction,
               "Recombination.PlaneDefectDirection": dev.plane_defect_direction})
    rng["Recombination.DefectPosition"] = [v for r in dev.defect_position for v in r]
    rng["Recombination.EnableDefects"] = list(dev.enable_defects)
    rng["Recombination.DefectIo"] = list(dev.defect_io)
    rng["Recombination.DefectN"] = list(dev.defect_n)
    kv.update({"Illumination.SpectrumSelect": il.spectrum_select, "Illumination.FrontSuns": _fmt(il.front_suns),
               "Illumination.RearSuns": _fmt(il.rear_suns), "Illumination.FrontPower": _fmt(il.front_power),
               "Illumination.RearPower": _fmt(il.rear_power), "Illumination.MonoWavelength": _fmt(il.mono_lambda),
               "Illumination.OpticalFilter": il.optical_filter, "Illumination.FilterBandgap": _fmt(il.filter_bandgap),
               "Illumination.FilterEdge": _fmt(il.filter_edge), "Illumination.FilterSubgap": _fmt(il.filter_subgap),
               "Illumination.FrontShape": il.front.shape, "Illumination.RearShape": il.rear.shape})
    for sh, pre in ((il.front, ""), (il.rear, "Rear")):
        kv.update({f"Illumination.{pre}PointX": _fmt(sh.point_x), f"Illumination.{pre}PointY": _fmt(sh.point_y),
                   f"Illumination.{pre}PointZ": _fmt(sh.point_z), f"Illumination.{pre}PointDiameter": _fmt(sh.point_diameter),
                   f"Illumination.{pre}LineDirection": sh.line_direction, f"Illumination.{pre}LineShape": sh.line_shape,
                   f"Illumination.{pre}LinePeak": _fmt(sh.line_peak), f"Illumination.{pre}LineWidth": _fmt(sh.line_width)})
    rng["Illumination.SpectrumData"] = list(np.asarray(dev.spectrum, float).ravel())
    kv.update({"Dashboard.IVtype": dev.iv_type, "Dashboard.IVincrements": str(int(dev.iv_increments)),
               "Dashboard.DarkIVmax": _fmt(dev.dark_iv_max), "Dashboard.EQEside": dev.eqe_side,
               "Dashboard.EQEminLambda": _fmt(dev.eqe_min_lambda), "Dashboard.EQEmaxLambda": _fmt(dev.eqe_max_lambda),
               "Dashboard.EQEstepsLambda": str(int(dev.eqe_steps)), "Dashboard.EQEbias": _fmt(dev.eqe_bias),
               "Dashboard.EQEfast": dev.eqe_fast})
    kv["Dashboard.ContactVoltage"] = "0"
    for k in ("IlluminationPower", "Efficiency", "IVwarning", "Jsc", "Voc", "Pmax", "FillFactor",
              "EQEtotalCurrent", "EQEwarning"):
        kv[f"Dashboard.{k}"] = ""
    kv.update({"Models.EnableTemperature": dev.enable_temperature_model, "Models.TemperatureExponent": _fmt(dev.temp_exponent),
               "Models.EnableDoping": dev.enable_doping_model})
    rng["Models.IntrinsicTemperatureModel"] = [v for r in dev.temp_ni_model for v in r]
    rng["Models.OpticsTemperatureModel"] = list(dev.temp_optics_model)
    rng["Models.SurfaceTemperatureModel"] = list(dev.temp_surface_model)
    rng["Models.BulkDopingModel"] = list(dev.doping_bulk_model)
    rng["Models.SurfaceDopingModel"] = list(dev.doping_surface_model)
    out = []
    for line in template.splitlines():
        if "=" in line and "." in line.split("=", 1)[0]:
            key, value = line.split("=", 1)
            key = key.strip()
            if key.startswith(("picaflor.", "PyC3D.")):          # Phase E keys are re-written below from `dev`
                continue
            if key in kv:
                line = f"{key}={kv[key]}"
            elif key in rng:
                line = f"{key}={_list(rng[key], value.split(','))}"
            elif key in ("Data.IVdata", "Data.EQEdata"):
                line = f"{key}=" + "," * value.count(",")
        out.append(line)
    # Phase E keys (ignored by PC3D); none are written for default physics, so the file equals v0.2.0's
    extra = dict(dev.physics.to_kv())
    if dev.user_generation is not None:
        extra.update(dev.user_generation.to_kv())
    if dev.incident_power is not None:                    # Gate TR4; PC3D skips the key
        extra[INCIDENT_POWER_KEY] = repr(float(dev.incident_power))
    if extra:
        while out and out[-1] == "":
            out.pop()
        out.extend(f"{k}={v}" for k, v in extra.items())
    return "\r\n".join(out) + "\r\n"


def save_pc3d_file(dev: PC3DDevice, path: str, template_path: str):
    """Write `dev` as a PC3D device file that PC3D v1.7 can open (File > Load), using an existing PC3D file as the
    template (see to_pc3d_text). The file is written in the Windows-1252/latin-1 encoding PC3D uses."""
    with open(template_path, "rb") as f:
        template = f.read().decode("latin-1")
    text = to_pc3d_text(dev, template)
    with open(path, "wb") as f:
        f.write(text.encode("latin-1"))


def load_pc3d_file(path: str) -> PC3DDevice:
    """Read a PC3D v1.6/1.7 device file (the ``.txt`` written by PC3D's *Save* button) into a :class:`PC3DDevice`.

    The file is decoded as Windows-1252/latin-1, as PC3D writes it. See :func:`parse_pc3d_text`."""
    with open(path, "rb") as f:
        raw = f.read()
    return parse_pc3d_text(raw.decode("latin-1"))

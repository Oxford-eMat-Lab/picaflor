"""PC3S inputs (the Device, Dashboard and Optics sheets) and the result of one solve."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .constants import NTYPE, PI, PLANAR, PTYPE, T_OFFSET, TEXTURES, VT300
from .materials import si_intrinsic
from . import defaults as _defaults


# ---------------------------------------------------------------- inputs (sheet cells)
@dataclass
class PC3SDevice:
    """A PC3S device: the textured near-surface region of a wafer, as PC3S's Device, Dashboard and Optics sheets
    describe it. The defaults are the PC3S v1.0 workbook's saved example (:meth:`example`); read a workbook with
    :meth:`from_workbook` or a PC3S device file with :meth:`from_file`, or set the fields directly."""
    texture_type: str = "Pyramids"             #: ``"Planar"``, ``"Grooves"`` (2D V-grooves), ``"Pyramids"`` or ``"Inverted"`` pyramids
    texture_depth_um: float = 3.0              #: height of the texture features (valley to peak), µm
    base_height_um: float = 2.0                #: thickness of planar silicon below the texture valleys included in the domain, µm
    texture_angle_deg: float = 54.7            #: facet angle to the wafer plane, degrees (54.7 = (111) facets on (100) Si)
    diffusion_type: str = "n-type"             #: dopant type of the diffused surface layer: ``"n-type"`` or ``"p-type"``
    diffusion_peak: float = 2e19               #: surface dopant concentration the diffusion would give on a planar surface, cm⁻³
    diffusion_depth_um: float = 0.3            #: diffusion depth parameter √(4Dt), µm
    diffusion_shape: str = "gaussian"          #: ``"gaussian"`` (fixed dose, drive-in), ``"erfc"`` (constant surface concentration) or ``"none"``
    doping_type: str = "p-type"                #: wafer (background) doping type: ``"p-type"`` or ``"n-type"``
    doping: float = 1e16                       #: wafer doping, cm⁻³ (magnitude)
    charge_peak: float = 1e12                  #: fixed charge density in the dielectric at the texture peaks, cm⁻² (signed, q units)
    charge_valley: float = 1e12                #: fixed charge density at the texture valleys, cm⁻²
    charge_shape: str = "Uniform"              #: variation of the charge from peak to valley: ``"Uniform"``, ``"Linear"`` or ``"Log"``
    permittivity: float = 11.9                 #: relative permittivity of silicon used in Poisson's equation
    s_peak: float = 1000.0                     #: surface recombination velocity at the peaks, cm/s
    s_valley: float = 1000.0                   #: surface recombination velocity at the valleys, cm/s
    s_shape: str = "Uniform"                   #: variation of S from peak to valley: ``"Uniform"``, ``"Linear"`` or ``"Log"``
    ni25: float = 8.56e9                       #: intrinsic carrier density at 25 °C, cm⁻³ (scaled to ``temperature_c``)
    tau_n_us: float = 10.0                     #: SRH electron lifetime, µs
    tau_p_us: float = 100.0                    #: SRH hole lifetime, µs
    auger_p: float = 9.9e-32                   #: Auger coefficient of the hole term Cp, cm⁶/s
    auger_n: float = 2.2e-31                   #: Auger coefficient of the electron term Cn, cm⁶/s
    temperature_c: float = 25.0                #: temperature, °C
    vp_slope: float = 0.014                    #: band-gap narrowing in the valence band: slope of Vp = slope·ln(NA/onset), V
    vp_onset: float = 1.4e17                   #: acceptor density above which valence-band narrowing starts, cm⁻³
    vn_slope: float = 0.014                    #: conduction-band narrowing slope (Vn = slope·ln(ND/onset)), V
    vn_onset: float = 1.4e17                   #: donor density above which conduction-band narrowing starts, cm⁻³
    defect_enable: tuple = ("Disable", "Disable", "Disable")   #: (point, line, plane) defect switches
    line_defect_direction: str = "Face"        #: line defect axis: ``"Side"``, ``"Face"`` or ``"Top"``
    plane_defect_direction: str = "Side"       #: plane defect normal: ``"Side"``, ``"Face"`` or ``"Top"``
    defect_position: tuple = ((50.0, 0.0, 50.0), (50.0, 100.0, 50.0), (50.0, 100.0, 100.0))   #: [point, line, plane][x, y, z] positions, % of the domain (default: the workbook example)
    defect_tau_n_ns: float = 1.0               #: electron lifetime inside defect nodes, ns
    defect_tau_p_ns: float = 10.0              #: hole lifetime inside defect nodes, ns
    defect_bgn: float = 0.1                    #: extra band-gap narrowing inside defect nodes, eV (split equally between the bands)
    # dashboard
    resolution: object = 40                    #: nodes along z minus one (int), or ``"Max"`` (100, 80, 60 in 1D, 2D, 3D)
    contact_mode: str = "Bipolar"              #: ``"Bipolar"``, ``"Floating"``, ``"Open"``, ``"FlatBand"`` or ``"Lateral"``
    voltage: float = 0.5                       #: applied voltage, V (mV in Lateral mode)
    illumination: str = "Dark"                 #: dashboard light setting; generation is used once :meth:`picaflor_s.PC3S.solve_generation` has run
    convergence: float = 1e-4                  #: relative convergence goal
    max_iterations: int = 500                  #: maximum outer iterations
    damping: float = 1.0                       #: damping of the quasi-Fermi potential updates
    # optics
    spectrum_select: str = "Spectrum"          #: ``"Spectrum"``, ``"Mono"`` or ``"Both"``
    front_suns: float = 1.0                    #: multiplier of the spectrum table
    front_power: float = 1.0                   #: monochromatic power, W/cm²
    mono_lambda: float = 1000.0                #: monochromatic wavelength, nm
    encapsulation_index: float = 1.0           #: refractive index of the medium above the coatings (1 = air)
    spectrum: np.ndarray = field(default_factory=_defaults.default_spectrum)   #: (rows ≤ 59, 4): λ (nm), power per bin (W/m²), α of Si (cm⁻¹), refractive index of Si; default PC3S's own (:mod:`picaflor_s.defaults`)
    coating: np.ndarray = field(default_factory=lambda: _defaults.coating_table(_defaults.EXAMPLE_COATING))   #: (6, 3) coating layers: rows d (nm), n at 2 eV, dn/dE (1/eV), Eg (eV), k band, k FCA; column 1 = next to Si; default the workbook example
    spectral_lambdas: tuple = tuple(300.0 + 50 * k for k in range(19))   #: wavelengths of the spectral-transmission output, nm
    description: str = _defaults.EXAMPLE_DESCRIPTION   #: free text (Device!N2)
    # Phase F, Gate F10 (picaflor-s only; defaults are PC3S): carrier statistics and dopant ionisation
    statistics: str = "Boltzmann"              #: ``"Boltzmann"`` (PC3S) or ``"Fermi-Dirac"``
    ionization: str = "full"                   #: ``"full"`` (PC3S) or ``"incomplete"``
    nc: float = 0.0                            #: effective density of states of the conduction band at the device temperature, cm⁻³ (needed by either option)
    nv: float = 0.0                            #: effective density of states of the valence band, cm⁻³
    ed: float = 0.0                            #: donor level below the conduction band, E_c − E_D, eV (incomplete ionisation)
    ea: float = 0.0                            #: acceptor level above the valence band, E_A − E_v, eV
    gd: float = 0.0                            #: donor degeneracy factor
    ga: float = 0.0                            #: acceptor degeneracy factor
    # Phase F, Gate F18 (picaflor-s only; default is PC3S's own model): band-gap narrowing
    bgn: str = "PC3S"                          #: ``"PC3S"`` (0.014 V·ln(N/1.4e17) per band, an apparent narrowing) or ``"Schenk"`` (Schenk 1998, for Fermi–Dirac statistics; :mod:`picaflor_s.schenk`)
    # Gate K1 (picaflor-s only; default is PC3S): carrier mobility
    mobility: str = "PC1D"                     #: ``"PC1D"`` (PC3S: PC1D's mobility at the total doping, fixed per node) or ``"Klaassen"`` (Klaassen 1992, depends on the doping and the carrier densities; :mod:`picaflor_s.klaassen`)

    # Gate TP8 (picaflor-s only; default is PC3S's own law): the temperature dependence of the intrinsic density
    ni_model: str = "PC3S"                     #: ``"PC3S"`` (PC3S: a parabola in ln n_i against 1/T through ``ni25``) or a published fit pinned to ``ni25`` at 25 °C: ``"sproul1991"``, ``"misiakos1993"``, ``"sproul1993"``, ``"trupke2003"`` (:mod:`picaflor_s.temperature`)

    auger_model: str = "constant"              #: ``"constant"`` (``auger_p``, ``auger_n``) or an Auger law evaluated at the device temperature from the local densities: ``"niewelt2022"``, ``"black2026"``, ``"altermatt1997"``, ``"sentaurus"`` (:mod:`picaflor_s.temperature`)
    donor: str = "P"                           #: donor species for ``ionization = "altermatt2006"``: ``"P"`` or ``"As"``
    acceptor: str = "B"                        #: acceptor species for ``ionization = "altermatt2006"``: ``"B"`` or ``"Al"``
    fca_model: str = "none"                    #: free-carrier absorption in the photogeneration: ``"none"`` (PC3S), ``"baker_finch2014"`` (heavily doped silicon; Baker-Finch et al. 2014) or ``"sturm_reaves1992"`` (∝ T λ²): the light is absorbed with α + α_FCA of the region's mean carrier densities and α/(α + α_FCA) of it generates carriers
    fca_t_law: str = "linear"                  #: with ``fca_model = "baker_finch2014"``: ``"linear"`` (its 300 K fit times T/300, an assumption) or ``"none"``

    def check_statistics(self):
        """The carrier-statistics and ionisation options and their inputs (no defaults: the docs quote typical values)."""
        if self.statistics not in ("Boltzmann", "Fermi-Dirac") or self.ionization not in ("full", "incomplete", "altermatt2006"):
            raise ValueError("statistics: 'Boltzmann' or 'Fermi-Dirac'; ionization: 'full', 'incomplete' or 'altermatt2006'")
        if self.ionization == "altermatt2006":
            from . import temperature as _t
            if self.donor not in _t.DONORS or self.acceptor not in _t.ACCEPTORS:
                raise ValueError(f"ionization 'altermatt2006': donor one of {_t.DONORS}, acceptor one of {_t.ACCEPTORS}")
        if (self.statistics == "Fermi-Dirac" or self.ionization != "full") and not (self.nc > 0 and self.nv > 0):
            raise ValueError("Fermi-Dirac statistics and incomplete ionisation need nc > 0 and nv > 0 (cm^-3)")
        if self.ionization == "incomplete" and not (self.gd > 0 and self.ga > 0):
            raise ValueError("incomplete ionisation needs ed, ea (eV) and gd > 0, ga > 0")
        return self

    def check_mobility(self):
        """The mobility model: ``"PC1D"`` or ``"Klaassen"``, else ``ValueError``."""
        if self.mobility not in ("PC1D", "Klaassen"):
            raise ValueError("mobility: 'PC1D' or 'Klaassen'")
        return self

    def check_bgn(self):
        """The band-gap narrowing model; ``"Schenk"`` with Boltzmann statistics warns."""
        if self.bgn not in ("PC3S", "Schenk"):
            raise ValueError("bgn: 'PC3S' or 'Schenk'")
        if self.bgn == "Schenk" and self.statistics != "Fermi-Dirac":
            import warnings
            from .schenk import SchenkBoltzmannWarning
            from .limits import with_reference
            warnings.warn(SchenkBoltzmannWarning(with_reference(
                "bgn = 'Schenk' with Boltzmann statistics: Schenk's narrowing is derived for degenerate statistics and is "
                "meant for statistics = 'Fermi-Dirac'; Boltzmann statistics with it counts the degeneracy in neither place",
                SchenkBoltzmannWarning.limit)), stacklevel=3)
        return self

    # ------------------------------------------------------------ MapInputParameters
    @property
    def texture(self):
        """(texture code, facet angle in rad, texture depth in cm), with zero angle or depth treated as planar."""
        t = TEXTURES[self.texture_type]
        ang = self.texture_angle_deg * PI / 180
        depth = self.texture_depth_um * 1e-4
        if t == PLANAR:
            ang = 0.0
        if ang == 0:
            depth = 0.0
        if depth == 0:
            t = PLANAR
        return t, ang, depth

    @property
    def vt(self):
        """Thermal voltage kT/q at ``temperature_c``, V."""
        return VT300 * (self.temperature_c + T_OFFSET) / 300

    @property
    def ni(self):
        """Intrinsic density at ``temperature_c``, cm⁻³: :func:`si_intrinsic`, or the fit of ``ni_model`` pinned to
        ``ni25`` at 25 °C (:func:`picaflor_s.temperature.ni_pinned`)."""
        if self.ni_model == "PC3S":
            return si_intrinsic(self.temperature_c + T_OFFSET, self.ni25)
        from . import temperature as _t
        if self.ni_model not in _t.NI_MODELS:
            raise ValueError(f"ni_model: one of {_t.NI_MODELS}")
        return _t.ni_pinned(self.temperature_c + T_OFFSET, self.ni_model, self.ni25)

    def with_temperature(self, temperature_c, dos=None, auger=None, srh_law=None, srh_coeff=0.0, optics=None):
        """Copy of the device at another temperature. The intrinsic density, the mobility and Schenk's narrowing
        follow ``temperature_c`` by themselves; each argument converts inputs that hold at one temperature only:
        ``dos`` ("green1990" or "t32") scales ``nc``, ``nv``; ``auger="altermatt1997"`` scales ``auger_p`` with
        C_p(T) (``auger_n`` has no temperature law there); ``srh_law`` ("power", "exp", "multiphonon") with
        ``srh_coeff`` scales the SRH lifetimes; ``optics="green2022"`` scales the absorption column of the spectrum
        (:mod:`picaflor_s.temperature`). With no argument only the temperature changes."""
        from dataclasses import replace
        from . import temperature as _t
        t0, t1 = self.temperature_c + T_OFFSET, float(temperature_c) + T_OFFSET
        kw = dict(temperature_c=float(temperature_c))
        if dos is not None:
            (c0, v0), (c1, v1) = _t.dos(t0, dos), _t.dos(t1, dos)
            kw.update(nc=self.nc * c1 / c0, nv=self.nv * v1 / v0)
        if auger is not None:
            if auger != "altermatt1997":
                raise ValueError(f"auger: 'altermatt1997', not {auger!r}")
            kw.update(auger_p=self.auger_p * _t.cp_altermatt1997(t1) / _t.cp_altermatt1997(t0))
        if srh_law is not None:
            f = _t.srh_tau_factor(t1, srh_law, srh_coeff) / _t.srh_tau_factor(t0, srh_law, srh_coeff)
            kw.update(tau_n_us=self.tau_n_us * f, tau_p_us=self.tau_p_us * f)
        if optics is not None:
            if optics != "green2022":
                raise ValueError(f"optics: 'green2022', not {optics!r}")
            sp = np.array(self.spectrum, dtype=float)
            ok = sp[:, 0] > 0
            sp[ok, 2] = sp[ok, 2] * (_t.alpha_factor_green2022(sp[ok, 0], t1) / _t.alpha_factor_green2022(sp[ok, 0], t0))
            kw.update(spectrum=sp)
        return replace(self, **kw)

    @property
    def background_type(self):
        """PTYPE (1) or NTYPE (2) for the wafer."""
        return PTYPE if self.doping_type == "p-type" else NTYPE

    @property
    def tau_n(self):
        """Electron lifetime in s (an entry ≤ 0 becomes 1 s, as PC3S does)."""
        return 1.0 if self.tau_n_us <= 0 else self.tau_n_us * 1e-6

    @property
    def tau_p(self):
        """Hole lifetime in s (an entry ≤ 0 becomes 0, as PC3S does)."""
        return 0.0 if self.tau_p_us <= 0 else self.tau_p_us * 1e-6

    @property
    def surface_type(self):
        """PTYPE or NTYPE: the net doping type at the surface (wafer doping plus the diffusion peak)."""
        ns = self.doping if self.background_type == PTYPE else -self.doping
        peak = 0.0 if self.diffusion_shape == "none" else self.diffusion_peak
        ns = ns + peak if self.diffusion_type == "p-type" else ns - peak
        return PTYPE if ns > 0 else NTYPE

    @classmethod
    def example(cls):
        """The PC3S v1.0 workbook's saved example ("Nitride passivated n+"), built without the workbook: equal, field
        by field, to ``from_workbook("PC3S v1.0.xlsm")``."""
        return cls()

    @classmethod
    def from_file(cls, path):
        """Read a PC3S device file (saved by PC3S's Save button or by :meth:`to_file`); :mod:`picaflor_s.devicefile`."""
        from .devicefile import read_device
        return read_device(path, cls)

    def to_file(self, path, results=None):
        """Write a PC3S device file that PC3S v1.0 can load; :mod:`picaflor_s.devicefile`."""
        from .devicefile import write_device
        write_device(self, path, results)

    @classmethod
    def from_workbook(cls, path):
        """A device from the saved sheet state of a PC3S workbook (.xlsm), read without Excel."""
        from .xlsm import load, get
        s = load(path)
        g = lambda r: get(s, r)
        num = lambda r, d=0.0: d if g(r) in (None, "") else float(g(r))
        spec = np.array([[0.0 if v in (None, "") else float(v) for v in row] for row in g("Optics!A14:D72")])
        coat = np.array([[0.0 if v in (None, "") else float(v) for v in row] for row in g("Optics!F3:H8")])
        res = g("Dashboard!D3")
        return cls(
            texture_type=g("Device!B5"), texture_depth_um=num("Device!D5"), base_height_um=num("Device!G5"),
            texture_angle_deg=num("Device!J5"), diffusion_type=g("Device!B8"), diffusion_peak=num("Device!D8"),
            diffusion_depth_um=num("Device!G8"), diffusion_shape=g("Device!J8"), doping_type=g("Device!B10"),
            doping=num("Device!D10"), charge_peak=num("Device!D13"), charge_valley=num("Device!H13"),
            charge_shape=g("Device!K13"), permittivity=num("Device!O13"), s_peak=num("Device!D16"),
            s_valley=num("Device!H16"), s_shape=g("Device!K16"), ni25=num("Device!G18"), tau_n_us=num("Device!C18"),
            tau_p_us=num("Device!C19"), auger_p=num("Device!K18"), auger_n=num("Device!K19"),
            temperature_c=num("Device!O16"), vp_slope=num("Device!O20"), vp_onset=num("Device!O21"),
            vn_slope=num("Device!O23"), vn_onset=num("Device!O24"),
            defect_enable=tuple(r[0] for r in g("Device!C22:C24")),
            line_defect_direction=g("Device!D23"), plane_defect_direction=g("Device!D24"),
            defect_position=tuple(tuple(float(v or 0) for v in r) for r in g("Device!E22:G24")),
            defect_tau_n_ns=num("Device!J22"), defect_tau_p_ns=num("Device!J23"), defect_bgn=num("Device!J24"),
            resolution=res if res == "Max" else int(res), contact_mode=g("Dashboard!D2"), voltage=num("Dashboard!G1"),
            illumination=g("Dashboard!G2"), convergence=num("Dashboard!D4"), max_iterations=int(num("Dashboard!B20")),
            damping=num("Dashboard!D20"), spectrum_select=g("Optics!B2"), front_suns=num("Optics!C5"),
            front_power=num("Optics!C8"), mono_lambda=num("Optics!C9"), encapsulation_index=num("Optics!G10"),
            spectrum=spec, coating=coat,
            spectral_lambdas=tuple(float(r[0]) for r in g("Dashboard!K11:L29")),
            description="" if g("Device!N2") is None else str(g("Device!N2")))


@dataclass
class SolveResult:
    """The result of one PC3S solve (Solver.SolveNodes): totals per projected area and convergence. ``converged`` is False when the iteration limit was reached (PC3S shows
    "Unsolved"); ``history`` holds the convergence record of every outer iteration."""
    mode: int                      #: contact mode code (1 Bipolar, 2 Floating, 3 Open, 4 FlatBand, 5 Lateral)
    voltage: float                 #: applied voltage, V
    converged: bool                #: True if the convergence goal was met within ``max_iterations``
    iterations: int                #: outer iterations used
    flat_band_loops: int           #: loops of the initial Poisson (ψ) relaxation
    total_recombination: float     #: recombination per projected area, cm⁻² s⁻¹
    bulk_recombination: float      #: volume part, cm⁻² s⁻¹
    surface_recombination: float   #: surface (S) part, cm⁻² s⁻¹
    lateral_current: float         #: lateral current through the mid-plane (Lateral mode), A
    total_generation: float        #: photogeneration per projected area, cm⁻² s⁻¹
    history: tuple = ()            #: per outer iteration: (convergence error, last ψ, φp, φn updates in V — signed maxima as RefineLocal returns them; φ update 0 where not solved)
    note: str = ""                 #: "" normally; "null" when PC3S would post null (Open mode without generation, :meth:`PC3S.solve`)
    residuals: dict = None         #: residuals of the final state: ``psi``, ``phip``, ``phin`` each a dict(max_update in V — the largest absolute update one more relaxation sweep would make —, relative — ‖F‖₂/‖Σ|terms|‖₂ of the discrete equation); None for an equation that is not relaxed in the solve

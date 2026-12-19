"""End-to-end PC3D simulation of a device file with picaflor's own optics and the 2D or 3D solver.

Ports the macro layer: ScanMacros.MacroLightIV, MacroDarkIV, MacroPseudoIV, MacroSunsVoc, MacroSlowEQE ("Accurate"
EQE) and MacroFastEQE, the circuit model fitted after each I–V (FileHandling.UpdateCircuitModel), with the solver
chosen as PC3D does (Functions.Requires3D: Calc2D/Adjust2D when the layout, illumination and bulk defects are
y-uniform, Calc3D/Adjust3D otherwise). Every converged solve carries PC3D's free-energy loss analysis (result.fela).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import iv as ivmod
from .circuit import circuit_model
from .data import interpolate_columns
from .defects import DefectSpec
from .robust import (BulkDefectError, EQE_PROFILE, EQE_TEXTZ_NOT_SPECTRAL, EQE_TEXTZ_REAR, EQEUnavailableError,
                     ResolutionWarning, StrongDefectWarning, resolution_note, strong_defect_note)
from .device import PC3DDevice, map_surface, surface_average, load_pc3d_file
from .lambertian import Photogeneration
from .solver2d import Device2D, Solver2D, SurfaceTable
from .solver3d import Device3D, Solver3D
from .units import HC, Q


from . import continuation as _cont
from .continuation import SOLVER_FAILURES as _SOLVER_FAILURES   # noqa: F401 (kept for scripts of earlier gates)


@dataclass
class EQEResult:
    """Quantum efficiency curve, as PC3D writes it on its Data sheet (columns D–F) and Dashboard."""
    lam: list                 #: wavelengths, nm
    eqe: list                 #: external quantum efficiency, % (includes the optical-filter column)
    iqe: list                 #: internal quantum efficiency, % (current per photon absorbed in the wafer)
    bias_jsc: float           #: short-circuit current of the light bias alone, A/cm² (0 for the fast EQE)
    total_current: float      #: EQE integrated over the spectrum table on the probed side, A/cm²
    warning: str = ""         #: PC3D's EQE warning text ("Non-uniform illumination", "Filtered illumination") or ""


class Simulation:
    """A PC3D device prepared for solving: picaflor's equivalent of pressing PC3D's buttons.

    On construction the device is "fitted" (``fit mm`` columns resized), PC3D's rules decide whether a 2D or a 3D
    solver is needed (:meth:`picaflor.device.PC3DDevice.requires_3d`) and how many harmonics to use
    (:meth:`picaflor.device.PC3DDevice.harmonics`), the surface tables are mapped onto the solution nodes and the
    photogeneration of the device's illumination is computed once. The methods then run single solves and the I–V
    and EQE macros.

    Parameters
    ----------
    dev : PC3DDevice
        The device.
    resolution : str or int, optional
        Overrides ``dev.resolution``: ``"Auto"`` or the number of harmonics per axis (PC3D offers 10, 20, 40).
    convergence : float, optional
        Overrides ``dev.convergence`` (relative change of the total recombination between iterations).
    max_iterations : int, optional
        Raises PC3D's 30-iteration cap (``GlobalVariables.nMaxIterations``); None keeps PC3D's value. Fine layouts with
        many regions may need 100.
    fast : bool, optional
        True uses the vectorised 2D/3D solvers (:mod:`picaflor.solver2d_fast`, :mod:`picaflor.solver3d_fast`). They repeat
        PC3D's per-node arithmetic and give bit-identical results, several times faster. The default ``Numerics()``
        uses them anyway; ``fast`` matters only with ``Numerics.legacy()``.
    numerics : picaflor.numerics.Numerics, optional
        Numerical options. Default ``Numerics()``: the vectorised solvers and the sparse surface step;
        ``Numerics.legacy()`` reproduces PC3D v1.7 bit for bit. See :mod:`picaflor.numerics`.

    Attributes
    ----------
    dev : PC3DDevice
        The fitted device actually simulated.
    b3d : bool
        True if the 3D solver is used.
    hx, hy, hz : int
        Harmonics along x, y, z (nodes = harmonics + 1; ``hy = 1`` in 2D).
    front, rear : picaflor.device.SurfaceNodes
        Surface parameters on the solution nodes, in solver units.
    optics : picaflor.lambertian.Photogeneration
        The optical model on the node grid.
    gen : numpy.ndarray
        Photogeneration rate G(x, y, z) of the device illumination, cm⁻³ s⁻¹, shape (nx, ny, nz).
    g_tot : float
        Total photogeneration per unit area, cm⁻² s⁻¹ (q·g_tot is the photogenerated current density).
    front_illum, rear_illum : numpy.ndarray
        Illumination-shape maps (nx, ny), 1 for uniform light.
    solver : picaflor.solver2d.Solver2D or picaflor.solver3d.Solver3D
        The electrical solver.
    """

    def __init__(self, dev: PC3DDevice, resolution=None, convergence=None, max_iterations=None, fast=False,
                 numerics=None):
        from .numerics import Numerics
        self.numerics = (Numerics() if numerics is None else numerics).check()   #: numerical options
        fast = (fast or self.numerics.vectorised or self.numerics.surface_solver != "dense"   # Gate N2 needs them
                or self.numerics.outer != "pc3d")                                       # and Gate N10
        self.max_iterations = max_iterations      #: None = PC3D's 30-iteration cap
        self.fast = fast                          #: vectorised solvers (bit-identical)
        d = dev.fitted()
        if resolution is not None:
            d = PC3DDevice(**{**d.__dict__, "resolution": resolution})
        if convergence is not None:
            d = PC3DDevice(**{**d.__dict__, "convergence": convergence})
        d.check_supported()
        self.dev = d
        self.b3d = d.requires_3d()
        self.hx, self.hy, self.hz = d.harmonics(table=self.numerics.table_resolution)
        if self.numerics.table_resolution and d.physics.bulk_tau_table:      # Gate ER9
            note = resolution_note(d.height, d.table_diffusion_length(), self.hz, d.resolution == "Auto")
            if note:
                import warnings
                warnings.warn(ResolutionWarning(note), stacklevel=2)
        nx, ny = self.hx + 1, self.hy + 1
        self.front = (d.front_layout.map_nodes(d.width, d.length, nx, ny, d.p_type) if d.front_layout is not None
                      else map_surface(d.front, d.width, d.length, nx, ny, d.p_type, d.enable3d))
        self.rear = (d.rear_layout.map_nodes(d.width, d.length, nx, ny, d.p_type) if d.rear_layout is not None
                     else map_surface(d.rear, d.width, d.length, nx, ny, d.p_type, d.enable3d))
        self.optics = Photogeneration(d, self.hx, self.hy, self.hz, self.front, self.rear)
        defects = DefectSpec.from_device(d) if any(d.defects_enabled) else None
        self.defects = defects
        crho = _contact_rho(d) if d.physics.has_contact_laws else None      # Phase E Gate 16
        if self.b3d:
            from .solver3d_fast import Solver3DFast
            self.solver = (Solver3DFast if fast else Solver3D)(Device3D(d.width, d.length, d.height, d.doping, d.ni, d.vt, d.dn, d.dp, d.tau_n,
                                            d.tau_p, d.ca, self.front, self.rear, self.hx, self.hy, self.hz,
                                            defects=defects, series_r=d.series_r, physics=d.physics, contact_rho=crho))
        else:
            row = lambda s: SurfaceTable(list(s.col_widths), [u == "%" for u in s.col_units], list(s.contact[0]),
                                         list(s.sheet_rho[0]), list(s.jo1[0]), list(s.jo2[0]), list(s.gsh[0]))
            from .solver2d_fast import Solver2DFast
            self.solver = (Solver2DFast if fast else Solver2D)(Device2D(d.width, d.length, d.height, d.doping, d.ni, d.vt, d.dn, d.dp, d.tau_n,
                                            d.tau_p, d.ca, row(d.front), row(d.rear), self.hx, self.hz,
                                            defects=defects, series_r=d.series_r, physics=d.physics,
                                            front_nodes2d=None if d.front_layout is None else
                                            d.front_layout.map_nodes_2d(d.width, nx, 2, d.p_type),
                                            rear_nodes2d=None if d.rear_layout is None else
                                            d.rear_layout.map_nodes_2d(d.width, nx, 2, d.p_type), contact_rho=crho))
        self.solver.numerics = self.numerics
        if defects is not None:                       # limitation L9 (documentation prompt version 4, piece D10)
            eq = self.solver.eq
            q_d_n0 = Q * (d.dn * eq.n0 if d.p_type else d.dp * eq.p0)
            note = strong_defect_note(defects, q_d_n0)
            if note:
                import warnings
                warnings.warn(StrongDefectWarning(note), stacklevel=2)
        self.front_illum = self.optics.illumination("front")
        self.rear_illum = self.optics.illumination("rear")
        self.physics = d.physics.check()
        if self.numerics.table_reference and self.physics.bulk_tau_table:     # Gate ER7: the table in the numerics
            self.solver.use_table(self.physics.bulk_tau_table, self.physics.bulk_tau_kind)
        if d.user_generation is None:
            self.g_tot, self.gen = self.optics.solve()
        else:                  # Phase E (Gate 11): user-defined G(z) or G(x, z) replaces the optics
            self.g_tot, self.gen = d.user_generation.nodes(d.width, d.height, self.hx + 1, self.hy + 1, self.hz + 1)

    @classmethod
    def from_file(cls, path, **kw):
        """Load a PC3D device file and prepare it (keyword arguments as for the constructor)."""
        return cls(load_pc3d_file(path), **kw)

    def _g(self, v):
        return v if self.b3d else v[:, 0, :]

    def solve(self, voltage, open_circuit=False, gen=None, g_tot=None, recover=True):
        """Solve one operating point; PC3D's *Solve* button.

        Parameters
        ----------
        voltage : float
            Contact voltage V, volts (forward bias positive). In open-circuit mode it is only the starting guess.
        open_circuit : bool
            False: Contact mode, V is applied between the electron and hole contacts. True: Voc mode, the contacts
            of the minority-carrier type are disconnected and the open-circuit voltage is found
            (``result.voc_contacts``).
        gen, g_tot : optional
            A different generation field (nx, ny, nz) in cm⁻³ s⁻¹ and its total per area in cm⁻² s⁻¹; by default the
            device illumination. Pass ``numpy.zeros_like(sim.gen), 0.0`` for a dark solve.
        recover : bool
            True (default): with ``Numerics(continuation=True)`` and the Newton stage (the defaults), a solve that failed
            is solved again from a state that converges (:mod:`picaflor.continuation`: other starts and the generation
            ramp at open circuit, the ramp and voltage continuation in contact mode). False: one solve only (used by the
            sweeps, which continue from their own neighbours first).

        Returns
        -------
        picaflor.solver2d.Result2D or picaflor.solver3d.Result3D
            Terminal current ``j_terminal`` (A/cm², positive = generated current out of the cell), carrier densities,
            convergence information and the free-energy loss analysis ``fela``.
        """
        gen = self.gen if gen is None else gen
        g_tot = self.g_tot if g_tot is None else g_tot
        if open_circuit:
            if not (recover and self.numerics.continuation):
                return self._solve_once(voltage, True, gen, g_tot)
            return _cont.solve_open_circuit(self, voltage, gen, g_tot)
        if not (recover and _cont.active(self)):
            return self._solve_once(voltage, False, gen, g_tot)
        return _cont.solve_contact(self, voltage, gen, g_tot)

    def _solve_once(self, voltage, open_circuit, gen, g_tot):
        if self.max_iterations is None:
            return self.solver.solve(voltage, self._g(gen), g_tot, open_circuit, self.dev.convergence)
        return self.solver.solve(voltage, self._g(gen), g_tot, open_circuit, self.dev.convergence,
                                 max_iterations=self.max_iterations)

    def solve_many(self, points):
        """Solve several independent operating points and return the results in order. ``points`` is a list of
        argument tuples of :meth:`solve`: ``(voltage,)``, ``(voltage, open_circuit)`` or
        ``(voltage, open_circuit, gen, g_tot)``. With ``numerics.workers > 1`` the solves run in that many processes; the results are bit-identical to solving them one after the other."""
        from .parallel import solve_many
        return solve_many(self, [tuple(p) for p in points], self.numerics.workers, self.numerics.mp_context)

    def _many(self, wrap=lambda p: p):
        """solve_many for a macro whose solve callable takes the arguments ``p``: None (serial code) with one
        worker."""
        if self.numerics.workers <= 1:
            return None
        return lambda pts: self.solve_many([wrap(p) for p in pts])

    def sweep(self, voltages, gen=None, g_tot=None):
        """Contact-mode solves at ``voltages`` under one generation (``gen``, ``g_tot`` as in :meth:`solve`; None = the
        device illumination), in the order given. With the default numerics a point whose Newton stage fails is solved
        again from the converged state of the nearest point of the sweep (:mod:`picaflor.continuation`);
        with ``workers > 1`` the points are solved in parallel first. Returns the list of results."""
        from .continuation import Sweep
        return Sweep(self, gen, g_tot).batch(voltages)

    def solve_voc(self):
        """Solve at open circuit (PC3D's Voc mode), starting from PC3D's flat-band Voc estimate.
        The open-circuit voltage is ``result.voc_contacts``.  [VBA: Solver.Solve]"""
        return self.solve(self.solver.voc_estimate(self.g_tot), True)

    @property
    def illumination_power(self):
        """Incident power used for the efficiency, W/cm² (0.1 for one sun of the default spectrum)."""
        return self.dev.illumination_power(self.front_illum, self.rear_illum)

    def light_iv(self, n_increments=None):
        """Light I–V curve with Isc, Voc, Pmax, FF and efficiency.  [VBA: ScanMacros.MacroLightIV]

        A Voc-mode solve finds Voc, then the cell is solved at V = 0 and at ``n_increments`` contact voltages crowded
        towards Voc, and finally at the refined maximum-power point. Returns a :class:`picaflor.iv.LightIV`."""
        from .continuation import Sweep
        n = self.dev.iv_increments if n_increments is None else n_increments
        sw = Sweep(self)                                  # numerics Gate N12: continuation in the contact-mode solves
        if not sw.active:
            return ivmod.light_iv(lambda v, oc: self.solve(v, oc), self.g_tot, self.solver.voc_estimate(self.g_tot),
                                  n, self.dev.series_r, self.illumination_power, solve_many=self._many(),
                                  on_failure=self._on_failure)
        return ivmod.light_iv(lambda v, oc: self.solve(v, oc) if oc else sw.single(v), self.g_tot,
                              self.solver.voc_estimate(self.g_tot), n, self.dev.series_r, self.illumination_power,
                              solve_many=lambda pts: sw.batch([p[0] for p in pts]), on_failure=self._on_failure)

    def _on_failure(self, what):
        """Called by the I-V scans when a quantity could not be found; a case with bulk defects ends with a sentence."""
        if self.defects is not None:
            raise BulkDefectError(self.defects, what)

    def dark_iv(self, n_increments=None, max_voltage=None):
        """Dark I–V: contact-mode solves without light up to ``max_voltage`` (default ``dev.dark_iv_max``); the table
        holds (terminal voltage, abs(J)).  [VBA: ScanMacros.MacroDarkIV]"""
        d = self.dev
        n = d.iv_increments if n_increments is None else n_increments
        vmax = d.dark_iv_max if max_voltage is None else max_voltage
        zero = np.zeros_like(self.gen)
        from .continuation import Sweep
        sw = Sweep(self, zero, 0.0)                       # numerics Gate N12: continuation
        if not sw.active:
            res = ivmod.dark_iv(lambda v: self.solve(v, False, zero, 0.0), n, vmax, d.series_r,
                                solve_many=self._many(lambda p: (p[0], False, zero, 0.0)))
        else:
            res = ivmod.dark_iv(sw.single, n, vmax, d.series_r, solve_many=lambda pts: sw.batch([p[0] for p in pts]))
        if self.defects is not None and sum(res.written) < 5:
            raise BulkDefectError(self.defects, "dark current curve")
        return res

    def pseudo_iv(self, n_increments=None):
        """Pseudo I–V: open-circuit solves at reduced illumination, plotted as J = Jsc·(1 − suns) against Voc, i.e. the
        I–V the cell would have without series resistance.  [VBA: ScanMacros.MacroPseudoIV]"""
        n = self.dev.iv_increments if n_increments is None else n_increments
        return ivmod.pseudo_iv(lambda v, g, gt: self.solve(v, True, g, gt), self.gen, self.g_tot,
                               self.solver.voc_estimate(self.g_tot), n, self.dev.vt, self.illumination_power,
                               solve_many=self._many(lambda p: (p[0], True, p[1], p[2])))

    def suns_voc(self, n_increments=None):
        """Suns-Voc: open-circuit voltage at illumination levels suns = exp(−10·(n − i)/n), i = 1 … n (1.6e-4 to 1 sun
        for n = 8); the table holds (Voc, Jsc·suns).
        [VBA: ScanMacros.MacroSunsVoc]"""
        n = self.dev.iv_increments if n_increments is None else n_increments
        return ivmod.suns_voc(lambda v, g, gt: self.solve(v, True, g, gt), self.gen, self.g_tot,
                              self.solver.voc_estimate(self.g_tot), n, self.dev.vt,
                              solve_many=self._many(lambda p: (p[0], True, p[1], p[2])))

    def iv(self, iv_type=None, n_increments=None):
        """[VBA: ScanMacros.MacroIV] the I–V of the given type and its circuit model (UpdateCircuitModel).
        Returns (scan, CircuitModel)."""
        t = self.dev.iv_type if iv_type is None else iv_type
        scan = {"Light IV": self.light_iv, "Dark IV": self.dark_iv, "Pseudo IV": self.pseudo_iv,
                "SunsVoc": self.suns_voc}[t](n_increments=n_increments)
        return scan, circuit_model(t, scan.fit_rows, self.dev.vt)

    def _eqe_textz(self):
        """The optics a quantum efficiency scans: None for PC3D's own optics, the spectral Text-Z optics of the device
        when it has them. A generation without a wavelength to scan ends with a sentence (EQEUnavailableError)."""
        ug = self.dev.user_generation
        if ug is None:
            return None
        tz = ug.optics
        if tz is None:
            raise EQEUnavailableError(EQE_PROFILE)
        if not tz.spectral:
            raise EQEUnavailableError(EQE_TEXTZ_NOT_SPECTRAL)
        if self.dev.eqe_side == "Rear":
            raise EQEUnavailableError(EQE_TEXTZ_REAR)
        return tz

    def _textz_nodes(self, tz, lam, alpha, flux):
        """(absorbed photon flux per area, generation on the solver nodes) of one wavelength of the Text-Z optics."""
        d = self.dev
        return tz.monochromatic(d, lam, alpha, flux).nodes(d.width, d.height, self.hx + 1, self.hy + 1, self.hz + 1)

    def _filter_at(self, lam):
        """The optical filter (a fraction) at an EQE wavelength: PC3D's parabola through the spectrum table's filter
        column, or the device's ``filter_function`` at that wavelength when it has one (a filter that changes steeply
        between the table's wavelengths: a parabola through three of its points overshoots, also below zero)."""
        f = self.dev.filter_function
        if f is None:
            sp = self.dev.spectrum
            return 0.01 * interpolate_columns(lam, sp[:, 0], sp[:, 3])
        return float(f(lam))

    def eqe_fast(self):
        """[VBA: ScanMacros.MacroFastEQE] collection efficiency from a dark solve at 20·Vt, convolved with the
        monochromatic generation (no light bias, no non-linear effects). With spectral Text-Z optics the monochromatic
        generation is the Text-Z generation of each wavelength; a device with a generation profile or Text-Z optics
        that are not spectral ends with a sentence (EQEUnavailableError)."""
        from dataclasses import replace
        from .device import illumination_uniformity
        from .units import Q as q
        d = self.dev
        tz = self._eqe_textz()
        il = d.illumination
        front_side, rear_side = d.eqe_side == "Front", d.eqe_side == "Rear"
        warning = ""
        if (front_side and il.front.shape != "Uniform") or (rear_side and il.rear.shape != "Uniform"):
            warning = "Non-uniform illumination"
        elif front_side and il.optical_filter == "Enable":
            warning = "Filtered illumination"
        small = 0.000001
        zero = np.zeros_like(self.gen)
        dark = self.solve(20 * d.vt, False, zero, 0.0)
        e = d.eq
        gam = dark.gamma if self.b3d else np.repeat(dark.gamma[:, None, :], self.hy + 1, axis=1)
        ce = (e.p0 + gam) * (e.n0 + gam) - e.ni ** 2
        mx = 0.0
        for v in ce.ravel():          # maxCollEff starts at 0
            if v > mx:
                mx = v
        if mx > 0:
            ce = ce / mx
        mono = replace(il, spectrum_select="Mono")
        nx, ny = self.hx + 1, self.hy + 1
        fi = illumination_uniformity(mono, "front", d.width, d.length, nx, ny)
        ri = illumination_uniformity(mono, "rear", d.width, d.length, nx, ny)
        avg_f, avg_r = surface_average(fi), surface_average(ri)
        if tz is not None:                        # Text-Z lights the cell uniformly, whatever the shape of the illumination
            avg_f = avg_r = 1.0
        nxyz = ce.shape
        w = (np.where(np.isin(np.arange(nxyz[0]), [0, nxyz[0] - 1]), 0.5, 1.0)[:, None, None]
             * np.where(np.isin(np.arange(nxyz[1]), [0, nxyz[1] - 1]), 0.5, 1.0)[None, :, None]
             * np.where(np.isin(np.arange(nxyz[2]), [0, nxyz[2] - 1]), 0.5, 1.0)[None, None, :])
        vol = d.height / ((nxyz[0] - 1) * (nxyz[1] - 1) * (nxyz[2] - 1))
        steps = d.eqe_steps + 1
        sp = d.spectrum
        lam_out, eqe, iqe = [], [], []
        fp = rp = 0.0
        for n in range(1, steps + 1):
            lam = d.eqe_min_lambda + (d.eqe_max_lambda - d.eqe_min_lambda) * (n - 1) / (steps - 1)
            alpha = interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)
            filt = self._filter_at(lam)
            if front_side:
                fp = small
            if rear_side:
                rp = small
            flux = fp * avg_f * lam / (q * HC) + rp * avg_r * lam / (q * HC)
            if tz is None:
                photo, gen = self.optics.calculate(lam, alpha, fp, rp, fi, ri)
            else:
                photo, gen = self._textz_nodes(tz, lam, alpha, flux)
            cur = float((q * gen * ce * w).sum()) * vol
            lam_out.append(lam)
            eqe.append(100 * filt * cur / (q * flux) if flux > 0 else 0.0)
            iqe.append(100 * cur / (q * photo) if photo > 0 else 0.0)
        n_max = int(np.argmax(sp[:, 0]))
        total = 0.0
        for k in range(n_max + 1):
            lam = sp[k, 0]
            if front_side:
                fp = sp[k, 1] / 10000
            if rear_side:
                rp = sp[k, 1] / 10000
            flux = fp * avg_f * lam / (q * HC) + rp * avg_r * lam / (q * HC)
            total += q * flux * interpolate_columns(lam, lam_out, eqe, zero=True) / 100
        return EQEResult(lam=lam_out, eqe=eqe, iqe=iqe, bias_jsc=0.0, total_current=total, warning=warning)

    def eqe_accurate(self):
        """[VBA: ScanMacros.MacroSlowEQE] With spectral Text-Z optics the bias light and the monochromatic generation
        are the Text-Z generation (of the bias suns, and of each wavelength); a device with a generation profile or
        Text-Z optics that are not spectral ends with a sentence (EQEUnavailableError)."""
        d = self.dev
        tz = self._eqe_textz()
        il = d.illumination
        front_side, rear_side = d.eqe_side == "Front", d.eqe_side == "Rear"
        warning = ""
        if (front_side and il.front.shape != "Uniform") or (rear_side and il.rear.shape != "Uniform"):
            warning = "Non-uniform illumination"
        small = 0.001
        if d.eqe_bias > 0:
            fs, rs = (d.eqe_bias, 0.0) if front_side else (0.0, d.eqe_bias)
            if tz is None:
                bias_g, bias_v = self.optics.solve(front_suns=fs, rear_suns=rs, b_spectrum=True, b_mono=False)
            else:
                bias_g, bias_v = tz.generation(d, suns=fs).nodes(d.width, d.height, self.hx + 1, self.hy + 1, self.hz + 1)
            bias_jsc = self.solve(0.0, False, bias_v, bias_g).j_terminal
        else:
            bias_g, bias_v, bias_jsc = 0.0, None, 0.0
        avg_f, avg_r = surface_average(self.front_illum), surface_average(self.rear_illum)
        if tz is not None:                        # Text-Z lights the cell uniformly, whatever the shape of the illumination
            avg_f = avg_r = 1.0
        steps = d.eqe_steps + 1
        lam_out, eqe, iqe = [], [], []
        last_j = bias_jsc
        sp = d.spectrum
        points = []                        # the optics first, then the solves (independent: numerics Gate N3)
        for n in range(1, steps + 1):
            lam = d.eqe_min_lambda + (d.eqe_max_lambda - d.eqe_min_lambda) * (n - 1) / (steps - 1)
            alpha = interpolate_columns(lam, sp[:, 0], sp[:, 2], log=True)
            filt = self._filter_at(lam)
            fp = small if front_side else 0.0
            rp = small if rear_side else 0.0
            flux = fp * avg_f * lam / (Q * HC) + rp * avg_r * lam / (Q * HC)
            if tz is None:
                photo, gen = self.optics.calculate(lam, alpha, fp, rp, self.front_illum, self.rear_illum)
            else:
                photo, gen = self._textz_nodes(tz, lam, alpha, flux)
            if photo > 0:
                if bias_g > 0:
                    mono = 0.01 * bias_g
                    gen = gen * (mono / photo)
                    flux = flux * mono / photo
                    photo = mono
                    gen = gen + bias_v
            points.append((lam, filt, flux, photo, gen))
        todo = [(0.0, False, gen, photo + bias_g) for lam, filt, flux, photo, gen in points if photo > 0]
        res = iter(self.solve_many(todo) if self.numerics.workers > 1 else [self.solve(*p) for p in todo])
        for lam, filt, flux, photo, gen in points:
            if photo > 0:
                last_j = next(res).j_terminal
            cur = last_j - bias_jsc
            lam_out.append(lam)
            eqe.append(100 * filt * cur / (Q * flux) if flux > 0 else 0.0)
            iqe.append(100 * cur / (Q * photo) if photo > 0 else 0.0)
        # spectrum-weighted total current
        n_max = int(np.argmax(sp[:, 0]))
        total = 0.0
        for k in range(n_max + 1):
            lam = sp[k, 0]
            fp = sp[k, 1] / 10000 if front_side else 0.0
            rp = sp[k, 1] / 10000 if rear_side else 0.0
            flux = fp * avg_f * lam / (Q * HC) + rp * avg_r * lam / (Q * HC)
            total += Q * flux * interpolate_columns(lam, lam_out, eqe, zero=True) / 100
        return EQEResult(lam=lam_out, eqe=eqe, iqe=iqe, bias_jsc=bias_jsc, total_current=total, warning=warning)


def _contact_rho(d):
    """(front, rear) contact resistivity in Ω cm² (one value per face; None without contacts)."""
    out = []
    for spec, lay in ((d.front, d.front_layout), (d.rear, d.rear_layout)):
        if lay is not None:
            vals = {float(p.contact) for p in [lay.background] + [f.props for f in lay.features] if p.contact > 0}
        else:
            tab = np.asarray(spec.contact, float)
            tab = tab if d.requires_3d() else tab[:1]
            vals = {float(v) for v in tab.ravel() if v > 0}
        if len(vals) > 1:
            raise ValueError("MIS / vertical-resistance contact laws need one contact resistivity per face")
        out.append(vals.pop() * 1e-3 if vals else None)       # mΩ cm² -> Ω cm²
    return tuple(out)

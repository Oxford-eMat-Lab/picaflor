"""Two-terminal tandem: the perovskite stack (:class:`picaflor.pvk.PVKStack`, one-dimensional, mobile ions) on a silicon cell.

The two cells are in series. They carry the same current density J (A/cm2, positive for photocurrent) and the tandem's
voltage is

    V = V_top + V_bottom - V_ic(J),        V_ic(J) = J R + n V_t ln(1 + J / J_0),

with V_ic the drop over the interconnect (:class:`Interconnect`): a resistor R (Ohm cm2), a diode that conducts in the
direction of the photocurrent (saturation current J_0, ideality n; a large J_0 is a diode with a low turn-on voltage;
a diode limits the current against the photocurrent, the dark forward current of the tandem, to J_0), both, or nothing.
The top cell is the stack solver with everything it has (ions at rest or moving, scans, hysteresis). The bottom cell
enters as its current-voltage curve under the light the top cell lets through (:class:`BottomCurve`): a table from
any picaflor solve (a two- or three-dimensional :class:`picaflor.simulate.Simulation`, :class:`SiliconBottom`), or from any
function V -> J (the one-dimensional classes, a full cell, a measurement). In time the bottom cell follows its steady
curve at its voltage; the charge of the wafer's excess carriers can be added (``stored_charge`` of
:meth:`BottomCurve.from_device`), and a shunt and a reverse breakdown can be given for a bottom cell that limits the
current. With luminescent coupling ``coupling`` = eta (default 0), the bottom cell collects the fraction
eta of the top cell's radiative recombination current J_rad = q int B (n p - n_i^2) dx, by superposition:
J = J_bottom(V_bottom) + eta J_rad. ``coupling`` may also be a profile of that share over the perovskite's depth,
computed from the optics (:meth:`TandemOptics.coupling_profile`).

For a trial V_top the rest of the circuit carries J_ext = J_bottom(V_b) + eta J_rad, V_b the root of
V_b - V_ic(J_bottom(V_b) + eta J_rad) = V - V_top (increasing in V_b). A stabilised point is the root in V_top of
J_top,rest(V_top) - J_ext; in time the stack's march takes J_ext as its load (``PVKStack.transient(load=...)``).

Optics: :func:`tandem_optics` runs the transfer matrices of the top cell's layers on the wavelength bins of the bottom
device's spectrum table with silicon as the exit medium, and gives the generation of the perovskite and the
transmittance into the silicon, which :class:`SiliconBottom` puts into the filter column of the bottom device's
spectrum. Coherent layers, planar or conformal on upright pyramids (``texture="pyramids"``); no light returns from
the silicon into the top cell. The silicon traces the light that returns to its front with its own optics; its front
internal reflectances can be computed from the stack (:meth:`TandemOptics.front_internal`).

    from picaflor.pvk.tandem import PVKTandem, SiliconBottom, Interconnect, tandem_optics

Equations: :doc:`/perovskite/modelling/tandem`."""
import dataclasses
import warnings
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq, minimize_scalar

from .device import Q_E
from .optics import H_PLANCK, C_LIGHT, OpticalLayer, tmm_generation
from .simulate import iv_figures
from .stack import PVKStack, StackState

__all__ = ["Interconnect", "BottomCurve", "SiliconBottom", "PVKTandem", "TandemPoint", "TandemCurve", "TandemScan",
           "TandemOptics", "tandem_optics", "filtered", "stored_charge_of", "PYRAMID_ANGLES", "FrontInternal",
           "CouplingProfile", "GradedInterface", "bruggeman"]


# ---------------------------------------------------------------------------------------------- the interconnect
@dataclass
class Interconnect:
    """The series element between the cells. ``resistance`` (Ohm cm2); ``j0`` (A/cm2): the saturation current of a
    diode that conducts in the direction of the photocurrent, None for no diode; ``ideality`` of that diode."""
    resistance: float = 0.0
    j0: Optional[float] = None
    ideality: float = 1.0

    def __post_init__(self):
        if self.resistance < 0 or (self.j0 is not None and self.j0 <= 0) or self.ideality <= 0:
            raise ValueError("Interconnect: resistance >= 0, j0 > 0 (or None) and ideality > 0")

    def drop(self, J, vt):
        """V_ic(J) = J R + n V_t ln(1 + J / J_0) (V); below -J_0 the diode blocks (a very large negative drop)."""
        v = J * self.resistance
        if self.j0 is not None:
            v = v + self.ideality * vt * np.log(np.maximum(1.0 + J / self.j0, 1e-300))
        return v


# ---------------------------------------------------------------------------------------------- the bottom cell
def filtered(device, transmission, front_transmission=None):
    """The bottom device under a top cell: the filter column of its spectrum table multiplied by ``transmission``
    (a function of the wavelength in nm, or a table ((nm, fraction), ...) taken linear in the wavelength and 0
    outside it), for front light (PC3D's optical-filter path). The device's own front optics still apply: its surface
    transmission and its spectral transmission table. ``front_transmission`` (%), if given, replaces the front column
    of that spectral table at every wavelength (100 when ``transmission`` already is the transmittance into the
    silicon). The device's ``filter_function`` is set, so that its quantum efficiency (``Simulation.eqe_fast``,
    ``eqe_accurate``) takes the transmittance at each wavelength itself, not from the table's wavelengths."""
    sp = np.array(device.spectrum, dtype=float)
    lit = sp[:, 0] > 0
    base = np.array(device.spectrum, dtype=float)
    sp[lit, 3] = sp[lit, 3] * _transmittance(transmission, sp[lit, 0])
    out = dataclasses.replace(device, spectrum=sp, filter_function=_Filter(base, device.filter_function, transmission))
    if front_transmission is not None:
        st = np.array(device.spectral, dtype=float)
        st[:, 1] = float(front_transmission)
        out = dataclasses.replace(out, spectral=st)
    return out


class _Filter:
    """The filter of a device under a top cell at any wavelength, for the quantum efficiency
    (``PC3DDevice.filter_function``): the device's own filter there (its function, or PC3D's parabola through the
    column of its table) times the top cell's transmittance at that wavelength."""

    def __init__(self, table, own, transmission):
        self.table, self.own, self.transmission = table, own, transmission

    def __call__(self, lam):
        from ..data import interpolate_columns
        if self.own is not None:
            f = float(self.own(lam))
        else:
            f = 0.01 * interpolate_columns(float(lam), self.table[:, 0], self.table[:, 3])
        return f * float(_transmittance(self.transmission, np.array([float(lam)]))[0])


def _transmittance(transmission, lam):
    lam = np.asarray(lam, float)
    if transmission is None:
        return np.ones_like(lam)
    if callable(transmission):
        t = np.asarray(transmission(lam), float) * np.ones_like(lam)
    else:
        tab = np.asarray(transmission, float)
        if tab.ndim != 2 or tab.shape[1] != 2 or np.any(np.diff(tab[:, 0]) <= 0):
            raise ValueError("a transmittance table is ((wavelength nm, fraction), ...) with increasing wavelengths")
        t = np.where((lam >= tab[0, 0]) & (lam <= tab[-1, 0]), np.interp(lam, tab[:, 0], tab[:, 1]), 0.0)
    if np.any(t < -1e-12) or np.any(t > 1.0 + 1e-12):
        raise ValueError("a transmittance lies outside 0 to 1")
    return np.clip(t, 0.0, 1.0)


class BottomCurve:
    """The bottom cell's current-voltage curve J(V) (terminal voltage V, A/cm2, falling with V), from a table.
    Between the table's points J(V) is the monotone cubic through them (PCHIP); below the first voltage it continues
    as the straight line through the first two points (a cell with no breakdown: nearly flat); above the last it
    continues the recombination current J(V_first) - J(V) exponentially through the last two points (as a straight
    line where that form does not exist). ``illumination_power`` (W/cm2): the incident power, for the efficiency.
    ``charge``: the stored charge at each voltage (C/cm2), for marches in time. ``shunt`` (Ohm cm2): an added shunt,
    J - V / shunt at every voltage. ``breakdown`` (V, positive) with ``breakdown_exponent`` m: the reverse current
    multiplied by Miller's factor 1 / (1 - (abs(V) / breakdown)^m) at V < 0."""

    def __init__(self, V, J, illumination_power=None, results=None, charge=None, shunt=None, breakdown=None,
                 breakdown_exponent=None):
        V, J = np.asarray(V, float), np.asarray(J, float)
        o = np.argsort(V)
        V, J = V[o], J[o]
        if shunt is not None and shunt <= 0:
            raise ValueError("BottomCurve: shunt (Ohm cm2) must be positive")
        if (breakdown is None) != (breakdown_exponent is None) or (breakdown is not None and (breakdown <= 0 or breakdown_exponent <= 0)):
            raise ValueError("BottomCurve: breakdown (V, positive) and breakdown_exponent (positive) are given together")
        self.shunt, self.breakdown, self.breakdown_exponent = shunt, breakdown, breakdown_exponent
        self.charge = None
        self._q = None
        if charge is not None:
            self.charge = np.asarray(charge, float)[o]
            if len(self.charge) != len(V):
                raise ValueError("BottomCurve: charge has one value per voltage")
            self._q = PchipInterpolator(V, self.charge)
        if len(V) < 3 or np.any(np.diff(V) <= 0):
            raise ValueError("BottomCurve: at least three points at different voltages")
        up = np.diff(J)
        if np.any(up > 0):
            if np.max(up) > 1e-9 * np.max(np.abs(J)):
                raise ValueError("BottomCurve: J must not rise with V")
            J = np.minimum.accumulate(J)                         # round-off of the solver on a flat part
        self.V, self.J = V, J
        self.illumination_power = illumination_power
        self.results = results
        self._p = PchipInterpolator(V, J)
        self._s0 = (J[1] - J[0]) / (V[1] - V[0])
        r1, r0 = J[0] - J[-1], J[0] - J[-2]
        self._exp = (V[-1] - V[-2]) / np.log(r1 / r0) if (r0 > 0 and r1 > r0) else None
        self._s1 = (J[-1] - J[-2]) / (V[-1] - V[-2])

    def j(self, v):
        """J at the voltage v: the table's curve, less v / shunt, times Miller's factor at v < 0."""
        j = self._table(v)
        if self.shunt is not None:
            j = j - v / self.shunt
        if self.breakdown is not None and v < 0:
            j = j / (1.0 - min(-v / self.breakdown, 1.0 - 1e-12) ** self.breakdown_exponent)
        return j

    def q(self, v):
        """The stored charge at the voltage v (C/cm2; 0 without a charge table; straight lines outside it)."""
        if self._q is None:
            return 0.0
        V, Q = self.V, self.charge
        if v <= V[0]:
            return float(Q[0] + (Q[1] - Q[0]) / (V[1] - V[0]) * (v - V[0]))
        if v >= V[-1]:
            return float(Q[-1] + (Q[-1] - Q[-2]) / (V[-1] - V[-2]) * (v - V[-1]))
        return float(self._q(v))

    def _table(self, v):
        V, J = self.V, self.J
        if v <= V[0]:
            return float(J[0] + self._s0 * (v - V[0]))
        if v >= V[-1]:
            if self._exp is not None:
                return float(J[0] - (J[0] - J[-1]) * np.exp(min((v - V[-1]) / self._exp, 700.0)))
            return float(J[-1] + self._s1 * (v - V[-1]))
        return float(self._p(v))

    def v(self, j):
        """The voltage at the current j (the root of J(V) = j); ValueError where the curve does not reach j."""
        f = lambda u: self.j(u) - j                                                                   # noqa: E731
        lo, hi = self.V[0], self.V[-1]
        step = 0.1
        while f(lo) < 0:
            lo -= step
            step *= 2
            if step > 1e3:
                raise ValueError(f"BottomCurve: the curve does not reach {j:g} A/cm2 (the bottom cell limits the current)")
        step = 0.05
        while f(hi) > 0:
            hi += step
            step *= 2
        return float(brentq(f, lo, hi, xtol=1e-14, rtol=4 * np.finfo(float).eps, maxiter=500))

    @property
    def jsc(self):
        return self.j(0.0)

    @classmethod
    def from_function(cls, current, voltages, illumination_power=None):
        """From any function V -> J (A/cm2) of the terminal voltage, at the given voltages."""
        v = np.asarray(voltages, float)
        return cls(v, [float(current(float(x))) for x in v], illumination_power=illumination_power)

    @classmethod
    def from_device(cls, device, transmission=None, illumination=1.0, voltages=None, step=0.01, margin=0.06,
                    front_transmission=None, stored_charge=False, shunt=None, breakdown=None, breakdown_exponent=None,
                    front_internal=None, reverse=None, reverse_step=0.05, **simulation):
        """From a picaflor device (a :class:`picaflor.device.PC3DDevice` or the path of a PC3D device file; two- or
        three-dimensional as the device asks) under ``transmission`` (see :func:`filtered`), its front light scaled by
        ``illumination``. Contact-mode solves at ``voltages`` (default: 0 V to its open-circuit voltage +
        ``margin`` in steps of ``step``); the terminal voltage is V - J R_s with the device's series resistance.
        ``stored_charge``: also the wafer's stored charge at each voltage, q H <Gamma> (H the wafer's height, <Gamma>
        the mean excess carrier density of the solve; the skins' charge is not in it), for marches in time.
        ``shunt``, ``breakdown``, ``breakdown_exponent``: as for the class. ``front_internal``: a
        :class:`FrontInternal` (:meth:`TandemOptics.front_internal`), whose scalars replace the device's front internal
        reflectances in every front region that has a transmission (default None: the device's own).
        ``reverse``: a negative voltage; the table then starts there (in steps of ``reverse_step`` up to 0 V), solved by
        the silicon engine below 0 V, so that the cell's own shunts and saturation currents give its reverse branch
        (default None: the table starts at 0 V and continues below it as a straight line). ``simulation``: keyword
        arguments of :class:`picaflor.simulate.Simulation`."""
        from ..simulate import Simulation
        from ..device import load_pc3d_file
        if reverse is not None and not (reverse < 0.0 and reverse_step > 0.0):
            raise ValueError("BottomCurve.from_device: reverse is a negative voltage and reverse_step is positive")
        dev = load_pc3d_file(device) if isinstance(device, str) else device
        dev = filtered(dev, transmission, front_transmission)
        if front_internal is not None:
            dev = front_internal.apply(dev)
        if illumination != 1.0:
            il = dataclasses.replace(dev.illumination, front_suns=dev.illumination.front_suns * float(illumination))
            dev = dataclasses.replace(dev, illumination=il)
        sim = Simulation(dev, **simulation)
        if voltages is None:
            voc = sim.solve_voc().voc_contacts
            voltages = np.arange(0.0, voc + margin + 0.5 * step, step)
            if reverse is not None:
                nrev = int(np.ceil(-float(reverse) / reverse_step - 1e-9))
                voltages = np.concatenate([np.linspace(float(reverse), 0.0, nrev + 1)[:-1], voltages])
        res = sim.sweep([float(x) for x in voltages])
        rs = sim.dev.series_r
        j = np.array([r.j_terminal for r in res])
        q = [stored_charge_of(sim.dev, r) for r in res] if stored_charge else None
        return cls(np.asarray(voltages, float) - j * rs, j, illumination_power=sim.illumination_power, results=res,
                   charge=q, shunt=shunt, breakdown=breakdown, breakdown_exponent=breakdown_exponent)


def stored_charge_of(device, result):
    """q H <Gamma> of a picaflor solve (C/cm2): the excess carriers held by the wafer, the mean taken with trapezoid
    weights over the solution's nodes."""
    g = np.asarray(result.gamma, float)
    while g.ndim:
        w = np.ones(g.shape[0])
        w[[0, -1]] = 0.5
        g = np.tensordot(w / (g.shape[0] - 1), g, axes=([0], [0]))
    return Q_E * float(device.height) * float(g)


class SiliconBottom:
    """A picaflor device as the bottom cell at any illumination: ``curve(illumination)`` builds and keeps the
    :class:`BottomCurve` of each illumination asked for (arguments as :meth:`BottomCurve.from_device`)."""

    def __init__(self, device, transmission=None, **options):
        self.device, self.transmission, self.options = device, transmission, options
        self._curves = {}

    def curve(self, illumination=1.0):
        key = float(illumination)
        if key not in self._curves:
            self._curves[key] = BottomCurve.from_device(self.device, self.transmission, illumination=key, **self.options)
        return self._curves[key]


# ---------------------------------------------------------------------------------------------- results
@dataclass
class TandemPoint:
    """One operating point. Voltages in V, currents in A/cm2."""
    V: float
    J: float
    V_top: float
    V_bottom: float
    V_interconnect: float
    J_coupling: float                      # eta J_rad, the luminescent current collected by the bottom cell
    state: StackState = field(repr=False, default=None)        # the top cell's state


@dataclass
class TandemCurve:
    """A stabilised curve (the ions at rest at every point)."""
    V: np.ndarray
    J: np.ndarray
    V_top: np.ndarray
    V_bottom: np.ndarray
    V_interconnect: np.ndarray
    J_coupling: np.ndarray
    points: list = field(repr=False, default_factory=list)


@dataclass
class TandemScan:
    """A march in time of the tandem's voltage. The first row is the start (t = 0)."""
    t: np.ndarray
    V: np.ndarray
    J: np.ndarray
    V_top: np.ndarray
    V_bottom: np.ndarray
    V_interconnect: np.ndarray
    J_coupling: np.ndarray
    J_storage: np.ndarray = field(repr=False, default=None)   # dQ/dt of the bottom cell's stored charge (A/cm2)
    last: StackState = field(repr=False, default=None)         # the top cell's last state (the start of a next scan)
    jumps: np.ndarray = field(repr=False, default=None)        # the jumps the march took (s)
    steps: int = 0
    rejected: int = 0
    solves: int = 0
    rate: float = np.nan


# ---------------------------------------------------------------------------------------------- the tandem
class PVKTandem:
    """The series connection of ``top`` (a :class:`picaflor.pvk.PVKStack`) and ``bottom`` (a :class:`BottomCurve`, valid
    at ``illumination``, or an object with ``curve(illumination)`` such as :class:`SiliconBottom`) through
    ``interconnect`` (default none: the cells joined directly). ``illumination`` scales the light of both cells.
    ``coupling``: the fraction of the top cell's radiative recombination current that the bottom cell collects, or a
    profile of that share at each depth of the perovskite (a function of z from its ETL interface, such as
    :meth:`TandemOptics.coupling_profile`): then J_coupling = a q int w(z) B (n p - n_i^2 gamma_n gamma_p) dz.
    ``area_factor``: the top cell's junction area per cell area (1 for a planar top cell; the square root of 3 on
    upright pyramids): the stack is solved per junction area, with the generation it is given, and its current is
    multiplied by this factor (:func:`tandem_optics` with ``texture`` gives the generation per junction area when it
    is told the factor)."""

    def __init__(self, top: PVKStack, bottom: Any, interconnect: Optional[Interconnect] = None, illumination=1.0,
                 coupling=0.0, area_factor=1.0):
        if not isinstance(top, PVKStack):
            raise TypeError("PVKTandem: the top cell is a picaflor.pvk.PVKStack")
        self._coupling_in = coupling
        self._weight = None
        if callable(coupling):                  # a profile of the share at each depth (CouplingProfile)
            w = np.asarray(coupling(top.carriers.z), float) * np.ones(len(top.carriers.z))
            if np.any(w < 0.0) or np.any(w > 1.0):
                raise ValueError("PVKTandem: the coupling profile lies between 0 and 1")
            if np.all(w == w[0]):
                coupling = float(w[0])
            else:
                self._weight = w
                coupling = float(np.sum(top.carriers.vol * w) / np.sum(top.carriers.vol))
        if not (0.0 <= coupling <= 1.0):
            raise ValueError("PVKTandem: coupling lies between 0 and 1")
        if area_factor < 1.0:
            raise ValueError("PVKTandem: area_factor is 1 or more")
        self.area_factor = float(area_factor)
        self.top, self.bottom = top, bottom
        self.interconnect = Interconnect() if interconnect is None else interconnect
        self.illumination = float(illumination)
        self.coupling = float(coupling)
        self.vt = top.vt
        self.curve = bottom.curve(self.illumination) if hasattr(bottom, "curve") else bottom
        if not (hasattr(self.curve, "j") and hasattr(self.curve, "q")):
            raise TypeError("PVKTandem: the bottom cell is a BottomCurve or has curve(illumination)")
        col = top.carriers
        self.qG = Q_E * float(np.sum(col.vol * col.G)) * self.illumination * self.area_factor
        self._levels = None                     # (suns, curves) while a march has a light that changes in time
        self._g = None

    # ---- the pieces
    def radiative_current(self, n, p):
        """J_rad = q int B (n p - n_i^2 gamma_n gamma_p) dx of the perovskite per cell area (A/cm2)."""
        return self.area_factor * self.top.radiative_current(n, p)

    def _lc(self, n, p):
        if self._weight is not None:
            return self.area_factor * self.top.radiative_current(n, p, weight=self._weight)
        return self.coupling * self.radiative_current(n, p) if self.coupling > 0 else 0.0

    def circuit(self, U, j_coupling=0.0):
        """What the bottom cell and the interconnect carry when the voltage U = V - V_top is left for them:
        (J, V_bottom), V_bottom the root of V_b - V_ic(J_bottom(V_b) + j_coupling) = U."""
        return self._circuit(U, j_coupling, None)

    def _jb(self, vb):
        """The bottom cell's steady current at its voltage: the curve, or between the curves of two light levels."""
        if self._levels is None:
            return self.curve.j(vb)
        return self._between(lambda c: c.j(vb))

    def _qb(self, vb):
        if self._levels is None:
            return self.curve.q(vb)
        return self._between(lambda c: c.q(vb))

    def _between(self, f):
        lv, cs = self._levels
        g = self._g
        k = int(np.searchsorted(lv, g))
        if k < len(lv) and lv[k] == g:
            return f(cs[k])
        if k == 0 or k == len(lv):
            raise ValueError(f"PVKTandem: the illumination {g:g} lies outside the levels {lv[0]:g} to {lv[-1]:g}")
        w = (g - lv[k - 1]) / (lv[k] - lv[k - 1])
        return (1.0 - w) * f(cs[k - 1]) + w * f(cs[k])

    def _circuit(self, U, j_coupling, dqdt):
        """As :meth:`circuit`; ``dqdt``: a function of V_bottom giving the rate of its stored charge (None: steady)."""
        ic, vt, jb = self.interconnect, self.vt, self._jb
        if dqdt is None:
            jx = lambda vb: jb(vb) + j_coupling                                                       # noqa: E731
        else:
            jx = lambda vb: jb(vb) + j_coupling - dqdt(vb)                                            # noqa: E731
        f = lambda vb: vb - ic.drop(jx(vb), vt) - U                                                   # noqa: E731
        lo = hi = U
        flo = fhi = f(U)
        if flo != 0.0:
            step = 0.02
            if flo > 0:
                while flo > 0:
                    lo -= step
                    flo = f(lo)
                    step *= 2
            else:
                while fhi < 0:
                    hi += step
                    fhi = f(hi)
                    step *= 2
            vb = brentq(f, lo, hi, xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=500)
        else:
            vb = U
        return jx(vb), float(vb)

    def _make(self, V, st):
        jl = self._lc(st.n, st.p)
        J = self.area_factor * float(st.J)
        vic = float(self.interconnect.drop(J, self.vt))
        return TandemPoint(V=float(V), J=J, V_top=float(st.V), V_bottom=float(V) - float(st.V) + vic, V_interconnect=vic,
                           J_coupling=jl, state=st)

    # ---- stabilised points
    def point(self, V, start=None):
        """The stabilised point at the tandem voltage V (the ions at rest): the root in V_top of
        J_top,rest(V_top) - J_ext(V - V_top). ``start``: a :class:`TandemPoint` or a top-cell state to continue from."""
        top, g = self.top, self.illumination
        box = {"st": start.state if isinstance(start, TandemPoint) else start}

        val = {}

        def F(v):
            v = float(v)
            if v not in val:                         # one value for a voltage (a second solve can differ in round-off)
                st = top.rest(v, illumination=g, start=box["st"])
                box["st"] = st
                box[v] = st
                val[v] = self.area_factor * st.J - self.circuit(V - v, self._lc(st.n, st.p))[0]
            return val[v]
        v0 = box["st"].V if box["st"] is not None else min(max(V - self.curve.V[-1] + 0.1, 0.0), V)
        f0 = F(v0)
        if abs(f0) <= 1e-13 * self.qG:
            return self._make(V, box[float(v0)])
        lo = hi = v0
        flo = fhi = f0
        step = 0.02
        if f0 > 0:                                   # the top cell gives more than the circuit takes: V_top rises
            while fhi > 0:
                lo, flo = hi, fhi
                hi = hi + step
                fhi = F(hi)
                step = min(step * 2, 0.2)
        else:
            while flo < 0:
                hi, fhi = lo, flo
                lo = lo - step
                flo = F(lo)
                step = min(step * 2, 0.2)
        box["st"] = box[float(lo)]
        v = brentq(F, lo, hi, xtol=1e-14, rtol=4 * np.finfo(float).eps, maxiter=200)
        st = box.get(float(v))
        if st is None:
            st = top.rest(float(v), illumination=g, start=box["st"])
        return self._make(V, st)

    def at_current(self, J, start=None):
        """The stabilised point at the current J, without the coupled solve: V_top from the top cell's own curve,
        V_bottom from the bottom curve at J - eta J_rad, V = V_top + V_bottom - V_ic(J)."""
        top, g = self.top, self.illumination
        box = {"st": start.state if isinstance(start, TandemPoint) else start}

        val = {}

        def F(v):
            v = float(v)
            if v not in val:
                st = top.rest(v, illumination=g, start=box["st"])
                box["st"] = st
                box[v] = st
                val[v] = self.area_factor * st.J - J
            return val[v]
        v0 = box["st"].V if box["st"] is not None else 0.0
        lo = hi = v0
        flo = fhi = F(v0)
        step = 0.05
        while fhi > 0:
            lo, flo = hi, fhi
            hi += step
            fhi = F(hi)
        while flo < 0:
            hi, fhi = lo, flo
            lo -= step
            flo = F(lo)
        v = brentq(F, lo, hi, xtol=1e-14, rtol=4 * np.finfo(float).eps, maxiter=200) if flo * fhi < 0 else (lo if flo == 0 else hi)
        st = box.get(float(v)) or top.rest(float(v), illumination=g, start=box["st"])
        jl = self._lc(st.n, st.p)
        Jc = self.area_factor * float(st.J)
        vb = self.curve.v(Jc - jl)
        vic = float(self.interconnect.drop(Jc, self.vt))
        return TandemPoint(V=float(v) + vb - vic, J=Jc, V_top=float(v), V_bottom=vb, V_interconnect=vic,
                           J_coupling=jl, state=st)

    def stabilised_iv(self, voltages):
        """The stabilised curve at the given tandem voltages (each point continued from the one before)."""
        pts, last = [], None
        for V in voltages:
            last = self.point(float(V), start=last)
            pts.append(last)
        return _curve(pts)

    def figures(self, step=0.05):
        """The stabilised figures of merit: J_sc (at V = 0), V_oc (at J = 0, the sum of the cells' own), the maximum
        power point (bounded maximisation between the neighbours of the best point of a coarse curve in steps of
        ``step``), the fill factor, the efficiency (%, when the bottom curve knows the incident power), the cells'
        own short-circuit currents under the tandem's light and which of them limits. Also the coarse curve."""
        oc = self.at_current(0.0)
        vs = np.r_[np.arange(0.0, oc.V, step), oc.V]
        cu = self.stabilised_iv(vs)
        k = int(np.argmax(cu.V * cu.J))
        lo, hi = cu.V[max(k - 1, 0)], cu.V[min(k + 1, len(vs) - 1)]
        box = {"p": cu.points[k]}

        def neg(v):
            box["p"] = self.point(float(v), start=box["p"])
            return -box["p"].V * box["p"].J
        r = minimize_scalar(neg, bounds=(lo, hi), method="bounded", options={"xatol": 1e-6})
        m = self.point(float(r.x), start=box["p"])
        sc = cu.points[0]
        jt = self.area_factor * float(self.top.rest(0.0, illumination=self.illumination).J)
        jb = self.curve.jsc
        pin = self.curve.illumination_power
        return {"Jsc": sc.J, "Voc": oc.V, "Pmax": m.V * m.J, "Vmpp": m.V, "Jmpp": m.J, "FF": m.V * m.J / (sc.J * oc.V),
                "efficiency": 100.0 * m.V * m.J / pin if pin else None, "Jsc_top": jt, "Jsc_bottom": jb,
                "limiting": "top" if jt < jb else "bottom", "mpp": m, "short_circuit": sc, "open_circuit": oc, "curve": cu}

    # ---- in time
    def transient(self, times, voltage, start=None, rtol=None, jumps=(), h_first=None, max_steps=200000,
                  illumination=None, levels=None):
        """The tandem's voltage as a function of time (``voltage``, a number or a function of t in s) with the top
        cell's ions moving: the stack's march (:meth:`picaflor.pvk.PVKStack.transient`) with the rest of the circuit as
        its load. ``times``: output times (s, increasing, > 0). ``start``: a :class:`TandemPoint`, a top-cell state
        that satisfies the circuit at voltage(0), or None for the stabilised point at voltage(0). Without
        ``carrier_storage`` on the stack no first step is shorter than 1e-6 s.

        A bottom curve with a stored charge (:class:`BottomCurve` ``charge``) carries J_bottom(V_b) - dQ/dt, dQ/dt
        by the second-order backward formula over the accepted steps (first order on the first step and after a jump,
        where the charge moves at once with the voltage).

        ``illumination``: a function of t giving the light of both cells (suns) when it changes during the march;
        the bottom cell must then give a curve for an illumination (:class:`SiliconBottom`), and ``levels`` lists
        the illuminations at which its curves are built (increasing; they must enclose the function's values): the
        bottom cell's current and charge are taken linear in the illumination between neighbouring levels at equal
        voltage. The start is then the stabilised point at illumination(0). Returns a :class:`TandemScan`."""
        times = np.asarray(times, float)
        Vf = voltage if callable(voltage) else (lambda t, v=float(voltage): v)
        V0 = float(Vf(0.0))
        gf = illumination
        fixed = self.curve
        if gf is not None:
            if not hasattr(self.bottom, "curve") or levels is None or len(levels) < 2 or np.any(np.diff(levels) <= 0):
                raise ValueError("PVKTandem.transient: a light that changes in time needs a bottom cell with "
                                 "curve(illumination) and increasing levels")
            lv = np.asarray(levels, float)
            self._levels = (lv, [self.bottom.curve(float(x)) for x in lv])
            self._g = float(gf(0.0))
        try:
            if start is None:
                if gf is not None:                              # the stabilised point at the light of t = 0
                    here = PVKTandem(self.top, _Fixed(self, float(gf(0.0))), self.interconnect, float(gf(0.0)),
                                     self._coupling_in, self.area_factor)
                    start = here.point(V0)
                else:
                    start = self.point(V0)
            st = start.state if isinstance(start, TandemPoint) else start
            if h_first is None:
                h_first = times[-1] * 1e-9
                if not self.top.carrier_storage:
                    h_first = max(h_first, min(1e-6, 0.1 * times[0]))
            keep = self.coupling > 0
            load = _Load(self, Vf, gf)
            p0 = self._make(V0, st)
            load.begin(p0.V_bottom)
            tr = self.top.transient(times, st.V, illumination=self.illumination if gf is None else gf, start=st,
                                    load=load, rtol=rtol, jumps=jumps, h_first=h_first, max_steps=max_steps, keep=keep)
            ic, vt, a = self.interconnect, self.vt, self.area_factor
            Vt = np.array([float(Vf(t)) for t in tr.t])
            J = a * tr.J
            vic = np.array([float(ic.drop(j, vt)) for j in J])
            jl = np.array([self._lc(s.n, s.p) for s in _recorded(tr)]) if keep else np.zeros(len(tr.t))
            vb = Vt - tr.V + vic
            jst = np.zeros(len(tr.t))
            for k, t in enumerate(tr.t):                        # the current that charges the bottom cell
                if gf is not None:
                    self._g = float(gf(t))
                jst[k] = self._jb(vb[k]) + jl[k] - J[k]
            if not load.stores:
                jst[:] = 0.0
            return TandemScan(t=np.r_[0.0, tr.t], V=np.r_[V0, Vt], J=np.r_[p0.J, J], V_top=np.r_[p0.V_top, tr.V],
                              V_bottom=np.r_[p0.V_bottom, vb], V_interconnect=np.r_[p0.V_interconnect, vic],
                              J_coupling=np.r_[p0.J_coupling, jl], J_storage=np.r_[0.0, jst], last=tr.last,
                              steps=tr.steps, rejected=tr.rejected, solves=tr.solves, jumps=tr.jumps)
        finally:
            self._levels, self._g, self.curve = None, None, fixed

    def scan(self, v_start, v_end, rate, points=121, start=None, rtol=None):
        """A scan of the tandem's voltage from ``v_start`` to ``v_end`` at ``rate`` (V/s, > 0), recorded at ``points``
        equally spaced voltages (the start among them). ``start`` as in :meth:`transient` (default: the stabilised
        point at ``v_start``; for the way back, the ``last`` of the scan before)."""
        if rate <= 0 or points < 2 or v_end == v_start:
            raise ValueError("PVKTandem.scan: rate > 0, points >= 2 and different end voltages")
        T = abs(v_end - v_start) / rate
        sgn = 1.0 if v_end > v_start else -1.0
        times = np.linspace(0.0, T, points)[1:]
        out = self.transient(times, lambda t: v_start + sgn * rate * t, start=start, rtol=rtol)
        out.rate = float(rate)
        return out

    def hysteresis(self, rate, v_max=None, points=121, rtol=None):
        """A forward scan from the stabilised point at 0 V to ``v_max`` (default just above the stabilised open-circuit
        voltage) and the scan back, with the figures of merit of each branch (:func:`picaflor.pvk.iv_figures` on the
        recorded points) and the hysteresis index (P_max,reverse - P_max,forward) / P_max,reverse."""
        if v_max is None:
            v_max = float(np.ceil((self.at_current(0.0).V + 0.03) / 0.05) * 0.05)
        fw = self.scan(0.0, v_max, rate, points=points, rtol=rtol)
        rv = self.scan(v_max, 0.0, rate, points=points, start=fw.last, rtol=rtol)
        ff, fr = iv_figures(fw.V, fw.J), iv_figures(rv.V, rv.J)
        hi = (fr["Pmax"] - ff["Pmax"]) / fr["Pmax"] if fr["Pmax"] else np.nan
        return {"forward": fw, "reverse": rv, "figures_forward": ff, "figures_reverse": fr, "HI": hi, "rate": float(rate),
                "v_max": v_max}


class _Fixed:
    """A bottom cell at one illumination, between the levels of a tandem whose light changes in time."""

    def __init__(self, tan, g):
        self._tan, self._gv = tan, g
        self.V = tan._levels[1][-1].V
        self.illumination_power = None

    def _at(self, f):
        tan = self._tan
        keep = tan._g
        tan._g = self._gv
        try:
            return tan._between(f)
        finally:
            tan._g = keep

    def j(self, v):
        return self._at(lambda c: c.j(v))

    def q(self, v):
        return self._at(lambda c: c.q(v))

    @property
    def jsc(self):
        return self.j(0.0)


class _Load:
    """The bottom cell and the interconnect as the load of the stack's march: the current they carry at a top-cell
    voltage and a time, per junction area of the top cell, with the history of the bottom cell's stored charge."""

    def __init__(self, tan, Vf, gf):
        self.tan, self.Vf, self.gf = tan, Vf, gf
        self.wants_carriers = tan.coupling > 0
        self.jumping = False
        cs = tan._levels[1] if tan._levels is not None else [tan.curve]
        self.stores = any(c.charge is not None for c in cs)
        self.hist = []
        self.rate = 0.0

    def begin(self, vb):
        if self.stores:
            self._light(0.0)
            self.hist = [(0.0, self.tan._qb(vb))]

    def _light(self, t):
        if self.gf is not None:
            self.tan._g = float(self.gf(t))

    def _dq(self, t):
        """dQ/dt of the bottom cell as a function of its voltage, for a step that ends at t."""
        if not self.stores or self.jumping or not self.hist:
            return None
        t1, Q1 = self.hist[-1]
        h = t - t1
        if h <= 0.0:                                            # asked at the last accepted time: the rate held there
            r = self.rate
            return lambda vb: r
        qb = self.tan._qb
        if len(self.hist) > 1:
            t2, Q2 = self.hist[-2]
            rho = h / (t1 - t2)
            c0, c1, c2 = (1.0 + 2.0 * rho) / (1.0 + rho), 1.0 + rho, rho * rho / (1.0 + rho)
            return lambda vb: (c0 * qb(vb) - c1 * Q1 + c2 * Q2) / h
        return lambda vb: (qb(vb) - Q1) / h

    def __call__(self, V_top, t, carriers=None):
        tan = self.tan
        self._light(t)
        jl = tan._lc(*carriers) if carriers is not None else 0.0
        return tan._circuit(float(self.Vf(t)) - V_top, jl, self._dq(t))[0] / tan.area_factor

    def accept(self, t, V_top, carriers, restart):
        if not self.stores:
            return
        tan = self.tan
        self._light(t)
        jl = tan._lc(*carriers) if tan.coupling > 0 else 0.0
        dq = None if restart else self._dq(t)
        vb = tan._circuit(float(self.Vf(t)) - V_top, jl, dq)[1]
        self.rate = 0.0 if dq is None else float(dq(vb))
        if restart:
            self.hist = []
        self.hist.append((t, tan._qb(vb)))
        del self.hist[:-2]


def _recorded(tr):
    """The kept states of a march at its output times (the last state reaching each)."""
    out, k = [], 0
    for s in tr.states:
        if k < len(tr.V) and s.V == tr.V[k] and s.J == tr.J[k]:
            out.append(s)
            k += 1
    if k != len(tr.V):
        raise RuntimeError("picaflor.pvk.tandem: the kept states do not cover the output times")
    return out


def _curve(pts):
    g = lambda k: np.array([getattr(p, k) for p in pts])                                               # noqa: E731
    return TandemCurve(V=g("V"), J=g("J"), V_top=g("V_top"), V_bottom=g("V_bottom"), V_interconnect=g("V_interconnect"),
                       J_coupling=g("J_coupling"), points=list(pts))


# ---------------------------------------------------------------------------------------------- optics
def _with_front_internal(device, spec, diff):
    """The device with the front internal reflectances spec, diff (fractions) in every front region that has a
    transmission (> 0); the others (metal) keep theirs."""
    f = device.front
    m = np.asarray(f.trans, float) > 0
    fr = dataclasses.replace(f, spec_ref=np.where(m, 100.0 * spec, f.spec_ref), diff_ref=np.where(m, 100.0 * diff, f.diff_ref))
    return dataclasses.replace(device, front=fr)


@dataclass
class FrontInternal:
    """The silicon's front internal reflectances under the top stack (:meth:`TandemOptics.front_internal`): spectral
    ``specular``, ``diffuse`` on the bins ``lam`` (0 outside the optical tables), and the scalars ``spec``, ``diff``
    (fractions) that the silicon's optics take; ``angle``: the incidence of specular light on the stack in the silicon
    (degrees); ``history``: the scalars of each iteration."""
    lam: np.ndarray
    specular: np.ndarray
    diffuse: np.ndarray
    spec: float
    diff: float
    angle: float = 0.0
    history: list = field(default_factory=list)

    def apply(self, device):
        """The device with these values in every front region that has a transmission (> 0)."""
        return _with_front_internal(device, self.spec, self.diff)


@dataclass
class CouplingProfile:
    """The luminescent coupling of the top cell into the silicon (:meth:`TandemOptics.coupling_profile`): called with
    the perovskite's z (cm from its ETL interface, as a generation profile) it gives collection x w_Si(z), the share
    of the radiative recombination at z that the silicon collects. ``shares``: the
    :class:`picaflor.pvk.optics.EmissionShares` (z from the light's side); ``eta``: the depth mean of collection x w_Si."""
    shares: Any
    through: str = "ETL"
    collection: float = 1.0

    def __call__(self, z):
        z = np.asarray(z, float)
        es = self.shares
        d = es.z[-1]
        zz = z if self.through == "ETL" else d - z
        return self.collection * np.interp(zz, es.z, es.below)

    @property
    def eta(self):
        return self.collection * self.shares.mean("below")

    @property
    def front(self):
        """The depth mean of the share that leaves the front."""
        return self.shares.mean("above")


def _textured_optics(layers, absorber, lam, flux, cov, silicon, n_in, through, superstrate, thickness_average, graded,
                     lay, ka):
    """tandem_optics with a thickness average and/or a graded interface (planar stacks)."""
    from .optics import TransferMatrix
    L = len(layers)
    lc, phi = lam[cov], flux[cov]
    fill = lay[-1] if graded is None or graded.material is None else graded.material
    gl, fr = _graded_layers(graded, fill, silicon) if graded is not None else ([], np.zeros(0))
    if len(fr):
        i1 = (_eps_of(fill, lc)).imag
        i2 = (_eps_of(silicon, lc)).imag
        den = fr[:, None] * i2[None, :] + (1.0 - fr[:, None]) * i1[None, :]
        share = np.where(den > 0, fr[:, None] * i2[None, :] / np.where(den > 0, den, 1.0), 0.0)   # the silicon's part
    d = layers[absorber].thickness
    nc = int(cov.sum())
    Rc, Tc, Ac, Agr, Asup = np.zeros(nc), np.zeros(nc), np.zeros((L, nc)), np.zeros(nc), np.zeros(nc)
    parts, absorbed = [], 0.0
    for w, ml in _members(layers, thickness_average):
        mo = ml if through == "ETL" else ml[::-1]
        tm = TransferMatrix(mo + gl, lc, n_in=n_in, n_out=silicon, superstrate=superstrate)
        Rc += w * tm.R
        Tc += w * tm.T
        for row in range(L):
            Ac[row] += w * tm.absorption(row + 1, points=128)
        for k in range(len(gl)):
            a = tm.absorption(L + 1 + k, points=16)
            Tc += w * a * share[k]
            Agr += w * a * (1.0 - share[k])
        if superstrate is not None:
            Asup += w * tm.A_superstrate
        dm = ml[absorber].thickness
        parts.append((w, tm, dm))
        absorbed += w * float(phi @ tm.absorption(ka + 1))
    tm0 = TransferMatrix(lay + gl, lc, n_in=n_in, n_out=silicon, superstrate=superstrate) if thickness_average else parts[0][1]

    def G(z):
        z = np.asarray(z, float)
        zz = z if through == "ETL" else d - z
        vals = sum(w * (dm / d) * (phi @ m.profile(ka + 1, zz.ravel() * (dm / d))) for w, m, dm in parts)
        return vals.reshape(zz.shape) if zz.ndim else float(vals[0])
    G.matrix, G.layer, G.through, G.absorbed = tm0, ka + 1, through, absorbed
    G.lam = lc                                                              # per wavelength, for limitation LP32
    G.absorbed_spectrum = sum(w * phi * m.absorption(ka + 1) for w, m, _ in parts)
    R, T = np.zeros(len(lam)), np.zeros(len(lam))
    R[cov], T[cov] = Rc, Tc
    order = list(range(L)) if through == "ETL" else list(range(L))[::-1]
    names = [layers[k].name or f"layer {k}" for k in order]
    rows = [Ac[row] for row in range(L)]
    if len(gl):
        rows.append(Agr)
        names.append("graded interface")
    if superstrate is not None:
        rows.append(Asup)
        names.append(superstrate.name or "superstrate")
    A = np.zeros((len(rows), len(lam)))
    A[:, cov] = np.array(rows)
    setup = dict(layers=lay + gl, ka=ka, n_in=n_in, silicon=silicon, through=through, superstrate=superstrate, texture=None)
    return TandemOptics(generation=G, lam=lam, flux=flux, R=R, T=T, A=A, names=names, covered=cov, matrix=tm0,
                        area_factor=1.0, setup=setup)


def _pyramid_optics(layers, absorber, lam, flux, cov, silicon, n_in, through, lay, ka, texture, af):
    """tandem_optics for a :class:`picaflor.pvk.texture.PyramidTexture`: every ray path of the texture, with the
    polarisation it asks for (gate P8)."""
    from .optics import TransferMatrix
    from .texture import path_optics
    paths = texture.paths()
    lc = lam[cov]
    po = path_optics(paths, texture.normals(), lay, lc, n_in=n_in, n_out=silicon, polarisation=texture.polarisation)
    parts = po["parts"]
    d, phi = layers[absorber].thickness, flux[cov] / af

    def G(z):
        z = np.asarray(z, float)
        zz = z if through == "ETL" else d - z
        vals = sum((phi * w) @ m.profile(ka + 1, zz.ravel()) for w, m in parts)
        return vals.reshape(zz.shape) if zz.ndim else float(vals[0])
    t1 = TransferMatrix(lay, lc, n_in=n_in, n_out=silicon, angle=texture.angle)
    G.matrix, G.layer, G.through = t1, ka + 1, through
    G.absorbed = float(phi @ po["A"][ka])
    G.lam, G.absorbed_spectrum = lc, phi * po["A"][ka]                       # per wavelength, for limitation LP32
    R, T = np.zeros(len(lam)), np.zeros(len(lam))
    R[cov], T[cov] = po["R"], po["T"]
    order = list(range(len(layers))) if through == "ETL" else list(range(len(layers)))[::-1]
    A = np.zeros((len(layers), len(lam)))
    A[:, cov] = po["A"]
    names = [layers[k].name or f"layer {k}" for k in order]
    setup = dict(layers=lay, ka=ka, n_in=n_in, silicon=silicon, through=through, superstrate=None, texture=texture,
                 paths=paths)
    return TandemOptics(generation=G, lam=lam, flux=flux, R=R, T=T, A=A, names=names, covered=cov, matrix=t1,
                        area_factor=af, setup=setup)


@dataclass
class TandemOptics:
    """The optics of the top cell on silicon at the wavelength bins of the bottom device's spectrum table.
    ``generation``: G(z) of the perovskite (cm-3 s-1) for ``PVKStackDevice.generation`` (at the spectrum table as it
    is: one sun of it); ``lam`` (nm), ``flux`` (photons cm-2 s-1 per bin), ``R``, ``T`` (into the silicon), ``A``
    (absorbed fraction of each layer, rows as ``names``) on the bins; ``covered``: the bins inside every optical
    table (elsewhere T = 0 and nothing is generated)."""
    generation: Any
    lam: np.ndarray
    flux: np.ndarray
    R: np.ndarray
    T: np.ndarray
    A: np.ndarray
    names: list
    covered: np.ndarray
    matrix: Any = field(repr=False, default=None)
    area_factor: float = 1.0               # junction area per cell area that the generation is written for
    setup: dict = field(repr=False, default_factory=dict)   # the inputs of tandem_optics, for the methods below

    def transmission(self, lam):
        """T at wavelengths (nm): the bins' values (linear between bins, 0 outside them)."""
        lam = np.asarray(lam, float)
        return np.where((lam >= self.lam[0]) & (lam <= self.lam[-1]), np.interp(lam, self.lam, self.T), 0.0)

    def currents(self):
        """The photon balance as current densities (mA/cm2): incident, reflected, each layer's absorption, transmitted
        into the silicon, and the bins outside the optical tables."""
        k = 1e3 * Q_E
        out = {"incident": k * float(np.sum(self.flux)), "reflected": k * float(self.flux @ self.R)}
        for name, a in zip(self.names, self.A):
            out[name] = k * float(self.flux @ a)
        out["transmitted"] = k * float(self.flux @ self.T)
        out["outside the tables"] = k * float(np.sum(self.flux[~self.covered]))
        return out

    def front_internal(self, device, points=96, iterations=3, step=0.01):
        """The silicon's front internal reflectances under this top stack (:class:`FrontInternal`), for
        :meth:`BottomCurve.from_device` (``front_internal=``). ``device``: the bottom device (its spectrum table, height
        and optics give the weights). Spectral: the stack's reflectance for light from the silicon, at normal incidence
        (specular light; at 54.74 degrees on pyramids) and cosine-weighted over the hemisphere (diffuse light), the
        silicon (real part of its index) as the incidence medium and the front medium as the exit medium. Scalars: the
        means over the spectrum's bins weighted by dG_k/dR, the change of the silicon's photogeneration in bin k (its own
        optics, only bin k lit, under this stack) with the scalar, at the scalars (``iterations`` from the flux-weighted
        means; ``step``: the difference quotient's step)."""
        from .optics import TransferMatrix, hemispherical_reflectance
        st = self.setup
        if st.get("superstrate") is not None:
            raise ValueError("TandemOptics.front_internal: not available with a superstrate")
        cov = self.covered
        lam = self.lam[cov]
        up = st["layers"][::-1]
        si, front = st["silicon"], st["n_in"]
        if st.get("texture") is None:
            r_spec = TransferMatrix(up, lam, n_in=si, n_out=front).R
            angle = 0.0
        else:
            angle = getattr(st["texture"], "angle", PYRAMID_ANGLES[0])       # the facet angle of a PyramidTexture
            r_spec = TransferMatrix(up, lam, n_in=si, n_out=front, angle=angle).R
        r_diff = hemispherical_reflectance(up, lam, si, front, points=points)
        RS, RD = np.zeros(len(self.lam)), np.zeros(len(self.lam))
        RS[cov], RD[cov] = r_spec, r_diff
        from ..device import load_pc3d_file
        from ..simulate import Simulation
        dev = load_pc3d_file(device) if isinstance(device, str) else device
        base = filtered(dev, self.transmission, 100.0)
        sp = np.asarray(base.spectrum, float)
        rows = np.flatnonzero(sp[:, 0] > 0)
        if len(rows) != len(self.lam) or not np.allclose(sp[rows, 0], self.lam):
            raise ValueError("TandemOptics.front_internal: the device's spectrum table is not the one of these optics")
        alpha, H = sp[rows, 2], float(dev.height)
        phi_t = self.flux * self.T
        ws = phi_t * np.exp(-np.minimum(2.0 * alpha * H, 700.0))
        from scipy.special import expn
        wd = phi_t * np.exp(-np.minimum(alpha * H, 700.0)) * 2.0 * expn(3, np.minimum(alpha * H, 700.0))
        rs = float(ws @ RS / ws.sum()) if ws.sum() > 0 else 0.0
        rd = float(wd @ RD / wd.sum()) if wd.sum() > 0 else 0.0
        lit = [k for k in range(len(rows)) if cov[k] and alpha[k] * H < 20.0 and phi_t[k] > 0]
        devs = []
        for k in lit:
            spk = sp.copy()
            spk[np.setdiff1d(rows, [rows[k]]), 1] = 0.0
            devs.append(dataclasses.replace(base, spectrum=spk))
        g = lambda d: Simulation(d).g_tot                                             # noqa: E731
        history = [(rs, rd)]
        for _ in range(int(iterations)):
            ss, sd = np.zeros(len(lit)), np.zeros(len(lit))
            hs = -step if rs + step > 1.0 else step
            hd = -step if rd + step > 1.0 else step
            for i, dk in enumerate(devs):
                g0 = g(_with_front_internal(dk, rs, rd))
                ss[i] = (g(_with_front_internal(dk, rs + hs, rd)) - g0) / hs
                sd[i] = (g(_with_front_internal(dk, rs, rd + hd)) - g0) / hd
            if ss.sum() > 0:
                rs = float(ss @ RS[lit] / ss.sum())
            if sd.sum() > 0:
                rd = float(sd @ RD[lit] / sd.sum())
            history.append((rs, rd))
        return FrontInternal(lam=self.lam.copy(), specular=RS, diffuse=RD, spec=rs, diff=rd, angle=angle,
                             history=history)

    def coupling_profile(self, top, collection=1.0, points=32, step=1.0, depths=201, temperature=None, onset=None):
        """The luminescent coupling of the top cell into the silicon from these optics (:class:`CouplingProfile`), by
        reciprocity (:func:`picaflor.pvk.optics.emission_shares`): the share of the radiative recombination at each depth
        of the perovskite that enters the silicon, for :class:`PVKTandem` (``coupling=``). ``top``: the
        :class:`picaflor.pvk.PVKStack` (or its device), whose temperature and band gap (Ec - Ev of the perovskite: the
        onset of band-to-band emission; the optical table's absorption below it does not emit) are used unless
        ``temperature`` (K) or ``onset`` (eV) is given. ``collection``: the share of those photons that the silicon
        collects (an input; 1 is an idealisation). On pyramids, per facet as planar; light that leaves a facet's front
        is counted as lost."""
        from .optics import emission_shares
        if not (0.0 <= collection <= 1.0):
            raise ValueError("TandemOptics.coupling_profile: collection lies between 0 and 1")
        st = self.setup
        dev = getattr(top, "dev", top)
        if temperature is None:
            temperature = dev.temperature
        if onset is None:
            onset = dev.absorber.Ec - dev.absorber.Ev
        es = emission_shares(st["layers"], st["ka"], temperature, n_below=st["silicon"], n_above=st["n_in"],
                             superstrate=st.get("superstrate"), points=points, step=step, depths=depths, onset=onset)
        return CouplingProfile(shares=es, through=st["through"], collection=float(collection))


PYRAMID_ANGLES = (float(np.degrees(np.arctan(np.sqrt(2.0)))), float(180.0 - 3.0 * np.degrees(np.arctan(np.sqrt(2.0)))))


def bruggeman(eps_1, eps_2, fraction):
    """Bruggeman's effective permittivity of two components (spherical inclusions, three dimensions) with the volume
    fraction ``fraction`` of component 2: the root of f (e2 - e)/(e2 + 2 e) + (1 - f) (e1 - e)/(e1 + 2 e) = 0, that
    is 2 e^2 - b e - e1 e2 = 0 with b = f (2 e2 - e1) + (1 - f) (2 e1 - e2), with a positive imaginary part (for
    lossless components: the positive root)."""
    e1, e2 = np.asarray(eps_1, complex), np.asarray(eps_2, complex)
    f = np.asarray(fraction, float)
    b = f * (2.0 * e2 - e1) + (1.0 - f) * (2.0 * e1 - e2)
    r = np.sqrt(b * b + 8.0 * e1 * e2)
    a, c = 0.25 * (b + r), 0.25 * (b - r)
    tol = 1e-14 * (np.abs(e1) + np.abs(e2))
    take_a = np.where(np.abs(a.imag - c.imag) > tol, a.imag > c.imag, a.real >= c.real)
    return np.where(take_a, a, c)


@dataclass
class GradedInterface:
    """A graded region between the last layer of the top cell and the silicon, for a textured interface whose
    features are small against the wavelength in the media (:func:`tandem_optics`, ``graded=``): ``slices`` coherent
    sublayers over ``height`` (cm), each of Bruggeman's effective medium (:func:`bruggeman`) of the last layer's
    material and silicon, with the silicon's volume fraction f(u) at the sublayer's middle, u the relative depth from
    the last layer (0) to the silicon (1). ``profile``: "linear" (f = u), "pyramids" (f = u^2, the area fraction of
    upright pyramids at the relative depth u below their tips) or a function f(u) with values from 0 to 1.
    ``material``: the index of the medium that fills the texture next to the silicon (a function of the wavelength in
    nm, a table or a number); None: the last layer's material. The filling medium absorbs over its share of
    ``height``: a thin conformal layer with strong absorption (a transparent conductive oxide in the infrared) is not
    the medium that fills a texture deeper than the layer is thick."""
    height: float
    slices: int = 40
    profile: Any = "linear"
    material: Any = None

    def fractions(self):
        if not self.height > 0.0 or int(self.slices) < 1:
            raise ValueError("GradedInterface: a positive height (cm) and at least one sublayer")
        u = (np.arange(int(self.slices)) + 0.5) / int(self.slices)
        if callable(self.profile):
            f = np.asarray([float(self.profile(x)) for x in u])
        elif self.profile == "linear":
            f = u
        elif self.profile == "pyramids":
            f = u * u
        else:
            raise ValueError('GradedInterface: profile is "linear", "pyramids" or a function of the relative depth')
        if np.any(f < 0.0) or np.any(f > 1.0):
            raise ValueError("GradedInterface: the silicon's volume fraction lies between 0 and 1")
        return f


def _eps_of(index, lam):
    from .optics import _medium
    n = index.n(lam) if isinstance(index, OpticalLayer) else _medium(index, lam)
    return np.asarray(n, complex) ** 2 * np.ones(len(lam))


def _graded_layers(graded, last, silicon):
    """The sublayers of a graded interface (in the order the light meets them) and the silicon's volume fractions."""
    f = graded.fractions()
    h = float(graded.height) / len(f)

    def index(fk):
        def n(lam):
            lam = np.atleast_1d(np.asarray(lam, float))
            nn = np.sqrt(bruggeman(_eps_of(last, lam), _eps_of(silicon, lam), fk))
            return np.where(nn.imag < 0, -nn, nn)
        return n
    return [OpticalLayer(h, index(fk), f"graded {k}") for k, fk in enumerate(f)], f


def _members(layers, thickness_average):
    """The planar stacks of a thickness average: [(weight, layers)], every combination of the listed thicknesses."""
    import itertools
    if not thickness_average:
        return [(1.0, list(layers))]
    keys, sets = [], []
    for k, spec in thickness_average.items():
        if not (isinstance(k, (int, np.integer)) and 0 <= k < len(layers)):
            raise ValueError("tandem_optics: thickness_average names layers by their index in the list")
        if isinstance(spec, tuple) and len(spec) == 2 and np.ndim(spec[0]) == 1 and np.ndim(spec[1]) == 1:
            th, w = np.asarray(spec[0], float), np.asarray(spec[1], float)
        else:
            th = np.atleast_1d(np.asarray(spec, float))
            w = np.ones(len(th))
        if len(th) < 1 or len(th) != len(w) or np.any(th <= 0.0) or np.any(w <= 0.0):
            raise ValueError("tandem_optics: thickness_average takes positive thicknesses (cm) and positive weights")
        keys.append(int(k))
        sets.append(list(zip(th, w / w.sum())))
    out = []
    for combo in itertools.product(*sets):
        lay, wt = list(layers), 1.0
        for k, (th, w) in zip(keys, combo):
            lay[k] = dataclasses.replace(lay[k], thickness=float(th))
            wt *= float(w)
        out.append((wt, lay))
    return out


def tandem_optics(layers, absorber, spectrum, silicon, n_in=1.0, through="ETL", superstrate=None, texture=None,
                  area_factor=None, thickness_average=None, graded=None):
    """Transfer matrices of the top cell on silicon. ``layers``: the top cell's :class:`picaflor.pvk.OpticalLayer` from
    its ETL side to its HTL side (as for :func:`picaflor.pvk.tmm_generation`), ``absorber`` the index of the perovskite
    among them; the light enters through the ETL side (``through="ETL"``) or the HTL side and leaves into the
    silicon on the other. ``spectrum``: the bottom device (its spectrum table and front light are used) or a spectrum
    table (rows: wavelength nm, power W/m2 per bin, ...). ``silicon``: the silicon's index (a function of the
    wavelength in nm, for example ``materials.material("Si_Green")``, or a table). ``superstrate``: an incoherent
    layer in front (glass). Bins where an optical table has no value are left out (``covered``); a warning is given if
    the spectrum table has an absorption coefficient of 0.01 /cm or more in such a bin.

    ``texture="pyramids"``: conformal layers on upright pyramids with (111) facets. Light at normal incidence on the
    cell meets a facet at 54.74 degrees and its reflection the neighbouring facet at 15.79 degrees (180 - 3 x 54.74);
    with R_1, R_2, T_k, A_jk of the two incidences (unpolarised, coherent in the layers): R = R_1 R_2,
    T = T_1 + R_1 T_2, A_j = A_j1 + R_1 A_j2, and the generation likewise along the facet's normal. Rays that take
    other paths, and the silicon's own texture optics below, are not in it. The generation is then per junction
    area: divided by ``area_factor`` (default the square root of 3, the facets' area per cell area; give the same
    factor to :class:`PVKTandem`). Not with a superstrate.

    A textured interface between the top cell and the silicon, on planar stacks (not with ``texture``):
    ``thickness_average``: {index of a layer: thicknesses (cm)} or {index: (thicknesses, weights)}: R, T, the layers'
    absorption and the generation are the weighted means over the planar stacks with each thickness (every combination
    for several layers), an incoherent mean for thicknesses that vary over lengths far above the wavelength; a member
    whose perovskite thickness d_m differs from the layer's own d enters the generation as (d_m/d) g_m(z d_m/d).
    ``graded``: a :class:`GradedInterface` between the last layer the light meets and the silicon; the power absorbed
    in each of its sublayers is divided between the two materials as f Im(eps_Si) : (1 - f) Im(eps_fill) (by volume,
    without the components' local-field factors); the silicon's share is counted in T, the rest is the row "graded
    interface" of A. ``matrix`` and the methods of the result then use the layers' own thicknesses with the graded
    sublayers."""
    if thickness_average or graded is not None:
        if texture is not None:
            raise ValueError("tandem_optics: thickness_average and graded are for planar stacks, not with a texture")
    from .texture import PyramidTexture
    traced = isinstance(texture, PyramidTexture)
    if not traced and texture not in (None, "pyramids"):
        raise ValueError("tandem_optics: texture is None, 'pyramids' or a picaflor.pvk.texture.PyramidTexture")
    if texture is not None and superstrate is not None:
        raise ValueError("tandem_optics: a texture is not available with a superstrate")
    af = 1.0 if texture is None else (float(np.sqrt(3.0)) if area_factor is None else float(area_factor))
    if traced and area_factor is None:
        af = texture.check().area_factor
    suns = 1.0
    sp = spectrum
    if hasattr(spectrum, "spectrum"):
        sp, suns = spectrum.spectrum, spectrum.illumination.front_suns
    sp = np.asarray(sp, float)
    sp = sp[sp[:, 0] > 0]
    lam = sp[:, 0]
    flux = suns * sp[:, 1] * 1e-4 / (H_PLANCK * C_LIGHT / (lam * 1e-9))            # photons cm-2 s-1 per bin
    every = list(layers) + ([superstrate] if superstrate is not None else [])

    def defined(w):
        try:
            for ly in every:
                ly.n(np.array([w]))
            if callable(silicon):
                silicon(np.array([w]))
            return True
        except ValueError:
            return False
    cov = np.array([defined(w) for w in lam])
    if sp.shape[1] > 2 and np.any(sp[~cov, 2] >= 1e-2):
        bad = lam[~cov][sp[~cov, 2] >= 1e-2]
        warnings.warn(f"picaflor.pvk.tandem: the optical tables do not cover {len(bad)} wavelength bins where the bottom "
                      f"cell absorbs ({bad.min():g} to {bad.max():g} nm); no light reaches the silicon there", stacklevel=2)
    lay = list(layers) if through == "ETL" else list(layers)[::-1]
    ka = absorber if through == "ETL" else len(lay) - 1 - absorber
    if thickness_average or graded is not None:
        return _textured_optics(layers, absorber, lam, flux, cov, silicon, n_in, through, superstrate,
                                thickness_average, graded, lay, ka)
    if traced:
        return _pyramid_optics(layers, absorber, lam, flux, cov, silicon, n_in, through, lay, ka, texture, af)
    if texture is None:
        G = tmm_generation(layers, absorber, lam[cov], flux[cov], n_in=n_in, n_out=silicon, through=through,
                           superstrate=superstrate)
        tm = G.matrix
        parts = [(np.ones(int(cov.sum())), tm)]
    else:
        from .optics import TransferMatrix
        t1 = TransferMatrix(lay, lam[cov], n_in=n_in, n_out=silicon, angle=PYRAMID_ANGLES[0])
        t2 = TransferMatrix(lay, lam[cov], n_in=n_in, n_out=silicon, angle=PYRAMID_ANGLES[1])
        parts = [(np.ones(int(cov.sum())), t1), (t1.R, t2)]
        tm = t1
        d, phi = layers[absorber].thickness, flux[cov] / af

        def G(z):
            z = np.asarray(z, float)
            zz = z if through == "ETL" else d - z
            vals = sum((phi * w) @ m.profile(ka + 1, zz.ravel()) for w, m in parts)
            return vals.reshape(zz.shape) if zz.ndim else float(vals[0])
        G.matrix = t1
        G.absorbed = float(sum((phi * w) @ m.absorption(ka + 1) for w, m in parts))
        G.lam = lam[cov]                                                    # per wavelength, for limitation LP32
        G.absorbed_spectrum = sum(phi * w * m.absorption(ka + 1) for w, m in parts)
    R, T = np.ones(len(lam)), np.zeros(len(lam))
    R[cov] = np.prod([m.R for _, m in parts], axis=0)
    T[cov] = sum(w * m.T for w, m in parts)
    order = list(range(len(layers))) if through == "ETL" else list(range(len(layers)))[::-1]
    A = np.zeros((len(layers) + (1 if superstrate is not None else 0), len(lam)))
    names = []
    for row, k in enumerate(order):                              # rows in the order the light meets the layers
        A[row, cov] = sum(w * m.absorption(row + 1, points=128) for w, m in parts)
        names.append(layers[k].name or f"layer {k}")
    if superstrate is not None:
        A[-1, cov] = tm.A_superstrate
        names.append(superstrate.name or "superstrate")
    R[~cov] = 0.0
    setup = dict(layers=lay, ka=ka, n_in=n_in, silicon=silicon, through=through, superstrate=superstrate, texture=texture)
    return TandemOptics(generation=G, lam=lam, flux=flux, R=R, T=T, A=A, names=names, covered=cov, matrix=tm, area_factor=af,
                        setup=setup)

"""The stack solver of the perovskite module (the default solver; the reduced model is :mod:`picaflor.pvk.simulate`).

The four closed-form layer relations of :mod:`picaflor.pvk.layers` hold the ionic charge and the doping only. Here Poisson's
equation is solved numerically through the electron transport layer, the perovskite and the hole transport layer,

    -(eps psi')' = q (p - n + C + a - N0),

with in the charge the dopants C of the transport layers, their carriers at the quasi-Fermi level of their contact (0 at
the ETL contact, V at the HTL contact), the vacancies a of the perovskite (mean density N0, with an immobile counter-charge
of the same density) and the electrons and holes of the perovskite. The latter are those of the carrier column
(:class:`picaflor.pvk.carriers.CarrierSolver`), solved in the potential psi; potential and carriers are iterated (Gummel:
in each Poisson solve the carriers follow the potential at fixed quasi-Fermi levels) until the current stops changing.

Energies are in eV, used as volts; psi is the electrostatic potential with n = Nc exp((psi - Ec) / kT) at the electron
quasi-Fermi level 0, so a band edge relative to the Fermi level of the ETL contact is Ec - psi. A contact is ohmic (the
potential of the neutral layer) or carries a barrier (the metal's Fermi level ``barrier`` below the conduction band of its
layer, the convention of ChargeTransport.jl's Schottky contacts).

Ionic states: at rest (the vacancies in equilibrium among themselves, their number conserved) and frozen (a given vacancy
profile); in time, the vacancies, the potential and the carriers solved together by Newton's method on a banded system.
Equations: :doc:`/perovskite/modelling/index`."""
import os
import warnings
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Callable, Optional

import numpy as np
from scipy.linalg import lapack, solve_banded
from scipy.optimize import brentq, minimize_scalar

from .carriers import CarrierSolver, PVKSolveError, bernoulli, graded_grid
from .device import EPS_0, K_B, Q_E, InterfaceRecombination, Perovskite
from .fermi import Statistics, compiled_tables
from .limits import limit_of

__all__ = ["StackLayer", "PVKStackDevice", "PVKStack", "StackState", "StackScan", "StackTransient", "StackEQE", "PVKFlatLayersWarning",
           "PVKPerformanceWarning"]

ADAPTIVE_RTOL = 3e-5   # default local error tolerance of the adaptive scan
FLAT_LIMIT = 1e-3      # J_gen R0 / kT of a transport layer above which the flat layers are warned against


def _warn_subgap(generation, gap):
    from .optics import warn_subgap
    return warn_subgap(generation, gap, stacklevel=4)


class PVKPerformanceWarning(UserWarning):
    """numba (a dependency of picaflor) does not import: the stack solver assembles its system with numpy, two to three
    times slower per Newton iteration."""

    @property
    def limit(self):
        """None: this warning names no limitation of the model."""
        return limit_of(self)


_WARNED_NUMBA = [False]


class PVKFlatLayersWarning(UserWarning):
    """The transport layers' majority carriers are taken at their contacts' quasi-Fermi levels (``majority="flat"``) for a
    device where that is measured to cost accuracy, or because ``majority_mobility`` is not given."""

    @property
    def limit(self):
        """The identifier of the limitation that the message names (``"LP9"``), or None."""
        return limit_of(self)


@dataclass
class StackLayer:
    """A transport layer of the stack with both bands. ``doping``: donors positive, acceptors negative, 0 undoped (cm-3)."""
    thickness: float
    eps_r: float
    Ec: float
    Ev: float
    Nc: float
    Nv: float
    doping: float = 0.0
    minority_mobility: Optional[float] = None    # cm2/Vs; with a lifetime or radiative coefficient: the skin's J0
    majority_mobility: Optional[float] = None    # cm2/Vs; for the layer's resistance
    radiative: float = 0.0                       # cm3/s
    lifetime: Optional[float] = None             # s, minority carriers; overrides the radiative lifetime 1 / (B N)
    j0: Optional[float] = None                   # A/cm2, saturation current of the skin given directly


class _Done(Exception):
    """Internal: the step of a Newton iterate is already found (the coupled interfaces' solve)."""


class _Skin:
    """An interface recombination with the loss of the adjacent skin added: coeff (n p - ni^2)."""
    def __init__(self, base, coeff):
        self.base, self.coeff = base, coeff


class _Column(CarrierSolver):
    def _surface(self, rec, k_n, k_p, n, p):
        if not isinstance(rec, _Skin):
            return super()._surface(rec, k_n, k_p, n, p)
        R, Rn, Rp = super()._surface(rec.base, k_n, k_p, n, p)
        ni = self.dev.ni
        return R + rec.coeff * (n * p - ni * ni), Rn + rec.coeff * p, Rp + rec.coeff * n


@dataclass
class MobileIon:
    """A second mobile ionic species of the perovskite (the first is the absorber's vacancies, positive). ``charge``:
    +1 or -1; ``density`` (cm-3): its mean over the perovskite, with an immobile counter-charge of the same density;
    ``diffusivity`` (cm2/s); ``limit``: None for Boltzmann, else the largest density."""
    charge: int
    density: float
    diffusivity: float
    limit: Optional[float] = None

    def check(self):
        if self.charge not in (1, -1):
            raise ValueError("MobileIon: charge is +1 or -1")
        if not (self.density > 0 and np.isfinite(self.density)):
            raise ValueError("MobileIon: density must be positive")
        if not (self.diffusivity > 0 and np.isfinite(self.diffusivity)):
            raise ValueError("MobileIon: diffusivity must be positive")
        if self.limit is not None and not self.limit > self.density:
            raise ValueError("MobileIon: limit must be above density")
        return self


@dataclass
class PVKStackDevice:
    """ETL, perovskite, HTL. ``barrier_etl``, ``barrier_htl``: None for an ohmic contact, else the distance (eV) of the
    metal's Fermi level below the conduction band edge of the adjacent transport layer. ``vacancy_limit``: None for
    Boltzmann vacancies, else the largest vacancy density (the statistics ``F_-1``). ``fixed_charge_etl``,
    ``fixed_charge_htl``: a sheet of fixed charge (elementary charges per cm2, positive or negative) at the ETL/perovskite
    and the perovskite/HTL interface, in Poisson's equation at the interface node (field-effect passivation by charged
    interlayers or interfaces); 0 for none. Interface recombination
    (np - ni^2) / ((p + ni) / v_n + (n + ni) / v_p) with both densities on the perovskite side."""
    etl: StackLayer
    absorber: Perovskite
    htl: StackLayer
    temperature: float = 298.15
    generation: Optional[Callable] = None
    recombination_etl: Optional[InterfaceRecombination] = None
    recombination_htl: Optional[InterfaceRecombination] = None
    barrier_etl: Optional[float] = None
    barrier_htl: Optional[float] = None
    vacancy_limit: Optional[float] = None
    statistics: str = "boltzmann"      # electrons and holes: "boltzmann", "fermi-dirac" or "fermi-dirac-bednarczyk"
    second_species: Optional[MobileIon] = None     # a second mobile ionic species (None: one species, the vacancies)
    fixed_charge_etl: float = 0.0      # fixed charge at the ETL/perovskite interface, elementary charges per cm2 (signed)
    fixed_charge_htl: float = 0.0      # the same at the perovskite/HTL interface

    @classmethod
    def from_device(cls, device, etl_minority_dos, htl_minority_dos):
        """A device of the reduced model (:class:`picaflor.pvk.PVKDevice`) as a stack device. The reduced model's transport
        layer has no minority band in its equations, so its ``other_band_edge`` must be set and the minority carriers'
        effective density of states is given here (cm-3; no default). Interface velocities are mapped from the reduced
        model's form (IonMonger's, with k_E, k_H) to the stack's (both densities on the perovskite side):
        v_n,E / k_E and v_p,H / k_H."""
        from .device import SelectiveContact
        e, h = device.etl, device.htl
        if isinstance(e, SelectiveContact) or isinstance(h, SelectiveContact):
            raise ValueError("PVKStackDevice.from_device: the stack solver needs a transport layer on each side; a "
                             "SelectiveContact has none. Describe the layer with StackLayer.")
        if e.other_band_edge is None or h.other_band_edge is None:
            raise ValueError("PVKStackDevice.from_device: both transport layers need other_band_edge (the stack solver "
                             "has both bands in every layer)")
        etl = StackLayer(e.thickness, e.eps_r, e.band_edge, e.other_band_edge, e.dos, etl_minority_dos, e.doping)
        htl = StackLayer(h.thickness, h.eps_r, h.other_band_edge, h.band_edge, htl_minority_dos, h.dos, -h.doping)
        rl, rr = device.recombination_etl, device.recombination_htl
        rl = None if rl is None else InterfaceRecombination(v_n=rl.v_n / device.kE, v_p=rl.v_p)
        rr = None if rr is None else InterfaceRecombination(v_n=rr.v_n, v_p=rr.v_p / device.kH)
        return cls(etl, device.absorber, htl, temperature=device.temperature, generation=device.generation,
                   recombination_etl=rl, recombination_htl=rr)

    @property
    def Vt(self):
        return K_B * self.temperature

    @property
    def ni(self):
        a = self.absorber
        return float(np.sqrt(a.Nc * a.Nv * np.exp(-(a.Ec - a.Ev) / self.Vt)))

    @property
    def debye_length(self):
        a = self.absorber
        return float(np.sqrt(a.eps_r * EPS_0 * self.Vt / (Q_E * a.vacancy_density)))

    def validity(self):
        return {"lambda": self.debye_length / self.absorber.thickness}

    def skin_j0(self, layer):
        """Saturation current density (A/cm2) of a transport layer taken as a skin: ``layer.j0`` if given; else, for
        a doped layer with a minority mobility, that of a neutral layer between the interface and a metal that is a
        perfect sink, q ni^2 / N (D / L) coth(d / L), L = sqrt(D tau), tau the lifetime or 1 / (B N); else 0."""
        if layer.j0 is not None:
            return float(layer.j0)
        N = abs(layer.doping)
        if N <= 0 or layer.minority_mobility is None:
            return 0.0
        vt = self.Vt
        ni2 = layer.Nc * layer.Nv * np.exp(-(layer.Ec - layer.Ev) / vt)
        D = layer.minority_mobility * vt
        tau = layer.lifetime if layer.lifetime is not None else (1.0 / (layer.radiative * N) if layer.radiative > 0 else np.inf)
        d = layer.thickness
        if not np.isfinite(tau):
            return float(Q_E * ni2 / N * D / d)
        L = np.sqrt(D * tau)
        return float(Q_E * ni2 / N * D / L / np.tanh(d / L))


@dataclass
class StackState:
    V: float
    J: float                       # A/cm2, from the balance q (generation - recombination)
    psi: np.ndarray = field(repr=False)        # V, on PVKStack.x
    vacancies: np.ndarray = field(repr=False)  # cm-3, on the perovskite nodes
    n: np.ndarray = field(repr=False)          # cm-3, perovskite nodes (carrier column)
    p: np.ndarray = field(repr=False)
    level: float = np.nan          # vacancy level (V) of a state of rest
    passes: int = 0                # Gummel passes used
    converged: bool = True
    illumination: float = 1.0
    etl_major: Optional[np.ndarray] = field(repr=False, default=None)   # majority="solved": electrons on ETL nodes 0..i0
    htl_major: Optional[np.ndarray] = field(repr=False, default=None)   # holes on HTL nodes i1..end
    V_terminal: Optional[float] = None     # with an external series resistance: the terminal voltage (V is the cell's)
    ions2: Optional[np.ndarray] = field(repr=False, default=None)       # second species: cm-3, perovskite nodes
    level2: float = np.nan         # level (V) of the second species in a state of rest

    @property
    def _ions(self):
        """The mobile ions as the solver carries them: the vacancies, followed by the second species if there is one."""
        return self.vacancies if self.ions2 is None else np.r_[self.vacancies, self.ions2]


@dataclass
class StackScan:
    V: np.ndarray
    J: np.ndarray                  # total current density, A/cm2
    J_carriers: np.ndarray         # from the balance q (generation - recombination)
    t: np.ndarray
    number: np.ndarray             # mean vacancy density / N0 at every step
    newton: np.ndarray             # Newton iterations of every step
    last: StackState = field(repr=False, default=None)
    states: list = field(repr=False, default_factory=list)     # every state, with keep=True
    kept: list = field(repr=False, default_factory=list)       # the states scan_figures needs (None elsewhere)
    number2: Optional[np.ndarray] = None                       # second species: mean density / its density
    rate: float = np.nan
    start: Optional["StackState"] = field(repr=False, default=None)
    illumination: float = 1.0
    method: str = "bdf2"


class _HalveAgain(Exception):
    """A halved step of a transient failed: the march retries with a shorter step."""


@dataclass
class StackTransient:
    t: np.ndarray                  # s, the output times
    V: np.ndarray                  # V (the protocol's, or the open-circuit voltage found)
    J: np.ndarray                  # total current density, A/cm2
    J_carriers: np.ndarray
    number: np.ndarray             # mean vacancy density / N0
    newton: np.ndarray
    last: StackState = field(repr=False, default=None)
    states: list = field(repr=False, default_factory=list)
    steps: int = 0
    rejected: int = 0
    solves: int = 0
    jumps: np.ndarray = field(repr=False, default=None)    # s, the jumps the march took (listed or found)
    V_terminal: Optional[np.ndarray] = None                # with series_resistance: the terminal voltage V - J R_s
    rate: float = np.nan                                   # V/s, of a scan with series_resistance
    number2: Optional[np.ndarray] = None                   # second species: mean density / its density


def _series(series_resistance):
    Rs = float(series_resistance)
    if not Rs >= 0.0:
        raise ValueError("picaflor.pvk.stack: the series resistance is zero or positive (Ohm cm2)")
    return Rs


class _SeriesLoad:
    """An external series resistance as the load of a march: the current (V - V_T(t)) / R_s that the resistor carries
    when the cell is at V and the terminal at V_T(t)."""

    def __init__(self, Vf, Rs):
        self.Vf, self.Rs = Vf, Rs

    def __call__(self, V, t):
        return (V - float(self.Vf(t))) / self.Rs


@dataclass
class StackEQE:
    """The quantum efficiency of :meth:`PVKStack.eqe`: ``lam`` (nm), ``eqe`` (electrons collected per incident photon),
    ``absorptance`` (the perovskite's, per incident photon), ``collection`` = eqe / absorptance (nan where nothing is
    absorbed), at the cell voltage ``voltage`` under ``bias`` suns of the device's generation with the current
    ``J_bias`` (A/cm2)."""
    lam: np.ndarray
    eqe: np.ndarray
    absorptance: np.ndarray
    collection: np.ndarray
    voltage: float = 0.0
    bias: float = 1.0
    J_bias: float = 0.0
    ions: str = "frozen"


def _bdf2(r):
    """Coefficients (k0, k1, k2) of the second-order backward differentiation formula for a step h after a step
    h / r: h f'(t + h) = k0 f(t + h) + k1 f(t) + k2 f(t - h / r)."""
    return (1.0 + 2.0 * r) / (1.0 + r), -(1.0 + r), r * r / (1.0 + r)


def _tri(ab, rhs, direct=True):
    """Tridiagonal solve of a system in solve_banded's (1, 1) form; LAPACK's dgtsv called directly."""
    if not direct:
        return solve_banded((1, 1), ab, rhs)
    b = rhs if rhs.ndim == 2 else rhs[:, None]
    _, _, _, x, info = lapack.dgtsv(ab[2, :-1], ab[1], ab[0, 1:], b, 1, 1, 1, 1)
    if info != 0:
        raise np.linalg.LinAlgError("dgtsv: singular matrix")
    return x if rhs.ndim == 2 else x[:, 0]


def _dbernoulli(x):
    """B'(x) for B(x) = x / (exp(x) - 1)."""
    x = np.asarray(x, float)
    small = np.abs(x) < 1e-4
    xs = np.where(small, 1.0, x)
    em = np.expm1(xs)
    return np.where(small, -0.5 + x / 6.0, (em - xs * (em + 1.0)) / em ** 2)


class PVKStack:
    def __init__(self, device: PVKStackDevice, nodes=300, layer_nodes=120, tol=1e-6, tol_psi=1e-9, max_passes=80,
                 majority=None, predictor=True, compiled=None, carrier_storage=False):
        """``majority``: None (the default: "solved" when both transport layers have ``majority_mobility``, else "flat"
        with :class:`PVKFlatLayersWarning`), "solved" (each layer's majority density an unknown of the coupled system,
        with continuity and a drift-diffusion flux) or "flat" (each layer's majority carriers at its contact's
        quasi-Fermi level: 15 to 40 % faster per scan step, warned against where it is measured to cost accuracy:
        limitation LP9). ``predictor``: the start of each time step's Newton iteration: True or "quadratic" (the
        default: the quadratic in time through the last three steps), "linear" (the last two), False (the last state,
        its potential shifted by the voltage step). ``compiled``: assemble the coupled system with numba (None: if numba
        imports; True: require it; False: numpy). ``carrier_storage`` (default off): every step in time carries
        dn/dt and dp/dt of the perovskite's carriers and, with ``majority="solved"``, of the layers' majority carriers, so
        that transients resolve the charging of the geometric and chemical capacitance (nanoseconds to microseconds); the
        terminal current of a step is then the perovskite's average of the total current. Off: the carriers follow at
        once, every result as before."""
        if majority not in (None, "flat", "solved"):
            raise ValueError('PVKStack: majority must be None, "flat" or "solved"')
        have = device.etl.majority_mobility is not None and device.htl.majority_mobility is not None
        if majority == "solved" and not have:
            raise ValueError('PVKStack: majority="solved" needs majority_mobility on both transport layers')
        if majority is None:
            majority = "solved" if have else "flat"
            if not have:
                warnings.warn("picaflor.pvk.stack: majority_mobility is not given for both transport layers, so their majority "
                              "carriers are taken at the contacts' quasi-Fermi levels (majority=\"flat\"). That is exact for "
                              "well-conducting doped layers and wrong for undoped or poorly conducting ones (measured: up to "
                              "0.5 points of fill factor and 1.9 % of Jsc). Give majority_mobility to solve them. "
                              "See limitation LP9 on the Limits page of the perovskite part of the picaflor manual.",
                              PVKFlatLayersWarning, stacklevel=2)
        self.majority = majority
        self.predictor = predictor
        self.carrier_storage = bool(carrier_storage)
        #: the perovskite's absorption below its gap, when the generation carries its spectrum (limitation LP32)
        self.subgap = _warn_subgap(device.generation, device.absorber.Ec - device.absorber.Ev)
        self._direct = True                  # LAPACK called directly; False: scipy's solve_banded
        self.compiled = compiled
        self._maj = None
        self.dev = dev = device
        a = dev.absorber
        self.vt = vt = dev.Vt
        self.tol, self.tol_psi, self.max_passes = tol, tol_psi, max_passes
        # the carrier column sees the perovskite alone; its interface law is given both perovskite-side densities
        ld_ions = dev.debye_length                             # grades the perovskite's grid at its two interfaces
        if dev.second_species is not None:                     # two species screen together: the length of both densities
            ld_ions = np.sqrt(a.eps_r * EPS_0 * vt / (Q_E * (a.vacancy_density + dev.second_species.check().density)))
        col = SimpleNamespace(absorber=a, Vt=vt, ni=dev.ni, kE=1.0, kH=1.0, debye_length=ld_ions,
                              generation=dev.generation, recombination_etl=dev.recombination_etl,
                              recombination_htl=dev.recombination_htl, Vbi=0.0)
        # skins: a layer with a given j0 keeps it; one with a minority mobility gets its J0 from the state (_skin_update)
        self._skin_kind = tuple("given" if L.j0 is not None else ("state" if L.minority_mobility is not None else None)
                                for L in (dev.etl, dev.htl))
        self.j0 = [float(L.j0) if L.j0 is not None else 0.0 for L in (dev.etl, dev.htl)]
        ni2 = dev.ni ** 2
        if self._skin_kind[0]:
            col.recombination_etl = _Skin(dev.recombination_etl, self.j0[0] / (Q_E * ni2))
        if self._skin_kind[1]:
            col.recombination_htl = _Skin(dev.recombination_htl, self.j0[1] / (Q_E * ni2))
        self._col = col
        self.carriers = _Column(col, nodes)
        zc = self.carriers.z
        self.layers = (dev.etl, a, dev.htl)
        ld = [np.sqrt(L.eps_r * EPS_0 * vt / (Q_E * max(abs(L.doping), 1e10))) for L in (dev.etl, dev.htl)]
        ge = graded_grid(dev.etl.thickness, layer_nodes, min(ld[0], dev.etl.thickness))
        gh = graded_grid(dev.htl.thickness, layer_nodes, min(ld[1], dev.htl.thickness))
        self.x = np.concatenate((ge[:-1] - dev.etl.thickness, zc, a.thickness + gh[1:]))
        self.i0, self.i1 = len(ge) - 1, len(ge) - 1 + len(zc) - 1                 # the two interface nodes
        n = len(self.x)
        h = np.diff(self.x)
        cell = np.r_[np.zeros(self.i0, int), np.ones(self.i1 - self.i0, int), 2 * np.ones(n - 1 - self.i1, int)]   # layer of each cell
        self.c = EPS_0 * np.array([L.eps_r for L in self.layers])[cell] / h
        # each node's control volume: a left half (in the cell to its left) and a right half
        self.w = np.zeros((3, n))
        for k in range(3):
            self.w[k, 1:] += np.where(cell == k, h / 2, 0.0)
            self.w[k, :-1] += np.where(cell == k, h / 2, 0.0)
        self.Ec = np.array([L.Ec for L in self.layers])
        self.Ev = np.array([L.Ev for L in self.layers])
        self.Nc = np.array([L.Nc for L in self.layers])
        self.Nv = np.array([L.Nv for L in self.layers])
        self.C = np.array([dev.etl.doping, 0.0, dev.htl.doping])
        self.N0 = a.vacancy_density
        self.s2 = dev.second_species.check() if dev.second_species is not None else None
        self.fd = None if dev.statistics == "boltzmann" else Statistics(dev.statistics)
        self._fdtab = compiled_tables(dev.statistics)                  # for the compiled assembly
        self.psi_l = dev.etl.Ec - dev.barrier_etl if dev.barrier_etl is not None else self._neutral(0)
        self.psi_r = dev.htl.Ec - dev.barrier_htl if dev.barrier_htl is not None else self._neutral(2)
        self.sl = slice(self.i0, self.i1 + 1)
        self._np = self.i1 - self.i0 + 1                                 # perovskite nodes
        # the weight of each ion density in the error estimate: its species' mean density
        self._scale_a = self.N0 if self.s2 is None else np.r_[np.full(self._np, self.N0), np.full(self._np, self.s2.density)]
        self._last = None
        self._lay = None
        if self.majority == "flat" and have:
            self._flat_check()
        self._rec = (self._col.recombination_etl, self._col.recombination_htl)
        self._cpl = self._coupling_setup()
        self._qf = (float(getattr(dev, "fixed_charge_etl", 0.0) or 0.0), float(getattr(dev, "fixed_charge_htl", 0.0) or 0.0))
        self._qf_on = self._qf != (0.0, 0.0)

    def flat_indicator(self):
        """``J_gen R0 / kT`` of each transport layer: ``R0 = d / (q mu |N|)`` of the neutral layer (infinite if undoped) and
        J_gen = q times the generation of the perovskite. Above FLAT_LIMIT the flat layers were measured to cost
        accuracy against the full solve; a heuristic calibrated on twelve parameter cases (limitation LP9)."""
        jg = Q_E * float(np.sum(self.carriers.vol * self.carriers.G))
        out = []
        for L in (self.dev.etl, self.dev.htl):
            N = abs(L.doping)
            out.append(jg * L.thickness / (Q_E * L.majority_mobility * N) / self.vt if N > 0 else np.inf)
        return tuple(out)

    def _flat_check(self):
        bad = [(name, r) for name, r in zip(("ETL", "HTL"), self.flat_indicator()) if r > FLAT_LIMIT]
        if bad:
            what = ", ".join(f"{name} J_gen R0 / kT = {r:.2g}" for name, r in bad)
            warnings.warn(f"picaflor.pvk.stack: majority=\"flat\" for a transport layer that does not conduct well enough ({what}; "
                          f"limit {FLAT_LIMIT:g}). Measured on such layers (undoped C60 and PTAA; PCBM with 1e-3 cm2/Vs): "
                          "0.2 to 1.9 % of Jsc, up to 0.8 % of Pmax and 0.5 points of fill factor against the full solve "
                          "(majority=None or \"solved\"), which costs 15 to 40 % more per scan step and nothing at rest. "
                          "See limitation LP9 on the Limits page of the perovskite part of the picaflor manual.",
                          PVKFlatLayersWarning, stacklevel=3)

    # ---- charge
    def _neutral(self, k):
        vt = self.vt
        if self.fd is not None:                                          # Fermi-Dirac
            F = self.fd.F
            f = lambda s: (self.Nv[k] * F((self.Ev[k] - s) / vt) - self.Nc[k] * F((s - self.Ec[k]) / vt) + self.C[k])   # noqa: E731
            return brentq(f, self.Ev[k] - 1.0, self.Ec[k] + 1.0, xtol=1e-14)
        f = lambda s: (self.Nv[k] * np.exp((self.Ev[k] - s) / vt) - self.Nc[k] * np.exp((s - self.Ec[k]) / vt) + self.C[k])
        return brentq(f, self.Ev[k] - 1.0, self.Ec[k] + 1.0, xtol=1e-14)

    def _vacancies(self, psi_p, level):
        """Vacancy density on the perovskite nodes for a level (V), and its derivative with respect to psi."""
        u = (psi_p - level) / self.vt
        lim = self.dev.vacancy_limit
        if lim is None:
            a = self.N0 * np.exp(np.clip(-u, -700.0, 700.0))
            return a, -a / self.vt
        a = lim / (1.0 + np.exp(np.clip(u, -700.0, 700.0)))
        return a, -a * (1.0 - a / lim) / self.vt

    def _ions2(self, psi_p, level2):
        """The second species' density on the perovskite nodes for its level (V), and its derivative with respect to
        psi: N2 exp(-z (psi - level) / Vt), or with a ceiling limit / (1 + exp(z (psi - level) / Vt))."""
        s2 = self.s2
        u = s2.charge * (psi_p - level2) / self.vt
        if s2.limit is None:
            c = s2.density * np.exp(np.clip(-u, -700.0, 700.0))
            return c, -s2.charge * c / self.vt
        c = s2.limit / (1.0 + np.exp(np.clip(u, -700.0, 700.0)))
        return c, -s2.charge * c * (1.0 - c / s2.limit) / self.vt

    def _ions_of(self, ions):
        """The solver's ion array from what :meth:`frozen` is given: an array, or a state (with a second species the
        state, or its two densities one after the other)."""
        if isinstance(ions, StackState):
            return ions._ions
        ions = np.asarray(ions, float)
        if self.s2 is not None and ions.shape != (2 * self._np,):
            raise ValueError("picaflor.pvk.stack: with a second ionic species pass the state whose ions are held (or its "
                             "two densities one after the other), not the vacancies alone")
        return ions

    def _split(self, a):
        """The solver's ion array as (vacancies, second species or None)."""
        if self.s2 is None:
            return a, None
        return a[:self._np], a[self._np:]

    def _ions_kw(self, a):
        """The ion fields of a StackState from the solver's ion array."""
        if self.s2 is None:
            return {"vacancies": a}
        return {"vacancies": a[:self._np], "ions2": a[self._np:]}

    def _ion_charge(self, a):
        """a + z2 (c - N2) of the solver's ion array (what :meth:`_rho` takes as the vacancy density); the vacancies
        themselves when there is one species."""
        if self.s2 is None:
            return a
        return a[:self._np] + self.s2.charge * (a[self._np:] - self.s2.density)

    def _number2(self, c):
        """Mean density of the second species over the perovskite / its density (trapezoid, as :meth:`_number`)."""
        z = self.x[self.sl]
        return float(np.sum(0.5 * (c[1:] + c[:-1]) * np.diff(z)) / (z[-1] - z[0]) / self.s2.density)

    def _rho(self, psi, V, vac, carriers, major=None):
        """Charge of each node's control volume / q (cm-2) and its derivative with respect to psi. ``vac``: (a, da/dpsi)
        on the perovskite nodes; ``carriers``: None (flat quasi-Fermi levels 0 and V in the perovskite too) or (n, p,
        psi_ref) on the perovskite nodes (Gummel: fixed quasi-Fermi levels around psi_ref)."""
        vt = self.vt
        F = np.zeros_like(psi)
        D = np.zeros_like(psi)
        for k in (0, 1, 2):
            n = self.Nc[k] * np.exp(np.minimum((psi - self.Ec[k]) / vt, 300.0))
            p = self.Nv[k] * np.exp(np.minimum((V - psi + self.Ev[k]) / vt, 300.0))
            if self.fd is not None and k != 1:                           # Fermi-Dirac closed forms
                fn, dfn = self.fd.density((psi - self.Ec[k]) / vt)
                fp, dfp = self.fd.density((V - psi + self.Ev[k]) / vt)
                n, p = self.Nc[k] * fn, self.Nv[k] * fp
            if major is not None and k == 0:
                n = n.copy()
                n[:self.i0 + 1] = major[0]
            if major is not None and k == 2:
                p = p.copy()
                p[self.i1:] = major[1]
            rho, d = p - n + self.C[k], -(p + n) / vt
            if self.fd is not None and k != 1:
                d = -(self.Nv[k] * dfp + self.Nc[k] * dfn) / vt
            if k == 1:
                sl = self.sl
                if carriers is not None:
                    e = np.clip((psi[sl] - carriers[2]) / vt, -40.0, 40.0)
                    nn, pp = carriers[0] * np.exp(e), carriers[1] * np.exp(-e)
                    rho[sl], d[sl] = pp - nn, -(pp + nn) / vt
                rho[sl] += vac[0] - self.N0
                d[sl] += vac[1]
            F += self.w[k] * rho
            D += self.w[k] * d
        if self._qf_on:                                          # the fixed charge sheets at the interface nodes
            F[self.i0] += self._qf[0]
            F[self.i1] += self._qf[1]
        return F, D

    def _poisson(self, V, psi, vac_of, carriers):
        """Newton on Poisson's equation. ``vac_of(psi_p)`` returns (a, da/dpsi) on the perovskite nodes."""
        c, n, vt = self.c, len(self.x), self.vt
        psi = psi.copy()
        psi[0], psi[-1] = self.psi_l, self.psi_r + V
        for it in range(300):
            F, D = self._rho(psi, V, vac_of(psi[self.sl]), carriers)
            F, D = Q_E * F, Q_E * D
            F[1:-1] += c[1:] * (psi[2:] - psi[1:-1]) - c[:-1] * (psi[1:-1] - psi[:-2])
            ab = np.zeros((3, n))
            ab[1, 1:-1] = D[1:-1] - c[1:] - c[:-1]
            ab[0, 2:] = c[1:]
            ab[2, :-2] = c[:-1]
            ab[1, 0] = ab[1, -1] = 1.0
            F[0] = F[-1] = 0.0
            dpsi = _tri(ab, -F, self._direct)
            m = np.max(np.abs(dpsi))
            psi += dpsi * (min(1.0, 2.0 * vt / m) if (m > 0 and it < 250) else 1.0)
            if m < 1e-12:
                return psi
        raise PVKSolveError("picaflor.pvk.stack: Poisson's equation did not converge. "
                            "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")

    def _number(self, a):
        """Mean vacancy density over the perovskite / N0."""
        z = self.x[self.sl]
        return float(np.sum(0.5 * (a[1:] + a[:-1]) * np.diff(z)) / (z[-1] - z[0]) / self.N0)

    def _rest(self, V, psi, level, carriers):
        """psi and the vacancy level that conserves the vacancy number: Newton on both together (the level borders the
        tridiagonal system), with the bracketing search of :meth:`_rest_bracket` as the fall-back."""
        c, n, vt, sl = self.c, len(self.x), self.vt, self.sl
        wp = self.w[1][sl]
        b = self.x[self.i1] - self.x[self.i0]
        psi0, level0 = psi, level
        psi = psi.copy()
        psi[0], psi[-1] = self.psi_l, self.psi_r + V
        for it in range(80):
            a, da = self._vacancies(psi[sl], level)
            F, D = self._rho(psi, V, (a, da), carriers)
            F, D = Q_E * F, Q_E * D
            F[1:-1] += c[1:] * (psi[2:] - psi[1:-1]) - c[:-1] * (psi[1:-1] - psi[:-2])
            ab = np.zeros((3, n))
            ab[1, 1:-1] = D[1:-1] - c[1:] - c[:-1]
            ab[0, 2:] = c[1:]
            ab[2, :-2] = c[:-1]
            ab[1, 0] = ab[1, -1] = 1.0
            F[0] = F[-1] = 0.0
            col = np.zeros(n)                                   # dF / dlevel
            col[sl] = -Q_E * wp * da
            col[0] = col[-1] = 0.0
            x = _tri(ab, np.c_[-F, -col], self._direct)
            g = np.sum(wp * a) / (b * self.N0) - 1.0
            row = wp * da / (b * self.N0)                       # dg / dpsi; dg / dlevel = -sum(row)
            den = -np.sum(row) + np.sum(row * x[sl, 1])
            if not np.isfinite(den) or den == 0.0:
                break
            dl = -(g + np.sum(row * x[sl, 0])) / den
            dpsi = x[:, 0] + x[:, 1] * dl
            m = max(np.max(np.abs(dpsi)), abs(dl))
            if not np.isfinite(m):
                break
            f = min(1.0, 2.0 * vt / m) if m > 0 else 1.0
            psi += f * dpsi
            level += f * dl
            if m < 1e-12:
                return psi, level
        return self._rest_bracket(V, psi0, level0, carriers)

    def _level2_start(self, psi_p):
        """The second species' level that gives its number on a given potential."""
        f = lambda lv: self._number2(self._ions2(psi_p, lv)[0]) - 1.0                       # noqa: E731
        sg = self.s2.charge                                    # the number rises with the level for +1, falls for -1
        lo, hi = float(np.min(psi_p)) - 1.0, float(np.max(psi_p)) + 1.0
        for _ in range(60):
            if f(lo) * sg < 0:
                break
            lo -= 1.0
        for _ in range(60):
            if f(hi) * sg > 0:
                break
            hi += 1.0
        return brentq(f, lo, hi, xtol=1e-13, rtol=1e-15)

    def _rest2(self, V, psi, level, level2, carriers):
        """As :meth:`_rest` with a second ionic species: psi and the two levels that conserve each species' number,
        Newton on the three together (the two levels border the tridiagonal system). Without a second level the start
        is the solution with the first species alone and the level that gives the second its number on that
        potential; if the iteration from there fails, the second species' density is raised to its value in steps."""
        if level2 is None:
            psi, level = self._rest(V, psi, level, carriers)
            level2 = self._level2_start(psi[self.sl])
        try:
            return self._rest2_newton(V, psi, level, level2, carriers, 1.0)
        except PVKSolveError:
            pass
        ps, l1 = self._rest(V, psi, level, carriers)
        l2 = self._level2_start(ps[self.sl])
        th, step = 0.0, 1e-3
        while th < 1.0:
            t1 = min(1.0, th + step)
            try:
                ps, l1, l2 = self._rest2_newton(V, ps, l1, l2, carriers, t1)
                th, step = t1, step * 4.0
            except PVKSolveError:
                step *= 0.25
                if step < 1e-9:
                    raise
        return ps, l1, l2

    def _rest2_newton(self, V, psi, level, level2, carriers, theta):
        """Newton of :meth:`_rest2`; ``theta``: the fraction of the second species' charge taken (1: all of it)."""
        c, n, vt, sl = self.c, len(self.x), self.vt, self.sl
        wp = self.w[1][sl]
        b = self.x[self.i1] - self.x[self.i0]
        z2, N2 = theta * self.s2.charge, self.s2.density
        psi = psi.copy()
        psi[0], psi[-1] = self.psi_l, self.psi_r + V
        for it in range(120):
            a, da = self._vacancies(psi[sl], level)
            c2, dc = self._ions2(psi[sl], level2)
            F, D = self._rho(psi, V, (a + z2 * (c2 - N2), da + z2 * dc), carriers)
            F, D = Q_E * F, Q_E * D
            F[1:-1] += c[1:] * (psi[2:] - psi[1:-1]) - c[:-1] * (psi[1:-1] - psi[:-2])
            ab = np.zeros((3, n))
            ab[1, 1:-1] = D[1:-1] - c[1:] - c[:-1]
            ab[0, 2:] = c[1:]
            ab[2, :-2] = c[:-1]
            ab[1, 0] = ab[1, -1] = 1.0
            F[0] = F[-1] = 0.0
            col = np.zeros((n, 2))                              # dF / d level, dF / d level2
            col[sl, 0] = -Q_E * wp * da
            col[sl, 1] = -Q_E * wp * z2 * dc
            col[0] = col[-1] = 0.0
            x = _tri(ab, np.c_[-F, -col], self._direct)
            g = np.array([np.sum(wp * a) / (b * self.N0) - 1.0, np.sum(wp * c2) / (b * N2) - 1.0])
            row = np.array([wp * da / (b * self.N0), wp * dc / (b * N2)])        # dg / dpsi; dg_k / dlevel_k = -sum(row_k)
            A = row @ x[sl, 1:] - np.diag(np.sum(row, axis=1))
            try:
                dl = np.linalg.solve(A, -(g + row @ x[sl, 0]))
            except np.linalg.LinAlgError:
                break
            dpsi = x[:, 0] + x[:, 1:] @ dl
            m = max(np.max(np.abs(dpsi)), float(np.max(np.abs(dl))))
            if not np.isfinite(m):
                break
            f = min(1.0, 2.0 * vt / m) if m > 0 else 1.0
            psi += f * dpsi
            level += f * dl[0]
            level2 += f * dl[1]
            if m < 1e-12:
                return psi, level, level2
        raise PVKSolveError("picaflor.pvk.stack: the state at rest with two ionic species did not converge. "
                            "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")

    def _rest_bracket(self, V, psi, level, carriers):
        box = {"psi": psi}

        def res(lv):
            box["psi"] = self._poisson(V, box["psi"], lambda q: self._vacancies(q, lv), carriers)
            return self._number(self._vacancies(box["psi"][self.sl], lv)[0]) - 1.0
        lo, hi = level - 0.02, level + 0.02
        flo, fhi = res(lo), res(hi)
        while flo > 0:
            hi, fhi = lo, flo
            lo -= 0.1
            flo = res(lo)
        while fhi < 0:
            lo, flo = hi, fhi
            hi += 0.1
            fhi = res(hi)
        level = brentq(res, lo, hi, xtol=1e-13, rtol=1e-15)
        return self._poisson(V, box["psi"], lambda q: self._vacancies(q, level), carriers), level

    # ---- skins
    def _skin_j0(self, k, psi, V, major=None):
        """J0 (A/cm2) of transport layer k (0 ETL, 2 HTL) for the potential of a state: the minority carriers'
        drift-diffusion equation in the layer, with their recombination there (radiative with the majority density of
        the state, or the lifetime) and the metal as a perfect sink, solved for a unit excess at the interface
        (Scharfetter-Gummel on the layer's nodes; linear, one tridiagonal solve)."""
        L, vt = self.layers[k], self.vt
        if k == 0:
            x, ps = -self.x[self.i0::-1], psi[self.i0::-1]                # from the interface to the metal
            eq = self.Nv[0] * np.exp((self.Ev[0] - ps) / vt)             # holes at the ETL's level, 0
            maj = self.Nc[0] * np.exp((ps - self.Ec[0]) / vt)
            d = -np.diff(ps) / vt
            if major is not None:                                        # majority="solved": the layer's own level
                maj = major[0][::-1]
                eq = self.Nc[0] * self.Nv[0] * np.exp(-(self.Ec[0] - self.Ev[0]) / vt) / maj
        else:
            x, ps = self.x[self.i1:], psi[self.i1:]
            eq = self.Nc[2] * np.exp((ps - V - self.Ec[2]) / vt)         # electrons at the HTL's level, V
            maj = self.Nv[2] * np.exp((V - ps + self.Ev[2]) / vt)
            d = np.diff(ps) / vt
            if major is not None:
                maj = major[1]
                eq = self.Nc[2] * self.Nv[2] * np.exp(-(self.Ec[2] - self.Ev[2]) / vt) / maj
        if self.fd is not None:
            # Fermi-Dirac: the majority density of a flat layer by F_1/2, and the minority density in
            # equilibrium with a degenerate majority smaller by gamma = exp(-mu) of the majority carriers; the minority
            # carriers themselves stay non-degenerate (Boltzmann transport)
            Nmaj = self.Nc[0] if k == 0 else self.Nv[2]
            if major is None:
                maj = Nmaj * self.fd.F((ps - self.Ec[0]) / vt if k == 0 else (V - ps + self.Ev[2]) / vt)
            else:
                eq = eq * np.exp(-self._fdmu(np.log(maj / Nmaj))[0])
        h = np.diff(x)
        D = L.minority_mobility * vt
        rate = np.full(len(x), 1.0 / L.lifetime) if L.lifetime is not None else L.radiative * maj
        vol = np.zeros(len(x))
        vol[:-1] += h / 2
        vol[1:] += h / 2
        cf = D / h
        up, dn = cf * bernoulli(d), cf * bernoulli(-d)                   # flux_(i+1/2) = -(up m_(i+1) - dn m_i)
        n = len(x)
        ab = np.zeros((3, n))
        rhs = np.zeros(n)
        ab[1, 1:-1] = dn[1:] + up[:-1] + vol[1:-1] * rate[1:-1]
        ab[0, 2:] = -up[1:]
        ab[2, :-2] = -dn[:-1]
        ab[1, 0] = ab[1, -1] = 1.0
        rhs[0] = eq[0]
        m = _tri(ab, rhs, self._direct)
        loss = -(up[0] * m[1] - dn[0] * m[0]) + vol[0] * rate[0] * m[0]  # per unit of exp(dE_F / kT) - 1
        return float(Q_E * loss)

    def _skin_update(self, psi, V, major=None):
        ni2 = self.dev.ni ** 2
        for side, k in ((0, 0), (1, 2)):
            if self._skin_kind[side] == "state":
                self.j0[side] = self._skin_j0(k, psi, V, major)
                self._rec[side].coeff = self.j0[side] / (Q_E * ni2)

    # ---- carriers
    def _column(self, V, psi, guess):
        self._skin_update(psi, V)
        vt, a = self.vt, self.dev.absorber
        ps = psi[self.sl]
        nL = a.Nc * np.exp((ps[0] - a.Ec) / vt)
        pR = a.Nv * np.exp((V - ps[-1] + a.Ev) / vt)
        prob = {"phi": ps - ps[0], "phi0": ps - ps[0], "nL": nL, "pR": pR, "nsL": nL, "psR": pR, "fL": 1.0, "fR": 1.0}
        return self.carriers.solve(prob, guess=guess)

    def _iterate(self, V, psi, solve_psi, illumination):
        """Gummel iteration between ``solve_psi(psi, carriers)`` and the carrier column."""
        self.carriers.gscale = illumination
        guess = self._last
        psi = solve_psi(psi, None if guess is None else (guess[0], guess[1], guess[2]))
        sol = self._column(V, psi, None if guess is None else guess[:2])
        scale = Q_E * float(np.sum(self.carriers.vol * self.carriers.G)) * 1e-3 + 1e-12
        J, ok, it = sol.J, False, 0
        for it in range(1, self.max_passes + 1):
            ref = psi[self.sl].copy()
            psi = solve_psi(psi, (sol.n, sol.p, ref))
            sol = self._column(V, psi, (sol.n, sol.p))
            if abs(sol.J - J) <= self.tol * max(abs(sol.J), scale) and np.max(np.abs(psi[self.sl] - ref)) < self.tol_psi:
                ok = True
                break
            J = sol.J
        self._last = (sol.n, sol.p, psi[self.sl].copy())
        return psi, sol, it, ok

    def _start(self, V):
        return np.interp(self.x, [self.x[0], self.x[-1]], [self.psi_l, self.psi_r + V])

    # ---- states
    def rest(self, V, illumination=1.0, start=None, series_resistance=None):
        """The state with the ions at rest at voltage V (the stabilised point). ``series_resistance`` (Ohm cm2): an
        external series resistance R_s; V is then the terminal voltage and the state returned is the cell's at its own
        voltage V_cell, the root of V_cell - J(V_cell) R_s = V (its ``V`` is V_cell, its ``V_terminal`` is V)."""
        if series_resistance is not None:
            return self._rest_series(float(V), illumination, start, _series(series_resistance))
        try:
            return self._rest_one(V, illumination, start)
        except PVKSolveError as first:
            return self._rest_continued(float(V), illumination, start, first)

    def _rest_one(self, V, illumination, start):
        if self.majority == "solved" or self.fd is not None:
            return self._rest_solved(V, illumination, start)
        return self._rest_flat(V, illumination, start)

    def _rest_continued(self, V, illumination, start, first):
        """The state at rest at V when the solve from ``start`` (or from the solver's own start) failed: reached in
        voltage steps from a state at rest that does solve (``start``, else 0 V), each from the one before; the step
        starts at 0.25 V, is halved when a solve fails and grows again by half after a success. Far in reverse bias (or
        far in forward bias) the solver's own start is too far from the solution; the state at rest itself does not
        depend on the path. Raises the first error if a step below 1 mV fails."""
        try:
            st = start if start is not None else self._rest_one(0.0, illumination, None)
        except PVKSolveError:
            raise first
        v, h = float(st.V), 0.25
        while abs(V - v) > 1e-12:
            vn = V if abs(V - v) <= h else v + np.sign(V - v) * h
            try:
                st = self._rest_one(vn, illumination, st)
                v, h = float(vn), min(1.5 * h, 0.5)
            except PVKSolveError:
                h *= 0.5
                if h < 1e-3:
                    raise first
        return st

    def _solved_state(self, V, r, illumination, level=np.nan):
        psi, a, n, p, it, Jc, _ = r
        mj = self._maj_full if self.majority == "solved" else (None, None)
        if self.s2 is not None:
            return StackState(V=V, J=Jc, psi=psi, n=n, p=p, level=level, passes=it, illumination=illumination,
                              etl_major=mj[0], htl_major=mj[1], level2=self._level2 if np.isfinite(level) else np.nan,
                              **self._ions_kw(a))
        return StackState(V=V, J=Jc, psi=psi, vacancies=a, n=n, p=p, level=level, passes=it, illumination=illumination,
                          etl_major=mj[0], htl_major=mj[1])

    def _rest_solved(self, V, illumination, start):
        """majority="solved": the state at rest by the coupled iteration with the vacancies in equilibrium among
        themselves (their level an unknown fixed by their number), from ``start`` if it is a solved state, else from
        the flat solver's state at rest."""
        self.carriers.gscale = illumination
        ramp = (self.x - self.x[0]) / (self.x[-1] - self.x[0])
        usable = start is not None and (start.etl_major is not None or self.majority == "flat") and np.isfinite(start.level)
        if usable:
            r = self._coupled(V, start.psi + ramp * (V - start.V), start._ions, start.n, start.p,
                              maj=self._major_of(start), level=start.level + (V - start.V) * 0.0, level2=start.level2)
            if r is not None:
                return self._solved_state(V, r, illumination, self._level)
        flat = self._rest_flat(V, illumination, None if usable else start)
        self.carriers.gscale = illumination
        r = self._coupled(V, flat.psi, flat._ions, flat.n, flat.p, maj=self._major_start(V, flat.psi), level=flat.level,
                          level2=flat.level2)
        if r is None:
            raise PVKSolveError(f"picaflor.pvk.stack: the state at rest at {V:.4f} V with the layers' majority carriers did not converge. "
                                "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
        return self._solved_state(V, r, illumination, self._level)

    def _rest_flat(self, V, illumination=1.0, start=None):
        if start is None:
            psi, level = self._start(V), 0.5 * (self.psi_l + self.psi_r + V)
            self._last = None
        else:
            psi = start.psi + (self.x - self.x[0]) / (self.x[-1] - self.x[0]) * (V - start.V)
            level = start.level
        box = {"level": level}
        if self.s2 is not None:
            box["level2"] = None if (start is None or not np.isfinite(start.level2)) else start.level2

            def solve_psi2(psi, carriers):
                psi, box["level"], box["level2"] = self._rest2(V, psi, box["level"], box["level2"], carriers)
                return psi
            psi, sol, it, ok = self._iterate(V, psi, solve_psi2, illumination)
            a = self._vacancies(psi[self.sl], box["level"])[0]
            c2 = self._ions2(psi[self.sl], box["level2"])[0]
            return StackState(V=V, J=sol.J, psi=psi, vacancies=a, n=sol.n, p=sol.p, level=box["level"], passes=it,
                              converged=ok, illumination=illumination, ions2=c2, level2=box["level2"])

        def solve_psi(psi, carriers):
            psi, box["level"] = self._rest(V, psi, box["level"], carriers)
            return psi
        psi, sol, it, ok = self._iterate(V, psi, solve_psi, illumination)
        a = self._vacancies(psi[self.sl], box["level"])[0]
        return StackState(V=V, J=sol.J, psi=psi, vacancies=a, n=sol.n, p=sol.p, level=box["level"], passes=it,
                          converged=ok, illumination=illumination)

    def frozen(self, V, vacancies, illumination=1.0, start=None):
        """The state at voltage V with the vacancy profile held (ions frozen)."""
        if self.majority == "solved" or self.fd is not None:
            aa = self._ions_of(vacancies)
            ramp = (self.x - self.x[0]) / (self.x[-1] - self.x[0])
            self.carriers.gscale = illumination
            if start is not None and (start.etl_major is not None or self.majority == "flat"):
                r = self._coupled(V, start.psi + ramp * (V - start.V), aa, start.n, start.p, a_old=aa, maj=self._major_of(start))
                if r is not None:
                    return self._solved_state(V, r, illumination)
            fl = self._frozen_flat(V, aa, illumination, None)
            self.carriers.gscale = illumination
            r = self._coupled(V, fl.psi, aa, fl.n, fl.p, a_old=aa, maj=self._major_start(V, fl.psi))
            if r is None:
                raise PVKSolveError(f"picaflor.pvk.stack: the frozen state at {V:.4f} V with the layers' majority carriers did not converge. "
                                    "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
            return self._solved_state(V, r, illumination)
        return self._frozen_flat(V, vacancies, illumination, start)

    def _frozen_flat(self, V, vacancies, illumination=1.0, start=None):
        ions = self._ions_of(vacancies)
        vac = (self._ion_charge(ions), np.zeros(self.i1 - self.i0 + 1))
        if start is None:
            psi = self._start(V)
            self._last = None
        else:
            psi = start.psi + (self.x - self.x[0]) / (self.x[-1] - self.x[0]) * (V - start.V)
        psi, sol, it, ok = self._iterate(V, psi, lambda q, c: self._poisson(V, q, lambda _: vac, c), illumination)
        if self.s2 is not None:
            return StackState(V=V, J=sol.J, psi=psi, n=sol.n, p=sol.p, passes=it, converged=ok, illumination=illumination,
                              **self._ions_kw(ions))
        return StackState(V=V, J=sol.J, psi=psi, vacancies=vac[0], n=sol.n, p=sol.p, passes=it, converged=ok,
                          illumination=illumination)

    def equilibrium(self):
        return self.rest(0.0, illumination=0.0)

    def _rest_series(self, VT, illumination, start, Rs):
        from scipy.optimize import brentq
        st0 = self.rest(VT, illumination, start=start)
        st0.V_terminal = VT
        if Rs == 0.0 or st0.J == 0.0:
            return st0
        box = {"st": st0}

        def f(V):
            box["st"] = self.rest(float(V), illumination, start=box["st"])
            return V - box["st"].J * Rs - VT
        # J falls with V: the root lies between V_T and V_T + J(V_T) R_s
        Vc = brentq(f, VT, VT + st0.J * Rs, xtol=1e-13, rtol=8.9e-16) if abs(st0.J * Rs) > 1e-13 else VT
        st = self.rest(float(Vc), illumination, start=box["st"])
        st.V_terminal = VT
        return st

    def stabilised_iv(self, voltages, illumination=1.0, series_resistance=None):
        """The states at rest at ``voltages``; with ``series_resistance`` (Ohm cm2) these are terminal voltages
        (:meth:`rest`)."""
        out, st = [], None
        for V in voltages:
            st = self.rest(float(V), illumination, start=st, series_resistance=series_resistance)
            out.append(st)
        return out

    def frozen_iv(self, voltages, vacancies, illumination=1.0):
        out, st = [], None
        for V in voltages:
            st = self.frozen(float(V), vacancies, illumination, start=st)
            out.append(st)
        return out

    # ---- all unknowns together: potential, vacancies and carriers
    def _layout(self):
        """Index arrays of the coupled system: psi on every node, and ln a, ln n, ln p after psi on the perovskite nodes;
        seven bands on each side. Built once."""
        if getattr(self, "_lay", None) is not None:
            return self._lay
        if self.majority == "solved":
            return self._layout_solved()
        nn_, i0, N = len(self.x), self.i0, self.i1 - self.i0
        per, kb = (4, 7) if self.s2 is None else (5, 9)        # a second ionic species: a fifth unknown, nine bands
        every = np.empty(nn_, int)
        every[:i0] = np.arange(i0)
        every[i0:self.i1 + 1] = i0 + per * np.arange(N + 1)
        every[self.i1 + 1:] = i0 + per * (N + 1) + np.arange(nn_ - self.i1 - 1)
        M = nn_ + (per - 1) * (N + 1)
        ip = every[self.sl]
        r = np.arange(M)[:, None]
        cgat = r + np.arange(-kb, kb + 1)[None, :]              # the columns of each row
        valid = (cgat >= 0) & (cgat < M)
        cgat = np.clip(cgat, 0, M - 1)
        rgat = kb + r - cgat                                    # band row of each (row, column)
        rows = np.clip(np.arange(2 * kb + 1)[:, None] - kb + np.arange(M)[None, :], 0, M - 1)     # row of each band entry
        self._lay = SimpleNamespace(every=every, M=M, ip=ip, iv=ip + 1, iu=ip + 2, iw=ip + 3, rgat=rgat, cgat=cgat,
                                    valid=valid, rows=rows, kb=kb, ic=None if self.s2 is None else ip + 4)
        return self._lay

    def _layout_solved(self):
        """As :meth:`_layout` with a second unknown, ln of the majority density, on every transport-layer node; the two
        interface nodes keep the perovskite's four (their majority density is tied to the perovskite's ln n, ln p)."""
        nn_, i0, i1, N = len(self.x), self.i0, self.i1, self.i1 - self.i0
        nh = nn_ - i1 - 1
        per, kb = (4, 7) if self.s2 is None else (5, 9)
        every = np.empty(nn_, int)
        every[:i0] = 2 * np.arange(i0)
        s0 = 2 * i0
        every[i0:i1 + 1] = s0 + per * np.arange(N + 1)
        s1 = s0 + per * (N + 1)
        every[i1 + 1:] = s1 + 2 * np.arange(nh)
        M = s1 + 2 * nh
        ip = every[self.sl]
        r = np.arange(M)[:, None]
        cgat = r + np.arange(-kb, kb + 1)[None, :]
        valid = (cgat >= 0) & (cgat < M)
        cgat = np.clip(cgat, 0, M - 1)
        rgat = kb + r - cgat
        rows = np.clip(np.arange(2 * kb + 1)[:, None] - kb + np.arange(M)[None, :], 0, M - 1)
        majE = np.r_[2 * np.arange(i0) + 1, ip[0] + 2]                   # ETL nodes 0 .. i0 (the last: ln n of the perovskite)
        majH = np.r_[ip[-1] + 3, s1 + 2 * np.arange(nh) + 1]              # HTL nodes i1 .. end (the first: ln p)
        self._lay = SimpleNamespace(every=every, M=M, ip=ip, iv=ip + 1, iu=ip + 2, iw=ip + 3, rgat=rgat, cgat=cgat,
                                    valid=valid, rows=rows, majE=majE, majH=majH, kb=kb,
                                    ic=None if self.s2 is None else ip + 4)
        return self._lay

    def _major_start(self, V, psi):
        """ln of the majority densities on the free transport-layer nodes at the contacts' quasi-Fermi levels."""
        vt = self.vt
        lE = np.log(self.Nc[0]) + (psi[:self.i0] - self.Ec[0]) / vt
        lH = np.log(self.Nv[2]) + (V - psi[self.i1 + 1:] + self.Ev[2]) / vt
        return lE, lH

    @staticmethod
    def _major_of(st):
        return None if st is None or st.etl_major is None else (np.log(st.etl_major[:-1]), np.log(st.htl_major[1:]))

    def _full_major(self, n0, pN, maj):
        """The layers' majority densities on all their nodes (the shared nodes from the perovskite's n, p there)."""
        ab_, vt = self.dev.absorber, self.vt
        if self.fd is None:
            nl = np.exp(np.log(self.Nc[0] / ab_.Nc) - (self.Ec[0] - ab_.Ec) / vt) * n0
            pf = np.exp(np.log(self.Nv[2] / ab_.Nv) + (self.Ev[2] - ab_.Ev) / vt) * pN
        else:
            nl, pf = self._shared_fd(np.log(n0), np.log(pN))
        return np.r_[np.exp(maj[0]), nl], np.r_[pf, np.exp(maj[1])]

    def _stored(self, n, p, maj=None, full=None):
        """The stored numbers of carriers of each balance row (cm-2): vol n and vol p on the perovskite's nodes
        (the shared nodes with the layer's half cell), and with majority="solved" the layers' majority carriers times
        their node volumes. ``maj``: the layers' ln densities on their free nodes, or ``full``: their densities on all
        nodes."""
        vol = self.carriers.vol
        Sn, Sp = vol * n, vol * p
        if self.majority != "solved":
            return Sn, Sp, np.zeros(1), np.zeros(1)
        nE, pH = full if full is not None else self._full_major(n[0], p[-1], maj)
        SE, SH = self.w[0][:self.i0 + 1] * nE, self.w[2][self.i1:] * pH
        Sn = Sn.copy()
        Sp = Sp.copy()
        Sn[0] += SE[-1]
        Sp[-1] += SH[0]
        return Sn, Sp, SE, SH

    def _stored_state(self, st):
        return self._stored(st.n, st.p, full=(st.etl_major, st.htl_major) if self.majority == "solved" else None)

    def _storage_mass(self, st):
        """d S / d x on the diagonal of the coupled system (M values): the carriers' storage of a state for the
        small-signal impedance."""
        lay = self._layout()
        out = np.zeros(lay.M)
        vol, N = self.carriers.vol, self.i1 - self.i0
        Sn, Sp = vol * st.n, vol * st.p
        if self.majority == "solved":
            nE, pH = st.etl_major, st.htl_major
            volE, volH = self.w[0][:self.i0 + 1], self.w[2][self.i1:]
            fE = fH = 1.0
            if self.fd is not None:                            # d ln n_layer / d ln n of the shared nodes
                u0, wN, dl = np.log(st.n[0]), np.log(st.p[-1]), 1e-6
                fE = (np.log(self._shared_fd(u0 + dl, wN)[0]) - np.log(self._shared_fd(u0 - dl, wN)[0])) / (2 * dl)
                fH = (np.log(self._shared_fd(u0, wN + dl)[1]) - np.log(self._shared_fd(u0, wN - dl)[1])) / (2 * dl)
            Sn, Sp = Sn.copy(), Sp.copy()
            Sn[0] += volE[-1] * nE[-1] * fE
            Sp[N] += volH[0] * pH[0] * fH
            out[lay.majE[1:self.i0]] = (volE * nE)[1:self.i0]
            out[lay.majH[1:-1]] = (volH * pH)[1:-1]
            out[lay.iu], out[lay.iw] = Sn, Sp
        else:
            out[lay.iu[1:]], out[lay.iw[:-1]] = Sn[1:], Sp[:-1]
        return out

    def _flux_current(self, psi, n, p):
        """(q / b) sum over the perovskite's cells of h (F_p - F_n): the carriers' part of the perovskite's average of
        the total current (A/cm2, positive when the cell delivers power)."""
        ab_, vt = self.dev.absorber, self.vt
        h = self.carriers.h
        d = np.diff(psi[self.sl]) / vt
        qn = qp = d
        if self.fd is not None:
            mun = self._fdmu(np.log(n / ab_.Nc))[0]
            mup = self._fdmu(np.log(p / ab_.Nv))[0]
            qn, qp = d - np.diff(mun), d + np.diff(mup)
        Fn = -(ab_.Dn / h) * (bernoulli(qn) * n[1:] - bernoulli(-qn) * n[:-1])
        Fp = -(ab_.Dp / h) * (bernoulli(-qp) * p[1:] - bernoulli(qp) * p[:-1])
        return Q_E * float(np.sum(h * (Fp - Fn))) / ab_.thickness

    def _band(self, M):
        """The band array of the coupled system in LAPACK's layout (7 + 7 bands and 7 rows for the fill of the LU), kept
        between iterations and zeroed for each."""
        AB = getattr(self, "_AB", None)
        rows = 22 if self.s2 is None else 28                   # 3 kb + 1
        if AB is None or AB.shape != (rows, M):
            AB = self._AB = np.zeros((rows, M), order="F")
        else:
            AB.fill(0.0)
        return AB

    # ---- Fermi-Dirac statistics
    def _fdmu(self, l):
        """mu and dmu/dl of ln(n / N) (an array): by the compiled functions on the compiled path (equal to
        ``Statistics.mu`` within 3e-15), else by ``Statistics.mu``."""
        if self._kernel() is not None:
            from . import _kernels                                       # imported once (cached by Python)
            return _kernels.fd_mu_arr(self._fdtab[0], np.ascontiguousarray(np.atleast_1d(np.asarray(l, float))), *self._fdtab[1:])
        return self.fd.mu(l)

    def _shared_fd(self, u0, wN):
        """The ETL's electron and the HTL's hole density at the shared nodes for the perovskite's ln n, ln p there (equal
        quasi-Fermi levels)."""
        fd, vt, ab_ = self.fd, self.vt, self.dev.absorber
        lnNc, lnNv = np.log(ab_.Nc), np.log(ab_.Nv)
        mun = float(np.ravel(self._fdmu(u0 - lnNc)[0])[0])
        mup = float(np.ravel(self._fdmu(wN - lnNv)[0])[0])
        eE = u0 - lnNc + mun - (self.Ec[0] - ab_.Ec) / vt
        eH = wN - lnNv + mup + (self.Ev[2] - ab_.Ev) / vt
        return float(self.Nc[0] * fd.F(eE)), float(self.Nv[2] * fd.F(eH))

    def radiative_current(self, n, p, weight=None):
        """q int B (n p - n_i^2 gamma_n gamma_p) dx over the perovskite (A/cm2) for carrier densities on its nodes
        (gamma = 1 with Boltzmann statistics): the current lost to radiative recombination. ``weight``: a share at each
        node (or one number) that multiplies the local rate (the part of it that reaches somewhere)."""
        a, ni = self.dev.absorber, self.dev.ni
        gam = 1.0
        if self.fd is not None:
            gam = np.exp(-self._fdmu(np.log(n / a.Nc))[0] - self._fdmu(np.log(p / a.Nv))[0])
        vol = self.carriers.vol if weight is None else self.carriers.vol * weight
        return Q_E * a.radiative * float(np.sum(vol * (n * p - ni * ni * gam)))

    def _bulk_fd(self, n, p, gam, dmun, dmup):
        """Bulk recombination with n p - ni^2 gamma_n gamma_p; the derivatives as d / dn and d / dp such that n d/dn is
        the derivative with respect to ln n (gamma included)."""
        a, ni = self.dev.absorber, self.dev.ni
        x = n * p - ni * ni * gam
        R = a.radiative * x
        dRdx = np.full_like(n, a.radiative)
        dn, dp = a.radiative * p, a.radiative * n
        if np.isfinite(a.tau_n) and np.isfinite(a.tau_p):
            den = a.tau_n * (p + ni) + a.tau_p * (n + ni)
            R = R + x / den
            dRdx = dRdx + 1.0 / den
            dn = dn + p / den - x * a.tau_p / den ** 2
            dp = dp + n / den - x * a.tau_n / den ** 2
        e = dRdx * ni * ni * gam
        return R, dn + e * dmun / n, dp + e * dmup / p

    # ---- interface velocities set by the ions (gate P12, part A of request R9)
    def _coupling_setup(self):
        """(left, right): None for an interface without ``ion_coupling``, else what the coupling needs: the coupling,
        its velocities v_0, the species (0 the vacancies, 1 the second species), the perovskite nodes it averages and
        their weights, and the species' mean density."""
        out = []
        for side, rec in enumerate(self._rec):
            base = rec.base if isinstance(rec, _Skin) else rec
            cpl = getattr(base, "ion_coupling", None)
            if cpl is None:
                out.append(None)
                continue
            cpl.check()
            from .limits import with_reference
            if self.majority != "solved" and self.fd is None:
                raise NotImplementedError(with_reference(
                    "picaflor.pvk.stack: interface velocities set by the ions (IonCoupling) need the coupled solver of states at "
                    'rest and frozen states: majority="solved" or Fermi-Dirac statistics', "LP34"))
            if cpl.species == "second" and self.s2 is None:
                raise ValueError("IonCoupling: species 'second' needs the stack's second_species")
            xs = self.x[self.sl]
            dist = xs - xs[0] if side == 0 else xs[-1] - xs
            if cpl.width is None:
                j = np.array([0 if side == 0 else len(xs) - 1])
                wt = np.ones(1)
            else:
                wd = self._col.debye_length if cpl.width == "debye" else float(cpl.width) * 1e-7
                j = np.nonzero(dist <= wd * (1.0 + 1e-12))[0]
                wt = np.asarray(self.carriers.vol, float)[j]
            cbar = self.dev.absorber.vacancy_density if cpl.species == "vacancy" else self.s2.density
            out.append(SimpleNamespace(c=cpl, v_n=float(base.v_n), v_p=float(base.v_p), sp=0 if cpl.species == "vacancy" else 1,
                                       j=j, wt=wt / np.sum(wt), cbar=float(cbar)))
        return tuple(out)

    def _eff_recs(self, a, c2=None):
        """The interface laws with the velocities of the ions ``a`` (the vacancies on the perovskite nodes) and ``c2``
        (the second species), and for each coupled side (x, d(1/v_n)/dx, d(1/v_p)/dx, species, nodes, dx/d ln c)."""
        recs, terms = list(self._rec), [None, None]
        for side, cp in enumerate(self._cpl):
            if cp is None:
                continue
            c = np.asarray(a if cp.sp == 0 else c2, float)[cp.j]
            x = float(np.sum(cp.wt * c)) / cp.cbar
            vn, dvn = cp.c.velocity(cp.v_n, x) if "v_n" in cp.c.applies_to else (cp.v_n, 0.0)
            vp, dvp = cp.c.velocity(cp.v_p, x) if "v_p" in cp.c.applies_to else (cp.v_p, 0.0)
            eff = InterfaceRecombination(v_n=vn, v_p=vp)
            rec = self._rec[side]
            recs[side] = _Skin(eff, rec.coeff) if isinstance(rec, _Skin) else eff
            terms[side] = (x, -dvn / vn ** 2, -dvp / vp ** 2, cp.sp, cp.j, cp.wt * c / cp.cbar)
        return recs[0], recs[1], terms

    def _cpl_columns(self, terms, n, p, u, w, lay, M, solved):
        """U (d residual / d x of each coupled side, M x m) and V (d x / d unknowns, m x M) of the coupling's rank-m term."""
        ni = self.dev.ni
        N = len(n) - 1
        gam = None
        if self.fd is not None:
            ab_ = self.dev.absorber
            mun = self._fdmu(np.asarray(u) - np.log(ab_.Nc))[0]
            mup = self._fdmu(np.asarray(w) - np.log(ab_.Nv))[0]
            gam = np.exp(-mun - mup)
        cols, rows = [], []
        for side, tm in enumerate(terms):
            if tm is None:
                continue
            x, dqn, dqp, sp, j, dxdl = tm
            k = 0 if side == 0 else N
            rec = self._eff_rec_base(side, tm)
            qn, qp = 1.0 / rec.v_n, 1.0 / rec.v_p
            g_ = 1.0 if gam is None else gam[k]
            X = n[k] * p[k] - ni * ni * g_
            den = qn * (p[k] + ni) + qp * (n[k] + ni)
            dRdx = -X * (p[k] + ni) / den ** 2 * dqn - X * (n[k] + ni) / den ** 2 * dqp
            U = np.zeros(M)
            if side == 0:
                U[lay.iw[0]] += dRdx
                if solved:
                    U[lay.iu[0]] += dRdx
            else:
                U[lay.iu[N]] += dRdx
                if solved:
                    U[lay.iw[N]] += dRdx
            Vr = np.zeros(M)
            Vr[np.asarray(lay.iv if sp == 0 else lay.ic)[j]] = dxdl
            cols.append(U)
            rows.append(Vr)
        return np.array(cols).T, np.array(rows)

    def _eff_rec_base(self, side, tm):
        """The present velocities of a coupled side (from its x)."""
        cp = self._cpl[side]
        x = tm[0]
        vn = cp.c.velocity(cp.v_n, x)[0] if "v_n" in cp.c.applies_to else cp.v_n
        vp = cp.c.velocity(cp.v_p, x)[0] if "v_p" in cp.c.applies_to else cp.v_p
        return SimpleNamespace(v_n=vn, v_p=vp)

    @staticmethod
    def _cpl_combine(xx, nb, brows, gnums, Vt):
        """The step of (A + Us V^T) dx + border = rhs from the band solutions: xx[:, 0] of rhs, xx[:, 1..nb] of the
        bordering columns, the rest of Us (Sherman-Morrison-Woodbury with the bordering of the levels at rest)."""
        y0, Y, Yu = xx[:, 0], xx[:, 1:1 + nb], xx[:, 1 + nb:]
        m = Yu.shape[1]
        A = np.zeros((m + nb, m + nb))
        r = np.zeros(m + nb)
        A[:m, :m] = np.eye(m) + Vt @ Yu
        A[:m, m:] = -(Vt @ Y)
        r[:m] = Vt @ y0
        if nb:
            B = np.array(brows)
            A[m:, :m] = -(B @ Yu)
            A[m:, m:] = B @ Y
            r[m:] = -np.asarray(gnums, float) - B @ y0
        sol = np.linalg.solve(A, r)
        z, dl = sol[:m], sol[m:]
        return y0 + Y @ dl - Yu @ z, dl

    @staticmethod
    def _rowmax(AB, lay):
        big = np.max(np.abs(AB[lay.kb:][lay.rgat, lay.cgat]) * lay.valid, axis=1)
        big[big == 0.0] = 1.0
        return big

    def _surface_fd(self, rec, n, p, gam, dmun, dmup):
        """Interface recombination (and a skin's loss) with n p - ni^2 gamma_n gamma_p, derivatives as in _bulk_fd."""
        ni = self.dev.ni
        co = 0.0
        if isinstance(rec, _Skin):
            co, rec = rec.coeff, rec.base
        x = n * p - ni * ni * gam
        R, Rn, Rp = 0.0, 0.0, 0.0
        if rec is not None and rec.v_n > 0 and rec.v_p > 0:
            ap, an = 1.0 / rec.v_n, 1.0 / rec.v_p
            den = ap * (p + ni) + an * (n + ni)
            e = ni * ni * gam / den
            R, Rn, Rp = x / den, p / den - x * an / den ** 2 + e * dmun / n, n / den - x * ap / den ** 2 + e * dmup / p
        if co:                                   # a skin: J0 (exp(dE_F / kT) - 1), exp(dE_F / kT) = n p / (ni^2 gamma)
            R += co * (n * p / gam - ni * ni)
            Rn += co * p / gam * (1.0 + dmun)
            Rp += co * n / gam * (1.0 + dmup)
        return R, Rn, Rp

    def _kernel(self):
        """The compiled assembly (Boltzmann and Fermi-Dirac statistics), or None for the numpy assembly
        (``compiled=False``; with ``compiled=None`` when the environment variable picaflor_PVK_NUMBA is "0", which the dry
        runs of the numpy assembly use)."""
        if self.compiled is False:
            return None
        if self.compiled is None and os.environ.get("picaflor_PVK_NUMBA") == "0":
            return None
        from . import _compiled
        k = _compiled.kernel()
        if k is None and self.compiled is True:
            raise ImportError("picaflor.pvk.stack: compiled=True needs numba, which does not import")
        if k is None and not _WARNED_NUMBA[0]:
            _WARNED_NUMBA[0] = True
            warnings.warn("picaflor.pvk.stack: numba does not import (it is a dependency of picaflor: pip install numba); the "
                          "system is assembled with numpy, two to three times slower per Newton iteration.",
                          PVKPerformanceWarning, stacklevel=4)
        return k

    def _surface_args(self, rec):
        """(present, 1 / v_n, 1 / v_p, skin coefficient) of an interface law for the compiled assembly."""
        co = 0.0
        if isinstance(rec, _Skin):
            co, rec = rec.coeff, rec.base
        if rec is None or not (rec.v_n > 0 and rec.v_p > 0):
            return False, 1.0, 1.0, co
        return True, 1.0 / rec.v_n, 1.0 / rec.v_p, co

    def _coupled(self, V, psi, a, n, p, a_old=None, dt=None, maxit=80, a_older=None, dt_prev=None, maj=None, level=None,
                 level2=None,
                 _probe=None, s_old=None, s_older=None):
        """With a second ionic species the ion arrays (``a``, ``a_old``, ``a_older`` and the one returned) hold the
        vacancies followed by the second species, ln of its density is a fifth unknown on the perovskite nodes,
        ``level2`` is its level at rest (found: ``self._level2``), and the flux returned is the charge flux of both.

        Newton on psi (all nodes) and ln a, ln n, ln p (perovskite nodes) together. ``dt`` None: the vacancies are
        held at ``a_old`` (frozen); else a step in time over ``dt`` from ``a_old``: implicit Euler, or the second-order
        backward differentiation formula when ``a_older`` (the vacancies one step of ``dt_prev`` earlier) is given.
        ``level`` (a number): the vacancies at rest instead, a = N0 exp(-(psi - level) / kT) (or with the ceiling), the
        level an unknown fixed by the vacancy number (the bordered system is solved with two banded solves); the
        level found is left in ``self._level``. ``s_old``, ``s_older``: the stored carriers (:meth:`_stored`) one and two
        steps back; given with ``carrier_storage`` on and ``dt``, the carriers carry their storage with the vacancies'
        formula.
        Returns psi, a, n, p, iterations, the carriers' current (with storage the average of q (F_p - F_n) over the
        perovskite, else q (generation - recombination)) and the vacancy fluxes."""
        col, dev, vt = self.carriers, self.dev, self.vt
        ab_, sl = dev.absorber, self.sl
        lay = self._layout()
        every, M, ip, iv, iu, iw = lay.every, lay.M, lay.ip, lay.iv, lay.iu, lay.iw
        nn_, N = len(self.x), self.i1 - self.i0
        c, h, vol = self.c, col.h, col.vol
        cn, cp, ca = ab_.Dn / h, ab_.Dp / h, ab_.vacancy_diffusivity / h
        lim = dev.vacancy_limit
        rec_l, rec_r = self._rec
        cpl_on = self._cpl[0] is not None or self._cpl[1] is not None
        own_scale = cpl_on or self._qf_on                 # the compiled residual completed before its rows are scaled
        cpl_terms = None
        s2 = self.s2
        if dt is not None:
            if a_older is None:
                k0, k1, k2 = 1.0, -1.0, 0.0
                hist = k1 * a_old
            else:
                k0, k1, k2 = _bdf2(dt / dt_prev)
                hist = k1 * a_old + k2 * a_older
        if s2 is not None:                                       # the ion arrays hold both species: split them
            z2, N2, lim2, cc2, ic = s2.charge, s2.density, s2.limit, s2.diffusivity / h, lay.ic
            a, c2 = self._split(np.asarray(a, float))
            vc = np.log(c2)
            if dt is not None:
                hist, hist2 = self._split(hist)
            elif level is None:
                a_old, c_old = self._split(np.asarray(a_old, float))
            if level is not None:
                level2 = float(level2)
        sto = bool(self.carrier_storage and dt is not None and level is None and s_old is not None)
        if sto:                                                  # the carriers' history, the vacancies' coefficients
            hs = [k1 * x for x in s_old] if a_older is None else [k1 * x + k2 * y for x, y in zip(s_old, s_older)]
            volE_, volH_ = self.w[0][:self.i0 + 1].copy(), self.w[2][self.i1:].copy()
        psi = psi.copy()
        psi[0], psi[-1] = self.psi_l, self.psi_r + V
        v, u, w = np.log(a), np.log(n), np.log(p)
        G = col.gscale * col.G
        lo, hi = slice(0, N), slice(1, N + 1)
        mi = slice(1, N)                                         # cells 1 .. N-1
        w1 = self.w[1][sl]
        inner = (ip > 0) & (ip < M - 1)
        lnNc, lnNv = np.log(ab_.Nc), np.log(ab_.Nv)
        solved = self.majority == "solved"
        if solved:
            i0, i1 = self.i0, self.i1
            majE, majH = lay.majE, lay.majH
            if maj is None:
                maj = self._maj
            lE, lH = [q.copy() for q in maj] if maj is not None else self._major_start(V, psi)
            lnfE = np.log(self.Nc[0] / ab_.Nc) - (self.Ec[0] - ab_.Ec) / vt     # n_ETL / n_perovskite at the shared node
            lnfH = np.log(self.Nv[2] / ab_.Nv) + (self.Ev[2] - ab_.Ev) / vt     # p_HTL / p_perovskite
            cmE = np.log(self.Nc[0]) + (self.psi_l - self.Ec[0]) / vt          # ln of the majority densities at the metals
            cmH = np.log(self.Nv[2]) + (self.Ev[2] - self.psi_r) / vt
            if self.fd is not None:                                            # Fermi-Dirac
                cmE = np.log(self.Nc[0] * self.fd.F((self.psi_l - self.Ec[0]) / vt))
                cmH = np.log(self.Nv[2] * self.fd.F((self.Ev[2] - self.psi_r) / vt))
            DE, DH = self.dev.etl.majority_mobility * vt, self.dev.htl.majority_mobility * vt
            xE, xH = self.x[:i0 + 1], self.x[i1:]
            cEc, cHc = DE / np.diff(xE), DH / np.diff(xH)
            w0, w2 = self.w[0], self.w[2]
        kern = self._kernel()
        if kern is not None:
            dummy_i, dummy_f = np.zeros(1, np.int64), np.zeros(1)
            mode = 2 if level is not None else (1 if dt is None else 0)
            la_old = np.log(a_old) if mode == 1 else dummy_f
            histv = hist if mode == 0 else dummy_f
            lim_ = 0.0 if lim is None else float(lim)
            srh = bool(np.isfinite(ab_.tau_n) and np.isfinite(ab_.tau_p))
            wp_ = w1 / (self.x[self.i1] - self.x[self.i0])
            Fa_k, bcol_k, brow_k = np.zeros(N), np.zeros(M), np.zeros(M)
            if s2 is not None:                                   # the second species' compiled terms and their arguments
                from . import _compiled
                kern2, kscale = _compiled.kernel2()
                bcol2_k, brow2_k = np.zeros(M), np.zeros(M)
                lc_old = np.log(c_old) if mode == 1 else dummy_f
                hist2v = hist2 if mode == 0 else dummy_f
                s2args = (ip.astype(np.int64), ic.astype(np.int64), self.i0, N, w1, vt, Q_E, h, vol, float(s2.diffusivity),
                          0.0 if lim2 is None else float(lim2), float(N2), float(z2), wp_)
            if solved:
                sargs = (majE.astype(np.int64), majH.astype(np.int64), self.i0, self.i1, True)
                margs = (float(lnfE), float(lnfH), float(cmE), float(cmH), cEc, cHc)
            else:
                sargs = (dummy_i, dummy_i, self.i0, self.i1, False)
                margs = (0.0, 0.0, 0.0, 0.0, dummy_f, dummy_f)
            ints = [q.astype(np.int64) for q in (every, ip, iv, iu, iw)]
            consts = (self.c, self.w[0], w1, self.w[2], self.Nc.astype(float), self.Nv.astype(float), self.Ec.astype(float),
                      self.Ev.astype(float), self.C.astype(float), vt, Q_E, h, vol, G, float(ab_.Dn), float(ab_.Dp),
                      float(ab_.vacancy_diffusivity), lim_, float(ab_.radiative), float(ab_.tau_n), float(ab_.tau_p), srh,
                      float(dev.ni))
        fd = self.fd
        for it in range(1, maxit + 1):
            if kern is not None:                                 # the compiled assembly
                a, n, p = np.exp(v), np.exp(u), np.exp(w)
                if solved:
                    nE = np.r_[np.exp(lE), np.exp(lnfE + u[0])]
                    pH = np.r_[np.exp(lnfH + w[N]), np.exp(lH)]
                    if fd is not None and (self._skin_kind[0] == "state" or self._skin_kind[1] == "state"):
                        nE[-1], pH[0] = self._shared_fd(u[0], w[N])        # as the numpy assembly gives them to the skins
                if self._skin_kind[0] == "state" or self._skin_kind[1] == "state":
                    self._skin_update(psi, V, (nE, pH) if solved else None)
                AB = self._band(M)
                res = np.empty(M)
                if cpl_on:                                       # the interface laws of this iterate's ions
                    rec_l, rec_r, cpl_terms = self._eff_recs(a, np.exp(vc) if s2 is not None else None)
                sL, sR = self._surface_args(rec_l), self._surface_args(rec_r)
                gnum = kern(AB, res, psi, v, u, w, lE if solved else dummy_f, lH if solved else dummy_f, float(V), mode,
                            float(level) if level is not None else 0.0, la_old, histv, float(k0) if mode == 0 else 0.0,
                            float(dt) if mode == 0 else 1.0, *ints, *sargs, *consts, *sL, *sR,
                            float(lnNc), float(lnNv), float(ab_.Ec), float(ab_.Ev), float(self.N0), *margs, wp_,
                            Fa_k, bcol_k, brow_k, _probe is None and s2 is None and not own_scale, *self._fdtab, sto,
                            *(hs if sto else (dummy_f,) * 4), *((volE_, volH_) if sto else (dummy_f, dummy_f)))
                if s2 is not None:                               # the second species, then the scaling of the rows
                    gnum2 = kern2(AB, res, psi, vc, mode, float(level2) if level is not None else 0.0, lc_old, hist2v,
                                  float(k0) if mode == 0 else 0.0, float(dt) if mode == 0 else 1.0, *s2args,
                                  Fa_k, bcol2_k, brow2_k)
                    if _probe is None and not own_scale:
                        kscale(AB, res, bcol_k, bcol2_k)
                if self._qf_on:                                  # the fixed charge sheets (Poisson rows of the interface nodes)
                    res[lay.every[self.i0]] += Q_E * self._qf[0]
                    res[lay.every[self.i1]] += Q_E * self._qf[1]
                if own_scale and (_probe is None or _probe.get("step")):    # the rows' scale kept for the coupling's columns
                    from . import _compiled
                    if _probe is not None:                       # the tests' step probe: the system before its scaling
                        _probe.update(res=res.copy(), band=AB[lay.kb:].copy(),
                                      coupling=self._cpl_columns(cpl_terms, n, p, u, w, lay, M, solved))
                    bigc = self._rowmax(AB, lay)
                    _compiled.kernel2()[1](AB, res, bcol_k, bcol2_k if s2 is not None else np.zeros(M))
                if _probe is not None and not _probe.get("step"):
                    _probe.update(res=res.copy(), band=AB[lay.kb:].copy())
                    if s2 is not None and level is not None:
                        _probe.update(bcol2=bcol2_k.copy(), brow2=brow2_k.copy(), gnum2=gnum2, bcol=bcol_k.copy(),
                                      brow=brow_k.copy(), gnum=gnum)
                    if cpl_on:
                        _probe.update(coupling=self._cpl_columns(cpl_terms, n, p, u, w, lay, M, solved))
                    return None
                Fa = Fa_k.copy()
                if cpl_on:                                       # with the coupling's rank-m term (Woodbury)
                    try:
                        Uc, Vt = self._cpl_columns(cpl_terms, n, p, u, w, lay, M, solved)
                        nb = 0 if level is None else (1 if s2 is None else 2)
                        cols = [res] + ([bcol_k] if nb else []) + ([bcol2_k] if nb == 2 else [])
                        rhs = np.column_stack(cols + [Uc / bigc[:, None]])
                        _, _, xx, info = lapack.dgbsv(lay.kb, lay.kb, AB, rhs, 1, 1)
                        if info != 0:
                            return None
                        dx, dl = self._cpl_combine(xx, nb, ([brow_k] + ([brow2_k] if nb == 2 else [])) if nb else [],
                                                   ([gnum] + ([gnum2] if nb == 2 else [])) if nb else [], Vt)
                        if nb:
                            dlev = dl[0]
                        if nb == 2:
                            dlev2 = dl[1]
                    except (np.linalg.LinAlgError, ValueError, ZeroDivisionError):
                        return None
                try:
                    if cpl_on:
                        raise _Done()
                    rhs = res[:, None] if level is None else (np.c_[res, bcol_k] if s2 is None else np.c_[res, bcol_k, bcol2_k])
                    _, _, xx, info = lapack.dgbsv(lay.kb, lay.kb, AB, rhs, 1, 1)
                    if info != 0:
                        return None
                    if level is None:
                        dx = xx[:, 0]
                    elif s2 is not None:
                        A2 = np.array([[brow_k @ xx[:, 1], brow_k @ xx[:, 2]], [brow2_k @ xx[:, 1], brow2_k @ xx[:, 2]]])
                        dlev, dlev2 = np.linalg.solve(A2, -np.array([gnum + brow_k @ xx[:, 0], gnum2 + brow2_k @ xx[:, 0]]))
                        dx = xx[:, 0] + dlev * xx[:, 1] + dlev2 * xx[:, 2]
                    else:
                        den = float(brow_k @ xx[:, 1])
                        dlev = -(gnum + float(brow_k @ xx[:, 0])) / den
                        dx = xx[:, 0] + dlev * xx[:, 1]
                except _Done:
                    pass
                except (np.linalg.LinAlgError, ValueError, ZeroDivisionError):
                    return None
            else:
                a, n, p = np.exp(v), np.exp(u), np.exp(w)
                if s2 is not None:
                    c2 = np.exp(vc)
                ps = psi[sl]
                if solved:
                    nE = np.r_[np.exp(lE), np.exp(lnfE + u[0])]
                    pH = np.r_[np.exp(lnfH + w[N]), np.exp(lH)]
                if fd is not None:                               # excess chemical potentials
                    mun, dmun = fd.mu(u - lnNc)
                    mup, dmup = fd.mu(w - lnNv)
                    gam = np.exp(-mun - mup)                     # gamma_n gamma_p: equilibrium n p = ni^2 gamma_n gamma_p
                    if solved:
                        etaE = u[0] - lnNc + mun[0] - (self.Ec[0] - ab_.Ec) / vt     # eta of the ETL at the shared node
                        etaH = w[N] - lnNv + mup[N] + (self.Ev[2] - ab_.Ev) / vt     # eta of the HTL at the shared node
                        fE_, dfE_ = fd.density(etaE)
                        fH_, dfH_ = fd.density(etaH)
                        nE[-1], pH[0] = self.Nc[0] * fE_, self.Nv[2] * fH_
                        fEl = self.Nc[0] * dfE_ * (1.0 + dmun[0]) / nE[-1]          # d ln nE(shared) / d ln n
                        fHf = self.Nv[2] * dfH_ * (1.0 + dmup[N]) / pH[0]
                        muE, dmuE = fd.mu(np.log(nE / self.Nc[0]))
                        muH, dmuH = fd.mu(np.log(pH / self.Nv[2]))
                res = np.zeros(M)
                AB = self._band(M)
                kb = lay.kb
                J = AB[kb:]

                def add(r, cc, val):
                    J[kb + r - cc, cc] += val
                # Poisson: transport-layer charge at flat quasi-Fermi levels, perovskite charge from the unknowns
                F = np.zeros(nn_)
                D = np.zeros(nn_)
                for k in (0, 2):
                    if fd is None:
                        nk = self.Nc[k] * np.exp(np.minimum((psi - self.Ec[k]) / vt, 300.0))
                        pk = self.Nv[k] * np.exp(np.minimum((V - psi + self.Ev[k]) / vt, 300.0))
                        dnk, dpk = nk, pk                        # vt d nk / d psi and -vt d pk / d psi
                    else:                                        # on the layer's own nodes (its weight is 0 elsewhere)
                        on = slice(0, self.i0 + 1) if k == 0 else slice(self.i1, nn_)
                        nk, pk, dnk, dpk = (np.zeros(nn_) for _ in range(4))
                        fn_, dfn_ = fd.density((psi[on] - self.Ec[k]) / vt)
                        fp_, dfp_ = fd.density((V - psi[on] + self.Ev[k]) / vt)
                        nk[on], pk[on] = self.Nc[k] * fn_, self.Nv[k] * fp_
                        dnk[on], dpk[on] = self.Nc[k] * dfn_, self.Nv[k] * dfp_
                    if solved and k == 0:
                        nk[:i0 + 1] = nE
                        F += self.w[k] * (pk - nk + self.C[k])
                        D -= self.w[k] * dpk / vt
                    elif solved and k == 2:
                        pk[i1:] = pH
                        F += self.w[k] * (pk - nk + self.C[k])
                        D -= self.w[k] * dnk / vt
                    else:
                        F += self.w[k] * (pk - nk + self.C[k])
                        D -= self.w[k] * (dpk + dnk) / vt
                F[sl] += w1 * (p - n + a - self.N0)
                if s2 is not None:
                    F[sl] += w1 * z2 * (c2 - N2)
                if self._qf_on:                                  # the fixed charge sheets at the interface nodes
                    F[self.i0] += self._qf[0]
                    F[self.i1] += self._qf[1]
                F, D = Q_E * F, Q_E * D
                F[1:-1] += c[1:] * (psi[2:] - psi[1:-1]) - c[:-1] * (psi[1:-1] - psi[:-2])
                D[1:-1] += -c[1:] - c[:-1]
                F[0] = F[-1] = 0.0
                D[0] = D[-1] = 1.0
                res[every] = F
                add(every, every, D)
                add(every[1:-1], every[2:], c[1:])
                add(every[1:-1], every[:-2], c[:-1])
                add(ip[inner], iv[inner], Q_E * w1[inner] * a[inner])
                add(ip[inner], iu[inner], -Q_E * w1[inner] * n[inner])
                add(ip[inner], iw[inner], Q_E * w1[inner] * p[inner])
                if s2 is not None:
                    add(ip[inner], ic[inner], Q_E * w1[inner] * z2 * c2[inner])
                if solved and fd is None:                            # the majority charge of the layers in Poisson's rows
                    add(every[1:i0 + 1], majE[1:], -Q_E * w0[1:i0 + 1] * nE[1:])
                    add(every[i1:-1], majH[:-1], Q_E * w2[i1:-1] * pH[:-1])
                elif solved:                                         # the shared nodes' densities follow the perovskite's
                    add(every[1:i0 + 1], majE[1:], -Q_E * w0[1:i0 + 1] * nE[1:] * np.r_[np.ones(i0 - 1), fEl])
                    add(every[i1:-1], majH[:-1], Q_E * w2[i1:-1] * pH[:-1] * np.r_[fHf, np.ones(len(pH) - 2)])
                # carriers
                d = np.diff(ps) / vt
                bp, bm, dbp, dbm = bernoulli(d), bernoulli(-d), _dbernoulli(d), _dbernoulli(-d)
                bpn, bmn, dbpn, dbmn, bpp, bmp, dbpp, dbmp = bp, bm, dbp, dbm, bp, bm, dbp, dbm
                if fd is not None:                               # the effective potentials of the two carriers
                    qn, qp = d - np.diff(mun), d + np.diff(mup)
                    bpn, bmn, dbpn, dbmn = bernoulli(qn), bernoulli(-qn), _dbernoulli(qn), _dbernoulli(-qn)
                    bpp, bmp, dbpp, dbmp = bernoulli(qp), bernoulli(-qp), _dbernoulli(qp), _dbernoulli(-qp)
                Fn = -cn * (bpn * n[1:] - bmn * n[:-1])
                Fp = -cp * (bmp * p[1:] - bpp * p[:-1])
                gn = -cn * (dbpn * n[1:] + dbmn * n[:-1]) / vt     # dFn / dpsi_right
                gp = cp * (dbmp * p[1:] + dbpp * p[:-1]) / vt
                if fd is None:
                    R, Rn, Rp = col._bulk(n, p)
                else:
                    R, Rn, Rp = self._bulk_fd(n, p, gam, dmun, dmup)
                src = vol * (R - G)
                rn, rp = src.copy(), src.copy()
                rn[:-1] += Fn
                rn[1:] -= Fn
                rp[:-1] += Fp
                rp[1:] -= Fp
                self._skin_update(psi, V, (nE, pH) if solved else None)    # the skins' J0 for this iterate (not differentiated)
                if cpl_on:                                       # the interface laws of this iterate's ions
                    rec_l, rec_r, cpl_terms = self._eff_recs(a, c2 if s2 is not None else None)
                if fd is None:
                    Rl, Rl_n, Rl_p = col._surface(rec_l, 1.0, 1.0, n[0], p[0])
                    Rr, Rr_n, Rr_p = col._surface(rec_r, 1.0, 1.0, n[N], p[N])
                else:
                    Rl, Rl_n, Rl_p = self._surface_fd(rec_l, n[0], p[0], gam[0], dmun[0], dmup[0])
                    Rr, Rr_n, Rr_p = self._surface_fd(rec_r, n[N], p[N], gam[N], dmun[N], dmup[N])
                rp[0] += Rl
                rn[N] += Rr
                if not solved:
                    rn[0] = u[0] - lnNc - (ps[0] - ab_.Ec) / vt
                    rp[N] = w[N] - lnNv - (V - ps[N] + ab_.Ev) / vt
                    if fd is not None:
                        rn[0] += mun[0]
                        rp[N] += mup[N]
                else:                                                # balances of the shared nodes; the layers' fluxes below
                    rn[0] += Rl
                    rp[N] += Rr
                res[iu], res[iw] = rn, rp
                # electron rows (the first is the boundary row)
                en1, en0 = cn * bpn * n[1:], cn * bmn * n[:-1]
                add(iu[mi], iu[2:], -en1[1:])
                add(iu[mi], iu[mi], en0[1:])
                add(iu[mi], ip[2:], gn[1:])
                add(iu[mi], ip[mi], -gn[1:])
                add(iu[hi], iu[hi], en1)
                add(iu[hi], iu[lo], -en0)
                add(iu[hi], ip[hi], -gn)
                add(iu[hi], ip[lo], gn)
                add(iu[1:], iu[1:], (vol * Rn * n)[1:])
                add(iu[1:], iw[1:], (vol * Rp * p)[1:])
                add(iu[N], iu[N], Rr_n * n[N])
                add(iu[N], iw[N], Rr_p * p[N])
                if not solved:
                    add(iu[0], iu[0], 1.0)
                    add(iu[0], ip[0], -1.0 / vt)
                else:
                    add(iu[0], iu[1], -en1[0])
                    add(iu[0], iu[0], en0[0])
                    add(iu[0], ip[1], gn[0])
                    add(iu[0], ip[0], -gn[0])
                    add(iu[0], iu[0], vol[0] * Rn[0] * n[0] + Rl_n * n[0])
                    add(iu[0], iw[0], vol[0] * Rp[0] * p[0] + Rl_p * p[0])
                if fd is not None:                               # the excess chemical potentials in the electron fluxes
                    xn1, xn0 = -gn * vt * dmun[1:], gn * vt * dmun[:-1]       # dFn / d ln n of the right and left node
                    first = 0 if solved else 1
                    add(iu[first:N], iu[first + 1:N + 1], xn1[first:])
                    add(iu[first:N], iu[first:N], xn0[first:])
                    add(iu[hi], iu[hi], -xn1)
                    add(iu[hi], iu[lo], -xn0)
                    if not solved:
                        add(iu[0], iu[0], dmun[0])
                # hole rows (the last is the boundary row)
                hp1, hp0 = cp * bmp * p[1:], cp * bpp * p[:-1]
                add(iw[lo], iw[hi], -hp1)
                add(iw[lo], iw[lo], hp0)
                add(iw[lo], ip[hi], gp)
                add(iw[lo], ip[lo], -gp)
                add(iw[mi], iw[mi], hp1[:-1])
                add(iw[mi], iw[0:N - 1], -hp0[:-1])
                add(iw[mi], ip[mi], -gp[:-1])
                add(iw[mi], ip[0:N - 1], gp[:-1])
                add(iw[:-1], iw[:-1], (vol * Rp * p)[:-1])
                add(iw[:-1], iu[:-1], (vol * Rn * n)[:-1])
                add(iw[0], iw[0], Rl_p * p[0])
                add(iw[0], iu[0], Rl_n * n[0])
                if not solved:
                    add(iw[N], iw[N], 1.0)
                    add(iw[N], ip[N], 1.0 / vt)
                else:
                    add(iw[N], iw[N], hp1[-1])
                    add(iw[N], iw[N - 1], -hp0[-1])
                    add(iw[N], ip[N], -gp[-1])
                    add(iw[N], ip[N - 1], gp[-1])
                    add(iw[N], iw[N], vol[N] * Rp[N] * p[N] + Rr_p * p[N])
                    add(iw[N], iu[N], vol[N] * Rn[N] * n[N] + Rr_n * n[N])
                    # electrons in the ETL: cells 0 .. i0-1; the row of node 0 is the metal's
                    eE = every[:i0 + 1]
                    dE = np.diff(psi[:i0 + 1]) / vt
                    if fd is not None:
                        dE = dE - np.diff(muE)
                    b1, b0 = bernoulli(dE), bernoulli(-dE)
                    FE = -cEc * (b1 * nE[1:] - b0 * nE[:-1])
                    y1, y0 = -cEc * b1 * nE[1:], cEc * b0 * nE[:-1]
                    gE = -cEc * (_dbernoulli(dE) * nE[1:] + _dbernoulli(-dE) * nE[:-1]) / vt
                    if fd is not None:                           # d FE / d ln nE with the excess chemical potential; the
                        y1 = (y1 - gE * vt * dmuE[1:]) * np.r_[np.ones(i0 - 1), fEl]  # shared node's density follows ln n
                        y0 = y0 + gE * vt * dmuE[:-1]
                    res[majE[1:i0]] = FE[1:] - FE[:-1]
                    res[majE[0]] = lE[0] - cmE
                    res[iu[0]] -= FE[-1]
                    add(majE[0], majE[0], 1.0)
                    L = slice(1, i0)                                 # cells whose left node has a balance row
                    add(majE[1:i0], majE[2:], y1[L])
                    add(majE[1:i0], majE[1:i0], y0[L])
                    add(majE[1:i0], eE[2:], gE[L])
                    add(majE[1:i0], eE[1:i0], -gE[L])
                    add(majE[1:], majE[1:], -y1)                     # right node of every cell
                    add(majE[1:], majE[:-1], -y0)
                    add(majE[1:], eE[1:], -gE)
                    add(majE[1:], eE[:-1], gE)
                    # holes in the HTL: cells 0 .. nh-1; the row of the last node is the metal's
                    eH = every[i1:]
                    dH = np.diff(psi[i1:]) / vt
                    if fd is not None:
                        dH = dH + np.diff(muH)
                    b1, b0 = bernoulli(-dH), bernoulli(dH)
                    FH = -cHc * (b1 * pH[1:] - b0 * pH[:-1])
                    y1, y0 = -cHc * b1 * pH[1:], cHc * b0 * pH[:-1]
                    gH = cHc * (_dbernoulli(-dH) * pH[1:] + _dbernoulli(dH) * pH[:-1]) / vt
                    if fd is not None:
                        y1 = y1 + gH * vt * dmuH[1:]
                        y0 = (y0 - gH * vt * dmuH[:-1]) * np.r_[fHf, np.ones(len(pH) - 2)]
                    res[majH[1:-1]] = FH[1:] - FH[:-1]
                    res[majH[-1]] = lH[-1] - cmH
                    res[iw[N]] += FH[0]
                    add(majH[-1], majH[-1], 1.0)
                    add(majH[:-1], majH[1:], y1)                     # left node of every cell
                    add(majH[:-1], majH[:-1], y0)
                    add(majH[:-1], eH[1:], gH)
                    add(majH[:-1], eH[:-1], -gH)
                    R_ = slice(0, len(FH) - 1)                       # cells whose right node has a balance row
                    add(majH[1:-1], majH[1:-1], -y1[R_])
                    add(majH[1:-1], majH[:-2], -y0[R_])
                    add(majH[1:-1], eH[1:-1], -gH[R_])
                    add(majH[1:-1], eH[:-2], gH[R_])
                if fd is not None:                               # the excess chemical potentials in the hole fluxes
                    xp1, xp0 = gp * vt * dmup[1:], -gp * vt * dmup[:-1]       # dFp / d ln p of the right and left node
                    last = N if solved else N - 1
                    add(iw[lo], iw[hi], xp1)
                    add(iw[lo], iw[lo], xp0)
                    add(iw[1:last + 1], iw[1:last + 1], -xp1[:last])
                    add(iw[1:last + 1], iw[0:last], -xp0[:last])
                    if not solved:
                        add(iw[N], iw[N], dmup[N])
                # vacancies
                if level is not None:                                # at rest: the vacancies follow psi and the level
                    ue = (ps - level) / vt
                    if lim is None:
                        res[iv] = v - np.log(self.N0) + ue
                        dl = np.full(N + 1, 1.0 / vt)
                    else:
                        res[iv] = v - np.log(lim) + np.logaddexp(0.0, ue)
                        dl = (1.0 - a / lim) / vt
                    add(iv, iv, 1.0)
                    add(iv, ip, dl)
                    bcol = np.zeros(M)
                    bcol[iv] = -dl                                   # d res / d level
                    wp_ = w1 / (self.x[self.i1] - self.x[self.i0])
                    brow = np.zeros(M)
                    brow[iv] = wp_ * a / self.N0                     # d (number - 1) / d ln a
                    gnum = float(np.sum(wp_ * a) / self.N0 - 1.0)
                    Fa = np.zeros(N)
                elif dt is None:
                    res[iv] = v - np.log(a_old)
                    add(iv, iv, 1.0)
                    Fa = np.zeros(N)
                else:
                    if lim is None:
                        q = d
                        dmu = np.zeros(N + 1)
                    else:
                        mu, dmu = -np.log1p(-a / lim), a / (lim - a)
                        q = d + np.diff(mu)
                    bq, bmq = bernoulli(q), bernoulli(-q)
                    Fa = -ca * (bmq * a[1:] - bq * a[:-1])
                    ga = ca * (_dbernoulli(-q) * a[1:] + _dbernoulli(q) * a[:-1])      # dFa / dq
                    ra = vol * (k0 * a + hist) / dt
                    ra[:-1] += Fa
                    ra[1:] -= Fa
                    res[iv] = ra
                    d1 = -ca * bmq * a[1:] + ga * dmu[1:]          # dFa / dv_right
                    d0 = ca * bq * a[:-1] - ga * dmu[:-1]
                    gav = ga / vt
                    add(iv, iv, vol * a * k0 / dt)
                    add(iv[lo], iv[hi], d1)
                    add(iv[lo], iv[lo], d0)
                    add(iv[lo], ip[hi], gav)
                    add(iv[lo], ip[lo], -gav)
                    add(iv[hi], iv[hi], -d1)
                    add(iv[hi], iv[lo], -d0)
                    add(iv[hi], ip[hi], -gav)
                    add(iv[hi], ip[lo], gav)
                if s2 is not None:                               # the second ionic species: the same three forms
                    if level is not None:
                        ue2 = z2 * (ps - level2) / vt
                        if lim2 is None:
                            res[ic] = vc - np.log(N2) + ue2
                            dl2 = np.full(N + 1, z2 / vt)
                        else:
                            res[ic] = vc - np.log(lim2) + np.logaddexp(0.0, ue2)
                            dl2 = z2 / (1.0 + np.exp(np.clip(-ue2, -700.0, 700.0))) / vt
                        add(ic, ic, 1.0)
                        add(ic, ip, dl2)
                        bcol2 = np.zeros(M)
                        bcol2[ic] = -dl2                             # d res / d level2
                        brow2 = np.zeros(M)
                        brow2[ic] = wp_ * c2 / N2
                        gnum2 = float(np.sum(wp_ * c2) / N2 - 1.0)
                        Fc = np.zeros(N)
                    elif dt is None:
                        res[ic] = vc - np.log(c_old)
                        add(ic, ic, 1.0)
                        Fc = np.zeros(N)
                    else:
                        if lim2 is None:
                            q2 = z2 * d
                            dmu2 = np.zeros(N + 1)
                        else:
                            mu2, dmu2 = -np.log1p(-c2 / lim2), c2 / (lim2 - c2)
                            q2 = z2 * d + np.diff(mu2)
                        bq2, bmq2 = bernoulli(q2), bernoulli(-q2)
                        Fc = -cc2 * (bmq2 * c2[1:] - bq2 * c2[:-1])
                        gc = cc2 * (_dbernoulli(-q2) * c2[1:] + _dbernoulli(q2) * c2[:-1])     # dFc / dq2
                        rc = vol * (k0 * c2 + hist2) / dt
                        rc[:-1] += Fc
                        rc[1:] -= Fc
                        res[ic] = rc
                        e1 = -cc2 * bmq2 * c2[1:] + gc * dmu2[1:]        # dFc / d ln c of the right node
                        e0 = cc2 * bq2 * c2[:-1] - gc * dmu2[:-1]
                        gcv = z2 * gc / vt
                        add(ic, ic, vol * c2 * k0 / dt)
                        add(ic[lo], ic[hi], e1)
                        add(ic[lo], ic[lo], e0)
                        add(ic[lo], ip[hi], gcv)
                        add(ic[lo], ip[lo], -gcv)
                        add(ic[hi], ic[hi], -e1)
                        add(ic[hi], ic[lo], -e0)
                        add(ic[hi], ip[hi], -gcv)
                        add(ic[hi], ip[lo], gcv)
                    Fa = Fa + z2 * Fc                            # the charge flux of both species (the ion current)
                if sto:                                          # the carriers' storage
                    volE_r, volH_r = volE_, volH_
                    Sn, dSn = vol * n, vol * n
                    Sp, dSp = vol * p, vol * p
                    if solved:
                        sE, sH = volE_r * nE, volH_r * pH
                        Sn[0] += sE[-1]
                        dSn[0] += sE[-1] * (fEl if fd is not None else 1.0)
                        Sp[N] += sH[0]
                        dSp[N] += sH[0] * (fHf if fd is not None else 1.0)
                        res[majE[1:i0]] += (k0 * sE[1:i0] + hs[2][1:i0]) / dt
                        add(majE[1:i0], majE[1:i0], k0 * sE[1:i0] / dt)
                        res[majH[1:-1]] += (k0 * sH[1:-1] + hs[3][1:-1]) / dt
                        add(majH[1:-1], majH[1:-1], k0 * sH[1:-1] / dt)
                        en_, hp_ = slice(0, N + 1), slice(0, N + 1)
                    else:
                        en_, hp_ = slice(1, N + 1), slice(0, N)
                    res[iu[en_]] += (k0 * Sn[en_] + hs[0][en_]) / dt
                    add(iu[en_], iu[en_], k0 * dSn[en_] / dt)
                    res[iw[hp_]] += (k0 * Sp[hp_] + hs[1][hp_]) / dt
                    add(iw[hp_], iw[hp_], k0 * dSp[hp_] / dt)
                if _probe is not None:
                    _probe.update(res=res.copy(), band=J.copy())
                    if s2 is not None and level is not None:
                        _probe.update(bcol2=bcol2, brow2=brow2, gnum2=gnum2, bcol=bcol, brow=brow, gnum=gnum)
                    if cpl_on:
                        _probe.update(coupling=self._cpl_columns(cpl_terms, n, p, u, w, lay, M, solved))
                    if not _probe.get("step"):
                        return None
                big = np.max(np.abs(J[lay.rgat, lay.cgat]) * lay.valid, axis=1)
                big[big == 0.0] = 1.0
                if getattr(self, '_debug_noscale', False):
                    big[:] = 1.0
                try:
                    if cpl_on:                                       # with the coupling's rank-m term (Woodbury)
                        Uc, Vt = self._cpl_columns(cpl_terms, n, p, u, w, lay, M, solved)
                        nb = 0 if level is None else (1 if s2 is None else 2)
                        J /= big[lay.rows]
                        cols = [-res / big] + ([-bcol / big] if nb else []) + ([-bcol2 / big] if nb == 2 else [])
                        rhs = np.column_stack(cols + [Uc / big[:, None]])
                        _, _, xx, info = lapack.dgbsv(kb, kb, AB, rhs, 1, 1)
                        if info != 0:
                            return None
                        dx, dl = self._cpl_combine(xx, nb, ([brow] + ([brow2] if nb == 2 else [])) if nb else [],
                                                   ([gnum] + ([gnum2] if nb == 2 else [])) if nb else [], Vt)
                        if nb:
                            dlev = dl[0]
                        if nb == 2:
                            dlev2 = dl[1]
                    elif s2 is not None and level is not None:         # two levels border the system
                        J /= big[lay.rows]
                        rhs = np.c_[-res / big, -bcol / big, -bcol2 / big]
                        _, _, xx, info = lapack.dgbsv(kb, kb, AB, rhs, 1, 1)
                        if info != 0:
                            return None
                        A2 = np.array([[brow @ xx[:, 1], brow @ xx[:, 2]], [brow2 @ xx[:, 1], brow2 @ xx[:, 2]]])
                        dlev, dlev2 = np.linalg.solve(A2, -np.array([gnum + brow @ xx[:, 0], gnum2 + brow2 @ xx[:, 0]]))
                        dx = xx[:, 0] + dlev * xx[:, 1] + dlev2 * xx[:, 2]
                    elif self._direct:                               # LAPACK's dgbsv on the band array kept between iterations
                        J /= big[lay.rows]
                        rhs = (-res / big)[:, None] if level is None else np.c_[-res / big, -bcol / big]
                        _, _, xx, info = lapack.dgbsv(kb, kb, AB, rhs, 1, 1)
                        if info != 0:
                            return None
                    elif level is None:
                        xx = solve_banded((kb, kb), J / big[lay.rows], (-res / big)[:, None], overwrite_ab=True, overwrite_b=True, check_finite=False)
                    else:
                        xx = solve_banded((kb, kb), J / big[lay.rows], np.c_[-res / big, -bcol / big], overwrite_ab=True, check_finite=False)
                    if cpl_on or (s2 is not None and level is not None):
                        pass
                    elif level is None:
                        dx = xx[:, 0]
                    else:
                        den = float(brow @ xx[:, 1])
                        dlev = -(gnum + float(brow @ xx[:, 0])) / den
                        dx = xx[:, 0] + dlev * xx[:, 1]
                except (np.linalg.LinAlgError, ValueError, ZeroDivisionError):
                    return None
            if _probe is not None:                               # the tests' step probe (coupled stacks): the Newton step
                _probe["dx"] = dx.copy()
                return None
            if not np.all(np.isfinite(dx)):
                return None
            step = max(np.max(np.abs(dx[every])) / (2.0 * vt), np.max(np.abs(dx[iv])) / 2.0,
                       np.max(np.abs(dx[iu])) / 3.0, np.max(np.abs(dx[iw])) / 3.0)
            if solved:
                step = max(step, np.max(np.abs(dx[majE[:-1]])) / 3.0, np.max(np.abs(dx[majH[1:]])) / 3.0)
            if level is not None:
                step = max(step, abs(dlev) / (2.0 * vt))
            if s2 is not None:
                step = max(step, np.max(np.abs(dx[ic])) / 2.0)
                if level is not None:
                    step = max(step, abs(dlev2) / (2.0 * vt))
            f = 1.0 / max(step, 1.0)
            psi += f * dx[every]
            if s2 is not None:
                vc += f * dx[ic]
                if level is not None:
                    level2 += f * dlev2
                    self._level2 = level2
            v += f * dx[iv]
            u += f * dx[iu]
            w += f * dx[iw]
            if solved:
                lE += f * dx[majE[:-1]]
                lH += f * dx[majH[1:]]
            if level is not None:
                level += f * dlev
                self._level = level
            if step * max(2.0 * vt, 3.0) < 1e-9 and f == 1.0:
                a, n, p = np.exp(v), np.exp(u), np.exp(w)
                if s2 is not None:
                    a = np.r_[a, np.exp(vc)]
                if solved:
                    self._maj = (lE, lH)
                    self._maj_full = (np.r_[np.exp(lE), np.exp(lnfE + u[0])], np.r_[np.exp(lnfH + w[N]), np.exp(lH)])
                    if fd is not None:
                        self._maj_full[0][-1], self._maj_full[1][0] = self._shared_fd(u[0], w[N])
                self._skin_update(psi, V, self._maj_full if solved else None)
                if cpl_on:                                       # the interface laws of the converged ions
                    rec_l, rec_r, _ = self._eff_recs(np.exp(v), np.exp(vc) if s2 is not None else None)
                if sto:
                    Jc = self._flux_current(psi, n, p)
                elif fd is None:
                    Rl = col._surface(rec_l, 1.0, 1.0, n[0], p[0])[0]
                    Rr = col._surface(rec_r, 1.0, 1.0, n[N], p[N])[0]
                    Jc = Q_E * (float(np.sum(vol * G)) - float(np.sum(vol * col._bulk(n, p)[0])) - Rl - Rr)
                else:
                    mun, dmun = self._fdmu(u - lnNc)
                    mup, dmup = self._fdmu(w - lnNv)
                    gam = np.exp(-mun - mup)
                    Rl = self._surface_fd(rec_l, n[0], p[0], gam[0], dmun[0], dmup[0])[0]
                    Rr = self._surface_fd(rec_r, n[N], p[N], gam[N], dmun[N], dmup[N])[0]
                    Jc = Q_E * (float(np.sum(vol * G)) - float(np.sum(vol * self._bulk_fd(n, p, gam, dmun, dmup)[0])) - Rl - Rr)
                return psi, a, n, p, it, Jc, Fa
        return None

    def frozen_state(self, V, vacancies, illumination=1.0, start=None):
        """As :meth:`frozen`, by the Newton iteration on all unknowns (Gummel as the fall-back)."""
        self.carriers.gscale = illumination
        st0 = start if start is not None else self.frozen(V, vacancies, illumination)
        if start is None:
            return st0
        psi = st0.psi + (self.x - self.x[0]) / (self.x[-1] - self.x[0]) * (V - st0.V)
        r = self._coupled(V, psi, self._ions_of(vacancies), st0.n, st0.p, a_old=self._ions_of(vacancies))
        if r is None:
            return self.frozen(V, vacancies, illumination, start=start)
        psi, a, n, p, it, Jc, _ = r
        mj = self._maj_full if self.majority == "solved" else (None, None)
        return StackState(V=V, J=Jc, psi=psi, **self._ions_kw(a), n=n, p=p, passes=it, illumination=illumination,
                          etl_major=mj[0], htl_major=mj[1])

    def scan(self, v_start, v_end, rate, steps=400, start=None, illumination=1.0, keep=False, method="bdf2", rtol=None,
             max_steps=20000, series_resistance=None):
        """A scan in time from ``start`` (a :class:`StackState`; default the state at rest at ``v_start`` in the dark,
        the light switched on at t = 0) to ``v_end`` at ``rate`` (V/s, positive).
        ``method``: "bdf2" (``steps`` equal steps of the second-order backward differentiation formula; its first step
        and every halved step by implicit Euler), "euler" (``steps`` equal implicit Euler steps) or "adaptive" (BDF2
        with steps chosen by an estimate of the local error, ``rtol`` (default ADAPTIVE_RTOL) relative to the vacancy
        densities and to q times the generation for the current; ``steps`` then only sets the largest voltage step,
        1/50 of the branch or less). A step that does not converge is cut in halves (at most six times).
        With ``keep`` every state is kept; without, the scan keeps the states that :meth:`scan_figures` needs.

        ``series_resistance`` (Ohm cm2, > 0): an external series resistance R_s. ``v_start`` and ``v_end`` are then
        terminal voltages, ramped at ``rate``; the scan is a :meth:`transient` with the resistor as its load (adaptive
        steps, ``rtol``), recorded at ``steps`` + 1 equally spaced terminal voltages, from ``start`` (default: the state
        at rest at the terminal voltage ``v_start`` under ``illumination``, with the resistance). It returns a
        :class:`StackTransient` with the cell's voltage ``V``, the terminal voltage ``V_terminal`` and ``rate``; the
        figures of merit of the terminal curve are ``iv_figures(V_terminal, J)``."""
        if series_resistance is not None and _series(series_resistance) > 0.0:
            Rs = _series(series_resistance)
            if not rate > 0 or v_end == v_start:
                raise ValueError("PVKStack.scan: a positive rate and different end voltages")
            T = abs(v_end - v_start) / rate
            sg = 1.0 if v_end > v_start else -1.0
            if start is None:
                start = self.rest(v_start, illumination=illumination, series_resistance=Rs)
            tt = np.linspace(0.0, T, int(steps) + 1)
            out = self.transient(tt[1:], lambda t: v_start + sg * rate * t, illumination=illumination, start=start,
                                 rtol=rtol, keep=keep, max_steps=max(int(max_steps), 200000), series_resistance=Rs)
            for name in ("t", "V", "J", "J_carriers", "number", "newton", "V_terminal"):
                first = {"t": 0.0, "V": start.V, "J": start.J, "J_carriers": start.J, "number": np.nan, "newton": 0,
                         "V_terminal": start.V - start.J * Rs}[name]
                setattr(out, name, np.concatenate([[first], getattr(out, name)]))
            out.rate = float(rate)
            return out
        if start is None:
            start = self.rest(v_start, illumination=0.0)
        if method not in ("bdf2", "euler", "adaptive"):
            raise ValueError('PVKStack.scan: method must be "bdf2", "euler" or "adaptive"')
        self.carriers.gscale = illumination
        a_ = self.dev.absorber
        b, eps = a_.thickness, a_.eps_r * EPS_0
        vol = self.carriers.vol
        span = abs(v_end - v_start)
        sgn = 1.0 if v_end >= v_start else -1.0
        solved = self.majority == "solved"
        if solved:
            self._maj = self._major_of(start) or self._major_start(start.V, start.psi)
        jg = Q_E * float(np.sum(vol * self.carriers.G)) * max(illumination, 1e-3) + 1e-30
        ramp = (self.x - self.x[0]) / (self.x[-1] - self.x[0])
        # history of accepted steps: t, V, psi, ln a, ln n, ln p, majority logs, e = psi(0) - psi(b), J
        hist = [dict(t=0.0, V=float(start.V), psi=start.psi, a=start._ions, n=start.n, p=start.p,
                     maj=self._maj if solved else None, J=np.nan, st=start)]
        # the start enters the predictor and the error estimate only if it is a state of the same illumination (a scan
        # that switches the light on at t = 0 starts from a state that is not on the solution of the scan)
        usable = [1 if start.illumination == illumination else 0]
        out = {k: [] for k in ("V", "t", "J", "Jc", "num", "it")}
        num2 = []
        states = []
        adaptive = method == "adaptive"
        rtol = ADAPTIVE_RTOL if rtol is None else rtol
        dv_max = span / max(min(steps, 50), 1)                  # adaptive: the largest voltage step

        def predict(h):
            """Starting point of the Newton iteration for a step h after the last: the quadratic through the last three
            solutions in time (the straight line through the last two while only two exist; the logarithms of the
            densities), or the last with psi shifted by the voltage ramp."""
            q = hist[-1]
            v1 = q["V"] + sgn * rate * h
            if not self.predictor or usable[0] < 2:
                return (q["psi"] + ramp * (v1 - q["V"]), q["a"], q["n"], q["p"], q["maj"])
            o = hist[-2]
            if self.predictor in (True, "quadratic") and usable[0] >= 3:
                z = hist[-3]
                t0, t1, t2 = z["t"], o["t"], q["t"]
                t3 = t2 + h
                L0 = (t3 - t1) * (t3 - t2) / ((t0 - t1) * (t0 - t2))
                L1 = (t3 - t0) * (t3 - t2) / ((t1 - t0) * (t1 - t2))
                L2 = (t3 - t0) * (t3 - t1) / ((t2 - t0) * (t2 - t1))
                lin = lambda x2, x1, x0: L2 * x2 + L1 * x1 + L0 * x0
                geo = lambda x2, x1, x0: np.exp(L2 * np.log(x2) + L1 * np.log(x1) + L0 * np.log(x0))
                maj = None
                if solved:
                    maj = (lin(q["maj"][0], o["maj"][0], z["maj"][0]), lin(q["maj"][1], o["maj"][1], z["maj"][1]))
                return (lin(q["psi"], o["psi"], z["psi"]), geo(q["a"], o["a"], z["a"]), geo(q["n"], o["n"], z["n"]),
                        geo(q["p"], o["p"], z["p"]), maj)
            r = h / (q["t"] - o["t"])
            lin = lambda x1, x0: x1 + r * (x1 - x0)
            geo = lambda x1, x0: x1 * (x1 / x0) ** r
            maj = None
            if solved:
                maj = (lin(q["maj"][0], o["maj"][0]), lin(q["maj"][1], o["maj"][1]))
            return (lin(q["psi"], o["psi"]), geo(q["a"], o["a"]), geo(q["n"], o["n"]), geo(q["p"], o["p"]), maj)

        sto = self.carrier_storage

        def S_of(q):
            """The stored carriers of a history entry, kept in it."""
            if "S" not in q:
                q["S"] = self._stored(q["n"], q["p"], maj=q["maj"])
            return q["S"]

        def advance(g, a_old, v0, v1, h, older, h_prev, depth=0, s_old=None, s_older=None):
            if solved and g[4] is not None:
                self._maj = g[4]
            if sto and depth == 0 and s_old is None:
                s_old = S_of(hist[-1])
                s_older = S_of(hist[-2]) if older is not None else None
            r = self._coupled(v1, g[0], g[1], g[2], g[3], a_old=a_old, dt=h, a_older=older, dt_prev=h_prev,
                              s_old=s_old, s_older=s_older)
            if r is not None:
                return r, depth
            if depth >= 6:
                raise PVKSolveError("picaflor.pvk.stack: a time step did not converge after six halvings. "
                                    "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
            if solved:
                self._maj = hist[-1]["maj"]
            q = hist[-1]
            vm = 0.5 * (v0 + v1)
            r1, _ = advance((q["psi"] + ramp * (vm - v0), a_old, q["n"], q["p"], None), a_old, v0, vm, h / 2, None, None, depth + 1,
                            s_old=S_of(q) if sto else None)
            g2 = (r1[0] + ramp * (v1 - vm), r1[1], r1[2], r1[3], None)
            s1 = self._stored(r1[2], r1[3], maj=self._maj) if sto else None
            r2, _ = advance(g2, r1[1], vm, v1, h / 2, None, None, depth + 1, s_old=s1)
            return r2[:4] + (r1[4] + r2[4],) + r2[5:], depth + 1

        def total(r, h, older_ok):
            """Terminal current of a converged step: carriers, vacancy flux, displacement (same formula as the step)."""
            psi, Fa = r[0], r[6]
            ion = Q_E * float(np.sum(Fa * self.carriers.h)) / b
            ps = psi[self.sl]
            e1 = ps[0] - ps[-1]
            q = hist[-1]
            e0 = q["psi"][self.sl][0] - q["psi"][self.sl][-1]
            if older_ok and len(hist) >= 2 and method != "euler":
                o = hist[-2]
                k0, k1, k2 = _bdf2(h / (q["t"] - o["t"]))
                ep = o["psi"][self.sl][0] - o["psi"][self.sl][-1]
                de = (k0 * e1 + k1 * e0 + k2 * ep) / h
            else:
                de = (e1 - e0) / h
            return r[5] + ion + eps * de / b

        def accept(r, h, Jt, v1, it):
            psi, a, n, p = r[:4]
            q = hist[-1]
            hist.append(dict(t=q["t"] + h, V=v1, psi=psi, a=a, n=n, p=p, maj=self._maj if solved else None, J=Jt, st=None))
            usable[0] += 1
            if len(hist) > 4:
                hist.pop(0)
            out["V"].append(v1)
            out["t"].append(q["t"] + h)
            out["J"].append(Jt)
            out["Jc"].append(r[5])
            out["num"].append(float(np.sum(vol * self._split(a)[0])) / (b * self.N0))
            if self.s2 is not None:
                num2.append(float(np.sum(vol * self._split(a)[1])) / (b * self.s2.density))
            out["it"].append(it)
            mj = self._maj_full if solved else (None, None)
            st = StackState(V=v1, J=Jt, psi=psi, **self._ions_kw(a), n=n, p=p, passes=it, illumination=illumination,
                            etl_major=mj[0], htl_major=mj[1])
            hist[-1]["st"] = st
            states.append(st)
            if not keep and len(states) > 3:                      # keep only what scan_figures may need
                k = len(states) - 4
                o = states[k]
                if o is not None and not self._near_feature(states, k):
                    states[k] = None

        if not adaptive:
            dt = span / rate / steps
            V = np.linspace(v_start, v_end, steps + 1)[1:]
            for v1 in V:
                q = hist[-1]
                older = hist[-2]["a"] if (method == "bdf2" and len(hist) >= 2) else None
                h_prev = (q["t"] - hist[-2]["t"]) if older is not None else None
                g = predict(dt)
                r, depth = advance(g, q["a"], q["V"], float(v1), dt, older, h_prev)
                Jt = total(r, dt, older is not None)
                accept(r, dt, Jt, float(v1), r[4])
        else:
            h = span / rate * 1e-7
            h_max = dv_max / rate
            nstep, rejected = 0, 0
            while abs(hist[-1]["V"] - v_end) > 1e-12 * max(1.0, span):
                q = hist[-1]
                left = abs(v_end - q["V"]) / rate
                h = min(h, h_max)
                if h >= left * (1 - 1e-9) or left - h < 0.05 * h:      # end exactly at v_end
                    h = left
                v1 = v_end if h == left else q["V"] + sgn * rate * h
                use2 = len(hist) >= 2
                older = hist[-2]["a"] if use2 else None
                h_prev = (q["t"] - hist[-2]["t"]) if use2 else None
                g = predict(h)
                r, depth = advance(g, q["a"], q["V"], float(v1), h, older, h_prev)
                Jt = total(r, h, use2 and depth == 0)
                early = usable[0] < 3
                if not early and depth == 0:
                    est = self._error_estimate(hist, r, Jt, h, rtol, jg)
                else:
                    est = 0.0 if early else 1.0
                if est <= 1.0 or early:
                    accept(r, h, Jt, float(v1), r[4])
                    nstep += 1
                    fac = 1.0 if early else min(2.0, max(0.2, 0.9 * max(est, 1e-12) ** (-1.0 / 3.0)))
                    h = h * fac
                else:
                    rejected += 1
                    h = h * max(0.2, 0.9 * est ** (-1.0 / 3.0))
                if solved:
                    self._maj = hist[-1]["maj"]
                if nstep + rejected > max_steps:
                    raise PVKSolveError("picaflor.pvk.stack: the adaptive scan took more than max_steps steps. "
                                        "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
            self._rejected = rejected
        lastq = hist[-1]
        last = lastq["st"]
        t = np.array(out["t"])
        return StackScan(V=np.array(out["V"]), J=np.array(out["J"]), J_carriers=np.array(out["Jc"]), t=t,
                         number=np.array(out["num"]), newton=np.array(out["it"]), last=last,
                         states=states if keep else [], kept=states, rate=rate, start=start, illumination=illumination,
                         method=method, number2=np.array(num2) if self.s2 is not None else None)

    def transient(self, times, voltage, illumination=1.0, start=None, rtol=None, open_circuit=False, keep=False,
                  h_first=None, max_steps=200000, jumps=(), load=None, series_resistance=None):
        """A march in time by the adaptive BDF2 of :meth:`scan`, landing on every output time of ``times``
        (s, increasing, > 0). ``voltage`` and ``illumination`` (the scale of the generation) are numbers or functions
        of t, taken at the new time of each step; a jump at t = 0 is a step. ``start``: the state at t = 0 (default the
        state at rest at voltage(0+) under illumination(0+)). ``open_circuit``: the voltage is an unknown, each step
        solved by secant steps on it until the terminal current meets the acceptance below. ``jumps``: times
        (> 0) where the voltage or the light jumps; the march lands on each and restarts there from the state with the
        carriers at the new conditions and the ions as they are (as at t = 0). The step that lands on a jump takes the
        functions just before it and the restart just after it (at t (1 -+ 1e-12)), so the value a function returns at
        the jump time itself does not matter. A jump that is not listed is found by the march: when a step fails or
        is rejected, the functions are bisected over that step, and a change of more than 1e-6 (V, or of the
        illumination) within 2.5e-13 of the time is taken as a jump there (``StackTransient.jumps`` lists the jumps
        the march took). Listing the jumps saves the failed steps. Without ``carrier_storage`` the carriers
        are quasi-static, and at open circuit a jump of the light moves the voltage at once to the open-circuit voltage
        of the frozen ions (the charging of the geometric and chemical capacitance, microseconds and less, is not
        resolved); with it a jump of the light leaves the carriers as they are and the march resolves their charging (a
        jump of the voltage still moves the carriers at once). At open circuit a step is accepted when
        ``|J| <= max(1e-10 q G, |dJ/dV| 1e-12 V)`` (G unscaled). ``load``: the cell in a circuit, a function
        ``load(V, t)`` giving the current density (A/cm2, positive for photocurrent) that the rest of the circuit carries
        at the cell voltage V; the voltage is then an unknown, each step solved as at open circuit for
        ``J - load(V, t) = 0`` with the same acceptance on that difference (open circuit is the load 0; ``voltage`` is
        then used only for the default ``start``, which should be given: a state that satisfies the load at t = 0). A
        load with the attribute ``wants_carriers = True`` is called as ``load(V, t, carriers=(n, p))`` with the
        perovskite's carrier densities of the trial state; a load with a method ``accept(t, V, carriers, restart)``
        has it called after every accepted step and after every restart at a jump (a circuit that stores charge
        keeps its history there). A jump of the load in time is taken like a jump of the
        voltage (its change is measured as a voltage: over the load's slope in V, at least q G per volt). The current
        returned is the cell's own. ``series_resistance`` (Ohm cm2): an external series resistance R_s; ``voltage`` is
        then the terminal voltage V_T(t) and the cell's voltage V is the unknown of each step, V - J R_s = V_T(t) with
        J the cell's total current (the resistor is the load (V - V_T(t)) / R_s); the default ``start`` is the state at
        rest at V_T(0+) with the resistance, and the result's ``V`` is the cell's voltage, its ``V_terminal`` V - J R_s.
        Not with ``open_circuit`` or ``load``. Returns a :class:`StackTransient`."""
        if series_resistance is not None:
            Rs = _series(series_resistance)
            if open_circuit or load is not None:
                raise ValueError("PVKStack.transient: series_resistance is not available with open_circuit or load")
            if Rs > 0.0:
                Vt = voltage if callable(voltage) else (lambda t, v=float(voltage): v)
                gt = illumination if callable(illumination) else (lambda t, g=float(illumination): g)
                if start is None:
                    t00 = float(np.asarray(times, float)[0]) * 1e-9
                    start = self.rest(float(Vt(t00)), illumination=float(gt(t00)), series_resistance=Rs)
                out = self.transient(times, voltage, illumination=illumination, start=start, rtol=rtol, keep=keep,
                                     h_first=h_first, max_steps=max_steps, jumps=jumps, load=_SeriesLoad(Vt, Rs))
                out.V_terminal = out.V - out.J * Rs
                return out
        times = np.asarray(times, float)
        free = open_circuit or load is not None                  # the voltage is an unknown
        took = getattr(load, "accept", None) if load is not None else None
        wants = load is not None and bool(getattr(load, "wants_carriers", False))

        def Lf(Vx, tx, n_, p_):
            """The current the load carries at the cell voltage Vx and the time tx."""
            return float(load(Vx, tx, carriers=(n_, p_)) if wants else load(Vx, tx))
        Vf = voltage if callable(voltage) else (lambda t, v=float(voltage): v)
        gf = illumination if callable(illumination) else (lambda t, g=float(illumination): g)
        t0p = times[0] * 1e-9
        if start is None:
            start = self.rest(float(Vf(t0p)), illumination=float(gf(t0p)))
        a_ = self.dev.absorber
        b, eps = a_.thickness, a_.eps_r * EPS_0
        vol = self.carriers.vol
        solved = self.majority == "solved"
        if solved:
            self._maj = self._major_of(start) or self._major_start(start.V, start.psi)
        jg0 = Q_E * float(np.sum(vol * self.carriers.G)) + 1e-30          # q G at illumination 1
        rtol = ADAPTIVE_RTOL if rtol is None else rtol
        ramp = (self.x - self.x[0]) / (self.x[-1] - self.x[0])
        sto = self.carrier_storage
        at_jump = [False]                                        # the step in hand lands on a jump

        def te(t1):
            """The time at which the protocol is read for a step that ends at t1: just before t1 where a jump is."""
            return t1 * (1.0 - 1e-12) if at_jump[0] else t1

        same_v = free or abs(float(Vf(t0p)) - start.V) < 1e-12
        cont = same_v and (sto or abs(float(gf(t0p)) - start.illumination) < 1e-12)
        if not cont:
            # a step of the voltage or the light at t = 0: the carriers follow at once, the ions not; the march starts
            # from that state (t = 0+), so the jump's own displacement current (a delta at t = 0) is not smeared over
            # the first step
            start = self._jumped(start, start.V if free else float(Vf(t0p)), float(gf(t0p)), free,
                                 None if load is None else (lambda v, s: Lf(v, t0p, s.n, s.p)))
            if solved:
                self._maj = self._major_of(start)
            cont = True
        usable = [1 if cont else 0]
        hist = [dict(t=0.0, V=float(start.V), psi=start.psi, a=start._ions, n=start.n, p=start.p,
                     maj=self._maj if solved else None, J=np.nan)]
        out = {k: [] for k in ("t", "V", "J", "Jc", "num", "it")}
        num2 = []
        states = []

        def predict(h):
            q = hist[-1]
            if not self.predictor or usable[0] < 2:
                return q["psi"], q["a"], q["n"], q["p"], q["maj"], q["V"]
            o = hist[-2]
            if usable[0] >= 3:
                z = hist[-3]
                t0, t1, t2 = z["t"], o["t"], q["t"]
                t3 = t2 + h
                L = ((t3 - t1) * (t3 - t2) / ((t0 - t1) * (t0 - t2)), (t3 - t0) * (t3 - t2) / ((t1 - t0) * (t1 - t2)),
                     (t3 - t0) * (t3 - t1) / ((t2 - t0) * (t2 - t1)))
                lin = lambda k: L[2] * q[k] + L[1] * o[k] + L[0] * z[k]                                   # noqa: E731
                geo = lambda k: np.exp(L[2] * np.log(q[k]) + L[1] * np.log(o[k]) + L[0] * np.log(z[k]))  # noqa: E731
                maj = None if not solved else tuple(L[2] * q["maj"][j] + L[1] * o["maj"][j] + L[0] * z["maj"][j] for j in (0, 1))
            else:
                r = h / (q["t"] - o["t"])
                lin = lambda k: q[k] + r * (q[k] - o[k])                                                  # noqa: E731
                geo = lambda k: q[k] * (q[k] / o[k]) ** r                                                  # noqa: E731
                maj = None if not solved else tuple(q["maj"][j] + r * (q["maj"][j] - o["maj"][j]) for j in (0, 1))
            return lin("psi"), geo("a"), geo("n"), geo("p"), maj, float(lin("V"))

        def S_of(q):
            """The stored carriers of a history entry, kept in it."""
            if "S" not in q:
                q["S"] = self._stored(q["n"], q["p"], maj=q["maj"])
            return q["S"]

        def step_at(g, V1, h, depth=0):
            """One step of length h from the last accepted state to voltage V1 (halved by implicit Euler if needed)."""
            q = hist[-1]
            use2 = len(hist) >= 2 and depth == 0
            older = hist[-2]["a"] if use2 else None
            h_prev = (q["t"] - hist[-2]["t"]) if use2 else None
            if solved:
                self._maj = g[4] if g[4] is not None else q["maj"]
            self.carriers.gscale = float(gf(te(q["t"] + h)))
            so = (S_of(q), S_of(hist[-2]) if use2 else None) if sto else (None, None)
            r = self._coupled(V1, g[0] + ramp * (V1 - g[5]), g[1], g[2], g[3], a_old=q["a"], dt=h, a_older=older, dt_prev=h_prev,
                              s_old=so[0], s_older=so[1])
            if r is not None:
                return r, depth
            if free:                                            # the march shortens the step (J(V) stays one formula)
                raise _HalveAgain()
            if depth >= 6:
                raise PVKSolveError("picaflor.pvk.stack: a step of the transient did not converge after six halvings. "
                                    "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
            # halves by implicit Euler: the first to the middle of the step, the second from there
            tm = q["t"] + h / 2
            Vm = V1 if free else float(Vf(tm))
            self.carriers.gscale = float(gf(tm))
            if solved:
                self._maj = q["maj"]
            r1 = self._coupled(Vm, q["psi"] + ramp * (Vm - q["V"]), q["a"], q["n"], q["p"], a_old=q["a"], dt=h / 2,
                               s_old=S_of(q) if sto else None)
            if r1 is None:
                raise _HalveAgain()
            self.carriers.gscale = float(gf(te(q["t"] + h)))
            s1 = self._stored(r1[2], r1[3], maj=self._maj) if sto else None
            r2 = self._coupled(V1, r1[0] + ramp * (V1 - Vm), r1[1], r1[2], r1[3], a_old=r1[1], dt=h / 2, s_old=s1)
            if r2 is None:
                raise _HalveAgain()
            return r2[:4] + (r1[4] + r2[4],) + r2[5:], depth + 1

        def total(r, h, depth):
            psi, Fa = r[0], r[6]
            ion = Q_E * float(np.sum(Fa * self.carriers.h)) / b
            e = lambda ps: ps[self.sl][0] - ps[self.sl][-1]                                               # noqa: E731
            q = hist[-1]
            if len(hist) >= 2 and depth == 0:
                o = hist[-2]
                k0, k1, k2 = _bdf2(h / (q["t"] - o["t"]))
                de = (k0 * e(psi) + k1 * e(q["psi"]) + k2 * e(o["psi"])) / h
            else:
                de = (e(psi) - e(q["psi"])) / h
            return r[5] + ion + eps * de / b

        def solve(h):
            """The step of length h: at the voltage of the protocol, or at open circuit by secant steps on V."""
            g = predict(h)
            t1 = hist[-1]["t"] + h
            if not free:
                V1 = float(Vf(te(t1)))
                r, depth = step_at(g, V1, h)
                return r, depth, V1, total(r, h, depth), 1
            tl = te(t1)

            def resid(r, d, Vx):
                """What the step drives to zero: the cell's current less the load's (at open circuit the current)."""
                J = total(r, h, d)
                return J if load is None else J - Lf(Vx, tl, r[2], r[3])

            def whole(F, r, d):
                """The cell's current of a trial whose residual is F (with a load: the cell's own, not F plus the
                load's, whose round-off a stiff circuit would carry into the error estimate)."""
                return F if load is None else total(r, h, d)
            tol0 = 1e-10 * jg0
            tol = tol0                          # raised to |dJ/dV| x 1e-12 V once the slope is known
            Va = g[5]
            ra, da = step_at(g, Va, h)
            Ja = resid(ra, da, Va)
            n_solves = 1
            if abs(Ja) <= tol:
                return ra, da, Va, whole(Ja, ra, da), n_solves
            box = {"best": (abs(Ja), ra, da, Va, Ja), "n": 0, "r": ra, "V": Va, "slope": 0.0}
            if sto and solved:
                box["maj0"] = (self._maj, self._maj_full)

            def at(Vx):
                gx = (box["r"][0], box["r"][1], box["r"][2], box["r"][3], self._maj if solved else None, box["V"])
                rx, dx_ = step_at(gx, Vx, h)
                Jx = resid(rx, dx_, Vx)
                box.update(r=rx, V=Vx, n=box["n"] + 1)
                if abs(Jx) < box["best"][0]:
                    box["best"] = (abs(Jx), rx, dx_, Vx, Jx)
                    if sto and solved:                  # the layers' carriers of the best trial (their storage history)
                        box["maj"] = (self._maj, self._maj_full)
                return Jx
            # secant on V from a difference slope (the slope carries the geometric capacitance over h)
            Vb, Jb = Va + 1e-6, None
            for _ in range(20):
                Jb = at(Vb)
                if Vb != Va and Jb != Ja:
                    box["slope"] = abs((Jb - Ja) / (Vb - Va))
                    tol = max(tol0, box["slope"] * 1e-12)
                if abs(Jb) <= tol or Vb == Va or Jb == Ja:
                    break
                slope = (Jb - Ja) / (Vb - Va)
                Va, Ja = Vb, Jb
                Vb = Va - Ja / slope
                if abs(Vb - box["best"][3]) > 0.01:
                    break
            best = box["best"]
            if best[0] > tol:
                # fall-back: a bracket within 10 mV of the best trial and Brent's method on J(V)
                a0, fa0 = best[3], best[4]
                for dv in (1e-6, 1e-5, 1e-4, 1e-3, 1e-2):
                    b0 = a0 + (dv if fa0 > 0 else -dv)
                    fb0 = at(b0)
                    if fa0 * fb0 <= 0:
                        try:                            # the end values are solved again (their Newton paths differ)
                            brentq(at, min(a0, b0), max(a0, b0), xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=100)
                        except (ValueError, RuntimeError):
                            pass
                        break
                    b1 = a0 - (dv if fa0 > 0 else -dv)
                    fb1 = at(b1)
                    if fa0 * fb1 <= 0:
                        try:                            # the end values are solved again (their Newton paths differ)
                            brentq(at, min(a0, b1), max(a0, b1), xtol=1e-15, rtol=4 * np.finfo(float).eps, maxiter=100)
                        except (ValueError, RuntimeError):
                            pass
                        break
                best = box["best"]
            n_solves += box["n"]
            if best[0] <= max(1e-9 * jg0, box["slope"] * 1e-11):
                if sto and solved and best[1] is not ra and "maj" in box:
                    self._maj, self._maj_full = box["maj"]
                elif sto and solved and best[1] is ra:
                    self._maj, self._maj_full = box["maj0"]
                return best[1], best[2], best[3], whole(best[4], best[1], best[2]), n_solves
            raise _HalveAgain()

        def accept(r, h, V1, Jt, it, record):
            psi, a, n, p = r[:4]
            q = hist[-1]
            hist.append(dict(t=q["t"] + h, V=V1, psi=psi, a=a, n=n, p=p, maj=self._maj if solved else None, J=Jt))
            usable[0] += 1
            if len(hist) > 4:
                hist.pop(0)
            if took is not None:                                # a load that keeps a history of its own
                took(q["t"] + h, V1, (n, p), False)
            if record or keep:
                mj = self._maj_full if solved else (None, None)
                st = StackState(V=V1, J=Jt, psi=psi, **self._ions_kw(a), n=n, p=p, passes=it, illumination=float(gf(te(q["t"] + h))),
                                etl_major=mj[0], htl_major=mj[1])
                if keep:
                    states.append(st)
                if record:
                    out["t"].append(q["t"] + h)
                    out["V"].append(V1)
                    out["J"].append(Jt)
                    out["Jc"].append(r[5])
                    out["num"].append(float(np.sum(vol * self._split(a)[0])) / (b * self.N0))
                    if self.s2 is not None:
                        num2.append(float(np.sum(vol * self._split(a)[1])) / (b * self.s2.density))
                    out["it"].append(it)
                    hist[-1]["st"] = st

        jumps = sorted(float(t) for t in jumps if 0.0 < t < times[-1])
        times_all = np.unique(np.r_[times, jumps])               # the march lands on both
        is_out = list(np.isin(times_all, times))
        is_jump = list(np.isin(times_all, jumps))
        times_all = list(times_all)
        taken = []                                               # the jumps the march took
        h0 = h_first if h_first is not None else times[-1] * 1e-9

        def restart(Jt):
            """After a jump at the last accepted time: the carriers at the new conditions, the ions as they are, the
            history cleared."""
            q = hist[-1]
            tj = q["t"]
            mj = self._maj_full if solved else (None, None)
            tq = tj * (1 + 1e-12)
            st = StackState(V=q["V"], J=Jt, psi=q["psi"], **self._ions_kw(q["a"]), n=q["n"], p=q["p"],
                            illumination=float(gf(tj * (1 - 1e-12))), etl_major=mj[0], htl_major=mj[1])
            if not (sto and (free or abs(float(Vf(tq)) - st.V) < 1e-12)):
                if took is not None:
                    load.jumping = True                         # the circuit's stored charge moves at once with the jump
                try:
                    st = self._jumped(st, st.V if free else float(Vf(tq)), float(gf(tq)), free,
                                      None if load is None else (lambda v, s: Lf(v, tq, s.n, s.p)))
                finally:
                    if took is not None:
                        load.jumping = False
            else:                                               # with storage a jump of the light: the carriers as they are
                st.illumination = float(gf(tq))
            hist[:] = [dict(t=tj, V=float(st.V), psi=st.psi, a=st._ions, n=st.n, p=st.p,
                            maj=self._major_of(st) if solved else None, J=np.nan)]
            if took is not None:
                took(tq, float(st.V), (st.n, st.p), True)
            usable[0] = 1
            taken.append(tj)

        def change(ta, tb):
            dg = abs(float(gf(tb)) - float(gf(ta)))
            if load is not None:
                # the load's change at the last state as a voltage: over its slope in V (a stiff circuit moves its
                # current much for a small change of its own voltage), at least q G per volt
                q = hist[-1]
                la, lb = Lf(q["V"], ta, q["n"], q["p"]), Lf(q["V"], tb, q["n"], q["p"])
                slope = abs(Lf(q["V"] + 1e-6, tb, q["n"], q["p"]) - lb) / 1e-6
                return max(dg, abs(lb - la) / max(slope, jg0))
            return dg if open_circuit else max(dg, abs(float(Vf(tb)) - float(Vf(ta))))

        def find_jump(t, h):
            """A jump of the protocol in (t, t + h] that is not listed: the time, bracketed within 2.5e-13 of it by
            bisection towards the half with the larger change, if the change left there exceeds 1e-6; else None."""
            lo, hi = (t if t > 0 else min(t0p, 0.5 * h)), t + h
            if taken and abs(lo - taken[-1]) <= 1e-12 * lo:      # just restarted here: read after that jump
                lo = lo * (1 + 1e-12)
            if hi <= lo or change(lo, hi) <= 1e-6:
                return None
            for _ in range(200):
                if hi - lo <= 2.5e-13 * hi:
                    break
                mid = 0.5 * (lo + hi)
                if mid <= lo or mid >= hi:
                    break
                if change(lo, mid) >= change(mid, hi):
                    hi = mid
                else:
                    lo = mid
            if hi - lo > 2.5e-13 * hi or change(lo, hi) <= 1e-6:
                return None
            return 0.5 * (lo + hi)

        def unlisted(t, h, k_out):
            """Takes a jump found in the step that failed: True if the march goes on from a new landing or a restart."""
            tj = find_jump(t, h)
            if tj is None:
                return False
            if tj - t <= 1e-12 * tj:                             # at the time already reached
                if t <= 0:
                    return False
                restart(hist[-1]["J"])
                return True
            for k in range(k_out, len(times_all)):               # a landing already there (an output time)
                if abs(times_all[k] - tj) <= 1e-12 * tj:
                    if is_jump[k]:
                        return False
                    is_jump[k] = True
                    return True
                if times_all[k] > tj:
                    times_all.insert(k, tj)
                    is_out.insert(k, False)
                    is_jump.insert(k, True)
                    return True
            return False

        h = h0
        k_out, steps, rejected, solves = 0, 0, 0, 0
        h_max = times[-1] / 10.0
        while k_out < len(times_all):
            t = hist[-1]["t"]
            left = times_all[k_out] - t
            h = min(h, h_max)
            h_free = h
            land = h >= left * (1 - 1e-9) or left - h < 0.05 * h
            if land:
                h = left
            at_jump[0] = bool(land and is_jump[k_out])
            try:
                r, depth, V1, Jt, ns = solve(h)
            except _HalveAgain:
                rejected += 1
                if unlisted(t, h, k_out):
                    if usable[0] == 1 and taken and taken[-1] == t:      # restarted here
                        h = h0
                    if solved:
                        self._maj = hist[-1]["maj"]
                    continue
                h *= 0.25
                if h < times[-1] * 1e-16:
                    raise PVKSolveError("picaflor.pvk.stack: a step of the transient did not converge at any step length. "
                                        "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
                continue
            solves += ns
            early = usable[0] < 3
            if not early and depth == 0:
                est = self._error_estimate(hist, r, Jt, h, rtol, jg0 * max(float(gf(te(t + h))), 1e-3))
                if free:
                    q2, q1, q0 = hist[-1], hist[-2], hist[-3]
                    t3 = q2["t"] + h
                    Lv = ((t3 - q1["t"]) * (t3 - q2["t"]) / ((q0["t"] - q1["t"]) * (q0["t"] - q2["t"])),
                          (t3 - q0["t"]) * (t3 - q2["t"]) / ((q1["t"] - q0["t"]) * (q1["t"] - q2["t"])),
                          (t3 - q0["t"]) * (t3 - q1["t"]) / ((q2["t"] - q0["t"]) * (q2["t"] - q1["t"])))
                    k0, k1, k2 = _bdf2(h / (q2["t"] - q1["t"]))
                    h1 = q2["t"] - q1["t"]
                    Cb = -(k1 * h ** 3 + k2 * (h + h1) ** 3) / (6.0 * k0)
                    P = (t3 - q0["t"]) * (t3 - q1["t"]) * (t3 - q2["t"]) / 6.0
                    Vp = Lv[0] * q0["V"] + Lv[1] * q1["V"] + Lv[2] * q2["V"]
                    est = max(est, abs(Cb / (P - Cb) * (V1 - Vp)) / rtol)
            else:
                est = 0.0 if early else 1.0
            if est <= 1.0 or early:
                accept(r, h, V1, Jt, r[4], land and bool(is_out[k_out]))
                steps += 1
                if land and is_jump[k_out]:                     # restart after the jump, the history cleared
                    restart(Jt)
                    h = h0
                    k_out += 1
                    continue
                if land:
                    k_out += 1
                fac = 1.0 if early else min(2.0, max(0.2, 0.9 * max(est, 1e-12) ** (-1.0 / 3.0)))
                h = max(h * fac, h_free) if land else h * fac
            else:
                rejected += 1
                if unlisted(t, h, k_out):
                    if usable[0] == 1 and taken and taken[-1] == t:      # restarted here
                        h = h0
                else:
                    h = h * max(0.2, 0.9 * est ** (-1.0 / 3.0))
            if solved:
                self._maj = hist[-1]["maj"]
            if steps + rejected > max_steps:
                raise PVKSolveError("picaflor.pvk.stack: the transient took more than max_steps steps. "
                                    "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
        last = hist[-1].get("st")
        return StackTransient(t=np.array(out["t"]), V=np.array(out["V"]), J=np.array(out["J"]),
                              J_carriers=np.array(out["Jc"]), number=np.array(out["num"]), newton=np.array(out["it"]),
                              last=last, states=states, steps=steps, rejected=rejected, solves=solves,
                              jumps=np.array(taken), number2=np.array(num2) if self.s2 is not None else None)

    # ---- the unknowns as one vector, the current of a state (for the small-signal impedance)
    def _pack(self, st):
        lay = self._layout()
        x = np.zeros(lay.M)
        x[lay.every] = st.psi
        x[lay.iv], x[lay.iu], x[lay.iw] = np.log(st.vacancies), np.log(st.n), np.log(st.p)
        if self.s2 is not None:
            x[lay.ic] = np.log(st.ions2)
        if self.majority == "solved":
            x[lay.majE[:-1]] = np.log(st.etl_major[:-1])
            x[lay.majH[1:]] = np.log(st.htl_major[1:])
        return x

    def _unpack(self, x, V, ref):
        lay = self._layout()
        psi = x[lay.every].copy()
        u, w = x[lay.iu], x[lay.iw]
        mj = (None, None)
        if self.majority == "solved":
            ab_, vt = self.dev.absorber, self.vt
            lE, lH = x[lay.majE[:-1]], x[lay.majH[1:]]
            if self.fd is None:
                lnfE = np.log(self.Nc[0] / ab_.Nc) - (self.Ec[0] - ab_.Ec) / vt
                lnfH = np.log(self.Nv[2] / ab_.Nv) + (self.Ev[2] - ab_.Ev) / vt
                nl, pf = np.exp(lnfE + u[0]), np.exp(lnfH + w[-1])
            else:
                nl, pf = self._shared_fd(u[0], w[-1])
            mj = (np.r_[np.exp(lE), nl], np.r_[pf, np.exp(lH)])
        return StackState(V=V, J=np.nan, psi=psi, vacancies=np.exp(x[lay.iv]), n=np.exp(u), p=np.exp(w),
                          illumination=ref.illumination, etl_major=mj[0], htl_major=mj[1],
                          ions2=None if self.s2 is None else np.exp(x[lay.ic]))

    def _balance_current(self, st):
        """q (generation - recombination) of a state: the carriers' part of the terminal current (as in _coupled)."""
        col, vol = self.carriers, self.carriers.vol
        col.gscale = st.illumination
        G = col.gscale * col.G
        n, p = st.n, st.p
        N = len(n) - 1
        rec_l, rec_r = self._rec
        self._skin_update(st.psi, st.V, (st.etl_major, st.htl_major) if self.majority == "solved" else None)
        if self._cpl[0] is not None or self._cpl[1] is not None:
            rec_l, rec_r, _ = self._eff_recs(st.vacancies, getattr(st, "ions2", None))
        if self.fd is None:
            Rl = col._surface(rec_l, 1.0, 1.0, n[0], p[0])[0]
            Rr = col._surface(rec_r, 1.0, 1.0, n[N], p[N])[0]
            return Q_E * (float(np.sum(vol * G)) - float(np.sum(vol * col._bulk(n, p)[0])) - Rl - Rr)
        ab_ = self.dev.absorber
        mun, dmun = self._fdmu(np.log(n / ab_.Nc))
        mup, dmup = self._fdmu(np.log(p / ab_.Nv))
        gam = np.exp(-mun - mup)
        Rl = self._surface_fd(rec_l, n[0], p[0], gam[0], dmun[0], dmup[0])[0]
        Rr = self._surface_fd(rec_r, n[N], p[N], gam[N], dmun[N], dmup[N])[0]
        return Q_E * (float(np.sum(vol * G)) - float(np.sum(vol * self._bulk_fd(n, p, gam, dmun, dmup)[0])) - Rl - Rr)

    def _vacancy_flux(self, psi, a):
        """The vacancy flux of each perovskite cell (as in _coupled, cm-2 s-1)."""
        ab_ = self.dev.absorber
        d = np.diff(psi[self.sl]) / self.vt
        lim = self.dev.vacancy_limit
        q = d if lim is None else d + np.diff(-np.log1p(-a / lim))
        ca = ab_.vacancy_diffusivity / self.carriers.h
        return -ca * (bernoulli(-q) * a[1:] - bernoulli(q) * a[:-1])

    def _ion2_flux(self, psi, c):
        """The second ionic species' flux of each perovskite cell (as in _coupled, cm-2 s-1)."""
        s2 = self.s2
        q = s2.charge * np.diff(psi[self.sl]) / self.vt
        if s2.limit is not None:
            q = q + np.diff(-np.log1p(-c / s2.limit))
        cc = s2.diffusivity / self.carriers.h
        return -cc * (bernoulli(-q) * c[1:] - bernoulli(q) * c[:-1])

    def _jumped(self, st, V, illumination, open_circuit, load=None):
        """The state right after a jump of the voltage or the light: the carriers at the new conditions, the ions of
        ``st``; at open circuit the voltage where that state carries no current; with ``load`` (a function of the
        voltage and the state) the voltage where it carries the load's current."""
        if not open_circuit:
            out = self.frozen_state(V, st._ions, illumination, start=st)
            out.illumination = illumination
            return out
        jg = Q_E * float(np.sum(self.carriers.vol * self.carriers.G)) + 1e-30
        if load is None:
            f = lambda v: self.frozen_state(v, st._ions, illumination, start=st).J        # noqa: E731
        else:
            def f(v):
                s = self.frozen_state(v, st._ions, illumination, start=st)
                return s.J - load(v, s)
        lo = st.V
        flo = f(lo)
        if abs(flo) > 1e-12 * jg:
            step = 0.05 if flo > 0 else -0.05
            hi = lo + step
            fhi = f(hi)
            while flo * fhi > 0:
                lo, flo = hi, fhi
                hi = hi + step
                fhi = f(hi)
            lo = brentq(f, min(lo, hi), max(lo, hi), xtol=1e-12, rtol=1e-15)
        out = self.frozen_state(lo, st._ions, illumination, start=st)
        out.illumination = illumination
        return out

    @staticmethod
    def _near_feature(states, k):
        """Whether state k is within two states of a sign change of J or a local maximum of V J (kept for
        scan_figures)."""
        def J(i):
            return states[i].J if (0 <= i < len(states) and states[i] is not None) else None
        for i in range(k - 1, k + 3):
            a, b_ = J(i - 1), J(i)
            if a is not None and b_ is not None and a * b_ <= 0:
                return True
            c_ = J(i + 1)
            if a is not None and b_ is not None and c_ is not None and b_ > 0:
                Pm, P0, Pp = states[i - 1].V * a, states[i].V * b_, states[i + 1].V * c_
                if P0 >= Pm and P0 >= Pp and P0 > 0:
                    return True
        return False

    def _restep(self, sc, k, v):
        """The state at voltage v reached by one step of the scan's formula from state k of scan ``sc`` (k = -1: its
        start), the vacancies of state k - 1 as the older value of BDF2. Returns (J, state)."""
        st = sc.kept
        t = np.r_[0.0, sc.t]
        get = lambda i: sc.start if i < 0 else st[i]
        q = get(k)
        h = abs(v - q.V) / sc.rate
        if h <= 0.0:
            return q.J, q
        o = get(k - 1) if (k >= 0 and sc.method != "euler") else None
        h_prev = (t[k + 1] - t[k]) if o is not None else None
        self.carriers.gscale = sc.illumination
        if self.majority == "solved":
            self._maj = self._major_of(q) or self._major_start(q.V, q.psi)
        ramp = (self.x - self.x[0]) / (self.x[-1] - self.x[0])
        so = (self._stored_state(q), None if o is None else self._stored_state(o)) if self.carrier_storage else (None, None)
        r = self._coupled(v, q.psi + ramp * (v - q.V), q._ions, q.n, q.p, a_old=q._ions, dt=h,
                          a_older=None if o is None else o._ions, dt_prev=h_prev, s_old=so[0], s_older=so[1])
        if r is None:
            raise PVKSolveError(f"picaflor.pvk.stack: the re-step of a scan to {v:.5f} V did not converge. "
                                "See limitation LP19 on the Limits page of the perovskite part of the picaflor manual.")
        psi, a, n, p, it, Jc, Fa = r
        b, eps = self.dev.absorber.thickness, self.dev.absorber.eps_r * EPS_0
        e = lambda ps: ps[self.sl][0] - ps[self.sl][-1]
        if o is not None:
            k0, k1, k2 = _bdf2(h / h_prev)
            de = (k0 * e(psi) + k1 * e(q.psi) + k2 * e(o.psi)) / h
        else:
            de = (e(psi) - e(q.psi)) / h
        J = Jc + Q_E * float(np.sum(Fa * self.carriers.h)) / b + eps * de / b
        mj = self._maj_full if self.majority == "solved" else (None, None)
        return J, StackState(V=v, J=J, psi=psi, **self._ions_kw(a), n=n, p=p, passes=it, illumination=sc.illumination,
                             etl_major=mj[0], htl_major=mj[1])

    def eqe(self, optics, voltage=0.0, bias=1.0, ions="frozen", fraction=0.01, absorber=None, through=None):
        """The external quantum efficiency at the wavelengths of ``optics``: the differential response of the current to
        monochromatic light added to the bias light. From the state at rest at ``voltage`` under ``bias`` suns of the
        device's generation, the generation is raised by delta g(z; wavelength), g the photons absorbed per depth of
        the perovskite and per incident photon (the transfer matrices' profile), delta the incident flux for which the
        added photogeneration is ``fraction`` of the bias light's (of one sun's for ``bias`` = 0, the cell in the
        dark), and EQE = (J - J_bias) / (q delta). ``ions``: "frozen" (the default: the ions stay as at the bias point,
        a chopped beam) or "rest" (they come to rest again). ``optics``: a :class:`picaflor.pvk.optics.TransferMatrix`
        with ``absorber`` (the perovskite's index among its layers, in the order the light meets them) and
        ``through`` ("ETL" or "HTL": the side of the perovskite the light enters), the function returned by
        :func:`picaflor.pvk.optics.tmm_generation`, or a :class:`picaflor.pvk.tandem.TandemOptics` on a planar stack (their
        own matrix, absorber and side). Returns a :class:`StackEQE`. One solve per wavelength."""
        if ions not in ("frozen", "rest"):
            raise ValueError('PVKStack.eqe: ions is "frozen" or "rest"')
        if not (0.0 < fraction <= 0.1) or bias < 0.0:
            raise ValueError("PVKStack.eqe: fraction between 0 and 0.1, bias zero or positive")
        setup = getattr(optics, "setup", None)
        if setup:                                               # TandemOptics
            if setup.get("texture") is not None:
                raise ValueError("PVKStack.eqe: not available for optics on pyramids")
            tm, ka, thr = optics.matrix, setup["ka"], setup["through"]
        elif hasattr(optics, "matrix"):                         # the function of tmm_generation
            tm, ka, thr = optics.matrix, optics.layer - 1, optics.through
        else:
            tm, ka, thr = optics, absorber, (through or "ETL")
            if ka is None:
                raise ValueError("PVKStack.eqe: give the perovskite's index among the optics' layers (absorber=)")
        if absorber is not None:
            ka = absorber
        if through is not None:
            thr = through
        col = self.carriers
        d = self.dev.absorber.thickness
        zz = col.z if thr == "ETL" else d - col.z
        g = np.asarray(tm.profile(ka + 1, zz), float)           # (wavelengths, nodes): 1/cm per incident photon
        A = g @ col.vol
        G0 = col.G.copy()
        s = bias if bias > 0.0 else 1.0
        base = G0 if bias > 0.0 else np.zeros_like(G0)
        ref = float(col.vol @ G0)
        if not ref > 0.0:
            raise ValueError("PVKStack.eqe: the device has no generation to scale the probe light by")
        st0 = self.rest(voltage, illumination=bias)

        def solve(Garr):
            col.G = Garr
            if ions == "frozen":
                return self.frozen(voltage, st0._ions, illumination=s, start=st0 if bias > 0.0 else None).J
            return self.rest(voltage, illumination=s, start=st0 if bias > 0.0 else None).J
        lam = np.asarray(tm.lam, float)
        out = np.zeros(len(lam))
        try:
            Jb = solve(base)
            for k in range(len(lam)):
                if not A[k] > 1e-12:
                    continue
                delta = fraction * s * ref / A[k]               # incident photons cm-2 s-1 of the probe
                out[k] = (solve(base + (delta / s) * g[k]) - Jb) / (Q_E * delta)
        finally:
            col.G = G0
            col.gscale = 1.0
        with np.errstate(divide="ignore", invalid="ignore"):
            coll = np.where(A > 1e-12, out / A, np.nan)
        return StackEQE(lam=lam, eqe=out, absorptance=A, collection=coll, voltage=float(voltage), bias=float(bias),
                        J_bias=float(Jb), ions=ions)

    def scan_figures(self, sc):
        """Figures of merit of a scan by root finding: V_oc by Brent's method on the current of a re-step
        (one step of the scan's formula from the state before the sign change to a trial voltage), the maximum power
        point by a bounded maximisation on the same re-steps, J_sc from the state at 0 V (the end of a scan that ends at
        0 V; for a scan from 0 V, the state just after the light is switched on, the ions as at the start), FF from
        these. NaN where the scan does not contain the feature."""
        st, V, J = sc.kept, sc.V, sc.J
        out = {"Jsc": np.nan, "Voc": np.nan, "Pmax": np.nan, "Vmpp": np.nan, "Jmpp": np.nan, "FF": np.nan}
        if abs(V[-1]) < 1e-12:
            out["Jsc"] = float(J[-1])
        elif abs(sc.start.V) < 1e-12:
            out["Jsc"] = float(self.frozen_state(0.0, sc.start._ions, sc.illumination, start=sc.start).J)
        elif min(V) <= 0.0 <= max(V):
            o = np.argsort(V)
            out["Jsc"] = float(np.interp(0.0, V[o], J[o]))
        for i in range(len(J)):
            prev = J[i - 1] if i > 0 else np.nan
            if i > 0 and prev * J[i] <= 0 and prev != J[i] and st[i - 1] is not None:
                lo, hi = V[i - 1], V[i]
                f = lambda v: self._restep(sc, i - 1, v)[0] if abs(v - lo) > 1e-14 else prev
                out["Voc"] = float(brentq(f, min(lo, hi), max(lo, hi), xtol=1e-9, rtol=1e-14))
                break
        P = V * J
        ok = (J > 0) & (V > 0)
        if np.any(ok):
            j = int(np.argmax(np.where(ok, P, -np.inf)))
            best = (P[j], V[j], J[j])
            for k, lo, hi in ((j - 1, V[j - 1] if j > 0 else None, V[j]), (j, V[j], V[j + 1] if j + 1 < len(V) else None)):
                if lo is None or hi is None or (k >= 0 and st[k] is None) or (k - 1 >= 0 and st[k - 1] is None):
                    continue
                r = minimize_scalar(lambda v: -v * self._restep(sc, k, v)[0], bounds=(min(lo, hi), max(lo, hi)),
                                    method="bounded", options={"xatol": 1e-7})
                if -r.fun > best[0]:
                    Jm = self._restep(sc, k, float(r.x))[0]
                    best = (float(r.x) * Jm, float(r.x), Jm)
            out.update(Pmax=float(best[0]), Vmpp=float(best[1]), Jmpp=float(best[2]))
            if np.isfinite(out["Voc"]) and np.isfinite(out["Jsc"]):
                out["FF"] = out["Pmax"] / (out["Jsc"] * out["Voc"])
        return out

    def _error_estimate(self, hist, r, Jt, h, rtol, jg):
        """Local error of a BDF2 step against the quadratic extrapolation through the last three solutions:
        e = C_b / (P - C_b) (x - x_pred), C_b the error constant of the variable-step formula, P that of the
        extrapolation; the largest weighted value over the vacancies and the change of the current (with ``carrier_storage``
        also the stored carriers, weighted by rtol (|S| + 1e-3 max |S|), and not the current)."""
        q2, q1, q0 = hist[-1], hist[-2], hist[-3]
        t0, t1, t2 = q0["t"], q1["t"], q2["t"]
        t3 = t2 + h
        # Lagrange weights of the quadratic through (t0, t1, t2) at t3
        L0 = (t3 - t1) * (t3 - t2) / ((t0 - t1) * (t0 - t2))
        L1 = (t3 - t0) * (t3 - t2) / ((t1 - t0) * (t1 - t2))
        L2 = (t3 - t0) * (t3 - t1) / ((t2 - t0) * (t2 - t1))
        h1 = t2 - t1
        k0, k1, k2 = _bdf2(h / h1)
        Cb = -(k1 * h ** 3 + k2 * (h + h1) ** 3) / (6.0 * k0)
        P = (t3 - t0) * (t3 - t1) * (t3 - t2) / 6.0
        f = Cb / (P - Cb)
        a = r[1]
        ap = L0 * q0["a"] + L1 * q1["a"] + L2 * q2["a"]
        wa = rtol * np.abs(a) + rtol * self._scale_a
        ea = float(np.max(np.abs(f * (a - ap) / wa)))
        if self.carrier_storage:                             # the stored carriers too, weighted by their
            Sx = self._stored(r[2], r[3], maj=self._maj if self.majority == "solved" else None)   # largest number
            for q in (q0, q1, q2):
                if "S" not in q:
                    q["S"] = self._stored(q["n"], q["p"], maj=q["maj"])
            for j in range(4 if self.majority == "solved" else 2):
                Sp_ = L0 * q0["S"][j] + L1 * q1["S"][j] + L2 * q2["S"][j]
                ws = rtol * (np.abs(Sx[j]) + 1e-3 * float(np.max(np.abs(Sx[j]))))
                ea = max(ea, float(np.max(np.abs(f * (Sx[j] - Sp_) / ws))))
        ej = 0.0
        if self.carrier_storage:                             # the current follows from the state; its de/dt carries the
            return ea                                        # Newton noise of psi over h, which grows as h shrinks
        if np.isfinite(q0["J"]) and np.isfinite(q1["J"]):
            Jp = L0 * q0["J"] + L1 * q1["J"] + L2 * q2["J"]
            # the weight not below what 0.1 nV of e = psi(0) - psi(b) over h carries in the displacement current, the
            # Newton noise (below a microsecond it decides, above it the rtol part)
            a_ = self.dev.absorber
            ej = abs(f * (Jt - Jp)) / max(rtol * max(jg, abs(Jt)), a_.eps_r * EPS_0 / a_.thickness * 1e-10 / h)
        return max(ea, ej)

    # ---- checks and derived quantities
    def identities(self, st):
        """Residuals of the identities of a state: total charge of the stack over the largest layer charge, the vacancy
        number - 1, and the contact potentials against their boundary values (V)."""
        level = st.level
        vac = (self._ion_charge(st._ions), np.zeros_like(st.vacancies))
        major = None if st.etl_major is None else (st.etl_major, st.htl_major)
        F, _ = self._rho(st.psi, st.V, vac, (st.n, st.p, st.psi[self.sl]), major)
        field = self.c * np.diff(st.psi)                           # -eps E in each cell
        gauss = (field[-1] - field[0]) / Q_E + np.sum(F[1:-1])     # interior charge against the displacement at the ends
        big = max(np.max(np.abs(np.cumsum(F[1:-1]))), 1.0)
        out = {"charge": float(gauss / big), "number": self._number(st.vacancies) - 1.0,
               "contacts": float(max(abs(st.psi[0] - self.psi_l), abs(st.psi[-1] - self.psi_r - st.V))), "level": level}
        if self.s2 is not None:
            out["number2"] = self._number2(st.ions2) - 1.0
        return out

    def majority_currents(self, st):
        """majority="solved": the current carried by the majority carriers into each metal (A/cm2): electrons at the ETL
        contact, holes at the HTL contact (the terminal current, if the solution is right)."""
        vt = self.vt
        out = []
        for k, sl, mu, dens in ((0, slice(0, 2), self.dev.etl.majority_mobility, st.etl_major[:2]),
                                (2, slice(len(self.x) - 2, len(self.x)), self.dev.htl.majority_mobility, st.htl_major[-2:])):
            h = np.diff(self.x[sl])[0]
            d = np.diff(st.psi[sl])[0] / vt
            c = mu * vt / h
            if k == 0:
                out.append(Q_E * c * (bernoulli(d) * dens[1] - bernoulli(-d) * dens[0]))
            else:
                out.append(-Q_E * c * (bernoulli(-d) * dens[1] - bernoulli(d) * dens[0]))
        return tuple(float(q) for q in out)

    def exchange_fluxes(self, st):
        """majority="solved": the larger of the two one-way terms of the Scharfetter-Gummel flux in the cell next to each
        metal, times q (A/cm2): the scale of the round-off of :meth:`majority_currents`."""
        vt, out = self.vt, []
        for k, sl, mu, dens in ((0, slice(0, 2), self.dev.etl.majority_mobility, st.etl_major[:2]),
                                (2, slice(len(self.x) - 2, len(self.x)), self.dev.htl.majority_mobility, st.htl_major[-2:])):
            h = np.diff(self.x[sl])[0]
            d = np.diff(st.psi[sl])[0] / vt
            c = mu * vt / h
            out.append(float(Q_E * c * max(bernoulli(d) * dens[1], bernoulli(-d) * dens[0])))
        return tuple(out)

    def skin_losses(self, st):
        """Current lost in the two skins (A/cm2) at a state: J0 (n p / ni^2 - 1) at each interface."""
        ni2 = self.dev.ni ** 2
        self._skin_update(st.psi, st.V, None if st.etl_major is None else (st.etl_major, st.htl_major))
        return (self.j0[0] * (st.n[0] * st.p[0] / ni2 - 1.0), self.j0[1] * (st.n[-1] * st.p[-1] / ni2 - 1.0))

    def layer_resistance(self, st):
        """Resistance of the two transport layers to their majority carriers (ohm cm2) at a state: the integral of
        1 / (q mu c) with c the majority density of the state; 0 for a layer without a majority mobility."""
        vt, out = self.vt, []
        for k, sl, mu in ((0, slice(0, self.i0 + 1), self.dev.etl.majority_mobility),
                          (2, slice(self.i1, len(self.x)), self.dev.htl.majority_mobility)):
            if mu is None:
                out.append(0.0)
                continue
            psi = st.psi[sl]
            cdens = self.Nc[0] * np.exp((psi - self.Ec[0]) / vt) if k == 0 else self.Nv[2] * np.exp((st.V - psi + self.Ev[2]) / vt)
            if st.etl_major is not None:
                cdens = st.etl_major if k == 0 else st.htl_major
            f = 1.0 / (Q_E * mu * cdens)
            out.append(float(np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(self.x[sl]))))
        return tuple(out)

    def terminal_voltage(self, st):
        """The voltage at the terminals for a state solved at the voltage ``st.V`` between the layers' quasi-Fermi
        levels: V - J (R_E + R_H), first order in the current. A state with the layers' majority carriers solved is
        already at its terminal voltage."""
        if st.etl_major is not None:
            return st.V
        return st.V - st.J * sum(self.layer_resistance(st))

    def figures(self, illumination=1.0, step=0.02, v_max=None):
        """Jsc, Voc (root), maximum power point (bounded maximisation) and fill factor with the ions at rest; also the
        states at 0 V steps of the coarse curve."""
        a = self.dev.absorber
        pts, v, st = [], 0.0, None
        top = (a.Ec - a.Ev) if v_max is None else v_max
        while v <= top + 1e-12:
            st = self.rest(v, illumination, start=st)
            pts.append(st)
            if st.J < -0.3 * abs(pts[0].J) - 1e-12:
                break
            v += step
        V, J = np.array([q.V for q in pts]), np.array([q.J for q in pts])
        out = {"Jsc": float(J[0]), "Voc": np.nan, "Pmax": np.nan, "FF": np.nan, "V": V, "J": J, "states": pts}
        k = np.nonzero(np.diff(np.sign(J)) != 0)[0]
        if len(k) and J[0] > 0:
            base = pts[k[0]]
            out["Voc"] = float(brentq(lambda u: self.rest(u, illumination, start=base).J, V[k[0]], V[k[0] + 1], xtol=1e-8))
            j = int(np.argmax(V * J))
            lo, hi = V[max(j - 1, 0)], V[min(j + 1, len(V) - 1)]
            r = minimize_scalar(lambda u: -u * self.rest(u, illumination, start=pts[j]).J, bounds=(lo, hi), method="bounded",
                                options={"xatol": 1e-6})
            m = self.rest(float(r.x), illumination, start=pts[j])
            out.update(Vmpp=m.V, Jmpp=m.J, Pmax=m.V * m.J, FF=m.V * m.J / (out["Jsc"] * out["Voc"]), mpp=m)
        return out

    def band_diagram(self, st):
        """The state as a :class:`picaflor.pvk.bands.BandDiagram` (interface nodes doubled, one for each side)."""
        from .bands import BandDiagram
        vt, a = self.vt, self.dev.absorber
        i0, i1 = self.i0, self.i1
        idx = np.r_[np.arange(0, i0 + 1), np.arange(i0, i1 + 1), np.arange(i1, len(self.x))]
        lay = np.r_[np.zeros(i0 + 1, int), np.ones(i1 - i0 + 1, int), 2 * np.ones(len(self.x) - i1, int)]
        psi = st.psi[idx]
        Ec, Ev = self.Ec[lay] - psi, self.Ev[lay] - psi
        nan = np.full(len(idx), np.nan)
        n, p, Efn, Efp, vac = nan.copy(), nan.copy(), nan.copy(), nan.copy(), nan.copy()
        m0, m1, m2 = lay == 0, lay == 1, lay == 2
        n[m0] = self.Nc[0] * np.exp((psi[m0] - self.Ec[0]) / vt)
        Efn[m0] = 0.0
        p[m2] = self.Nv[2] * np.exp((st.V - psi[m2] + self.Ev[2]) / vt)
        Efp[m2] = -st.V
        eta = (lambda y: np.log(y)) if self.fd is None else self.fd.inv       # reduced quasi-Fermi level of a density
        if self.fd is not None:
            n[m0] = self.Nc[0] * self.fd.F((psi[m0] - self.Ec[0]) / vt)
            p[m2] = self.Nv[2] * self.fd.F((st.V - psi[m2] + self.Ev[2]) / vt)
        if st.etl_major is not None:                     # the layers' majority quasi-Fermi levels as solved
            n[m0], p[m2] = st.etl_major, st.htl_major
            Efn[m0] = Ec[m0] + vt * eta(n[m0] / self.Nc[0])
            Efp[m2] = Ev[m2] - vt * eta(p[m2] / self.Nv[2])
        n[m1], p[m1], vac[m1] = st.n, st.p, st.vacancies
        Efn[m1] = Ec[m1] + vt * eta(st.n / a.Nc)
        Efp[m1] = Ev[m1] - vt * eta(st.p / a.Nv)
        ions2 = None
        if st.ions2 is not None:
            ions2 = np.full(len(idx), np.nan)
            ions2[m1] = st.ions2
        return BandDiagram(x=self.x[idx], layer=lay, potential=psi - st.psi[0], Ec=Ec, Ev=Ev, Efn=Efn, Efp=Efp, n=n, p=p,
                           vacancies=vac, V=st.V, Q=np.nan, illumination=st.illumination, ions2=ions2)

    def standard_result(self, step=0.02, v_max=None, rate=None, steps=100, method="adaptive", rtol=None):
        """Equilibrium, the stabilised curve and its maximum power point as a :class:`picaflor.pvk.bands.StandardResult`
        (for :func:`picaflor.pvk.bands.standard_figure`). With ``rate`` (V/s) also a forward and a reverse scan from the
        state of rest at 0 V in the dark (light on at t = 0), up to ``v_max`` (default just above the open-circuit
        voltage) and back, by ``method`` (default "adaptive"; "bdf2" with ``steps`` equal steps), with the figures of
        merit of each branch by root finding (:meth:`scan_figures`)."""
        from .bands import StandardResult
        from .simulate import PVKSweep
        eq = self.band_diagram(self.equilibrium())
        self._last = None
        f = self.figures(step=step, v_max=v_max)
        sweep = PVKSweep(V=f["V"], J=f["J"], t=None, Q=None, points=f["states"])
        figs = {k: f[k] for k in ("Jsc", "Voc", "Pmax", "FF") if k in f}
        mpp = None
        if "mpp" in f:
            mpp = self.band_diagram(f["mpp"])
            figs.update(Vmpp=f["Vmpp"], Jmpp=f["Jmpp"])
        out = StandardResult(equilibrium=eq, mpp=mpp, stabilised=sweep, figures=figs)
        if rate:
            vh = v_max if v_max is not None else float(np.ceil((figs["Voc"] + 0.03) / 0.05) * 0.05)
            fw = self.scan(0.0, vh, rate, steps, method=method, rtol=rtol)
            rv = self.scan(vh, 0.0, rate, steps, start=fw.last, method=method, rtol=rtol)
            out.forward, out.reverse, out.rate, out.scan_from = fw, rv, rate, "equilibrium"
            ff, fr = self.scan_figures(fw), self.scan_figures(rv)
            for d in (ff, fr):
                d["HI"] = np.nan
            if np.isfinite(ff["Pmax"]) and np.isfinite(fr["Pmax"]) and fr["Pmax"] != 0:
                ff["HI"] = fr["HI"] = (fr["Pmax"] - ff["Pmax"]) / fr["Pmax"]
            out.figures.update(forward=ff, reverse=fr)
        return out

"""Device description of the one-dimensional perovskite cell with mobile ion vacancies (picaflor.pvk).

Units are picaflor's internal ones: cm, s, V, cm-3, A/cm2; energies in eV (used as volts). z = 0 is the interface between
the electron transport layer (ETL) and the perovskite, z = b the interface with the hole transport layer (HTL). The
applied voltage V is forward bias and the current is positive for photocurrent, as in picaflor.

Each side of the perovskite is either a :class:`TransportLayer` (doped, with its own boundary layer; Courtier et al.,
Energy Environ. Sci. 12 (2019) 396 and Clarke et al., J. Appl. Phys. 133 (2023) 095001) or a :class:`SelectiveContact`
(a quasi-metal at a fixed Fermi level; Courtier et al., Eur. J. Appl. Math. 30 (2019) 427)."""
from dataclasses import dataclass
from typing import Callable, Optional, Union

import numpy as np

Q_E = 1.602176634e-19        # C
K_B = 8.617333262e-5         # eV/K
EPS_0 = 8.8541878128e-14     # F/cm


@dataclass
class Perovskite:
    """The absorber. One mobile vacancy species of density ``vacancy_density`` (the immobile counter-charge has the same
    density), Boltzmann statistics. ``tau_n``, ``tau_p``: SRH lifetimes (inf: none); ``radiative``: cm3/s."""
    thickness: float
    eps_r: float
    Ec: float
    Ev: float
    Nc: float
    Nv: float
    Dn: float
    Dp: float
    vacancy_density: float
    vacancy_diffusivity: float
    tau_n: float = np.inf
    tau_p: float = np.inf
    radiative: float = 0.0


@dataclass
class TransportLayer:
    """A doped transport layer. ``doping``: density of its majority carrier; ``dos``: effective density of states of the
    majority band; ``band_edge``: that band's edge (Ec for the ETL, Ev for the HTL)."""
    thickness: float
    eps_r: float
    doping: float
    dos: float
    band_edge: float
    other_band_edge: Optional[float] = None    # the other band (Ev for the ETL, Ec for the HTL): only drawn, not in the model


@dataclass
class SelectiveContact:
    """A quasi-metallic selective contact at the Fermi level ``fermi_level`` (eV): no boundary layer of its own."""
    fermi_level: float


@dataclass
class IonCoupling:
    """Interface recombination velocities set by the density of a mobile ionic species at the interface (used by
    :class:`picaflor.pvk.stack.PVKStack` only): each velocity named in ``applies_to`` is v_0 g(x), x = c / c_mean, with c
    the species' density at the interface and c_mean its mean density in the perovskite.

    ``species``: "vacancy" or "second" (the stack's ``second_species``). ``form``: "power" (g = x^gamma), "linear"
    (g = 1 + beta (x - 1)), or a callable g(x), given with its derivative ``dg``. ``width``: None for the perovskite node
    at the interface (the node whose densities the rate uses); a width in nm, or "debye" for the ions' Debye length, for
    the volume-weighted mean over the perovskite within that distance of the interface. ``v_min``, ``v_max``: optional
    bounds of each coupled velocity (cm/s). With the "linear" form a velocity that would fall below 1e-12 v_0 is held
    there. g = 1 (gamma 0, beta 0) gives the uncoupled law."""
    species: str = "vacancy"
    form: Union[str, Callable] = "power"
    gamma: float = 1.0
    beta: float = 0.0
    dg: Optional[Callable] = None
    applies_to: tuple = ("v_n", "v_p")
    width: Union[None, float, str] = None
    v_min: Optional[float] = None
    v_max: Optional[float] = None

    def check(self):
        """The coupling, or ValueError for an input it cannot take."""
        if self.species not in ("vacancy", "second"):
            raise ValueError("IonCoupling: species must be 'vacancy' or 'second'")
        if callable(self.form):
            if not callable(self.dg):
                raise ValueError("IonCoupling: a callable form needs its derivative dg(x)")
        elif self.form not in ("power", "linear"):
            raise ValueError("IonCoupling: form must be 'power', 'linear' or a callable g(x) with dg")
        ap = tuple(self.applies_to)
        if not ap or any(k not in ("v_n", "v_p") for k in ap):
            raise ValueError("IonCoupling: applies_to must name 'v_n', 'v_p' or both")
        if self.width is not None and self.width != "debye" and not (isinstance(self.width, (int, float)) and self.width > 0):
            raise ValueError("IonCoupling: width must be None, 'debye' or a positive width in nm")
        if self.v_min is not None and self.v_max is not None and not self.v_max > self.v_min > 0:
            raise ValueError("IonCoupling: need 0 < v_min < v_max")
        return self

    def g(self, x):
        """(g, dg/dx) at x > 0."""
        if callable(self.form):
            return float(self.form(x)), float(self.dg(x))
        if self.form == "power":
            return x ** self.gamma, self.gamma * x ** (self.gamma - 1.0)
        return 1.0 + self.beta * (x - 1.0), self.beta

    def velocity(self, v0, x):
        """(v, dv/dx) of one velocity at x, with the bounds."""
        g, dg = self.g(x)
        v, dv = v0 * g, v0 * dg
        lo = self.v_min if self.v_min is not None else (1e-12 * v0 if self.form == "linear" else None)
        if lo is not None and v < lo:
            return lo, 0.0
        if self.v_max is not None and v > self.v_max:
            return self.v_max, 0.0
        return v, dv


@dataclass
class InterfaceRecombination:
    """SRH recombination at an interface with velocities ``v_n`` and ``v_p`` (cm/s) for electrons and holes.
    ``ion_coupling``: None, or an :class:`IonCoupling` that sets the velocities from the ions at the interface (stack
    solver only)."""
    v_n: float
    v_p: float
    ion_coupling: Optional[IonCoupling] = None


def beer_lambert(photon_flux, alpha, thickness, through="ETL"):
    """G(z) = photon_flux * alpha * exp(-alpha * path), path = z for light through the ETL, thickness - z through the HTL."""
    if through not in ("ETL", "HTL"):
        raise ValueError("through must be 'ETL' or 'HTL'")

    def G(z):
        z = np.asarray(z, float)
        return photon_flux * alpha * np.exp(-alpha * (z if through == "ETL" else thickness - z))
    return G


@dataclass
class PVKDevice:
    etl: Union[TransportLayer, SelectiveContact]
    absorber: Perovskite
    htl: Union[TransportLayer, SelectiveContact]
    temperature: float = 298.15
    generation: Optional[Callable] = None
    recombination_etl: Optional[InterfaceRecombination] = None
    recombination_htl: Optional[InterfaceRecombination] = None

    def __post_init__(self):
        a = self.absorber
        for name in ("thickness", "eps_r", "Nc", "Nv", "Dn", "Dp", "vacancy_density", "vacancy_diffusivity"):
            if not getattr(a, name) > 0:
                raise ValueError(f"Perovskite.{name} must be positive")
        if not a.Ec > a.Ev:
            raise ValueError("Perovskite: Ec must lie above Ev")

    # ---- thermal and intrinsic quantities
    @property
    def Vt(self):
        return K_B * self.temperature

    @property
    def ni(self):
        a = self.absorber
        return np.sqrt(a.Nc * a.Nv) * np.exp((a.Ev - a.Ec) / (2.0 * self.Vt))

    # ---- interfaces
    @property
    def kE(self):
        """Ratio of the electron densities on the perovskite and ETL sides of the interface (1 for a contact)."""
        if isinstance(self.etl, SelectiveContact):
            return 1.0
        return self.absorber.Nc / self.etl.dos * np.exp((self.etl.band_edge - self.absorber.Ec) / self.Vt)

    @property
    def kH(self):
        if isinstance(self.htl, SelectiveContact):
            return 1.0
        return self.absorber.Nv / self.htl.dos * np.exp((self.absorber.Ev - self.htl.band_edge) / self.Vt)

    @property
    def n_edge(self):
        """Electron density on the perovskite side of the ETL interface when all four potential drops vanish."""
        if isinstance(self.etl, SelectiveContact):
            return self.absorber.Nc * np.exp((self.etl.fermi_level - self.absorber.Ec) / self.Vt)
        return self.kE * self.etl.doping

    @property
    def p_edge(self):
        if isinstance(self.htl, SelectiveContact):
            return self.absorber.Nv * np.exp((self.absorber.Ev - self.htl.fermi_level) / self.Vt)
        return self.kH * self.htl.doping

    @property
    def Vbi(self):
        """Built-in voltage: V_T ln(n_edge p_edge / n_i^2)."""
        return self.Vt * np.log(self.n_edge * self.p_edge / self.ni ** 2)

    # ---- ionic quantities
    @property
    def debye_length(self):
        a = self.absorber
        return np.sqrt(a.eps_r * EPS_0 * self.Vt / (Q_E * a.vacancy_density))

    @property
    def Qs(self):
        """Charge scale of the boundary layers, q N0 L_D = sqrt(q N0 eps V_T), C/cm2."""
        return Q_E * self.absorber.vacancy_density * self.debye_length

    @property
    def ionic_conductance(self):
        """q N0 D_I / (b V_T): A/(V cm2), the conductance of the bulk for the vacancies."""
        a = self.absorber
        return Q_E * a.vacancy_density * a.vacancy_diffusivity / (a.thickness * self.Vt)

    @property
    def tau_ion(self):
        """Time scale of the ionic charge, b L_D / D_I."""
        a = self.absorber
        return a.thickness * self.debye_length / a.vacancy_diffusivity

    def _omega(self, layer):
        if isinstance(layer, SelectiveContact):
            return 0.0
        a = self.absorber
        return np.sqrt(a.eps_r * a.vacancy_density / (layer.eps_r * layer.doping))

    @property
    def omega_E(self):
        return self._omega(self.etl)

    @property
    def omega_H(self):
        return self._omega(self.htl)

    # ---- validity numbers of the reduced model
    def _layer_lambda(self, layer):
        if isinstance(layer, SelectiveContact):
            return 0.0
        return np.sqrt(layer.eps_r * EPS_0 * self.Vt / (Q_E * layer.doping)) / layer.thickness

    def validity(self):
        """Debye length over thickness for the perovskite and the two transport layers (0 for a contact)."""
        return {"lambda": self.debye_length / self.absorber.thickness,
                "lambda_E": self._layer_lambda(self.etl), "lambda_H": self._layer_lambda(self.htl)}

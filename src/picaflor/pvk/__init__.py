"""picaflor.pvk: one-dimensional perovskite solar cell with mobile ion vacancies.

The cell is a perovskite absorber between an electron and a hole transport layer. One vacancy species is mobile in the
perovskite, and a second mobile ionic species of either sign can be added (:class:`MobileIon`). Two solvers:

- :class:`PVKStack` (the default; ``picaflor.pvk.stack``): Poisson's equation through the whole stack with electrons,
  holes, dopants and vacancies (and a second ionic species) in the charge; the ions at rest, frozen, or moving in time
  (scans, second-order implicit time steps), potential, ions and carriers in one Newton iteration; ohmic or Schottky
  contacts, doped or undoped transport layers, vacancy statistics with a ceiling, a sheet of fixed charge at either
  interface (``fixed_charge_etl``, ``fixed_charge_htl``), interface recombination velocities that follow the ions
  (:class:`IonCoupling`); the transport layers as skins (minority-carrier loss)
  with their majority carriers solved with the rest (the default when ``majority_mobility`` is given; ``majority="flat"``
  is faster per scan step and warns where it costs accuracy). Scans with fixed or adaptive steps and their figures of
  merit by root finding (``scan_figures``); general transients (``transient``) and the measurement protocols of
  ``picaflor.pvk.protocols`` (preconditioning, voltage steps, open-circuit photovoltage, small-signal impedance);
  Boltzmann or Fermi-Dirac statistics of the carriers (``PVKStackDevice.statistics``, ``picaflor.pvk.fermi``);
  generation by Beer-Lambert or by transfer matrices (``picaflor.pvk.optics``; measured optical constants in
  ``picaflor.pvk.materials``); the system assembled by a function compiled with numba (a dependency of picaflor). Device:
  :class:`PVKStackDevice` with :class:`StackLayer`; a reduced-model device converts with
  :meth:`PVKStackDevice.from_device`.
- :class:`PVKSimulation` (the reduced model): the surface polarisation model of Richardson, Courtier and co-workers, one
  ionic state and closed-form boundary layers; fast, valid for thin ionic layers, doped transport layers and ions that
  follow the voltage. Device: :class:`PVKDevice`.

A two-terminal tandem on a silicon cell, the stack in series with the current-voltage curve of any picaflor silicon solve
through a resistor or a diode, with stabilised curves, scans and hysteresis: :mod:`picaflor.pvk.tandem`.

    from picaflor.pvk import PVKStack, PVKStackDevice, StackLayer, Perovskite, beer_lambert, standard_figure

Not imported by ``import picaflor``. The equations are on the modelling pages of the perovskite part of the manual
(:doc:`/perovskite/modelling/index`); the limitations, numbered LP1, LP2, …, are in :mod:`picaflor.pvk.limits` and on
:doc:`/perovskite/limits`."""
from .carriers import CarrierSolution, CarrierSolver, PVKSolveError
from .device import (InterfaceRecombination, IonCoupling, Perovskite, PVKDevice, SelectiveContact, TransportLayer, beer_lambert)
from .layers import charge_of_drop, drop_of_charge, drops, stabilised_charge
from .simulate import PVKPoint, PVKSimulation, PVKSweep, PVKValidityWarning, iv_figures
from .bands import BandDiagram, StandardResult, band_diagram, standard_analysis, standard_figure
from .stack import MobileIon, PVKFlatLayersWarning, PVKPerformanceWarning, PVKStack, PVKStackDevice, StackEQE, StackLayer, StackScan, StackState, StackTransient
from . import materials, optics, protocols, tandem                    # noqa: E402
from .optics import (OpticalLayer, PVKSubgapAbsorptionWarning, TransferMatrix, am15_photon_flux, subgap_absorption,
                     tmm_generation)

__all__ = ["CarrierSolution", "CarrierSolver", "PVKSolveError", "InterfaceRecombination", "IonCoupling", "Perovskite", "PVKDevice", "SelectiveContact",
           "TransportLayer", "beer_lambert", "charge_of_drop", "drop_of_charge", "drops", "stabilised_charge",
           "PVKPoint", "PVKSimulation", "PVKSweep", "PVKValidityWarning", "iv_figures",
           "BandDiagram", "StandardResult", "band_diagram", "standard_analysis", "standard_figure",
           "PVKStack", "PVKStackDevice", "MobileIon", "StackLayer", "StackScan", "StackState", "StackTransient", "StackEQE", "PVKFlatLayersWarning", "PVKPerformanceWarning",
           "materials", "optics", "protocols", "tandem", "OpticalLayer", "TransferMatrix", "am15_photon_flux", "tmm_generation",
           "PVKSubgapAbsorptionWarning", "subgap_absorption"]

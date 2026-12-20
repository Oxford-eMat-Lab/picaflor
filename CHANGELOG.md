# Changelog

## 3.0.1 — 20 December 2026

The package carries both built manuals: the Manual button of an installed interface shows the interface's guide and this manual at once and without a network (the engine manual without the pages' source text and the pages of highlighted code; the formulas drawn by a copy of MathJax 4.1.3 inside the package, Apache License 2.0). The three full-size logo masters are no longer in the wheel.

## 3.0.0 — 19 December 2026

Edge cell with the modern physics, 3D edge strip, edge zone, removed cuts, engine robustness, and the perovskite
module `picaflor.pvk`. Every new model is opt-in. `Numerics.legacy()` is unchanged; the default `Numerics()` changes only as described under Engine robustness
(a case with a lifetime table, and solves that failed before).

### Renamed to picaflor

The project is renamed from PyC3D to **picaflor** (lower case everywhere; Andean Spanish for hummingbird). Nothing
numerical changed: every stored reference value is reproduced as before. Releases up to 2.3.0 were published as PyC3D; the work done since then was numbered 2.4.0 during development,
was never released under that number and is part of this release.

| | before | now |
|---|---|---|
| engine: distribution and import | `pyc3d` (`import pyc3d`) | `picaflor` (`import picaflor`, short `import picaflor as pf`) |
| surface add-on | PyC3S, `import pyc3s` | picaflor-s, `import picaflor_s` (alias `pfs`); installed with `picaflor` |
| interface | `pyc3d-gui`, `python -m pyc3d_gui` | the command `picaflor-ui`, `python -m picaflor_ui`; installed with `picaflor` |
| keys of the engine in a PC3D device file | `PyC3D.Physics.…`, `PyC3D.Generation.…`, `PyC3D.Illumination.IncidentPower` | `picaflor.…`; files with the old keys are read as before |
| group of the add-on in a PC3S device file | `PyC3S.…` | `picaflor_s.…`; files with the old group are read as before |
| environment variables | `PYC3D_…`, `PYC3S_…` | `picaflor_…`, `picaflor_s_…` (the rest of each name unchanged) |
| manual of the add-on | `pyc3s/…` | `picaflor_s/…` (the anchors of the Limits pages are unchanged) |
| default file stem of `quokka3` settings | `pyc3d` | `picaflor` |

`PC3D`, `PC3S`, `PC3DDevice`, `PC3SDevice`, `load_pc3d_file`, `save_pc3d_file` and the other names of Basore's programs
and of their file formats are unchanged. There is no alias package: `import pyc3d` no longer works.

The browser interface is part of the package: one installation of `picaflor` gives `picaflor`, `picaflor_s` and
`picaflor_ui` with the command `picaflor-ui`, all at the package's version. `import picaflor` does not load the interface.

### Perovskite module (`picaflor.pvk`)
- **New module for planar perovskite cells with mobile ions**, in one dimension: an electron transport layer, the
  perovskite with one mobile vacancy species and a hole transport layer between two metals. Imported on its own
  (`from picaflor.pvk import PVKStack, PVKStackDevice, StackLayer, Perovskite`); `import picaflor` does not load it and no
  result of the silicon engine changes. Manual: the perovskite part, with its user guide, modelling pages, reference,
  validation and the register of its limitations (LP1, LP2, …); example notebooks 17 to 19.
- **The stack solver** (`PVKStack`, the default): Poisson's equation and the drift-diffusion equations of electrons,
  holes and vacancies through the whole stack, solved together by Newton's method on a banded system; the vacancies at
  rest (the stabilised curve), frozen (a fast scan after a pre-bias) or moving in time. Transport layers doped or undoped,
  with their majority carriers solved (when `majority_mobility` is given; else held at their contacts' quasi-Fermi levels
  with `PVKFlatLayersWarning`) and their minority carriers as skins whose J₀ follows from the state; ohmic or Schottky
  contacts; interface recombination; an optional ceiling of the vacancy density; Boltzmann or Fermi–Dirac statistics for
  electrons and holes (`PVKStackDevice.statistics`). The system is assembled by a function compiled with numba, which is
  now a dependency of `picaflor`; without it the module uses its numpy assembly with one `PVKPerformanceWarning`.
- **Scans and figures of merit**: scans with implicit Euler, BDF2 or adaptive BDF2 steps (`method="adaptive"`, local error
  below `rtol` = 3 × 10⁻⁵), V_oc and the maximum power point of a scan by root finding (`scan_figures`), the stabilised
  figures (`figures`), the standard analysis and figure with the hysteresis index.
- **Measurement protocols** (`picaflor.pvk.protocols`): preconditioning, voltage steps, transients with any voltage and light
  in time (jumps listed in `jumps` or found by the march, `StackTransient.jumps`), open-circuit photovoltage, small-signal
  impedance. `PVKStack(carrier_storage=True)` (off by default) resolves
  the carriers' charging below a microsecond.
- **Optics**: Beer–Lambert or transfer matrices at normal incidence with an incoherent glass superstrate
  (`tmm_generation`, `TransferMatrix`), with measured optical constants of MAPbI₃, TiO₂, ITO, Au, soda-lime glass and
  spiro-OMeTAD (`picaflor.pvk.materials`, each with its reference).
- **Series resistance and quantum efficiency of the stack**: `PVKStack.rest`, `stabilised_iv`, `scan` and `transient`
  take `series_resistance=` (the cell's voltage is solved with each state or step; results carry `V` and
  `V_terminal`); `PVKStack.eqe(optics)` gives the differential quantum efficiency at the optics' wavelengths
  (`StackEQE`: EQE, the perovskite's absorptance, the collection), with the ions frozen or at rest.
- **Two-terminal tandem on a silicon cell** (`picaflor.pvk.tandem`): `PVKTandem`, the stack in series with the
  current–voltage curve of any picaflor device (`BottomCurve.from_device`, one, two or three dimensions) through a
  resistor and an optional diode (`Interconnect`): stabilised points and figures of merit, scans in time and the
  hysteresis index, luminescent coupling as an input fraction (also with Fermi–Dirac statistics). `tandem_optics`: the
  top cell's transfer matrices on silicon, giving the perovskite's generation and the light that enters the silicon;
  `texture="pyramids"` for conformal layers on upright pyramids with `PVKTandem(area_factor=)`. Options of the bottom
  curve: the wafer's stored charge in scans (`stored_charge=True`), a shunt and Miller's breakdown for a bottom cell in
  reverse bias. Light that changes during a march (`transient(illumination=, levels=)` with `SiliconBottom`).
  `PVKStack.transient(load=f)` marches the stack against any circuit; `TransferMatrix(angle=, polarisation=)` takes
  oblique incidence and an exit medium whose index depends on the wavelength; three more optical tables (`Si_Green`,
  `MAPbI3_Phillips`, `ITO_Minenkov`). The silicon's front internal reflectances (specular, diffuse) computed from the
  top stack (`TandemOptics.front_internal`, `BottomCurve.from_device(front_internal=)`) and the luminescent coupling
  computed from the optics by reciprocity, as a profile over the perovskite's depth
  (`TandemOptics.coupling_profile`, `PVKTandem(coupling=profile)`; `picaflor.pvk.optics.emission_shares`,
  `hemispherical_reflectance`); `TransferMatrix` also takes an incidence medium whose index depends on the wavelength
  and an in-plane index (`kx=`). A textured interface on planar stacks: `tandem_optics(thickness_average=)` (a mean
  over thicknesses) and `graded=GradedInterface(...)` (a graded Bruggeman effective medium between the last layer and
  the silicon; `bruggeman`). Pages: "Tandem on silicon" in the perovskite user guide and modelling pages;
  limitations LP28 to LP31.
- **The reduced model** (`PVKSimulation`): the surface polarisation model with resolved boundary layers, fast and valid
  where its assumptions hold; `PVKValidityWarning` where they do not.
- **Messages that name their limitation**: `PVKFlatLayersWarning`, `PVKValidityWarning` and `PVKSolveError` end with
  "See limitation LPn on the Limits page of the perovskite part of the picaflor manual." and carry the number as their
  attribute `limit` (`picaflor.pvk.limits`).

### Quantum efficiency behind a filter; spectrum tables of any step (6 Dec 2026)

- `PC3DDevice.filter_function` (default None): the optical filter as a function of the wavelength. When it is set,
  `Simulation.eqe_fast` and `eqe_accurate` take the filter at each wavelength itself; without it they interpolate the
  spectrum table's filter column by PC3D's parabola, as before (bit for bit), which overshoots next to a steep edge (a
  top cell's transmission: up to 22 % abs and negative values in a test). `picaflor.pvk.tandem.filtered` sets it.
- `picaflor.data.spectrum_table(wavelengths, irradiance, centres)` builds a spectrum table with bins of any width from a
  spectral irradiance (each bin holds the integral over it), and `PC3DDevice.with_spectrum(table)` puts it into a
  device. The default 59-wavelength table is unchanged; no spectrum data is added.

### Reverse bias; the ASTM G173 spectra (6 Dec 2026)

- **Contact voltages below 0 V are solved.** Before, a solve below 0 V returned the short-circuit state with a warning
  (the junction voltages could not go below 0 V, so shunts and saturation currents carried no reverse current). With the
  default numerics the Newton stage now uses the surface unknown ln(n_min/n_min,0) for such a solve (new module
  `picaflor.reverse`; `Numerics.reverse_bias`, default True; `Numerics(reverse_bias=False)` and `Numerics.legacy()` behave
  as before), the bulk keeps its series below equilibrium with PC3D's bulk law as it stands there (thermal generation),
  and a point that fails from its own start is reached from the state at 0 V. A shunt gives G_sh·|V|, the dark current
  of an ideal diode is −J₀ expm1(V/V_t), and the slope is continuous through 0 V; measured to −5 V on the example
  devices (2D and 3D), with the newer silicon models and the non-ideal skins. Results at 0 V and above are bit for bit
  as before. Not covered (the old behaviour, and a warning that says so): contact laws, resistive metal, vertical skin
  resistance, a minority-carrier contact path, bulk defects. There is no model of breakdown.
- **Reverse bias with every option (7 Dec 2026).** The options that the first version left on the old
  behaviour now reach reverse bias too: the newer bulk models give a thermal generation below equilibrium (their laws
  taken at every Γ in a reverse solve, a lifetime table with τ at its lowest injection; before, the base's part of the
  saturation current was missing), contact laws (MIS, contact resistance, TLS), the MS minority path (its reported
  recombination and the terminal current now take the state's quasi-Fermi potentials: with the check bypassed the
  dark reverse current had come out below that of the device without the path), vertical skin resistance and
  resistive metal (their neighbour terms divide by the state's densities), and bulk defects (a generation up to their
  saturation current; a strong defect pins the bulk at its node and its generation is limited by transport). The dark
  current of a cell with ideal surfaces and any of these options equals −J₀ expm1(V/V_t) within 3.1e-10. Results at
  0 V and above are bit for bit as before. Still not modelled: breakdown, tunnelling, avalanche.
- **Reverse bias in the 1D solver and the edge cells (7 Dec 2026).** `Solver1D` solves below 0 V with the
  unknown ln(n_min/n_min,0) at its two surfaces and the bulk not clipped (before, its junctions stayed at 0 V: a shunt
  carried no current); `edge.EdgeCell` and `edge3d.EdgeCell3D` solve below 0 V with that unknown at every node (before,
  they did not converge at −0.05 V), so edge currents and edge tables can include negative voltages. Each has a class
  attribute `reverse_bias` (True; False gives the old behaviour). Results at 0 V and above are bit for bit as before.
- `picaflor.pvk`: `PVKStack.rest` reaches a state far below 0 V by steps in voltage when its direct solve fails;
  `BottomCurve.from_device(reverse=, reverse_step=)` starts the silicon cell's table below 0 V.
- **New module `picaflor.spectra`**: the ASTM G173-03 reference spectra (global tilted AM1.5G, direct + circumsolar,
  extraterrestrial; 2002 wavelengths from 280 to 4000 nm) and their integrals over the bins of any wavelength grid:
  `astm_g173`, `standard_table`, `photon_flux`, `power`. `PC3DDevice.with_spectrum("AM1.5G", step=5)` gives a device
  the standard spectrum in bins of that width (without `step`: on the device's own wavelengths);
  `picaflor.pvk.optics.am15_photon_flux(wavelengths, "AM1.5G")` gives the photon flux of each bin of a grid. The default
  spectrum table of a device is still PC3D's.
- `picaflor.data.spectrum_table`: a bin that reaches beyond the wavelengths of the irradiance no longer receives power
  from outside them.
- Register of limitations: L77 (reverse bias with options that kept the old unknown), L78 (no thermal generation below
  equilibrium with the newer bulk models), L80 (the 1D solver and the edge cells below 0 V), L81 (the efficiency
  referred to the power of the table's rows) and L82 (device files keeping 60 rows of the spectrum table) were stated
  with these changes and are lifted within this release by the changes of 7 and 11 December; L79 (no breakdown, tunnelling or
  avalanche) stays. Manual: the modelling pages "Reverse bias" and "Spectrum tables and standard spectra", the API pages
  of `picaflor.reverse` and `picaflor.spectra`, and the quantum efficiency behind a filter function.

### The efficiency referred to the whole spectrum (7 Dec 2026)

- **Fix.** The efficiency of a light I–V was the maximum power over the sum of the spectrum table's power column. A table
  that lists part of its light (the standard spectrum from 300 to 1200 nm, 836 W/m² of the global spectrum's 1000 W/m²)
  referred the efficiency to that part: the PERC 2D example gave 24.79 % instead of 20.72 %. A device now carries the
  power of the light its table was cut from, `PC3DDevice.incident_power` (W/m² of one sun; `PlanarCell.incident_power`
  likewise), and the efficiency is referred to it; PERC 2D with the global spectrum in 5 nm bins gives 20.71917 % from
  300 to 1200 nm and 20.72308 % from 280 to 4000 nm. `with_spectrum(table, step=None, incident_power=None, **options)`
  sets it. Devices without it (PC3D's files and tables, a table set as a plain array) are computed as before, bit for
  bit.
- **The named spectra at their nominal powers**: the global spectrum (AM1.5G) at the 1000 W/m² of standard test
  conditions (the table × 1000/1000.371) and the direct one (AM1.5D) at 900 W/m² (× 900/900.139), so that photon flux
  and power refer to the nominal power; the extraterrestrial spectrum as distributed. New in `picaflor.spectra`:
  `spectrum`, `incident_power`, `NOMINAL`; `astm_g173()` still gives the tables as distributed. The short-circuit
  current of a device on the standard spectrum is 0.037 % lower than with the table as distributed (PERC 2D, 5 nm bins:
  39.46288 instead of 39.47751 mA/cm²); `picaflor.pvk.optics.am15_photon_flux(..., "AM1.5G")` likewise.
- `picaflor.data.SpectrumTable`: an array that carries the power of its light; `spectrum_table(..., incident_power=None)`
  returns one (by default the integral of the irradiance given over all its wavelengths). Device files write the
  incident power under `picaflor.Illumination.IncidentPower`, only when it is set.

### Pyramids with every ray path; absorption below the gap; small fixes (11 Dec 2026)

- **New module `picaflor.pvk.texture`**: the ray paths of light on upright pyramids under conformal layers and their optics with
  the polarisation carried along each path. `tandem_optics(texture=PyramidTexture(kind="regular"))` takes both paths of regular (111)
  pyramids at normal incidence (8/9 of the rays with two incidences, 1/9 with three, in closed form); `kind="random"` traces rays on a
  model of a random texture (`rays`, `pyramids`, `height_spread`, `seed`, or one's own `positions`). `texture="pyramids"` is unchanged.
- **`PVKSubgapAbsorptionWarning`, `picaflor.pvk.subgap_absorption`, limitation LP32**: optical tables are taken as given; when more than 1 % of
  the perovskite's generation comes from photons more than 0.1 eV below the stack's gap, `PVKStack` says so with the share, the current and
  the wavelength, and keeps the numbers as `PVKStack.subgap`. No result changes. The manual's own examples give the warning (their
  parameter sets have a gap of 1.70 eV and the MAPbI3 tables absorb to about 800 nm); the two pages say so.
- **Fix, `picaflor.tandem`**: a lumped top cell that limits the current and has no shunt now gives the tandem's short-circuit current, fill
  factor and efficiency (`figures_by_junction`: the curve taken with the top junction voltage as the variable); before, `jsc`, `ff` were
  None. Every tandem that had them is unchanged.
- **Fix, device files**: `load_pc3d_file` reads back a spectrum table of more than 60 rows as it was written (before, the rows beyond the
  60th were dropped without a message; L82). Files of PC3D read as before.
- **Fix, open circuit**: `Simulation.solve_voc` and `light_iv` no longer issue the `OuterNewtonWarning` (L37) of attempts that the restarts
  then recover; a result that stays unrecovered warns once, as in contact mode. Results are unchanged.

### A second mobile ionic species in the perovskite (11 Dec 2026)

- **`picaflor.pvk.MobileIon`, `PVKStackDevice.second_species`** (off by default): a second mobile ionic species of charge +1 or -1
  with its own mean density, diffusivity and optional ceiling, on its own immobile background. The stack solver takes it in states at
  rest, frozen states, scans (fixed and adaptive steps), transients (also at open circuit and with a series resistance), with either
  treatment of the transport layers, both statistics and the carriers' storage. States carry it as `ions2` (`level2` at rest), scans
  and transients its number as `number2`; `frozen` and `frozen_iv` take the state whose ions are held.
- Two species of the same charge and diffusivity reproduce one species of the summed density to round-off; each species keeps its number
  to round-off. In the illustrative set of the gate the sign of the second species changes a scan far less than its density and
  diffusivity do.
- The compiled assembly has the second species (equal to the numpy assembly to round-off), and so have the small-signal impedance
  (`picaflor.pvk.protocols.impedance`) and the tandem (`PVKTandem`). `BandDiagram.ions2` holds its density in the diagrams of
  `standard_result`.
- Compared with ChargeTransport.jl 1.11.0 run with a fourth carrier, for a second species of either sign: scans forward and back
  within 0.010 % of J_sc and 0.04 mV in V_oc, both species at equilibrium within 0.03 % of their mean density.
- Limitations: LP2 is now "Two mobile ionic species at most". LP33 (what did not take a second species) was added and lifted in
  the same version.
- Interface: the Perovskite tab has a choice "Second mobile species" (none, positive, negative) with its density, mobility and
  largest density; the Tandem tab's top cell takes it from there.
- With one species every result is unchanged (bit for bit against a reference written before the change).

### Fixed charge at the interfaces (14 Dec 2026)

- `PVKStackDevice.fixed_charge_etl`, `fixed_charge_htl`: a sheet of fixed charge (elementary charges per cm², either
  sign) at the ETL/perovskite or perovskite/HTL interface, in Poisson's equation at the interface node: field-effect
  passivation by charged interlayers or interfaces. Default 0: every result unchanged.

### Interface velocities set by the ions (13 Dec 2026)

- `picaflor.pvk.IonCoupling` and the optional field `InterfaceRecombination.ion_coupling`: in `PVKStack` the recombination
  velocities of an interface can follow the density of a mobile ionic species at the interface, v = v_0 g(x), x = c / c̄
  (forms `"power"` x^γ, `"linear"` 1 + β (x − 1), or a function with its derivative; the vacancies or the second
  species; the interface node or a mean over a width in nm or the ions' Debye length; optional bounds). The dependence
  is in the Jacobian of both assemblies. States at rest, frozen states, scans, transients and `PVKTandem` take it.
  Without a coupling every result is unchanged.
- The small-signal impedance and the reduced model refuse a coupled interface (limitation LP34), as does a stack with
  flat transport layers and Boltzmann statistics.

### Impedance down to zero frequency; the dark point at 0 V; a warning on the cut of the edge table (13 Dec 2026)

- `picaflor.pvk.protocols.impedance` keeps the number of each mobile ionic species exactly: one row of each species is replaced
  by the conservation of its number, so the admittance is accurate at any frequency however low and at `f = 0`, where it is
  the slope of the stabilised curve (2.1e-5 against that slope from 1e-7 to 1e-14 Hz and at 0; before, the result lost
  accuracy as 1/f below about 1e-8 Hz). From 1e-4 Hz up the values change by less than 1e-6. Limitation LP16 no longer has a
  low-frequency loss.
- A dark contact-mode solve at 0 V (the point at 0 V of a dark sweep) is now reported as converged when the state is the
  equilibrium: PC3D's stop test compares round-off with round-off there, and the Newton stage does not run. The result's
  `newton` record holds `equilibrium` and `deviation` (`picaflor.outer_newton.equilibrium_deviation`). No current and no state
  changes; `Numerics.legacy()` is unchanged.
- `picaflor.fullcell_workflow.full_cell` warns (`EdgeCutWarning`) when the edge table it builds cuts the unit cell through the
  middle of a finger, while the outline of a full-cell design lies in the middle of a gap; the message names the other value
  of `Wall.flip`. `fullcell_workflow.wall_cut(dev, wall)` tells where the wall cuts ("finger", "gap" or None). Nothing is
  computed differently.

### Surface layouts at another temperature (12 Dec 2026)

- **`picaflor.layout.SurfaceLayout.scaled(jo1, jo2, gsh)`**: a copy of a layout with the J01, J02 and shunt conductance of the
  background and of every feature multiplied; geometry, contacts, sheet resistance and optical properties are kept.
- `PC3DDevice.with_temperature` (PC3D's temperature model) and `tmodels.device_at_temperature` (`skin_tlaw = "nieff"`) now
  scale the regions of `front_layout` and `rear_layout` with the factors of the face's tables, so temperature sweeps and
  coefficients of a layout device are right. PERC 2D given as layouts of its own tables agrees with the table device at
  50 °C to the last digit printed with `Physics.temperature_set()` and within 2e-6 relative with PC3D's model (the rounding
  of its table form); before, the layouts kept their J0 and V_oc was 50 to 55 mV too high at 50 °C. Limitation L55 is
  lifted. A device without a layout is unchanged, bit for bit.

### Temperature-dependent silicon models (`picaflor.tmodels`)
- **New module `picaflor.tmodels`** and new options of `Physics` for the temperature dependence of the silicon models,
  each off by default: a device without them, and `Physics.modern()`, give the same results as before. Manual: the
  modelling pages "Silicon models against temperature", "A cell at another temperature" and "Free-carrier absorption",
  the reference page "Temperature and free-carrier options", the user-guide page "Temperature and free-carrier
  absorption", and example notebook 20.
- **Band gap and densities of states**: `eg_model = "sentaurus"` (E_g0 − αT²/(T + β)) or `"green1990"` (Bludau and
  Macfarlane, three ranges) beside Pässler's; `dos_model = "sentaurus_formula1"` (masses that follow the gap),
  `"sentaurus_formula2"` (T^3/2) or `"green1990"`.
- **Intrinsic density**: `ni_model = "dos"` (from the densities of states and the gap) and four published fits,
  `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"`; `ni_300` pins any n_i model to a chosen value at
  300 K.
- **Band-gap narrowing from the doping**: `bgn = "bennett_wilson"`, `"slotboom"`, `"old_slotboom"`, `"del_alamo"`,
  `"jain_roulston"`.
- **Incomplete ionisation** of the bulk dopant (`dopant`: B, Al, In, P, As, Sb): `ionisation = "fixed_level"`, or
  `"altermatt2006"` (the dopant-band model of Altermatt, Schenk and Heiser; P, As, B, Al), held at its equilibrium value
  under injection.
- **Mobility**: `"lattice"`, `"masetti1983"`, `"arora1982"`, `"reggiani2002"` (University of Bologna, 25 to 700 °C),
  `"dorkel1981"` (Dorkel and Leturcq, with carrier–carrier scattering; 200 to 600 K), `"mnatsakanov2004"` (Mnatsakanov
  et al., majority carriers; 50 to 1000 K) and `"klaassen1992_arsenic"`.
- **Radiative recombination**: `b_low = "nguyen2014"` (Nguyen, Baker-Finch, Macdonald 2014: 90 to 363 K); photon
  recycling, `photon_recycling = "niewelt2022_planar"` or `"niewelt2022_diffuse"` (the radiative rate times 1 − f_PR of
  the wafer thickness; Niewelt et al. 2022), or `"fell2021_planar"` or `"fell2021_diffuse"` (the reabsorbed fraction
  of Fell et al. 2021 from the emission spectrum at the device's temperature, thickness and carrier densities;
  `tmodels.f_reabs_fell2021`). Photon recycling also acts in the edge cells, with the unit cell's factor.
- **Auger recombination**: `intrinsic = "black2026"` (Black, Zhu, Hameiri, Macdonald 2026: 117 to 463 K), `"sentaurus"`
  (temperature polynomial with an injection factor), `"altermatt1997"` (70 to 400 K, low injection), `"richter2012"` and
  `"kerr2002"` (both 300 K).
- **SRH recombination**: lifetimes against temperature, `srh_tau_law = "power"`, `"exp"` or `"multiphonon"` (a capture
  barrier) with `srh_tau_coeff`; a defect library, `srh_defects = (("Fe_i", 1e12), ("FeB", 5e11))`: Ti, Mo, interstitial
  iron, iron–boron pairs and nickel with their levels, capture cross-sections and the temperature law of each (Rein
  2005), and interstitial chromium and chromium–boron pairs after Sun et al. 2014 (`"Cr_i"`, `"CrB"`) and Schmidt et
  al. 2007 (`"Cr_i_schmidt2007"`, `"CrB_schmidt2007"`); `tmodels.level_from_ec`.
- **Fermi–Dirac statistics** in the quasi-neutral bulk of the 1D, 2D and 3D solvers: `statistics = "fermi_dirac"`.
- **A cell at another temperature**: with PC3D's temperature model disabled, `PC3DDevice.with_temperature` applies the
  laws of the device's `Physics`. `skin_tlaw = "nieff"` scales the J01 tables with n_i,eff² and the J02 tables with
  n_i,eff of the chosen models (with `skin_gamma`, `skin_ea` an activation term on top); `optics_tlaw = "green2022"`
  scales the absorption column with the measured temperature coefficients of Green 2022, `"eg_shift"` shifts the edge
  rigidly with the band gap. Without `skin_tlaw`, a device whose n_i follows the temperature keeps its J0 tables fixed
  and its temperature coefficient of V_oc has the wrong sign (limitation L64).
- **`Physics.temperature_set()`**: a consistent set that follows the temperature (Couderc n_i pinned to 9.65e9 cm⁻³ at
  300 K, Schenk band-gap narrowing, Klaassen mobility, Altermatt radiative with Nguyen's B(T), Black 2026 Auger, the
  surface law and the Green 2022 absorption law; with `dopant="B"` the incomplete ionisation of Altermatt 2006).
- **`analysis.temperature_sweep(dev, temperatures_c)`**: the light I–V figures against temperature.
- **A full cell at another temperature**: `tmodels.fullcell_case_at_temperature` gives the metal lines the temperature
  coefficient of silver, copper or aluminium (`tmodels.TCR`) or a number; `tmodels.n_green2022`, the refractive index
  against temperature.
- **Free-carrier absorption** in PC3D's pass optics: `Physics.fca_model` (`"baker_finch2014"`, Baker-Finch et al. 2014
  for heavily doped silicon, times T/300 by default as an assumption, `fca_t_law`; `"sturm_reaves1992"`, ∝ T λ²). The
  bulk's free carriers and a heavily doped region at each face (`fca_front`, `fca_rear`: sheet densities or a depth
  profile) absorb, the regions at every crossing; the optical balance books the parasitic part as `A_fca` and
  `analysis.current_losses` as `fca`. `fca_front_by_sheet`, `fca_rear_by_sheet` give the regions of a face with a given
  sheet resistance their own sheet densities. Text-Z optics carry the absorption too (`textz.fca_depth`,
  `TextZ.j_fca`). `tmodels.fca_coupled_solve` lets the bulk's absorption follow the solved carrier densities;
  `tmodels.device_with_fca` writes the absorption into the spectrum table.
- **`ModelRangeWarning`** (`picaflor.robust`): a model used outside the temperature range of its source says so once per
  solver set-up and names limitation L63. `Physics.modern()` warns outside 290 to 310 K (its Auger model and radiative
  coefficient are 300 K values); the fit of Trupke's B(T) warns outside 77 to 300 K, Nguyen's outside 90 to 363 K. The
  warning of `fca_model` on a device with a given generation profile names L72.
- **Register of limitations**: L63 to L76 (temperature ranges, fixed J0 tables, the rigid shift of the absorption edge,
  free-carrier absorption, mobility and ionisation models, the edge cells, a full cell, the defect library, photon
  recycling); L4 rewritten for the Fermi–Dirac option in the bulk.
- **picaflor-s**: `PC3SDevice.ni_model` (a published fit of n_i(T), pinned to `ni25` at 25 °C), `auger_model`
  (`"niewelt2022"`, `"black2026"`, `"altermatt1997"`, `"sentaurus"`), `ionization = "altermatt2006"` with `donor` and
  `acceptor`, `fca_model` and `fca_t_law` for its photogeneration, `PC3S.free_carriers()` (the sheet densities and
  profile of a solved region in the form `Physics.fca_front` takes) and `PC3SDevice.with_temperature(...)`, which converts
  the inputs that hold at one temperature only (`nc`, `nv`, `auger_p`, the SRH lifetimes, the absorption column); module
  `picaflor_s.temperature`. The default is PC3S as before. Register of picaflor-s's limitations: LS18 to LS21; LS17 rewritten.

### Edge and full cell
- **Edge of a 3D cell.** `picaflor.edge3d`: the strip of a cell whose surfaces depend on x and y (rear point contacts,
  interdigitated back contacts), with the recombining wall or a mirror at x = 0, one unit-cell period in y with mirror planes, and
  Newton's method with a sparse Jacobian (`EdgeDevice3D`, `EdgeCell3D`, `edge_current`). The physics options, the damage
  strip, the edge zone, surface layouts and defects: the next entries. Rear points of about 0.1 % of the rear (2 % × 2 % of
  the unit cell) and round contacts below about 55 µm radius in a 1 mm cell are not solved at the default meshes
  (limitation L41).
- **Edge of a 3D cell: the device's physics.** The 3D strip and its edge table take the device's `Physics`, with the code
  of the 2D edge cell and of picaflor's own solvers: radiative recombination, the intrinsic (Auger) model, Klaassen mobility
  at every cell face, Schenk band-gap narrowing and the n_i model in the cells and at the surface and wall nodes, bulk SRH
  levels, the boron-oxygen defect and lifetime tables, the skin laws (`skin_nieff`, the J01 factor table, surface SRH with
  a fixed charge) and the contact laws (MIS, MS, vertical resistance under the contacts). `EdgeDevice3D.from_pc3d` reads
  them from the device, and `EdgeDevice3D.with_physics` sets them on a hand-built device. So
  `edge_table_from_device` and `fullcell_workflow.full_cell` give a 3D case an edge table with the same physics as its
  unit cell; before, a 3D device with any `Physics` option was refused. The options that the 2D cell refuses (`tls_*`, an MS
  minority path, `skin_rv_*`, `metal_*`) are refused for a 3D device with the same messages. With `Physics()` every result
  of the strip and of the table is bit for bit unchanged, and so is every result of the 2D cell.
  The models add 3 to 9 % to the time of a table (3.5 to 4 minutes on one core for the examples), and change the table of
  the point-contact example by up to 11 %.
- **Edge cells: region averages no longer leak across a region edge (a correction; results change slightly).** The
  surface properties of a mesh cell are averages over the regions that the cell overlaps. A mesh point and a region edge
  that differ in their last bit gave a cell an overlap of about 1e-16 with the neighbouring region; the averages were
  not affected, but a cell with a sheet conductance of 1e-17 was joined to the neighbouring layer with half its sheet
  conductance, and a cell with a contact conductance of 1e-13 counted as contacted. A region now enters a cell's average
  only if it covers more than 1e-9 of the cell (`edge.OVERLAP_MIN`). The error was of first order in the mesh size:
  it changed the edge current of the 2D example PERC by 0.14 % at the default mesh level (0.28 % at level 0), a 2D cell
  with layouts (IBC) by 0.8 % (2.1 % at level 0) and the default 3D table of a cell with rear points by 4 %; cells whose
  region edges fall on mesh points exactly were not affected (TOPCon 2D, IBC 3D). With the correction a mirror strip is
  exactly proportional to its number of periods, so an edge zone made of the unit cell's own columns gives the edge
  current without a zone to round-off (it differed by 0.3 % at level 0).
- **Edge of a 3D cell: damage strip, edge zone, surface layouts, bulk defects.** `picaflor.edge3d` and the 3D edge table
  take the damage strip of the wall (`Wall.damage_width`, `damage_tau`), the edge zone (`EdgeZone`, uniform along the
  edge; `edge_table_from_device(dev3d, zone=...)`, `edge3d.edge_table(..., zone=...)`, `EdgeDevice3D.zone`), surface
  layouts with rectangles and circles (`edge3d.LayoutRegions3D`; each surface node averages the layout over 16 x 16
  sample points with the layout's own lookup; rectangles are exact, the area of a circle is right to 0.1 %) and the
  point, line and plane defects of the device. For an edge along x the layouts and defects are transposed with the unit
  cell. Still refused for a 3D device: `tls_*`, an MS minority path, `skin_rv_*`, `metal_*` (as in 2D).
- **Edge cells: bulk defects.** The 2D cross-section takes the line and plane defects that a 2D device can carry, and the
  3D strip all three kinds (`edge.EdgeDefects`). A defect is taken as picaflor's own solver realises it at the device's
  resolution: on nodes of the solver's grid, each node standing for a box of one node spacing, with PC3D's rule for the
  strength on a face of the unit cell; the edge cells spread it over their own mesh cells by the overlap with those
  boxes, so the unit-cell table and the edge table of a full cell carry the same defect. The defect's rate is part of the
  Newton system (no damping factors); every strength up to the device's defaults (1e-9 A, 1e-8 A/cm, 1e-7 A/cm²)
  converged in the checks.
- **Edge cells: the derivative of the surface and wall laws with the newer models (a correction).** With any bulk or
  surface model other than PC3D's, the edge cells took the derivative of the surface recombination (J01, J02, Gsh) and of
  a J0 wall as a difference quotient over a step set by the doping. The J02 and Gsh terms are not linear in the minority
  density, so in the dark at low voltage the quotient was not their tangent and Newton's method ended with "edge Newton
  did not converge" (an edge zone or a surface column with a J02, a J0 wall with a J02). The derivative is now taken in
  closed form; converged results are unchanged (1.6e-14).
- **Edge cells: refusals that name their limitation.** The refusals of `EdgeDevice.from_pc3d` (limitation L39), those of
  the 3D strip (L40) and the failure of the strip's Newton iteration (L41) end with the sentence that names their entry
  on the Limits page and carry it as the attribute `limit`, like the other messages of the engine.
- **Edge table of a 3D cell**. `edge.edge_table_from_device` takes a 3D device (one whose
  `requires_3d()` is True) and returns the `EdgeTable` of the 3D strip (`edge3d.edge_table`): I_e(V, s) = (I(wall) −
  I(mirror)) / L in A per cm of edge, solved along the voltage nodes. Defaults: 4 periods, mesh level 0, 8 cells in z, nodes
  0.025 V apart over the range of the voltages given (`v_step`; 0 takes the voltages as given); about five minutes per
  table of 31 nodes on one core for the examples. A row of the surface table with a point contact
  (a contact that does not run through every row of its column) has at least 3 cells in y (`ny_contact`). Measured errors of
  the defaults against mesh level 1: up to 1.9 % up to 0.6 V and 3.5 % at 0.65 V for a cell with rear points of 6 % × 10 %,
  up to 1.1 % for an IBC cell (`nz=12` gives 1.4 %, 2.8 % and 0.6 % at 2.5 times the time); 4 periods
  against 8 ≤ 0.08 %; and between the nodes the interpolation adds at most about 0.3 %
  (0.05 V nodes gave up to 3 % where the edge current bends). `edge_along` "y" (default) or "x" (`EdgeDevice3D.transposed()`, also new for `SurfaceRegions3D`). A 2D device with `edge_along="x"` is refused. `fullcell_workflow.full_cell(dev, case,
  wall=...)` with a 3D device uses it (`edge_periods`, `edge_level` now default to None: the defaults of each path). The
  2D tables are bit for bit those of before. The messages of `EdgeDevice.from_pc3d` and `SurfaceRegions.from_layout` for a
  3D device now name `picaflor.edge3d`. Notebook 16 has a section 5 on a cell of 3D unit cells.
- **Full cell: warnings and loss differences**. `fullcell.build` warns (`UserWarning`, the run
  continues as before) when the edge law is `EdgeLaw("table")` and no edge table is given (the edge current is then zero),
  and when the unit-cell table comes from a device with a series resistance (`UnitCellTable.series_r`, new: 0.0 from
  `from_simulation`, None from arrays; the resistance would be counted twice). New `fullcell_workflow.feature_losses(case,
  table, edge_table=None, p_in=0.1)`: the power lost to shading, to the `rho_c`/`tlm` contacts and to the edge, each as the
  difference of two runs. New `EdgeTable.fit_dark_window(width=0.2)`: the dark fit on the window of that width where the
  diode law fits best (`fit_dark` unchanged).
- **Fixed: edge length of a chamfered or polygon outline with `EdgeLaw.sides` "x" or "y"**. The chosen sides
  received the whole perimeter (4 x 4 cm with 1 cm chamfers: 13.657 cm for "x", "y" and "all"); they now get their share
  ("x" and "y" 6.828 cm each, adding up to "all"). Rectangles and `sides="all"` are unchanged.
- **Edge zone.** `picaflor.edge.EdgeZone` and `ZoneColumn`: a strip between the wall and the first unit cell with its own
  front and rear columns (contact, sheet, J01, J02, Gsh, front transmission) and optional lifetime; `EdgeDevice.zone`,
  `edge_table_from_device(..., zone=)`. Without a zone the edge table is bit for bit the previous one. `fullcell.Line.in_edge_zone`
  (default False): the line adds no shading in the network, so the frame's shading is counted once, in the zone. Opt-in.
- **Edge cell: the modern physics and 2D surface layouts.** `picaflor.edge.EdgeDevice.from_pc3d` accepts every
  `Physics` option that has a cross-section form (bulk models of `simodels.BulkPhysics`, `skins.SkinLaws`,
  `contacts.ContactLaws`) and 2D `SurfaceLayout`s (`SurfaceRegions.from_layout`); new `EdgeDevice.with_physics`. The
  options without one (`tls_*`, MS minority path, `skin_rv_*`, `metal_*`) raise `NotImplementedError` (bulk defects:
  "Edge cells: bulk defects" above).
  Opt-in: with `Physics()` every edge result is bit for bit that of 2.3.0.
- **Removed cuts from `picaflor.fullcell`.** The class `Cut` and `FullCellCase.cuts` are gone (they were released in 2.3.0): a
  cut did not cut a busbar lying on a column boundary, so a half or segmented cell is now made as a smaller cell with its
  own outline, lattice and lines. `FullCellCase.from_dict` still reads a case saved with an empty `"cuts": []` and raises
  a `ValueError` for a non-empty list. Breaking change for code that used `Cut`.
- **Fixed: lines on column boundaries shade.** A line with `on_boundary=True` now shades its two neighbouring columns by
  half of `shade_width` (its width when `shade_width` is `None`) each, as lines inside cells shade theirs; before, such a
  line shaded nothing. Results change only for a case with an on-boundary line that has a width and no `shade_width`; every
  case that sets `shade_width = 0.0` is bit for bit unchanged.
- Notebook 16: the finger pitch is twice the unit-cell width (20 fingers on the 4 cm cell, not 40); the text and the
  numbers were re-read against the new output.
- **Removed `pyc3d.pc3s`** (the names are those of the releases that had it). PyC3D 1.0.0's own copy of PC3S, a deprecation stub since 2.0, is gone: `from pyc3d.pc3s import ...`
  now raises `ModuleNotFoundError`. Use `picaflor_s` (`from picaflor_s import PC3S, PC3SDevice`; constants in `picaflor_s.constants`).
  This is a breaking change for code that still imported the stub. The two deprecated functions that went through it,
  `SurfaceParameters.from_pc3s` and `j0_table_from_pc3s` in `picaflor.coupling`, are removed with it: use
  `picaflor_s.coupling.surface_parameters(dev, label)` and `picaflor_s.coupling.j0_table(dev, voltages, j0_ref)`.

### Engine robustness
Engine robustness: failures end with a sentence, a solve that fails is solved again from a state that converges, a
lifetime table enters the solver's numerics and its Auto resolution, and the quantum efficiency works with Text-Z optics. `Numerics.legacy()` is
unchanged, bit for bit. With `Numerics()`, every case without a lifetime table that solved before gives the same results
bit for bit; a case with a lifetime table changes at the level of the discretization (measured: at most 1.7e-5 of Jsc at
a point of the I–V, 9.3e-7 of Pmax, 0.5 µV in Voc, 1.4e-6 of a lifetime, each about 100 to 3000 times below the
difference between resolution 20 and 40), and a lifetime table whose diffusion length is short against the mesh raises
the Auto resolution; a solve that failed before may now return.
- **Bulk defects.** A case with a strong point, line or plane defect (the engine's own default strengths) no longer ends
  in a `ZeroDivisionError` or a singular matrix. A false open-circuit state (the whole generation flowing out of the
  contacts) is not accepted; the sweep is extended in growing voltage steps to the sign change of the current; a state
  that is not finite ends that point; a dark curve with a failed last point does not keep an unsolved row. A case with no
  usable open-circuit voltage or fewer than five dark points ends with `picaflor.robust.BulkDefectError`.
- **Open-circuit solve.** After a failure the solve is repeated from an estimate that uses the lifetime table, from lower
  starts and by raising the generation in steps (`Numerics()` only; `Numerics.legacy()` has no restarts); a restarted state
  is accepted only when it is converged and its current is below 2 % of the generated current. A constant lifetime table of
  1 ms or less on an ideally passivated wafer no longer ends in a singular matrix. No solution ends with
  `picaflor.robust.OpenCircuitError`; a state that is not finite ends the solve of that point as not converged.
- **Quasi-steady-state lifetime.** `analysis.qss_lifetime` reaches 1e21 cm⁻³ s⁻¹ on the PERC, TOPCon and IBC examples; a
  generation without a steady state ends with `picaflor.robust.QSSLifetimeError`, whose sentence names it. The rule of a
  lifetime table outside its first and last rows (constant, no extrapolation) is documented; the code is unchanged.
- **Quantum efficiency with Text-Z.** `TextZ.spectral` (default `False`) keeps the wavelength resolution; with `True`,
  `TextZ.monochromatic(dev, lam, alpha, phi)` is the generation of one wavelength and `Simulation.eqe_fast` and
  `eqe_accurate` use it (bias light included). A quantum efficiency with Text-Z and `spectral=False`, with a generation
  profile, or with Text-Z and the rear side ends with `picaflor.robust.EQEUnavailableError`. **Behaviour change:** before, a
  quantum efficiency on a device with a user generation silently used the device's own optics and ignored the generation.
- **Lifetime tables in the solver.** PC3D's bulk solution takes its reference diffusion length from the device lifetime,
  which knows nothing of `Physics.bulk_tau_table`; a table far shorter than the device lifetime made the solves diverge,
  at open circuit and at a fixed voltage. New option `Numerics.table_reference` (default `True`; `Numerics.legacy()`
  `False`): a case with a table takes the reference from the table (`srh.table_reference_lifetime`; new
  `Solver2D.use_table`, `Solver3D.use_table`) and the starting estimate of its open-circuit voltage from the flat-band
  estimate with the table's recombination (`voc_estimate`; the separate `voc_estimate_table` methods of the solvers are
  removed), for every solve of the simulation. A bare wafer with a 5 ns table returns its quasi-steady-state lifetime in
  about a second (before: 4 to 20 minutes, or not at all), and its dark I–V converges (with a 50 ns table one dark
  point, at 0.5 V, keeps PC3D's own result with a warning: the depth series gives Γ ≤ 0 deep in the wafer). The
  converged equations do not depend on the reference except through the truncated Fourier series, which is why results
  with a table change slightly (above).
- **Restarts and continuation in one place.** `picaflor.continuation` holds every restart: the open-circuit starts, the
  generation ramp (now also in contact mode, at the fixed contact voltage) and the voltage continuation. A single
  contact-mode solve whose Newton stage fails is now solved again, first by the ramp (with light), then from the nearest
  lower voltage that converges (before: only inside a voltage sweep); the Newton record of a recovered result says how
  (`continued_from_generation` or `continued_from`), and the `OuterNewtonWarning` comes only if it stays unrecovered. New
  argument `Simulation.solve(..., recover=True)`. Voltage sweeps are unchanged: their points are solved without these
  restarts and recovered from the neighbouring points first; a point that is still not recovered then gets them.
- **No futile restarts where PC3D's clip acts.** A contact-mode solve whose Newton stage cannot take a single step from
  PC3D's state while the bulk series of that state gives Γ ≤ 0 at some node is not restarted any more
  (`continuation.recoverable`). There the carrier densities fall below what the series and double precision resolve (a
  rear surface at 1e-23 of the front behind a short diffusion length, for example), the residual does not respond to the
  unknowns at those nodes, and every start meets the same equations. PC3D's result is kept with one warning, as before
  the restarts; a single solve at such a point takes one Newton stage (0.1 to 10 s) where the restarts took up to 97 s.
  Where the Newton stage takes steps, the restarts run as before. The Newton record gives `clipped`, the number of such
  nodes (`outer_newton.clipped_nodes`). All other solves are unchanged.
- **No Newton stage from a PC3D state that did not converge.** In contact mode the Newton stage is not started when
  PC3D's own iteration did not meet its stop test (its state can carry currents of 1e2 to 1e8 A/cm², far from any
  solution). The Newton record says `not_run`, and the solve counts as failed, so the restarts solve it again from a
  converged state: in a sweep from the neighbouring voltages, in a single solve from a lower generation or voltage. Of 14
  measured points of this kind the Newton stage failed at 11 (25 to 180 s each); now 12 of the 14 converge (2 more than
  before), with currents within 1e-12 of the former ones, and the 14 take 207 s instead of 898 s. The dark I-V of a
  300 µm wafer with a 50 ns lifetime table takes 62 s instead of 179 s, with 5 ns 44 s instead of 485 s. Solves where
  PC3D met its stop test, and open-circuit solves, are unchanged bit for bit; in voltage sweeps with MIS contacts a few
  points now come from a neighbour instead of a direct Newton stage and differ in the last digits (at most 7e-13).
- **Bulk-defect states as Newton unknowns.** Near a strong bulk defect, Γ at the defect node is a small remainder of the
  bulk Fourier series (6e-7 of its terms for a line defect of 1e-8 A/cm), so the Newton stage stalled at round-off
  or crept near Voc, and the result was PC3D's unconverged one (0.1 % off). The Newton stage now keeps the state of
  every defect node as an unknown, ln(p n / ni²) at the node, with its own equation, as PC3D's iteration keeps it as a
  damped state (`Numerics.defect_unknowns`, default on, off in `legacy()`; same equations). The light I-V of PERC 2D
  with such a line defect: every point converges, to PC3D's own iteration at goal 1e-9 within 3e-9, Voc moves by
  55 µV to the voltage where the current is zero, and the curve takes 1.6 s instead of 141 s. Devices without bulk
  defects are unchanged bit for bit; converged solves of defect devices change in the last digits (at most 1.6e-10).
  Dark solves next to strong point and plane defects still keep PC3D's result with a warning (limitation L9).
- **Auto resolution with a lifetime table.** New option `Numerics.table_resolution` (default `True`;
  `Numerics.legacy()` `False`). The "Auto" resolution also takes the diffusion length of a lifetime table,
  √(D·τ) with τ from `srh.table_reference_lifetime` (new `PC3DDevice.table_diffusion_length`;
  `PC3DDevice.harmonics(table=...)`): PC3D's lateral rule with the shorter of it and the device's diffusion length, and
  40 harmonics in depth when the depth step at 20 is longer than half of it; never above 40. When the depth step at the
  resolution used (Auto or fixed) is still longer than half that length, `Simulation` issues a
  `picaflor.robust.ResolutionWarning` that names the diffusion length, the step, the resolution used and the one recommended
  (`robust.recommended_resolution`). A fixed resolution is never changed. Measured on a 300 µm wafer: with a 5 ns table
  the dark current at Auto was 2.05 times the long-base value; it is 1.31 at the new Auto (40 harmonics, warning: 160
  recommended) and 1.02 at 160. With 50 ns: 1.13, 1.03, and 1.008 at 80. Cases whose table is not short against the mesh
  keep their resolution and results bit for bit.
- New module `picaflor.robust` with the exceptions (all `RuntimeError`): `SolveError`, `OpenCircuitError`,
  `BulkDefectError`, `QSSLifetimeError`, `EQEUnavailableError`, and the warnings `ResolutionWarning` and
  `StrongDefectWarning`.

### Register of limitations
- **Numbered limitations.** The Limits page of the manual is a register: every known limitation of the model has a number
  that never changes, L1 to L62 (with what happens, when, why, how large the error is, what to do, and since which
  version), and the picaflor-s Limits page numbers picaflor-s's, LS1 to LS17. A limitation that a later version lifts keeps its
  entry, marked as lifted. New: the clip of Γ ≤ 0 next to strong bulk defects in dark solves (L9), a lifetime table short
  against the depth step (L28), the clip of Γ ≤ 0 away from bulk defects (L36), and rear contacts of about 0.1 % to 0.2 %
  of the rear in the 3D edge strip (points of 2 % × 2 %, round contacts below about 55 µm radius in a 1 mm cell), which do
  not converge under light (L41). L43, the mirror-reference error of the edge zone, is withdrawn: it was the error of the
  region averages corrected above; its number is not reused.
- **Messages that name their limitation.** The exceptions of `picaflor.robust`, `ResolutionWarning`, `OuterNewtonWarning`,
  the series-resistance warning of `fullcell.build`, and picaflor-s's `NewtonFallbackWarning` and `SchenkBoltzmannWarning`
  end with "See limitation L9 on the Limits page of the picaflor manual." (or LS…) and carry the number as the attribute
  `limit`. New: `picaflor.robust.LIMITS`, `limit_anchor`, `limit_reference`, `LIMITS_PAGE` and `picaflor_s.limits` (the same for
  picaflor-s). The record of a failed Newton stage (`result.newton`) also holds `limit`; the cause chooses it (PC3D's iteration
  far from the solution, the clip of Γ ≤ 0 next to a defect or elsewhere, open circuit behind a limiting contact). The
  text of these messages changed; results are unchanged bit for bit.
- **Warning for strong point and plane defects.** `Simulation` issues one `picaflor.robust.StrongDefectWarning` when an
  enabled point or plane defect is strong enough that dark solves next to it may keep an unconverged result: a point
  defect from 10⁻¹¹ A and a plane defect from 10⁻¹⁰ A/cm² on a p-type wafer of 10¹⁶ cm⁻³, scaled by the wafer's q·D·n₀ of
  the minority carriers for another wafer (`robust.strong_defect_note`, `STRONG_DEFECT_IO`).

## 2.3.0 — 13 November 2026 (PyC3D 2.3.0 and PyC3S 2.3.0)
Full cell, PyC3S Schenk band-gap narrowing and PyC3S Klaassen mobility. There is no
2.2.0 release. Every new model is opt-in; defaults are unchanged.

Edge cell and geometry-driven full cell. Opt-in; defaults unchanged.
- `pyc3d.edge`: 2D finite-volume edge cell (wall: SRH velocity, J0 law or mirror; optional damage strip), `EdgeTable`,
  `edge_table_from_device`, Richardson extrapolation.
- `pyc3d.fullcell`: geometry integrator (fingers, busbars, busbarless, pads, TCO, rear grids, IBC, tapered lines,
  segmented cells) with loss breakdown; `pyc3d.fullcell_workflow.full_cell`.
- `FullCell.edge_table` (new optional field; `j0_edge` path unchanged).
- Notebook 16 (`examples/16_full_cell.ipynb`): edge table, loss breakdown of a full cell and edge loss against cell size.

Klaassen mobility (PyC3S only). Opt-in; with `mobility="PC1D"` (the default) every result equals that of 2.1.0.
- Klaassen's 1992 unified mobility (`pyc3s.klaassen`, `PC3SDevice.mobility = "Klaassen"`, device-file key `Mobility`):
  the mobility of each carrier at every node follows from the ionised dopant densities and the electron and hole densities
  of the current state (carrier–carrier and screened impurity scattering, clustering, temperature), where PC3S's PC1D
  mobility is fixed by the doping. Parameters and arithmetic are those of `pyc3d.simodels.klaassen_mobility`. `PC3S.mobilities()`
  returns µ_n and µ_p in the current state; the wafer resistivity and the sheet resistance use the selected model.
- The analytic Newton Jacobian includes σ's dependence on the other carrier's quasi-Fermi potential with Klaassen's model.

Schenk band-gap narrowing (PyC3S only). Opt-in; with `bgn="PC3S"` (the default) every result equals that of 2.1.0 bit for bit.
- Schenk (1998) band-gap narrowing for Fermi–Dirac statistics (`pyc3s.schenk`, `PC3SDevice.bgn = "Schenk"`, device-file
  key `BGN`): exchange–correlation part (Eq. 33) from the carrier densities and ionic part (Eq. 37, device reading of
  Eq. 39) from the dopants (the ionised ones with incomplete ionisation); both bands narrow by half of ΔE_g, solved
  with the carrier densities at every node by a fixed-point iteration (a `FloatingPointError` where it has no solution).
  `bgn="Schenk"` with Boltzmann statistics warns (`SchenkBoltzmannWarning`). `vp_*`/`vn_*` have no effect with it;
  `defect_bgn` is added once, half to each band.
- The analytic Newton Jacobian includes σ's dependence on the other carrier's quasi-Fermi potential, which the Schenk
  shift introduces (absent, and so unchanged, for PC3S's narrowing).
- Parameter reference regenerated; API page `pyc3s.schenk`; modelling page on statistics gains the section on
  band-gap narrowing; notebooks 7, 8 and 9 gain comparison sections.

## 2.1.0 — 4 November 2026 (PyC3D 2.1.0 and PyC3S 2.1.0)
The extensions that close the gap to Quokka3 and the numerics work after 2.0, released together. Every new model is opt-in: with its
switch off the results of 2.0 are reproduced bit for bit, for `Numerics()` and `Numerics.legacy()`.
- Licence: unchanged, PolyForm Noncommercial 1.0.0. The second Required Notice line now acknowledges PC3D and PC3S
  as Paul A. Basore's programs, distributed by him free of charge (www.pc3d.info), with the request to cite them;
  it no longer speaks of an authorisation.
- README: version 2.1 summary, notebooks 11–15, the 2.1 modules in the package layout, installation from GitHub.
- Checked after the repository moved to a new computer (4 Nov 2026): test suites 353 passed, 0 failed, 27 skipped;
  all fifteen notebooks rebuilt from their sources without warnings, every text output
  and figure identical to the saved notebooks apart from run times.

### Closing the gap to Quokka3
- Bulk SRH through defect levels (`pyc3d.srh`): `Physics.srh_levels` adds any number of levels
  (E_t − E_i, τ_n0, τ_p0), `srh.level_from_sigma` converts σ_n, σ_p, N_t; `Physics.srh_device=False` drops the
  device's own mid-gap SRH; `Physics.bo_defect` adds the boron–oxygen level of Altermatt 2011, Eq. (9);
  `Physics.bulk_tau_table` takes a measured lifetime curve τ(Δn) as the whole bulk recombination
  (`bulk_tau_kind="total"`) or in addition to it (`"extrinsic"`). All off by default; results without them are
  unchanged bit for bit.
- Metal–semiconductor (Schottky) contacts (`pyc3d.contacts`): `Physics.ms_front`/`ms_rear` =
  (φ_B, A*_maj, A*_min) — thermionic emission over φ_B for the collected carriers (the MIS element with P_t = 1) and,
  at contacts of the wafer's majority polarity, over E_g − φ_B for the minority carriers, counted as contact
  recombination; `Physics.ms_image_front`/`ms_image_rear` = (N, ψ_bi[, ε_r]) add Sze's image-force lowering. With a
  minority path, open-circuit solves take the kept contacts' metal potential for Voc. Off by default.
- Vertical resistance between bulk and skin (`pyc3d.skinrv`): `Physics.skin_rv_front`/`skin_rv_rear` (Ω·cm²)
  at every node with a conducting skin, contacted or not; each skin node gets its own potential, the skin network is
  solved with the bulk edge as its source. In 1D it equals `contact_rv_*`. Off by default.
- Analysis package (`pyc3d.analysis`): current loss analysis (`current_losses`, `recombination_split`),
  Rs(J) and Rs(MPP) from a light and a pseudo I–V (`rs_curve`, `rs_mpp`), temperature coefficients
  (`temperature_coefficients`), the optical balance per wavelength (`optical_balance`,
  `lambertian.Photogeneration.calculate_rat`; it closes to about 10⁻¹⁰), the Lambertian reference (`lambertian_reference`),
  the photoconductance lifetime (`qss_lifetime`), and a least-squares fit helper (`fit`). An HDF5 export is not in the package.
- Rear grid in the full-cell network (`pyc3d.network.RearGrid`, `FullCell(rear_grid=...)`): rear fingers,
  busbars and pads on the front grid's patches; each patch between a front and a rear node, the two grids solved
  together. Without it, or with an ideal rear grid, the network is unchanged.
- Resistive metal in the unit cell (`pyc3d.metal`): `Physics.metal_front`/`metal_rear` (R_sh, Ω/sq) with
  `metal_links_*` (lines along x or y, or a sheet) and `metal_pad_*` (the pad edge, per polarity); the contact term
  takes the metal's own potential, solved with the bulk edge as its source. Off by default.
- Two-terminal tandem (`pyc3d.tandem`): `TopCell` (absorptance, reflectance and parasitic tables; a
  two-diode law, or J01 from the radiative limit with an external radiative efficiency) and `Tandem(dev, top)`: the
  bottom cell under the top cell's transmission (its filter column), the series connection at equal current and
  luminescent coupling η_lc = (f_g − 1)/f_g, f_g = 1 + n².
- Text-Z optics (`pyc3d.textz`): T_ext and Z with the 4n², Green, McIntosh, Z(α)-table and extended Basore
  models; the generation profile of Fell 2016 (first pass at θ_1, the rest uniform) as a user generation
  (`textz_device`).
- Transport-layer selective contacts (`Physics.tls_front`/`tls_rear`): Quokka3's MS current law with
  buffer-layer band offsets for both carriers, at contacts of either polarity; in open circuit the disconnected
  contacts' metal floats node by node. Off by default.
- PyC3S: Fermi–Dirac statistics and incomplete ionisation (`pyc3s.statistics`): `PC3SDevice.statistics`
  ("Boltzmann" | "Fermi-Dirac"), `ionization` ("full" | "incomplete") with `nc`, `nv`, `ed`, `ea`, `gd`, `ga` (no
  defaults; the docs quote typical values). Off by default: PC3S's results are unchanged bit for bit. Device files
  carry the new keys only when set.
- Fixed charge in the surface SRH (`Physics.skin_charge_front`/`skin_charge_rear`, Q_f in cm⁻²): the
  surface SRH of `skin_srh_*` sees the densities at the surface of a quasi-equilibrium space-charge region under the
  charge (Girisch 1988 / Aberle 1992). Off by default.
- Small-signal transients of 1D devices (`pyc3d.transient`): `pcd`, `tpv`, `tpc` and `SmallSignal1D` —
  PC3D's quasi-neutral equations linearised around a steady state of `Solver1D`, Galerkin in PC3D's z modes plus
  the sinh pair, BDF2 in time. New module; nothing else changes.
- The optical balance is no longer marked experimental (it closes to about 10⁻¹⁰). No source change.
- TLS stack per contact polarity (`Physics.tls_n_front`/`tls_n_rear`): the face's electron contacts take
  their own stack, `tls_front`/`tls_rear` then serving the hole contacts; an IBC rear can have a hole- and an
  electron-selective layer. Off by default; equal stacks give the single law bit for bit.
- Text-Z's weak-absorption agreement with PC3D's Lambertian optics is stated as ≤ 1 % at αW = 10⁻², 10⁻³ and 10⁻⁴.
- Standard analysis steps and example notebooks: notebooks 1, 2, 4 and 5 end with a "Loss and
  characterisation analysis" section (current losses, Lambertian reference, optical balance, Rs(J) and Rs(MPP),
  temperature coefficients; notebook 4 without the two steps that need surface tables); notebook 5 adds a rear grid to
  its full cell. New notebooks 12 (lifetime and recombination), 13 (contacts and metal), 14 (Text-Z optics) and
  15 (tandem). `example_helpers` gains the current-loss table and bars. The manual's start page, workflow, quick
  start, analysis and extensions pages, glossary, tutorials page and the examples README describe the 2.1
  extensions and point to the notebooks. Documented limits: the Lambertian reference and PC3D's temperature model
  act on surface tables, not layouts; Rs(J) holds at and below the maximum-power current. No source change.

### PyC3D: voltage continuation in sweeps; Quokka3 capability page (25 Oct 2026)
- New option `Numerics(continuation=True)` (default; `Numerics.legacy()` has False) and `Simulation.sweep(voltages,
  gen, g_tot)` (`pyc3d.continuation`): in the light and dark I–V and in `sweep`, a point whose Newton
  stage fails is solved again from the converged state of the nearest point of the sweep, the contact voltage stepped
  to its own. It recovers the points where PC3D's own iteration does not converge (strongly limiting MIS contacts):
  in the robustness scan, run as sweeps, 8 failures remain of 300 solves (13 before). Points that converge are not
  touched (bit-identical); `workers > 1` gives the serial results.
- `OuterNewtonWarning` now says why the Newton stage could not help, as far as the state tells (open circuit behind a
  limiting contact; Γ ≤ 0 in the bulk series next to a strong defect; or PC3D's iteration far from the solution).
- New manual page "PyC3D and PyC3S against Quokka3, capability by capability".
- PyC3S: reading a device file now closes it (`ResourceWarning` before). Example notebooks 6 and 7 cleaned of warnings
  (an unclosed file; matplotlib's pending deprecation of `set_bad`/`set_under`); all ten notebooks rebuilt on this
  version and run without warnings.
- The test suites (`tests/`) and their runner (`tools/run_tests.py`) are no longer published: they are development
  material, kept locally with the development archive, and PyC3D and PyC3S do not need them to run.
- Manual, READMEs and example notebooks revised for plain wording: headings and table columns as nouns ("Capabilities",
  "content", "purpose") instead of "what it can do", "what it shows", "how to …" and question headings.

### PyC3D: a faster Newton stage (22 Oct 2026)
- The Newton stage's linear solves have a new preconditioner (`pyc3d.newton_precond`): the bulk's
  exact response to the surface values (diagonal in the lateral Fourier modes) and the coupling of the surface
  equations to the bulk source coefficients, where PC3D's own surface Jacobian used to stand alone. GMRES needs 8–46×
  fewer iterations. Single solves at 0.55 V on a 2-core machine: PERC 2D at 160 / 320 harmonics 5.6 → 0.64 s and
  36 → 2.8 s; IBC 3D at 40 / 60 / 80 harmonics 17 → 2.8 s, 79 → 13 s and 529 → 55 s; light I–V curves PERC 2D
  1.9 → 0.53 s, IBC 3D 7.9 → 3.7 s (`Numerics.legacy()`: 0.11, 0.31, 0.44, 2.0, 5.0, 0.28, 1.6 s).
- The answers are those of the previous Newton stage (golden outputs and benchmark solves within 10⁻⁸ of it, apart
  from loss-analysis transport terms at short circuit, which round-off moves by up to 4·10⁻⁵ in either version).
- GMRES stops at a relative 10⁻⁶ (was 10⁻¹⁰) or an absolute 10⁻¹³ of the scaled residual; a solve whose freshly scaled
  residual is ≤ 10⁻⁹ and that no step can improve stops as converged.
- In the robustness scan of 300 solves two more converge (13 failures instead of 15); none that converged before fails.

### PyC3D: the Newton stage becomes the default; documentation and examples revised (21 Oct 2026)
- **Changed default**: `pyc3d.numerics.Numerics()` now has `outer="newton"`: every solve runs PC3D's iteration and then
  the Newton stage, so results are the converged solution of PC3D's equations. They move from PC3D's by PC3D's iteration
  error at the device's goal: for PC3D's PERC example Voc and Jsc by a few 10⁻⁵ and FF and efficiency by 5·10⁻⁴;
  single solves on fine grids by several per cent. `Numerics.legacy()` (now with `outer="pc3d"`) is unchanged and
  reproduces PC3D bit for bit; `Numerics(outer="pc3d")` keeps the other defaults without the Newton stage.
- Solves cost more time with the default: light I–V curves about 2–3× (PERC 2D 4.3 s, IBC 3D 15.6 s on a 2-core
  machine), single solves on fine 3D grids up to 40× (IBC 3D at 60 harmonics 115 s).
- The Newton stage is more robust: backtracking on the 2-norm, the unlimited Newton direction when
  the step limits turn it away from descent, up to 60 steps, and the scaling and preconditioner rebuilt at the present
  state (also before convergence is accepted). It now converges on MIS contacts near saturation (notebook 05's thick
  oxides), where it used to fall back to PC3D's result. `r.newton` gains `refreshes`.
- `outer_newton.discrete_residual` and `pc3d_pass` also accept results of `Numerics.legacy()` (PC3D's dense surface
  Jacobian is used there).
- SciPy ≥ 1.12 is required (GMRES's `rtol`, used by both Newton solvers).
- New example notebook `10_numerics.ipynb`: the default numerics of PyC3D and PyC3S against the legacy algorithms.
  Notebooks 01–05 rebuilt with the new defaults; `fast=True` dropped from the examples (the default numerics use the
  vectorised solvers).
- Manual revised for the new defaults: "Numerical options: defaults and legacy" (PyC3D and PyC3S), the Newton stage in
  "Numerical solution", the `newton` field of results, the convergence and speed sections, the FAQ, limits, validation
  (new section on the 2.0 numerics) and comparison pages; corrected quick-start values.

### PyC3D: converged answers by Newton's method (21 Oct 2026)
- New option `pyc3d.numerics.Numerics(outer="newton")` (module `pyc3d.outer_newton`): after PC3D's outer iteration,
  PC3D's discrete equations (surface flux balance and consistent bulk source terms) are solved by Newton–Krylov,
  preconditioned by PC3D's own surface Jacobian, to a residual of 10⁻¹¹ or less in 2–8 steps. At the default goals the
  golden cases move from 10⁻⁴–6·10⁻² to 10⁻¹³ (the validation devices 10⁻⁹) of the converged reference. Every physics option is
  included (`Physics.modern()`, skins, MIS contacts, defects, temperature and doping models).
- Results gain the field `newton` (`converged`, `steps`, `gmres`, `residual`; None with `outer="pc3d"`). If Newton does
  not converge, PC3D's result is kept with `pyc3d.numerics.OuterNewtonWarning`.
- Introduced as an option with the default `outer="pc3d"` (made the default the same day, see above).
- Finding: in the point-defect validation case at short circuit PC3D's iteration never reaches a solution of its own
  equations (a defect state frozen where Γ underflows to 0); Newton does (total recombination 3.5·10⁻⁴ apart).

### PyC3S: faster Newton on 3D grids (21 Oct 2026)
- The default Newton solver (`pyc3s.newton`) builds its Jacobian analytically (the stencil by hand, the pointwise
  derivatives by complex steps), solves each step by GMRES preconditioned by a nested-dissection block factorisation
  (inexact far from the solution, tight near it), keeps the factorisation for later solves on the same object, and
  starts light solves on large 3D grids from a solve at half the resolution. 2.9–15× faster than before; about as
  fast as the relaxation or faster (e.g. resolution 40: dark solve 10.5 → 3.0 s, relaxation 3.7 s;
  `surface_parameters` 39 → 13 s, relaxation 28 s; 9-voltage `j0_table` 140 → 17 s, relaxation 23 s).
- Results agree with the previous Newton within 4e-8 relative. With the default solver a result's last digits (about
  1e-8 relative) can depend on the solves before it on the same object; `Numerics.legacy()` is unchanged.
- `PC3S.newton_stats` (factorisations, GMRES iterations, Newton steps of the last solve). Example notebooks 05–09
  rebuilt.

## 2.0.0 — 20 October 2026 (PyC3D 2.0.0 and PyC3S 2.0.0)
PyC3D and PyC3S share the version number from 2.0 (PyC3S was 0.1.0). The headline change: the accepted numerical
accelerations are the defaults; `Numerics.legacy()` gives PC3D's and PC3S's own numerics bit for bit.

### New numerical defaults (19 Oct 2026)
- **Changed defaults.** `pyc3d.numerics.Numerics()` is now `vectorised=True, surface_solver="sparse"` (workers stay
  1); `pyc3s.numerics.Numerics()` is now `reuse_solves=True, solver="newton"`. Results move: PyC3D's by up to ~1e-7
  (where PC3D's unpivoted surface LU is inaccurate; currents, I–V and EQE within 1e-10), PyC3S's by PC3S's own
  iteration error at the default goal (up to a few per cent in single solves, 1.4 % in J01 of the plane-defect case).
- **New** `Numerics.legacy()` in both codes: PC3D's and PC3S's own numerics, bit for bit (the former defaults).
  `pyc3d.numerics.Numerics.legacy(workers=N)` may add workers. `Numerics.accelerated()` stays as an alias of the new
  defaults; PyC3D's `accelerated(workers=1)` no longer defaults to the CPU count.
- **New** PyC3S Newton fallback: a Newton solve that does not converge or fails is solved again by PC3S's relaxation,
  with `pyc3s.numerics.NewtonFallbackWarning` and an entry in `PC3S.newton_fallbacks`.
- The deprecated `pyc3d.coupling.SurfaceParameters.from_pc3s` and `j0_table_from_pc3s` use `Numerics.legacy()`, so
  they keep returning PyC3D 1.0.0's values.
- Tests: every golden, parity and reference test passes `Numerics.legacy()` explicitly; new tests
  `tests/test_numerics_nd.py`, `tests/pyc3s/test_pyc3s_numerics_nd.py`.
- To reproduce earlier results: `Simulation(dev, numerics=Numerics.legacy())`, `PC3S(dev, numerics=Numerics.legacy())`.

### Numerics (faster and more accurate solves)
- New options objects `pyc3d.numerics.Numerics` (`Simulation(dev, numerics=...)`) and `pyc3s.numerics.Numerics`
  (`PC3S(dev, numerics=...)`, `pyc3s.coupling.surface_parameters(..., numerics=...)`, `j0_table(..., numerics=...)`).
  The defaults are the present code exactly; every option is opt-in and was accepted because results with and
  without it are equivalent (bit for bit, or within a stated tolerance). Manual:
  user guide "Faster solves: numerical options" (PyC3D and PyC3S) and modelling page "Numerical options and their
  equivalence". `Numerics.accelerated()` switches on every accepted option.
- `tools/benchmark.py`: times the benchmark set (large PERC 2D and IBC 3D domains, light I–V, EQE; PyC3S at
  resolution 20–80 and `surface_parameters`); optional, run times are never a criterion.
- Accepted options (all bit-identical to the defaults): the vectorised 2D surface matrix and banded LU inside
  `fast=True`; `Numerics(surface_solver="banded")`: PC3D's surface Newton step on band storage, e.g. IBC 3D
  at 80 harmonics 2.8 GB → 0.12 GB and 100 harmonics now possible; `Numerics(workers=N)`: the independent solves
  of the I–V macros, Suns-Voc, the Accurate EQE, the network's unit-cell table and the new `Simulation.solve_many` in
  N processes; PyC3S `Numerics(reuse_solves=True)`: the Spectral macro reuses the Recombination macro's identical
  dark solve.
- Criteria: class C is judged against converged references (from a convergence study of the present code) with a
  distance on each output's own scale; a linear-solver change is judged by its residual.
- Also accepted: `Numerics(surface_solver="sparse")` (SciPy SuperLU; every surface system solved
  at least as accurately as PC3D's unpivoted elimination; IBC 3D at 80 harmonics 3.4× faster; replaces "banded" in
  `Numerics.accelerated()`, which is therefore no longer bit-identical — use "banded" for that); PyC3S
  `Numerics(stop="residual")`; PyC3S `Numerics(solver="newton")` (new module `pyc3s.newton`: PC3S's equations by
  Newton's method, to round-off in every contact mode; in `pyc3s.numerics.Numerics.accelerated()`).
- Tried and not adopted: PyC3D Broyden element Jacobian and an Anderson-accelerated
  outer iteration (`Numerics.outer`, only "pc3d").
- PyC3S internals for the Newton option, bit-identical for the defaults: `materials.exp_power` keeps complex and
  long-double input; `PC3S._recombination` keeps the dtype of its state.
- PyC3S `SolveResult.residuals`: the residuals of each solve's final state (largest one-sweep update and relative
  residual of ψ, φp, φn). Outputs otherwise unchanged.
- Fast path: under variable diffusivity (Klaassen) the Jacobian diagonal is now evaluated node by node, as on the PC3D
  path (it differed in the last bit).
- `tools/run_tests.py`: the runner is guarded by `if __name__ == "__main__":` (needed by worker processes started with
  "spawn").

### PyC3S add-on (`pyc3s`, first published as 0.1.0, now 2.0.0)
- **PyC3S** joins the package as an add-on: `src/pyc3s/`, installed with PyC3D. A faithful Python implementation of
  PC3S v1.0, organised as its own package (device and results, solver, doping, optics, macros, fields, materials,
  coating defaults, PC3S device files, workbook reader). Equal to PC3S in Excel to round-off on eleven cases (every
  texture, contact mode, diffusion shape, defect type); its golden outputs equal `pyc3d.pc3s` bit for bit. PyC3D does
  not need it: `pyc3d` imports nothing from `pyc3s`, and the reverse (tests in `tests/pyc3s/`).
- PyC3S reads and writes PC3S's own device files (they load in PC3S v1.0) and builds devices without Excel
  (`PC3SDevice.example()`, PC3S's default spectrum, named coating parameter sets with sources). Reporting helpers:
  `dark_jv` (J and J0 at any voltage), `densities`, `coordinates`; `SolveResult.history` and `converged` flags.
- Manual: a PyC3S section (`docs/pyc3s/`): user guide (including how to represent diffused emitters, heterojunctions
  and passivating contacts), modelling guide with every equation and numerical step as coded, generated parameter and
  function references (`tools/make_pyc3s_reference.py`), validation and limits.
- Examples reorganised: notebooks 01–05 (PyC3D) and new 06–09 (PyC3S: PC3S's example emitter, TOPCon front, SHJ
  front, TOPCon rear). Device files the notebooks and tests read moved to `examples/data/`; the notebooks write their
  files to `examples/output/` (git-ignored) instead of `examples/`.
- `tools/run_tests.py` runs `tests/` and `tests/pyc3s/`.
- **PC3S lives only in PyC3S.** `pyc3d.pc3s`, PyC3D 1.0.0's own copy of PC3S, is deprecated and will be removed in
  the next release: it is now a stub that loads nothing until used, and every name read from it issues a
  `DeprecationWarning` and returns the same object from `pyc3s.pc3s`. PyC3D itself no longer uses PC3S.
- New `pyc3s.coupling`: `surface_parameters(dev, label)` (PC3S's three macros as a `SurfaceParameters` with the
  fields of `pyc3d.coupling.SurfaceParameters`, which `apply_surface` and `apply_spectral` take as it is) and
  `j0_table(dev, voltages, j0_ref)` (J0(V) for the skin law), moved from `pyc3d.coupling`, where
  `SurfaceParameters.from_pc3s` and `j0_table_from_pc3s` remain as deprecated aliases; the results are equal to
  1.0.0's bit for bit (recorded reference, `tests/pyc3s/test_pyc3s_coupling.py`). `pyc3s` still imports nothing from
  `pyc3d`.
- The PC3S tests that were in PyC3D's suite (parity, coupling, defect BGN) run in
  `tests/pyc3s/` on `pyc3s`; PyC3D's own tests import nothing from `pyc3s`. A test checks that nothing in the
  sources, tests, tools, examples, manual or README uses the deprecated names.
- Manual: the PyC3D pages on PC3S now show the coupling from PyC3S (user guide "Surface parameters from PyC3S"; the
  physics page points to PyC3S's modelling guide); the PC3S parameter page moved to PyC3S's reference; new PyC3S page
  "Into a PyC3D cell". Notebook 05 computes its front J0(V) with `pyc3s.coupling.j0_table`.

### Fix
- PC3S bulk defects (`pyc3d.pc3s`): band-gap narrowing at defect nodes now follows PC3S v1.0. PC3S calls
  `CalculateBGN` twice, so a defect node gets the full defect BGN in a band whose doping is at or below the BGN onset
  (half of it above the onset); PyC3D added half once. J01 of devices with PC3S defects enabled changes (e.g. a grooved
  case with a point defect, 52.65 → 83.60 fA/cm²) and now agrees with PC3S in Excel to round-off. Devices without
  PC3S defects are unchanged, bit for bit. Found by the Excel comparison of PyC3S; regression test
  `tests/pyc3s/test_pyc3s_s3_defect_bgn.py`.

## 1.0.0 — release candidate (not yet tagged)
Extensions towards the physics of modern full-device simulators such as Quokka3. All are opt-in: with default settings
PyC3D reproduces PC3D v1.7, and all 3 213 reference values of 0.2, bit for bit.
- `pyc3d.physics.Physics`: the options travel with the device and are saved as `PyC3D.Physics.*` lines (PC3D ignores
  them). Presets `Physics.modern()` and `Physics.quokka3_free()`.
- Silicon models (`pyc3d.simodels`): radiative recombination (Trupke B_low, Altermatt B_rel), Niewelt 2022 Auger,
  Klaassen mobility with the exact variable-D quasi-neutral equations, Schenk band-gap narrowing, Couderc n_i.
- Skins (`pyc3d.skins`): J0 tables in Δn or in the local voltage, surface SRH; `coupling.j0_table_from_pc3s`.
- Contacts (`pyc3d.contacts`): MIS contacts (thermionic emission with tunnelling) and vertical resistance under
  contacts, in every solver's residual and Jacobian; the loss analysis counts their losses with the law's current.
- Surface layouts (`pyc3d.layout`): any number of rectangles and circles per surface, with a ranked layout check.
- User-defined generation (`pyc3d.generation`), with an exact cosine-series projection.
- Luminescence (`pyc3d.luminescence`): PL/EL spectra and images by reciprocity, photon bookkeeping, photon recycling.
- Full cells (`pyc3d.network`): grid network of fingers, busbars and pads over unit-cell tables, with edge
  recombination and illumination maps.
- Quokka3 bridge (`pyc3d.quokka3`): generic, 'front and rear contact unit cell' and 'IBC' syntaxes; results from
  .xlsx, .h5 (h5py or a vendored pure-Python reader) and logs.
- `Simulation(fast=True)`: vectorised 2D and 3D solvers, bit-identical; `Simulation(max_iterations=...)`.
- `Solution1D.converged`, as the 2D and 3D results have.
- Validation against the models' papers, independent 1D and full-cell solvers, closed forms and Quokka3 3.1.2
  (matched physics: Voc within 0.2 mV). The test suite is now published in `tests/`; tests that need the local
  development archive skip without it.
- Example notebooks 4 (IBC cell with layouts) and 5 (advanced TOPCon with most extensions); a manual section for
  every extension, a device-architectures guide and a Quokka3 guide.
- SciPy becomes a dependency (full-cell network). New extras: `quokka3` (h5py), `dev` (pytest), `docs`.
- Not included: the optional JAX backend with gradients (planned).

### Licence (between 0.2.0 and 1.0.0)
- Licence changed from CC BY-NC 4.0 to the PolyForm Noncommercial License 1.0.0, a noncommercial licence written for
  software (Creative Commons recommends against its licences for software). Use, change and redistribution remain free
  for any noncommercial purpose.
- `LICENSE` carries two Required Notice lines that must travel with every copy: the copyright, and the acknowledgement
  that PyC3D is an implementation of Paul A. Basore's PC3D and PC3S.

### Documentation (between 0.2.0 and 1.0.0)
- A full manual in `docs/` for Sphinx and Read the Docs: installation, user guide (devices, building and modifying them,
  file format, simulations, I–V types, EQE, loss analysis, defects and models, PC3S), modelling guide (the physics and
  numerics of PC3D and PC3S with sources), parameter and result reference, limits, validation, references, and an API
  reference generated from the docstrings. The example notebooks are the tutorials.
- Docstrings for every public class, function and dataclass field. No change to any computation.
- Example notebook 3: building a 2D TOPCon and a 3D IBC device from scratch.

## 0.2.0 — 3 October 2026
The rest of PC3D v1.7:
- Dark I–V, Pseudo I–V and Suns-Voc, with the two-diode circuit model PC3D fits after each I–V.
- Fast EQE.
- Free-energy loss analysis (FELA) on every converged solve (`result.fela`).
- Bulk defects (point, line, plane), including how they decide 2D vs 3D and the Auto resolution.
- Temperature and doping models (`with_temperature`, `with_doping`); optical filter (`with_optical_filter`).
- Writing PC3D device files (`save_pc3d_file`).
- Example notebooks: PERC and TOPCon cells in 2D.
- All checked against PC3D v1.7 run in Excel; agreement at round-off level.

## 0.1.0 — 3 October 2026
First release: PC3D v1.7 and PC3S v1.0.
- PC3D in 1D, 2D and 3D: Fourier bulk solver with conductive-boundary surfaces, specular and Lambertian optics,
  non-uniform and buried illumination, light I–V and Accurate EQE, PC3D device files.
- PC3S: drift-diffusion in textured surface regions (planar, grooves, pyramids, inverted pyramids) in five contact
  modes, doping and bandgap narrowing, ray optics with a three-layer anti-reflection coating, and the Recombination,
  Sheet Rho and Spectral macros.
- PC3S → PC3D coupling.
- All checked against the original workbooks run in Excel.

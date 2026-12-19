# Limits of the perovskite module

This page is the register of the limitations of `picaflor.pvk`. Each limitation has a number, LP1, LP2, …, that never
changes and is never reused; a limitation that a later version lifts keeps its entry, marked as lifted. The limitations
of the silicon engine are numbered L1, L2, … on {doc}`../limits`, those of the surface add-on LS1, LS2, … on
{doc}`../picaflor_s/limits`.

Each entry says, in this order, what happens, when it applies, why, how large the error is, what to do, and since which
version it is stated. Where the module meets a limitation in a calculation, its warning or error names the number: the
message ends with "See limitation LP9 on the Limits page of the perovskite part of the picaflor manual.", and the object
carries the number as its attribute `limit` (`getattr(warning_or_error, "limit", None)`). The register as data is
{data}`picaflor.pvk.limits.LIMITS`. A refusal of an input that is not valid is not a limitation and has no number.

Times quoted on this page were measured on one core of an Intel Xeon processor at 2.1 to 2.3 GHz under Linux. The
parameter sets named here (the TiO2, PCBM and triple-cation sets, sets A and B) are described on
{doc}`reference/parameter_sets`; the comparisons are on {doc}`validation`.

| No. | Limitation | Message that names it |
|---|---|---|
| {ref}`LP1 <limit-lp1>` | One dimension | |
| {ref}`LP2 <limit-lp2>` | Two mobile ionic species at most | |
| {ref}`LP3 <limit-lp3>` | Vacancy statistics | |
| {ref}`LP4 <limit-lp4>` | Boltzmann statistics for electrons and holes by default | |
| {ref}`LP5 <limit-lp5>` | One temperature | |
| {ref}`LP6 <limit-lp6>` | Bulk recombination | |
| {ref}`LP7 <limit-lp7>` | Heterointerfaces without transport barriers | |
| {ref}`LP8 <limit-lp8>` | Minority carriers of the transport layers as skins | |
| {ref}`LP9 <limit-lp9>` | Transport layers at their contacts' quasi-Fermi levels | `PVKFlatLayersWarning` |
| {ref}`LP10 <limit-lp10>` | Resistance of the transport layers to first order | |
| {ref}`LP11 <limit-lp11>` | External circuit: a series resistance or a load function | |
| {ref}`LP12 <limit-lp12>` | Generation in the perovskite only | |
| {ref}`LP13 <limit-lp13>` | Normal incidence and coherent layers | |
| {ref}`LP14 <limit-lp14>` | Optical constants of a few materials | |
| {ref}`LP15 <limit-lp15>` | Carriers without storage in fast transients (lifted as an option) | |
| {ref}`LP16 <limit-lp16>` | Small-signal impedance about a state at rest | |
| {ref}`LP17 <limit-lp17>` | Time-step and grid error | |
| {ref}`LP18 <limit-lp18>` | Open-circuit voltage of a sampled curve | |
| {ref}`LP19 <limit-lp19>` | Solves of the stack that do not converge | `PVKSolveError` of the stack solver |
| {ref}`LP20 <limit-lp20>` | Vacancy energy and comparisons with other codes | |
| {ref}`LP21 <limit-lp21>` | Quantities the module does not compute | |
| {ref}`LP22 <limit-lp22>` | Reduced model: thin boundary layers | `PVKValidityWarning` |
| {ref}`LP23 <limit-lp23>` | Reduced model: carriers far below the vacancy density | `PVKValidityWarning` |
| {ref}`LP24 <limit-lp24>` | Reduced model: carriers supplied by the transport layers | `PVKValidityWarning` |
| {ref}`LP25 <limit-lp25>` | Reduced model: ions that lag the voltage | `PVKSolveError` of the reduced model |
| {ref}`LP26 <limit-lp26>` | Reduced model: flat bands, undoped transport layers and barriers | |
| {ref}`LP27 <limit-lp27>` | Reduced model: no recombination in the transport layers | |
| {ref}`LP28 <limit-lp28>` | Tandem: one current density through both cells | |
| {ref}`LP29 <limit-lp29>` | Tandem: the silicon cell as its steady curve | |
| {ref}`LP30 <limit-lp30>` | Tandem: optics of the top cell on silicon | |
| {ref}`LP31 <limit-lp31>` | Tandem: the computed luminescent coupling | |
| {ref}`LP32 <limit-lp32>` | Optical tables are taken as given: absorption below the gap | `PVKSubgapAbsorptionWarning` |
| {ref}`LP33 <limit-lp33>` | The second ionic species: what does not take it (lifted) | |
| {ref}`LP34 <limit-lp34>` | Interface velocities set by the ions: what does not take them | |

## Scope

(limit-lp1)=
### LP1. One dimension

**What happens.** The cell is a planar stack solved along its depth only: electron transport layer, perovskite and hole
transport layer between two metals. Every quantity varies with depth and time only.

**When it applies.** Always. Grain boundaries, lateral ion motion, textured or rough interfaces, non-uniform
illumination, edges, scribe lines and the lateral conduction of the electrodes are not in the model.

**Why.** The equations ({doc}`modelling/equations`) are written for planar layers; there is no lateral coordinate.

**How large the error is.** Not measured; it depends on the device. For a uniform planar cell under uniform light the
one-dimensional description is exact within the model.

**What to do.** Use the module for the response of a uniform planar cell per unit area. Lateral effects of a module or a
full cell (the resistance of the electrodes, the cell's edges) are outside the module.

**Since.** Version 3.0.0.

(limit-lp2)=
### LP2. Two mobile ionic species at most

**What happens.** The perovskite holds one mobile ionic species, positively charged vacancies of mean density N₀, on an
immobile background of the opposite charge and the same density. A second mobile species can be added
(`PVKStackDevice.second_species`, a `MobileIon` of charge +1 or −1 with its own mean density, diffusivity and optional
ceiling, on its own immobile background; off by default). There is no third species, and the charge of a species is
one elementary charge. Reactions of the ions (among themselves or with the carriers), trapping of ions and ion
exchange with the transport layers are not in the model: each species keeps its number, and its flux is zero at both
interfaces of the perovskite. The reduced model has one species.

**When it applies.** Always.

**Why.** The model is the drift-diffusion model with mobile ionic species of the literature it follows
({ref}`Courtier et al. 2019 <ref-pvk-courtier2019>`, {ref}`Abdel et al. 2021 <ref-pvk-abdel2021>`); one species is
what the parameter sets of that literature hold.

**How large the error is.** In an illustrative set (the TiO2 set with interface recombination, a second species of the
same density) the second species moves the maximum power of a scan by up to 0.9 mW/cm² of 15 (at 1 V/s, with the
diffusivity of the first) and the open-circuit voltage at rest by 3 mV (charge +1) to 10 mV (charge −1); the sign of
its charge changes the curves much less than its density and diffusivity do.

**What to do.** Describe the dominant mobile species by its density N₀ and diffusivity D_I, and add a second one where
two are known to move ({doc}`user_guide/devices`).

**Since.** Version 3.0.0.

(limit-lp3)=
### LP3. Vacancy statistics

**What happens.** The vacancies follow Boltzmann statistics, a ∝ exp(−ψ/V_T) on the perovskite's nodes, or, with
`PVKStackDevice.vacancy_limit` = N_a, the statistics F₋₁ with a ceiling, a = N_a/(1 + exp((ψ − ψ_a)/V_T)). No other
statistics, no steric or size effects beyond the ceiling.

**When it applies.** The Boltzmann form applies whenever `vacancy_limit` is None (the default), and always in the reduced
model. It matters where a layer accumulates vacancies to a density comparable with the number of sites.

**Why.** The ceiling is the form of the comparison code ChargeTransport.jl
({ref}`Abdel et al. 2023 <ref-pvk-abdel2023>`); without it the accumulated density grows without bound with the drop.

**How large the error is.** Abdel, Courtier and Farrell report that the limit shifts dark J–V curves
({ref}`Abdel et al. 2023 <ref-pvk-abdel2023>`); the module's own effect was not measured separately.

**What to do.** Give `vacancy_limit` (cm⁻³) when the vacancy density of the accumulated layer approaches the site
density.

**Since.** Version 3.0.0.

(limit-lp4)=
### LP4. Boltzmann statistics for electrons and holes by default

**What happens.** By default the densities are n = N_c exp((ψ − φ_n − E_c)/V_T) and p = N_v exp((φ_p − ψ + E_v)/V_T) in
all three layers, which overestimates the density of a degenerate band.

**When it applies.** With `PVKStackDevice.statistics = "boltzmann"` (the default) and always in the reduced model. It
matters where a density approaches the effective density of states: in the TiO2 set near the open-circuit voltage,
n/N_c reaches 0.44 in the TiO2 and p/N_v 1.16 in the spiro-OMeTAD at 1.15 V.

**Why.** Boltzmann statistics keep the equations and their Jacobian simple and are the common choice of the comparison
codes; Fermi–Dirac statistics are an option ({doc}`modelling/statistics`).

**How large the error is.** On the TiO2 set, Fermi–Dirac statistics lower the stabilised open-circuit voltage by 2.03 mV
and the maximum power by 0.05 % against Boltzmann statistics (J_sc unchanged). On the PCBM set with both layers doped
four times (n/N_c up to 0.84) the change is +0.11 mV of V_oc and +0.014 % of P_max, the same as ChargeTransport.jl's.

**What to do.** Set `statistics="fermi-dirac"` (F₁/₂ exact to 1.4 × 10⁻¹⁴) or `"fermi-dirac-bednarczyk"` (the
approximation ChargeTransport.jl uses). A stabilised point then takes 8 to 12 ms instead of 7 ms with the compiled
assembly.

**Since.** Version 3.0.0.

(limit-lp5)=
### LP5. One temperature

**What happens.** The temperature sets the thermal voltage V_T = kT/q and, through it, the intrinsic density and the
Boltzmann factors. Band edges, densities of states, mobilities, lifetimes, the vacancy diffusivity and the optical
constants are inputs at that temperature; none depends on temperature in the module. The cell is isothermal.

**When it applies.** Always.

**Why.** No temperature model of the perovskite materials is in the module.

**How large the error is.** Not applicable: the results are those of the inputs given.

**What to do.** Give every parameter at the temperature of the calculation. Temperature coefficients follow from runs
with parameters for each temperature.

**Since.** Version 3.0.0.

## Physics of the layers and interfaces

(limit-lp6)=
### LP6. Bulk recombination

**What happens.** In the perovskite the recombination is radiative, β(np − n_i²), plus Shockley–Read–Hall
recombination through a mid-gap level with constant lifetimes, (np − n_i²)/(τ_n(p + n_i) + τ_p(n + n_i)). There is no
Auger recombination, no trap level away from mid-gap, no charge in traps and no field dependence. The SRH term is present
only when both lifetimes are finite. Interface recombination is the SRH law with the velocities v_n, v_p of each
interface ({doc}`modelling/equations`).

**When it applies.** Always.

**Why.** These are the recombination terms of the models the module follows (IonMonger and ChargeTransport.jl).

**How large the error is.** Not applicable: it is a modelling choice; the published parameter sets were written for
these terms.

**What to do.** Fold other mechanisms into effective lifetimes, a radiative coefficient or interface velocities.

**Since.** Version 3.0.0.

(limit-lp7)=
### LP7. Heterointerfaces without transport barriers

**What happens.** At each interface of the perovskite with a transport layer the node is shared and the quasi-Fermi
levels are continuous: the densities on the two sides differ only by the band offset and the densities of states.
Thermionic emission, tunnelling, interface dipoles, fixed interface charge and the charge of interface traps are not in
the model. Interface recombination is.

**When it applies.** Always.

**Why.** Continuity of the quasi-Fermi levels is the interface condition of the drift-diffusion models the module follows
({ref}`Abdel et al. 2021 <ref-pvk-abdel2021>`).

**How large the error is.** Not measured. It matters where a large band offset makes the flux over the interface, not
the transport in the layers, the limit.

**What to do.** Describe selectivity by the band offsets; a barrier-limited interface is outside the module.

**Since.** Version 3.0.0.

(limit-lp8)=
### LP8. Minority carriers of the transport layers as skins

**What happens.** In the transport layers only the majority carriers are transported (holes in the ETL and electrons in
the HTL carry no current in the solve). Their loss enters as a skin at each interface, J₀(np/n_i² − 1), with J₀ computed
from the state at every iteration: the minority carriers' drift-diffusion equation in the layer's potential, with their
recombination there and the metal as a perfect sink ({doc}`modelling/transport_layers`). Their charge is in Poisson's
equation at the other contact's quasi-Fermi level.

**When it applies.** Always, for a layer with `minority_mobility` given or a `j0`; without either the layer has no
minority loss.

**Why.** The minority carriers of a transport layer are few and their equation is linear in their excess, so a skin
carries their loss at the cost of one tridiagonal solve per layer.

**How large the error is.** Against ChargeTransport.jl, which solves both carriers in every layer, on twelve parameter
cases: within 0.01 mV of V_oc at rest and 0.11 mV in scans and within 0.06 % of P_max on eleven of them; the twelfth
differs by ChargeTransport.jl's evaluation of the interface ({ref}`LP20 <limit-lp20>`). Without the skins, the
open-circuit voltage of the TiO2 set is 2.5 mV high.

**What to do.** Give `minority_mobility` and `lifetime` or `radiative` of each layer, or its `j0`.

**Since.** Version 3.0.0.

(limit-lp9)=
### LP9. Transport layers at their contacts' quasi-Fermi levels

**What happens.** With `PVKStack(majority="flat")`, and by default when `majority_mobility` is not given for both
transport layers, the majority carriers of each layer are held at the quasi-Fermi level of its contact: the layers carry
current without a drop of their quasi-Fermi level. `PVKFlatLayersWarning` is given (limit LP9) when the option is chosen
by default, and when it is chosen for a layer whose indicator J_gen R₀/kT exceeds 10⁻³, with R₀ = d/(qμ|N|) the
resistance of the neutral layer (infinite for an undoped layer) and J_gen = q times the generation.

**When it applies.** `majority="flat"` or a missing `majority_mobility`. The indicator was 9.4 × 10⁻⁶ to 1.9 × 10⁻⁴ for
the doped, well-conducting layers of the parameter sets, 8.7 × 10⁻³ for the PCBM, 15 for undoped C60 and 506 for undoped
PTAA.

**Why.** Flat quasi-Fermi levels are exact for a layer that conducts well; for a poorly conducting or undoped layer the
drop of the majority quasi-Fermi level is part of the device.

**How large the error is.** On the layers above the indicator, against the full solve: 0.2 to 1.9 % of J_sc, 0.02 to
0.8 % of P_max and up to 0.5 points of fill factor. The limit 10⁻³ is a heuristic calibrated on twelve parameter cases.

**What to do.** Give `majority_mobility` of both layers (the default then solves the layers' majority carriers); the
full solve costs 15 to 40 % more per scan step and nothing at rest.

**Since.** Version 3.0.0.

(limit-lp10)=
### LP10. Resistance of the transport layers to first order

**What happens.** With flat layers ({ref}`LP9 <limit-lp9>`), `PVKStack.layer_resistance` gives R = ∫dx/(qμc) over each
layer with the majority density c of the state, and `terminal_voltage` corrects the voltage to first order,
V − J(R_E + R_H).

**When it applies.** `majority="flat"`. A state with the majority carriers solved is already at its terminal voltage.

**Why.** The correction is first order in the current and takes the majority density of the state as it is; it holds
while JR is small against the thermal voltage, and not where a layer is depleted at the interface.

**How large the error is.** On the triple-cation stack the drop of the majority quasi-Fermi level of the full solve equals
JR within 10⁻⁴. Where a layer is depleted the integral is dominated by the depleted region and is not a series
resistance: the spiro-OMeTAD of the TiO2 set at 0 V gives 5 × 10⁴ Ω cm², the undoped layers of the triple-cation set
10⁷ Ω cm². For neutral layers R/(d/(qμN)) is 0.947 (TiO2) and 0.984 (spiro-OMeTAD).

**What to do.** Solve the majority carriers (give `majority_mobility`).

**Since.** Version 3.0.0.

(limit-lp11)=
### LP11. External circuit: a series resistance or a load function

**What happens.** The voltage V is applied between the quasi-Fermi levels of the two metals. An external series
resistance can be given to the states at rest, scans and transients (`series_resistance=`), and a march takes any
circuit as a function (`transient(load=)`); there is no shunt and no model of a measurement circuit (its capacitance,
its settling) beyond these.

**When it applies.** Always.

**Why.** The module describes the cell, not its circuit.

**How large the error is.** Not applicable.

**What to do.** Give the series resistance to the solver (`series_resistance=`); applied to a finished scan it is right
only for slow scans. A shunt or another circuit is a `load` function of a transient.

**Since.** Version 3.0.0.

## Optics

(limit-lp12)=
### LP12. Generation in the perovskite only

**What happens.** The generation G(z) is defined on the perovskite. Light absorbed in the transport layers, the electrodes
and the glass is lost: it generates no carriers. There is no photon recycling.

**When it applies.** Always, with Beer–Lambert generation or transfer matrices.

**Why.** The transport layers' carriers are not solved as photogenerated carriers ({ref}`LP8 <limit-lp8>`), and the
comparison codes make the same choice.

**How large the error is.** In the illustrative stack of glass (1 mm), ITO (100 nm), TiO2, MAPbI3, spiro-OMeTAD and Au
(80 nm) under AM1.5 between 310 and 890 nm, the photon current of 32.55 mA/cm² is reflected (3.22), absorbed in the glass
(0.74), ITO (0.35), TiO2 (0.10), MAPbI3 (28.02), spiro-OMeTAD (0.00) and Au (0.12); only the 28.02 mA/cm² in the
perovskite generates carriers.

**What to do.** Nothing for layers whose absorption is parasitic. Generation in a transport layer is outside the module.

**Since.** Version 3.0.0.

(limit-lp13)=
### LP13. Normal incidence and coherent layers

**What happens.** The transfer-matrix generation treats the layers as coherent thin films, at normal incidence in
`tmm_generation`. One superstrate on the side of the light (a glass sheet) can be incoherent. `TransferMatrix(angle=)`
takes oblique incidence on the coherent layers (s, p or unpolarised light; not with the superstrate), and
`tandem_optics(texture="pyramids")` the two incidences of upright pyramids ({ref}`LP30 <limit-lp30>`). Scattering,
other textures and incoherent layers other than the superstrate are not in the model.

**When it applies.** `tmm_generation` and `TransferMatrix`.

**Why.** The method is that of Pettersson, Roman and Inganäs for planar coherent stacks
({ref}`Pettersson et al. 1999 <ref-pvk-pettersson1999>`), with the superstrate by intensities.

**How large the error is.** Within the model the method equals the `tmm` package to 1.3 × 10⁻¹⁵ in reflectance and
3.1 × 10⁻¹⁵ in the absorption profiles. Against measurement it was not compared.

**What to do.** For a textured or scattering front use a measured or computed generation profile as
`PVKStackDevice.generation` (a function of depth).

**Since.** Version 3.0.0.

(limit-lp14)=
### LP14. Optical constants of a few materials

**What happens.** {mod}`picaflor.pvk.materials` holds measured optical constants for six materials: MAPbI3, TiO2, ITO, Au,
soda-lime glass and spiro-OMeTAD. A wavelength outside a table's range raises `ValueError`. C60, PCBM, PTAA and other
layers have no table.

**When it applies.** Transfer-matrix generation with `material(name)`.

**Why.** Each table is a published measurement with its source ({doc}`reference/optical_constants`); none with a cited
source was available for the other layers when the module was written.

**How large the error is.** Not applicable inside the tables. The spiro-OMeTAD table below 240 nm is not physical (an
artefact of its source's fit); the solar spectrum used starts above it.

**What to do.** Give a layer's index as a number, a function of the wavelength or a table (wavelengths, n, k) to
`OpticalLayer`, from a published measurement, and cite it.

**Since.** Version 3.0.0.

## Numerics and time

(limit-lp15)=
### LP15. Carriers without storage in fast transients

**What happens.** By default (`PVKStack(carrier_storage=False)`) electrons and holes are quasi-static: only the vacancies
carry a time derivative. The charging of the geometric and chemical capacitance, nanoseconds to microseconds, is not
resolved; a jump of the light at open circuit moves the voltage at once to the open-circuit voltage of the frozen ions.
At open circuit the slope dJ/dV of a time step changes sign for step lengths between about 10 and 100 ns, so no voltage
meets J = 0 there: `photovoltage` takes no step shorter than 1 µs without storage.

**When it applies.** Transients and protocols with times below about 1 µs, and the high-frequency part of the
impedance, with `carrier_storage=False`.

**Why.** Without storage the slope of a step at open circuit is −G_diode + (ε/b)(de/dV)/h, with de/dV > 0 the change of
the perovskite's potential difference e with V and h the step length: the displacement term changes sign of the sum when
h is short ({doc}`modelling/time`).

**How large the error is.** A voltage step from 0 to 0.9 V in 1 ns on the TiO2 set, against ChargeTransport.jl (which
stores the carriers): without storage the current differs by up to 1.39 times max(|J|, qG) (wrong at the start); with
storage by at most 5.05 × 10⁻³ (7.9 × 10⁻⁴ below 1 µs). The photovoltage with storage from 1 ns agrees, after 10⁻⁴ s,
with the photovoltage without storage within 0.019 mV. At 1 MHz the capacitance of the triple-cation set at 0.9 V is
3.98 × 10⁻⁸ F/cm² with storage and 3.47 × 10⁻⁸ F/cm² without (the chemical capacitance of the carriers). Scans at 1 V/s
change by 1.6 × 10⁻⁴ of max(qG, |J|).

**What to do.** Set `carrier_storage=True` for times below a microsecond and for impedance at high frequency. A step costs
the same; a march takes 3 to 4.5 times more steps (photovoltage from 1 ns to 10⁴ s 3.4 to 7.8 s, against 2.1 to 2.3 s
from 1 µs without storage). The storage is an option; the default stays off.

**Since.** Version 3.0.0 (the option `carrier_storage` in the same version).

(limit-lp16)=
### LP16. Small-signal impedance about a state at rest

**What happens.** `protocols.impedance` linearises the stack about a steady state with the ions at rest. Large signals,
impedance about a state of a scan and the external circuit are not covered.

**When it applies.** `impedance`.

**Why.** The admittance is the solution of the linear system about one steady state ({doc}`modelling/impedance`).

**How large the error is.** Against the limits of the steady states, on the TiO2 and triple-cation sets: at low frequency
Y equals −dJ/dV of the states at rest within 2.2 × 10⁻⁵ and 6.9 × 10⁻⁵ (relative); at high frequency Re Y equals −dJ/dV
of the frozen states within 3.0 × 10⁻⁴ and 3.2 × 10⁻⁴; against a small sinusoid marched in time within 4.8 × 10⁻⁴ and
1.7 × 10⁻³. The low-frequency limit holds at any frequency however low, and at f = 0: on the TiO2 set at 0.9 V the
difference from −dJ/dV at rest is 2.1 × 10⁻⁵ at 10⁻⁷, 10⁻⁹, 10⁻¹¹ and 10⁻¹⁴ Hz and at 0, with one ionic species and with
two (the number of each species is kept exactly, {doc}`modelling/impedance`). The carriers' part of the admittance is a
difference quotient and repeats to about 10⁻⁶ of |Y| between two assemblies of the same system.

**What to do.** For a large signal use `transient` with the voltage as a function of time.

**Since.** Version 3.0.0.

(limit-lp17)=
### LP17. Time-step and grid error

**What happens.** Results carry the error of the time steps and of the grid. The adaptive march keeps the estimated local
error of each step below `rtol` (default 3 × 10⁻⁵) relative to the vacancy densities and to q times the generation for
the current. Fixed steps carry an error that is largest where the ions turn, near the top of a scan.

**When it applies.** Every scan and transient (`method`, `rtol`, `steps`) and every state (`nodes`, `layer_nodes`).

**Why.** Second-order backward differences in time; finite volumes in space.

**How large the error is.** Adaptive scans against a reference of 12800 steps per branch: within 2.7 × 10⁻⁴ of
max(J_sc, |J|) on the TiO2, PCBM and triple-cation sets (the largest on the TiO2 set). 100 equal second-order steps per
branch: up to 1.1 × 10⁻² of J_sc at the turn of the TiO2 set. 400 implicit Euler steps: up to 0.3 % of J_sc near V_oc on
the TiO2 set. Grid (300 nodes in the perovskite and 120 in each transport layer by default; second order): twice the
default grid moves P_max by 0.0014 % on the triple-cation set and by 0.015 % on the TiO2 set (J_sc 0.013 %, V_oc
0.003 mV); half of it moves P_max by 0.006 % on the triple-cation set and by 0.061 % on the TiO2 set.

**What to do.** Keep the adaptive method; halve `rtol` or double `nodes` to check a result that matters.

**Since.** Version 3.0.0.

(limit-lp18)=
### LP18. Open-circuit voltage of a sampled curve

**What happens.** `iv_figures` reads V_oc from sampled points: the curve J = a − b exp(V/c) through three points around
the sign change of J (a straight line where that form does not exist), and P_max from a parabola through three points.

**When it applies.** `iv_figures` and `PVKSweep.figures`. The stack solver's `figures` and `scan_figures` find V_oc and
the maximum power point by root finding and maximisation on the solver itself, and do not carry this error.

**Why.** A sampled curve has no values between its points; the diode form is exact for a single diode without series
resistance.

**How large the error is.** On the stabilised curves of set A and the TiO2 set: below 0.01 mV at 20 mV spacing and
0.07 mV at 50 mV. Straight lines between the points read V_oc about 1 mV low at 20 mV spacing and 2.4 to 4 mV low at
50 mV.

**What to do.** Use `PVKStack.figures` or `scan_figures`, or a finer spacing.

**Since.** Version 3.0.0.

(limit-lp19)=
### LP19. Solves of the stack that do not converge

**What happens.** A solve of the stack solver that does not converge ends with `PVKSolveError` (limit LP19), with a
sentence that says which solve: Poisson's equation, a state at rest or frozen with the layers' majority carriers solved,
a time step after six halvings, a step of a transient at any step length, a re-step of a scan, or a march that needs
more than `max_steps` steps.

**When it applies.** Not met on any case of the validation: the twelve parameter cases compared with
ChargeTransport.jl, the vacancy-density sweep, the scans from 10⁻³ to 10⁴ V/s and the protocols, including transients
whose voltage or light jumps at a time not listed in `jumps` (the march finds the jump; {doc}`modelling/time`).

**Why.** Each Newton iteration starts from the previous state (or an extrapolation of it) with limited steps (2 V_T in
ψ, 2 in ln a, 3 in ln n, ln p); a time step that does not converge is halved, at most six times (a sixty-fourth of the
step).

**How large the error is.** No result is returned.

**What to do.** Start nearer the state sought (a state at rest at a nearby voltage as `start`), take smaller steps
(`steps`, `rtol`), raise `max_steps` for long marches, or check the inputs (units, signs of the doping, band edges).

**Since.** Version 3.0.0.

(limit-lp20)=
### LP20. Vacancy energy and comparisons with other codes

**What happens.** The module fixes the vacancies by their number: at rest the level ψ_a is the unknown that makes the
mean vacancy density N₀. Codes that take a vacancy energy E_a as input reach the same state only when E_a is the one that
gives N₀. Two further differences appear in comparisons: ChargeTransport.jl evaluates the band edges and densities of
states of an interior interface from the first cell listed next to it, and comparison runs often use implicit Euler
steps, whose time error differs from the module's.

**When it applies.** Comparisons with other drift-diffusion codes.

**Why.** The number of vacancies is conserved; the energy is a derived quantity.

**How large the error is.** ChargeTransport.jl's E_a found by its authors' search for the mean density differs from the
module's level by 0.1 to 0.4 meV (TiO2 set −4.43799 against −4.43795 eV). On the TiO2 set with interface recombination
its interface evaluation puts V_oc 0.10 mV and up to 0.93 mV away from the module's; with the module's velocities scaled
to the same rate, +0.006 mV at rest and +0.03 mV in scans remain. 400 implicit Euler steps per branch carry up to 0.3 %
of J_sc near V_oc ({ref}`LP17 <limit-lp17>`).

**What to do.** Compare at equal vacancy number and with the same time scheme, or with converged time steps on both
sides.

**Since.** Version 3.0.0.

(limit-lp21)=
### LP21. Quantities the module does not compute

**What happens.** The module has no functions for Suns–V_oc, photoluminescence or electroluminescence, temperature
coefficients or a full cell. The quantum efficiency is `PVKStack.eqe` (planar optics).

**When it applies.** Always.

**Why.** They were not part of the module's first version.

**How large the error is.** Not applicable.

**What to do.** The light intensity is the `illumination` factor of the states and protocols; a Suns–V_oc curve is
the open-circuit voltage of the states at rest over that factor.

**Since.** Version 3.0.0.

## The reduced model

The limitations below are those of `PVKSimulation`, the surface polarisation model ({doc}`modelling/reduced_model`).
The stack solver, the default, does not have them.

(limit-lp22)=
### LP22. Reduced model: thin boundary layers

**What happens.** The reduced model takes the ionic boundary layers of the perovskite as thin against its thickness.
`PVKValidityWarning` (limit LP22) is given once when the Debye length of the perovskite or of a transport layer over its
thickness, λ, exceeds 0.05.

**When it applies.** `PVKSimulation` with a low vacancy density or a thin layer: λ = 0.004 at N₀ = 1.6 × 10¹⁹ cm⁻³,
0.06 at 7 × 10¹⁶ cm⁻³ and 0.15 at 10¹⁶ cm⁻³ for ε_r = 24 and 400 nm.

**Why.** The boundary layers are described by closed forms of the limit λ → 0; the error grows linearly with λ.

**How large the error is.** At λ = 0.15 the band edges at equilibrium are 30 meV off (the stack solver: 0.04 meV). In
the published form, where the layers have no width, J_sc of set A is 2.4 % low; the default resolved layers remove that
error.

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

(limit-lp23)=
### LP23. Reduced model: carriers far below the vacancy density

**What happens.** The reduced model leaves the charge of the electrons and holes out of the potential of the bulk.
`PVKValidityWarning` (limit LP23) is given once when the largest carrier density in the middle half of the perovskite
exceeds 0.05 of the vacancy density.

**When it applies.** High injection against a low vacancy density.

**Why.** The surface polarisation model assumes carrier densities far below N₀ ({ref}`Clarke et al. 2023b <ref-pvk-clarke2023>`).

**How large the error is.** Not measured separately in the module; Clarke et al. show the model failing for a parameter
set where holes fill the bulk.

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

(limit-lp24)=
### LP24. Reduced model: carriers supplied by the transport layers

**What happens.** The reduced model's boundary layers hold the ionic charge and the doping only; the carriers that a
transport layer supplies at its interface are not in them. `PVKValidityWarning` (limit LP24) is given once when that
density exceeds 3 × 10⁻³ of the vacancy density.

**When it applies.** Above about 0.2 % of N₀ at an interface: in set B (vacancy density 10¹⁸ cm⁻³, flat conduction bands
at the ETL) above 0.75 V.

**Why.** Their charge changes the division of the potential between the layers.

**How large the error is.** Set B in the dark: the current is 10 % low at 0.8 V, a factor of 1.7 at 0.9 V and of 15 at
1.1 V (about 10 % at a ratio of 0.006, a factor of 2 at 0.04).

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

(limit-lp25)=
### LP25. Reduced model: ions that lag the voltage

**What happens.** When the ions lag the voltage by more than about 0.3 V the bulk field opposes collection, the carriers
pile up at the wrong interfaces and screen the field; the reduced model, which leaves their charge out of the potential,
loses far too much current. Beyond about 0.4 V of opposing voltage the carrier solve has no solution: `PVKSolveError`
(limit LP25).

**When it applies.** Fast scans and frozen states far from the pre-bias, in particular at lower vacancy densities, where
the ions lag further in a given scan.

**Why.** The charging time of the ionic layers grows as the vacancy density falls (∝ 1/√N₀); the vacancy density does not
enter the condition itself.

**How large the error is.** TiO2 set, ions frozen at 0 V, at 0.6 V: 3.2 mA/cm² against 12.9 mA/cm² of
ChargeTransport.jl. In scans of the TiO2 set at a vacancy density of 3 × 10¹⁷ cm⁻³, P_max 44 % low. The stack solver
holds the frozen curves of the TiO2 set within 0.45 % of ChargeTransport.jl's up to 1.0 V for vacancy densities of
10¹⁷ to 1.6 × 10¹⁹ cm⁻³.

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

(limit-lp26)=
### LP26. Reduced model: flat bands, undoped transport layers and barriers

**What happens.** The reduced model's layer relations hold the ionic charge and the doping of a depleted or accumulated
transport layer. Where a transport layer has flat bands at rest, is undoped, or meets its metal through a barrier, the
carriers set the division of the potential and the model's open-circuit voltage is wrong.

**When it applies.** The PCBM and triple-cation sets, and any stack with an undoped layer or a Schottky contact. The
reduced model has no undoped layer and no barrier; such a stack can only be approximated by selective contacts.

**Why.** The closed-form layer relations hold no carrier charge.

**How large the error is.** Stabilised V_oc against ChargeTransport.jl: +193 mV on the PCBM set, +84 mV on the PCBM set
with interface recombination, +37.6 mV on the triple-cation set. The stack solver: within 0.01 mV.

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

(limit-lp27)=
### LP27. Reduced model: no recombination in the transport layers

**What happens.** The reduced model has no recombination of the minority carriers that leave the perovskite into the
transport layers (no skins, {ref}`LP8 <limit-lp8>`).

**When it applies.** Near open circuit, where the minority densities at the interfaces are high.

**Why.** The model carries one majority carrier per transport layer.

**How large the error is.** TiO2 set: the stabilised V_oc is 0.06, 0.46, 2.0 and 4.8 mV high at 0.01, 0.1, 1 and 10
suns; at 1.2 V ChargeTransport.jl loses 1.1 mA/cm² of 18.5 mA/cm² outside the perovskite.

**What to do.** Use `PVKStack`.

**Since.** Version 3.0.0.

## The tandem on silicon

(limit-lp28)=
### LP28. Tandem: one current density through both cells

**What happens.** The tandem of `picaflor.pvk.tandem` joins a one-dimensional top cell to the terminal curve of the
silicon cell: every part of the top cell feeds the silicon cell at the same current density. Current that spreads
sideways in the layers between the cells, and a top cell whose state varies over the silicon cell's unit cell, are not
in the model. The interconnect is a resistor and an optional diode; no recombination junction is resolved.

**When it applies.** Every tandem of the module.

**Why.** The top cell is one-dimensional ({ref}`LP1 <limit-lp1>`), and the silicon cell enters through its terminal
current and voltage.

**How large the error is.** Not quantified. It grows with the lateral structure of the silicon cell's front (local
contacts, shading) and with the sheet resistance of the layers that join the cells.

**What to do.** Put the lateral resistance of the joining layers into the interconnect's resistance as an estimate.

**Since.** Version 3.0.0.

(limit-lp29)=
### LP29. Tandem: the silicon cell as its steady curve

**What happens.** In time the silicon cell follows its steady current–voltage curve. Its stored charge is an option
(`BottomCurve.from_device(stored_charge=True)`): the charge of the wafer's excess carriers at each steady solve, taken
to follow the bottom voltage at once; the charge of the skins and the carriers' transit time are not in it. In reverse
bias beyond the table the curve is the straight continuation of its first two points, plus a shunt or a breakdown
voltage with Miller's exponent if they are given; the module computes neither from the device. With
`BottomCurve.from_device(reverse=)` the table itself starts below 0 V and holds the cell's own reverse branch from the
silicon engine, without breakdown ({ref}`L79 <limit-l79>`). With light that changes in time the curves
are solved at given levels and interpolated linearly in between.

**When it applies.** Scans and transients of a tandem; a bottom cell that limits the current.

**Why.** The silicon engine's transient solver is not coupled to the stack's march.

**How large the error is.** PERC example under a top cell, scans from 0 to 1.9 V: the wafer's charging current moves
the tandem's current by 1.2 × 10⁻⁷, 1.1 × 10⁻⁴ and 1.0 × 10⁻³ of the generated current at 10⁻⁴, 0.1 and 1 V/s. The
interpolated curve at 0.6 suns between levels of 0.5 and 1 sun differs from the solved one by 10⁻⁵ of the generated
current.

**What to do.** Switch the stored charge on for scans faster than about 1 V/s; give a shunt or a breakdown voltage
when the bottom cell limits the current; put a level at every light of interest.

**Since.** Version 3.0.0.

(limit-lp30)=
### LP30. Tandem: optics of the top cell on silicon

**What happens.** `tandem_optics` takes the silicon as a semi-infinite exit medium for the light that enters it, and
the silicon cell is solved with its own optics for that light: it traces what its rear sends back to the front, with
two front internal reflectances (specular and diffuse) per surface region. By default these are the device file's,
those of the silicon cell's own front, not of the top stack. `TandemOptics.front_internal` computes them from the
stack, as two numbers averaged over the spectrum: the silicon's optics take no reflectance that depends on the
wavelength or on the angle beyond specular and Lambertian light, and light that the stack lets back out is lost (it
is not followed into the top cell, where the perovskite would absorb part of it; above the perovskite's gap almost
no light returns from a silicon wafer). Not with a glass sheet in front. On upright pyramids the layers are taken as
conformal and far thinner than a pyramid, and the light between the facets as rays at normal incidence on the cell.
`texture="pyramids"` follows the main path only (two incidences on (111) facets, each with unpolarised light).
`texture=PyramidTexture(...)` follows every path with the polarisation carried along it: on regular (111) pyramids the
two paths in closed form (8/9 of the rays with two incidences, 1/9 with three); for another facet angle and for a
random texture the paths of a ray tracer on a model texture (apex positions and heights drawn at random; its numbers
are inputs). Not in either: diffraction and interference between facets (pyramids of the size of the wavelength),
light at oblique incidence on the cell, layers that are not conformal, and the light trapping that the texture gives
the silicon, which stays with the silicon's own optics. On planar stacks a rough or
textured interface can be described by a mean over thicknesses (`thickness_average`, an incoherent mean of planar
stacks) or by a graded effective medium between the last layer and the silicon (`graded`: Bruggeman's mixing, valid
for features small against the wavelength in the media; the absorption of a sublayer is divided between its two media
by volume, without local-field factors; the medium that fills the texture absorbs over its share of the height, so a
thin absorbing last layer should not be the filling medium of a deep texture: give `material`). These two are not
ray tracers. Nothing here was compared with a ray tracer of another group or with a measurement. Wavelength bins
outside an optical table are left out, with a warning where the silicon absorbs there.

**When it applies.** `tandem_optics`, `BottomCurve.from_device(front_internal=)`.

**Why.** The top cell's optics are coherent thin-film optics ({ref}`LP13 <limit-lp13>`); the silicon's optics belong
to the silicon engine.

**How large the error is.** Within the model the oblique matrices equal the `tmm` package to 1.4 × 10⁻¹⁵ in
reflectance and transmittance and 3 × 10⁻¹⁴ in the layers' absorption; the reflectance from the silicon side equals it
to 1.9 × 10⁻¹⁵. The two averaged reflectances give the silicon's photogeneration within 0.012 % of the spectral
reflectances applied bin by bin (PERC example under the stack of the user guide, illustrative). In that example the
stack's values (specular 0.21, diffuse 0.84, against 0.50 and 0.92 in the file) lower the silicon's short-circuit
current from 13.40 to 13.12 mA/cm². For the pyramids, the ray tracer finds the closed form's two paths (weights within
2 × 10⁻⁴ of 8/9 and 1/9 with 300 × 300 rays; angles 54.74°, 15.79°, 86.32°), the reflection of the field equals the
vector law of a perfect conductor to 7 × 10⁻¹⁵, and the power balance closes to 3 × 10⁻¹⁴. In the same example on
regular pyramids the third incidence and the polarisation change the reflected current by +0.04 mA/cm² against
`texture="pyramids"` (1.95 mA/cm²), the perovskite's by −0.02 and the silicon's by +0.005 mA/cm²; with the mean of the
two polarisations at each incidence the changes are −0.06, +0.03 and +0.03 mA/cm². The random model texture reflects
1.70 mA/cm² (two draws of 200 pyramids differ by 0.06 mA/cm²). Against a ray tracer of another group or a measurement
the pyramid models were not compared.

**What to do.** For conformal layers on pyramids use `texture=PyramidTexture(...)`; for one's own texture of upright
pyramids give their positions and heights (`positions`). For another texture give the top cell a generation profile
and the silicon cell a transmission table from an optical simulation (`PVKStackDevice.generation`,
`BottomCurve.from_device(transmission=)`).

**Since.** Version 3.0.0.

(limit-lp31)=
### LP31. Tandem: the computed luminescent coupling

**What happens.** `TandemOptics.coupling_profile` gives the share of the perovskite's radiative recombination at each
depth that enters the silicon, by reciprocity from the coherent transfer matrices of the stack. The emission starts at
the stack's band gap E_c − E_v: absorption that an optical table gives below the gap is left out of the emission (it
would otherwise dominate it through the Boltzmann factor), and the emission tail below the gap with it. All light that
enters the silicon is taken as absorbed there, and its collection is an input (`collection`, default 1, an ideal
silicon cell). The light that the perovskite reabsorbs is not recycled into the top cell's balance. On pyramids each
facet is planar: light that leaves a facet's front is counted as lost, although part of it would enter a neighbouring
facet. The silicon's texture does not scatter the emitted light back into the stack. With a glass sheet, the glass is
incoherent and its outer face reflects by Fresnel's law.

**When it applies.** `TandemOptics.coupling_profile` and `PVKTandem(coupling=profile)`.

**Why.** The radiative recombination is computed per depth in the perovskite; where its photons go depends on the
optics of the whole stack, which the transfer matrices give for planar coherent layers.

**How large the error is.** Within the model the shares agree with the closed forms of an index-matched absorbing
slab (5 × 10⁻⁶) and of a weakly absorbing slab on a denser half-space (the far field within 8 × 10⁻⁷; nearer than
about 3 µm the near field adds a share falling as the inverse square of the distance), and converge to 10⁻¹⁰ in the
number of angles and 2 × 10⁻⁴ in the wavelength step. In the example of the user guide (illustrative) 6.2 % of the
radiative recombination enters the silicon and 1.9 % leaves the front; because the stack recombines mostly through
defects there, the coupling current at the maximum power point is 7 × 10⁻⁵ mA/cm². The collection, the photon
recycling and the facets were not compared with a ray tracer or a measurement.

**What to do.** Give the silicon's collection of the emitted light, if it is known, as `collection`. For a textured
cell, take the result as a lower bound of the light that reaches the silicon.

**Since.** Version 3.0.0.

## Optical tables

(limit-lp32)=
### LP32. Optical tables are taken as given: absorption below the gap

**What happens.** The optical constants of every layer are inputs, and the module uses a table as it is given. If the
perovskite's table has an extinction coefficient below the stack's band gap E_c − E_v, the transfer matrices absorb
that light in the perovskite: it generates carriers there like any other light, and it does not reach the layers
behind the perovskite or, in a tandem, the silicon. Whether such absorption is real (a defect or Urbach tail of the
measured film) or a floor of the ellipsometry fit is not judged by the module. When more than 1 % of the perovskite's
generation comes from photons more than 0.1 eV below the gap, `PVKStack` gives `PVKSubgapAbsorptionWarning`, which
names the share, the current and the wavelength beyond which it was counted; `picaflor.pvk.subgap_absorption` returns the
same numbers for any generation made by `tmm_generation` or `tandem_optics`, and the stack keeps them as
`PVKStack.subgap`. The two numbers (0.1 eV and 1 %) decide only when the message appears
(`picaflor.pvk.optics.SUBGAP_MARGIN`, `SUBGAP_FRACTION`); they are not parameters of the model.

**When it applies.** A generation made by `tmm_generation` or `tandem_optics` from an optical table whose absorption
extends below the gap of the stack it is used with. The warning also appears when the electrical gap given to the
stack is more than 0.1 eV above the absorption edge of the table, which is an inconsistency of the inputs of the same
kind. A generation that is a function of one's own carries no spectrum and is not checked.

**Why.** Optical constants belong to the material and the film that was measured; the module has no way to tell a real
absorption from an artefact of a fit, and changing a table would change the inputs without saying so.

**How large the error is.** If the absorption is not real, the top cell's photocurrent is too high and the light behind
it too low by the current the warning names. In the tandem example of the user guide (illustrative: MAPbI3_Phillips,
400 nm, on a stack with a gap of 1.70 eV) 10.6 % of the perovskite's generation (2.31 of 21.81 mA/cm²) comes from
photons beyond 775 nm; without the table's absorption beyond 800 nm the silicon cell under it gains 1.05 mA/cm² of
short-circuit current (13.12 to 14.17 mA/cm²).

**What to do.** Decide whether the absorption is real for the film in question. If it is not, give the layer optical
constants without it (a table of one's own, or a function that sets the extinction coefficient to zero below the gap).
If the electrical gap is the input that is off, correct it.

**Since.** Version 3.0.0.

## The second ionic species

(limit-lp33)=
### LP33. The second ionic species: what does not take it

**What happens.** Lifted. When the second mobile ionic species (`PVKStackDevice.second_species`) was added, the
small-signal impedance, the tandem and the compiled assembly did not take it and raised an error that named this
limitation. They take it now: the compiled assembly has the second species (and is the default with it, as with one
species), `picaflor.pvk.protocols.impedance` carries its mass and its charge flux, and `PVKTandem` drives a top stack with
two species as it does one. `PVKStack.frozen` and `frozen_iv` take the state whose ions are held, not the vacancies
alone. The reduced model has one species ({ref}`LP2 <limit-lp2>`).

**When it applies.** No longer.

**Why.** The second species was first built into the solver's own paths (states at rest, frozen states, scans,
transients) and into the numpy assembly; the compiled assembly, the impedance's linearisation and the tandem followed.

**How large the error is.** None in what ran; the species could not be used in an impedance spectrum or in a tandem,
and a scan took two to four times the time of one species.

**What to do.** Nothing.

**Since.** Version 3.0.0; lifted in the same version.

(limit-lp34)=
### LP34. Interface velocities set by the ions: what does not take them

**What happens.** An interface law can set its recombination velocities from the density of a mobile ionic species at
the interface (`InterfaceRecombination(..., ion_coupling=IonCoupling(...))`, {doc}`modelling/equations`). The stack's
states at rest, frozen states, scans and transients, its compiled and numpy assemblies, and the tandem take it. The
small-signal impedance (`picaflor.pvk.protocols.impedance`) and the reduced model (`PVKSimulation`) do not, and raise an
error that names this limitation. A stack with flat transport layers and Boltzmann statistics (majority="flat") does
not take it either, because its states at rest and frozen states are found by the Gummel iteration, not by the coupled
solver. The coupling acts on the recombination velocities only: an energy step at the interface set by the ions is not
modelled.

**When it applies.** An interface law with `ion_coupling`, in one of the calculations above.

**Why.** The coupling is carried by the coupled Newton solver, with the dependence of the velocities on the ions in its
Jacobian. The impedance's small-signal system and the reduced model are built without that term.

**How large the error is.** None in what runs; the calculations above are refused.

**What to do.** For an impedance spectrum of a coupled cell, take the response to a small sinusoidal voltage with
`transient`. Give the transport layers `majority_mobility` (majority="solved").

**Since.** Version 3.0.0.

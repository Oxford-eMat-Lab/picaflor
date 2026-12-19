# Limits of the model

picaflor reproduces PC3D and PC3S, so it has their scope, and its extensions add limits of their own. This page is the
register of the model's limitations. Each limitation has a number, L1, L2, …, that never changes and is never reused; a
limitation that a later version lifts keeps its entry, marked as lifted, and an entry found not to be a limitation of the
model keeps its number, marked as withdrawn. The limitations of the surface add-on are
numbered LS1, LS2, … on {doc}`picaflor_s/limits`, those of the perovskite module LP1, LP2, … on {doc}`perovskite/limits`.

Each entry says, in this order, what happens, when it applies, why, how large the error is, what to do, and since which
version it is stated. Where the engine meets a limitation in a calculation, its warning or error names the number: the
message ends with "See limitation L9 on the Limits page of the picaflor manual.", and the object carries the number as its
attribute `limit` (`getattr(warning_or_error, "limit", None)`). The register as data is {data}`picaflor.robust.LIMITS`. A
refusal of an input that is not valid is not a limitation and has no number.

| No. | Limitation | Message that names it |
|---|---|---|
| {ref}`L1 <limit-l1>` | Crystalline silicon wafer cells near room temperature | |
| {ref}`L2 <limit-l2>` | Quasi-neutral bulk | |
| {ref}`L3 <limit-l3>` | Uniformly doped bulk | |
| {ref}`L4 <limit-l4>` | Boltzmann statistics in the cell | |
| {ref}`L5 <limit-l5>` | Uniform bulk recombination in steady state | |
| {ref}`L6 <limit-l6>` | Lifetime table constant outside its rows | |
| {ref}`L7 <limit-l7>` | Bulk defects lumped on the nodes | |
| {ref}`L8 <limit-l8>` | Strong bulk defects | `BulkDefectError` |
| {ref}`L9 <limit-l9>` | Clip of Γ ≤ 0 next to strong bulk defects | `StrongDefectWarning`, `OuterNewtonWarning` |
| {ref}`L10 <limit-l10>` | High injection against the doping | |
| {ref}`L11 <limit-l11>` | Open-circuit solves without a usable state | `OpenCircuitError` |
| {ref}`L12 <limit-l12>` | Quasi-steady-state points without a steady state | `QSSLifetimeError` |
| {ref}`L13 <limit-l13>` | Very short lifetime tables in quasi-steady-state and dark solves (lifted in 3.0.0) | |
| {ref}`L14 <limit-l14>` | Long open-circuit solves of wafers without surface recombination | |
| {ref}`L15 <limit-l15>` | Results on different platforms | |
| {ref}`L16 <limit-l16>` | Surface recombination laws | |
| {ref}`L17 <limit-l17>` | Contact laws at the contacts only | |
| {ref}`L18 <limit-l18>` | One-dimensional open circuit behind a very high barrier | |
| {ref}`L19 <limit-l19>` | Minority path of a Schottky contact on narrow contacts | |
| {ref}`L20 <limit-l20>` | Lumped tunnel-layer stacks | |
| {ref}`L21 <limit-l21>` | Resistive metal in the unit cell | |
| {ref}`L22 <limit-l22>` | Surface layers without thickness | |
| {ref}`L23 <limit-l23>` | Two-terminal tandem with a lumped top cell | |
| {ref}`L24 <limit-l24>` | Rectangular unit cell with mirror symmetry | |
| {ref}`L25 <limit-l25>` | Layouts of rectangles and circles | |
| {ref}`L26 <limit-l26>` | Features narrower than the node spacing | |
| {ref}`L27 <limit-l27>` | Ringing at sharp features | |
| {ref}`L28 <limit-l28>` | Lifetime table short against the depth step | `ResolutionWarning` |
| {ref}`L29 <limit-l29>` | Optics of thin sheets | |
| {ref}`L30 <limit-l30>` | Parasitic absorption in the inputs | |
| {ref}`L31 <limit-l31>` | Lambertian absorption formulas | |
| {ref}`L32 <limit-l32>` | Luminescence by reciprocity | |
| {ref}`L33 <limit-l33>` | PC3D's optical cut-off at 880 to 905 nm | |
| {ref}`L34 <limit-l34>` | Loss analysis with the extensions | |
| {ref}`L35 <limit-l35>` | Newton stage from a state far from the solution | `OuterNewtonWarning` |
| {ref}`L36 <limit-l36>` | Clip of Γ ≤ 0 away from bulk defects | `OuterNewtonWarning` |
| {ref}`L37 <limit-l37>` | Open circuit behind a strongly limiting contact | `OuterNewtonWarning` |
| {ref}`L38 <limit-l38>` | Full-cell network | |
| {ref}`L39 <limit-l39>` | Options the 2D edge cell refuses | the refusal of `EdgeDevice.from_pc3d` |
| {ref}`L40 <limit-l40>` | Options the 3D edge strip refuses | the refusal of `EdgeDevice3D.from_pc3d` |
| {ref}`L41 <limit-l41>` | Small rear points in the 3D edge strip | the `RuntimeError` of the strip's solve |
| {ref}`L42 <limit-l42>` | Interpolation and mesh of the 3D edge table | |
| {ref}`L43 <limit-l43>` | Mirror-reference error of the edge zone (withdrawn) | |
| {ref}`L44 <limit-l44>` | Wall inputs | |
| {ref}`L45 <limit-l45>` | Infinite edge at one mesh level | |
| {ref}`L46 <limit-l46>` | One edge table for every side | |
| {ref}`L47 <limit-l47>` | Split between the unit-cell table and the geometry | the series-resistance warning of `fullcell.build` |
| {ref}`L48 <limit-l48>` | Lattice resolution and one unit-cell table | |
| {ref}`L49 <limit-l49>` | No cut object | |
| {ref}`L50 <limit-l50>` | Feature losses as differences of runs | |
| {ref}`L51 <limit-l51>` | Coverage of the full-cell checks | |
| {ref}`L52 <limit-l52>` | Current loss analysis with the spectrum only | |
| {ref}`L53 <limit-l53>` | Closure of the optical balance | |
| {ref}`L54 <limit-l54>` | Lambertian reference on layout devices | |
| {ref}`L55 <limit-l55>` | Temperature coefficients on layout devices (lifted in 3.0.0) | |
| {ref}`L56 <limit-l56>` | Quantum efficiency needs a wavelength | `EQEUnavailableError` |
| {ref}`L57 <limit-l57>` | Accurate quantum efficiency and the front J01 | |
| {ref}`L58 <limit-l58>` | Series resistance up to the maximum-power current | |
| {ref}`L59 <limit-l59>` | No HDF5 output and no probes | |
| {ref}`L60 <limit-l60>` | Steady state and small-signal transients in 1D | |
| {ref}`L61 <limit-l61>` | Non-positive hole lifetime | |
| {ref}`L62 <limit-l62>` | Solves PC3D refuses | |
| {ref}`L63 <limit-l63>` | Temperature ranges of the silicon models | `ModelRangeWarning` |
| {ref}`L64 <limit-l64>` | Fixed J0 tables with an intrinsic density that follows the temperature | |
| {ref}`L65 <limit-l65>` | Rigid shift of the absorption edge | |
| {ref}`L66 <limit-l66>` | Free-carrier cross-sections and their temperature law | |
| {ref}`L67 <limit-l67>` | Surface regions of free-carrier absorption | |
| {ref}`L68 <limit-l68>` | One excess density for the bulk's free-carrier absorption | |
| {ref}`L69 <limit-l69>` | Free-carrier absorption in the spectrum table | |
| {ref}`L70 <limit-l70>` | Mobility models against temperature | |
| {ref}`L71 <limit-l71>` | Incomplete ionisation held at equilibrium | |
| {ref}`L72 <limit-l72>` | Free-carrier absorption with a given generation profile | `UserWarning` of `fca_model` |
| {ref}`L73 <limit-l73>` | Temperature options in the edge cells | |
| {ref}`L74 <limit-l74>` | A full cell at another temperature | |
| {ref}`L75 <limit-l75>` | Defect library | |
| {ref}`L76 <limit-l76>` | Photon recycling | |
| {ref}`L77 <limit-l77>` | Reverse bias with options that keep the old surface unknown (lifted in 3.0.0) | |
| {ref}`L78 <limit-l78>` | No thermal generation below equilibrium with the newer bulk models (lifted in 3.0.0) | |
| {ref}`L79 <limit-l79>` | No breakdown, tunnelling or avalanche | |
| {ref}`L80 <limit-l80>` | Reverse bias outside the Newton stage of the Fourier solvers (lifted in 3.0.0) | |
| {ref}`L81 <limit-l81>` | Incident power of a spectrum table (lifted in 3.0.0) | |
| {ref}`L82 <limit-l82>` | Device files keep 60 rows of the spectrum table (lifted in 3.0.0) | |

## Scope

(limit-l1)=
### L1. Crystalline silicon wafer cells near room temperature

**What happens.** The models and their defaults (mobility, absorption table, Auger coefficient, intrinsic density) are
those of crystalline silicon near room temperature. Another absorber gives results without any warning.

**When it applies.** Every device that is not a silicon wafer cell, and silicon far from room temperature.

**Why.** PC3D's material tables and default parameters are fits for silicon; the opt-in temperature and doping models
edit those parameters, they do not replace the material.

**How large the error is.** Not quantified: it depends on how far the material is from silicon.

**What to do.** Enter the absorber's α, D, τ and n_i, and check that the assumptions of L2 to L5 hold for it. For silicon away
from room temperature, use the temperature-dependent models within their ranges ({ref}`L63 <limit-l63>`).

**Since.** 0.1.0 (PC3D's scope).

## Bulk

(limit-l2)=
### L2. Quasi-neutral bulk

**What happens.** The bulk is solved as quasi-neutral. A space-charge region inside the simulated domain is not
described; a junction or an inversion layer that reaches far into the wafer, or carries lateral current inside its
space-charge region, is not modelled.

**When it applies.** Every device. It matters for deep junctions and for inversion layers that conduct laterally (a
junction edge, for example).

**Why.** PC3D's bulk equations are those of a quasi-neutral region: the potential follows ∇²Ψ = Q_Ψ with the excess
densities of both carriers equal, Γ, and every space-charge region is part of the conductive boundaries at z = 0 and z = H
({doc}`modelling/bulk`, {doc}`modelling/concept`).

**How large the error is.** Not quantified by picaflor; for thin surface layers the concept is that of Basore's papers
({doc}`references`).

**What to do.** Describe the surface region with picaflor-s (which solves Poisson's equation there) and pass its J01, J02, Gsh
and ρsh to picaflor ({doc}`user_guide/pc3s`).

**Since.** 0.1.0 (PC3D's model).

(limit-l3)=
### L3. Uniformly doped bulk

**What happens.** The bulk doping is one number: no doping gradients, bulk diffusions or wafers with a resistivity
profile. Klaassen's mobility and Schenk's band-gap narrowing ({doc}`modelling/silicon_models`) make D and n_i,eff
depend on the local carrier density, but, the doping being uniform, band-gap narrowing creates no built-in field.

**When it applies.** Every device.

**Why.** The Fourier solution of the bulk ({doc}`modelling/fourier`) needs constant coefficients for its exact depth
functions; a doping profile would need another bulk solver, which is not planned.

**How large the error is.** Not quantified.

**What to do.** Put the doped layers in the surface parameters (picaflor-s for a diffused or deposited layer).

**Since.** 0.1.0 (PC3D's model).

(limit-l4)=
### L4. Boltzmann statistics in the cell

**What happens.** By default the cell solver uses Boltzmann statistics and complete ionisation. The options
`statistics = "fermi_dirac"` and `ionisation` act in the quasi-neutral bulk only ({doc}`modelling/temperature_models`); the
surfaces, where the degenerate regions are, stay described by their J0 tables and laws, and the ionisation is held at
its equilibrium value ({ref}`L71 <limit-l71>`).

**When it applies.** Every device; it matters only for a degenerate bulk, which a wafer cell does not have, and for the
heavily doped surface regions, which the J0 tables lump.

**Why.** PC3D's equations are written with Boltzmann statistics (V_loc = V_t ln(pn/n_i²)); the Fermi–Dirac option enters
them as a term of the band-gap narrowing.

**How large the error is.** Negligible at wafer dopings: the Fermi–Dirac option moves V_oc by +0.0003 mV (PERC 2D) and
−0.0039 mV (IBC 3D).

**What to do.** picaflor-s has both for surface regions (LS9 on {doc}`picaflor_s/limits`); pass its J0 to the cell.

**Since.** 0.1.0 (PC3D's model); the bulk options since 3.0.0.

(limit-l5)=
### L5. Uniform bulk recombination in steady state

**What happens.** Bulk recombination is the same everywhere in the wafer: no defect-density depth profiles, no lifetime
images, and SRH in steady state without trapping (n − n₀ = p − p₀). PC3D's model is mid-gap SRH plus single-coefficient
Auger; the opt-in models add Niewelt's Auger, radiative recombination, SRH levels with their energies, the boron–oxygen
defect and measured τ(Δn) tables ({ref}`srh-levels`).

**When it applies.** Every device.

**Why.** The bulk recombination enters the bulk source term as a function of the local Γ only.

**How large the error is.** Not quantified.

**What to do.** Localised recombination can be described by point, line and plane defects (L7), or by a lifetime
table that holds an effective τ(Δn).

**Since.** 0.1.0 (PC3D's model); the opt-in models since 1.0.0 and 2.1.0.

(limit-l6)=
### L6. Lifetime table constant outside its rows

**What happens.** A lifetime table τ(Δn) is used as it is between its rows (ln τ linear in ln Δn) and is constant below
its first and above its last row: it is not extrapolated.

**When it applies.** A device with `Physics.bulk_tau_table` at an injection outside the table's range, for example at
low injection in the dark or at a high generation of a quasi-steady-state lifetime.

**Why.** A measured curve says nothing outside its range; holding the end values is the rule that adds no assumption.

**How large the error is.** The difference between the true lifetime and the end value of the table; it depends on the
table.

**What to do.** Give rows that cover the injection range of the calculation.

**Since.** 2.1.0.

(limit-l7)=
### L7. Bulk defects lumped on the nodes

**What happens.** A point, line or plane defect is a lumped diode placed on the nodes nearest to its position; its rate
is spread over the volume share of those nodes ({doc}`modelling/defects`). A defect on a mirror plane is shared with its
image.

**When it applies.** Every device with an enabled bulk defect.

**Why.** PC3D's grid has no node at an arbitrary position, and a sink of zero size cannot be resolved by a Fourier series.

**How large the error is.** It depends on the resolution: the defect's node volume changes with the number of harmonics.
Not quantified in general.

**What to do.** Check the result at two resolutions (L26).

**Since.** 0.1.0 (PC3D's model).

(limit-l8)=
### L8. Strong bulk defects

**What happens.** A strong point, line or plane defect pins the carrier density where it sits ({doc}`modelling/defects`).
A state that is not open circuit (the whole generation flowing out of the contacts) is not accepted as Voc, and a state
that is not finite ends the solve of that point. When no usable open-circuit voltage is found, or a dark curve has fewer
than five points, the I–V ends with `BulkDefectError`, whose sentence names the kind of defect and its saturation
current.

**When it applies.** Measured with the default numerics on the PERC 2D example (180 µm, p-type, 10¹⁶ cm⁻³) with its own
defect positions (a line along y at mid-width and mid-depth, a plane normal to x at mid-width through the whole depth),
10 increments per I–V:

| defect | ideality 1 | ideality 2 (the example file's) |
|---|---|---|
| line, 10⁻⁸ A/cm | light and dark I–V return (the dark curve has 7 of 10 points: the highest voltages miss PC3D's stop test, {ref}`L35 <limit-l35>`) | light and dark return |
| plane, 2.2 × 10⁻¹¹ A/cm² | light and dark return | light and dark return |
| plane, 3.6 × 10⁻¹⁰ A/cm² | light returns, dark ends with the sentence | light and dark return |
| plane, 6 × 10⁻⁹ and 10⁻⁷ A/cm² | light and dark end with the sentence | light and dark return (10⁻⁷: 9 of 10 dark points) |

With `Physics.modern()` the line defect of 10⁻⁸ A/cm behaves the same: light and dark I–V return with ideality 1 and
2 (the dark curve with ideality 1 in 49 s, with the warnings of L9 and L35 at some points).

A coarse 3D cell (IBC 3D at resolution 10) with a point defect of 10⁻⁹ A and ideality 1 in its middle returns an
open-circuit voltage (0.6283 V) but no maximum power point (`pmax` is None), and its dark I–V ends with the sentence.

**Why.** A strong defect is a nearly perfect sink: the solution no longer depends on its saturation current, and PC3D's
own iteration can stop at a state that meets its convergence test but is not the operating point asked for. Γ at the
defect node is then a small remainder of the bulk Fourier series (6 × 10⁻⁷ of its terms for a line defect of
10⁻⁸ A/cm), which the Newton stage handles by keeping the defect states as unknowns ({ref}`newton-stage`). Next to point
and plane defects the series can give Γ ≤ 0 ({ref}`L9 <limit-l9>`).

**How large the error is.** A result that returns is converged: the light I–V with the line defect of 10⁻⁸ A/cm agrees
with PC3D's own iteration at goal 10⁻⁹ within 3 × 10⁻⁹ at every point, and its Voc is where converged contact-mode solves
give |J| ≤ 10⁻⁶ Jsc. Where the sentence ends the calculation there is no result. That Jsc falls as a plane sink in the
middle of the wafer grows (it collects part of the generated current; by 3.65 % up to 2.2 × 10⁻¹¹ A/cm² with ideality 1)
is the physics of the model, not an error.

**What to do.** Use a smaller saturation current, or switch the defect off.

**Since.** 3.0.0.

(limit-l9)=
### L9. Clip of Γ ≤ 0 next to strong bulk defects

**What happens.** Next to a strong point or plane defect, a dark solve at low forward bias can end with the Newton stage
not converged: the point keeps the state of PC3D's own iteration, and an `OuterNewtonWarning` is given whose message
ends with the sentence on this limitation and whose `limit` attribute (and the record key `"limit"`) is `"L9"`. A dark
I–V keeps such points. The restarts repeat the failing Newton stage at each of them, so the curve takes longer: with the
defect unknowns of the Newton stage ({ref}`newton-stage`) a failing stage takes more steps before it stops, and the dark
I–V of the measured devices (6 increments) takes 1.7 to 3.4 times longer than without them (a plane defect on the top
surface 36.9 s instead of 10.9 s, a 3D point defect 86.9 s instead of 40.5 s). When the options contain a point or plane
defect at or above the thresholds below, `Simulation` gives one `StrongDefectWarning` (limit L9) when it is built, before
any solve.

The same clip can appear next to a strong line defect at a forward bias above Voc: the light I–V of a PERC 2D cell with a
line defect of 10⁻⁸ A/cm (ideality 1) keeps one point at 0.6626 V with this warning (Γ ≤ 0 at 80 nodes), and its
open-circuit solve started from 0.6 V fails with Γ ≤ 0 at 71 nodes, so its Voc comes from the contact-mode points
({ref}`L11 <limit-l11>`).

**When it applies.** Measured with single dark solves at 0.1 to 0.5 V (the default numerics without restarts) on the
PERC 2D cell of the engine's checks (p-type, 10¹⁶ cm⁻³, 180 µm, ideality 2; with a point defect it is solved in 3D) and
on a 3D PERC cell with rear point contacts and a point defect in its middle. The saturation current from which at least one point fails:

| defect | resolution | fails from | does not fail at |
|---|---|---|---|
| point | 20 harmonics | 5 × 10⁻¹¹ A | 2 × 10⁻¹¹ A |
| point | 10 and 40 | 10⁻¹⁰ A | 10⁻¹¹ A |
| plane normal to x | 20 | 5 × 10⁻¹⁰ A/cm² | 2 × 10⁻¹⁰ A/cm² |
| plane normal to x | 40 | 2 × 10⁻¹⁰ A/cm² | 10⁻¹⁰ A/cm² |
| plane normal to x | 80 | 5 × 10⁻¹⁰ A/cm² | 2 × 10⁻¹⁰ A/cm² |
| plane parallel to the front | 20 and 40 | 10⁻⁹ A/cm² | 5 × 10⁻¹⁰ A/cm² |
| plane parallel to the front | 80 | 5 × 10⁻¹⁰ A/cm² | 2 × 10⁻¹⁰ A/cm² |
| line | 20 | no dark failure up to 10⁻⁸ A/cm | |

With ideality 1 the point defect does not fail up to 10⁻¹⁰ A, and the planes fail from 10⁻¹⁰ A/cm² (normal to x) and
5 × 10⁻¹⁰ A/cm² (parallel to the front). The thresholds follow the equilibrium minority-carrier density: on a
10¹⁵ cm⁻³ wafer they are ten times higher (point 5 × 10⁻¹⁰ A, plane normal to x 5 × 10⁻⁹ A/cm²); on a 10¹⁷ cm⁻³ wafer the point
fails from 10⁻¹² A (not at 5 × 10⁻¹³ A) and the plane normal to x at 2 × 10⁻¹¹ A/cm² and from 2 × 10⁻¹⁰ A/cm²
(not at 5 × 10⁻¹¹ or 10⁻¹⁰ A/cm²).

`StrongDefectWarning` is therefore given for a point defect with Io ≥ 10⁻¹¹ A and a plane defect with
Io ≥ 10⁻¹⁰ A/cm², each scaled by q·D·n₀ of the minority carriers of the bulk against that of the measured wafer
(q·D·n₀ with D = 28.74 cm²/s and n₀ = 7327 cm⁻³). These values lie at or below every measured failure, so the warning
can also appear for a defect whose points all converge. The engine's default strengths (point 10⁻⁹ A, plane
10⁻⁷ A/cm²) are above them. Light solves were not affected in the measured cases, apart from the point above Voc
described above.

The edge cells ({mod}`picaflor.edge`, {mod}`picaflor.edge3d`) do not have this limitation: they solve the defects on a
finite-volume mesh without a Fourier series, so there is no clip. Every strength from 10⁻¹⁶ A, 10⁻¹⁵ A/cm and
10⁻¹³ A/cm² up to the engine's defaults (point 10⁻⁹ A, line 10⁻⁸ A/cm, plane 10⁻⁷ A/cm²), in steps of a factor of 10,
converged in the 2D cell (the line along y, the planes) and in the 3D strip (all three kinds), with the wall and with the
mirror, at 0.55 V in the dark and at 0 V under one sun, in 4 to 12 Newton steps; the weakest and the strongest also at
0, 0.05, 0.1 and 0.2 V in the dark. An edge table can therefore exist for a device
whose unit-cell dark I–V carries this warning, or ends with `BulkDefectError` ({ref}`L8 <limit-l8>`).

**Why.** A strong defect pulls Γ at its node close to zero while the bias sets Γ ≫ 0 a few nodes away. The bulk solution
is a truncated Fourier series ({doc}`modelling/fourier`); a series of 20 to 80 harmonics cannot follow so steep a dip and
undershoots next to it, so at low bias, where Γ itself is small, it gives Γ ≤ 0 at a few nodes next to the defect
(3 to 6 nodes for the point defect). PC3D halves Γ at such nodes at each iteration and can still meet its stop test;
the Newton stage takes Γ = 0 there, and its equations are not smooth at that kink, so it cannot converge
({ref}`L36 <limit-l36>` is the same clip away from defects). The strength at which the dip becomes too steep is set by the
defect current against the diffusion current that the bulk can supply, q·D·n₀ times a length of the order of the node
spacing, which is why the thresholds follow n₀ and move by a factor of up to 2.5 with the resolution.

**How large the error is.** A point that keeps PC3D's result was compared with PC3D's own iteration taken to a
convergence goal of 10⁻⁹ (up to 3000 iterations, `Numerics.legacy()`), at the engine's default strengths:

| device | dark points | relative difference from the converged iteration |
|---|---|---|
| point defect (10⁻⁹ A) in the PERC 2D cell (solved in 3D) | 0.2 to 0.4 V | 9.5 × 10⁻⁵ to 3.2 × 10⁻⁴ |
| point defect (10⁻⁹ A) in a 3D PERC cell with rear point contacts | 0.2 to 0.4 V | 3.7 × 10⁻⁶ to 1.2 × 10⁻⁴ |
| plane parallel to the front (10⁻⁷ A/cm²) | 0.1 to 0.4 V | 1.4 × 10⁻⁴ to 1.6 × 10⁻² |
| plane normal to x (10⁻⁷ A/cm²) | 0.1 to 0.4 V | not known: PC3D's iteration does not converge either in 3000 iterations; the kept points differ from its last state by 3.6 to 29 % |

The mesh error of these points is larger than the error of the solve: at resolution 40, where the same points also fail,
the dark current next to the point defects changes by 0.35 to 8 %, and next to the plane parallel to the front by 2.4 to
67 %. A dark current next to a strong plane defect is therefore known only to tens of percent; next to a point defect to a
few percent. These are dark currents of 6 × 10⁻⁹ to 2 × 10⁻⁵ A/cm² at 0.1 to 0.4 V.

**What to do.** Prefer light solves: in the measured cases they converge. Read the dark points that carry this warning
with the error above, and treat a fit of a dark curve to them (ideality, J0) as uncertain to the same degree. A finer
resolution does not remove the failure. Where the physics allows, a defect below the threshold avoids it; where the
point defect must stay strong, `Numerics.legacy()` with a convergence goal of 10⁻⁹ gives PC3D's converged iteration at
about 1100 iterations per point (40 to 210 s per point in the measured cases).

**Since.** 3.0.0.

## Convergence and injection

(limit-l10)=
### L10. High injection against the doping

**What happens.** Solves where Γ greatly exceeds the doping everywhere converge with difficulty: low-bias points of an I–V
may fail while high-bias points converge. Unconverged points are left out of the I–V tables, as PC3D leaves them out.
Reverse bias is solved with the default numerics ({doc}`modelling/reverse_bias`); breakdown is outside the scope
({ref}`L79 <limit-l79>`).

**When it applies.** Lightly doped wafers under strong illumination or high forward bias. PC3D documents a minimum wafer
doping for one-sun convergence; close to it the failures begin.

**Why.** PC3D's outer iteration linearises around the equilibrium carrier densities; far above the doping its steps no
longer contract.

**How large the error is.** A point that does not converge is left out (or, with the default numerics, recovered or kept
with a warning, L35); there is no silent error.

**What to do.** Raise the doping or lower the injection; with `Numerics.legacy()` try another `convergence`; with the
default numerics another resolution ({doc}`user_guide/simulations`).

**Since.** 0.1.0 (PC3D's model).

(limit-l11)=
### L11. Open-circuit solves without a usable state

**What happens.** An open-circuit solve that finds no usable state ends with `OpenCircuitError` ({mod}`picaflor.robust`), a
sentence that names what failed, instead of a numerical error. Before it gives up, the solve is repeated from an estimate
that uses the lifetime table, from lower starts and by raising the generation in steps; a restarted state is accepted only
when it is converged and its current is below 2 % of the generated current.

**When it applies.** Open-circuit solves (Voc mode, the start of a light I–V, pseudo I–V, Suns-Voc, quasi-steady-state
lifetimes) whose recombination is far from what the starting estimate expects. A wafer with no recombination at all has
no steady state under illumination at open circuit and always ends in this way.

**Why.** The open-circuit voltage is an unknown of the solve; PC3D's flat-band estimate can be far off, and an iteration
started far off may stop at a state that is not open circuit (the whole generation flowing out of the contacts).

**How large the error is.** No result is returned, so there is no error to measure.

**What to do.** Check the lifetime table, the surface and contact recombination and the generation, or solve in contact
mode. The restarts act only with the default numerics; `Numerics.legacy()` has none.

**Since.** 3.0.0.

(limit-l12)=
### L12. Quasi-steady-state points without a steady state

**What happens.** A quasi-steady-state lifetime (`analysis.qss_lifetime`) ends with `QSSLifetimeError`, whose sentence
names the generation, when no steady state is found at one of its generations, from the usual start, from lower starts
or from a ramp of the generation.

**When it applies.** A generation at which the solver does not converge. On the PERC, TOPCon and IBC examples every
generation up to 10²¹ cm⁻³ s⁻¹ returns.

**Why.** Each point is an open-circuit solve (L11); at very high injection L10 applies too.

**How large the error is.** No result is returned for that generation.

**What to do.** Leave the generation out of the list, or check the recombination inputs.

**Since.** 3.0.0.

(limit-l13)=
### L13. Very short lifetime tables in quasi-steady-state and dark solves

*Lifted in 3.0.0: a lifetime table now sets the solver's reference diffusion length and its starting estimate.*

**What happens (before).** A quasi-steady-state point of a bare wafer with a very short constant lifetime table (5 ns
added to the model recombination) at 10¹⁶ cm⁻³ s⁻¹ ended with `QSSLifetimeError` after about nine minutes, and dark solves
of such wafers ended in a singular matrix or diverged.

**When it applied.** Lifetime tables far shorter than the device lifetime.

**Why.** PC3D's bulk solution takes its reference diffusion length from the device lifetime, which knows nothing of the
table, so the passes of its iteration diverged.

**How large the error is (now).** The 5 ns wafer returns τ_eff/τ = 0.9999985 at 10¹⁶, 10¹⁸ and 10²⁰ cm⁻³ s⁻¹ in 0.2 s per
point, and its dark solves converge. The reference changes results with a table at the level of the mesh error (at most
1.7 × 10⁻⁵ of Jsc at a point of the I–V, 100 to 3000 times below the difference between resolutions 20 and 40).

**What to do.** Nothing. The mesh still has to resolve the diffusion length of the table (L28).

**Since.** Stated and lifted within 3.0.0.

(limit-l14)=
### L14. Long open-circuit solves of wafers without surface recombination

**What happens.** A wafer with J01 = J02 = Gsh = 0 and the model recombination only (no lifetime table) took 214 s per
light I–V on one core; a restart adds about 70 s. A coarse 3D cell with a point defect took 171 s for its light I–V.

**When it applies.** Ideally passivated wafers whose lifetime is set by the model recombination alone, and coarse 3D cells
with strong defects.

**Why.** The open-circuit iteration needs many passes when nothing at the surfaces anchors the carrier density; it is
not a failure.

**How large the error is.** None: the results are converged. Only the time.

**What to do.** Nothing, or add the surface recombination the device really has.

**Since.** 3.0.0.

(limit-l15)=
### L15. Results on different platforms

**What happens.** Results on another operating system or with other library builds agree to round-off, not bit for bit.

**When it applies.** Comparing results of two machines, for example with the stored references, which come from Linux on
x86-64.

**Why.** Floating-point sums and library kernels round differently. A converged solution amplifies this little; a state
that is not converged (PC3D's iteration stopped at its goal, a point kept with a warning) can amplify it much more.

**How large the error is.** On Windows with Python 3.12, NumPy 2.5.4 and SciPy 1.18.1 the headline results (Voc, Jsc, FF,
Pmax) of every stored case agreed to at most 1.5 × 10⁻⁸ relative, the 297 stored values of a PERC 2D case to 3.4 × 10⁻⁸,
the loss analysis to 7.2 × 10⁻⁵; residual histories of Newton solves differ by a few per cent ({doc}`validation`).

**What to do.** Compare across machines with a tolerance, never with equality.

**Since.** 3.0.0.

## Conductive boundaries

(limit-l16)=
### L16. Surface recombination laws

**What happens.** J01 can depend on Δn or on the local voltage through one table per face, applied to the selected
nodes of that face; J02 and Gsh stay constant. The surface SRH law is mid-gap with one level. A fixed charge Q_f over it
is one value per face, with the space-charge region in quasi-equilibrium, Boltzmann statistics and no interface-trap
charge; it does not act on a diffused skin's J01.

**When it applies.** Every device; in PC3D's model J01, J02 and Gsh are constants.

**Why.** The surfaces are conductive boundaries described by lumped laws ({doc}`modelling/skins`).

**How large the error is.** Not quantified.

**What to do.** Model a charged emitter through picaflor-s or a J0 table; combine the J01 of different regions of one face with
one relative table.

**Since.** 0.1.0 (constant laws); J0 tables and surface SRH since 1.0.0; fixed charge since 2.1.0.

(limit-l17)=
### L17. Contact laws at the contacts only

**What happens.** MIS, Schottky (MS) and TLS laws and the vertical resistance act between the skin and the metal at the
contact nodes only, one element per face, the same at every contact node of the face. A tunnel oxide under a non-contacted
poly-Si layer is not modelled. MIS has no minority-carrier tunnelling, interface-state charging or Fermi-level pinning.
The MS minority path acts only at contacts of the wafer's majority polarity, without image-force lowering; ψ_bi and N
are inputs; its barrier uses the unnarrowed E_g(T). MIS and MS cannot both be set on one face.

**When it applies.** Devices with `Physics` contact laws ({doc}`modelling/contacts`).

**Why.** The laws are lumped two-terminal elements in series with the contact resistance.

**How large the error is.** Not quantified.

**What to do.** A passivating contact that collects over the whole rear is described as a full-area contact
({doc}`user_guide/architectures`).

**Since.** 1.0.0 (MIS, vertical resistance); 2.1.0 (MS, TLS).

(limit-l18)=
### L18. One-dimensional open circuit behind a very high barrier

**What happens.** A 1D open-circuit solve with an MIS barrier above about 0.68 eV reports `converged = False` while its
Voc is right.

**When it applies.** 1D devices with φ_B ≳ 0.68 eV.

**Why.** Round-off in the majority-carrier potential, which is barely anchored behind such a barrier.

**How large the error is.** Voc is right; only the flag is wrong.

**What to do.** Read Voc and ignore the flag in this case, or check it with a contact-mode solve at that voltage.

**Since.** 1.0.0.

(limit-l19)=
### L19. Minority path of a Schottky contact on narrow contacts

**What happens.** A minority path on small contacts is a near-point sink: the lateral Fourier series needs more harmonics
there than the Auto resolution gives.

**When it applies.** MS contacts with a minority path (A*_min > 0) on narrow contacts.

**Why.** The sink is sharper than the node spacing of Auto (L26).

**How large the error is.** In the TOPCon 2D example (φ_B = 0.25 eV on the 3 % rear fingers) the current at 0.55 V rises by
2 % from Auto to 80 harmonics, and the loss analysis' balance is off by 7 % at Auto and 4.5 % at 80 harmonics (1.2 to 1.6 %
without the minority path).

**What to do.** Raise the resolution until the result stops changing.

**Since.** 2.1.0.

(limit-l20)=
### L20. Lumped tunnel-layer stacks

**What happens.** TLS contacts are lumped: one stack per contact polarity on a face (`tls_n_*` for the second polarity),
and no band-bending boundary.

**When it applies.** Devices with `Physics.tls_*` ({ref}`tls-contacts`).

**Why.** The stack is a lumped law at the contact nodes (L17). With one stack for both polarities an interdigitated cell
does not converge, hence one stack per polarity.

**How large the error is.** Not quantified.

**What to do.** Give each polarity its own stack.

**Since.** 2.1.0.

(limit-l21)=
### L21. Resistive metal in the unit cell

**What happens.** A resistive metal in the unit cell ({ref}`unit-cell-metal`) is either lines along x or y from a pad on
a cell edge, or a sheet over a face of one polarity; one sheet resistance per face; a grid of lines and a sheet together,
or several pads on one face, are not modelled; in 2D only lines along x and pads at x = 0 or x = W. Not with MIS or MS
contacts or `skin_rv_*` on the same face, and not in 1D. The pad is ideal. By default the metal is an ideal equipotential.

**When it applies.** Devices with `Physics.metal_*`.

**Why.** The metal is a resistive network attached to the contact nodes of one face.

**How large the error is.** Not quantified.

**What to do.** Put other metal resistances in the external series resistance or in the full-cell network (L38).

**Since.** 2.1.0.

(limit-l22)=
### L22. Surface layers without thickness

**What happens.** The surface layers have no thickness: carriers generated inside a diffused layer are either counted in
the bulk generation, if the spectral transmission lets the light in, or lost.

**When it applies.** Every device.

**Why.** PC3D's conductive boundaries sit at z = 0 and z = H.

**How large the error is.** Not quantified by picaflor; PC3S's spectral transmission accounts for the partial collection in
the layer.

**What to do.** Take the spectral transmission from picaflor-s ({doc}`user_guide/pc3s`).

**Since.** 0.1.0 (PC3D's model).

(limit-l23)=
### L23. Two-terminal tandem with a lumped top cell

**What happens.** A tandem ({ref}`tandem-model`) has two terminals and a lumped top cell (a two-diode law whose J–V does
not depend on the bottom cell). The luminescent current is collected with quantum efficiency 1 and adds no generation
profile to the bottom cell. The bottom cell's table starts at 0 V: beyond its current at 0 V its voltage is
extrapolated linearly from the first two points of its table. The filter acts on front light only. No three-terminal
tandems, lateral conductance between the subcells or junction resistivity.

**When it applies.** `picaflor.tandem`.

**Why.** The model is the lumped tandem of {doc}`modelling/tandem`. The engine solves the bottom cell below 0 V
({doc}`modelling/reverse_bias`), but the table's interpolation needs a current that falls strictly with the voltage, and
the reverse branch of a cell without a shunt is flat (its saturation current): `Tandem.light_iv(voltages=…)` with
voltages below 0 V ends with a `ValueError` for the PERC 2D example.

**How large the error is.** A bottom-limited Jsc is approximate; not quantified. For a bottom cell whose reverse branch
is a shunt and saturated diodes the straight line is close to the cell's own curve (its slope at 0 V holds the shunt).

**What to do.** Keep the bottom cell away from reverse bias in the current range of interest, or use the tandem of the
perovskite module, whose bottom curve can start below 0 V ({doc}`perovskite/user_guide/tandem`).

**Since.** 2.1.0.

## Geometry and resolution

(limit-l24)=
### L24. Rectangular unit cell with mirror symmetry

**What happens.** The unit cell is a rectangular box with mirror symmetry on its four side faces. Cell edges, busbars and
other features that break this symmetry are not in the unit cell.

**When it applies.** Every device.

**Why.** The lateral cosine series of PC3D assumes mirror planes at the side faces ({doc}`modelling/fourier`).

**How large the error is.** Not quantified.

**What to do.** Use the full-cell network or integrator, with the edge cell, for features of the whole cell (L38, L39 to
L51).

**Since.** 0.1.0 (PC3D's model).

(limit-l25)=
### L25. Layouts of rectangles and circles

**What happens.** Surface layouts ({doc}`modelling/layouts`) are made of rectangles and circles; other shapes must be
composed from them. Layouts are Python objects and are not stored in PC3D device files. In PC3D's own model each surface
has at most 5 × 5 regions.

**When it applies.** Devices with `front_layout` or `rear_layout`.

**Why.** PC3D's file format holds the 5 × 5 tables only.

**How large the error is.** None from the format; shapes are as precise as their composition.

**What to do.** Keep the script that builds the layouts with the device file.

**Since.** 1.0.0.

(limit-l26)=
### L26. Features narrower than the node spacing

**What happens.** A feature narrower than the node spacing is averaged over a node.

**When it applies.** Narrow contacts, lines, spots and defects at a coarse resolution.

**Why.** The surface properties are sampled on the nodes of the Fourier series.

**How large the error is.** It depends on the device; an example is in L19.

**What to do.** Check the result at two resolutions, as with any mesh-based simulator. This is the user's responsibility.

**Since.** 0.1.0 (PC3D's model).

(limit-l27)=
### L27. Ringing at sharp features

**What happens.** The Fourier series of a discontinuous surface property rings slightly near the discontinuity; at low
resolution very sharp features can show it.

**When it applies.** Abrupt changes of the surface properties.

**Why.** The Gibbs phenomenon of a truncated cosine series; the low-pass factor on the derivatives limits it
({doc}`modelling/fourier`).

**How large the error is.** Not quantified.

**What to do.** Raise the resolution.

**Since.** 0.1.0 (PC3D's model).

(limit-l28)=
### L28. Lifetime table short against the depth step

**What happens.** When the depth step of the mesh is longer than half the diffusion length of a bulk lifetime table, the
bulk recombination current comes out too large. `Simulation` then issues a `ResolutionWarning` that names the diffusion
length, the depth step, the resolution used (and whether Auto chose it) and the resolution recommended. The Auto
resolution takes the table's diffusion length into account, but goes no higher than 40 harmonics; a fixed resolution is
never changed.

**When it applies.** A device with `Physics.bulk_tau_table` whose diffusion length L_t = √(D τ_t) is short against the
depth step H/n_z: the warning comes when H/n_z > L_t/2, τ_t being the lifetime of the table that sets the reference
({func}`picaflor.srh.table_reference_lifetime`). On a 300 µm p-type wafer (D = 28.7 cm²/s) at 40 harmonics: tables below
about 80 ns.

**Why.** In depth the bulk solution is a cosine series on n_z + 1 nodes; it cannot follow a decay exp(−z/L_t) much
shorter than its step. The recombination of a region of width about L_t is then spread over a step, which overestimates
it.

**How large the error is.** Measured on a 300 µm wafer as the dark current against the long-base value
q (n_i²/N_A) √(D/τ) (exp(V/V_t) − 1) at 0.3 and 0.4 V: with a 5 ns table 2.05 at PC3D's Auto (a step of four diffusion
lengths), 1.31 at the new Auto (40 harmonics) and 1.02 and 1.008 at the recommended 160; with 50 ns 1.13, 1.03 and 1.008 and
1.005 at the recommended 80; with 500 ns 1.013 at Auto. The error falls by about four times when the step halves.

**What to do.** Use the recommended resolution (20·2^k, the smallest with H/n_z ≤ L_t/2); it takes longer. At such
resolutions the Newton stage may keep PC3D's result at some dark points with a warning (L36); the values there were right
within the numbers above.

**Since.** 3.0.0.

## Optics

(limit-l29)=
### L29. Optics of thin sheets

**What happens.** The surfaces are thin sheets with a specular and a Lambertian component and fixed internal
reflectances; there is no ray tracing inside the wafer and no wave optics. The Text-Z model ({ref}`textz-model`) gives a
depth profile only, for front light only, without parasitic absorption in the trapped passes.

**When it applies.** Every device.

**Why.** PC3D's optical model ({doc}`modelling/optics`).

**How large the error is.** Not quantified beyond L31.

**What to do.** For textures and stacks that need ray tracing, compute the generation elsewhere and give it as a user
generation ({doc}`modelling/generation`).

**Since.** 0.1.0 (PC3D's model); Text-Z since 2.1.0.

(limit-l30)=
### L30. Parasitic absorption in the inputs

**What happens.** Parasitic absorption is not modelled separately.

**When it applies.** Every device.

**Why.** The surfaces have transmission and reflectance inputs only.

**How large the error is.** As large as the parasitic absorption left out of the inputs.

**What to do.** Include it in the transmission and reflectance inputs.

**Since.** 0.1.0 (PC3D's model).

(limit-l31)=
### L31. Lambertian absorption formulas

**What happens.** The Lambertian absorption uses fitted formulas.

**When it applies.** Every device with a diffuse (hazy) component.

**Why.** Closed-form fits replace the integration over angles ({doc}`modelling/optics`).

**How large the error is.** Basore (2019) reports root-mean-square errors of 5 to 7 % relative against numerical
integration for the harmonics.

**What to do.** Nothing within the model.

**Since.** 0.1.0 (PC3D's model).

(limit-l32)=
### L32. Luminescence by reciprocity

**What happens.** Luminescence spectra and images ({doc}`modelling/luminescence`) come from reciprocity; photon
recycling enters only as an effective radiative rate (`b_scale`). Lateral photon spreading in the wafer is neglected in
the images (a photon belongs to the node where it was emitted); the refractive index is constant; there is no free-carrier
absorption; escape cones and angle-resolved emission are not modelled.

**When it applies.** `picaflor.luminescence`.

**Why.** The optics are PC3D's sheets (L29).

**How large the error is.** Reciprocity is exact at low injection; in 2D and 3D at high injection it is approximate (not
quantified).

**What to do.** Use low-injection conditions for quantitative images.

**Since.** 1.0.0.

(limit-l33)=
### L33. PC3D's optical cut-off at 880 to 905 nm

**What happens.** PC3D's optics drop up to 1.6 × 10⁻³ of the absorbed photons from the node generation at 880 to 905 nm
(a cut-off on small absorption increments), while its accurate quantum efficiency counts them. picaflor reproduces this.

**When it applies.** PC3D's optics.

**Why.** Parity with PC3D.

**How large the error is.** Up to 1.6 × 10⁻³ of the absorbed photons in that band.

**What to do.** Nothing; it is part of PC3D's definition.

**Since.** 0.1.0.

## Loss analysis

(limit-l34)=
### L34. Loss analysis with the extensions

**What happens.** The free-energy loss analysis counts contact losses with the contact law's current when MIS contacts
or vertical resistances are on; with a vertical skin resistance the vertical loss counts as resistance of the face. Its
transport terms use the reference diffusivities, so with Klaassen's mobility the bulk transport loss is approximate.

**When it applies.** The loss analysis (`result.fela`) of devices with these extensions.

**Why.** The analysis is PC3D's, written for constant diffusivities ({doc}`modelling/fela`).

**How large the error is.** The energy balance still closes to the residual of PC3D's own discretisation, a few 10⁻³ of
the generation or less.

**What to do.** Read the bulk transport loss as approximate with Klaassen's mobility.

**Since.** 1.0.0.

## Newton stage

With the default numerics every solve runs PC3D's iteration and then a Newton stage on the same discrete equations
({ref}`newton-stage`). Where the Newton stage does not converge, picaflor keeps PC3D's own result, sets
`result.newton["converged"]` to False, and issues one `OuterNewtonWarning` whose message gives the likely cause and whose
`limit` names one of the entries below (or L9). In voltage sweeps and single contact-mode solves the restarts of
{mod}`picaflor.continuation` act first, and the warning comes only for a point that stays unrecovered.

(limit-l35)=
### L35. Newton stage from a state far from the solution

**What happens.** A solve whose PC3D iteration did not meet its own stop test, or stopped far from the solution, keeps
PC3D's result with an `OuterNewtonWarning` when no restart recovers it. In contact mode the Newton stage is not even
started from such a state (record `not_run`); the solve counts as failed, so the restarts solve it again from a converged
state: in a sweep from the neighbouring voltages, in a single solve from a lower generation or a lower voltage.

**When it applies.** Very high injection against the doping (L10), contacts that block most of the current (strongly
limiting MIS contacts at intermediate bias), dark solves at high voltage of wafers with very short lifetime tables. Below
0 V the Newton stage is started also from such a state ({doc}`modelling/reverse_bias`), and a point that fails is
solved again from the state at 0 V: in the measured cases (to −5 V on four devices, to −20 V on one, the only
measurements below 0 V) every such point converged, among them the dark points of TOPCon 2D below −1.05 V.

**Why.** PC3D's state can then carry currents of 10² to 10⁸ A/cm², far from any solution; Newton's method converges only
near a solution, and GMRES does not solve its linear systems there.

**How large the error is.** A point kept this way is not a usable result: its current can be orders of magnitude off. Of
14 measured points of this kind, 12 converge through the restarts; 2 dark points
at 0.7 and 0.75 V of a 300 µm wafer with 5 ns and 50 ns lifetime tables stay unrecovered.

**What to do.** Discard the point, or step the voltage or the generation to it from a converged neighbour (a sweep does
this). Lower the injection or the strength of the limiting contact.

**Since.** 2.1.0 (the Newton stage); the restarts of single solves since 3.0.0; below 0 V since 3.0.0.

(limit-l36)=
### L36. Clip of Γ ≤ 0 away from bulk defects

**What happens.** Where the bulk Fourier series of PC3D's state gives Γ ≤ 0 at some nodes and the Newton stage cannot take
a single step, the solve keeps PC3D's result with one `OuterNewtonWarning` and is not restarted. The Newton record gives
`clipped`, the number of such nodes.

**When it applies.** Deep in the wafer behind a short diffusion length: dark solves of a 300 µm wafer with a 50 ns
lifetime table at 0.5 V and Auto resolution (546 such nodes), and at the resolutions that L28 recommends (50 ns at 80
harmonics: 2034 nodes at 0.3 V; 5 ns at 160). It also applies, at fewer nodes, where the Newton stage does take steps;
there the restarts run and usually recover the point. In a contact-mode solve below 0 V with the reverse-bias unknown the
series is used as it is, without the clip ({doc}`modelling/reverse_bias`).

**Why.** The true excess density falls as Γ_front·exp(−z/L) to about 10⁻¹¹ of its surface value at the rear, below the
truncation error of the depth series, so the series gives Γ ≤ 0 at some nodes; PC3D halves Γ there at every iteration
and the Newton stage sets it to 0 (the clip). The rear surface Γ of PC3D's state is then about 10⁻²³ of the largest Γ: a
relative change of the unknown ln Γ there does not reach the last digit of its equation, so the Jacobian is zero along
it in double precision and GMRES returns no step. No restart changes these equations.

**How large the error is.** The value is right where the mesh resolves the diffusion length: 50 ns at 80 harmonics gives
1.0081 and 1.0051 of the long-base dark current at 0.3 and 0.4 V (L28). Where a restart could recover the point (50 ns at
Auto, 0.5 V, recovered after 62 Newton stages in 97 s), PC3D's result differs from the converged one by 0.09 %.

**What to do.** Usually nothing. Check the point against its converged neighbours; a coarser resolution, if L28 allows
it, can converge (50 ns at 0.3 V converges at 40 harmonics, not at 80).

**Since.** 3.0.0.

(limit-l37)=
### L37. Open circuit behind a strongly limiting contact

**What happens.** An open-circuit solve behind a strongly limiting MIS contact keeps PC3D's result with an
`OuterNewtonWarning`. An open-circuit attempt that the restarts recover gives no warning; only a result that stays
unrecovered warns, once, as in contact mode.

**When it applies.** MIS contacts with a thick oxide, P_t ≲ 10⁻³.

**Why.** The systems are nearly singular: the majority-carrier potential behind a saturating contact is barely anchored.
Starting from a converged contact-mode solution near Voc does not help either.

**How large the error is.** Not quantified: PC3D's result is its iteration state at its goal. In a scan of 300 solves
(three device files, modern physics, MIS contacts of five strengths, contact resistance with surface SRH and two defect
cases, light and dark from 0 to 0.7 V and at Voc) one open-circuit solve was of this kind.

**What to do.** Find Voc from contact-mode solves around the zero of the current.

**Since.** 2.1.0.

## Full-cell network

(limit-l38)=
### L38. Full-cell network

**What happens.** In the full-cell network ({doc}`modelling/network`) the rear is an equipotential at 0 V without
`rear_grid`; a rear grid lies on the front grid's patches (one rear finger per patch row; a denser rear grid enters
through its resistance per row). Each patch follows the unit-cell table and carries no lateral current to its neighbours
except through the grid; gradients over distances comparable to the diffusion length are not resolved. The edge J0 is an
input. Steady state, no thermal coupling.

**When it applies.** `picaflor.network`.

**Why.** The network couples unit-cell tables by resistive links only.

**How large the error is.** Not quantified.

**What to do.** For the edge, use the edge cell and the full-cell integrator ({doc}`modelling/edge_and_full_cell`).

**Since.** 1.0.0.

## Edge cell and full-cell integrator

Equations: {doc}`modelling/edge_and_full_cell_equations`. Use: {doc}`user_guide/edge_and_full_cell`.

(limit-l39)=
### L39. Options the 2D edge cell refuses

**What happens.** `EdgeDevice.from_pc3d` refuses a device with `tls_*`, an MS minority path (A*_min > 0), `skin_rv_*` or
`metal_*`, with a message that names the option and ends with the sentence on this limitation (`limit` is `"L39"`). It
takes the other `Physics` options, 2D surface layouts and the line and plane defects of a 2D device. The edge cell is 2D
and uses a uniform generation that the user supplies; a 3D device goes to the 3D strip ({ref}`L40 <limit-l40>`). Photon
recycling is refused there for another reason ({ref}`L73 <limit-l73>`).

**When it applies.** An edge table of a 2D device that uses one of these options.

**Why.** The blocked paths of the thin-layer stack and of an MS contact with a minority path couple the two carriers at
the contact node, and the skin's vertical resistance network and the resistive metal span the 3 × 3 stencil of the
Fourier solvers; the finite-volume cross-section has neither.

**How large the error is.** No result is returned for such a device.

**What to do.** Compute the edge table of the device without the option, as an approximation whose error is not known,
or use the diode law of the edge (`EdgeLaw`) for that cell.

**Since.** 2.3.0 (then every option of `Physics` was refused); narrowed to these options in 3.0.0.

(limit-l40)=
### L40. Options the 3D edge strip refuses

**What happens.** The edge of a 3D cell is the strip of {mod}`picaflor.edge3d` ({doc}`modelling/edge3d`).
`EdgeDevice3D.from_pc3d`, and `edge_table_from_device` for a 3D device, refuse the options that the 2D cell refuses
(`tls_*`, an MS minority path, `skin_rv_*`, `metal_*`), with the same message ending with the sentence on this limitation
(`limit` is `"L40"`). The strip takes the device's other `Physics` options, surface layouts of rectangles and circles,
point, line and plane defects, the damage strip of the wall and the edge zone.

**When it applies.** An edge table of a 3D device (one whose `requires_3d()` is True) that uses one of these options.

**Why.** As for the 2D cell ({ref}`L39 <limit-l39>`): the strip is the same finite-volume model with a third direction and
has neither the blocked paths nor the resistive networks of the Fourier solvers.

**How large the error is.** No result is returned for such a device.

**What to do.** Compute the edge table of the device without the option, as an approximation whose error is not known,
or use the diode law of the edge (`EdgeLaw`) for that cell.

**Since.** 3.0.0.

(limit-l41)=
### L41. Small rear points in the 3D edge strip

**What happens.** With very small rear contacts the Newton iteration of the 3D edge strip ({doc}`modelling/edge3d`) does
not converge at short circuit under light: a step would take the carrier densities below their floor, and the
continuation in the illumination that follows stalls part of the way (near half a sun for points of 2 % × 2 %) until it
ends with `RuntimeError` ("edge3d Newton did not converge"), whose message ends with the sentence on this limitation
(`limit` is `"L41"`). The edge table of such a device is not built. Before the error the solve can run for a long time: in
the measured runs the first cell had not returned after 15 to 25 minutes, where the cells of larger points take 1 to 5 s.
The same error ends a solve far above the open-circuit voltage (measured at 0.85 V on a cell whose J(V) is zero at
0.50 V).

**When it applies.** Measured on a 3D PERC cell (the PERC 2D example with its rear contact lines cut into points: rear
contacts in the first row of the 5 × 5 table only, in the two edge columns), with the defaults of the edge table (4
periods, mesh level 0, 8 cells in z), a wall with S = 1000 cm/s, at 0 V under one sun of uniform generation and at 0.6 V
dark. The points are given as the width of the edge columns (in % of the unit cell's width W) and the length of the first
row (in % of its length L); the contacted fraction of the rear is twice their product:

| points (% of W × % of L) | contacted fraction of the rear | result |
|---|---|---|
| 2 × 2, 2.5 × 2, 3 × 2, 4 × 2, 2 × 2.5 | 0.08 to 0.16 % | no result at 0 V under light (the dark point was not reached) |
| 6 × 2, 2 × 3, 3 × 3, 2 × 4, 4 × 4, 4 × 6, 5 × 5, 6 × 6, 6 × 10 | 0.12 to 1.2 % | every cell solves, 1 to 5 s per cell |

The boundary is therefore not a fixed contacted fraction (2 × 3 solves, 3 × 2 does not, both 0.12 %): it depends on the
shape of the points against the mesh, which has breakpoints at every column and row boundary. The newer silicon models
do not move it: 6 × 10, 6 × 2 and 2 × 3 solve with `Physics()` and with `Physics.modern()` in the same number of steps, and
2 × 2 and 4 × 2 do not end within 120 s with either.

Round contacts given as a surface layout behave alike. A quarter circle in the corner of a 1 mm × 1 mm PERC unit cell
(4 periods, level 0, 0 V under one sun):

| radius | contacted fraction of the rear | result |
|---|---|---|
| 87, 70, 60 µm | 0.60, 0.38, 0.28 % | solves, 1.1 to 1.4 s |
| 50, 40, 30, 20 µm | 0.20 % and below | no result within 120 s |

**Why.** Under light at short circuit nearly all the current of the period flows into contacts that cover a few tenths of
a per cent of the rear and a few surface nodes, so the carrier densities fall steeply towards them. A Newton step from the
dark guess overshoots below the floor next to the contacts, and the damping of such nodes (a tenth of the way to the
floor) leaves the iteration stuck. PC3D's own 3D solver is also far from converged for points of 2 % × 2 %: its current at
0.55 V is 0.0198 A/cm² at resolution 20 and 0.0239 A/cm² at 40.

**How large the error is.** No result is returned for such a device.

**What to do.** Use rear points of at least 3 % of L with columns of 2 % of W or more, or columns of 6 % of W with rows of
2 % of L or more, or round contacts of at least about 60 µm radius in a 1 mm cell, as measured above; for other shapes,
try the single solve at 0 V under light (`EdgeCell3D(...).current(0.0, 1.0)`) before building a table. For smaller
contacts, the diode law of the edge (`EdgeLaw`) is the alternative.

**Since.** 3.0.0.

(limit-l42)=
### L42. Interpolation and mesh of the 3D edge table

**What happens.** The 3D edge table has nodes 0.025 V apart and is interpolated between them; it is computed on one mesh
level (level 0 by default, 4 periods, 8 cells in z, and at least 3 cells in y in a row of a surface that holds a point
contact).

**When it applies.** Every 3D edge table.

**Why.** A finer table costs more solves of the strip (L45).

**How large the error is.** Between the nodes the interpolation adds at most 0.31 % to the edge current (at 0.54, 0.615 and
0.665 V on IBC 3D and on a cell with rear points; nodes 0.05 V apart gave up to about 3 % where the edge current bends).
Against mesh level 1, measured at 0, 0.3, 0.5, 0.55, 0.6 and 0.65 V, dark and under one sun, with S = 1000 cm/s, the
default table differs by up to 1.9 % up to 0.6 V and by 3.5 % at 0.65 V for a cell with rear points of 6 % × 10 % of the
unit cell, and by up to 1.1 % for IBC 3D. The largest differences lie above the open-circuit voltage and at 0.5 to 0.55 V
under light; at 0 V under one sun the difference is 0.6 %. 12 cells in z (`nz=12`) bring these to 1.4 %, 2.8 % and 0.6 %
at 2.5 times the time. 4 periods differ from 8 by at most 0.08 %. A table with the defaults, 31 voltage nodes, dark and
one sun, takes about 5 minutes on one core (316 s for IBC 3D); a table of 12 points at level 1 took 71 to 73 minutes. The
newer silicon models add 3 to 9 % to the time of a table. A bulk defect multiplies it by about 4.6, because the edges of the
defect's boxes add mesh points: a table of 16 voltage nodes, dark and one sun, of a cell with a round rear contact, the
newer models and an edge zone took 70 s, and 320 s with a line defect.

**What to do.** A smaller `v_step` reduces the interpolation error; `nz=12` or a higher level the mesh error, at the cost
of time. A larger `v_step` shortens a table with a defect.

**Since.** 3.0.0.

(limit-l43)=
### L43. Mirror-reference error of the edge zone (withdrawn)

**What happens.** Nothing: this entry is withdrawn in 3.0.0. It described a difference of 0.2 % to 1.7 % between the edge
table with an edge zone and the same table without it, where the zone is made of the unit cell's own columns, and read it
as a discretisation error of the mirror reference. The difference came from the averaging of the surface regions over the
mesh cells (a cell next to a region edge was joined to the neighbouring region by round-off), which 3.0.0 corrects
({doc}`modelling/edge_and_full_cell_equations`, section "Surface nodes").

**When it applies.** Not at all since the correction.

**Why.** With the correction a mirror strip of n periods carries exactly n times the current of one period, so the
scaling of the mirror reference by the area of the strip with the zone, (w_z + nW)/(nW), is exact on the mesh.

**How large the error is.** A zone made of the unit cell's own columns gives the edge current without a zone to
6 × 10⁻¹⁴ relative at mesh levels 0 and 1 on PERC 2D, and to 1.2 × 10⁻¹⁴ in the 3D strip.

**What to do.** Nothing. The number L43 is not reused.

**Since.** Withdrawn in 3.0.0.

(limit-l44)=
### L44. Wall inputs

**What happens.** The wall (recombination velocity or J0 law, damage strip) and the edge zone are inputs; the package
computes none of their values. A measured edge current can be reproduced by more than one combination of velocity and
damage. Damage exists only at the cut face: interior damage is not modelled.

**When it applies.** Every edge table.

**Why.** The cut face's physics is not part of the model.

**How large the error is.** As large as the error of the inputs.

**What to do.** Take the wall parameters from measurements of the cut cell.

**Since.** 2.3.0.

(limit-l45)=
### L45. Infinite edge at one mesh level

**What happens.** The edge table is the edge current of an infinitely wide cell; the user chooses the strip length and
the mesh level, and one table is computed at one mesh level.

**When it applies.** Every edge table.

**Why.** The edge current is defined as the difference between a wall cell and a mirror cell of the same strip.

**How large the error is.** It is valid for a cell wider than a few diffusion lengths; the edge acts locally (in the
checks the edge-cell error of the whole-cell current is at most 0.065 %).

**What to do.** For narrow cells, check that the strip is several diffusion lengths long.

**Since.** 2.3.0.

(limit-l46)=
### L46. One edge table for every side

**What happens.** One edge table serves every side of the outline. The default table is exact for an edge along the lines
of the layout; for an edge across them the area-averaged table (`perpendicular`) is approximate.

**When it applies.** Every full cell with an edge table.

**Why.** A real cell almost always has a frame or busbar along its edge, so one table, along the fingers, with an edge
zone was chosen over one table per side orientation.

**How large the error is.** At most 10 % of the edge current for `perpendicular` (median 2 %) on PERC 2D and TOPCon 2D;
the edge current itself costs 1.5 % of the power of a 1 cm cell and 0.4 % of a 4 cm cell (illustrative inputs).

**What to do.** Describe the cell next to its edge with an edge zone ({doc}`modelling/edge_and_full_cell`).

**Since.** 2.3.0.

(limit-l47)=
### L47. Split between the unit-cell table and the geometry

**What happens.** The unit-cell table must exclude the series resistance and whatever the geometry supplies (fingers,
busbars, contacts, sheets). The case does not check this; only a series resistance other than 0 is detected: an error in
`UnitCellTable.from_simulation`, and a warning of `fullcell.build` for a table that carries one, which names this entry.

**When it applies.** Every full cell.

**Why.** The table and the geometry are built separately; the package cannot tell what a table already contains.

**How large the error is.** What is counted twice (a resistance) or not at all.

**What to do.** Build the unit-cell table from a device with `series_r = 0` and without the features that the geometry
adds.

**Since.** 2.3.0; the warning since 3.0.0.

(limit-l48)=
### L48. Lattice resolution and one unit-cell table

**What happens.** One node serves each lattice cell of the full cell, so a feature narrower than a cell is averaged; one
unit-cell table serves every patch, so a cell made of different devices is not described.

**When it applies.** Every full cell.

**Why.** The integrator is a lattice of unit-cell table nodes joined by resistive links.

**How large the error is.** Not quantified in general; the finger, sheet and busbar reference (L51) bounds it for one design.

**What to do.** Check the lattice resolution by refinement.

**Since.** 2.3.0.

(limit-l49)=
### L49. No cut object

**What happens.** A half, a third or a segmented cell is made as a smaller outline with its own lattice and lines; there is
no cut object (it was removed in 3.0.0).

**When it applies.** Cut cells.

**Why.** A cut did not cut a busbar lying on a column boundary.

**How large the error is.** None, if the smaller outline describes the cut cell.

**What to do.** Build the cut cell as its own outline.

**Since.** 3.0.0.

(limit-l50)=
### L50. Feature losses as differences of runs

**What happens.** The losses of shading, of the contacts and of the edge are differences of two runs
(`fullcell_workflow.feature_losses`); a contact inside the unit-cell table (`contact="table"`) is not in the contact
number. The loss breakdown by family closes to the terminal power.

**When it applies.** `feature_losses`.

**Why.** Each loss is the change of power when the feature is taken away; a contact inside the table cannot be taken away
from the case.

**How large the error is.** The breakdown closes exactly; the differences are not additive in general.

**What to do.** Put the contact in the geometry when its loss is wanted.

**Since.** 3.0.0.

(limit-l51)=
### L51. Coverage of the full-cell checks

**What happens.** The full cell was checked against the TCO app (the metallisation-loss calculation its designs come from)
for uniform current without lateral coupling, against a finger, sheet and busbar reference for one design, and its edge table against closed forms
and a two-wall strip. Designs outside these checks are not verified.

**When it applies.** Every full cell.

**Why.** No independent full-cell simulator was run.

**How large the error is.** Agreement with the TCO app within 5.1 × 10⁻⁷ relative for every design and term; the
reference agrees in Voc to 7.5 × 10⁻⁵ mV, in FF to 3.9 × 10⁻⁸ and in Isc to 1.3 × 10⁻¹⁵ with a unit-cell table on a
1.25 mV voltage grid; the table interpolation limits the Voc of a coarser grid (0.014 mV at 10 mV).

**What to do.** Check a new design by refinement and against a simple estimate.

**Since.** 2.3.0.

## Analysis functions

(limit-l52)=
### L52. Current loss analysis with the spectrum only

**What happens.** The current loss analysis needs the spectrum illumination: no monochromatic light, no buried point
source, no user generation. Its optical items lump escape and parasitic absorption at each face, as PC3D's internal
reflectances do.

**When it applies.** `analysis.current_losses`.

**Why.** It balances the incident photons, which only the spectrum illumination defines.

**How large the error is.** A refusal (`ValueError`) for the other illuminations; the lumping is not quantified.

**What to do.** Use the spectrum illumination.

**Since.** 2.1.0.

(limit-l53)=
### L53. Closure of the optical balance

**What happens.** The optical balance (`analysis.optical_balance`) closes to about 10⁻¹⁰, not to round-off.

**When it applies.** `optical_balance`.

**Why.** PC3D's two lateral averages differ by about 3 × 10⁻¹¹.

**How large the error is.** About 10⁻¹⁰ of the incident photons.

**What to do.** Nothing.

**Since.** 2.1.0.

(limit-l54)=
### L54. Lambertian reference on layout devices

**What happens.** The Lambertian reference edits PC3D's surface tables. On a device whose surfaces are layouts it changes
nothing and reports an avoidable loss of 0, without a warning. It takes one refractive index for all wavelengths.

**When it applies.** `analysis.lambertian_reference` on a device with `front_layout` or `rear_layout`.

**Why.** Layouts replace the surface tables, which are the only inputs the reference changes.

**How large the error is.** The whole avoidable loss is missing: the result is wrong.

**What to do.** Use the reference on the device's table form (no layouts), or compare two runs by hand.

**Since.** 2.1.0.

(limit-l55)=
### L55. Temperature coefficients on layout devices

*Lifted in 3.0.0: the regions of a surface layout follow the temperature as the surface tables do.*

**What happens (before).** The temperature models edited the surface tables but not layouts: on a layout device the
surfaces kept the J0 they were entered with at every temperature, and the temperature coefficients were wrong, without a
warning.

**When it applied.** `with_temperature`, `analysis.temperature_sweep` and `analysis.temperature_coefficients` on a
device with `front_layout` or `rear_layout`, with PC3D's temperature model or with `skin_tlaw = "nieff"`.

**Why.** Both laws multiplied the J01, J02 and G_sh tables of a face only. Each face's layout now gets the same factors
({meth}`~picaflor.layout.SurfaceLayout.scaled`: the background and every feature; geometry, contacts, sheet resistance and
optical properties as entered): with PC3D's model the factors of that face's tables, with `skin_tlaw = "nieff"` r²a on
J01 and r√a on J02 ({doc}`modelling/temperature_device`).

**How large the error is (now).** PERC 2D with both faces given as layouts of its own tables, at 50 °C: with
`Physics.temperature_set()` V_oc, J_sc and efficiency equal those of the table device to the last digit printed
(V_oc 0.608773 V, dV_oc/dT −2.092 mV/K); with PC3D's model they agree within 2 × 10⁻⁶ relative, the rounding of
PC3D's table form, which is there at 25 °C as well. Before, the same layouts left as entered gave V_oc 50 to 55 mV
too high at 50 °C and dV_oc/dT of −0.07 and +0.11 mV/K instead of −2.09 mV/K. A device without a layout is unchanged,
bit for bit.

**What to do.** Nothing. With fixed J0 tables ({ref}`L64 <limit-l64>`) a layout is held fixed as the tables are.

**Since.** 2.1.0; lifted in 3.0.0.

(limit-l56)=
### L56. Quantum efficiency needs a wavelength

**What happens.** A quantum efficiency with optics that have no wavelength to scan ends with `EQEUnavailableError`, whose
sentence names the reason: a user generation profile, Text-Z optics with the spectral option off, or Text-Z optics with
light from the rear.

**When it applies.** `Simulation.eqe_fast` and `eqe_accurate` with these optics.

**Why.** A profile has no wavelength; Text-Z with the option off is one depth profile summed over the spectrum; Text-Z
describes light entering from the front.

**How large the error is.** No result is returned. (Before 3.0.0, a quantum efficiency with a user generation silently
used the device's own optics.)

**What to do.** Remove the profile, or use Text-Z with `spectral=True` and the front side ({doc}`user_guide/eqe`).

**Since.** 3.0.0.

(limit-l57)=
### L57. Accurate quantum efficiency and the front J01

**What happens.** The accurate quantum efficiency shows no response to a front J01; the fast one does.

**When it applies.** `eqe_accurate`, with PC3D's optics and with Text-Z alike.

**Why.** At the short circuit of the light-biased probe the local pn product is close to n_i², so the J01 term has
nothing to recombine. The fast quantum efficiency takes its response from a dark solve at 20 V_t (0.51 V), where J01
acts, and shows it, nearly independent of the wavelength.

**How large the error is.** The response to the front J01 is absent from the accurate curve.

**What to do.** Use the fast quantum efficiency to study the front recombination.

**Since.** 3.0.0.

(limit-l58)=
### L58. Series resistance up to the maximum-power current

**What happens.** Rs(J) from the light and pseudo I–V is meaningful at and below the maximum-power current; towards Jsc it
diverges.

**When it applies.** `analysis.rs_curve`.

**Why.** The difference of two curves that meet at Jsc is divided by a current difference that vanishes there.

**How large the error is.** Unbounded towards Jsc.

**What to do.** Read Rs(J) at the maximum-power current and below.

**Since.** 2.1.0.

(limit-l59)=
### L59. No HDF5 output and no probes

**What happens.** Results are Python objects and NumPy arrays; there is no HDF5 output and there are no probes. Quokka3's
`.h5` results can be read.

**When it applies.** Always.

**Why.** Not implemented.

**How large the error is.** Not applicable.

**What to do.** Save the arrays with NumPy or pickle.

**Since.** 2.1.0.

## Steady state

(limit-l60)=
### L60. Steady state and small-signal transients in 1D

**What happens.** Every solve is a steady state, with no temperature distribution inside the cell. The small-signal
transients (PCD, TPV, TPC; {ref}`transient-model`) are for 1D devices only, at a held steady-state contact voltage, with
PC3D's contact law and the skin laws (MIS, MS, TLS contacts and `contact_rv_*` are refused), no trapping and no time
dependence of the optics. No transients in 2D or 3D, no large-signal transients and no impedance spectra.

**When it applies.** Always; `picaflor.transient` for the transients.

**Why.** PC3D is a steady-state solver; the transients linearise a 1D steady state.

**How large the error is.** Not applicable. The steady state of a transient comes from the 1D solver, which does not
converge for every high-injection wafer (an undiffused wafer without surface recombination at G = 3 × 10¹⁹ cm⁻³ s⁻¹ in
open circuit, for instance).

**What to do.** Nothing within the model.

**Since.** 0.1.0 (steady state); the transients since 2.1.0.

## Differences from PC3D

By default picaflor solves PC3D's equations to round-off after PC3D's iteration, so its results are the converged solution,
where PC3D stops at its convergence goal (per cents apart in single solves, 10⁻⁵ to 10⁻³ in I–V figures of merit;
{doc}`user_guide/numerics`); `Numerics.legacy()` reproduces PC3D's numbers. Apart from that, picaflor deviates from PC3D
v1.7 in the two places below. Everything else, including PC3D's quirks (the line-width test of the Auto resolution,
π = 3.141592654, the unpivoted LU solve), is reproduced.

(limit-l61)=
### L61. Non-positive hole lifetime

**What happens.** A non-positive hole lifetime entry is replaced by 1 (in its unit), like the electron lifetime.

**When it applies.** Device files with τ_p ≤ 0.

**Why.** PC3D v1.7 sets such a hole lifetime to 0 and would divide by zero.

**How large the error is.** None against the intended input; a difference from PC3D for such files.

**What to do.** Give positive lifetimes.

**Since.** 0.1.0.

(limit-l62)=
### L62. Solves PC3D refuses

**What happens.** picaflor does not refuse the solves PC3D refuses (Voc mode or V = 0 without light) and has no special
handling of arithmetic errors; such solves end unconverged. With the default numerics the Newton stage is not run for
them (their answer is equilibrium, Γ = 0, which the unknown ln Γ cannot represent).

**When it applies.** Dark solves at 0 V or in Voc mode; solves whose numbers become invalid.

**Why.** PC3D guards these cases in its macros; picaflor leaves them to the caller.

**How large the error is.** No converged result is returned.

**What to do.** Do not ask for them.

**Since.** 0.1.0.

## Temperature and free-carrier absorption

(limit-l63)=
### L63. Temperature ranges of the silicon models

**What happens.** Each temperature-dependent model of `Physics` is a fit that its source gives for a range of
temperatures ({data}`picaflor.tmodels.RANGES`); a fit made at 300 K only is given 290 to 310 K. Outside the range the
formula is evaluated as written, an extrapolation, and a `ModelRangeWarning` names the model, the temperature and the
range, once per solver set-up (`limit` is `"L63"`). Several models carry no stated range and give no warning: Masetti,
Arora and the lattice mobility, Couderc's n_i, Pässler's and the Sentaurus gap, the Sentaurus densities of states and
Auger law, Klaassen's mobility, Schenk's narrowing, both ionisation models, Niewelt's photon recycling (a fit at 300 K),
the defect library (cross-sections at 300 K with a law each, or none) and the free-carrier cross-sections
({ref}`L66 <limit-l66>`). Fell's photon recycling is given the 250 to 350 K of the paper's figures
({ref}`L76 <limit-l76>`), Mnatsakanov's mobility the 50 to 1000 K its paper states.

**When it applies.** A device whose `temperature_c` lies outside the range of a model its `Physics` selects. With
`Physics.modern()` (Niewelt's Auger law and Trupke's B at 300 K) that is outside 290 to 310 K; with
`Physics.temperature_set()` outside 117 to 363 K, about −156 to 90 °C (Black 2026 from 117 K, Nguyen 2014 to 363 K).

**Why.** The models are fits to measurements over a stated range ({doc}`modelling/temperature_models`).

**How large the error is.** Not known outside the range; inside it, the accuracy each source states (for example 1 %
for Nguyen's B, 0.78 % between Black's model and its measurements).

**What to do.** Choose models whose ranges cover the temperatures of the study ({doc}`reference/temperature_options`
lists them); treat results outside a range as extrapolations.

**Since.** 3.0.0.

(limit-l64)=
### L64. Fixed J0 tables with an intrinsic density that follows the temperature

**What happens.** With a temperature-dependent `ni_model`, PC3D's temperature model disabled and
`skin_tlaw = "none"`, `with_temperature` leaves the J01 and J02 tables of the surfaces as entered while n_i,eff rises
with the temperature. The surface recombination at a given pn then falls with the temperature, and the temperature
coefficient of V_oc has the wrong sign, without a warning.

**When it applies.** `with_temperature`, `analysis.temperature_sweep` and `analysis.temperature_coefficients` on such a
device; the regions of a surface layout are held fixed in the same way.

**Why.** The J0 of a surface is proportional to n_i,eff² of the silicon under it; a table entered at one temperature
holds there only ({doc}`modelling/temperature_device`).

**How large the error is.** dV_oc/dT is +1.06 mV/K on the PERC 2D example and +1.35 mV/K on the TOPCon 2D example, against
−2.08 and −1.91 mV/K with the law.

**What to do.** Set `skin_tlaw = "nieff"` (it is in `Physics.temperature_set()`), or enable PC3D's temperature model;
add `skin_gamma`, `skin_ea` for a surface whose J0 does not follow n_i,eff² alone.

**Since.** 3.0.0 (the law); every earlier version with a temperature-dependent `ni_model`.

(limit-l65)=
### L65. Rigid shift of the absorption edge

**What happens.** `optics_tlaw = "eg_shift"`, like PC3D's temperature model, moves the absorption column by the change of
the band gap, re-interpolated on the table's own wavelengths. A chain of conversions does not return the table: 25 →
60 → 25 °C is up to 5.9 % off at 1180 nm. A rigid shift is not the measured temperature dependence: it gives
dJ_sc/dT +0.018 %/K on the PERC 2D example against +0.041 %/K with Green 2022's coefficients.

**When it applies.** `optics_tlaw = "eg_shift"`, and PC3D's temperature model.

**Why.** Interpolation of a shifted table on its own nodes loses information at the edge, where α changes fastest; the
shape of the edge also changes with the temperature, which a shift does not describe.

**How large the error is.** As above.

**What to do.** Use `optics_tlaw = "green2022"` (exact at the device's temperature and reversible) and take every
temperature from the device at its own temperature.

**Since.** 3.0.0 (for `eg_shift`); 0.1.0 for PC3D's model.

(limit-l66)=
### L66. Free-carrier cross-sections and their temperature law

**What happens.** `fca_model = "baker_finch2014"` is a fit for heavily doped silicon at 300 K, from 1 to 1.5 µm and
10¹⁸ to 5 × 10²⁰ cm⁻³; the engine uses it at every wavelength and density, without a warning, and by default multiplies
it by T/300 (`fca_t_law = "linear"`), a law measured on injected carriers at 1.06 µm (Svantesson and Nilsson) that joins
two studies. Below 1000 nm the crossing of the front region by entering light rests on the fit's λ^2.88 and λ^2.18
extended beyond its range. `"sturm_reaves1992"` extends a measurement at 1.06 µm with λ².

**When it applies.** `fca_model` set; most where the light is visible and the front region heavy. Also
`photon_recycling = "fell2021_*"`, which takes the free carriers' absorption of the emitted light (700 to 1450 nm) from
`fca_model`, or from Baker-Finch's fit when `fca_model` is not set.

**Why.** The two parameterisations come from different measurements ({doc}`modelling/free_carrier_absorption`); no
source read gives a law that covers both doping and temperature.

**How large the error is.** Not known outside the fits. The entry crossing it governs is 0.35 % per normal crossing at
600 nm for 3 × 10¹⁵ cm⁻² of electrons.

**What to do.** Compare `fca_t_law = "none"` with the default, and the two models, to bound the effect.

**Since.** 3.0.0.

(limit-l67)=
### L67. Surface regions of free-carrier absorption

**What happens.** Without `fca_front_by_sheet` and `fca_rear_by_sheet` each face has one heavily doped region
(`fca_front`, `fca_rear`), uniform over the face. With them, the regions of a face are told apart by their sheet
resistance, and a row gives sheet densities only, not a profile. A node on the boundary of two regions crosses with the
mean of their factors, so its multi-pass sum is that of the mean factor, not the mean of the two sums. A depth profile
resolves the competition between free-carrier and band-to-band absorption inside the region, in the form of light
entering from that face, used for every crossing; the generation still starts at the surface of the bulk, so the profile
does not place the generation inside the region. Text-Z optics spread the surface regions over the thickness, with the
bulk, and refuse `fca_*_by_sheet` (a `ValueError`).

**When it applies.** `fca_front`, `fca_rear` or the rows per sheet resistance given; for the last sentence, Text-Z optics
with `fca_model`.

**Why.** PC3D's pass optics have one transmission per node, face and pass, and the bulk absorbs from its surface; a node
takes the mean of the properties in its patch, as for every surface property. Text-Z lumps the wafer's optics into one
path-length factor, with no lateral structure ({doc}`modelling/free_carrier_absorption`).

**How large the error is.** A profile with α d = 5 absorbs half as much as its sheet. The boundary node: 6 × 10⁻⁶ of the
generation for a planar mirror-faced wafer with a sheet on half of its front. Text-Z: the front region's loss of strongly
absorbed light, 1 − e^(−s_f), is replaced by about s/(α_bb W), an error below s_f; with 3 × 10¹⁵ cm⁻² of electrons at the
front of the PERC 2D example the generation falls by 1.573 % with Text-Z and by 1.943 % with the pass optics.

**What to do.** Give the regions of a face by their sheet resistance in the pass optics; use a profile where
band-to-band absorption inside the region matters; with Text-Z give one region per face (its area-weighted sheet).

**Since.** 3.0.0.

(limit-l68)=
### L68. One excess density for the bulk's free-carrier absorption

**What happens.** The bulk's free carriers absorb with their equilibrium densities plus one excess density, `fca_dn` (0
by default). {func}`~picaflor.tmodels.fca_coupled_solve` takes it from the solution as the volume mean of Γ at one operating
point; an I–V sweep does not.

**When it applies.** `fca_model` with `fca_bulk` (default) under injection.

**Why.** The pass optics take one absorption coefficient for the wafer.

**How large the error is.** Small at solar-cell injection: on the PERC 2D example the coupling moves J_sc by −9 × 10⁻⁷ of
itself (Δn = 1.03 × 10¹³ cm⁻³ at short circuit, 1.09 × 10¹⁵ cm⁻³ at open circuit); the bulk's absorption is 0.04 % of J_sc.

**What to do.** Use `fca_coupled_solve` at the points that matter, or set `fca_dn` to the expected mean density.

**Since.** 3.0.0.

(limit-l69)=
### L69. Free-carrier absorption in the spectrum table

**What happens.** {func}`~picaflor.tmodels.device_with_fca` writes the absorption into the spectrum table with the surface
regions spread over the wafer. Each pass crosses each region once, but the depth of the loss is lost and the entry
crossing of the front region is not counted where the wafer absorbs strongly; it acts on front illumination only (the
filter column), not on luminescence spectra or rear illumination.

**When it applies.** Devices made by `device_with_fca`, and so the generation given to an edge table from such a device.

**Why.** A spectrum table has one absorption coefficient and one filter per wavelength.

**How large the error is.** Against the exact sum over passes of a planar wafer: 0.32 % at αH = 0.01, 0.41 % at 0.1, 1.72 %
at 1. On the PERC 2D example with 3 × 10¹⁵ cm⁻² at the front, the generation falls by 1.03 % in this form and by 1.94 %
with the regions at the faces.

**What to do.** Use `Physics.fca_model` for the pass optics; keep this form for optics that read only the table.

**Since.** 3.0.0.

(limit-l70)=
### L70. Mobility models against temperature

**What happens.** Dorkel and Leturcq's hole mobility is lower than Klaassen's above 10¹⁶ cm⁻³ (0.91 at 10¹⁶, 0.74 at
10¹⁷, 0.63 at 10¹⁸ cm⁻³ of it). The doping-only models (lattice, Masetti, Arora, University of Bologna, Mnatsakanov) do
not depend on the carriers; Masetti's carries temperature only through its lattice term. Mnatsakanov's law is one of
majority carriers and is used for both carriers with the total dopant density.

**When it applies.** `mobility = "dorkel1981"`, and the doping-only models under injection, for minority carriers or
away from 300 K.

**Why.** The paper's hole parameters are fitted to Irwin's data (the code reproduces its own figure); the doping-only
models are fits of majority-carrier mobility ({doc}`modelling/temperature_models`).

**How large the error is.** As above for holes; the electrons of Dorkel and Leturcq are within 5 % of Klaassen's up to
10¹⁷ cm⁻³.

**What to do.** Use Klaassen's model where minority-carrier and injection-dependent mobility matter; compare models to
bound the effect.

**Since.** 3.0.0.

(limit-l71)=
### L71. Incomplete ionisation held at equilibrium

**What happens.** With `ionisation = "fixed_level"` or `"altermatt2006"` the ionised density of the bulk dopant is
computed at equilibrium and kept under injection, where the models would change it as the majority density changes. One
dopant species is described; a compensated bulk is not. With the fixed level, ΔE = E_0 − αN^1/3 turns negative above
(E_0/α)³ (3.06 × 10¹⁸ cm⁻³ for 0.045 eV) and the formula is used as written.

**When it applies.** The ionisation options under injection, and at dopings where the level reaches the band.

**Why.** The solvers' n = n₀ + Γ, p = p₀ + Γ assume a fixed net charge in the bulk.

**How large the error is.** Not quantified; small where the bulk is in low injection, where the ionised fraction is near
1 (boron at 10¹⁶ cm⁻³: 99.44 % at 300 K).

**What to do.** Use the options for freeze-out and doping studies in low injection.

**Since.** 3.0.0.

(limit-l72)=
### L72. Free-carrier absorption with a given generation profile

**What happens.** `fca_model` acts in PC3D's pass optics and in Text-Z optics. A given generation profile and `cell1d`
are without it: the profile is used as given. With `fca_model` set on a device with a given profile (other than one
made by Text-Z optics) the engine warns (a `UserWarning` whose `limit` is `"L72"`).

**When it applies.** A given generation profile, or `cell1d`, with `fca_model` set.

**Why.** The option enters the optics that compute the generation ({doc}`modelling/free_carrier_absorption`); a profile
that is given has no optics behind it.

**How large the error is.** The free-carrier absorption is missing: 1 to 2 % of the generation for 3 × 10¹⁵ cm⁻² of
electrons at the front of the PERC 2D example ({doc}`modelling/free_carrier_absorption`).

**What to do.** Use PC3D's or Text-Z optics, or reduce the given profile by the expected loss.

**Since.** 3.0.0; Text-Z optics carry the absorption since the same version.

(limit-l73)=
### L73. Temperature options in the edge cells

**What happens.** The 2D edge cell and the 3D edge strip take `photon_recycling` with the unit cell's factor 1 − f: the
emission that leaves the cell through its cut face is not modelled. They take their generation as an input and do not
read the spectrum table, so the free-carrier absorption of the optics acts on an edge table only through the generation
given.

**When it applies.** An edge table of a device with `photon_recycling` or `fca_model` set.

**Why.** The edge cells have their own bulk set-up, with the wafer thickness of the device, and no optics
({doc}`modelling/edge_and_full_cell`).

**How large the error is.** Not quantified for the cut face. Photon recycling itself moves the dark edge current of the
PERC 2D example at 0.65 V by 0.05 % (Niewelt, planar). For free-carrier absorption, the loss in the edge generation is
missing unless the generation given carries it.

**What to do.** Give a generation computed with free-carrier absorption (for example from `Simulation(dev).g_tot` with
the option on).

**Since.** 3.0.0; photon recycling in the edge cells since the same version (before, an edge table with it was refused).

(limit-l74)=
### L74. A full cell at another temperature

**What happens.** {func}`~picaflor.tmodels.fullcell_case_at_temperature` scales the resistance of the metal lines with a
handbook coefficient of the bulk metal; contact resistivities stay as given, and sheets unless `sheet_tcr` is given.

**When it applies.** Full cells away from the temperature of their inputs.

**Why.** No law for contact resistivity is coded; printed pastes and plated metals can differ from the bulk metals.

**How large the error is.** Not quantified; the metal coefficient itself moves the efficiency of the illustrative PERC
2D grid at 50 °C from 17.754 % to 17.672 %.

**What to do.** Give measured coefficients through `tcr` and `sheet_tcr`; give contact resistivities at the temperature.

**Since.** 3.0.0.

(limit-l75)=
### L75. Defect library

**What happens.** `srh_defects` takes ten levels: six of metal impurities from one book (Rein 2005) with their
cross-sections at 300 K and one law for both cross-sections of a level, and four of chromium (interstitial chromium and
chromium–boron pairs, each after Sun et al. 2014 and Schmidt et al. 2007) with no temperature law of their
cross-sections. The level positions are fixed distances from a band edge. The levels do not take `srh_tau_law`.

**When it applies.** `srh_defects`.

**Why.** Rein's book states the cross-sections at 300 K for iron only. Sun et al. measured chromium at room temperature
only; Schmidt et al. found no temperature dependence of the cross-sections from 25 to 149 °C (interstitial chromium) and
25 to 70 °C (the pairs) ({doc}`modelling/temperature_models`).

**How large the error is.** Not quantified. The two sources of chromium differ: at 10¹¹ cm⁻³ in the PERC 2D example
(`Physics.temperature_set()` with Green's densities of states) V_oc is 626.7 mV with Sun's chromium–boron pairs and
651.0 mV with Schmidt's.

**What to do.** Compare the two sources of chromium; enter other defects as `srh_levels` with `srh_tau_law`, or as
levels built at each temperature with {func}`~picaflor.tmodels.level_from_ec`.

**Since.** 3.0.0.

(limit-l76)=
### L76. Photon recycling

**What happens.** `photon_recycling` multiplies the radiative rate by 1 − f. Niewelt's options are fits at 300 K for
1 µm to 1 mm. Fell's options compute f from the emission spectrum at equilibrium with uniform carrier densities, between
faces that are mirrors to air (planar) or ideal Lambertian (diffuse), with the absorption and refractive index of Green
2022 where the paper used Schinke 2015; f is tabulated against Δn, from 10¹² to 10¹⁹ cm⁻³. Its temperatures are those
of the paper's figures, 250 to 350 K: outside them it warns ({ref}`L63 <limit-l63>`).

**When it applies.** `photon_recycling` set, with `radiative` on.

**Why.** Both are models of a planar slab with idealised faces ({doc}`modelling/temperature_models`). A real cell has
coatings, metal and textures between the two ideals, and carrier densities that vary with depth.

**How large the error is.** Not known against real faces. Between the two ideals: f = 0.560 (diffuse) and 0.904 (planar)
at 180 µm, 300 K and 10¹⁶ cm⁻³ holes. Fell's model agrees with Niewelt's fits at 300 K to 0.0048 and its planar form with
a ray tracer to 0.0003.

**What to do.** Bound the effect with the two forms; it acts on the radiative recombination only, which is small in
most cells (on the PERC 2D example V_oc moves by 0.06 mV diffuse and 0.10 mV planar with Fell's options).

**Since.** 3.0.0.

## Reverse bias

Contact-mode solves below 0 V put the junctions of the cell into reverse bias with the default numerics, in every
solver of the engine and with every option ({doc}`modelling/reverse_bias`). Three of the four entries of this section
are lifted; breakdown is not modelled (L79).

(limit-l77)=
### L77. Reverse bias with options that keep the old surface unknown

*Lifted in 3.0.0: every option now reaches reverse bias (contact laws, the minority-carrier path of a Schottky contact,
vertical skin resistance, resistive metal, bulk defects).*

**What happens (before).** With one of these options a contact-mode solve below 0 V kept the Newton stage's unknown
ln Γ: the junctions stayed at 0 V or above, the current returned was that of short circuit, and an `OuterNewtonWarning`
named this entry. On the PERC 2D example with its point defect switched on, the solve at −0.5 V returned 39.4075 mA/cm²,
against 39.4088 mA/cm² at 0 V.

**When it applied.** Contact laws (MIS, contact resistance, transport-layer stacks), the minority-carrier path of a
Schottky contact, vertical skin resistance, resistive metal in the unit cell, bulk defects.

**Why.** The laws of these options took the junction voltage or the densities from Γ. They now take them from the state
of the reverse-bias unknown: the contact laws act on the quasi-Fermi potentials, which that state gives; the
minority-carrier path takes the solver's own potentials (before, PC3D's floored potentials made its reverse current
come out too low); the terms of skin resistance and metal divide by the state's densities; the bulk-defect states
start below equilibrium ({doc}`modelling/reverse_bias`).

**How large the error is (now).** On a cell made from PERC 2D with ideal surfaces (J01 = 5 fA/cm² on both faces, no
J02), the dark current at −0.05, −0.2 and −1 V equals −J₀ expm1(V/V_t), with J₀ from the current at +0.05 V, within
5.6 × 10⁻¹¹ (MIS), 5.0 × 10⁻¹¹ (contact resistance), 4.9 × 10⁻¹¹ (transport-layer stack), 3.1 × 10⁻¹⁰ (minority path),
5.1 × 10⁻¹¹ (skin resistance) and 5.0 × 10⁻¹¹ (metal). Each of these options at a vanishing strength equals the cell
without it within 2.2 × 10⁻¹⁶ (the minority path: exactly). Bulk defects add a generation of at most their saturation
current; a strong one pins the bulk at its node, and its generation is limited by transport: the example's point defect
(10⁻⁹ A) generates 6 × 10⁻⁷ of its saturation current at −1 and −2 V, the same defect at 10⁻⁹ of its strength 0.75
of it at −2 V.
Solves at 0 V and above are unchanged, bit for bit.

**What to do.** Nothing. The code still has the fallback and its warning, for an option added later without a
reverse-bias form; no option of the engine reaches it.

**Since.** Stated and lifted within 3.0.0.

(limit-l78)=
### L78. No thermal generation below equilibrium with the newer bulk models

*Lifted in 3.0.0: in a reverse-bias solve the bulk models are taken at every Γ.*

**What happens (before).** With a bulk model of `Physics` that replaces PC3D's bulk law, the bulk rate was zero where
Γ ≤ 0, so below a junction in reverse bias the base's thermal generation was missing and the dark current in reverse
was that of the surfaces alone.

**When it applied.** Solves below 0 V of devices with the newer bulk models ({doc}`modelling/silicon_models`, for
example `Physics.modern()`).

**Why.** These models took the rate from max(Γ, 0). In a reverse-bias solve they are now evaluated at every Γ, with the
densities kept above 10⁻³⁰ of their equilibrium values; a lifetime table gives Γ/τ with τ at its lowest injection.

**How large the error is (now).** The uniform cell above with `Physics.modern()`: the dark current at −0.05, −0.2 and
−1 V equals −J₀ expm1(V/V_t) within 2.5 × 10⁻¹⁰ (J₀ = 2.3763 × 10⁻¹³ A/cm²); before, it was 4.2 % of J₀ (9.99 × 10⁻¹⁵
A/cm²). The rate at Γ > 0 is unchanged, bit for bit.

**What to do.** Nothing.

**Since.** Stated and lifted within 3.0.0.

(limit-l79)=
### L79. No breakdown, tunnelling or avalanche

**What happens.** The reverse current grows only through shunts and the saturation currents. No junction breaks down, at
any voltage, in the silicon engine or in the perovskite stack.

**When it applies.** Every solve below 0 V.

**Why.** The models have no field-driven generation. In the silicon engine the junctions are lumped into the surface laws
(J01, J02, G_sh) and the bulk is quasi-neutral ({ref}`L2 <limit-l2>`); the perovskite stack has no law of impact
ionisation or tunnelling.

**How large the error is.** Not quantified. It matters where the reverse voltage approaches the cell's breakdown voltage,
for example a silicon cell that limits the current of a tandem or a shaded cell in a module.

**What to do.** In a tandem, give the breakdown to the bottom curve: `BottomCurve(breakdown=, breakdown_exponent=)`,
Miller's factor ({doc}`perovskite/modelling/tandem`).

**Since.** 3.0.0 (stated; it was outside PC3D's scope before).

(limit-l80)=
### L80. Reverse bias outside the Newton stage of the Fourier solvers

*Lifted in 3.0.0: the 1D solver and the edge cells solve below 0 V with the same unknown.*

**What happens (before).** The reverse-bias unknown was part of the Newton stage of the 2D and 3D Fourier solvers only.
The 1D solver kept its junctions at 0 V (a front shunt of 0.1 mS/cm² carried 4 × 10⁻²¹ A/cm² where G_sh·abs(V) was
5 × 10⁻⁶ A/cm²), and the edge cells did not converge at −0.05 V.

**When it applied.** {mod}`picaflor.cell1d`, {mod}`picaflor.solver1d`, the edge cells ({mod}`picaflor.edge`,
{mod}`picaflor.edge3d`) and the edge tables and currents built from them, below 0 V.

**Why.** They have their own solvers. The 1D solver now takes the unknown ln(n_min/n_min,0) at its two surface nodes
and leaves its bulk unclipped; the edge cells take it at every node ({doc}`modelling/reverse_bias`). Each has a class
attribute `reverse_bias` (True; False gives the old behaviour). `Numerics.legacy()` is PC3D's iteration by definition
and returns the short-circuit state below 0 V.

**How large the error is (now).** The 1D cell with the shunt: the dark current equals −G_sh·abs(V) − J₀ expm1(V/V_t)
within 3.1 × 10⁻⁶ at −0.1, −0.5, −1.2 and −5 V; the 2D edge cell of TOPCon 2D with the same shunt carries G_sh·abs(V)
times its front width within 1.1 × 10⁻⁵. The dark current of the 1D cell and of the edge cells (with and without the
recombining wall) follows the diode within 1.1 × 10⁻⁹. Solves at 0 V and above are unchanged, bit for bit.

**What to do.** Nothing.

**Since.** Stated and lifted within 3.0.0.

## Spectrum tables

(limit-l81)=
### L81. Incident power of a spectrum table

*Lifted in 3.0.0: the efficiency is referred to the power of the whole spectrum the table was cut from.*

**What happens (before).** The efficiency of a light I–V was referred to the sum of the spectrum table's power column,
as in PC3D. A table that covered part of a spectrum referred the efficiency to that part:
`PC3DDevice.with_spectrum("AM1.5G", step=5)` covers 300 to 1200 nm, and the PERC 2D example gave 24.79 % where the
table over 280 to 4000 nm gave 20.72 %.

**When it applied.** Spectrum tables that do not cover the light falling on the cell.

**Why.** The table holds only the light it lists. A device now carries the power of its light as
`PC3DDevice.incident_power` (W/m² of one sun), set by `with_spectrum` from the named spectrum (the global spectrum at
the 1000 W/m² of standard test conditions, the direct one at 900 W/m², the extraterrestrial one at its integral) or
from a {class}`~picaflor.data.SpectrumTable` ({func}`~picaflor.data.spectrum_table`: the integral of the irradiance given);
the efficiency uses it in place of the table's sum ({doc}`modelling/spectra`). Without it (PC3D's files and tables)
the rule is PC3D's.

**How large the error is (now).** PERC 2D, global spectrum in 5 nm bins: 20.71917 % from 300 to 1200 nm and
20.72308 % from 280 to 4000 nm; the difference is the generation of the light outside 300 to 1200 nm. The incident
power is 1000 W/m² for any bins and range within 10⁻¹². Devices without the field are unchanged, bit for bit.

**What to do.** Nothing. For a table of one's own that covers part of its light, give its power:
`with_spectrum(table, incident_power=…)` or `spectrum_table(…, incident_power=…)`.

**Since.** Stated and lifted within 3.0.0.

(limit-l82)=
### L82. Device files keep 60 rows of the spectrum table

*Lifted in 3.0.0: a device file reads back a spectrum table of any length.*

**What happens (before).** {func}`~picaflor.device.save_pc3d_file` wrote every row of the spectrum table, but
{func}`~picaflor.device.load_pc3d_file` read the first 60 rows, without a message: a table of 180 rows came back with 60,
ending at 597.5 nm.

**When it applied.** Device files of devices whose table has more than 60 rows ({doc}`modelling/spectra`).

**Why.** PC3D's files and sheet hold 60 rows of four columns, and the reader kept that size. It now reads as many rows
as the key holds (at least 60); a file of PC3D reads as before. What PC3D itself does with a longer table was not tried.

**How large the error is (now).** Tables of 61, 180 and 744 rows are read back equal, value for value, with their
incident power, and the short-circuit current of the device read back equals that of the device saved, bit for bit.

**What to do.** Nothing.

**Since.** Stated and lifted within 3.0.0.

## picaflor-s

The limitations of picaflor-s, the surface add-on, are numbered LS1, LS2, … on {doc}`picaflor_s/limits`.

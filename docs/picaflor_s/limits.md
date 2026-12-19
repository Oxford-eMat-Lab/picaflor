# Limits

picaflor-s 2.0 has PC3S v1.0's physics, with opt-in additions. This page is the register of its limitations, numbered LS1,
LS2, …; the numbers never change and are never reused, and a limitation that a later version lifts keeps its entry,
marked as lifted. The limitations of the cell simulator are numbered L1, L2, … on {doc}`../limits`.

Each entry says what happens, when it applies, why, how large the error is, what to do, and since which version it is
stated. A warning of picaflor-s that comes from one of them ends with "See limitation LS14 on the picaflor-s Limits page of the
picaflor manual." and carries the number as its attribute `limit`; the register as data is {data}`picaflor_s.limits.LIMITS`.

| No. | Limitation | Message that names it |
|---|---|---|
| {ref}`LS1 <limit-ls1>` | Simple band-gap narrowing by default | |
| {ref}`LS2 <limit-ls2>` | Constant Auger coefficients | |
| {ref}`LS3 <limit-ls3>` | One SRH lifetime outside defects | |
| {ref}`LS4 <limit-ls4>` | Mid-gap surface recombination | |
| {ref}`LS5 <limit-ls5>` | No heterointerfaces, tunnelling or thermionic emission | |
| {ref}`LS6 <limit-ls6>` | No radiative recombination | |
| {ref}`LS7 <limit-ls7>` | Front optics with two facet bounces | |
| {ref}`LS8 <limit-ls8>` | Mobility without a field dependence | |
| {ref}`LS9 <limit-ls9>` | Fermi–Dirac statistics and incomplete ionisation | |
| {ref}`LS10 <limit-ls10>` | Schenk narrowing with Boltzmann statistics | `SchenkBoltzmannWarning` |
| {ref}`LS11 <limit-ls11>` | Grid error | |
| {ref}`LS12 <limit-ls12>` | One period of an ideal texture | |
| {ref}`LS13 <limit-ls13>` | Convergence of PC3S's relaxation | |
| {ref}`LS14 <limit-ls14>` | Newton solve that falls back to the relaxation | `NewtonFallbackWarning` |
| {ref}`LS15 <limit-ls15>` | Run time of fine 3D grids | |
| {ref}`LS16 <limit-ls16>` | One surface region at a time | |
| {ref}`LS17 <limit-ls17>` | Temperature dependence | |
| {ref}`LS18 <limit-ls18>` | Published fits of n_i pinned at 25 °C | |
| {ref}`LS19 <limit-ls19>` | Auger laws from the local densities | |
| {ref}`LS20 <limit-ls20>` | Dopant-band ionisation | |
| {ref}`LS21 <limit-ls21>` | Free-carrier absorption with the region's mean densities | |

## Physics

(limit-ls1)=
### LS1. Simple band-gap narrowing by default

**What happens.** The default band-gap narrowing is PC3S's two-parameter model, V = slope·ln(N/onset) per band: an
apparent narrowing that already contains degeneracy.

**When it applies.** `bgn="PC3S"` (the default).

**Why.** PC3S's model, kept so that results equal PC3S's.

**How large the error is.** It sets n_ie in heavy doping, so it matters for the J01 of heavy diffusions; not quantified
here.

**What to do.** Schenk's model with Fermi–Dirac statistics is opt-in (`bgn="Schenk"`, LS9, LS10).

**Since.** 0.1.0 (PC3S's model).

(limit-ls2)=
### LS2. Constant Auger coefficients

**What happens.** The Auger coefficients C_p and C_n are constants: no injection or doping dependence, no Coulomb
enhancement.

**When it applies.** Every device; it matters for the J01 of lightly and moderately doped regions.

**Why.** PC3S's model.

**How large the error is.** Not quantified.

**What to do.** Use an Auger law with its enhancement factors, `auger_model` ({ref}`LS19 <limit-ls19>`).

**Since.** 0.1.0 (PC3S's model).

(limit-ls3)=
### LS3. One SRH lifetime outside defects

**What happens.** One τ_n, τ_p everywhere outside the defects; no doping-dependent SRH lifetime.

**When it applies.** Every device; it matters for emitter SRH.

**Why.** PC3S's model.

**How large the error is.** Not quantified.

**What to do.** Nothing within the model.

**Since.** 0.1.0 (PC3S's model).

(limit-ls4)=
### LS4. Mid-gap surface recombination

**What happens.** Surface recombination is SRH with one velocity S, equal for both carriers, at mid-gap: no S_n0/S_p0, no
trap distributions, no doping or injection dependence of S.

**When it applies.** Every device; it matters for surfaces under depletion or weak inversion.

**Why.** PC3S's model.

**How large the error is.** Not quantified.

**What to do.** Nothing within the model.

**Since.** 0.1.0 (PC3S's model).

(limit-ls5)=
### LS5. No heterointerfaces, tunnelling or thermionic emission

**What happens.** a-Si:H, poly-Si and oxides enter only as an equivalent S and Q_f.

**When it applies.** Heterojunction and passivating-contact surfaces.

**Why.** PC3S's model has a homogeneous semiconductor.

**How large the error is.** Not quantified.

**What to do.** Describe the contact in picaflor with its contact laws (MIS, MS, TLS; L17 on {doc}`../limits`).

**Since.** 0.1.0 (PC3S's model).

(limit-ls6)=
### LS6. No radiative recombination

**What happens.** No radiative recombination and no photon recycling.

**When it applies.** Every device; it matters for high-lifetime wafers.

**Why.** PC3S's model.

**How large the error is.** Not quantified.

**What to do.** picaflor's cell model has a radiative term (opt-in).

**Since.** 0.1.0 (PC3S's model).

(limit-ls7)=
### LS7. Front optics with two facet bounces

**What happens.** The optics are those of the front only, with at most two facet bounces; the coatings are flat layers on
each facet; no free-carrier absorption in silicon and no light from the rear.

**When it applies.** Every device; it matters for the infrared response.

**Why.** PC3S's ray model of the texture.

**How large the error is.** Not quantified.

**What to do.** Nothing within the model.

**Since.** 0.1.0 (PC3S's model).

(limit-ls8)=
### LS8. Mobility without a field dependence

**What happens.** PC3S's mobility is PC1D's, a function of the doping only. Klaassen's model, opt-in with
`mobility="Klaassen"`, adds the dependence on the carrier densities and the temperature ({doc}`modelling/materials`);
neither has a field dependence (velocity saturation).

**When it applies.** Every device; the field dependence matters at high fields.

**Why.** PC3S's model; Klaassen's model has no field term.

**How large the error is.** Not quantified.

**What to do.** Use Klaassen's model where carrier-carrier scattering matters.

**Since.** 0.1.0 (PC3S's model); Klaassen's model since 2.3.0.

(limit-ls9)=
### LS9. Fermi–Dirac statistics and incomplete ionisation

**What happens.** Carrier statistics are Boltzmann and the dopants fully ionised by default, so the carrier densities are
overestimated in degenerate silicon (doping above about 10¹⁹ to 10²⁰ cm⁻³: heavy emitters, poly-Si in-diffusions). The
opt-in Fermi–Dirac statistics and incomplete ionisation ({doc}`modelling/statistics`) have no Mott transition and overstate
the neutral fraction above about 10¹⁹ cm⁻³; N_c and N_v are inputs at the device temperature. The dopant-band model,
`ionization="altermatt2006"`, has the transition ({ref}`LS20 <limit-ls20>`).

**When it applies.** Heavily doped regions.

**Why.** PC3S's model is Boltzmann; the ionisation model is the simple one.

**How large the error is.** Not quantified.

**What to do.** Switch the statistics on for degenerate regions.

**Since.** 0.1.0 (Boltzmann); the opt-in statistics since 2.1.0.

(limit-ls10)=
### LS10. Schenk narrowing with Boltzmann statistics

**What happens.** Schenk's band-gap narrowing (`bgn="Schenk"`) is derived for degenerate statistics; with Boltzmann
statistics it issues a `SchenkBoltzmannWarning` (Boltzmann statistics with it counts the degeneracy in neither place). Its
apparent narrowing is 15 to 32 meV below the unified fit of Klaassen et al. at 10²⁰ cm⁻³, so the J01 of heavy emitters
is lower than with PC3S's narrowing. Band tails and the Mott transition are not in it, and the shift is a function of the
local state only, with no non-local screening. At extreme states the self-consistent narrowing has no solution; the
Newton solve then fails and falls back (LS14).

**When it applies.** `bgn="Schenk"`.

**Why.** Schenk's model as published (Schenk 1998).

**How large the error is.** 15 to 32 meV in the apparent narrowing at 10²⁰ cm⁻³, as above.

**What to do.** Use it with `statistics="Fermi-Dirac"`.

**Since.** 2.3.0.

## Numerics

(limit-ls11)=
### LS11. Grid error

**What happens.** Results depend on `resolution`, most where the doping and the conductivity change fast between nodes.

**When it applies.** Every solve.

**Why.** PC3S's finite-difference grid.

**How large the error is.** In the TOPCon-front tutorial ρsh is 94.9 Ω/sq at resolution 40, 99.6 at "Max" and about 109
extrapolated; the TOPCon-rear tutorial estimates the grid error of J01.

**What to do.** Always check two resolutions.

**Since.** 0.1.0 (PC3S's model).

(limit-ls12)=
### LS12. One period of an ideal texture

**What happens.** The texture is ideal: one period of a perfectly periodic texture with sharp tips and valleys, one facet
angle, no rounding and no size distribution. R_bulk includes the wafer part of the box.

**When it applies.** Every textured device.

**Why.** PC3S's geometry ({doc}`modelling/geometry`).

**How large the error is.** Not quantified; real random pyramids have a distribution of sizes and angles.

**What to do.** Nothing within the model.

**Since.** 0.1.0 (PC3S's model).

(limit-ls13)=
### LS13. Convergence of PC3S's relaxation

**What happens.** With `Numerics.legacy()` the relative goal (10⁻⁴) stops PC3S's relaxation before machine precision,
so results carry a convergence error controlled by the goal; the relaxation converges slowly at high resolution and stalls
in Floating mode, and its flat-band loop stops on a signed test. The Gamma-corrected currents amplify round-off
({doc}`modelling/fields`).

**When it applies.** `Numerics.legacy()`, and the solves that fall back to the relaxation (LS14).

**Why.** PC3S's iteration, kept for parity.

**How large the error is.** Up to a few per cent (0.1 % on PC3S's example, 1.4 % for the plane-defect case, 3 % for a
light Bipolar solve of an undiffused surface); Floating mode leaves the emitter's electron equation 0.2 to 0.5 %
unsatisfied.

**What to do.** Use the default Newton solver ({doc}`user_guide/numerics`).

**Since.** 0.1.0 (PC3S's iteration).

(limit-ls14)=
### LS14. Newton solve that falls back to the relaxation

**What happens.** If a Newton solve does not converge or fails, picaflor-s solves it again by PC3S's relaxation and issues a
`NewtonFallbackWarning`; the result then carries the relaxation's convergence error (LS13).

**When it applies.** The default numerics, at states where Newton's method fails (for example the extreme states of LS10).

**Why.** The relaxation is the fallback that always returns a result.

**How large the error is.** That of LS13 for the point concerned.

**What to do.** Check the point at another resolution or voltage.

**Since.** 2.0.0.

(limit-ls15)=
### LS15. Run time of fine 3D grids

**What happens.** Fine 3D grids are slow: about 20 s per solve at "Max" in 3D ({doc}`modelling/solver`), with the default
Newton solver and with the relaxation alike.

**When it applies.** 3D solves at high resolution.

**Why.** The number of unknowns.

**How large the error is.** None; only the time.

**What to do.** Use 1D or 2D where the texture allows it ({doc}`user_guide/numerics`).

**Since.** 0.1.0.

## Scope

(limit-ls16)=
### LS16. One surface region at a time

**What happens.** picaflor-s solves one surface region at a time. The rest of the cell (wafer, other surface, metal,
resistances) belongs in a cell simulator such as picaflor, which takes J01, J02, ρsh and T(λ) from picaflor-s.

**When it applies.** Always.

**Why.** PC3S's scope.

**How large the error is.** Not applicable.

**What to do.** Pass the results to picaflor ({doc}`user_guide/coupling`).

**Since.** 0.1.0.

(limit-ls17)=
### LS17. Temperature dependence

**What happens.** By default temperature changes V_t, n_i (PC3S's law through `ni25`) and the mobilities only; band-gap
narrowing, Auger coefficients, lifetimes, S, N_c, N_v and the optical tables are used as entered. The opt-in fits of n_i
and Auger laws follow the temperature ({ref}`LS18 <limit-ls18>`, {ref}`LS19 <limit-ls19>`), and
{meth}`~picaflor_s.device.PC3SDevice.with_temperature` converts N_c, N_v, the hole Auger coefficient, the lifetimes and the
absorption column by the ratio of their laws; S, the electron Auger coefficient, PC3S's narrowing and the coatings have
no law.

**When it applies.** Solves away from the temperature the inputs were entered for.

**Why.** PC3S's model; the conversions cover the inputs for which a source gives a law ({doc}`modelling/temperature`).

**How large the error is.** Not quantified.

**What to do.** Enter S and the coatings for the temperature; use the options and `with_temperature` for the rest.

**Since.** 0.1.0 (PC3S's model); the options since 3.0.0.

## Temperature and free-carrier absorption

(limit-ls18)=
### LS18. Published fits of n_i pinned at 25 °C

**What happens.** `ni_model` takes a published fit of n_i(T) and pins it to `ni25` at 25 °C by a rigid offset of the
gap. Each fit holds over the range its paper states (Sproul and Green 1991: 275 to 375 K; Misiakos and Tsamakis 1993: 78
to 340 K; Sproul and Green 1993: 77 to 400 K; Trupke et al. 2003: 77 to 300 K); picaflor-s does not warn outside it.

**When it applies.** `ni_model` other than `"PC3S"`, away from the range.

**Why.** picaflor-s has no range warning of its own.

**How large the error is.** Not known outside the range; inside, each fit is within about 1 % of the values of its paper.

**What to do.** Keep the temperature within the range of the fit.

**Since.** 3.0.0.

(limit-ls19)=
### LS19. Auger laws from the local densities

**What happens.** `auger_model` evaluates an Auger law at the device temperature from the local densities. Niewelt 2022
is a fit at 300 K; Black 2026 holds from 117 to 463 K, Altermatt 1997 from 70 to 400 K and is fitted to low-injection
lifetimes, with no high-injection term. picaflor-s does not warn outside a range. The laws were fitted to wafer lifetimes,
not to the heavily doped regions picaflor-s often solves.

**When it applies.** `auger_model` other than `"constant"`.

**Why.** The laws are those of the sources ({doc}`modelling/temperature`).

**How large the error is.** Not quantified in heavy doping; on the default emitter the laws differ from each other by
about 10 %.

**What to do.** Compare laws to bound the effect on J01.

**Since.** 3.0.0.

(limit-ls20)=
### LS20. Dopant-band ionisation

**What happens.** `ionization="altermatt2006"` has parameters for phosphorus and arsenic donors and boron and aluminium
acceptors; one donor and one acceptor species per device. It needs `nc` and `nv`, which are inputs at the device
temperature (or converted by `with_temperature(dos=...)`).

**When it applies.** `ionization="altermatt2006"`.

**Why.** The sources give these four dopants ({doc}`modelling/temperature`).

**How large the error is.** Not quantified; on the default emitter the recombination at 0.5 V is 0.983 of that with full
ionisation.

**What to do.** Use the dopant of the region; set `nc`, `nv` for its temperature.

**Since.** 3.0.0.

(limit-ls21)=
### LS21. Free-carrier absorption with the region's mean densities

**What happens.** `fca_model` absorbs the light with the free carriers at their mean density over the silicon of the box,
not with the local density; the absorption in a thin heavy layer is spread over the box. The cross-sections and their
temperature law are those of the silicon engine, with its limits (L66 on {doc}`../limits`).

**When it applies.** `fca_model` other than `"none"`, illuminated solves.

**Why.** PC3S's rays have one absorption coefficient per wavelength.

**How large the error is.** Not quantified; the generation of the planar default emitter falls by 0.03 % with the
option.

**What to do.** For the loss in a wafer cell, pass the region's free carriers to picaflor (`free_carriers()`), where they
absorb at every crossing of the light.

**Since.** 3.0.0.

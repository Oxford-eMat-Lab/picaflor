# Temperature and free-carrier options

The options of {class}`~picaflor.physics.Physics` for the temperature dependence of the silicon models and for
free-carrier absorption, by quantity, with their allowed values and defaults; then the defect library, the
metals of a full cell and the temperature ranges of the sources. Every option is off at its default, where
picaflor is PC3D. The other fields of `Physics` are on {doc}`physics_parameters`. The models are described on
{doc}`../modelling/temperature_models`, {doc}`../modelling/temperature_device` and
{doc}`../modelling/free_carrier_absorption`. Generated from the code.

## Band gap and densities of states

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `eg_model` | `"passler2002"`, `"sentaurus"`, `"green1990"` | `"passler2002"` |  | band gap E_g(T) where the engine needs one: Pässler 2002 (Couderc's parameters), the Sentaurus form E_g0 + δE_g0 − αT²/(T + β), Green 1990's three ranges |
| `dos_model` | `"none"`, `"sentaurus_formula1"`, `"sentaurus_formula2"`, `"green1990"` | `"none"` |  | densities of states N_c(T), N_v(T): none, Sentaurus Formula 1 (masses that follow the gap) or 2 (T^3/2), Green 1990 |

## Intrinsic density

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `ni_model` | `"input"`, `"couderc2014"`, `"dos"`, `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"` | `"input"` | `"couderc2014"` | n_i,0(T): the device's `ni`, Couderc 2014, from the densities of states and the gap, or a published fit |
| `ni_300` |  | `0` | `9.65e9` | > 0: the n_i model is pinned to this value at 300 K by a rigid offset of the gap (cm⁻³); needs a model other than `"input"` |

## Band-gap narrowing

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `bgn` | `"none"`, `"schenk1998"`, `"bennett_wilson"`, `"slotboom"`, `"old_slotboom"`, `"del_alamo"`, `"jain_roulston"` | `"none"` | `"schenk1998"` | band-gap narrowing: Schenk 1998 (injection-dependent) or a doping-only fit at 300 K |
| `bgn_scale` |  | `1` |  | multiplies ΔE_g (tests) |

## Dopant ionisation

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `ionisation` | `"complete"`, `"fixed_level"`, `"altermatt2006"` | `"complete"` |  | complete ionisation, the fixed-level model or the dopant-band model of Altermatt 2006; needs `dos_model` and `dopant` |
| `dopant` | `""`, `"B"`, `"Al"`, `"In"`, `"P"`, `"As"`, `"Sb"` | `""` |  | the species of the bulk dopant, for the ionisation models (and the University of Bologna mobility) |

## Mobility

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `mobility` | `"pc3d"`, `"klaassen1992"`, `"pc3d_variable_path"`, `"klaassen1992_arsenic"`, `"lattice"`, `"masetti1983"`, `"arora1982"`, `"reggiani2002"`, `"dorkel1981"`, `"mnatsakanov2004"` | `"pc3d"` | `"klaassen1992"` | PC3D's constant D, Klaassen 1992 (and its arsenic set), the doping-only models (Mnatsakanov 2004 among them), Dorkel–Leturcq 1981; `"pc3d_variable_path"` routes the constant D through the variable-D equations (tests) |

## Radiative recombination and photon recycling

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `radiative` | `"off"`, `"altermatt2005"`, `"blow_constant"` | `"off"` | `"altermatt2005"` | radiative recombination: none, B_low B_rel (np − n_i,eff²), or B_low (np − n_i,eff²) |
| `b_low` | `"trupke2003_300K"`, `"trupke2003_fit"`, `"nguyen2014"` | `"trupke2003_300K"` | `"nguyen2014"` | the low-injection radiative coefficient: Trupke 2003 at 300 K, Trupke's fit (77 to 300 K), Nguyen 2014 (90 to 363 K) |
| `b_scale` |  | `1` |  | multiplies B (tests) |
| `photon_recycling` | `"none"`, `"niewelt2022_planar"`, `"niewelt2022_diffuse"`, `"fell2021_planar"`, `"fell2021_diffuse"` | `"none"` |  | the radiative rate times 1 − f: Niewelt 2022's fits of the wafer thickness (300 K), or Fell 2021's model of the thickness, temperature and carrier densities; planar or textured faces; needs `radiative` |

## Auger recombination

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `intrinsic` | `"pc3d"`, `"niewelt2022"`, `"black2026"`, `"sentaurus"`, `"richter2012"`, `"kerr2002"`, `"altermatt1997"` | `"pc3d"` | `"black2026"` | Auger recombination: PC3D's single coefficient or a published law |
| `niewelt_params` |  | `()` |  | overrides of Niewelt's parameters, `(("ceeh", value), ...)` (tests) |

## SRH recombination against temperature

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `srh_tau_law` | `"none"`, `"power"`, `"exp"`, `"multiphonon"` | `"none"` |  | the device's SRH lifetimes, its `srh_levels` and the boron–oxygen level against temperature; the values entered are those at 300 K |
| `srh_tau_coeff` |  | `0` |  | the coefficient c of the law (for `"multiphonon"` the capture barrier in eV); no default value applies, give your own |
| `srh_defects` |  | `()` |  | metal impurities and chromium from the defect library below, `((name, N_t), ...)`; needs `dos_model` |

## Statistics

Models: {doc}`../modelling/temperature_models`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `statistics` | `"boltzmann"`, `"fermi_dirac"` | `"boltzmann"` |  | Boltzmann, or Fermi–Dirac in the quasi-neutral bulk; needs `dos_model` |

## Surfaces against temperature

Models: {doc}`../modelling/temperature_device`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `skin_tlaw` | `"none"`, `"nieff"` | `"none"` | `"nieff"` | `with_temperature`: J01 ∝ n_i,eff², J02 ∝ n_i,eff of these models (PC3D's temperature model disabled) |
| `skin_gamma` |  | `0` |  | with `skin_tlaw`: J01 also ∝ T^γ, J02 ∝ T^(γ/2) |
| `skin_ea` |  | `0` |  | with `skin_tlaw`: J01 also ∝ exp(−E_a/kT), J02 with half of it; eV |

## Absorption against temperature

Models: {doc}`../modelling/temperature_device`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `optics_tlaw` | `"none"`, `"eg_shift"`, `"green2022"` | `"none"` | `"green2022"` | `with_temperature`: the absorption column scaled with Green 2022's measured coefficients, or shifted rigidly with the gap of `eg_model` |

## Free-carrier absorption

Models: {doc}`../modelling/free_carrier_absorption`.

| field | values | default | in `temperature_set()` | meaning |
|---|---|---|---|---|
| `fca_model` | `"none"`, `"baker_finch2014"`, `"sturm_reaves1992"` | `"none"` |  | free-carrier absorption in the pass optics and Text-Z optics: Baker-Finch 2014 (heavily doped, 300 K) or Sturm and Reaves 1992 (∝ T λ²) |
| `fca_t_law` | `"linear"`, `"none"` | `"linear"` |  | Baker-Finch's fit times T/300 (an assumption), or at its 300 K values |
| `fca_front` |  | `()` |  | the heavily doped region at the front: `()`, sheet densities (N_e, N_h) in cm⁻², or profile rows (z µm, n, p cm⁻³) |
| `fca_rear` |  | `()` |  | the same at the rear (z from the rear surface) |
| `fca_front_by_sheet` |  | `()` |  | front regions with their own sheet densities: rows (sheet resistance in Ω/sq as in the surface tables, N_e, N_h in cm⁻²); the other regions take `fca_front`; not with Text-Z |
| `fca_rear_by_sheet` |  | `()` |  | the same at the rear |
| `fca_bulk` |  | `True` |  | the bulk's own carriers absorb: equilibrium densities plus `fca_dn` |
| `fca_dn` |  | `0` |  | excess density of the bulk for its absorption, cm⁻³ (`tmodels.fca_coupled_solve` takes it from the solution) |

## The preset

`Physics.temperature_set(**overrides)` sets the fields marked in the column above. With `dopant` given
(`"B"`, `"P"`, `"As"` or `"Al"`) and no `ionisation` among the overrides it also sets
`ionisation="altermatt2006"` and `dos_model="sentaurus_formula1"`.

## Defect library

`srh_defects = ((name, N_t), ...)`, N_t in cm⁻³; {data}`picaflor.tmodels.DEFECTS`. Cross-sections at
300 K; law of both cross-sections against temperature; v₃₀₀ the thermal velocity at 300 K that the source
used (the velocity is ∝ T^0.5).

| name | level | σ_n (cm²) | σ_p (cm²) | law | v₃₀₀ (cm/s) | source |
|---|---|---|---|---|---|---|
| `"Ti"` | E_v + 0.289 eV | 2.3e-15 | 1.9e-16 | σ ∝ T^-1.6 | 1e7 | Rein 2005, Table 6.1 |
| `"Mo"` | E_v + 0.317 eV | 7.8e-15 | 6e-16 | σ ∝ T^-1.6 | 1e7 | Rein 2005, Table 6.1 |
| `"Fe_i"` | E_v + 0.394 eV | 3.6e-15 | 7e-17 | σ ∝ exp(−0.024 eV/kT) | 1e7 | Rein 2005, Table 6.1 |
| `"FeB"` | E_c − 0.26 eV | 2.5e-15 | 5.5e-15 | none | 1e7 | Rein 2005, Table 6.1 |
| `"Ni_p"` | E_c − 0.4 eV | 5.6e-17 | 8e-17 | σ ∝ T^-2.4 | 1e7 | Rein 2005, Table 6.1 |
| `"Ni_n"` | E_v + 0.189 eV | 4e-12 | 1.1e-15 | σ ∝ T^-2.5 | 1e7 | Rein 2005, Table 6.1 |
| `"Cr_i"` | E_c − 0.24 eV | 2.4e-14 | 8e-15 | none | 1.1e7 | Sun et al. 2014, Table II |
| `"CrB"` | E_v + 0.27 eV | 3.8e-14 | 7e-15 | none | 1.1e7 | Sun et al. 2014, Table II |
| `"Cr_i_schmidt2007"` | E_c − 0.24 eV | 2e-14 | 4e-15 | none | 1.1e7 | Schmidt et al. 2007 |
| `"CrB_schmidt2007"` | E_v + 0.28 eV | 5e-15 | 1e-14 | none | 1.1e7 | Schmidt et al. 2007 |

## Metals of a full cell

`tcr` of {func}`picaflor.tmodels.fullcell_case_at_temperature`; {data}`picaflor.tmodels.TCR`, temperature
coefficients of resistance at 20 °C (handbook values of the bulk metals).

| metal | α (1/K) |
|---|---|
| `"Ag"` | 0.0038 |
| `"Cu"` | 0.0039 |
| `"Al"` | 0.0043 |

## Temperature ranges

{data}`picaflor.tmodels.RANGES`: the range each source states, in K. A model used outside it gives a
{class}`~picaflor.robust.ModelRangeWarning` ({ref}`L63 <limit-l63>`). `None`: no range stated, no warning.
`green1990_eg` is Green's band gap, `green1990` his densities of states.

| model | range (K) |
|---|---|
| `"green1990_eg"` | 0 to 415 |
| `"green1990"` | 200 to 500 |
| `"sproul1991"` | 275 to 375 |
| `"misiakos1993"` | 78 to 340 |
| `"sproul1993"` | 77 to 400 |
| `"trupke2003"` | 77 to 300 |
| `"richter2012"` | 290 to 310 |
| `"kerr2002"` | 290 to 310 |
| `"altermatt1997"` | 70 to 400 |
| `"nguyen2014"` | 90 to 363 |
| `"black2026"` | 117 to 463 |
| `"niewelt2022"` | 290 to 310 |
| `"reggiani2002"` | 298.15 to 973.15 |
| `"dorkel1981"` | 200 to 600 |
| `"mnatsakanov2004"` | 50 to 1000 |
| `"fell2021"` | 250 to 350 |
| `"trupke2003_fit"` | 77 to 300 |
| `"trupke2003_300K"` | 290 to 310 |
| `"bennett_wilson"` | 290 to 310 |
| `"slotboom"` | 290 to 310 |
| `"old_slotboom"` | 290 to 310 |
| `"del_alamo"` | 290 to 310 |
| `"jain_roulston"` | 290 to 310 |
| `"masetti1983"` | None |
| `"arora1982"` | None |

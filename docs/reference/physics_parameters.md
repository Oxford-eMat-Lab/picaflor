# Physics options

Every field of {class}`picaflor.physics.Physics`, picaflor 1.0's opt-in physics switches. A field at its default is "off":
`Physics()` is PC3D v1.7 exactly. Non-default fields are saved in the device file as `picaflor.Physics.<field>=<value>`
lines, which PC3D ignores.

Construct with keywords, `Physics.modern(**overrides)`, `Physics.temperature_set(**overrides)` or
`Physics.quokka3_free(skin_nieff, **overrides)`. Derive
variants with `physics.with_(field=value)`. `check()` validates the values (the constructors and `with_` call it).

## Bulk models ({doc}`../modelling/silicon_models`)

| field | default | values | meaning |
|---|---|---|---|
| `mode` | `"pc3d_v1.7"` | `"pc3d_v1.7"` | the base model; the only value |
| `radiative` | `"off"` | `"off"`, `"altermatt2005"`, `"blow_constant"` | radiative recombination: none; B_low·B_rel(n, p, T)·(np − n_i,eff²); B_low·(np − n_i,eff²) |
| `b_low` | `"trupke2003_300K"` | `"trupke2003_300K"`, `"trupke2003_fit"`, `"nguyen2014"` | B_low = 4.73 × 10⁻¹⁵ cm³/s, Trupke's temperature fit, or Nguyen 2014 ({doc}`temperature_options`) |
| `b_scale` | 1.0 | ≥ 0 | multiplies B (a photon-recycling factor of your own; or use `photon_recycling`, {doc}`temperature_options`) |
| `intrinsic` | `"pc3d"` | `"pc3d"`, `"niewelt2022"`, `"black2026"`, `"sentaurus"`, `"richter2012"`, `"kerr2002"`, `"altermatt1997"` | Auger: PC3D's single C_a, Niewelt 2022, or a law of {doc}`temperature_options` |
| `niewelt_params` | `()` | `(("ceeh", value), ...)` | overrides of Niewelt's parameters (`ceeh`, `cehh`, `geeh_max`, `gehh_max`, `n_ref`, `alpha`) |
| `mobility` | `"pc3d"` | `"pc3d"`, `"klaassen1992"`, `"pc3d_variable_path"`, `"klaassen1992_arsenic"`, `"lattice"`, `"masetti1983"`, `"arora1982"`, `"reggiani2002"`, `"dorkel1981"`, `"mnatsakanov2004"` | constant D (PC3D), Klaassen D(Γ); `"pc3d_variable_path"` routes constant D through the variable-D equations (tests); the others on {doc}`temperature_options` |
| `bgn` | `"none"` | `"none"`, `"schenk1998"`, `"bennett_wilson"`, `"slotboom"`, `"old_slotboom"`, `"del_alamo"`, `"jain_roulston"` | band-gap narrowing: Schenk (injection-dependent n_i,eff) or a doping-only fit ({doc}`temperature_options`) |
| `bgn_scale` | 1.0 | any | multiplies ΔE_g (tests) |
| `ni_model` | `"input"` | `"input"`, `"couderc2014"`, `"dos"`, `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"` | n_i,0: the device's `ni`, Couderc 2014 at the device temperature, or a model of {doc}`temperature_options` |

The options of the temperature-dependent models (band gap, densities of states, ionisation, the laws of the
lifetimes, the defect library, statistics, the surfaces and the absorption against temperature) and of free-carrier
absorption are on {doc}`temperature_options`.

## Bulk SRH, boron–oxygen and lifetime curves ({ref}`srh-levels`)

| field | default | unit | meaning |
|---|---|---|---|
| `srh_levels` | `()` | ((E_t − E_i eV, τ_n0 s, τ_p0 s), ...) | defect levels added to the bulk; E_t − E_i in [−1, 1] eV, τ > 0 |
| `srh_device` | True | | keep the device's own mid-gap SRH (its τ_n, τ_p) |
| `bo_defect` | `()` | (O_i cm⁻³, m, f_deact) | the boron–oxygen level of Altermatt 2011 Eq. (9); p-type only; 0 ≤ f_deact ≤ 1 |
| `bulk_tau_table` | `()` | ((Δn cm⁻³, τ s), ...) | lifetime curve, R = Δn/τ(Δn); Δn > 0 strictly increasing, τ > 0 |
| `bulk_tau_kind` | `"total"` | `"total"`, `"extrinsic"` | the table is the whole bulk recombination, or is added to it |

## Skin laws ({doc}`../modelling/skins`)

| field | default | unit | meaning |
|---|---|---|---|
| `skin_nieff` | 0.0 | cm⁻³ | > 0: skin J0/J02/Gsh laws use np/skin_nieff² (Quokka3's 'user-const' SkinJ0nieff); 0: the local n_i,eff (n_i without BGN) |
| `skin_j0_front` | `()` | ((x, F), ...) | J01 of the selected front nodes × F(x); x strictly increasing, F ≥ 0 |
| `skin_j0_rear` | `()` | ((x, F), ...) | the same for the rear |
| `skin_j0_x` | `"dn"` | `"dn"`, `"v"` | x is Δn at the skin (cm⁻³, > 0; F linear in ln Δn) or the local splitting (V; F linear in V) |
| `skin_j0_apply` | `"passivated"` | `"passivated"`, `"all"` | the nodes the tables act on: without a contact, or all |
| `skin_srh_front` | `()` | (S_n0, S_p0), cm/s | mid-gap surface SRH added on the selected front nodes |
| `skin_srh_rear` | `()` | (S_n0, S_p0), cm/s | the same for the rear |
| `skin_charge_front` | 0.0 | cm⁻² (units of q, signed) | Fixed charge over the front surface SRH (needs `skin_srh_front`); 0 = off ({ref}`skin-fixed-charge`) |
| `skin_charge_rear` | 0.0 | cm⁻² | the same for the rear |
| `skin_charge_eps_r` | 11.9 | — | relative permittivity of silicon in the fixed-charge law's Gauss's law |

## Contact laws ({doc}`../modelling/contacts`)

| field | default | unit | meaning |
|---|---|---|---|
| `mis_front` | `()` | (φ_B eV, P_t, A* A/(cm²K²), ρ_par Ω·cm²) | an MIS element at every front contact node; 0 < P_t ≤ 1, A* > 0, ρ_par ≥ 0 (0 = no parallel path) |
| `mis_rear` | `()` | as above | the same for the rear |
| `contact_rv_front` | 0.0 | Ω·cm² | vertical resistance in series under every front contact |
| `contact_rv_rear` | 0.0 | Ω·cm² | the same for the rear |
| `ms_front` | `()` | (φ_B eV, A*_maj, A*_min A/(cm²K²)) | a metal–semiconductor contact at every front contact: thermionic emission over φ_B for the collected carriers, over E_g − φ_B for the minority carriers (A*_min = 0: no minority path); A*_maj > 0; not with `mis_front` |
| `ms_rear` | `()` | as above | the same for the rear |
| `ms_image_front` | `()` | (N cm⁻³, ψ_bi V[, ε_r]) | image-force lowering of the front MS barrier (N = 0: none; ε_r default 11.9); needs `ms_front` |
| `ms_image_rear` | `()` | as above | the same for the rear |
| `skin_rv_front` | 0.0 | Ω·cm² | vertical resistance between the bulk and the front skin at every node with a conducting skin ({ref}`skin-vertical-resistance`); not with `mis_front`/`ms_front` |
| `skin_rv_rear` | 0.0 | Ω·cm² | the same for the rear |
| `metal_front` | 0.0 | Ω/sq | sheet resistance of the resistive metal on the front contact nodes ({ref}`unit-cell-metal`); 0 = equipotential metal |
| `metal_rear` | 0.0 | Ω/sq | the same for the rear |
| `metal_links_front` | `"x"` | `"x"`, `"y"`, `"xy"` | metal lines along x or y, or a sheet |
| `metal_links_rear` | `"x"` | as above | the same for the rear |
| `metal_pad_front` | `"x0"` | `"x0"`, `"x1"`, `"y0"`, `"y1"`, `"a/b"` | pad edge (a/b: holes/electrons) |
| `metal_pad_rear` | `"x0"` | as above | the same for the rear |
| `tls_front` | `()` | (φ_B,el eV, A*_el, A*_hol A/(cm² K²), Δ_el eV, Δ_hol eV) | transport-layer selective contacts on the front ({ref}`tls-contacts`); not with MIS, MS, `skin_rv_front` or `metal_front` |
| `tls_rear` | `()` | as above | the same for the rear |
| `tls_n_front` | `()` | as `tls_front` | the stack of the front's electron contacts; `tls_front` then serves its hole contacts only (needs `tls_front`) |
| `tls_n_rear` | `()` | as above | the same for the rear |

Richardson constants for silicon: A* = 112 A/(cm² K²) for electrons, 32 A/(cm² K²) for holes.

## Presets

| preset | fields |
|---|---|
| `Physics()` | PC3D v1.7 |
| `Physics.modern()` | `radiative="altermatt2005"`, `intrinsic="niewelt2022"`, `mobility="klaassen1992"`, `bgn="schenk1998"`, `ni_model="couderc2014"` |
| `Physics.temperature_set()` | `radiative="altermatt2005"`, `b_low="nguyen2014"`, `intrinsic="black2026"`, `mobility="klaassen1992"`, `bgn="schenk1998"`, `ni_model="couderc2014"`, `ni_300=9.65e9`, `skin_tlaw="nieff"`, `optics_tlaw="green2022"`; with `dopant` also `ionisation="altermatt2006"`, `dos_model="sentaurus_formula1"` ({doc}`temperature_options`) |
| `Physics.quokka3_free(skin_nieff)` | `radiative="blow_constant"`, `intrinsic="niewelt2022"`, `mobility="klaassen1992"`, `bgn="schenk1998"`, `ni_model="couderc2014"`, `skin_nieff=skin_nieff` |

## Properties

| property | meaning |
|---|---|
| `is_default` | every field at its default |
| `bulk_is_default` | every field except the skin and contact laws at its default (no bulk models) |
| `has_skin_laws` | a J0 table or a surface SRH law is set |
| `has_contact_laws` | an MIS or MS contact or a vertical resistance is set |

## Other device fields added in v1.0

| field of `PC3DDevice` | meaning |
|---|---|
| `physics` | the options above |
| `user_generation` | a {class}`~picaflor.generation.UserGeneration` replacing the optics' G in electrical solves ({doc}`../modelling/generation`); saved as `picaflor.Generation.*` |
| `front_layout`, `rear_layout` | {class}`~picaflor.layout.SurfaceLayout` replacing the surface tables ({doc}`../modelling/layouts`); not saved in the file |

## `Simulation` options added since v1.0

| argument | default | meaning |
|---|---|---|
| `numerics` | `Numerics()` | how the equations are solved ({doc}`../user_guide/numerics`); `Numerics.legacy()` for PC3D's own numerics |
| `fast` | False | vectorised 2D/3D solvers, bit-identical to the standard ones (the default numerics use them in any case) |
| `max_iterations` | None | outer iteration cap (None = PC3D's 30) |

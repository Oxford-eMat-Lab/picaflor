# Free-carrier absorption

PC3D's optics count every absorbed photon as an electron–hole pair ({doc}`optics`). Free electrons and holes also
absorb, without generating a pair, mostly in the infrared and in heavily doped regions. With `Physics.fca_model` the
free carriers of the bulk and of the heavily doped regions at the faces absorb in PC3D's pass optics
({mod}`picaflor.lambertian`) and in Text-Z optics ({mod}`picaflor.textz`); the generation is reduced by what they take. With
the option off the optics are PC3D's, value for value.

## Cross-sections

The absorption coefficient of the free carriers is α_FCA = σ_n n + σ_p p, with cross-sections per carrier
({func}`~picaflor.tmodels.fca_cross_sections`, {func}`~picaflor.tmodels.alpha_fca`):

| `fca_model` | σ_n (cm²) | σ_p (cm²) | source and range |
|---|---|---|---|
| `"baker_finch2014"` | C_n λ^e_n | C_p λ^e_p | Baker-Finch et al. 2014, Eq. 9 and 10: heavily doped silicon (phosphorus-doped for electrons, boron-doped for holes), 1 to 1.5 µm, 10¹⁸ to 5 × 10²⁰ cm⁻³, 300 K |
| `"sturm_reaves1992"` | c_n T λ² | c_p T λ² | Sturm and Reaves 1992: lightly doped silicon and injected carriers |

| model | C_n or c_n | e_n | C_p or c_p | e_p | units |
|---|---|---|---|---|---|
| Baker-Finch 2014 | 1.68 × 10⁻⁶ | 2.88 | 1.82 × 10⁻⁹ | 2.18 | σ in cm², λ in cm (α in cm⁻¹ for N in cm⁻³) |
| Sturm and Reaves 1992 | 1.01 × 10⁻²⁰ | 2 | 0.51 × 10⁻²⁰ | 2 | σ in cm², T in K, λ in µm |

The sum of Sturm and Reaves's cross-sections at 1.06 µm is the law of Svantesson and Nilsson (1979),
(1.7 × 10⁻²⁰ cm²/K) T, measured from 195 to 372 K, split 2:1 between electrons and holes and extended with λ².

**Temperature.** Sturm and Reaves's law carries T. Baker-Finch's fit is at 300 K; `fca_t_law = "linear"` (default)
multiplies it by T/300, the law of the injected-carrier measurements applied to a fit of heavily doped layers. This joins
two studies and is an assumption; `fca_t_law = "none"` leaves the fit at its 300 K values. See
{ref}`L66 <limit-l66>`.

At 1200 nm and 300 K: σ_n = 8.58 × 10⁻¹⁸ and σ_p = 5.16 × 10⁻¹⁸ cm² (Baker-Finch), 4.36 × 10⁻¹⁸ and 2.20 × 10⁻¹⁸ cm²
(Sturm and Reaves); 10²⁰ cm⁻³ electrons absorb 858 cm⁻¹ (Baker-Finch).

The photon recycling of Fell et al. 2021 uses the same cross-sections for the light the wafer emits
({ref}`photon recycling <temperature-photon-recycling>`).

## Inputs

| field | default | meaning |
|---|---|---|
| `fca_model` | `"none"` | the cross-sections; `"none"` is PC3D's optics |
| `fca_t_law` | `"linear"` | Baker-Finch's fit times T/300, or `"none"` |
| `fca_front` | `()` | the heavily doped region at the front: `()` (none), its sheet densities (N_e, N_h) in cm⁻², or its depth profile, rows (z in µm from the surface, n, p in cm⁻³), z starting at 0 and increasing |
| `fca_rear` | `()` | the same at the rear, z from the rear surface |
| `fca_front_by_sheet` | `()` | front regions with their own sheet densities: rows (sheet resistance in Ω/sq, signed as in the surface tables, N_e, N_h in cm⁻²); the regions of the front whose sheet resistance equals a row's take that row, the others `fca_front` |
| `fca_rear_by_sheet` | `()` | the same at the rear |
| `fca_bulk` | True | the bulk's own carriers absorb: the equilibrium densities n₀, p₀ of the bulk models plus `fca_dn` |
| `fca_dn` | 0 | excess carrier density of the bulk for its absorption, cm⁻³ |

The options act on the optics only; they do not switch on the bulk models.
{meth}`PC3S.free_carriers <picaflor_s.solver.PC3S.free_carriers>` returns the sheet and, for a planar region, the profile of a
solved picaflor-s region in the form `fca_front` and `fca_rear` take ({doc}`../picaflor_s/modelling/temperature`).

## A crossing of a surface region

{func}`~picaflor.tmodels.fca_region_transmission` gives the fraction of the light that one crossing of a region leaves,
t_s for specular and t_d for Lambertian light.

**Sheet.** With τ = σ_n N_e + σ_p N_h:

$$t_s = e^{-\tau},\qquad t_d = e^{-g(\tau)\,\tau},\qquad g(\tau) = \frac{2 + x}{1 + x},\quad x = 0.935\,\tau^{0.67},$$

g being the mean path factor of PC3D's Lambertian optics (Basore's extension of Green's approximation;
{func}`~picaflor.tmodels.fca_path_factor`), 2 for a thin layer.

**Profile.** α_f(z) = σ_n n(z) + σ_p p(z), linear between the rows, and τ(z) = ∫₀^z α_f. The absorbed fraction is

$$1 - t_s = \int_0^d \alpha_f(z)\,e^{-\alpha z - \tau(z)}\,dz,$$

with α the band-to-band coefficient: the engine absorbs band-to-band light in its bulk from z = 0 with e^(−αz), so the
free carriers at depth z see what the band-to-band absorption and the carriers above have left. For Lambertian light α
and α_f are multiplied by g(τ(d)). The integral is a five-point Gauss–Legendre rule on pieces of optical thickness at
most 0.5. As α d → 0 it is the sheet; at α d = 5 on the profile of the checks it absorbs half as much. The profile
resolves the competition between the two absorptions inside the region; it does not place the generation there, which
the bulk of the engine still starts at the surface ({ref}`L67 <limit-l67>`).

## In the pass optics

PC3D's fluxes leaving the two faces (specular and Lambertian) and its reflections are kept
({mod}`picaflor.lambertian`). With the option on:

- a pass from one face to the other is attenuated by e^(−α_tot H) t_s,f t_s,r (specular) or by PC3D's Lambertian
  transport times t_d,f t_d,r, with α_tot = α + α_par and
  α_par = σ_n (n₀ + Δn) + σ_p (p₀ + Δn) for the bulk (Δn = `fca_dn`);
- the flux inside the bulk is the departing flux times the crossing of the region it leaves, so the entering light
  crosses the front region once before it generates;
- the generation, and its total, are multiplied by α/α_tot: the bulk absorbs with the total coefficient and generates
  the band-to-band share.

With the option off the factors are 1 and 0 and the arithmetic is PC3D's. Without `fca_*_by_sheet` each face has one
region, uniform over the face ({ref}`L67 <limit-l67>`).

**Optical balance.** {func}`~picaflor.analysis.optical_balance` books the parasitic part as `A_fca`: the bulk's share
(1 − α/α_tot) of what the bulk absorbs, plus, for each departing flux F, F(1 − t) in the region it leaves and
F t e^(−α_tot H)(1 − t′) in the region it reaches (for Lambertian light PC3D's transported flux in place of
F e^(−α_tot H)). The balance closes to 2 × 10⁻¹⁶ of the incident flux on a uniform wafer.

**Check against a closed form.** For a planar wafer with specular light from the front, per unit of light inside the
front coating,

$$A = \frac{\alpha}{\alpha_\mathrm{tot}}\,(1 - e)\,t_f\,\frac{1 + e\,t_r^2 R_r}{1 - e^2 t_r^2 R_r t_f^2 R_f},\qquad
e = e^{-\alpha_\mathrm{tot} H}.$$

The engine agrees to 0.024 % (its pass loop stops at 0.1 %); at αH = 20 the ratio to the wafer without the option is
t_f α/α_tot to 10⁻⁹.

## Regions per sheet resistance

A face whose surface tables or layout have regions of different sheet resistance (an emitter and a selective emitter
under the fingers, a local back-surface field under the rear contacts) can give each its own free carriers:
`fca_front_by_sheet = ((sheet resistance, N_e, N_h), ...)`. A region of the face takes the row whose sheet resistance
equals its own; regions that match no row keep `fca_front` (or `fca_rear`), which may be a sheet or a profile. A row
is a sheet only.

Each node of the face takes the share w_k of each class k in its patch, from the engine's own mapping of the surface
tables or layout (`device.map_surface`, `SurfaceLayout.map_nodes`) applied to an indicator of the class,
and its crossing factors are the area-weighted means Σ_k w_k t_k: the flux through a patch is the sum of the fluxes
through its parts. Specular light keeps its node: a pass is e^(−α_tot H) t_s,f t_s,r node by node. Lambertian light
crosses the region at the node it leaves and the region at the node it reaches: the arriving flux is
t_d,arrive × Transport(t_d,leave F). The optical balance books the loss of each crossing where it happens.

A node on the boundary of two regions uses the mean factor, so its multi-pass sum is that of the mean factor and not the
mean of the two sums. On a planar mirror-faced wafer with a sheet on half of its front, every node inside the sheet
generates as the wafer with the sheet everywhere and every node outside as the wafer without (to 10⁻¹²); the one node on
the boundary lies between, and the total differs from the mean of the two wafers by 6 × 10⁻⁶ of itself.

On the PERC 2D example (textured, rear contact columns 4 % of the rear), 2 × 10¹⁵ holes per cm² under the rear
contacts only take 0.0134 % of the generation, against 0.4205 % for the same sheet over the whole rear (Baker-Finch,
`Physics.temperature_set()`, the bulk's carriers left out; illustrative sheets). The balance closes to 9 × 10⁻¹¹ of the
incident flux.

With one region per face the leaving and arriving factors were applied as one product at arrival; they are now applied in
two steps, the same number up to rounding. Text-Z optics refuse `fca_*_by_sheet` (next section).

## In Text-Z optics

Text-Z optics ({ref}`Text-Z optics <textz-model>`) lump the optics of the wafer into A = 1 − exp(−Z αW). With `fca_model` the optical depth
of the free carriers at normal incidence,

$$s = \alpha_\mathrm{FCA,bulk} W + (\sigma_n N_e + \sigma_p N_h)_\mathrm{front} + (\sigma_n N_e + \sigma_p N_h)_\mathrm{rear}$$

({func}`~picaflor.textz.fca_depth`; a profile counts with its sheet densities), is added to the band-to-band one:
x_tot = α_bb W + s, A_tot = 1 − exp(−Z(x_tot) x_tot), and the band-to-band share generates,

$$A_G = A_\mathrm{tot}\,\frac{\alpha_\mathrm{bb} W}{x_\mathrm{tot}},\qquad A_\mathrm{FCA} = A_\mathrm{tot}\,\frac{s}{x_\mathrm{tot}}.$$

The first pass of the generation profile decays with α_bb + s/W and generates with α_bb.
{meth}`TextZ.j_fca <picaflor.textz.TextZ.j_fca>` gives the current the free carriers take; `TextZ.jg` and `generation`
carry the loss. Without the option nothing changes.

The surface regions are spread over the thickness, lumped with the bulk. That is right where the light makes many
passes; for strongly absorbed light the true loss of the front region, 1 − e^(−s_f), is replaced by about s/(α_bb W),
an error below s_f, which is small where the light is strongly absorbed (the cross-sections rise as λ^2.88 or λ²).
Text-Z has no lateral structure: `fca_*_by_sheet` is refused with a plain message ({ref}`L67 <limit-l67>`).

On the PERC 2D example with 3 × 10¹⁵ cm⁻² of electrons at the front, the generation falls by 1.573 % with Text-Z (the
"green" Z model) and by 1.943 % with the pass optics. The two optical models differ, and so does the share of the entry
crossing they see.

## Coupling to the solved densities

{func}`~picaflor.tmodels.fca_coupled_solve` lets the bulk's absorption follow the solution at one operating point: it
solves, takes the volume mean (trapezoid weights) of the excess density Γ of the solution as Δn, computes the generation
again with it, and repeats until the terminal current (V_oc in open circuit) moves by less than 10⁻⁹ of itself. The mean
and not the profile: the pass optics take one absorption coefficient for the wafer ({ref}`L68 <limit-l68>`). On the
PERC 2D example: Δn = 1.03 × 10¹³ cm⁻³ at short circuit and 1.09 × 10¹⁵ cm⁻³ at open circuit, three passes; J_sc moves by
−9 × 10⁻⁷ of itself.

## The spectrum-table form

{func}`~picaflor.tmodels.device_with_fca` writes the absorption into a copy of the device's spectrum table instead: each
row gets α′ = α + α_par and a filter multiplied by α/α′, with α_par the bulk's term plus (τ_f + τ_r)/H, the surface
regions spread over the wafer thickness. Each pass then crosses each region once, as for the real one, but the depth of
the loss is not kept and the entry crossing of the front region is not counted where the wafer absorbs strongly. Against
the exact sum over passes of a planar wafer with R = 0.9 at both faces it is within 0.32 % at αH = 0.01, 0.41 % at 0.1
and 1.72 % at 1. It acts on front illumination only (the filter column) and suits optics that read only the spectrum
table and have no free-carrier option of their own, such as `cell1d`'s planar optics ({ref}`L69 <limit-l69>`). The edge
cells do not read the spectrum table: they take their generation as an input ({ref}`L73 <limit-l73>`). Apply
`with_temperature` first; the device's temperature sets the temperature law.

## Size

PERC 2D (front haze 0.8) with 3 × 10¹⁵ cm⁻² of electrons at the front, 25 °C, Baker-Finch: the generation falls by
1.94 % with the regions at the faces and by 1.03 % in the spectrum-table form. The difference is the entry crossing,
which every wavelength makes: 0.62 % at 600 nm, 0.35 % for the specular part and 0.69 % for the Lambertian part. It rests
on Baker-Finch's fit below its 1000 nm. With picaflor-s's default emitter (5.3 × 10¹⁴ cm⁻²) the generation falls by 0.41 %
given as a sheet and 0.40 % as a profile. In the spectrum-table form: J_sc −1.00 % at 25 °C and −1.01 % at 60 °C
(Baker-Finch), −0.59 % and −0.61 % (Sturm and Reaves); the bulk alone −0.04 %.

## Where the option does not act

`cell1d` and a given generation profile have no free-carrier absorption; with `fca_model` set on a device with a given
generation profile the engine warns ({ref}`L72 <limit-l72>`). A generation made by Text-Z optics carries it and gives no
warning. The edge cells take their generation as an input ({ref}`L73 <limit-l73>`). Luminescence spectra and rear
illumination are not changed by the spectrum-table form.

## Limits

{ref}`L66 <limit-l66>` (the parameterisations and their temperature law), {ref}`L67 <limit-l67>` (the surface regions,
the profile, the boundary nodes, Text-Z), {ref}`L68 <limit-l68>` (one excess density for the bulk), {ref}`L69 <limit-l69>`
(the spectrum-table form), {ref}`L72 <limit-l72>` (a given generation profile), {ref}`L73 <limit-l73>` (edge cells).

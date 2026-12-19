# Silicon models

PC3D describes the bulk with a few inputs: n_i, one Auger coefficient C_a, SRH lifetimes τn and τp, and diffusivities
fixed at the bulk doping ({doc}`materials`). picaflor 1.0 adds the parametrisations used by current silicon simulators
({ref}`Fell et al. 2015 <ref-fell2015>`), each behind its own switch in {class}`~picaflor.physics.Physics`
({mod}`picaflor.simodels`):

| switch | values | model |
|---|---|---|
| `radiative` | `"off"` (PC3D), `"altermatt2005"`, `"blow_constant"` | radiative recombination B_low·B_rel·(np − n_i,eff²) |
| `b_low` | `"trupke2003_300K"`, `"trupke2003_fit"` | the low-injection coefficient B_low(T) |
| `intrinsic` | `"pc3d"`, `"niewelt2022"` | intrinsic (Auger) recombination |
| `mobility` | `"pc3d"`, `"klaassen1992"` | carrier mobilities, hence D_n and D_p |
| `bgn` | `"none"`, `"schenk1998"` | band-gap narrowing, hence n_i,eff |
| `ni_model` | `"input"`, `"couderc2014"` | the intrinsic density n_i,0(T) |

Further models of each quantity, their dependence on the temperature, incomplete ionisation, Fermi–Dirac statistics
and the laws of the SRH lifetimes are on {doc}`temperature_models`; free-carrier absorption on
{doc}`free_carrier_absorption`.

`Physics.modern()` switches on all five: `altermatt2005`, `niewelt2022`, `klaassen1992`, `schenk1998` and
`couderc2014`. `Physics.quokka3_free(skin_nieff)` selects the set the free Quokka3 3.1.2 core uses (see the end of this
page).

Units are cm, s, eV and K throughout.

## Intrinsic carrier density

With `ni_model="couderc2014"`, the intrinsic density is computed from the temperature
({ref}`Couderc et al. 2014 <ref-couderc2014>`):

$$n_{i,0}(T) = A\,T^{1.712}\exp\!\left(-\frac{E_g(T)}{2kT}\right),\qquad A = 1.541\times10^{15}\ \mathrm{cm^{-3}K^{-1.712}},$$

with the band gap $E_g(T)$ of {ref}`Pässler (2002) <ref-passler2002>`, using the parameters Couderc used (E0 = 1.17 eV,
α = 3.23 × 10⁻⁴ eV/K, Θ = 446 K, Δ = 0.51). This gives n_i,0 = 9.68 × 10⁹ cm⁻³ at 300 K and 8.29 × 10⁹ cm⁻³ at
25 °C. With `"input"`, n_i,0 is the
device's `ni` (PC3D's input, 8.56 × 10⁹ cm⁻³ by default).

## Band-gap narrowing and n_i,eff

With `bgn="schenk1998"`, the band gap narrows by ΔE_g(N_A, N_D, n, p, T), the finite-temperature random-phase
approximation model of {ref}`Schenk (1998) <ref-schenk1998>`. It is the sum of the rigid (exchange-correlation) and ionic
(carrier-dopant) quasi-particle shifts of both bands, with Schenk's published parameters. It depends on the ionised
dopant densities **and on the free-carrier densities**, so it changes with injection. The effective intrinsic density is

$$n_{i,\mathrm{eff}}^2(\Gamma) = n_{i,0}^2\,\exp\!\left(\frac{\Delta E_g(n_0+\Gamma,\ p_0+\Gamma)}{kT}\right).$$

The equilibrium densities n0, p0 are found self-consistently with n_i,eff at equilibrium, by fixed-point iteration to
10⁻¹⁵. They then enter every place PC3D uses n0, p0. `bgn_scale` multiplies ΔE_g; it is used only in tests.

kT in the BGN and n_i,eff exponents is the device's thermal voltage Vt (PC3D's convention), so a device's temperature
enters consistently. n_i,0(T) and E_g(T) use the CODATA Boltzmann constant, as the fits were made with it.

## Recombination

The bulk recombination rate becomes the sum of three terms, evaluated only where Γ > 0:

$$R = R_\mathrm{SRH} + R_\mathrm{intr} + R_\mathrm{rad} .$$

**SRH.** With BulkPhysics active, the mid-gap SRH law uses n_i,eff instead of n_i:

$$R_\mathrm{SRH} = \frac{np - n_{i,\mathrm{eff}}^2}{(p + n_{i,\mathrm{eff}})\tau_n + (n + n_{i,\mathrm{eff}})\tau_p}.$$

**Intrinsic recombination.** `intrinsic="pc3d"` keeps PC3D's single-coefficient Auger law,
C_a·[(p²n + n²p) − (p0²n0 + n0²p0)]. `"niewelt2022"` uses the parametrisation of
{ref}`Niewelt et al. (2022) <ref-niewelt2022>`, Eqs. (8)–(10):

$$R_\mathrm{Auger} = (np - n_{i,\mathrm{eff}}^2)\left(C_{eeh}\,g_{eeh}\,n + C_{ehh}\,g_{ehh}\,p\right),\qquad
g = 1 + \frac{g_\mathrm{max} - 1}{1 + \left((n+p)/N_\mathrm{ref}\right)^{\alpha}},$$

with C_eeh = 3.41 × 10⁻³¹ and C_ehh = 1.17 × 10⁻³¹ cm⁶/s, g_eeh,max = 4.38, g_ehh,max = 4.88, N_ref = 4 × 10¹⁷ cm⁻³
and α = 2. The Coulomb-enhancement factors g make Auger recombination stronger at low injection than a constant
coefficient. `niewelt_params` overrides individual parameters; it is used only in tests.

**Radiative recombination.**

$$R_\mathrm{rad} = b_\mathrm{scale}\,B_\mathrm{low}(T)\,B_\mathrm{rel}(n, p, T)\,(np - n_{i,\mathrm{eff}}^2).$$

- B_low is 4.73 × 10⁻¹⁵ cm³/s at 300 K ({ref}`Trupke et al. 2003 <ref-trupke2003>`, as quoted by
  {ref}`Richter et al. 2012 <ref-richter2012>`; `b_low="trupke2003_300K"`). `"trupke2003_fit"` uses a cubic fit in
  log–log to Trupke's temperature-dependent values.
- B_rel, the reduction of the radiative coefficient by screening at high carrier densities, follows
  {ref}`Altermatt et al. (2005) <ref-altermatt2005>`, with its published temperature parametrisation:

$$B_\mathrm{rel} = b_\mathrm{min} + \frac{b_\mathrm{max} - b_\mathrm{min}}{1 + \left(\frac{n+p}{b_1}\right)^{b_2} + \left(\frac{n+p}{b_3}\right)^{b_4}}.$$

- `radiative="blow_constant"` sets B_rel = 1, as the free Quokka3 3.1.2 core does.
- `b_scale` multiplies B. Its use is photon recycling: with a reabsorbed fraction f_PR from
  {func}`picaflor.luminescence.photon_recycling_factor`, `b_scale = 1 − f_PR` is the usual effective radiative rate.

PC3D has no radiative term. In a high-lifetime n-type wafer at one sun, radiative recombination is comparable to Auger
recombination, so it matters for Voc limits.

(srh-levels)=
## Defect levels, boron–oxygen and lifetime curves

Example notebook 12 uses this model ({doc}`../tutorials/index`).

Version 2.1 ({mod}`picaflor.srh`). These terms enter the same bulk rate R(Γ), so PC3D's iteration and the Newton
stage treat them like the models above.

**Defect levels** (`srh_levels`, rows (E_t − E_i, τ_n0, τ_p0)). Each level adds the Shockley–Read–Hall rate
({ref}`Shockley and Read 1952 <ref-srh>`; {ref}`Hall 1952 <ref-hall1952>`), steady state without trapping,
as Quokka3's "simplified SRH":

$$R_k = \frac{np - n_{i,\mathrm{eff}}^2}{\tau_{n0}(p + p_1) + \tau_{p0}(n + n_1)},\qquad
n_1 = n_{i,\mathrm{eff}}\,e^{E_t/V_t},\quad p_1 = n_{i,\mathrm{eff}}\,e^{-E_t/V_t},$$

with E_t measured from the intrinsic level (mid-gap), so n₁p₁ = n_i,eff². Levels are independent and their rates add.
`srh_device=False` drops the device's own mid-gap SRH (its τ_n, τ_p); a level (0, τ_n, τ_p) is that term exactly.
{func}`picaflor.srh.level_from_sigma` converts capture cross sections and a defect density:
τ_n0 = 1/(v_th σ_n N_t), τ_p0 = 1/(v_th σ_p N_t), with v_th = 2 × 10⁷ cm/s (× √(T/300 K) on request).

**Boron–oxygen** (`bo_defect` = (O_i, m, f_deact)), from {ref}`Altermatt (2011) <ref-altermatt2011>`, Eq. (9):

$$\tau_n\,[\mu\mathrm{s}] = 4.02024\times10^{45}\,[B_s]^{-0.824}\,[O_i]^{-1.748}\,m,\qquad
\tau_p = 10\,\tau_n,\qquad E_d = E_c - 0.41\ \mathrm{eV}.$$

[B_s] is the device's acceptor density (p-type only), m a processing-dependent factor (2–4 in the paper),
E_t − E_i = E_g(T)/2 − 0.41 eV with Pässler's E_g(T), and a deactivated fraction f_deact lowers the active density:
τ → τ/(1 − f_deact). These are Quokka3's `BO-Altermatt2011` inputs `BO_Oi`, `BO_m`, `BO_DeactivationFraction`.

**Lifetime curves** (`bulk_tau_table`, rows (Δn, τ)): R = Γ/τ(Γ), with ln τ linear in ln Δn between the rows and
constant beyond the ends. `bulk_tau_kind="total"` (default) makes the table the whole bulk recombination, as
Quokka3's `lifetime-curve` (a measured τ_bulk(Δn), intrinsic recombination included); `"extrinsic"` adds it to the
other terms.

PC3D's flat-band estimate of the open-circuit voltage knows nothing of the table. When the solve from that start fails, it
is repeated from an estimate that does: five passes of the flat-band expression with the recombination of the table at the
injection of the previous pass. Outside the rows the lifetime is the first (below) or the last (above) τ; it is not
extrapolated.

## Mobility and diffusivities

With `mobility="klaassen1992"`, the electron and hole mobilities follow Klaassen's unified model
({ref}`Klaassen 1992a <ref-klaassen1992a>`, {ref}`1992b <ref-klaassen1992b>`). It covers lattice scattering, ionised
impurity scattering with clustering at high doping, carrier–carrier scattering, and the difference between majority and
minority impurity scattering. picaflor implements the paper's equations with two details that the common implementations
(Sentaurus, PV Lighthouse) also use: r5 = −0.8552, and P_CW computed from the total scattering density N_sc. Part I
Eq. (9) is used as printed, and Part II §2.3 holds G(P) at its minimum for P below the minimum. The diffusivities follow
from the Einstein relation, D = Vt·μ.

Because the mobilities depend on the **local** n and p, the diffusivities vary through the cell: D_n(Γ) and D_p(Γ).
PC3D's derivation of the bulk equations ({doc}`bulk`) assumes constant D. picaflor generalises it exactly. From
$\nabla\cdot[D_p(\nabla\Gamma + p\nabla\Psi/V_t)] = R - G$ and
$\nabla\cdot[D_n(\nabla\Gamma - n\nabla\Psi/V_t)] = R - G$, with
$a = \left[R - G - D_p'\left(|\nabla\Gamma|^2 + p\,\nabla\Gamma\cdot\nabla\Psi/V_t\right)\right]/D_p$ and
$b = \left[R - G - D_n'\left(|\nabla\Gamma|^2 - n\,\nabla\Gamma\cdot\nabla\Psi/V_t\right)\right]/D_n$,

$$Q_\Psi = \frac{V_t(a - b) - 2\,\nabla\Gamma\cdot\nabla\Psi}{n + p},\qquad
Q_\Gamma = \frac{n\,a + p\,b - (n - p)\,\nabla\Gamma\cdot\nabla\Psi/V_t}{n + p} - L^{-2}\Gamma,$$

where D′ = dD/dΓ is computed by central differences (relative step 10⁻⁵). With constant D these are exactly PC3D's
Q terms. The left-hand operators are unchanged, so the solver, its Fourier machinery and its convergence test are those
of PC3D. The splitting constant L⁻² uses the diffusivities at Γ = 0.

The diffusivities in the surface flux expressions are evaluated at the local surface Γ.

## n_i,eff at the surfaces

The J01, J02 and Gsh laws of the surfaces ({doc}`boundaries`) use np/n_i² with PC3D's n_i. With band-gap narrowing,
the reference density matters. A skin's J0 is measured or computed against some n_i, and using another one scales
its recombination. picaflor offers two conventions:

- `skin_nieff = 0` (default): the skin laws use the **local** n_i,eff²(Γ) at the surface node. This is consistent
  with the bulk.
- `skin_nieff > 0`: the skin laws use np/skin_nieff², a constant. This is Quokka3's
  `Solver.Electrical.SkinJ0nieff = 'user-const'` convention, in which J0 values are quoted against a fixed n_i,eff.
  Use it when the J0 values came from such a source, and in benchmarks against Quokka3.

## The Quokka3 3.1.2 free-core model set

The free Quokka3 core ignores every `Material.*` setting and runs its defaults. picaflor identified them from Quokka3's own
results: n_i,0 from Couderc with Schenk BGN, Niewelt Auger, constant B_low without B_rel, and Klaassen-type mobility.
Its hole mobility comes out about 3.2 % above Klaassen's. `Physics.quokka3_free(skin_nieff)` reproduces this set, with
the skins referred to the constant n_i,eff that the Quokka3 settings file declares.

## Validation

- **Each model against its paper** (the papers' equations and tables, independently coded): agreement to
  2.2 × 10⁻¹⁶.
- **Reduced parameters reproduce PC3D.** Every new code path is switched on, with parameters that reduce it to PC3D's
  model: radiative recombination with b_scale = 0; Niewelt Auger with C_eeh = C_ehh = PC3D's C_a and no enhancement;
  Schenk BGN scaled to 0; and PC3D's constant mobility routed through the variable-D Q terms. PERC 2D
  and P3D then agree with picaflor 0.2 to 4–5 × 10⁻¹².
- **Against an independent 1D solver** with the same models (finite volumes with `solve_bvp`, written for the
  purpose): Jsc and Voc within 2 × 10⁻⁸ on the mesh-extrapolated limit, for p- and n-type cells.
- **Against Quokka3 3.1.2** with `Physics.quokka3_free`: PERC 2D, TOPCon 2D and a 2D cut of P3D agree within 0.2 mV
  in Voc, 0.02 % absolute in FF and 0.01 % absolute in efficiency.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L3 <limit-l3>`, {ref}`L5 <limit-l5>`, {ref}`L32 <limit-l32>`, {ref}`L34 <limit-l34>`.
- Defect levels are uniform in the wafer and in steady state without trapping (n − n₀ = p − p₀); depth profiles of
  N_t, lifetime images and the general (trapping) SRH of Quokka3's 1D detailed solver are not available.

- The bulk stays quasi-neutral and uniformly doped; BGN does not create built-in fields in the bulk.
- SRH stays mid-gap with one defect level; general SRH (trap energy, several defects) is not modelled.
- With Klaassen mobility, the free-energy loss analysis ({doc}`fela`) evaluates its transport terms with the reference
  diffusivities. Its energy balance then closes to within the residual of PC3D's own discretisation, slightly wider
  than with constant D.
- Photon recycling enters only through `b_scale`, an effective radiative rate.

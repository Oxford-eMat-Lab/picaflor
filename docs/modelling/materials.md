# Material models

PC3D's material models are deliberately simple: the user enters most properties directly. This page lists every
model as coded ({mod}`picaflor.materials`), with default values and their origin.

## Equilibrium

Boltzmann statistics and full ionisation of the uniform doping N:

$$\psi_\mathrm{eq} = -\operatorname{sgn}(N)V_t\ln\!\left[\frac{|N|}{2n_i}+\sqrt{\left(\frac{N}{2n_i}\right)^2+1}\right],\quad
n_0 = n_ie^{\psi_\mathrm{eq}/V_t},\quad p_0 = n_ie^{-\psi_\mathrm{eq}/V_t},\quad
n_\mathrm{min,eq} = n_ie^{-|\psi_\mathrm{eq}|/V_t}.$$

{func}`picaflor.materials.equilibrium` returns these in an {class}`~picaflor.materials.Equilibrium`.

**Thermal voltage.** Vt = 0.025851483 V × T/300 K, with T = temperature (°C) + 273.15.

## Intrinsic carrier density

ni is an **input** (`ni`; PC3D's default is 8.56 × 10⁹ cm⁻³ at 25 °C). There is no band-gap narrowing in the bulk and no
dependence on doping or injection. The default is the value of PC3D's own ni(T) fit (below) at 25 °C; that fit passes
through 1.00 × 10¹⁰ cm⁻³ at 300 K, the value of {ref}`Sproul and Green (1991) <ref-sproul1991>`. More recent work gives
9.65 × 10⁹ cm⁻³ at 300 K ({ref}`Altermatt et al. 2003 <ref-altermatt2003>`), about 3.5 % lower; enter the value you
prefer. With the temperature model enabled, ni follows the fit.

(mobility-model)=
## Diffusivities: the PC1D silicon mobility model

The diffusivities are uniform in the bulk and independent of injection. With `si_diffusivities=True` they are computed
once from the bulk doping, D = Vt·μ(|N|), with the mobility model of PC1D v5.9
({ref}`Clugston and Basore 1997 <ref-pc1d>`), a Caughey–Thomas form ({ref}`Caughey and Thomas 1967 <ref-caughey1967>`)
with temperature scaling and separate parameter sets for majority and minority carriers:

$$\mu = \mu_\mathrm{min}T_n^{\beta_1} + \frac{(\mu_\mathrm{max}-\mu_\mathrm{min})\,T_n^{\beta_2}}
{1 + \left(\dfrac{|N|}{N_\mathrm{ref}\,T_n^{\beta_3}}\right)^{\alpha T_n^{\beta_4}}},\qquad T_n = \frac{V_t}{V_{t,300}} = \frac{T}{300\ \mathrm{K}}.$$

| carrier | role | $\mu_\mathrm{max}$ (cm²/Vs) | $\mu_\mathrm{min}$ (cm²/Vs) | $N_\mathrm{ref}$ (cm⁻³) | α | β₁, β₂, β₃, β₄ |
|---|---|---|---|---|---|---|
| electrons | majority (n-type wafer) | 1417 | 60 | 9.64 × 10¹⁶ | 0.664 | −0.57, −2.33, 2.4, −0.146 |
| electrons | minority (p-type wafer) | 1417 | 160 | 5.6 × 10¹⁶ | 0.647 | −0.57, −2.33, 2.4, −0.146 |
| holes | majority (p-type wafer) | 470 | 37.4 | 2.82 × 10¹⁷ | 0.642 | −0.57, −2.23, 2.4, −0.146 |
| holes | minority (n-type wafer) | 470 | 155 | 1 × 10¹⁷ | 0.9 | −0.57, −2.23, 2.4, −0.146 |

For the PERC example (p-type, 10¹⁶ cm⁻³, 25 °C) this gives Dn = 28.74 cm²/s and Dp = 11.04 cm²/s. With
`si_diffusivities=False` the entered values are used; a non-positive value becomes 1 cm²/s.

Derived quantities (shown on PC3D's sheets, available in {mod}`picaflor.materials`):

| quantity | formula | function |
|---|---|---|
| resistivity | ρ = Vt/[q(p0·Dp + n0·Dn)] | {func}`~picaflor.materials.resistivity` |
| minority diffusivity | $D_\mathrm{min}$ = 2DpDn/[Dp + Dn + (n0 − p0)/(p0 + n0)·(Dn − Dp)] | {func}`~picaflor.materials.d_min` |
| ambipolar diffusivity | $D_\mathrm{amb}$ = 2DpDn/(Dp + Dn) | {func}`~picaflor.materials.d_amb` |
| low-injection diffusion length | $L_\mathrm{min}$ = √{$D_\mathrm{min}$[(p0 + ni)τn + (n0 + ni)τp]/(p0 + n0)} | {func}`~picaflor.materials.minority_diffusion_length_um` |
| high-injection diffusion length | $L_\mathrm{amb}$ = √[$D_\mathrm{amb}$(τn + τp)] | {func}`~picaflor.materials.ambipolar_diffusion_length_um` |

## Bulk recombination

**Shockley–Read–Hall** through a single mid-gap level (n1 = p1 = ni), with electron and hole lifetimes τn and τp
({ref}`Shockley and Read 1952 <ref-srh>`, {ref}`Hall 1952 <ref-hall1952>`):

$$R_\mathrm{SRH} = \frac{pn - n_i^2}{(p + n_i)\,\tau_n + (n + n_i)\,\tau_p}.$$

**Auger** recombination with one coefficient for both carriers:

$$R_\mathrm{Aug} = C_a\left[(p^2n + n^2p) - (p_0^2n_0 + n_0^2p_0)\right],\qquad C_a = 8.3\times10^{-31}\ \mathrm{cm^6/s}\ \text{(PC3D default)}.$$

The total R = $R_\mathrm{SRH}$ + $R_\mathrm{Aug}$ (plus bulk defects, {doc}`defects`) is evaluated only where Γ > 0. There is **no radiative
term**: radiative recombination, if it matters, must be lumped into τ or $C_a$. A single $C_a$ is a simplification of the
established parametrisations, which have separate electron and hole coefficients and Coulomb enhancement (e.g.
{ref}`Niewelt et al. 2022 <ref-niewelt2022>`); with 8.3 × 10⁻³¹ cm⁶/s the term is mainly relevant at high injection.

PC3D's default lifetimes are τn = 100 µs and τp = 1 ms. In picaflor `ni`, `ca` and the lifetimes have no default and
must be given when a device is built in Python.

(temperature-model)=
## Temperature model

Enabled with `enable_temperature_model="Enable"` and applied by {meth}`~picaflor.device.PC3DDevice.with_temperature`. When
the temperature changes from T0 to T (in K):

**Intrinsic density.** ln ni is a parabola in 1/T through three points (`temp_ni_model`, default (200 K, 4.7 × 10⁴),
(300 K, 1 × 10¹⁰), (400 K, 5.6 × 10¹²) cm⁻³):

$$\ln n_i = \frac{a}{T^2} + \frac{b}{T} + c .$$

The new ni replaces the entered value (not a ratio).

**Absorption.** The band gap changes by the Varshni form ({ref}`Varshni 1967 <ref-varshni1967>`) with β = 0.473 meV/K and
γ = 636 K (`temp_optics_model`), the classic silicon values (also used by {ref}`Thurmond 1975 <ref-thurmond1975>`):

$$\Delta E_g = -\beta\left(\frac{T^2}{T+\gamma} - \frac{T_0^2}{T_0+\gamma}\right),$$

and the absorption coefficient is shifted in photon energy by the same amount, $\alpha_T(E) = \alpha_{T_0}(E - \Delta E_g)$, i.e. each
row's α is re-interpolated (log-parabolic) at λ/(1 − ΔE_g·λ/hc).

**Lifetimes.** τ → τ·(T/T0)^`temp_exponent` (default 1).

**Surface recombination.** J01 → J01·(ni/ni0)², J02 → J02·(ni/ni0)¹, Gsh → Gsh·(ni/ni0)⁰ (exponents in
`temp_surface_model`), the scaling expected for recombination proportional to np (J01) and to √(np) (J02).

Edited values are rounded the way PC3D rounds the cells it rewrites: lifetimes to two decimals in their unit, the
surface tables to about four significant figures. The model edits the device once per temperature change; the
diffusivities follow the temperature through the mobility model if `si_diffusivities` is on.

With the model disabled, `with_temperature` uses the temperature laws of the device's `Physics` instead, and the
silicon models of `Physics` follow the temperature themselves ({doc}`temperature_models`, {doc}`temperature_device`).

(doping-model)=
## Doping model

Enabled with `enable_doping_model="Enable"` and applied by {meth}`~picaflor.device.PC3DDevice.with_doping`. When the bulk
doping changes from N0 to N:

**Lifetimes.** τ ∝ (max(N, $N_\mathrm{on}$)/$N_\mathrm{on}$)^k with $N_\mathrm{on}$ = 5 × 10¹⁵ cm⁻³ and k = −0.8 (`doping_bulk_model`): the entered
lifetime is first referred back to $N_\mathrm{on}$, then scaled to the new doping.

**J01 of undiffused surfaces** (regions with sheet resistance 0 and J01 > 0):

$$J_{01} \to J_{01}\,\frac{1 + (N_0/N_\mathrm{ref})^{\alpha}}{1 + (N/N_\mathrm{ref})^{\alpha}},
\qquad N_\mathrm{ref} = 9\times10^{15}\ \mathrm{cm^{-3}},\ \alpha = 0.75$$

(`doping_surface_model`). A passivated surface's J0 falls as the doping rises, because a given surface recombination
velocity corresponds to J0 ≈ q·ni²·S/N in low injection.

These parametrisations are PC3D's defaults; they are meant for trend studies and can be changed through the fields.

(optical-filter-mat)=
## Optical filter

See {ref}`optical-filter`.

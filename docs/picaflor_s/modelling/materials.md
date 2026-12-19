# Silicon material model

[VBA: Functions.SiElectronDiffusivity, SiHoleDiffusivity, SiIntrinsicConcentration; SpreadsheetInterface.MapInputParameters;
Doping.CalculateBGN]

## Temperature and thermal voltage

$$V_t = V_{t,300}\,\frac{T}{300\ \mathrm{K}},\qquad V_{t,300} = 0.025851483\ \mathrm{V},\qquad T = T_\mathrm{C} + 273.15.$$

`temperature_c` changes V_t, n_i and the mobilities. In PC3S nothing else depends on temperature (band-gap narrowing,
Auger coefficients, lifetimes, S and the optical tables are used as entered). picaflor-s's opt-in options make more of the
model follow it: published fits of n_i, Auger laws, the dopant-band ionisation and `with_temperature`, which converts
the inputs that hold at one temperature ({doc}`temperature`).

## Intrinsic density

ln n_i is a parabola in 1/T through three points:

| T (K) | n_i (cm⁻³) |
|---|---|
| 200 | 4.7 × 10⁴ |
| 298.15 | `ni25` (default 8.56 × 10⁹) |
| 400 | 5.6 × 10¹² |

At 25 °C n_i equals `ni25` exactly. The end points are fixed in the code; only the middle one is an input.

## Band-gap narrowing

Each band narrows above its own onset density:

$$V_p = s_p\,\ln\frac{N_A}{N_{\mathrm{on},p}}\ \ (N_A > N_{\mathrm{on},p}),\qquad
V_n = s_n\,\ln\frac{N_D}{N_{\mathrm{on},n}}\ \ (N_D > N_{\mathrm{on},n}),$$

zero below the onset. Defaults: slopes s_p = s_n = 0.014 V (`vp_slope`, `vn_slope`), onsets 1.4 × 10¹⁷ cm⁻³
(`vp_onset`, `vn_onset`). V_p narrows the valence band (raises p), V_n the conduction band (raises n); each band uses
**its own** dopant only, so an n⁺ layer narrows the conduction band and leaves V_p = 0. Defect nodes add an extra
narrowing ({doc}`defects`).

The narrowing enters the densities directly,

$$p = n_i\,e^{(\phi_p - \psi + V_p)/V_t},\qquad n = n_i\,e^{(\psi - \phi_n + V_n)/V_t},\qquad
pn = n_{ie}^2\,e^{(\phi_p-\phi_n)/V_t},\quad n_{ie} = n_i\,e^{(V_p+V_n)/2V_t}.$$

Statistics are Boltzmann with fully ionised dopants, as in PC3S; Fermi–Dirac statistics and incomplete ionisation
are opt-in ({doc}`statistics`). So is the Schenk (1998) band-gap narrowing model (`bgn="Schenk"`), which replaces the
PC3S model above and is evaluated at every node from the local carrier and ionised-dopant densities; with it,
`vp_slope`, `vn_slope`, `vp_onset` and `vn_onset` have no effect (`defect_bgn` still applies, half to each band). It is
intended for use with Fermi–Dirac statistics; with Boltzmann statistics it runs but raises `SchenkBoltzmannWarning`.

## Mobility

The PC1D model ({ref}`Clugston and Basore 1997 <ref-pc1d>`), a Caughey–Thomas form
({ref}`Caughey and Thomas 1967 <ref-caughey1967>`) with temperature exponents, in terms of the total dopant density
N = N_A + N_D and T_n = V_t/V_{t,300} = T/300 K:

$$\mu = \mu_\mathrm{min}T_n^{\,b_1} + \frac{(\mu_\mathrm{max} - \mu_\mathrm{min})\,T_n^{\,b_2}}
{1 + \left(N/(N_\mathrm{ref}T_n^{\,b_3})\right)^{\alpha T_n^{\,b_4}}},\qquad D = V_t\,\mu .$$

| carrier | parameter set used | µ_max | µ_min | N_ref (cm⁻³) | α | b₂ |
|---|---|---|---|---|---|---|
| electrons | majority, where N_D > N_A | 1417 | 60 | 9.64 × 10¹⁶ | 0.664 | −2.33 |
| electrons | minority, elsewhere | 1417 | 160 | 5.6 × 10¹⁶ | 0.647 | −2.33 |
| holes | majority, where N_A > N_D | 470 | 37.4 | 2.82 × 10¹⁷ | 0.642 | −2.23 |
| holes | minority, elsewhere | 470 | 155 | 1.0 × 10¹⁷ | 0.9 | −2.23 |

with b₁ = −0.57, b₃ = 2.4, b₄ = −0.146 for all four sets (µ in cm²/V s). The diffusivities depend on the doping only
(no carrier–carrier scattering, no field dependence) and are computed once per reset.

### Klaassen's model (opt-in)

`mobility="Klaassen"` replaces the PC1D model by the unified model of {ref}`Klaassen 1992 <ref-klaassen1992a>` with the
temperature dependence of {ref}`Part II <ref-klaassen1992b>`. The mobility of each carrier is built from lattice
scattering, ionised-impurity scattering with screening and the clustering of donors and acceptors, and electron–hole
scattering, so it depends on the ionised donor and acceptor densities and on the electron and hole densities at the
node. It is evaluated at every node from the current state, in the conductance σ = √(q·n·µ_n) (holes: √(q·p·µ_p)) of
the discrete equations, so it changes with injection, with the applied voltage and, when they are on, with Fermi–Dirac
statistics and incomplete ionisation. The parameters and the arithmetic are those of picaflor's Klaassen model
(`picaflor.simodels.klaassen_mobility`, compared with Quokka3), copied into `picaflor_s.klaassen` so that picaflor-s still imports
nothing from picaflor. The default is PC3S's model. At 300 K and equilibrium, between 10¹⁵ and 10²⁰ cm⁻³, the ratio of
Klaassen's mobility to PC3S's is 0.93–1.02 for majority electrons, 0.88–1.05 for majority holes, 1.00–1.19 for minority
electrons and 0.91–1.06 for minority holes. The Newton Jacobian includes the dependence of σ on all three potentials, so
the Newton stage converges as before. The wafer resistivity `s.resistivity` and the sheet resistance use the selected
model; `s.Dp` and `s.Dn` remain the PC1D arrays and are not used with `mobility="Klaassen"`; `s.mobilities()` gives µ_n
and µ_p in the current state for either model.

## Recombination parameters

| field | symbol | unit | note |
|---|---|---|---|
| `tau_n_us`, `tau_p_us` | τ_n, τ_p | µs | SRH lifetimes of the wafer; an entry ≤ 0 gives τ_n = 1 s and τ_p = 0 |
| `auger_p`, `auger_n` | C_p, C_n | cm⁶/s | Auger coefficients of the p²n and n²p terms; defaults 9.9 × 10⁻³², 2.2 × 10⁻³¹ |
| `permittivity` | ε_r | — | relative permittivity of silicon, default 11.9 |

The models that use them are in {doc}`recombination`.

## Constants

| name | value | note |
|---|---|---|
| q | 1.6021773 × 10⁻¹⁹ C | |
| ε₀ | 8.85418782 × 10⁻¹⁴ F/cm | |
| hc | 1239.8424 eV nm | E (eV) = hc/λ (nm) |
| π | 3.141592654 | PC3S's value, used everywhere (not `math.pi`) |
| V_t,300 | 0.025851483 V | kT/q at 300 K |

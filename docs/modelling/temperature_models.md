# Silicon models against temperature

PC3D describes a cell at one temperature with fixed inputs, and its temperature model edits those inputs by simple
laws ({doc}`materials`). The options of this page replace the inputs by published models of silicon that are functions
of the temperature, each behind its own field of {class}`~picaflor.physics.Physics` and each off at its default
({mod}`picaflor.tmodels`). With every option off, results are those of PC3D. The device at another temperature (surfaces,
optics, the preset, sweeps and coefficients) is on {doc}`temperature_device`; free-carrier absorption on
{doc}`free_carrier_absorption`; the options with their allowed values on {doc}`../reference/temperature_options`.

The models below act in the quasi-neutral bulk ({class}`~picaflor.simodels.BulkPhysics`). The temperature is that of the
device: T = 300 K × V_t/V_t(300 K), with V_t from `temperature_c`. Units are cm, s, eV and K; k is the CODATA 2018
Boltzmann constant, 8.617333262 × 10⁻⁵ eV/K, and T₀ = 300 K is the reference of the fits.

| quantity | option | models |
|---|---|---|
| band gap | `eg_model` | Pässler 2002 (default), Sentaurus, Green 1990 |
| densities of states | `dos_model` | none (default), Sentaurus Formula 1 and 2, Green 1990 |
| intrinsic density | `ni_model`, `ni_300` | the device's `ni` (default), Couderc 2014, from the densities of states, four published fits; pinning at 300 K |
| band-gap narrowing | `bgn` | none (default), Schenk 1998 ({doc}`silicon_models`), five doping-only fits |
| dopant ionisation | `ionisation`, `dopant` | complete (default), fixed level, Altermatt 2006 |
| mobility | `mobility` | PC3D (default), Klaassen 1992 ({doc}`silicon_models`) and its arsenic set, lattice, Masetti, Arora, University of Bologna, Dorkel–Leturcq, Mnatsakanov 2004 |
| radiative recombination | `b_low`, `photon_recycling` | Trupke 2003 at 300 K (default) and its fit, Nguyen 2014; photon recycling of Niewelt 2022 and of Fell 2021 |
| Auger recombination | `intrinsic` | PC3D (default), Niewelt 2022 ({doc}`silicon_models`), Black 2026, Sentaurus, Richter 2012, Kerr–Cuevas 2002, Altermatt 1997 |
| SRH recombination | `srh_tau_law`, `srh_tau_coeff`, `srh_defects` | lifetimes fixed (default), power, exponential and multiphonon laws; a library of metal impurities, chromium included |
| statistics | `statistics` | Boltzmann (default), Fermi–Dirac in the bulk |

(temperature-range-warning)=
## Temperature ranges

Each source states the temperatures it holds for. {data}`picaflor.tmodels.RANGES` lists them; a model used outside its
range gives one {class}`~picaflor.robust.ModelRangeWarning` per solver set-up, which names the model, the temperature and
the range, and refers to limitation {ref}`L63 <limit-l63>`. A fit made at 300 K only is given 290 to 310 K. The value
outside the range is an extrapolation of the formula; nothing is clipped.

| model | range (K) |
|---|---|
| Green 1990 band gap (with `ni_model="dos"`, `bo_defect` or `optics_tlaw="eg_shift"`) | 0 to 415 |
| Green 1990 densities of states | 200 to 500 |
| Sproul and Green 1991 | 275 to 375 |
| Misiakos and Tsamakis 1993 | 78 to 340 |
| Sproul and Green 1993 | 77 to 400 |
| Trupke 2003 (n_i) | 77 to 300 |
| Trupke 2003 fit of B | 77 to 300 |
| Trupke 2003 B at 300 K, Niewelt 2022, Richter 2012, Kerr–Cuevas 2002, the doping-only narrowing fits | 290 to 310 |
| Nguyen 2014 | 90 to 363 |
| Black 2026 | 117 to 463 |
| Altermatt 1997 | 70 to 400 |
| University of Bologna | 298.15 to 973.15 |
| Dorkel–Leturcq | 200 to 600 |
| Mnatsakanov 2004 | 50 to 1000 |
| photon recycling of Fell 2021 | 250 to 350 |

Without a stated range, and so without a warning: Masetti, Arora, the lattice mobility, Couderc's n_i, Pässler's and
the Sentaurus gap, the Sentaurus densities of states, Klaassen's mobility, Schenk's narrowing, both ionisation models,
the Sentaurus Auger law, Niewelt's photon recycling (a 300 K result) and the defect library. The range of Fell's photon
recycling is that of the temperatures the paper shows (its Fig. 6); the paper states none for the model itself.

## Band gap

`eg_model` sets E_g(T) where the engine needs a gap: the intrinsic density from the densities of states
(`ni_model="dos"`), the boron–oxygen level, a level given from a band edge and the shift of the absorption edge
(`optics_tlaw="eg_shift"`, {doc}`temperature_device`). Couderc's n_i always uses Pässler's gap and the fits of Sproul
1993 and Trupke 2003 always use Green's, the gaps they were fitted with.

**`"passler2002"`** (default). Pässler's form with the parameters of Couderc et al.: E_g(0) = 1.17 eV,
α = 3.23 × 10⁻⁴ eV/K, Θ = 446 K, Δ = 0.51 ({doc}`silicon_models`). Pässler's own paper gives E_g(0) = 1.1701 eV; the
code keeps Couderc's 1.17 eV, with which Couderc's n_i was fitted.

**`"sentaurus"`** (Sentaurus Device manual, Eq. 157 and 158, Table 36):

$$E_g(T) = E_{g0} + \delta E_{g0} - \frac{\alpha T^2}{T + \beta},$$

| E_g0 (eV) | α (eV/K) | β (K) |
|---|---|---|
| 1.1696 | 4.73 × 10⁻⁴ | 636 |

with δE_g0 of the doping-only narrowing model chosen with it, as the manual pairs them:

| `bgn` | δE_g0 (eV) |
|---|---|
| `"bennett_wilson"` | 0 |
| `"slotboom"` | −4.795 × 10⁻³ |
| `"old_slotboom"` | −1.595 × 10⁻² |
| `"del_alamo"` | −1.407 × 10⁻² |
| any other | 0 |

E_g(300 K) = 1.12412 eV without δE_g0 (Pässler's: 1.12416 eV).

**`"green1990"`** (Green 1990, Table IV): E_g = A + BT + CT² eV in three ranges. The first two are those of Bludau,
Onton and Heinke (1974), the third Macfarlane's data; the code joins them at 170 K and 300 K, inside the overlaps of
the published ranges (steps of 0.027 and 0.125 meV).

| used up to (K) | A (eV) | B (eV/K) | C (eV/K²) |
|---|---|---|---|
| 170 | 1.1700 | 1.059 × 10⁻⁵ | −6.05 × 10⁻⁷ |
| 300 | 1.1785 | −9.025 × 10⁻⁵ | −3.05 × 10⁻⁷ |
| above | 1.206 | −2.73 × 10⁻⁴ | 0 |

It reproduces Bludau's table (0 to 300 K) within 0.225 meV; E_g(300 K) = 1.1241 eV.

## Densities of states

`dos_model` gives N_c(T) and N_v(T). They are needed by `ni_model="dos"`, by both ionisation models, by Fermi–Dirac
statistics, by the defect library and by a level given from a band edge.

**`"sentaurus_formula1"`** (manual, Eq. 178 to 186, Tables 38 and 39): effective masses that follow the gap,

$$\frac{m_t}{m_0} = a\,\frac{E_g(0)}{E_g(T)},\qquad \frac{m_n}{m_0} = 6^{2/3}\left(m_t^2 m_l\right)^{1/3},\qquad
\frac{m_p}{m_0} = \left(\frac{a_h + b_h T + c_h T^2 + d_h T^3 + e_h T^4}{1 + f_h T + g_h T^2 + h_h T^3 + i_h T^4}\right)^{2/3},$$

$$N_{c,v} = 2.5094\times10^{19}\ \mathrm{cm^{-3}}\left(\frac{m_{n,p}}{m_0}\right)^{3/2}\left(\frac{T}{300}\right)^{3/2},$$

with the gap of the Sentaurus form (δE_g0 = 0), a = 0.1905, m_l = 0.9163 (in units of m_0) and

| a_h | b_h (K⁻¹) | c_h (K⁻²) | d_h (K⁻³) | e_h (K⁻⁴) | f_h (K⁻¹) | g_h (K⁻²) | h_h (K⁻³) | i_h (K⁻⁴) |
|---|---|---|---|---|---|---|---|---|
| 0.4435870 | 0.3609528 × 10⁻² | 0.1173515 × 10⁻³ | 0.1263218 × 10⁻⁵ | 0.3025581 × 10⁻⁸ | 0.4683382 × 10⁻² | 0.2286895 × 10⁻³ | 0.7469271 × 10⁻⁶ | 0.1727481 × 10⁻⁸ |

At 300 K: N_c = 2.8567 × 10¹⁹, N_v = 3.1046 × 10¹⁹ cm⁻³.

**`"sentaurus_formula2"`**: N_c = 2.890 × 10¹⁹ (T/300)^3/2, N_v = 3.140 × 10¹⁹ (T/300)^3/2 cm⁻³.

**`"green1990"`** (Green 1990, Eq. 14 and 15; within about 2 % from 200 to 500 K):

| N_c(300 K) (cm⁻³) | exponent of T/300 | N_v(300 K) (cm⁻³) | exponent of T/300 |
|---|---|---|---|
| 2.86 × 10¹⁹ | 1.58 | 3.10 × 10¹⁹ | 1.85 |

## Intrinsic density

`ni_model` gives n_i,0(T), the intrinsic density before band-gap narrowing:

| `ni_model` | n_i,0 (cm⁻³) | n_i,0(300 K) (cm⁻³) |
|---|---|---|
| `"input"` (default) | the device's `ni` | as entered |
| `"couderc2014"` | 1.541 × 10¹⁵ T^1.712 exp(−E_g/2kT), Pässler's gap ({doc}`silicon_models`) | 9.685 × 10⁹ |
| `"dos"` | √(N_c N_v) exp(−E_g/2kT) with `eg_model` and `dos_model` (manual Eq. 155) | 1.0758 × 10¹⁰ (Formula 1, Sentaurus gap); 1.0882 × 10¹⁰ (Formula 2); 1.0787 × 10¹⁰ (Green's gap and densities) |
| `"sproul1991"` | a (T/300)^b exp(−c/T) (Sproul and Green 1991, Eq. 14) | 1.004 × 10¹⁰ |
| `"misiakos1993"` | the same form (Misiakos and Tsamakis 1993, Eq. 3) | 9.696 × 10⁹ |
| `"sproul1993"` | a T^b exp(−E_g/2kT), Green's gap (Sproul and Green 1993, Eq. 7) | 9.996 × 10⁹ |
| `"trupke2003"` | the same form, Green's gap (Trupke et al. 2003, Eq. 9) | 9.701 × 10⁹ |

| fit | a (cm⁻³) | b | c (K) |
|---|---|---|---|
| Sproul and Green 1991 | 9.15 × 10¹⁹ | 2 | 6880 |
| Misiakos and Tsamakis 1993 | 5.29 × 10¹⁹ | 2.54 | 6726 |
| Sproul and Green 1993 | 1.640 × 10¹⁵ | 1.706 | |
| Trupke et al. 2003 | 2.9135 × 10¹⁵ | 1.6 | |

Each fit reproduces the values its paper prints: Sproul 1991 within 1 %, Trupke 2003 within 1.32 % (largest at 77 K).

**Pinning at 300 K.** `ni_300` > 0 gives the model a rigid offset δE of the gap such that it returns `ni_300` at 300 K:

$$n_{i,0}(T) = n_{i,\mathrm{model}}(T)\left[\frac{n_{i,300}}{n_{i,\mathrm{model}}(300\ \mathrm{K})}\right]^{300/T},$$

which is exp(−δE/2kT) written with the value at 300 K. It keeps the model's temperature dependence and moves its level;
it needs a model other than `"input"`. `Physics.temperature_set()` pins Couderc's n_i to 9.65 × 10⁹ cm⁻³ at 300 K, the
value of Altermatt et al. 2003.

## Band-gap narrowing from the doping

Five fits of the narrowing against the total chemical dopant density N, without injection dependence (manual Eq. 163
to 166, Tables 34 and 37); n_i,eff = n_i,0 exp(ΔE_g/2kT). They are fits at 300 K and carry no temperature law of their
own beyond kT; the range warning acts outside 290 to 310 K. With the Sentaurus gap each brings its δE_g0 (above).

| `bgn` | ΔE_g | E_ref (eV) | N_ref (cm⁻³) |
|---|---|---|---|
| `"bennett_wilson"` | E_ref [ln(N/N_ref)]² for N ≥ N_ref, else 0 | 6.84 × 10⁻³ | 3.162 × 10¹⁸ |
| `"slotboom"` | E_ref {ln(N/N_ref) + √([ln(N/N_ref)]² + 0.5)} | 6.92 × 10⁻³ | 1.3 × 10¹⁷ |
| `"old_slotboom"` | as Slotboom | 9.0 × 10⁻³ | 1.0 × 10¹⁷ |
| `"del_alamo"` | E_ref ln(N/N_ref) for N ≥ N_ref, else 0 | 18.7 × 10⁻³ | 7.0 × 10¹⁷ |

Jain and Roulston: ΔE_g = A N^1/3 + B N^1/4 + (C + D) N^1/2, with the majority type of the bulk:

| type | A (eV cm) | B (eV cm^3/4) | C (eV cm^3/2) | D (eV cm^3/2) |
|---|---|---|---|---|
| n | 1.02 × 10⁻⁸ | 4.15 × 10⁻⁷ | 1.45 × 10⁻¹² | 1.48 × 10⁻¹² |
| p | 1.11 × 10⁻⁸ | 4.79 × 10⁻⁷ | 3.23 × 10⁻¹² | 1.81 × 10⁻¹² |

The Fermi correction of the manual's Eq. 176 is not applied.

(temperature-ionisation)=
## Dopant ionisation

`ionisation` with the bulk's `dopant` makes part of the dopants neutral, which matters at low temperature (freeze-out)
and near the Mott density. Both models need `dos_model`; the dopant must match the type of the bulk.

**`"fixed_level"`** (manual Eq. 212 to 215, Table 42):

$$\frac{N_D^+}{N_D} = \frac{1}{1 + g_D\,n/n_1},\quad n_1 = N_c\,e^{-\Delta E_D/kT};\qquad
\frac{N_A^-}{N_A} = \frac{1}{1 + g_A\,p/p_1},\quad p_1 = N_v\,e^{-\Delta E_A/kT};\qquad
\Delta E = E_0 - \alpha N^{1/3},$$

with α = 3.1 × 10⁻⁸ eV cm, and complete ionisation above 10²² cm⁻³.

| dopant | As | P | Sb | B | Al | In |
|---|---|---|---|---|---|---|
| E_0 (eV) | 0.054 | 0.045 | 0.039 | 0.045 | 0.045 | 0.16 |
| g | 2 | 2 | 2 | 4 | 4 | 4 |

ΔE becomes negative above N = (E_0/α)³, 3.06 × 10¹⁸ cm⁻³ for E_0 = 0.045 eV; the formula is used as written there.
Table 42's 0.045 eV for aluminium is the manual's value. Boron at 10¹⁶ cm⁻³ with Formula 1: 99.44 % ionised at 300 K,
91.96 % at 150 K, 62.99 % at 100 K.

**`"altermatt2006"`**, the dopant-band model of Altermatt, Schenk and Heiser in its device form (Altermatt et al. 2006,
part II, Eq. 6a and 6b; Steinkemper et al. 2016, Eq. 1 to 3):

$$\frac{N^+}{N} = 1 - \frac{b\,c}{c + g\,N_\mathrm{band}\,e^{-E_\mathrm{dop}/kT}},\qquad
b = \frac{1}{1 + (N/N_b)^d},\qquad E_\mathrm{dop} = \frac{E_{\mathrm{dop},0}}{1 + (N/N_\mathrm{ref})^{c'}},$$

with c the majority-carrier density and N_band = N_c for a donor, N_v for an acceptor. The level moves to the band edge
and the bound fraction vanishes above the Mott density.

| dopant | E_dop,0 (eV) | N_ref (cm⁻³) | c′ | N_b (cm⁻³) | d | g | source |
|---|---|---|---|---|---|---|---|
| P | 0.0455 | 3 × 10¹⁸ | 2 | 6 × 10¹⁸ | 2.3 | 1/2 | part II, Table I (and part I) |
| As | 0.0537 | 4 × 10¹⁸ | 1.5 | 1.4 × 10¹⁹ | 3 | 1/2 | part II, Table I |
| B | 0.04439 | 1.7 × 10¹⁸ | 1.4 | 6 × 10¹⁸ | 2.4 | 1/4 | part II, Table I |
| Al | 0.069 | 7.1 × 10¹⁸ | 2.1 | 5 × 10¹⁸ | 2.9 | 1/4 | Steinkemper 2016, Table I |

Table III of part II belongs to the Sentaurus form of the model and is not used. The smallest ionised fraction at
300 K, reached between 2 × 10¹⁸ and 5 × 10¹⁸ cm⁻³: P 0.756, As 0.661, B 0.727, Al 0.453.

**As computed.** One dopant species. At equilibrium the majority density c solves the neutrality
c − n_i,eff²/c = N f(c) by bisection in ln c, repeated with the equilibrium of the bulk until the ionised density moves
by less than 10⁻¹⁴ of the doping (Schenk's narrowing depends on it). The ionised density replaces the chemical one in
n₀ and p₀, in Klaassen's and Dorkel–Leturcq's mobility and in Schenk's narrowing; the doping-only narrowing and mobility
fits keep the chemical density. Under injection the ionised density keeps its equilibrium value
({ref}`L71 <limit-l71>`).

## Mobility

Doping-only models (manual Eq. 243 to 248, Tables 46 to 49, and Mnatsakanov 2004) depend on the chemical dopant
densities and T, not on the carriers: they give D = V_t μ(T) at every excess density. Dorkel–Leturcq and Klaassen depend on the carriers. Every
mobility model other than `"pc3d"` runs on the solvers' variable-diffusivity equations ({doc}`silicon_models`).
T_n = T/300.

**`"lattice"`**: μ = μ_L T_n^−ζ.

| | μ_L (cm²/Vs) | ζ |
|---|---|---|
| electrons | 1417 | 2.5 |
| holes | 470.5 | 2.2 |

**`"masetti1983"`**: the lattice mobility with Masetti's doping law; only μ_L carries temperature (a 300 K fit):

$$\mu = \mu_{\min 1}\,e^{-P_c/N} + \frac{\mu_L T_n^{-\zeta} - \mu_{\min 2}}{1 + (N/C_r)^{\alpha}} - \frac{\mu_1}{1 + (C_s/N)^{\beta}}$$

| | μ_min1 | μ_min2 | μ_1 (cm²/Vs) | P_c | C_r | C_s (cm⁻³) | α | β |
|---|---|---|---|---|---|---|---|---|
| electrons | 52.2 | 52.2 | 43.4 | 0 | 9.68 × 10¹⁶ | 3.43 × 10²⁰ | 0.680 | 2.0 |
| holes | 44.9 | 0 | 29.0 | 9.23 × 10¹⁶ | 2.23 × 10¹⁷ | 6.10 × 10²⁰ | 0.719 | 2.0 |

**`"arora1982"`**: μ = A_min T_n^α_m + A_d T_n^α_d / [1 + (N/(A_N T_n^α_N))^(A_a T_n^α_a)].

| | A_min (cm²/Vs) | α_m | A_d (cm²/Vs) | α_d | A_N (cm⁻³) | α_N | A_a | α_a |
|---|---|---|---|---|---|---|---|---|
| electrons | 88 | −0.57 | 1252 | −2.33 | 1.25 × 10¹⁷ | 2.4 | 0.88 | −0.146 |
| holes | 54.3 | −0.57 | 407 | −2.23 | 2.35 × 10¹⁷ | 2.4 | 0.88 | −0.146 |

**`"reggiani2002"`** (University of Bologna; manual Table 49): with μ_L = μ_max T_n^(−γ + c T_n),

$$\mu = \mu_0 + \frac{\mu_L - \mu_0}{1 + (N_D/C_{r1})^{\alpha} + (N_A/C_{r2})^{\beta}} -
\frac{\mu_1}{1 + (N_D/C_{s1} + N_A/C_{s2})^{-2}},$$

μ_0 = (μ_0d N_D + μ_0a N_A)/(N_A + N_D) and μ_1 likewise. Each entry "v, e" below is v T_n^e. Electrons take the arsenic
column, or the phosphorus column with `dopant="P"`; holes the boron column.

| parameter | electrons, As | electrons, P | holes, B |
|---|---|---|---|
| μ_max (cm²/Vs) | 1441 | 1441 | 470.5 |
| c | −0.11 | −0.11 | 0 |
| γ | 2.45 | 2.45 | 2.16 |
| μ_0d (cm²/Vs) | 55.0, −0.6 | 62.2, −0.7 | 90.0, −1.3 |
| μ_0a (cm²/Vs) | 132.0, −1.3 | 132.0, −1.3 | 44.0, −0.7 |
| μ_1d (cm²/Vs) | 42.4, −0.5 | 48.6, −0.7 | 28.2, −2.0 |
| μ_1a (cm²/Vs) | 73.5, −1.25 | 73.5, −1.25 | 28.2, −0.8 |
| C_r1 (cm⁻³) | 8.9 × 10¹⁶, 3.65 | 8.5 × 10¹⁶, 3.65 | 1.3 × 10¹⁸, 2.2 |
| C_r2 (cm⁻³) | 1.22 × 10¹⁷, 2.65 | 1.22 × 10¹⁷, 2.65 | 2.45 × 10¹⁷, 3.1 |
| C_s1 (cm⁻³) | 2.9 × 10²⁰, 0 | 4.0 × 10²⁰, 0 | 1.1 × 10¹⁸, 6.2 |
| C_s2 (cm⁻³) | 7.0 × 10²⁰ | 7.0 × 10²⁰ | 6.1 × 10²⁰ |
| α | 0.68 | 0.68 | 0.77 |
| β | 0.72 | 0.72 | 0.719 |

**`"dorkel1981"`** (Dorkel and Leturcq 1981, Eq. 1 to 7): lattice, ionised-impurity and carrier–carrier scattering,

$$\mu_L = \mu_{L0}\,T_n^{-\alpha},\qquad
\mu_I = \frac{A\,T^{3/2}}{N}\left[\ln\!\left(1 + \frac{BT^2}{N}\right) - \frac{BT^2}{N + BT^2}\right]^{-1},\qquad
\mu_{ccs} = \frac{2\times10^{17}\,T^{3/2}}{\sqrt{pn}}\left[\ln\!\left(1 + 8.28\times10^{8}\,T^2 (pn)^{-1/3}\right)\right]^{-1},$$

$$X = \sqrt{\frac{6\,\mu_L(\mu_I + \mu_{ccs})}{\mu_I\,\mu_{ccs}}},\qquad
\mu = \mu_L\left[\frac{1.025}{1 + (X/1.68)^{1.43}} - 0.025\right],$$

with N the ionised dopant density and n, p the local densities (pn is floored at 1 cm⁻⁶, where the carrier–carrier
term is negligible).

| | μ_L0 (cm²/Vs) | α | A (cm⁻¹ V⁻¹ s⁻¹ K^−3/2) | B (cm⁻³ K⁻²) |
|---|---|---|---|---|
| electrons | 1430 | 2.20 | 4.61 × 10¹⁷ | 1.52 × 10¹⁵ |
| holes | 495 | 2.2 | 1.0 × 10¹⁷ | 6.25 × 10¹⁴ |

Its hole mobility is lower than Klaassen's above 10¹⁶ cm⁻³ (ratio 0.91 at 10¹⁶, 0.74 at 10¹⁷, 0.63 at 10¹⁸ cm⁻³): the
paper's hole parameters are fitted to Irwin's data, and the code reproduces the paper's own Fig. 5 (389.3 and
234.3 cm²/Vs at 10¹⁶ and 10¹⁷ cm⁻³ against 390 and 235). Its electrons are within 5 % of Klaassen's up to 10¹⁷ cm⁻³
({ref}`L70 <limit-l70>`).

**`"mnatsakanov2004"`** (Mnatsakanov, Levinshtein, Pomortseva and Yurkov 2004, Eq. 2 and 3 and the silicon
parameters of its table): a majority-carrier mobility,

$$\mu = \frac{\mu_{\max}\,B\,T_n^{\beta}}{1 + B\,T_n^{\alpha+\beta}},\qquad
B = \frac{\mu_{\min} + \mu_{\max}\,(N_g/N)^{\gamma}}{\mu_{\max} - \mu_{\min}},$$

with N the total dopant density, used here for both carriers. At 300 K it is the Caughey–Thomas form
μ_min + (μ_max − μ_min)/[1 + (N/N_g)^γ] (its Eq. 1); for N → 0 it is the lattice law μ_max T_n^−α, and for N → ∞ at
300 K it tends to μ_min. The paper gives it for 50 to 1000 K and 10¹³ to 10²⁰ cm⁻³.

| | μ_max (cm²/Vs) | μ_min (cm²/Vs) | N_g (cm⁻³) | γ | α | β |
|---|---|---|---|---|---|---|
| electrons | 1414.0 | 68.5 | 9.2 × 10¹⁶ | 0.71 | 2.42 | 0.26 |
| holes | 470.5 | 44.9 | 2.2 × 10¹⁷ | 0.72 | 2.20 | 0.36 |

At 300 K: 1183 and 429 cm²/Vs at 10¹⁶ cm⁻³, 277 and 152 cm²/Vs at 10¹⁸ cm⁻³ (electrons and holes). At 10¹⁸ cm⁻³ the
electron mobility rises with temperature at low temperature and falls above (226, 287, 277 and 243 cm²/Vs at 60, 200,
300 and 400 K), the maximum that heavily doped silicon shows. It is a law of majority carriers; for minority carriers
and under injection see {ref}`L70 <limit-l70>`.

**`"klaassen1992_arsenic"`**: Klaassen's model ({doc}`silicon_models`) with the arsenic column of the manual's
Table 56 for electrons: μ_max 1417, μ_min 52.2 cm²/Vs, N_ref 9.68 × 10¹⁶ cm⁻³, α 0.68; everything else as
`"klaassen1992"`.

## Radiative recombination and photon recycling

With `radiative` on ({doc}`silicon_models`), `b_low` sets the low-injection coefficient B_low(T):

| `b_low` | B_low (cm³/s) | B_low(300 K) |
|---|---|---|
| `"trupke2003_300K"` (default) | 4.73 × 10⁻¹⁵ at every temperature | 4.73 × 10⁻¹⁵ |
| `"trupke2003_fit"` | a cubic in log₁₀ T through Trupke's table (77 to 300 K) | 4.727 × 10⁻¹⁵ |
| `"nguyen2014"` | Nguyen, Baker-Finch and Macdonald 2014, Eq. 5 | 4.73 × 10⁻¹⁵ |

Nguyen 2014: log₁₀ B = Σ a_k T^k (k = 0 to 5, T in K):

| a_0 | a_1 | a_2 | a_3 | a_4 | a_5 |
|---|---|---|---|---|---|
| −9.65614 | −8.05258 × 10⁻² | 6.02695 × 10⁻⁴ | −2.29844 × 10⁻⁶ | 4.31934 × 10⁻⁹ | −3.16154 × 10⁻¹² |

It reproduces the paper's table (17 temperatures) within 1.01 %. B levels off above room temperature
(B(350 K)/B(300 K) = 0.954), where the cubic fit of Trupke's table keeps falling (4.26 × 10⁻¹⁵ at 350 K, outside its
range). The paper measured B n_i² and divided by Trupke's n_i; {func}`~picaflor.tmodels.b_ni2_nguyen2014` gives the
measured product (its Eq. 3) for a user who wants B consistent with another n_i model:

| b_0 | b_1 | b_2 | b_3 | b_4 | b_5 |
|---|---|---|---|---|---|
| −176.98 | 2.68812 | −1.8137 × 10⁻² | 6.56769 × 10⁻⁵ | −1.21382 × 10⁻⁷ | 8.99086 × 10⁻¹¹ |

(log₁₀ of B n_i² in cm⁻³/s.)

(temperature-photon-recycling)=
**Photon recycling.** `photon_recycling` multiplies the radiative rate by 1 − f, f being the fraction of the emitted
photons that the wafer absorbs again (band to band). Two parameterisations are coded; both need `radiative` on.

*Niewelt et al. 2022* (`"niewelt2022_planar"`, `"niewelt2022_diffuse"`; Eq. 12 and 13): fits at 300 K of f_PR against
the wafer thickness w in cm (10⁻⁴ to 0.1 cm), with L = log₁₀ w:

| option | f_PR | coefficients |
|---|---|---|
| `"niewelt2022_planar"` (mirror-like planar faces) | a + b L − c Δn^d, Δn held at 10¹⁷ cm⁻³ above it | a = 0.9835, b = 0.006841, c = 4.554 × 10⁻⁹, d = 0.4612 |
| `"niewelt2022_diffuse"` (textured faces) | a + b L³ + c L² + d L | a = 0.8681, b = −0.0411, c = −0.2393, d = −0.117 |

Δn is the excess density Γ of the node. At 180 µm: f_PR = 0.972 (planar) and 0.562 (diffuse). A thickness outside
1 µm to 1 mm is refused.

*Fell et al. 2021* (`"fell2021_planar"`, `"fell2021_diffuse"`; {func}`~picaflor.tmodels.f_reabs_fell2021`): the model
itself, at the device's temperature, thickness and carrier densities. The spontaneous emission per photon energy E is
taken at equilibrium, r(E) ∝ E² n_r² α_bb/(exp(E/kT) − 1) (the split of the quasi-Fermi levels is a common factor). A
ray emitted uniformly over the depth, along a direction of oblique optical depth x = αW/cos θ, between faces of mean
internal reflectance R, is absorbed again with the probability (the paper's Eq. 16)

$$f(x, R) = 1 - \frac{1 - e^{-x}}{x}\left[1 - \frac{R\,(1 - e^{-x})}{1 - R\,e^{-x}}\right],$$

with α = α_bb + α_FCA. The paper prints its Eq. 15 with "− 1" inside the last bracket; the series it sums and Eq. 16
give "1 − …", which the code follows.

- Diffuse (textured) faces, Eq. 14 and 17: f(−ln T_n, 1 − 1/n_r²) with the Lambertian pass transmission
  T_n = e^{−x}(1 − x) + x² E₁(x), x = αW.
- Planar faces to air, Eq. 18: isotropic emission is uniform in μ = cos θ; rays with μ below
  μ_c = (1 − 1/n_r²)^{1/2} are totally reflected and absorbed again; inside the cone Eq. 16 is used with the unpolarised
  Fresnel reflectance,

$$f_\mathrm{planar} = \mu_c + \int_{\mu_c}^{1} f\!\left(\frac{\alpha W}{\mu}, R_F(\mu)\right) d\mu,\qquad
R_F = \tfrac12\left[\left(\frac{n_r\mu - u}{n_r\mu + u}\right)^2 + \left(\frac{n_r u - \mu}{n_r u + \mu}\right)^2\right],$$

  u = cos θ in air, the integral by 48-point Gauss–Legendre in u on (0, 1), where R_F is smooth.
- The total (Eq. 19) is the band-to-band share of what is absorbed, averaged over the emission:
  f = ∫ f(λ) α_bb/(α_bb + α_FCA) r dE / ∫ r dE, from 700 to 1450 nm in 2 nm steps.

α_bb and n_r are those of Green 2022 at the temperature ({doc}`temperature_device`; the paper used Schinke 2015);
α_FCA = σ_n n + σ_p p with `fca_model` and `fca_t_law` if `fca_model` is set, otherwise Baker-Finch 2014
({doc}`free_carrier_absorption`), the paper's choice. The carrier densities are uniform, n = n₀ + Δn and p = p₀ + Δn.
{class}`~picaflor.simodels.BulkPhysics` tabulates f once against Δn (0, and 10¹² to 10¹⁹ cm⁻³ with 4 nodes per decade) and
interpolates linearly in log₁₀ Δn, held at the ends.

Checked against: Eq. 16 against the depth average it sums (10⁻⁹); the planar form against a Monte-Carlo ray tracer of a
mirror-faced wafer (largest difference 0.0003 at αW = 0.01, 0.1 and 1); Niewelt's fits at 300 K (n-type 10¹⁴ cm⁻³, 50 to
400 µm; largest difference 0.0048); the diffuse curves of the paper's Fig. 6 (1 − f at 10 and 1000 µm, 10¹⁶ cm⁻³
acceptors assumed: 0.912 and 0.382 at 250 K, 0.827 and 0.224 at 300 K, 0.723 and 0.142 at 350 K, against 0.92, 0.38,
0.83, 0.23, 0.72 and 0.14 read from the figure). f rises with thickness and with temperature.

At 180 µm and 300 K with 10¹⁶ cm⁻³ holes: f = 0.560 (diffuse) and 0.904 (planar). With planar faces most of the
emission is trapped, and the free carriers take part of it on its long paths: f(planar) is 0.961, 0.947 and 0.904 for
10¹⁴, 10¹⁵ and 10¹⁶ cm⁻³ holes, where the diffuse value hardly changes (0.562 to 0.560). See
{ref}`L76 <limit-l76>`.

Both parameterisations act in the edge cells as in the unit cell ({doc}`temperature_device`).

## Auger recombination

`intrinsic` selects the Auger law. Niewelt 2022 and PC3D's single coefficient are on {doc}`silicon_models`. Each rate
below vanishes at equilibrium.

**`"black2026"`** (Black, Zhu, Hameiri and Macdonald 2026, Eq. 7 to 14, Table 1; measured from 117 to 463 K):

$$R = (np - n_{i,\mathrm{eff}}^2)\,(C_{n0}\,g_{eeh}\,n + C_{p0}\,g_{ehh}\,p),$$

$$C_{n0} = C_{0,eeh,\mathrm{dir}}\,e^{-E_a/kT} + C_{0,eeh,\mathrm{pa}}\left[1 + \frac{2}{e^{\hbar\omega_{eeh}/kT} - 1}\right],\qquad
C_{p0} = C_{0,ehh,\mathrm{pa}}\left[1 + \frac{2}{e^{\hbar\omega_{ehh}/kT} - 1}\right],$$

$$g_x = 1 + \frac{g_{\max,x}(T) - 1}{1 + [(n + p)/N_\mathrm{ref}(T)]^{\theta}},\qquad
g_{\max,x}(T) = g_{\max,x,\infty}\left\{1 + A\,e^{-(T/T_\mathrm{ref})^{\alpha}}\right\},\qquad
N_\mathrm{ref}(T) = N_\mathrm{ref,300}\left(\frac{T}{300}\right)^{\beta}.$$

| C_0,eeh,dir (cm⁶/s) | E_a (eV) | C_0,eeh,pa (cm⁶/s) | ħω_eeh (eV) | C_0,ehh,pa (cm⁶/s) | ħω_ehh (eV) |
|---|---|---|---|---|---|
| 1.02 × 10⁻³¹ | 0.0028 | 9.71 × 10⁻³² | 0.0212 | 4.51 × 10⁻³² | 0.021 |

| g_max,eeh,∞ | g_max,ehh,∞ | A | T_ref (K) | α | N_ref,300 (cm⁻³) | θ | β |
|---|---|---|---|---|---|---|---|
| 1.629 | 1.815 | 880.9 | 17.51 | 0.6434 | 4 × 10¹⁷ | 2 | 4 |

At 300 K: C_n0 = 3.4147 × 10⁻³¹ and C_p0 = 1.1708 × 10⁻³¹ cm⁶/s (Niewelt's 3.41 × 10⁻³¹ and 1.17 × 10⁻³¹), g_max
4.4811 and 4.9928. The authors call the T⁴ law of N_ref tentative. The paper's empirical ambipolar coefficient,
C_amb = c [1 + a e^(−(T/T₁)^p)](1 + T/T₂), is {func}`~picaflor.tmodels.c_amb_black2026_empirical` (a description of the
measurement, not an option):

| c (cm⁶/s) | a | T₁ (K) | p | T₂ (K) |
|---|---|---|---|---|
| 2.290 × 10⁻³¹ | 811.7 | 18.17 | 0.6498 | 122.6 |

It gives 1.3140 × 10⁻²⁹, 2.1100 × 10⁻³⁰, 2.0708 × 10⁻³⁰ and 1.3379 × 10⁻³⁰ cm⁶/s at 117, 300, 303.15 and 463 K; the
model above stays within 0.78 % of it over the measured range.

**`"sentaurus"`** (manual Eq. 417 to 419, Table 78): R = (C_n n + C_p p)(np − n_i,eff²) with
C = (A + B T_n + C T_n²)[1 + H exp(−n/N_0)] (p for holes):

| | A (cm⁶/s) | B (cm⁶/s) | C (cm⁶/s) | H | N_0 (cm⁻³) |
|---|---|---|---|---|---|
| electrons | 6.7 × 10⁻³² | 2.45 × 10⁻³¹ | −2.2 × 10⁻³² | 3.46667 | 10¹⁸ |
| holes | 7.2 × 10⁻³² | 4.5 × 10⁻³³ | 2.63 × 10⁻³² | 8.25688 | 10¹⁸ |

**`"richter2012"`** (Richter et al. 2012, the Auger terms of Eq. 18 and 19; 300 K):

$$R = (np - n_{i,\mathrm{eff}}^2)\left(C_n\,g_{eeh}\,n_0 + C_p\,g_{ehh}\,p_0 + C_\Delta\,\Delta n^{e_\Delta}\right),\quad
g_{eeh} = 1 + G_n\left\{1 - \tanh\left[(n_0/N_{0,n})^{e_n}\right]\right\},$$

g_ehh likewise with p₀, Δn = Γ. The paper's radiative term is the `radiative` option.

| C_n (cm⁶/s) | C_p (cm⁶/s) | C_Δ | e_Δ | G_n | N_0,n (cm⁻³) | e_n | G_p | N_0,p (cm⁻³) | e_p |
|---|---|---|---|---|---|---|---|---|---|
| 2.5 × 10⁻³¹ | 8.5 × 10⁻³² | 3.0 × 10⁻²⁹ | 0.92 | 13 | 3.3 × 10¹⁷ | 0.66 | 7.5 | 7.0 × 10¹⁷ | 0.63 |

**`"kerr2002"`** (Kerr and Cuevas 2002, Eq. 20; 300 K): R = (np − n_i,eff²)(C_n n₀^e₀ + C_p p₀^e₀ + C_Δ Δn^e_Δ) with
C_n = 1.8 × 10⁻²⁴, C_p = 6 × 10⁻²⁵, e₀ = 0.65, C_Δ = 3 × 10⁻²⁷, e_Δ = 0.8. The paper writes np; np − n_i,eff² gives a zero
rate at equilibrium (a relative difference of n_i,eff²/np).

**`"altermatt1997"`** (Altermatt et al. 1997, Eq. 5a to 6, Table I; 70 to 400 K, fitted to low-injection lifetimes):

$$R = (C_n\,g_{eeh}\,n + C_p\,g_{ehh}\,p)(np - n_{i,\mathrm{eff}}^2),\quad
g_{eeh} = 1 + (g_{\max,n} - 1)\left\{1 - \tanh\left[(n/N_0)^{e_n}\right]\right\},$$

g_ehh likewise with p and e_p; g_max,n = a_n T^b_n, g_max,p = a_p T^b_p; C_p = c_0 + c_1 T + c_2 T²; C_n is that of
Dziewior and Schmid without a temperature law.

| C_n (cm⁶/s) | c_0 (cm⁶/s) | c_1 (cm⁶/(s K)) | c_2 (cm⁶/(s K²)) | a_n | b_n | a_p | b_p | N_0 (cm⁻³) | e_n | e_p |
|---|---|---|---|---|---|---|---|---|---|---|
| 2.8 × 10⁻³¹ | 7.91 × 10⁻³² | −4.13 × 10⁻³⁵ | 3.59 × 10⁻³⁷ | 235548 | −1.5013 | 564812 | −1.6546 | 5 × 10¹⁶ | 0.34 | 0.29 |

The paper has no high-injection term: above the doping the low-injection form is evaluated at n and p.

At 300 K, 10¹⁶ cm⁻³ p-type, low injection, the Auger rate relative to Niewelt 2022 is 1.02 (Black 2026), 1.19 (Richter
2012), 1.65 (Sentaurus), 2.65 (Kerr–Cuevas 2002) and 3.57 (Altermatt 1997).

## SRH recombination

**Lifetime laws.** `srh_tau_law` makes the device's τ_n, τ_p, every level of `srh_levels` and the boron–oxygen level
follow the temperature; the values entered are then those at 300 K. It does not act on a lifetime table or on the
defect library (each defect has its own law). With T_n = T/300 and c = `srh_tau_coeff`:

| `srh_tau_law` | τ(T)/τ(300 K) | source |
|---|---|---|
| `"none"` (default) | 1 | |
| `"power"` | T_n^c | manual Eq. 380 to 383 |
| `"exp"` | exp[c (T_n − 1)] | manual Eq. 380 to 383 |
| `"multiphonon"` | T_n^−1/2 exp[(c/k)(1/T − 1/300)], c = E_∞ in eV | Rein 2005, Eq. 3.14, 3.15 |

The multiphonon law is a capture cross-section σ_∞ exp(−E_∞/kT) with a thermal velocity ∝ T^1/2. A constant cross-section
is `"power"` with c = −0.5; cascade capture, σ ∝ T^α, is `"power"` with c = −α − 0.5. The manual states that no law is
universal; `srh_tau_coeff` has no default.

**A level given from the conduction band.** {func}`~picaflor.tmodels.level_from_ec` turns a depth E_c − E_t into the
E_t − E_i that `srh_levels` takes, at a temperature:
E_t − E_i = E_g/2 − (E_c − E_t) − (kT/2) ln(N_v/N_c), so that n₁ = N_c exp[−(E_c − E_t)/kT].

(temperature-defect-library)=
**Defect library.** `srh_defects = (("Fe_i", 1e12), ...)` adds the levels of metal impurities at the densities given
(cm⁻³) ({data}`picaflor.tmodels.DEFECTS`):

$$\tau_{n0} = \frac{1}{N_t\,\sigma_n(T)\,v_\mathrm{th}(T)},\quad \tau_{p0} = \frac{1}{N_t\,\sigma_p(T)\,v_\mathrm{th}(T)},\quad
v_\mathrm{th} = v_{300}\,(T/300)^{1/2},$$

each level E_t − E_i from its distance to its band edge with `eg_model` and `dos_model` (which it needs). Both
cross-sections follow the defect's law from their values at 300 K (their ratio is taken as constant). v₃₀₀ is the
thermal velocity the source used to turn its measured lifetimes into cross-sections, so that 1/(N_t σ v_th) is the
source's lifetime: 1.0 × 10⁷ cm/s for Rein's entries, 1.1 × 10⁷ cm/s for chromium.

| name | level | σ_n (cm²) | σ_p (cm²) | σ(T)/σ(300 K) | v₃₀₀ (cm/s) | source |
|---|---|---|---|---|---|---|
| `"Ti"` | E_v + 0.289 eV | 2.3 × 10⁻¹⁵ | 1.9 × 10⁻¹⁶ | T_n^−1.6 | 10⁷ | Rein 2005, Table 6.1 |
| `"Mo"` | E_v + 0.317 eV | 7.8 × 10⁻¹⁵ | 6.0 × 10⁻¹⁶ | T_n^−1.6 | 10⁷ | Rein 2005, Table 6.1 |
| `"Fe_i"` | E_v + 0.394 eV | 3.6 × 10⁻¹⁵ | 7.0 × 10⁻¹⁷ | exp[−(0.024 eV/k)(1/T − 1/300)] | 10⁷ | Rein 2005, Table 6.1 |
| `"FeB"` | E_c − 0.260 eV | 2.5 × 10⁻¹⁵ | 5.5 × 10⁻¹⁵ | 1 | 10⁷ | Rein 2005, Table 6.1 |
| `"Ni_p"` | E_c − 0.400 eV | 5.6 × 10⁻¹⁷ | 8.0 × 10⁻¹⁷ | T_n^−2.4 | 10⁷ | Rein 2005, Table 6.1 |
| `"Ni_n"` | E_v + 0.189 eV | 4 × 10⁻¹² | 1.1 × 10⁻¹⁵ | T_n^−2.5 | 10⁷ | Rein 2005, Table 6.1 |
| `"Cr_i"` | E_c − 0.24 eV | 2.4 × 10⁻¹⁴ | 8 × 10⁻¹⁵ | 1 | 1.1 × 10⁷ | Sun, Rougieux and Macdonald 2014, Table II |
| `"CrB"` | E_v + 0.27 eV | 3.8 × 10⁻¹⁴ | 7 × 10⁻¹⁵ | 1 | 1.1 × 10⁷ | Sun, Rougieux and Macdonald 2014, Table II |
| `"Cr_i_schmidt2007"` | E_c − 0.24 eV | 2 × 10⁻¹⁴ | 4 × 10⁻¹⁵ | 1 | 1.1 × 10⁷ | Schmidt et al. 2007 |
| `"CrB_schmidt2007"` | E_v + 0.28 eV | 5 × 10⁻¹⁵ | 10⁻¹⁴ | 1 | 1.1 × 10⁷ | Schmidt et al. 2007 |

Rein's cross-sections are taken as values at 300 K, as the book states for iron. Interstitial iron at 10¹² cm⁻³ gives
τ_n0 = 27.8 µs at 300 K.

Chromium has two entries per state. Sun, Rougieux and Macdonald 2014 reassessed both states at room temperature and
give no temperature law; Schmidt et al. 2007 fitted lifetimes from 25 to 149 °C (interstitial chromium) and 25 to
70 °C (chromium–boron pairs) with cross-sections independent of temperature, and their entries carry the cross-sections
of their abstract, as Sun's table quotes them. No law is applied to either (σ(T)/σ(300 K) = 1; the thermal velocity
still carries T^1/2). The lifetimes the papers report are reproduced: Schmidt's τ_p0 of interstitial chromium at
8.5 × 10¹² cm⁻³ is 2.67 µs (paper 3 ± 1 µs), its τ_n0 of the pairs at 1.2 × 10¹³ cm⁻³ 1.52 µs (paper 1.7 ± 0.2 µs).
`"Cr_i"` at 10¹² cm⁻³ gives τ_n0 = 3.79 µs and τ_p0 = 11.4 µs.

The boron–oxygen defect is `bo_defect` ({doc}`silicon_models`). See {ref}`L75 <limit-l75>`.

(temperature-fermi-dirac)=
## Fermi–Dirac statistics in the bulk

`statistics="fermi_dirac"` replaces Boltzmann's relations in the quasi-neutral bulk of the 1D, 2D and 3D solvers:

$$n = N_c F_{1/2}(\eta_n),\quad p = N_v F_{1/2}(\eta_p),\qquad
pn = n_{i,\mathrm{eff}}^2\,\gamma_n\gamma_p\,e^{V/V_t},\quad \gamma = F_{1/2}(\eta)\,e^{-\eta},\qquad
D = \mu V_t\,g,\quad g = \frac{F_{1/2}(\eta)}{F_{-1/2}(\eta)}.$$

F_1/2 and F_−1/2 are computed by Gauss–Legendre quadrature (48 points on 24 panels) and tabulated in η from −30 to 30;
γ(u) and g(u), u = n/N_c or p/N_v, are interpolated in ln u by cubic splines and are 1 below the table. The term
V_t ln(γ_n γ_p) is added to the band-gap narrowing inside the bulk models, so the solvers take n_i,eff²(Γ) and D(Γ) as
with any narrowing model; it needs `dos_model`.

| u | 10⁻⁴ | 0.1 | 1 |
|---|---|---|---|
| γ | 0.99996 | 0.965 | 0.706 |

g = 1.035 at u = 0.1; γ = 0.884 for 10¹⁹ cm⁻³ electrons at 300 K. In a wafer cell the bulk is far from degenerate:
V_oc moves by +0.0003 mV (PERC 2D) and −0.0039 mV (IBC 3D).

The option acts in the quasi-neutral bulk only. The ionisation formulas and the recombination laws are unchanged, and
the surfaces, where the degenerate regions are, stay described by their J0 tables and laws ({ref}`L4 <limit-l4>`).
picaflor-s, which solves those regions, has Fermi–Dirac statistics of its own ({doc}`../picaflor_s/modelling/statistics`).

## Sources

The Sentaurus Device User Guide, version M-2016.12 (Synopsys), for the Sentaurus gap and densities of states, the
doping-only narrowing, the fixed-level ionisation, the doping-only mobility models and their parameters (from Masetti,
Arora, Slotboom, del Alamo, Bennett and Wilson, Jain and Roulston and the University of Bologna as the manual gives
them), the Sentaurus Auger law and the power and exponential lifetime laws; the papers in {doc}`../references`, section
"Temperature-dependent silicon models".

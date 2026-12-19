# Temperature and free-carrier absorption options

In PC3S, `temperature_c` changes V_t, n_i (PC3S's own law through `ni25`) and the mobilities; every other input is used
as entered ({doc}`materials`). picaflor-s adds opt-in options that make more of the model follow the temperature, and
free-carrier absorption in the photogeneration ({mod}`picaflor_s.temperature`). Each is off at its default, where picaflor-s is
PC3S. picaflor-s keeps its own copies of the coefficients (it imports nothing from picaflor); they equal those of
{mod}`picaflor.tmodels`, whose pages give the sources in full ({doc}`../../modelling/temperature_models`,
{doc}`../../modelling/free_carrier_absorption`). Temperatures in kelvin, T₂₅ = 298.15 K.

| field | default | other values |
|---|---|---|
| `ni_model` | `"PC3S"` | `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"` |
| `auger_model` | `"constant"` | `"niewelt2022"`, `"black2026"`, `"altermatt1997"`, `"sentaurus"` |
| `ionization` | `"full"` | `"incomplete"` ({doc}`statistics`), `"altermatt2006"` with `donor` and `acceptor` |
| `fca_model`, `fca_t_law` | `"none"`, `"linear"` | `"baker_finch2014"`, `"sturm_reaves1992"`; `"none"` |
| {meth}`~picaflor_s.device.PC3SDevice.with_temperature` | | converts inputs that hold at one temperature |

## Intrinsic density

`ni_model` replaces PC3S's parabola in ln n_i against 1/T by a published fit pinned to `ni25` at 25 °C by a rigid
offset of the band gap:

$$n_i(T) = n_{i,\mathrm{fit}}(T)\left[\frac{n_{i,25}}{n_{i,\mathrm{fit}}(T_{25})}\right]^{T_{25}/T}.$$

| fit | n_i,fit (cm⁻³) | a (cm⁻³) | b | c (K) | range (K) |
|---|---|---|---|---|---|
| `"sproul1991"` | a (T/300)^b exp(−c/T) | 9.15 × 10¹⁹ | 2 | 6880 | 275 to 375 |
| `"misiakos1993"` | a (T/300)^b exp(−c/T) | 5.29 × 10¹⁹ | 2.54 | 6726 | 78 to 340 |
| `"sproul1993"` | a T^b exp(−E_g/2kT) | 1.640 × 10¹⁵ | 1.706 | | 77 to 400 |
| `"trupke2003"` | a T^b exp(−E_g/2kT) | 2.9135 × 10¹⁵ | 1.6 | | 77 to 300 |

E_g is Green 1990's three-range gap, with which the last two were fitted. picaflor-s does not warn outside a range
({ref}`LS18 <limit-ls18>`).

## Auger recombination

`auger_model` replaces the two constant coefficients `auger_n`, `auger_p` by a law evaluated at the device temperature
from the local densities, for the rate (C_n g_eeh n + C_p g_ehh p) times picaflor-s's excess (pn − n_ie²):

| `auger_model` | coefficients |
|---|---|
| `"niewelt2022"` | C_n = 3.41 × 10⁻³¹, C_p = 1.17 × 10⁻³¹ cm⁶/s; g = 1 + (g_max − 1)/(1 + ((n + p)/N_ref)²), g_max 4.38 and 4.88, N_ref = 4 × 10¹⁷ cm⁻³; 300 K |
| `"black2026"` | the screened coefficients, enhancement and N_ref(T) of Black et al. 2026 ({doc}`../../modelling/temperature_models`); 117 to 463 K |
| `"altermatt1997"` | C_n = 2.8 × 10⁻³¹ cm⁶/s, C_p(T) = 7.91 × 10⁻³² − 4.13 × 10⁻³⁵ T + 3.59 × 10⁻³⁷ T², g_max,n = 235548 T^−1.5013, g_max,p = 564812 T^−1.6546, tanh factors with N_0 = 5 × 10¹⁶ cm⁻³ and exponents 0.34, 0.29; 70 to 400 K |
| `"sentaurus"` | the Sentaurus temperature polynomial with its injection factor (manual Table 78) |

The laws are analytic in n and p, so the Newton solver differentiates them by its complex steps. On picaflor-s's default
emitter, dark at 0.5 V, the recombination is 1.23 times that with the constant coefficients for Niewelt 2022 and Black
2026, 1.12 for Altermatt 1997 and 1.14 for Sentaurus. See {ref}`LS19 <limit-ls19>`.

## Dopant ionisation

`ionization = "altermatt2006"` is the dopant-band model of Altermatt, Schenk and Heiser 2006 (part II, Table I;
aluminium from Steinkemper et al. 2016), with `donor` (`"P"` or `"As"`) and `acceptor` (`"B"` or `"Al"`), written in the
reduced Fermi energy η of the majority band so that it holds with either statistics:

$$\frac{N^+}{N} = 1 - b\left[1 - \frac{1}{1 + e^{\eta + E_\mathrm{dop}/kT}/g}\right],\qquad
b = \frac{1}{1 + (N/N_b)^d},\qquad E_\mathrm{dop} = \frac{E_{\mathrm{dop},0}}{1 + (N/N_\mathrm{ref})^{c'}},$$

η = (E_F − E_c)/kT for donors, (E_v − E_F)/kT for acceptors. With Boltzmann statistics, e^η = n/N_c and the expression is
that of the silicon engine. It needs `nc` and `nv`.

| dopant | E_dop,0 (eV) | N_ref (cm⁻³) | c′ | N_b (cm⁻³) | d | g |
|---|---|---|---|---|---|---|
| P | 0.0455 | 3 × 10¹⁸ | 2 | 6 × 10¹⁸ | 2.3 | 1/2 |
| As | 0.0537 | 4 × 10¹⁸ | 1.5 | 1.4 × 10¹⁹ | 3 | 1/2 |
| B | 0.04439 | 1.7 × 10¹⁸ | 1.4 | 6 × 10¹⁸ | 2.4 | 1/4 |
| Al | 0.069 | 7.1 × 10¹⁸ | 2.1 | 5 × 10¹⁸ | 2.9 | 1/4 |

On the default emitter, dark at 0.5 V, the recombination is 0.983 times that with full ionisation. Unlike the silicon
engine's bulk, picaflor-s solves the ionised density with the local state everywhere. See {ref}`LS20 <limit-ls20>`.

## A device at another temperature

{meth}`PC3SDevice.with_temperature(T, dos, auger, srh_law, srh_coeff, optics) <picaflor_s.device.PC3SDevice.with_temperature>`
returns a copy at T. n_i, the mobilities, Schenk's narrowing and the laws above follow T by themselves; each argument
converts an input that holds at one temperature only, by the ratio of its law at the new and the old temperature:

| argument | converts | law |
|---|---|---|
| `dos="green1990"` | `nc`, `nv` | N_c = 2.86 × 10¹⁹ (T/300)^1.58, N_v = 3.10 × 10¹⁹ (T/300)^1.85 (Green 1990) |
| `dos="t32"` | `nc`, `nv` | (T/300)^3/2 |
| `auger="altermatt1997"` | `auger_p` | C_p(T) above; `auger_n` has no temperature law there |
| `srh_law`, `srh_coeff` | `tau_n_us`, `tau_p_us` | `"power"` (T/300)^c, `"exp"` exp[c(T/300 − 1)], `"multiphonon"` (T/300)^−1/2 exp[(c/k)(1/T − 1/300)] |
| `optics="green2022"` | the absorption column of `spectrum` | the measured coefficients of Green 2022 ({doc}`../../modelling/temperature_device`) |

With no argument only the temperature changes. Each conversion is a ratio, so a temperature is best taken from the
device at the temperature its inputs were entered for.

## Free-carrier absorption

`fca_model` adds the absorption of the region's free carriers to the photogeneration. PC3S's ray generation
G = Φ a_si e^(−a_si s) becomes

$$G = \Phi\,a_{si}\,e^{-(a_{si} + a_f)\,s},\qquad a_f = \sigma_n\,\bar n + \sigma_p\,\bar p,$$

the light being absorbed with the total coefficient and generating the band-to-band share. σ_n, σ_p are the
cross-sections of the silicon engine ({doc}`../../modelling/free_carrier_absorption`; `fca_t_law` as there) and n̄,
p̄ the mean carrier densities of the silicon of the box: from the net doping before a solve; `PC3S.solve()` then computes
the generation again from the solved densities until its total stays within 10⁻⁹ (at most three passes; two on the
default emitter, where the generation moves by −9 × 10⁻⁷). PC3S's rays have one absorption coefficient per wavelength,
hence the mean and not the local density ({ref}`LS21 <limit-ls21>`). {meth}`~picaflor_s.solver.PC3S.fca_mean_densities`
returns n̄, p̄.

**Hand-over to the wafer.** {meth}`PC3S.free_carriers() <picaflor_s.solver.PC3S.free_carriers>` returns, after a solve, the
free carriers of the region in the form the silicon engine's `Physics.fca_front` and `fca_rear` take: the sheet
densities N_e = ∫(n − n_bulk), N_h = ∫(p − p_bulk) per projected area (not below 0), and for a planar region the profile,
rows (z in µm, n − n_bulk, p − p_bulk). The surface nodes carry PC3S's Debye-length adjustment, as its recombination does:
without it a surface charge of 10¹² cm⁻² raised the sheet of the default emitter by 7.5 % at resolution 20; with it the
sheet is 5.290 × 10¹⁴ cm⁻² against 5.285 × 10¹⁴ cm⁻² of donors. A dark solve gives the densities without injection.

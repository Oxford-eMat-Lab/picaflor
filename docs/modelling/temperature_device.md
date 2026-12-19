# A cell at another temperature

A device holds inputs that belong to one temperature: the J01 and J02 tables of its surfaces, the absorption column
of its spectrum, its lifetimes and n_i. {meth}`PC3DDevice.with_temperature <picaflor.device.PC3DDevice.with_temperature>`
returns the device at another temperature. This page describes what it changes, the preset of models that follow the
temperature, the sweeps and coefficients built on it, and a full cell at another temperature. The material models are
on {doc}`temperature_models`.

## Two routes

| device | `with_temperature(T)` |
|---|---|
| `enable_temperature_model = "Enable"` | PC3D's temperature model ({doc}`materials`): n_i from its three-point law, the absorption edge by its Varshni shift, the lifetimes by a power law, J01, J02 and G_sh by powers of the n_i ratio, rounded as PC3D rounds its cells. The `Physics` laws below are not used. |
| disabled, and `Physics.skin_tlaw` or `optics_tlaw` set | the laws of the device's `Physics` ({func}`~picaflor.tmodels.device_at_temperature`), below |
| disabled, neither set | only `temperature_c` changes |

In every route the bulk models of `Physics` ({doc}`temperature_models`) are evaluated at the new temperature when the
simulation is set up, and so are the contact laws (MIS, Schottky, transport-layer stacks) and the surface SRH and
fixed-charge laws, which contain the temperature in their formulas. What does not follow by itself is what the device
holds as numbers: the surface tables and the absorption column.

A temperature is always taken from the device at its own temperature, never through a chain of conversions: the J0
tables belong to the temperature of the device they were entered for, and the shift of the absorption edge is not
reversible on the table (below).

## Surfaces

**`skin_tlaw = "nieff"`** scales the J01 and J02 tables of the two surfaces with the equilibrium effective intrinsic
density of the device's own models:

$$J_{01}(T) = J_{01}(T_0)\,r^2 a,\qquad J_{02}(T) = J_{02}(T_0)\,r\sqrt{a},\qquad G_{sh}\ \text{unchanged},\qquad
r = \frac{n_{i,\mathrm{eff}}(T)}{n_{i,\mathrm{eff}}(T_0)},$$

with T₀ the temperature of the device the tables belong to and n_i,eff at equilibrium
({func}`~picaflor.tmodels.equilibrium_nieff`). This is PC3D's surface law (exponents 2, 1 and 0 of the n_i ratio) with the
n_i of the chosen models and without PC3D's rounding. a = 1 unless the activation term is set:

$$a = \left(\frac{T}{T_0}\right)^{\gamma}\exp\!\left[-\frac{E_a}{k}\left(\frac{1}{T} - \frac{1}{T_0}\right)\right],$$

γ = `skin_gamma`, E_a = `skin_ea` (eV), two parameters of the user for a surface whose J0 does not follow n_i,eff²
alone; they have no source in the engine. On the PERC example γ = 1 changes dV_oc/dT by −0.063 mV/K.

The law edits the two surfaces' tables and, on a face given as a layout, the regions of that layout: the background and
every feature get the same factors on J01 and J02 ({meth}`~picaflor.layout.SurfaceLayout.scaled`; geometry, contacts, sheet
resistance and optical properties as entered). PC3D's temperature model does the same with its own factors on the
J01, J02 and G_sh of each face. The injection tables `skin_j0_front` and `skin_j0_rear` are factors on J01 and follow
it.

(temperature-fixed-j0)=
**Fixed J0 tables give the wrong sign.** With a temperature-dependent `ni_model` and the surface tables held fixed (PC3D's
temperature model disabled and `skin_tlaw = "none"`), n_i,eff rises with the temperature while J01 does not, so the
surface recombination at a given pn falls and V_oc rises with the temperature: on the PERC 2D example dV_oc/dT is
+1.06 mV/K, on the TOPCon 2D example +1.35 mV/K, against −2.08 and −1.91 mV/K with the law. Such a device gives
coefficients of the wrong sign without a warning. Use `skin_tlaw = "nieff"` (it is in `Physics.temperature_set()`), or
PC3D's temperature model. See {ref}`L64 <limit-l64>`.

## Optics

`optics_tlaw` changes the absorption column of the spectrum table:

**`"green2022"`** multiplies it by f(λ, T)/f(λ, T_dev), f being the measured temperature dependence of the absorption
coefficient of lightly doped silicon (Green 2022, Table 1 and Eq. 3 and 4, with the corrigendum):

$$f(\lambda, T) = \begin{cases} \exp[c_\alpha(\lambda)\,(T - T_0)] & \lambda \le 1030\ \mathrm{nm} \\
(T/T_0)^{c_\alpha(\lambda)\,T_0} & \lambda > 1030\ \mathrm{nm} \end{cases}\qquad T_0 = 298.15\ \mathrm{K},$$

with c_α = (1/α) dα/dT at 25 °C tabulated every 10 nm from 250 to 1450 nm, interpolated linearly in wavelength and held
at its end values outside the table. The exponential law is the paper's choice from 990 to 1030 nm and in the direct
region, the power law from 1030 to 1300 nm, where a phonon is absorbed. The factor is exact at the device's own
temperature and reversible. Size: c_α = 91 × 10⁻⁴ K⁻¹ at 1000 nm (α × 1.375 from 25 to 60 °C) and 357 × 10⁻⁴ K⁻¹ at
1200 nm. The table's α at 25 °C, extrapolated with its coefficients to 295 K and 300 K, agrees with the paper's own
columns at those temperatures within 0.36 % up to 1310 nm and 5.1 % beyond (two printed digits). The table itself is
{func}`~picaflor.tmodels.alpha_green2022`; the refractive index with its coefficient, n(T) = n(25 °C) exp[c_n (T − T₀)], is
{func}`~picaflor.tmodels.n_green2022` (for the user's own optics; no solve uses an index).

**`"eg_shift"`** shifts the absorption edge rigidly by the change of the band gap of `eg_model`, as PC3D's temperature
model does with its own gap law: α(λ, T) = α(λ′, T₀) with λ′ = λ/(1 − ΔE λ/hc), ΔE = E_g(T) − E_g(T₀), interpolated on
the table's own wavelengths in ln α. The shift is not reversible on the table: 25 → 60 → 25 °C is up to 5.9 % off at
1180 nm ({ref}`L65 <limit-l65>`).

On the PERC 2D example, dJ_sc/dT is +0.018 %/K with the shift and +0.041 %/K with Green's coefficients; TOPCon 2D
+0.022 and +0.047 %/K. The measured coefficients give about twice the current coefficient of the rigid shift.

## The preset

`Physics.temperature_set(**overrides)` is a set of models that all follow the temperature:

| field | value |
|---|---|
| `ni_model`, `ni_300` | `"couderc2014"`, pinned to 9.65 × 10⁹ cm⁻³ at 300 K (Altermatt et al. 2003) |
| `bgn` | `"schenk1998"` |
| `mobility` | `"klaassen1992"` |
| `radiative`, `b_low` | `"altermatt2005"`, `"nguyen2014"` |
| `intrinsic` | `"black2026"` |
| `skin_tlaw` | `"nieff"` |
| `optics_tlaw` | `"green2022"` |
| with `dopant="B"` (or `"P"`, `"As"`, `"Al"`) | `ionisation="altermatt2006"`, `dos_model="sentaurus_formula1"` |

Its models hold from 117 K (Black 2026) to 363 K (Nguyen 2014); outside that the range warning names the model.

## Sweeps and coefficients

{func}`~picaflor.analysis.temperature_sweep` solves the light I–V of `dev.with_temperature(T)` at each temperature and
returns V_oc, I_sc, FF and the efficiency. {func}`~picaflor.analysis.temperature_coefficients` gives central differences
(X(T + δ) − X(T − δ))/(2δ) of the same figures, each side from the device at its own temperature.

With the preset at 25 °C:

| example | dV_oc/dT (mV/K) | closed form (mV/K) | dJ_sc/dT (%/K) |
|---|---|---|---|
| PERC 2D | −2.076 | −2.074 | +0.041 |
| TOPCon 2D | −1.902 | −1.909 | +0.047 |
| IBC 3D | −1.919 | −1.913 | +0.039 |

The closed form is dV_oc/dT = −(E_g0/q − V_oc + γkT/q)/T with γ = 3 and E_g0 = 1.2025 eV, the linear extrapolation of
Pässler's gap from 298.15 K. On these examples the surfaces carry the coefficient: one bulk model changed at a time
moves dV_oc/dT of PERC 2D by 0.01 to 0.06 mV/K, an SRH power law with c = ±1.5 by about ±0.06 mV/K. A cell limited by its
bulk would show the Auger and SRH laws more.

A device whose surfaces are layouts follows the temperature as its table form does. PERC 2D with both faces given as
layouts of its own tables, at 50 °C: with the preset V_oc, J_sc and efficiency equal those of the table device to the
last digit printed (dV_oc/dT −2.092 mV/K); with PC3D's model they agree within 2 × 10⁻⁶ relative, the rounding of
PC3D's table form, present at 25 °C as well. The same layouts held as entered gave V_oc 50 to 55 mV too high at 50 °C
({ref}`L55 <limit-l55>`, lifted).

## Edge cells

The 2D edge cell and the 3D edge strip take the device's `Physics` ({doc}`edge_and_full_cell`), so an edge table built
from `dev.with_temperature(T)` follows the temperature with the same models. With the preset, the dark edge current at
0.6 V of the PERC example with a wall of S = 10⁵ cm/s is −1.20 × 10⁻³ A/cm at 25 °C and −4.47 × 10⁻³ A/cm at 50 °C.

Their bulk is built with the wafer thickness, so `photon_recycling` (Niewelt or Fell) acts in them with the unit
cell's factor 1 − f; the emission that would leave through the cut face is not modelled. On the PERC example (bulk
models `radiative="altermatt2005"`, `intrinsic="niewelt2022"`, `ni_model="couderc2014"`, wall S = 10⁵ cm/s), the dark
edge current at 0.65 V is −3.993599 × 10⁻³ A/cm with Niewelt's planar photon recycling and −3.991550 × 10⁻³ A/cm
without: with less radiative recombination in the bulk a few more carriers reach the wall. An edge table without
photon recycling is as before, value for value. They take their generation as an input, so the free-carrier
absorption of the optics reaches them only through the generation given ({ref}`L73 <limit-l73>`).

## Full cell

The unit-cell and edge tables of a full cell carry the temperature of the silicon when they are built from
`dev.with_temperature(T)`. {func}`~picaflor.tmodels.fullcell_case_at_temperature` gives the metal lines of a
{class}`~picaflor.fullcell.FullCellCase` their own temperature dependence: `rho`, `r_lin` and `r_feed` of every line are
multiplied by

$$\frac{1 + \alpha\,(T - 20\ {}^\circ\mathrm{C})}{1 + \alpha\,(T_\mathrm{ref} - 20\ {}^\circ\mathrm{C})},$$

α the temperature coefficient of resistance at 20 °C of the metal named, a number, or a mapping from a line's family
to either ({data}`picaflor.tmodels.TCR`):

| metal | α (1/K) |
|---|---|
| `"Ag"` | 0.0038 |
| `"Cu"` | 0.0039 |
| `"Al"` | 0.0043 |

These are handbook values of the bulk metals; printed pastes can differ, and `tcr` then takes the measured number.
The sheets keep their resistance unless `sheet_tcr` is given (emitters and TCOs are not metals); contact resistivities
are left as given. On an illustrative PERC 2D grid of 20 fingers of 2 cm, the efficiency at 50 °C is 17.754 % with the
grid as at 25 °C and 17.672 % with silver's coefficient. See {ref}`L74 <limit-l74>`.

## Limits

{ref}`L63 <limit-l63>` (temperature ranges), {ref}`L64 <limit-l64>` (fixed J0 tables), {ref}`L65 <limit-l65>` (rigid
shift of the absorption edge), {ref}`L73 <limit-l73>` (edge cells),
{ref}`L74 <limit-l74>` (full cell).

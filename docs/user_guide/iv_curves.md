# I–V curves and the circuit model

The examples on this page start from the PERC example:

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
sim = Simulation(dev)
```


PC3D has four I–V types, and after each it fits a two-diode circuit model. picaflor has a method for each type and one
that runs a type and its fit together:

```python
iv = sim.light_iv()                        # also sim.dark_iv(), sim.pseudo_iv(), sim.suns_voc()
scan, model = sim.iv("Light IV")           # any type, plus the CircuitModel fitted to it
```

All four return a {class}`~picaflor.iv.LightIV` (the name is historical) holding the table PC3D writes on its Data sheet:
51 rows of (V, J, P) in volts, A/cm² and W/cm². Rows PC3D does not fill are zero; `written` marks the rows PC3D fills,
which are the rows the circuit fit reads. `iv.solutions` holds every solver result in the order solved, so the
carrier densities and loss analysis of each point are available.

`n_increments` (default `dev.iv_increments` = 8) sets the number of voltage points. More points give a smoother
curve; the extracted Voc, Jsc and Pmax already use interpolation, so 8 is usually enough.

## Light I–V

{meth}`~picaflor.simulate.Simulation.light_iv` reproduces PC3D's *MacroLightIV*:

1. Solve in **Voc mode** to find Voc (`iv.voc_mode`).
2. Solve at V = 0 (row 2 of the table).
3. Solve at n contact voltages crowded towards Voc:

   $$V_i = V_\mathrm{oc}\left(1 + c\,\ln\frac{i}{n}\right),\qquad c = \frac{1 - 3/n}{\ln n},\qquad i = 1\ldots n,$$

   so V₁ = 3Voc/n and Vₙ = Voc (rows 3 … n + 2).
4. From the table (terminal voltage V − J·Rs, J, P):
   - **Jsc**: linear interpolation of J to $V_\mathrm{terminal}$ = 0 between the last point at V ≤ 0 and the first at V > 0;
   - **Voc**: the J = 0 crossing of a parabola through the three points around the smallest |J|;
   - **Pmax**: a parabola of P against the conductance J/V through the three points around the highest power.
5. Solve again at the maximum-power point (contact voltage $V_\mathrm{mp}$ + $J_\mathrm{mp}$·Rs) and store it in row 1. Pmax, FF and
   efficiency use this point.

$$\mathrm{FF} = \frac{P_\mathrm{max}}{V_\mathrm{oc}\,J_\mathrm{sc}},\qquad
\eta = 100\,\frac{P_\mathrm{max}}{P_\mathrm{in}}\ (\%),$$

where $P_\mathrm{in}$ is the incident power (`sim.illumination_power`, 0.1 W/cm² for one sun of the default spectrum). It counts
all rows of the spectrum table, including wavelengths beyond the absorption edge, or, when the device carries
`incident_power` (a table cut from a larger spectrum, {doc}`../modelling/spectra`), the power of the whole spectrum.

```python
iv = sim.light_iv()
print(iv.isc, iv.voc, iv.pmax, iv.ff, iv.efficiency)
mpp = iv.solutions[-1]           # the maximum-power-point solve
rows = sorted(r for r, w in zip(iv.table, iv.written) if w and r[1] != 0)   # filled rows, sorted by voltage
V, J, P = (list(c) for c in zip(*rows))                                        # for plotting
```

Points that fail to converge are skipped (their rows stay zero), as in PC3D.

## Dark I–V

{meth}`~picaflor.simulate.Simulation.dark_iv` (*MacroDarkIV*): contact-mode solves **without light** at

$$V_i = V_\mathrm{max}\left(1 + c\,\ln\frac{i}{n}\right),\qquad c = \frac{1-2/n}{\ln n},$$

from 2V_max/n to $V_\mathrm{max}$ (`max_voltage`, default `dev.dark_iv_max` = 0.8 V). Each row holds the terminal voltage and
**|J|**, so the table plots directly on a log scale. Dark I–V curves show the recombination of the cell without the
generation; at high bias the series resistance bends them over.

## Pseudo I–V

{meth}`~picaflor.simulate.Simulation.pseudo_iv` (*MacroPseudoIV*) is the I–V the cell would have **without series
resistance**, built from open-circuit points as in a Suns-Voc measurement. Each point is a Voc-mode solve with the
generation scaled by

$$s_i = \exp\left[-5\sqrt{n}\left(\frac{n-i}{n}\right)^2\right],$$

and is plotted as (Voc(sᵢ), Jsc·(1 − sᵢ)), with Jsc = q·$G_\mathrm{tot}$. The maximum-power point is refined by one more
open-circuit solve. Comparing the pseudo FF with the light-I–V FF separates series-resistance losses from
recombination losses.

## Suns-Voc

{meth}`~picaflor.simulate.Simulation.suns_voc` (*MacroSunsVoc*): Voc-mode solves at illumination

$$s_i = \exp\left[-10\,\frac{n-i}{n}\right],\qquad i = 1 \ldots n,$$

from 1.6 × 10⁻⁴ sun to 1 sun for n = 8. Rows hold (Voc, Jsc·sᵢ). The curve is the cell's implied dark
characteristic without series resistance, used to read the ideality factor and J0.

## The two-diode circuit model

After every I–V, PC3D fits the circuit

$$J = J_L - J_{01}\left(e^{V_j/V_t} - 1\right) - J_{02}\left(e^{V_j/2V_t} - 1\right) - G_\mathrm{sh}V_j,
\qquad V_j = V + J R_s,$$

to the table. {meth}`~picaflor.simulate.Simulation.iv` returns it as a {class}`~picaflor.circuit.CircuitModel`:

| field | unit | meaning |
|---|---|---|
| `jl` | A/cm² | light-generated current |
| `jo1` | fA/cm² | saturation current density of the ideality-1 diode |
| `jo2` | nA/cm² | saturation current density of the ideality-2 diode |
| `gsh` | mS/cm² | shunt conductance |
| `rs` | Ω·cm² | series resistance seen at the terminals |
| `temperature` | °C | temperature of the fit |
| `rms` | A/cm² | RMS fit error (light-type fits only) |
| `pmax`, `voc` | W/cm², V | maximum power and Voc of the fitted circuit (only if $J_L$ > 0) |

Which elements are fitted depends on the type, as in PC3D:

| type | $J_L$ | $G_\mathrm{sh}$ | $R_s$ | weighting |
|---|---|---|---|---|
| Light IV | yes | yes | yes | uniform |
| Dark IV | — | yes | yes | 1/J² (a good fit on a log scale) |
| Pseudo IV | yes | yes | — (zero by construction) | uniform |
| SunsVoc | — | yes | — | 1/J² |

How the fit works ({doc}`../modelling/circuit`): for a given Rs the model is linear in $J_L$, J01, J02 and $G_\mathrm{sh}$, so they
follow from a weighted linear least-squares solve. Rs is scanned upward in steps of 0.02 Ω·cm² until the RMS error
passes its minimum, the minimum is refined with a parabola, and the linear fit is repeated there. If the fitted $G_\mathrm{sh}$
comes out negative, the fit is repeated without it.

```python
scan, model = sim.iv("Dark IV")
print(f"J01 = {model.jo1:.1f} fA/cm2, J02 = {model.jo2:.2f} nA/cm2, Rs = {model.rs:.3f} ohm cm2")
```

The circuit can also be evaluated directly: {func}`~picaflor.circuit.two_diode_pmax` and
{func}`~picaflor.circuit.two_diode_voc` give Pmax and Voc of any set of element values (in A/cm², S/cm², Ω·cm² and the
thermal voltage in V), like the Models sheet of PC3D where you can edit the circuit elements:

```python
from picaflor.circuit import two_diode_pmax, two_diode_voc
vt = sim.dev.vt
print(two_diode_pmax(0.0395, 200e-15, 1e-9, 0.0, 0.5, vt), two_diode_voc(0.0395, 200e-15, 1e-9, 0.0, vt))
```

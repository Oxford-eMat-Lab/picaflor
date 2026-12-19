# Quantum efficiency

PC3D computes the external quantum efficiency (EQE) and internal quantum efficiency (IQE) at short circuit with two
methods, both available in picaflor:

The examples on this page start from the PERC example:

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
sim = Simulation(dev)
```

```python
eqe = sim.eqe_accurate()       # PC3D "Accurate": light-biased solves, one per wavelength
fast = sim.eqe_fast()          # PC3D "Fast": one dark solve and the reciprocity theorem
print(eqe.lam[:3], eqe.eqe[:3], eqe.iqe[:3])
print(f"{1000 * eqe.total_current:.2f} mA/cm2")
```

The wavelength grid, illuminated side and light bias come from the device: `eqe_min_lambda` to `eqe_max_lambda`
(default 300–1200 nm) in `eqe_steps` steps (default 18, so 19 points), on `eqe_side` (`"Front"` or `"Rear"`), with a
light bias of `eqe_bias` suns (default 0.35). Change them with {func}`dataclasses.replace` before building the
`Simulation`.

Both return an {class}`~picaflor.simulate.EQEResult`:

| field | meaning |
|---|---|
| `lam` | wavelengths, nm |
| `eqe` | external QE, %: collected electrons per incident photon, including the optical-filter column |
| `iqe` | internal QE, %: collected electrons per photon absorbed in the wafer |
| `bias_jsc` | short-circuit current of the light bias alone, A/cm² (0 for the fast method) |
| `total_current` | the EQE integrated over the spectrum table on the probed side, A/cm² |
| `warning` | PC3D's warning text, e.g. `"Non-uniform illumination"` |

## Accurate EQE

PC3D's *MacroSlowEQE*:

1. If the bias is non-zero, compute the generation of `eqe_bias` suns of the spectrum on the probed side and solve at
   short circuit: $J_\mathrm{bias}$.
2. For each wavelength, compute the monochromatic generation of a small probe (10⁻³ W/cm²), rescale it to **1 % of the
   bias generation**, add the bias generation and solve at short circuit: J.
3. EQE = filter × (J − $J_\mathrm{bias}$)/(q·Φ), IQE = (J − $J_\mathrm{bias}$)/(q·$G_\mathrm{probe}$), where Φ is the incident probe photon flux and
   $G_\mathrm{probe}$ the probe photons absorbed in the wafer.

The light bias puts the cell in a realistic injection level, so injection-dependent effects (Auger, high injection,
lateral transport) are included, as in a biased EQE measurement. Without bias (`eqe_bias = 0`) the probe alone is
used.

## Fast EQE

PC3D's *MacroFastEQE* uses the reciprocity between carrier collection and the dark carrier distribution (Green 1997):

1. Solve once **in the dark** at a contact voltage of 20·Vt (0.51 V at 25 °C).
2. The collection efficiency at each node is the excess pn product, (p0 + Γ)(n0 + Γ) − ni², normalised to its maximum.
3. For each wavelength, the collected current is the generation profile weighted by this collection efficiency.

It needs one solve instead of one per wavelength, so it is much faster, but it is the small-signal, low-injection
answer: no light bias and no non-linear effects. For the PERC example the two total currents differ by 0.14 %
(39.58 and 39.52 mA/cm²); the difference grows where injection-dependent effects matter.

## Total current and Jsc

`total_current` integrates the EQE over the spectrum table (photon flux of each row times the interpolated EQE). For
front illumination at one sun it should be close to the light-I–V Jsc; differences come from the light-bias level, from
non-linear effects and from the coarse EQE wavelength grid.

## A filter between the table's wavelengths

The EQE multiplies the collected current by the optical filter at each probe wavelength. By default the filter there is
PC3D's parabola through three rows of the spectrum table's filter column ({ref}`optical-filter`), which overshoots next
to a steep edge, also below zero. `PC3DDevice.filter_function`, a function of the wavelength in nm that returns the filter
as a fraction, makes both methods take the filter from the function at each probe wavelength ({ref}`the filter function <filter-function>`);
the spectrum's rows are still filtered by the column, so the column and the function should describe the same filter.
{func}`picaflor.pvk.tandem.filtered` sets both for a silicon cell under a perovskite top cell. An illustrative filter edge:

```python
import numpy as np

def edge(lam):                                   # transmits above 700 nm, edge 8 nm wide (illustrative)
    return 1.0 / (1.0 + np.exp(-(lam - 700.0) / 8.0))

sp = np.array(dev.spectrum)
rows = sp[:, 0] > 0
sp[rows, 3] = 100.0 * edge(sp[rows, 0])          # the filter column, at the rows' wavelengths
il = dataclasses.replace(dev.illumination, optical_filter="Enable")
column = dataclasses.replace(dev, spectrum=sp, illumination=il, eqe_min_lambda=650.0, eqe_max_lambda=750.0, eqe_steps=10)
a = Simulation(column).eqe_fast()
b = Simulation(dataclasses.replace(column, filter_function=edge)).eqe_fast()
for k in (0, 3, 4, 5, 7):
    print(f"{a.lam[k]:.0f} nm: EQE {a.eqe[k]:6.2f} % (parabola), {b.eqe[k]:6.2f} % (function)")
```

```text
650 nm: EQE  -7.50 % (parabola),   0.18 % (function)
680 nm: EQE  13.43 % (parabola),   7.13 % (function)
690 nm: EQE  43.13 % (parabola),  20.91 % (function)
700 nm: EQE  59.40 % (parabola),  46.91 % (function)
720 nm: EQE  84.12 % (parabola),  86.43 % (function)
```

At the table's own wavelengths (670, 710, 730 and 750 nm here) the two agree. Without the function the results are
PC3D's, bit for bit.

## Text-Z optics and generation profiles

A quantum efficiency scans the wavelength, so it needs optics that have one. PC3D's own optics do. The Text-Z optics
({ref}`textz-model`) do when their `spectral` option is on:

```python
from picaflor.textz import TextZ, textz_device

opt = TextZ(t_ext=0.95, model="green", n=3.6, spectral=True)   # illustrative T_ext and n
sim = Simulation(textz_device(dev, opt))
eqe = sim.eqe_fast()                                           # or sim.eqe_accurate()
```

Each wavelength of the scan then gets the Text-Z generation of that wavelength, `TextZ.monochromatic`: the depth profile
and the scaling to Φ T_ext A_G of the light I–V, for the photon flux of the probe. The light bias of the accurate method is
the Text-Z generation of `eqe_bias` suns. The normalisation, the 1 % rule of the small signal and the formulas of EQE and
IQE are those of the PC3D optics. The option changes no light I–V and no generation table; it costs one generation table
per wavelength of the scan, and the accurate method still solves once per wavelength. Text-Z lights the front side
with a laterally uniform generation, so the probed side is the front and the shape of the illumination plays no role (the
warning for a non-uniform illumination is still set).

Three requests end with a sentence, an `EQEUnavailableError` (a `RuntimeError`, {mod}`picaflor.robust`):

| request | sentence |
|---|---|
| Text-Z optics with `spectral=False` (the default) | the light is one depth profile summed over the spectrum and cannot be scanned in wavelength; switch the spectral option on |
| a generation profile (`UserGeneration`) | a generation profile has no wavelength, so no quantum efficiency can be defined for it |
| Text-Z optics with the rear side probed | Text-Z describes light entering from the front; set the probed side to the front |

Before version 3.0.0 a quantum efficiency of a device with a user generation used the device's own optics and ignored the
generation without a message. It now ends with the sentence for a generation profile, so a result that used to come out is no
longer returned. To scan a wavelength, remove the generation profile or use Text-Z with its spectral option on.

## Warnings

As in PC3D, a warning is set if the probed side has non-uniform illumination (the EQE would refer to a spot) and, for
the fast EQE, if the optical filter is on (`"Filtered illumination"`).

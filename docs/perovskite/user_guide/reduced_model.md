# The reduced model

Units on this page: cm, s, V, eV, cm⁻³, A/cm² (printed in mA/cm²), V/s.

{class}`~picaflor.pvk.simulate.PVKSimulation` solves the surface polarisation model ({doc}`../modelling/reduced_model`): one
ionic state, the charge Q of the boundary layers, and closed-form layer relations, with the electrons and holes solved in
the bulk at each state. It is fast and transparent, and valid for thin ionic boundary layers, doped transport layers
depleted or accumulated at the interface, and ions that follow the voltage. Outside that range it is wrong in measured
ways ({ref}`LP22 <limit-lp22>` to {ref}`LP27 <limit-lp27>`): use {class}`~picaflor.pvk.stack.PVKStack`, the default, for
any stack with flat bands at a transport layer, undoped layers, Schottky contacts, low vacancy densities or fast scans.

## Device

{class}`~picaflor.pvk.device.PVKDevice` takes on each side either a {class}`~picaflor.pvk.device.TransportLayer` (doped, with
its majority band only: `doping`, `dos`, `band_edge`; `other_band_edge` is drawn only) or a
{class}`~picaflor.pvk.device.SelectiveContact` (a quasi-metal at a Fermi level, no layer of its own), the
{class}`~picaflor.pvk.device.Perovskite`, the temperature, the generation, and the interface recombination in IonMonger's
form (with the factors k_E, k_H of the band offsets). Its properties give the built-in voltage `Vbi`, the Debye length,
the charge scale `Qs`, the ionic conductance and time scale `tau_ion`, Ω_E, Ω_H and the validity numbers.

Set A of {ref}`Courtier et al. 2019a <ref-pvk-courtier2019>` (a single perovskite layer between quasi-metallic
contacts; the authors fitted its photon flux, lifetimes and vacancy diffusivity to measured J–V curves):

```python
from picaflor.pvk import Perovskite, PVKDevice, PVKSimulation, SelectiveContact, beer_lambert

pvk_a = Perovskite(thickness=600e-7, eps_r=24.1, Ec=-3.7, Ev=-5.4, Nc=8.1e18, Nv=5.8e18, Dn=1.7, Dp=1.7,
                   vacancy_density=1.6e19, vacancy_diffusivity=2.4e-12, tau_n=3e-12, tau_p=9e-10)
dev_a = PVKDevice(SelectiveContact(-4.0), pvk_a, SelectiveContact(-5.0), temperature=298.0,
                  generation=beer_lambert(9.5e16, 6.1e4, 600e-7))
sim = PVKSimulation(dev_a)
print(f"Vbi {dev_a.Vbi:.4f} V, Debye length {1e7 * dev_a.debye_length:.2f} nm, ionic time {dev_a.tau_ion:.3g} s")
```

```text
Vbi 1.0000 V, Debye length 1.46 nm, ionic time 3.66 s
```

## Modes

- **Stabilised**: the bulk field-free at every voltage, `stabilised(V)`, `stabilised_iv(voltages)`, `maximum_power()`.
- **Frozen**: Q held at its value for a pre-bias (or given), `frozen_iv(voltages, prebias=…)`.
- **Dynamic**: Q integrated along a voltage protocol, `scan(v_start, v_end, rate, …)`, `hysteresis(v_high, v_low, rate)`,
  `evolve(segments, Q0)`.

```python
import numpy as np

V = np.linspace(0.0, 1.2, 61)
stab = sim.stabilised_iv(V).figures()
rev, fwd = sim.hysteresis(1.2, 0.0, 0.1)
r, f = rev.figures(), fwd.figures()
print(f"stabilised: Jsc {1e3 * stab['Jsc']:.3f} mA/cm2, Voc {stab['Voc']:.4f} V, FF {100 * stab['FF']:.2f} %")
print(f"0.1 V/s: reverse Voc {r['Voc']:.4f} V, forward Voc {f['Voc']:.4f} V")
```

```text
stabilised: Jsc 7.084 mA/cm2, Voc 1.0048 V, FF 70.89 %
0.1 V/s: reverse Voc 0.9554 V, forward Voc 0.9145 V
```

`PVKSweep.figures` reads V_oc of the sampled curve by the diode form through three points ({ref}`LP18 <limit-lp18>`).

## Validity

Every point reports `delta` (the largest carrier density over N₀ in the middle half of the perovskite) and
`interface_ratio` (the density a transport layer supplies at its interface over N₀); `PVKDevice.validity()` gives λ of
each layer. `PVKValidityWarning` is given once per simulation for λ > 0.05 ({ref}`LP22 <limit-lp22>`), δ > 0.05
({ref}`LP23 <limit-lp23>`) and an interface ratio above 3 × 10⁻³ ({ref}`LP24 <limit-lp24>`); `warn=False` turns the
warnings off. A state with a bulk field of more than about 0.4 V against collection ends with `PVKSolveError`
({ref}`LP25 <limit-lp25>`).

## Resolved and thin layers

`PVKSimulation(layers="resolved")` (the default) solves the carriers through the boundary layers in the uniformly valid
potential; `layers="thin"` keeps the published form, where the layers have no width (on set A it gives J_sc 2.4 % low).

## From the reduced model to the stack

{meth}`~picaflor.pvk.stack.PVKStackDevice.from_device` converts a `PVKDevice` with transport layers on both sides
({doc}`devices`). {func}`~picaflor.pvk.bands.standard_analysis` and {func}`~picaflor.pvk.bands.standard_figure` take either
solver.

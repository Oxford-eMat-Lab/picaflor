# Free-energy loss analysis

Every converged solve carries PC3D's **free-energy loss analysis** (FELA) in `result.fela`. It splits the power that
the cell fails to deliver into recombination, transport and resistance losses, located at the front surface, the rear
surface and in the bulk. The method was introduced by Brendel and co-workers at ISFH
({ref}`Brendel et al. 2008 <ref-brendel2008>`); the equations are in {doc}`../modelling/fela`.

The examples on this page start from the PERC example:

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
sim = Simulation(dev)
```

```python
iv = sim.light_iv()
f = iv.solutions[-1].fela                 # FELA at the maximum-power point
print(f"generation {1000 * f['generation']:.2f} mW/cm2")
for k in ("recombination_front", "recombination_rear", "recombination_bulk",
          "transport_front", "transport_rear", "transport_bulk",
          "resistance_front", "resistance_rear", "resistance_series"):
    print(f"{k:22s} {1000 * f[k]:.3f} mW/cm2   {100 * f['fractions'][k]:.2f} % of generation")
```

## Meaning of the numbers

All values are power densities in **W/cm²**.

| key | meaning |
|---|---|
| `generation` | rate at which light creates free energy: ∫ q·G·(φp − φn) dV per unit area |
| `recombination_front`, `recombination_rear` | free energy lost by recombination in the surface layers (J01, J02, Gsh terms) |
| `recombination_bulk` | free energy lost by bulk recombination (SRH, Auger, defects) |
| `transport_front`, `transport_rear` | Joule loss of the majority-carrier current flowing laterally in the surface layers (sheet resistance) |
| `transport_bulk` | Joule loss of electron and hole currents flowing through the bulk |
| `resistance_front`, `resistance_rear` | loss in the contact resistance of the front and rear contacts |
| `resistance_series` | loss in the external series resistance, Rs·J² |
| `recombination`, `transport`, `resistance` | sums over front, rear and bulk |
| `total_front`, `total_rear`, `total_bulk` | sums of the three loss types per location (`total_bulk` includes the external series resistance, as in PC3D's table) |
| `total` | all losses |
| `fractions` | every entry above divided by `generation` (or by `total` in the dark) |

Under illumination, **generation − total = output power**. For the PERC example at its maximum-power point,
generation − total = 20.72 mW/cm² against Pmax = 20.75 mW/cm²; the 0.15 % difference is the discretisation of the
loss integrals. At open circuit no current reaches the contacts, so all the free energy generated is lost
(generation − total ≈ 0). In the dark, the total is the power the applied bias delivers into the cell, J·V.

## Typical use

Compare designs at their own maximum-power points:

```python
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

perc = Simulation(load_pc3d_file("examples/data/PERC 2D.txt")).light_iv().solutions[-1].fela
topcon = Simulation(load_pc3d_file("examples/data/TOPCon 2D.txt")).light_iv().solutions[-1].fela
for k in ("recombination_front", "recombination_rear", "recombination_bulk", "transport_front", "resistance_series"):
    print(f"{k:22s} PERC {1000 * perc[k]:6.3f}   TOPCon {1000 * topcon[k]:6.3f} mW/cm2")
```

The example notebooks plot these as stacked bars (`example_helpers.fela_bars`).

## Notes

- The loss analysis is computed from the converged solution only; a solve that does not converge has `fela = None`.
- **Do not use the analysis at short circuit.** At V = 0 the minority-carrier term of the bulk transport loss divides by
  n0 + Γ (in a p-type wafer). At short circuit the collecting junction pins Γ at its surface close to zero while Γ one
  node deeper is about 10¹² cm⁻³, so this term explodes and PC3D reports a
  meaningless bulk transport loss (about 3 × 10⁵ W/cm² for the PERC example). picaflor reproduces PC3D here, so the
  same caution applies. At the maximum-power point, at open circuit and in the dark the analysis is well behaved.
- The values reproduce PC3D's *Models* sheet (rows 24–28). The lateral current in the surface layers is evaluated with
  PC3D's bilinear stencil, so it carries the same discretisation as the solver.

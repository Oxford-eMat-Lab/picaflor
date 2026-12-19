# Quick start

This page runs the PERC example that ships with PC3D in a few lines. Run it from the picaflor folder (the paths refer to
`examples/`).

## Load a device and compute its I–V curve

```python
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")   # a PC3D device file
sim = Simulation(dev)                          # 2D or 3D, resolution and photogeneration, as PC3D decides them

iv = sim.light_iv()                            # PC3D's "Light IV" macro
print(f"Voc = {iv.voc:.4f} V")
print(f"Jsc = {1000 * iv.isc:.2f} mA/cm2")
print(f"FF  = {100 * iv.ff:.2f} %")
print(f"eff = {iv.efficiency:.2f} %")
```

```text
Voc = 0.6617 V
Jsc = 39.52 mA/cm2
FF  = 79.35 %
eff = 20.75 %
```

The whole I–V takes a few seconds. These numbers are the converged solution of PC3D's equations. PC3D v1.7 in Excel stops
iterating a little earlier and gives FF = 79.39 % and η = 20.76 %; `Simulation(dev, numerics=Numerics.legacy())`
reproduces those numbers exactly ({doc}`user_guide/numerics`).

## One operating point

```python
r = sim.solve(0.55)            # 0.55 V applied at the contacts (PC3D's Contact mode)
print(r.converged, r.iterations, r.newton["steps"])   # True, 4 PC3D iterations, 3 Newton steps
print(f"J = {1000 * r.j_terminal:.2f} mA/cm2")
print(r.gamma.shape)           # excess carrier density Γ(x, z) on the nodes, cm^-3

r = sim.solve_voc()            # open circuit (PC3D's Voc mode)
print(f"Voc = {r.voc_contacts:.4f} V")
```

## Quantum efficiency, loss analysis, other I–V types

```python
eqe = sim.eqe_accurate()                 # eqe.lam (nm), eqe.eqe and eqe.iqe (%), eqe.total_current (A/cm2)
losses = sim.solve(0.55).fela            # free-energy loss analysis, W/cm2
print(losses["recombination_bulk"], losses["transport_front"])

scan, model = sim.iv("Dark IV")          # "Light IV", "Dark IV", "Pseudo IV", "SunsVoc"
print(model.jo1, model.jo2, model.rs)    # two-diode fit: fA/cm2, nA/cm2, ohm cm2

from picaflor import analysis               # analysis functions (version 2.1)
res = sim.solve(0.55)
cla = analysis.current_losses(sim, res)  # current losses from J_ideal to J_terminal, A/cm2
rs = analysis.rs_mpp(sim.light_iv(), sim.pseudo_iv())   # series resistance at maximum power, ohm cm2
```

## Change the device

A device is an ordinary Python dataclass. Use {func}`dataclasses.replace` to make a modified copy:

```python
import dataclasses
thin = dataclasses.replace(dev, height_um=120)                   # 120 µm wafer
iv_thin = Simulation(thin).light_iv()
print(f"{iv_thin.efficiency:.2f} %")
```

## Numerics: defaults and legacy

By default each solve runs PC3D's iteration and then a Newton stage that solves PC3D's equations to round-off, so the
results are the converged solution. To get PC3D's own numbers, bit for bit:

```python
from picaflor.numerics import Numerics

legacy = Simulation(dev, numerics=Numerics.legacy())
print(f"FF = {100 * legacy.light_iv().ff:.2f} %")    # 79.39 %, as PC3D v1.7 in Excel
```

{doc}`user_guide/numerics` and example notebook 10 explain the difference.

## Next steps

- {doc}`user_guide/workflow` explains the steps behind these calls.
- {doc}`user_guide/devices` explains every part of a device.
- The {doc}`tutorials/index` go through complete studies with plots.

## Beyond PC3D

Since version 1.0 picaflor adds opt-in physics to PC3D's model: modern silicon models, injection-dependent surfaces, MIS
contacts, general surface layouts, luminescence and full cells. One line switches them on:

```python
from picaflor.physics import Physics

modern = dataclasses.replace(dev, physics=Physics.modern())
r = Simulation(modern).light_iv()
```

See {doc}`user_guide/extensions` and example notebooks 4 and 5. Version 2.1 adds defect-level SRH, Schottky and
transport-layer selective contacts, fixed charge, unit-cell metal, Text-Z optics, tandems, small-signal transients and
the analysis functions; example notebooks 11–15 use them. Version 2.3 adds the edge cell and the full-cell integrator
({doc}`user_guide/edge_and_full_cell`; example notebook 16); version 2.4 adds the edge of a 3D cell
({doc}`modelling/edge3d`).

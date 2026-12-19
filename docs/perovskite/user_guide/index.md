# User guide

Describing a perovskite cell in `picaflor.pvk`, running the calculations on it, and reading the results. The equations are
in the {doc}`../modelling/index`; every input field is listed in {doc}`../reference/parameters`. The examples use the
TiO2 / MAPbI3 / spiro-OMeTAD set of the {doc}`../quickstart` (`dev`, `stack`) unless they build their own device.

```{toctree}
:maxdepth: 1

devices
simulations
protocols
optics
tandem
numerics
results
reduced_model
```

## The workflow in one table

| step | object or function | page |
|---|---|---|
| describe the layers | {class}`~picaflor.pvk.device.Perovskite`, {class}`~picaflor.pvk.stack.StackLayer` | {doc}`devices` |
| assemble the cell | {class}`~picaflor.pvk.stack.PVKStackDevice` (contacts, interfaces, statistics, generation) | {doc}`devices` |
| choose the generation | {func}`~picaflor.pvk.device.beer_lambert`, {func}`~picaflor.pvk.optics.tmm_generation` | {doc}`optics` |
| make the solver | {class}`~picaflor.pvk.stack.PVKStack` (grid, transport layers solved or flat, storage) | {doc}`simulations`, {doc}`numerics` |
| states and curves | `rest`, `frozen`, `equilibrium`, `stabilised_iv`, `frozen_iv`, `figures` | {doc}`simulations` |
| scans | `scan`, `scan_figures`, `standard_result` | {doc}`simulations` |
| measurements | {mod}`picaflor.pvk.protocols`: preconditioning, steps, transients, photovoltage, impedance | {doc}`protocols` |
| results | `StackState`, `StackScan`, `StackTransient`, band diagrams, the standard figure | {doc}`results` |
| a tandem on silicon | {mod}`picaflor.pvk.tandem`: {class}`~picaflor.pvk.tandem.PVKTandem`, {class}`~picaflor.pvk.tandem.BottomCurve`, {func}`~picaflor.pvk.tandem.tandem_optics` | {doc}`tandem` |
| the reduced model | {class}`~picaflor.pvk.device.PVKDevice`, {class}`~picaflor.pvk.simulate.PVKSimulation` | {doc}`reduced_model` |

The module is imported on its own (`import picaflor.pvk` or `from picaflor.pvk import …`); `import picaflor` does not load it.
Every warning or error that comes from a known limitation names its entry on {doc}`../limits`.

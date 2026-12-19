# API reference

Every public module of `picaflor.pvk`, generated from the docstrings. Most users need
{class}`~picaflor.pvk.stack.PVKStackDevice`, {class}`~picaflor.pvk.stack.StackLayer`, {class}`~picaflor.pvk.device.Perovskite`,
{class}`~picaflor.pvk.stack.PVKStack` and {mod}`picaflor.pvk.protocols`. The package root re-exports the names of its
`__all__`; `import picaflor` does not load the module.

```{toctree}
:maxdepth: 1

stack
device
protocols
optics
materials
tandem
texture
fermi
bands
simulate
layers
carriers
limits
```

| module | contents |
|---|---|
| {doc}`picaflor.pvk.stack <stack>` | PVKStackDevice, StackLayer, MobileIon (a second ionic species), PVKStack (states, curves, scans, transients, figures of merit, quantum efficiency), StackState, StackScan, StackTransient, StackEQE; PVKFlatLayersWarning, PVKPerformanceWarning. |
| {doc}`picaflor.pvk.device <device>` | Perovskite, InterfaceRecombination, IonCoupling (velocities set by the ions), beer_lambert; the reduced model's PVKDevice, TransportLayer, SelectiveContact; physical constants. |
| {doc}`picaflor.pvk.protocols <protocols>` | precondition, voltage_step, transient, photovoltage, impedance, Impedance. |
| {doc}`picaflor.pvk.optics <optics>` | OpticalLayer, TransferMatrix, tmm_generation, am15_photon_flux; subgap_absorption, SubgapAbsorption, PVKSubgapAbsorptionWarning. |
| {doc}`picaflor.pvk.materials <materials>` | MATERIALS, material, table, info: measured optical constants. |
| {doc}`picaflor.pvk.tandem <tandem>` | PVKTandem, Interconnect, BottomCurve, SiliconBottom, tandem_optics, TandemOptics, filtered, stored_charge_of; TandemPoint, TandemCurve, TandemScan. |
| {doc}`picaflor.pvk.texture <texture>` | PyramidTexture, trace, regular_paths, path_optics, Path, Paths: the ray paths of upright pyramids and their optics with polarisation. |
| {doc}`picaflor.pvk.fermi <fermi>` | F₁/₂, its inverse and the excess chemical potential; the Bednarczyk form. |
| {doc}`picaflor.pvk.bands <bands>` | BandDiagram, StandardResult, band_diagram, standard_analysis, standard_figure. |
| {doc}`picaflor.pvk.simulate <simulate>` | PVKSimulation (the reduced model), PVKPoint, PVKSweep, iv_figures, PVKValidityWarning. |
| {doc}`picaflor.pvk.layers <layers>` | the boundary-layer relations of the reduced model. |
| {doc}`picaflor.pvk.carriers <carriers>` | the carriers of the reduced model; PVKSolveError. |
| {doc}`picaflor.pvk.limits <limits>` | the register of limitations (LP1, LP2, …) as data; the anchor and the sentence of each. |

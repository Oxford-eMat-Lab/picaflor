# Into a picaflor cell

picaflor-s's results are the surface inputs of a picaflor device. {mod}`picaflor_s.coupling` collects them in the form picaflor takes:

| function | runs | returns |
|---|---|---|
| {func}`~picaflor_s.coupling.surface_parameters` | the three macros, in the order of PC3S's buttons (Recombination, Sheet Rho, Spectral) | a {class}`~picaflor_s.coupling.SurfaceParameters`: J01 (fA/cm²), J02 (nA/cm²), Gsh (mS/cm²), the sheet resistance signed for PC3D (negative for an n-type layer, Ω/sq) and the spectral transmission (% at PC3D's 19 wavelengths) |
| {func}`~picaflor_s.coupling.j0_table` | the Recombination macro's dark solves, in its contact mode, at any voltages | J0(V) = J_rec(V)/(e^{V/Vt} − 1) and the rows ((V, J0(V)/J0_ref), …) for picaflor's injection-dependent skin law |

{class}`~picaflor_s.coupling.SurfaceParameters` has the fields of {class}`picaflor.coupling.SurfaceParameters`, which is all
that picaflor's {func}`~picaflor.coupling.apply_surface` and {func}`~picaflor.coupling.apply_spectral` read, so the result
goes straight into a picaflor device. Like the rest of picaflor-s, {mod}`picaflor_s.coupling` imports nothing from picaflor.

## Surface parameters of one region

```python
from picaflor_s import PC3SDevice
from picaflor_s.coupling import surface_parameters
from picaflor.coupling import apply_surface, apply_spectral
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

emitter = surface_parameters(PC3SDevice.example(), label="textured n+ emitter")   # J01 = 47.37 fA/cm², ρ = −87.07 Ω/sq
perc = load_pc3d_file("examples/data/PERC 2D.txt")
perc = apply_surface(perc, "front", emitter, columns=[2, 3, 4, 5])      # the passivated emitter columns
perc = apply_spectral(perc, "front", emitter)                           # the front column of T(λ)
iv = Simulation(perc).light_iv()
```

- {func}`picaflor.coupling.apply_surface` writes J01, J02, Gsh and the sheet resistance into chosen columns and rows
  (1-based, as in PC3D; by default row 1 in a 2D layout, all five rows in 3D).
- {func}`picaflor.coupling.apply_spectral` refuses a result whose wavelengths differ from the device's spectral table.
- Regions under metal need their own parameters: PC3S does not model metal. The test of this coupling uses a planar n⁺⁺ region
  (10²⁰ cm⁻³ at 0.5 µm) with S = 10⁷ cm/s and no charge as the contacted region.
- The parameters are per unit **projected** area, as PC3D's.

picaflor's coupling test builds PERC 2D's front this way and checks that the cell is identical, bit for bit, to the same
numbers typed into the device file.

## Injection-dependent J0

PC3S's Recombination macro reduces three dark solves to J01, J02 and Gsh. When the recombination of the surface region
depends on injection in a way the two diodes do not describe (a boron emitter under charged Al₂O₃, an inversion layer),
pass J0(V) itself:

```python
from picaflor_s.coupling import j0_table
from picaflor.physics import Physics

tab = j0_table(dev, voltages=(0.5, 0.6, 0.65, 0.7))
phys = Physics.modern(skin_j0_front=tab["rows"], skin_j0_x="v")
# and set the J01 of the passivated front regions to 1e15 * tab["j0_ref"] (fA/cm²)
```

`tab` also holds the voltages `v`, the recombination currents `j_rec` (A/cm²), `j0` (A/cm²) and `vt`. `j0_ref` is J0
at the highest voltage unless given. The skin law itself is in picaflor's {doc}`../../modelling/skins`; notebook 05
uses it for a TOPCon front.

## From picaflor 1.0.0

picaflor 1.0.0 had these two functions in {mod}`picaflor.coupling` on its own copy of PC3S. They moved here unchanged
(their results are equal bit for bit); the old names were removed on 13 November 2026.

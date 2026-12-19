# Surface parameters from picaflor-s

PC3D needs lumped parameters for each surface region: J01, J02, Gsh, the sheet resistance and the spectral
transmission. They can come from measurements, from the literature, or from a simulation of the surface itself. The
**picaflor-s add-on** ({doc}`../picaflor_s/index`) computes them from the physical structure of the surface — texture geometry,
dopant diffusion, surface charge and recombination velocity, anti-reflection coatings — with Paul Basore's PC3S.

picaflor does not need picaflor-s: the parameters are ordinary numbers in the device ({doc}`devices`). This page covers the
transfer of picaflor-s's results into a picaflor device. Describing and simulating a surface is in picaflor-s's
{doc}`../picaflor_s/user_guide/index`; the physics is in its {doc}`../picaflor_s/modelling/index`.

## Writing surface parameters into a device

{class}`~picaflor.coupling.SurfaceParameters` holds the parameters of one surface region (per unit projected area, as PC3D
expects). {func}`~picaflor.coupling.apply_surface` writes J01, J02, Gsh and the signed sheet resistance into chosen
regions of a PC3D surface, and {func}`~picaflor.coupling.apply_spectral` replaces the front or rear column of the
spectral transmission table. {func}`picaflor_s.coupling.surface_parameters` runs PC3S's three macros on a picaflor-s device and
returns the same fields ({class}`picaflor_s.coupling.SurfaceParameters`), which the two functions take as they are:

```python
from picaflor.coupling import apply_surface, apply_spectral
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation
from picaflor_s import PC3SDevice
from picaflor_s.coupling import surface_parameters

emitter = surface_parameters(PC3SDevice.example(), label="textured n+ emitter")    # PC3S's saved example
perc = load_pc3d_file("examples/data/PERC 2D.txt")
perc2 = apply_surface(perc, "front", emitter, columns=[2, 3, 4, 5])     # the passivated emitter columns
perc2 = apply_spectral(perc2, "front", emitter)
print(emitter.jo1, emitter.sheet_rho)                                   # 47.37 fA/cm², -87.07 Ω/sq
iv = Simulation(perc2).light_iv()
```

- Columns and rows are 1-based, as in PC3D. By default all five rows are written for a 3D layout and row 1 for a 2D
  layout.
- The sheet resistance is signed by the layer type (negative for an n-type diffusion), as PC3D expects.
- The wavelength grids must match: `apply_spectral` refuses a result whose wavelengths differ from the device's
  spectral table.
- Regions under metal need their own parameters: the metal–silicon interface recombines far more than the passivated
  surface, and PC3S does not model metal.
- Parameters from elsewhere go in the same way: `SurfaceParameters(jo1=..., jo2=..., gsh=..., sheet_rho=...,
  lambdas=..., transmission=...)`.

## Injection-dependent J0

{func}`picaflor_s.coupling.j0_table` runs the dark solves of PC3S's Recombination macro at any voltages and returns J0(V)
in the form of picaflor's injection-dependent skin law ({doc}`../modelling/skins`):

```python
from picaflor.physics import Physics
from picaflor_s.coupling import j0_table

tab = j0_table(pc3s_device, voltages=(0.5, 0.6, 0.65, 0.7))
phys = Physics.modern(skin_j0_front=tab["rows"], skin_j0_x="v")
# and set the J01 of the passivated front regions to 1e15 * tab["j0_ref"] (fA/cm²)
```

Notebook 05 ({doc}`../tutorials/index`) uses this for a TOPCon front, and picaflor-s's {doc}`../picaflor_s/user_guide/coupling`
gives both functions in full.

## Speed

PC3S solves a 3D finite-difference problem, so it is slower than PC3D. For the example of the PC3S v1.0 workbook (3 µm
pyramids, a 0.3 µm-deep n-type diffusion, 25 × 25 × 41 nodes), with picaflor-s's default Newton solver, the recombination
macro takes about 14 s, the sheet-resistance macro 3 s and the spectral macro 0.2 s (2-core machine), and they give
J01 = 47.37 fA/cm², J02 = 0.134 nA/cm² and ρsh = 87.07 Ω/sq. PC3S's own relaxation (`Numerics.legacy()`) takes 15, 20
and 6 s and stops short of the converged answer: J01 = 47.42 fA/cm², ρsh = 86.63 Ω/sq. Use `resolution` (the number of
node intervals along z) to trade accuracy for speed.

```{note}
picaflor 1.0.0 had its own copy of PC3S in `picaflor`. It was removed on 13 November 2026; use `picaflor_s`.
```

# Simulation workflow

Every picaflor simulation has three steps, the same as in PC3D:

1. **Define the device**: a {class}`~picaflor.device.PC3DDevice` holding the geometry, bulk properties, the two surfaces,
   the optical tables and the illumination. It is read from a PC3D file or built in Python.
2. **Prepare the simulation**: {class}`~picaflor.simulate.Simulation` turns the device into a solvable problem: it chooses
   2D or 3D, the resolution, maps the surfaces onto the solution nodes and computes the photogeneration.
3. **Solve and analyse**: single operating points ({meth}`~picaflor.simulate.Simulation.solve`) or the macros
   (I–V curves, quantum efficiency), each solve carrying the carrier densities and a free-energy loss analysis;
   then the analysis functions of {mod}`picaflor.analysis` (current losses, series resistance, temperature
   coefficients, optical balance; {doc}`analysis`).

```text
 PC3D file (.txt)  ──load_pc3d_file──►  PC3DDevice  ◄── built or edited in Python
                                            │
                                     Simulation(dev)
            ┌───────────────────────────────┼─────────────────────────────────┐
     fitted()  requires_3d()  harmonics()  map_surface()  Photogeneration.solve()
            └───────────────────────────────┼─────────────────────────────────┘
                                            │
        solve(V) / solve_voc()  ·  light_iv() dark_iv() pseudo_iv() suns_voc()  ·  eqe_accurate() eqe_fast()
                                            │
              Result2D / Result3D (Γ, Ψ, J, FELA)  ·  LightIV + CircuitModel  ·  EQEResult
                                            │
       analysis: current_losses()  rs_mpp()  temperature_coefficients()  optical_balance()  lambertian_reference()
```

## Step 1: the device

A {class}`~picaflor.device.PC3DDevice` mirrors PC3D's input sheets (*Device*, *Recombination*, *Illumination*, *Models*
and the run settings of the *Dashboard*). Its fields keep PC3D's units: mm for the lateral size, µm for the thickness,
fA/cm² for J01, % for optical properties, and so on. {doc}`devices` describes every part of it; the
{doc}`../reference/device_parameters` lists every field.

## Step 2: the set-up in `Simulation(dev)`

The constructor performs, in order, the set-up PC3D performs when you press *Solve*:

1. **Fit the layout.** Columns and rows whose unit is `"fit mm"` share the width (or length) left over by the other
   columns ({meth}`~picaflor.device.PC3DDevice.fitted`).
2. **Validate** the few options that have a fixed set of values ({meth}`~picaflor.device.PC3DDevice.check_supported`).
3. **Choose 2D or 3D.** The 3D solver is needed if the device uses PC3D's *3D layout* and any surface table differs
   between rows, or if the illumination or a bulk defect varies along y
   ({meth}`~picaflor.device.PC3DDevice.requires_3d`). Otherwise the faster 2D solver is used, with the y direction
   uniform. See {ref}`dimension-rule`.
4. **Choose the resolution.** The number of Fourier harmonics per axis (10, 20 or 40) follows from the smallest
   feature, the diffusion length and the illumination shape, unless a fixed resolution is set
   ({meth}`~picaflor.device.PC3DDevice.harmonics`). There are as many nodes as harmonics plus one along each axis. See
   {ref}`resolution-rule`.
5. **Map the surfaces** onto the nodes. Each node takes the area average of the surface tables over its cell, sampled
   on a 10 × 10 sub-grid ({func}`~picaflor.device.map_surface`), and the inputs are converted to solver units (A/cm²,
   S/cm², fractions).
6. **Compute the photogeneration** G(x, y, z) for the device illumination: every row of the spectrum table (and the
   monochromatic line, if selected) is propagated through the wafer with multiple passes of specular and Lambertian
   light ({class}`~picaflor.lambertian.Photogeneration`). The result is stored as `sim.gen` (cm⁻³ s⁻¹) and its total per
   unit area as `sim.g_tot` (cm⁻² s⁻¹).
7. **Build the electrical solver** ({class}`~picaflor.solver2d.Solver2D` or {class}`~picaflor.solver3d.Solver3D`), including
   the bulk defects if any are enabled.

```python
from picaflor.simulate import Simulation
from picaflor.device import load_pc3d_file

sim = Simulation(load_pc3d_file("examples/data/PERC 2D.txt"))
print(sim.b3d, sim.hx, sim.hy, sim.hz)          # False 20 1 20: 2D, 21 x 21 nodes in (x, z)
print(sim.gen.shape, f"{sim.g_tot:.4e}")        # (21, 2, 21) 2.4904e+17
print(f"{1000 * 1.602e-19 * sim.g_tot:.2f} mA/cm2 photogenerated")
```

## Step 3: solving

### One operating point

{meth}`~picaflor.simulate.Simulation.solve` is PC3D's *Solve* button. It starts from a uniform state, iterates the
bulk and surface equations until the total recombination stops changing ({doc}`../modelling/solver`), then (with the
default numerics) solves the same equations to round-off by Newton's method ({doc}`numerics`), and returns a
{class}`~picaflor.solver2d.Result2D` (or {class}`~picaflor.solver3d.Result3D`). There are two modes, as in PC3D:

| | Contact mode | Voc mode |
|---|---|---|
| call | `sim.solve(V)` | `sim.solve_voc()` (or `sim.solve(V0, open_circuit=True)`) |
| fixed quantity | the voltage V between the electron and hole contacts | no net current: the minority-carrier contacts are disconnected |
| main output | terminal current `r.j_terminal` | open-circuit voltage `r.voc_contacts` |

See {ref}`voc-mode` for the changes Voc mode makes to the equations.

### The macros

The macros of PC3D's Dashboard are methods of `Simulation`:

| PC3D button | picaflor | page |
|---|---|---|
| I–V, type *Light IV* | {meth}`~picaflor.simulate.Simulation.light_iv` | {doc}`iv_curves` |
| I–V, type *Dark IV* | {meth}`~picaflor.simulate.Simulation.dark_iv` | {doc}`iv_curves` |
| I–V, type *Pseudo IV* | {meth}`~picaflor.simulate.Simulation.pseudo_iv` | {doc}`iv_curves` |
| I–V, type *SunsVoc* | {meth}`~picaflor.simulate.Simulation.suns_voc` | {doc}`iv_curves` |
| I–V with the circuit model | {meth}`~picaflor.simulate.Simulation.iv` | {doc}`iv_curves` |
| EQE, *Accurate* | {meth}`~picaflor.simulate.Simulation.eqe_accurate` | {doc}`eqe` |
| EQE, *Fast* | {meth}`~picaflor.simulate.Simulation.eqe_fast` | {doc}`eqe` |
| Models sheet, FELA | `result.fela` of every converged solve | {doc}`fela` |

### Analysis after the solves

The functions of {mod}`picaflor.analysis` turn solves into the quantities a cell is characterised by: the
current losses at short circuit and maximum power, Rs from the light and pseudo I–V, temperature coefficients, the
optical balance per wavelength and the avoidable light-trapping loss. Example notebooks 1, 2, 4 and 5 end with these
steps ({doc}`analysis`).

### Starting state

Every solve in PC3D, including each point of an I–V curve, starts from the same uniform initial state; there is no
continuation from the previous voltage. picaflor does the same, so its iteration counts match PC3D's (the Newton stage
comes after them).

## Units inside and outside

Device fields use PC3D's input units. Everything the solver returns is in its internal units: cm, s, V, cm⁻³,
cm⁻² s⁻¹ for fluxes and A/cm² for current density. For example `r.j_terminal = 0.0382` means 38.2 mA/cm², and
`iv.pmax = 0.0208` W/cm² is 20.8 mW/cm². {doc}`../reference/constants` lists the conversions.

# Running simulations

## The `Simulation` object

```python
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
sim = Simulation(dev)                         # resolution and convergence from the device
sim40 = Simulation(dev, resolution=40)        # override the resolution
tight = Simulation(dev, convergence=1e-5)     # override the convergence goal
```

Construction does the set-up described in {doc}`workflow`: layout fitting, 2D/3D choice, resolution, surface mapping
and photogeneration. It is fast (tens of milliseconds in 2D); the cost is in the solves.

Useful attributes:

| attribute | meaning |
|---|---|
| `sim.dev` | the fitted device that is simulated |
| `sim.b3d` | `True` if the 3D solver is used |
| `sim.hx`, `sim.hy`, `sim.hz` | harmonics per axis; the node counts are one more (`hy = 1` in 2D, i.e. two identical rows of nodes) |
| `sim.gen` | photogeneration rate G on the nodes, cm⁻³ s⁻¹, shape (nx, ny, nz) |
| `sim.g_tot` | total photogeneration per unit area, cm⁻² s⁻¹; q·$g_\mathrm{tot}$ is the photogenerated current density |
| `sim.illumination_power` | incident power used for the efficiency, W/cm² |
| `sim.front`, `sim.rear` | surface parameters on the nodes ({class}`~picaflor.device.SurfaceNodes`) |
| `sim.optics` | the optical model ({class}`~picaflor.lambertian.Photogeneration`) |
| `sim.solver` | the electrical solver |

Node positions are evenly spaced and include both edges: $x_i$ = W·i/(nx − 1) for i = 0 … nx − 1, and likewise for y
and z.

## Solving one operating point

```python
r = sim.solve(0.55)                    # Contact mode at V = 0.55 V
r_oc = sim.solve_voc()                 # Voc mode
```

The voltage is the **contact voltage** V, the quasi-Fermi-level difference applied between the hole contacts and the
electron contacts (forward bias positive). The **terminal voltage** includes the external series resistance:
$V_\mathrm{terminal}$ = V − J·Rs, where J = `r.j_terminal`. The I–V macros report terminal voltages.

### Contact mode and Voc mode

- **Contact mode** (`open_circuit=False`): the electron contacts are held at the electron potential and the hole
  contacts at the hole potential, a voltage V apart. The solver finds the carrier distribution and the current.
- **Voc mode** (`open_circuit=True`, or {meth}`~picaflor.simulate.Simulation.solve_voc`): the cell is at open circuit.
  PC3D implements this by disconnecting the contacts of the *minority-carrier* type, so no net current can flow, and
  by raising the lateral conductance of the doped layers under the metal to stand in for current flow in the metal
  between contacts. The open-circuit voltage is then read as the difference between the contact-averaged hole and electron
  quasi-Fermi potentials (`r.voc_contacts`). The voltage passed in is only the starting point; `solve_voc` starts from
  PC3D's flat-band estimate. Details in {ref}`voc-mode`.

PC3D refuses to solve in Voc mode without light, or at V = 0 without light, since nothing would happen. picaflor does not
refuse these cases. Such a solve is meaningless, and a solve that produces invalid numbers ends unconverged.

### Results of a solve

{class}`~picaflor.solver2d.Result2D` and {class}`~picaflor.solver3d.Result3D` have the same fields:

| field | meaning |
|---|---|
| `converged`, `iterations`, `errors` | whether the solve converged (PC3D's test, or the Newton stage), the number of PC3D outer iterations, and PC3D's convergence error after each |
| `newton` | the Newton stage (default numerics): `converged`, `steps`, `gmres`, `residual`; None with `Numerics.legacy()` |
| `voltage`, `open_circuit` | contact voltage and mode |
| `j_terminal` | terminal current density J = q·($G_\mathrm{tot}$ − $R_\mathrm{tot}$), A/cm². Positive for a generating cell (current out of the positive terminal). |
| `r_tot`, `g_tot` | total recombination and generation per unit area, cm⁻² s⁻¹ |
| `r_defect` | part of the recombination due to bulk defects, cm⁻² s⁻¹ |
| `voc_contacts` | contact-averaged φp − φn, V (the open-circuit voltage in Voc mode) |
| `gamma` | excess carrier density Γ on the volume nodes, cm⁻³: (nx, nz) in 2D, (nx, ny, nz) in 3D |
| `surf_gamma`, `surf_psi` | Γ (cm⁻³) and excess potential Ψ (V) on the front (index 0) and rear (index 1) surface nodes |
| `fela` | free-energy loss analysis, W/cm² ({doc}`fela`); `None` if the solve did not converge |

The quasi-Fermi potentials at the surfaces follow from Γ and Ψ ({mod}`picaflor.state`):

```python
from picaflor import state
e = sim.dev.eq
phi_p = state.phi_p(r.surf_gamma, r.surf_psi, e)     # hole quasi-Fermi potential, V
phi_n = state.phi_n(r.surf_gamma, r.surf_psi, e)     # electron quasi-Fermi potential, V
splitting = phi_p - phi_n                            # local implied voltage at each surface node
```

The electron and hole densities are n = n0 + Γ and p = p0 + Γ, with n0 and p0 from `sim.dev.eq`.

### Dark solves and your own generation

`solve` accepts a generation field and its total:

```python
import numpy as np
dark = sim.solve(0.6, gen=np.zeros_like(sim.gen), g_tot=0.0)       # dark forward bias
print(dark.j_terminal)                                              # negative: current flows into the cell
twice = sim.solve(0.55, gen=2 * sim.gen, g_tot=2 * sim.g_tot)       # 2 suns of the same spectrum
```

`gen` must have the shape of `sim.gen`. `g_tot` is the total generation per area that the solver uses in J and in its
convergence test; for a field computed by picaflor's optics it is the absorbed photon flux.

### Voltage sweeps

{meth}`~picaflor.simulate.Simulation.sweep` solves a list of contact voltages under one generation, as the I–V macros do:

```python
res = sim.sweep([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6])          # under the device illumination
dark = sim.sweep([0.4, 0.5, 0.6], np.zeros_like(sim.gen), 0.0)  # in the dark
```

With the default numerics, a point whose Newton stage fails (typically where PC3D's own iteration does not converge,
behind a strongly limiting MIS contact) is solved again from the converged state of the nearest point of the sweep,
with the contact voltage stepped to its own; its `newton` record then holds `continued_from` and
`continuation_steps`. The light and dark I–V macros do the same. A point that still fails keeps
PC3D's result, with one `OuterNewtonWarning`.

(reverse-bias-ug)=
### Reverse bias

A contact voltage below 0 V puts the junctions of the cell into reverse bias ({doc}`../modelling/reverse_bias`). Dark
solves of the PERC example:

```python
import numpy as np

dark = np.zeros_like(sim.gen)
for v in (0.05, -0.05, -1.0, -2.0):
    r = sim.solve(v, gen=dark, g_tot=0.0)
    print(f"dark {v:+.2f} V: J = {r.j_terminal:.4e} A/cm2")
print(f"light -1.00 V: J = {1e3 * sim.solve(-1.0).j_terminal:.4f} mA/cm2")
```

```text
dark +0.05 V: J = -1.6481e-09 A/cm2
dark -0.05 V: J = 6.2238e-10 A/cm2
dark -1.00 V: J = 1.0004e-09 A/cm2
dark -2.00 V: J = 1.0004e-09 A/cm2
light -1.00 V: J = 39.5229 mA/cm2
```

The dark current saturates at its J02 and J01 (and the base's thermal generation), and under light the current stays at
the short-circuit current. A shunt carries G_sh·abs(V); with an illustrative 0.1 mS/cm² on the whole front:

```python
import dataclasses

shunted = dataclasses.replace(dev, front=dataclasses.replace(dev.front, gsh=np.full_like(dev.front.gsh, 0.1)))
s = Simulation(shunted)
j0 = s.solve(0.0).j_terminal
for v in (-0.5, -1.0, -2.0):
    print(f"{v:+.1f} V: J - J(0) = {1e3 * (s.solve(v).j_terminal - j0):.5f} mA/cm2")
```

```text
-0.5 V: J - J(0) = 0.05001 mA/cm2
-1.0 V: J - J(0) = 0.10002 mA/cm2
-2.0 V: J - J(0) = 0.20004 mA/cm2
```

`sweep` takes voltages below 0 V in the same way (the I–V macros choose their own voltages, from 0 V up). A point far
below 0 V that fails from PC3D's state is solved again from the state at 0 V. Every option of the engine reaches
reverse bias (contact laws, resistive metal, skin resistance, the newer bulk models with their thermal generation, bulk
defects), and so do the 1D solver and the edge cells; there is no breakdown ({ref}`L79 <limit-l79>`).
`Numerics(reverse_bias=False)` returns the short-circuit state below 0 V, as before version 3.0.0.

## Resolution

PC3D represents the bulk with M harmonics per axis (M + 1 nodes). `resolution="Auto"` (the default) picks M = 10, 20
or 40 per axis from the device ({ref}`resolution-rule`): roughly, enough nodes to resolve the smallest surface region,
the illumination spot and the minority-carrier diffusion length. In 2D, x always gets at least 20. A fixed resolution
(10, 20 or 40) applies to all axes.

Fourier series converge quickly for smooth fields, but a contact narrower than the node spacing is averaged over a
whole node, and sharp features ring slightly. **Check important results at a higher resolution:**

```python
for res in ("Auto", 40):
    s = Simulation(dev, resolution=res)
    iv = s.light_iv()
    print(res, (s.hx, s.hy, s.hz), f"{iv.voc:.5f} V  FF {100 * iv.ff:.3f} %")
```

Any integer resolution works in picaflor, but PC3D only offers 10, 20 and 40, and the parity with PC3D was checked at
those values.

## Convergence

A solve has two stages with the default numerics:

1. **PC3D's outer iteration**, until the relative change of the total recombination between two outer iterations is
   below the goal (`convergence`, default 10⁻³), with the error of the previous iteration below twice the goal
   ({ref}`convergence-test`). It is abandoned after 30 iterations, or if the error exceeds 1000.
2. **The Newton stage** ({ref}`newton-stage`): from PC3D's result, PC3D's discrete equations are solved by Newton's
   method to a residual below 10⁻¹⁰, usually in 2–8 steps (up to about 40 near a saturating MIS contact). `r.newton`
   reports it.

PC3D's goal measures how much the answer still changes, not how far it is from the solution: at the default goal a
single solve's total recombination is typically 1–2 % from PC3D's own converged answer, and on fine 2D and 3D grids
several per cent (10 % for an IBC cell at 60 harmonics). The Newton stage removes that error, so the default results do
not depend on `convergence`. `converged` is True if either stage converged; if the Newton stage fails, picaflor keeps
PC3D's result and issues an {class}`~picaflor.numerics.OuterNewtonWarning`. With `Numerics.legacy()` only stage 1 runs,
as in PC3D, and its accuracy is set by the goal.

Unconverged points are skipped by the I–V macros, as PC3D skips them. With the default numerics a point counts as
converged when either stage converges, so the Newton stage recovers many points that PC3D's iteration leaves
unconverged (for example near a saturating MIS contact). If points go missing:

- **Very high injection relative to the doping** (low doping, high illumination, high voltage) is the usual cause.
  PC3D documents a minimum wafer doping for one-sun convergence; close to it, low-bias points may fail while
  higher-bias points converge.
- With `Numerics.legacy()`, try a tighter or looser `convergence`; with the default numerics a different resolution.
- Look at `r.errors` to see whether the error decreases slowly or diverges.

### Solves that end with a sentence

A solve that cannot be made ends with an exception of {mod}`picaflor.robust` whose message names what failed and what to change,
without a module path or an internal name. All of them are `RuntimeError`, so code that catches `RuntimeError` keeps working.
`SolveError` is the base of `OpenCircuitError` (no open-circuit solve converged), `BulkDefectError` (a bulk defect pins the
solve and no usable open-circuit voltage or dark curve is found) and `QSSLifetimeError` (no steady state at a generation of
a quasi-steady-state lifetime); `EQEUnavailableError` (a quantum efficiency with optics that have no wavelength, see
{doc}`eqe`) is a `RuntimeError` of its own.

```python
from picaflor.robust import SolveError

try:
    r = Simulation(dev).light_iv()
except SolveError as err:
    print(err)                      # the sentence: what failed, what to change
```

Each of these sentences, and each warning of the engine that comes from a known limitation, names an entry of the
register of limitations ({doc}`../limits`) and carries its number as the attribute `limit`:

```python
import warnings
from picaflor.robust import LIMITS, limit_anchor

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    r = Simulation(dev).solve(0.3)
for w in caught:
    number = getattr(w.message, "limit", None)       # e.g. "L9", or None
    if number:
        print(number, LIMITS[number], "limits.html#" + limit_anchor(number))
```

After a failure a solve is repeated before it gives up ({ref}`restarts`): an open-circuit solve from an estimate that uses
the lifetime table, from lower starts and by raising the generation in steps; a contact-mode solve by raising the
generation from a fraction of it, then from the nearest lower voltage that converges (in a voltage sweep, first from the
neighbouring points of the sweep). A restarted open-circuit state is accepted only when it is converged and its current is
below 2 % of the generated current. The restarts act only after a failure, so a case that solved before gives the same
numbers, and only with the default numerics: `Numerics.legacy()` has no restarts. `Simulation.solve(voltage,
recover=False)` solves once, without them. {doc}`../limits` lists the cases that still end with a sentence or a warning.

## Speed

Typical times on a 2-core machine with the default numerics: a 2D light I–V (PERC 2D) about 0.5 s, a 3D light I–V
about 4 s (IBC 3D at Auto resolution); single solves 0.07 s (PERC 2D at 40 harmonics) to 2.8 s (IBC 3D at 40), 13 s
(IBC 3D at 60) and 55 s (IBC 3D at 80). Most of it is the Newton stage; `Numerics.legacy()` is 2–11× faster and stops at PC3D's goal
(table in {doc}`numerics`). The work is NumPy and SciPy; independent operating points parallelise over processes
(`Numerics(workers=N)`). If several programs share the CPU, limit the BLAS threads (`OPENBLAS_NUM_THREADS=1`):
oversubscribed threads slowed the Newton stage 5–20× in tests.

Some version 2.1 switches cost time: a Schottky contact with image-force lowering near an S-shaped I–V, the fixed-charge
law (about ×3 on a light I–V), the vertical resistance at every skin node (×17 on IBC 3D) and a TLS stack per
polarity in 3D (×1.7).

## Analysis of the results

The free-energy loss analysis comes with every solve ({doc}`fela`). The analysis functions of version 2.1
({doc}`analysis`) add the current losses, Rs(J) and Rs(MPP), temperature coefficients, the optical balance, the
Lambertian reference, a simulated QSSPC lifetime and fitting; example notebooks 1, 2, 4 and 5 end with them, and
notebooks 12–15 use the rest of the version 2.1 extensions.

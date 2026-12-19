# Numerical options: defaults and legacy

`Simulation(dev, numerics=...)` takes a {class}`~picaflor.numerics.Numerics` object. It decides *how* PC3D's equations
are solved, never *which* equations: the physics is set by the device and its `physics` field. Each option is accepted only
when its results are shown to be equivalent to, or more accurate than, PC3D's ({doc}`../modelling/numerics`).

```python
from picaflor.numerics import Numerics
from picaflor.simulate import Simulation

sim = Simulation(dev)                                    # the defaults: converged answers, vectorised solvers
sim = Simulation(dev, numerics=Numerics.legacy())        # PC3D v1.7's own numerics, bit for bit
sim = Simulation(dev, numerics=Numerics(workers=4))      # the defaults, with independent solves in 4 processes
```

## The defaults and their reasons

**The defaults return the solution of PC3D's equations; `Numerics.legacy()` returns where PC3D's iteration stopped.**

PC3D iterates until the total recombination changes by less than the device's `convergence` goal (10⁻³ by default)
between two iterations. That test measures the remaining change of the answer, not its distance from the solution, and
PC3D's iteration converges slowly. At the default goal a single solve's total recombination is typically 1–2 % from
PC3D's own converged answer, and on fine grids further:

| single solve at 0.55 V | legacy time | default time | legacy answer off by (total recombination) |
|---|---|---|---|
| PERC 2D, 40 harmonics | 0.03 s | 0.07 s | 1.0 % |
| PERC 2D, 160 harmonics | 0.11 s | 0.64 s | 4.2 % |
| PERC 2D, 320 harmonics | 0.31 s | 2.8 s | 5.1 % |
| IBC 3D, 20 harmonics | 0.11 s | 0.39 s | 1.8 % |
| IBC 3D, 40 harmonics | 0.44 s | 2.8 s | 5.7 % |
| IBC 3D, 60 harmonics | 2.0 s | 12.8 s | 10 % |
| IBC 3D, 80 harmonics | 5.0 s | 55 s | 11 % |
| light I–V, PERC 2D (goal 10⁻³) | 0.28 s | 0.53 s | Voc, Jsc 3·10⁻⁵; FF, η 5·10⁻⁴ |
| light I–V, IBC 3D (Auto, 20 × 10 × 20) | 1.6 s | 3.7 s | Voc 10⁻⁵, Jsc 5·10⁻⁵, FF 5·10⁻⁵, η 10⁻⁴ |

Before the faster preconditioner the default (Newton) times were 6–10× longer on fine grids: PERC 2D at 160 and 320 harmonics 5.6 and
36 s, IBC 3D at 40, 60 and 80 harmonics 17, 79 and 529 s, the light I–V curves 1.9 and 7.9 s (same machine).

(A 2-core cloud machine; the legacy single solves with the vectorised solvers, `fast=True`, which are bit-identical to
`Numerics.legacy()` alone and several times faster than its scalar code; the "off by" column is the difference between
the two answers, and the default one is the converged answer to 10⁻¹⁰. Absolute times vary by a factor of two or more
between machines; example notebook 10 repeats the comparison on its own machine.) Tightening `convergence` with the legacy numerics helps, at the cost of tens to hundreds of
iterations, and does not help where PC3D's iteration never settles.

With the defaults picaflor runs PC3D's iteration first, unchanged, and then a **Newton stage** ({ref}`newton-stage`). The stage applies Newton's method to the same discrete equations: the flux balance at every surface node and the bulk source terms consistent with the bulk they produce. Its linear solves are preconditioned with the bulk's exact response to the surface values and the coupling to the source terms. Before this preconditioner, PC3D's own surface Jacobian alone made the stage many times slower on fine grids. It converges in 2–8 steps
(up to about 40 near a saturating MIS contact) to a residual of 10⁻¹¹ or less. On the reference cases the default answers are within 10⁻¹³ of references converged
to 10⁻¹⁵ (10⁻⁹ for the defect, temperature and doping cases), against 10⁻⁴ to 6·10⁻² with the legacy numerics; and
running one more pass of PC3D's own iteration from them changes nothing beyond 10⁻¹¹. The equations are evaluated by
the solver's own routines, so every physics option is included: `Physics.modern()`, skins, MIS contacts, layouts,
defects, temperature and doping models.

```python
r = Simulation(dev).solve(0.55)
r.converged, r.iterations          # PC3D's iteration: True, 4
r.newton                           # {'converged': True, 'steps': 3, 'gmres': 239, 'residual': 2.9e-13}
```

Two details of PC3D's iteration are not functions of the state, and the Newton stage treats them as follows. The damped
bulk-defect rates are Newton unknowns of their own, ln(p n/n_i²) at every defect node with one more equation per node
(`Numerics.defect_unknowns`, {ref}`newton-stage`); near a strong defect Γ is a small remainder of the bulk series, and the
Newton stage converges there only this way. Where PC3D's bulk series gives Γ ≤ 0 (PC3D halves Γ there every iteration)
it uses Γ = 0. In one reference case (a point defect at short circuit) PC3D's iteration never reaches a solution of its
own equations; the Newton stage does, and its total recombination differs from PC3D's tightly converged value by
3.5·10⁻⁴.

If the Newton stage does not converge, picaflor first solves the point again from a state that converges
({mod}`picaflor.continuation`: in a sweep from the neighbouring voltages, in a single solve from a lower generation or a lower
voltage). If that fails too, it keeps PC3D's own result, issues an {class}`~picaflor.numerics.OuterNewtonWarning` and sets
`r.newton["converged"] = False`. The warning names the cause as an entry of the register of limitations, and
`r.newton["limit"]` holds its number: PC3D's iteration far from the solution ({ref}`L35 <limit-l35>`), the clip of Γ ≤ 0
next to a strong point or plane defect ({ref}`L9 <limit-l9>`) or elsewhere in the bulk ({ref}`L36 <limit-l36>`), open
circuit behind a strongly limiting MIS contact ({ref}`L37 <limit-l37>`; an open-circuit attempt that the restarts
recover gives no warning). A robustness scan of 300 solves covers three device files, modern physics, MIS contacts of five strengths, contact resistance with surface SRH and two defect cases, in light and dark from 0 to 0.7 V and at Voc. As single solves the Newton stage failed in 13 of them: 4 that PC3D's own iteration does not converge, 8 low-bias dark solves of strong point and plane defects, and 1 open-circuit solve behind a strongly limiting MIS contact. Run as voltage sweeps, with the continuation, 8 remain: the 4 are recovered, and one of the
defect solves. Example notebook 10 shows the defaults and the legacy numerics side by side.

**When to use `Numerics.legacy()`:** to reproduce PC3D's numbers exactly, or for quick exploratory sweeps where speed
matters more than the last per cent on fine grids.

## The options

| option | default | legacy | effect | equivalence |
|---|---|---|---|---|
| `outer` | `"newton"` | `"pc3d"` | `"newton"`: the Newton stage after PC3D's iteration; `"pc3d"`: PC3D's iteration only (an Anderson-accelerated alternative was tried and not adopted) | `"newton"`: PC3D's equations solved to round-off; within 10⁻⁶ of references converged to 10⁻¹⁵ |
| `surface_solver` | `"sparse"` | `"dense"` | the final surface Newton step of PC3D's iteration (`RefineSurfaces`): `"sparse"` solves its matrix with SciPy's SuperLU, 2.4–3.4× faster on large 3D grids (IBC 3D at 80 harmonics: 4.8 s → 1.4 s, 83 MB); `"banded"` runs PC3D's elimination on band storage, the same numbers in a fraction of the memory (2.8 GB → 0.12 GB at 80 harmonics) | `"banded"` bit-identical to `"dense"`; `"sparse"` solves every surface system at least as accurately as PC3D (below) |
| `vectorised` | `True` | `False` | the vectorised solvers (also `Simulation(dev, fast=True)`) | bit-identical |
| `workers` | `1` | `1` | the independent solves of the light, dark and pseudo I–V, Suns-Voc, the Accurate EQE, {meth}`~picaflor.simulate.Simulation.solve_many` and the network's unit-cell table run in N processes | bit-identical |
| `mp_context` | `""` | `""` | the multiprocessing start method for `workers > 1` (`"fork"`, `"spawn"`, …) | — |
| `element_jacobian` | `"fd"` | `"fd"` | PC3D's finite-difference element Jacobian (a Broyden alternative was tried and not adopted) | — |
| `continuation` | `True` | `False` | a solve whose Newton stage fails is solved again from a state that converges ({mod}`picaflor.continuation`): in a contact-mode voltage sweep (light and dark I–V, {meth}`~picaflor.simulate.Simulation.sweep`) from the converged state of the nearest point of the sweep, the contact voltage stepped to its own; in a single contact-mode solve by raising the generation from a fraction of it, then from the nearest lower voltage that converges (`Simulation.solve(..., recover=True)`, the default); at open circuit from other starts and the generation ramp. Not where the Newton stage took no step while the clip of Γ ≤ 0 acts ({ref}`L36 <limit-l36>`). Acts with `outer="newton"` only | untouched where nothing fails: bit-identical |
| `table_reference` | `True` | `False` | with a bulk lifetime table, the reference diffusion length of the bulk solution and the starting estimate of the open-circuit voltage come from the table ({func}`picaflor.srh.table_reference_lifetime`), for every solve of the simulation; `False`: the device lifetime, as PC3D | the converged equations change only through the truncated Fourier series: at most 1.7·10⁻⁵ of Jsc at a point of the I–V, 100 to 3000 times below the difference between resolutions 20 and 40 |
| `table_resolution` | `True` | `False` | with a bulk lifetime table, the "Auto" resolution also takes the table's diffusion length ({ref}`resolution-rule`), and a {class}`~picaflor.robust.ResolutionWarning` names a higher resolution when the depth step is longer than half that length ({ref}`L28 <limit-l28>`) | cases whose table is not short against the mesh: bit-identical |
| `defect_unknowns` | `True` | `False` | the Newton stage keeps the state of every bulk-defect node as an unknown, ln(p n/n_i²), with its own equation ({ref}`newton-stage`); `False`: the states at their fixed point | the same equations: converged solves of defect devices change in the last digits (at most 1.6·10⁻¹⁰); devices without defects bit-identical |
| `reverse_bias` | `True` | `False` (no Newton stage) | in a contact-mode solve below 0 V the Newton stage's surface unknown is w = ln(n_min/n_min,0), so the junctions go into reverse bias and shunts and saturation currents carry their reverse current ({doc}`../modelling/reverse_bias`); `False`: ln Γ, with which such a solve ends at the short-circuit state with a warning | solves at 0 V and above and open-circuit solves: bit-identical |

`outer="newton"` and a `surface_solver` other than `"dense"` switch the vectorised solvers on (they are bit-identical
to the PC3D path). `Numerics(outer="pc3d")` keeps the other defaults and stops at PC3D's goal;
`Numerics(outer="pc3d", surface_solver="banded", table_reference=False, table_resolution=False)` is bit-identical to
`legacy()` with the vectorised solvers' speed and small memory. `Numerics.accelerated()` remains as another name for the defaults.

## Parallel solves

```python
sim = Simulation(dev, numerics=Numerics(workers=4))
iv = sim.light_iv()                                   # the sweep's solves run in 4 processes
results = sim.solve_many([(v, False) for v in (0.5, 0.55, 0.6, 0.65)])   # a parameter study
```

Each worker receives a copy of the `Simulation` once; the results come back in the order of the request and are equal
bit for bit to solving the points one after the other. On Windows (and with `mp_context="spawn"`) every worker starts
a fresh Python, so a script must protect its entry point:

```python
if __name__ == "__main__":
    main()
```

The start-up (about a second per worker) pays off for macros of several seconds or more. Workers are not on by
default: they gave 1.1–1.4× with 2 processes, need the entry-point guard on Windows and multiply the memory of large
3D runs.

If other programs share the CPU, limit the BLAS threads of each process (for example `OPENBLAS_NUM_THREADS=1` in the
environment): oversubscribed BLAS threads slowed the Newton stage 5–20× in tests.

## The sparse surface step

PC3D eliminates the surface Newton system without pivoting; on some ill-conditioned short-circuit solves that leaves a
relative residual of up to 10⁻⁷, where SuperLU's is below 10⁻¹⁴. The sparse step was adopted because on every surface
system of the reference cases its residual is no larger than PC3D's. With `outer="pc3d"` its results differ from
`legacy()` by up to ~10⁻⁷ in contact potentials and loss-analysis terms of those solves (terminal currents, I–V curves
and EQE agree to 10⁻¹⁰); with the Newton stage the difference disappears into the converged answer.

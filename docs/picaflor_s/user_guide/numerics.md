# Numerical options: defaults and legacy

`PC3S(dev, numerics=...)`, `surface_parameters(dev, label, numerics=...)` and `j0_table(..., numerics=...)` take a
{class}`~picaflor_s.numerics.Numerics` object. Each option is accepted by a test described, with its equivalence class, on picaflor's
page {doc}`../../modelling/numerics`. Since version 2.0 the defaults are the accepted options: PC3S's equations solved by Newton's method, and the reuse of identical solves.
`Numerics.legacy()` is PC3S v1.0's relaxation exactly: with it picaflor-s reproduces PC3S in Excel and its golden files bit
for bit.

```python
from picaflor_s import PC3S
from picaflor_s.numerics import Numerics

s = PC3S(dev)                                    # the defaults: Newton, reuse of identical solves
s = PC3S(dev, numerics=Numerics.legacy())        # PC3S's own relaxation, bit for bit
```

| option | values | effect | equivalence |
|---|---|---|---|
| `solver` | `"newton"` (default), `"relaxation"` (legacy) | `"newton"` solves PC3S's discrete equations (the fixed point of its relaxation) by Newton's method, in a few steps and to round-off, in every contact mode — including Floating, Open and the solves where the relaxation stalls or never converges. FlatBand results stay PC3S's own (see below). About as fast as the relaxation on 3D grids or faster (see below) | class C |
| `reuse_solves` | `True` (default), `False` (legacy) | a solve whose inputs equal an earlier one's on the same `PC3S` object (grid, device, mode, voltage, generation) returns that solve's state and result: in `surface_parameters` the Spectral macro's dark solve repeats the Recombination macro's 0.5 V solve | bit-identical |
| `stop` | `"recombination"` (default), `"residual"` | for the relaxation only: `"residual"` also requires the estimated remaining error of φp, φn below `convergence`: more relaxation sweeps, a result closer to the converged one | class C |
| `doping`, `continuity_solver` | PC3S's | alternatives were tried and not adopted | — |

The defaults' results differ from PC3S's by PC3S's own iteration error, which at the default goal (10⁻⁴) is up to a
few per cent in single solves (and 1.4 % in J01 of the plane-defect case C9). `Numerics(solver="relaxation")` gives
PC3S's results bit for bit too (the reuse of solves changes nothing). `Numerics.accelerated()` remains as another name
for the defaults.

**Why Newton is the more accurate.** At its default goal PC3S stops while the total recombination still changes
slowly; at tight goals its relaxation stalls in Floating mode (the emitter's electron equation stays 0.2–0.5 %
unsatisfied while the updates fall to 10⁻¹³ V) and does not converge at all in some Floating and Open solves. The
Newton option satisfies all three equations to a relative residual of 10⁻⁷ or better and agrees with PC3S's own fully
converged answers within 10⁻⁷ wherever those exist. Example notebook 10 shows the comparison on PC3S's example,
including a Floating solve where the relaxation stays 1.3 % off at a goal of 10⁻¹⁰.

**If Newton fails.** Should a Newton solve not converge (or fail, e.g. on a singular system), picaflor-s solves it again by
PC3S's relaxation from PC3S's own starting point, issues a {class}`~picaflor_s.numerics.NewtonFallbackWarning` and records
`(mode, voltage)` in `PC3S.newton_fallbacks`. That solve's result is then PC3S's. To turn the warning into an error:
`warnings.simplefilter("error", NewtonFallbackWarning)`.

**Speed on 3D grids.** Each Newton step uses the analytic Jacobian and GMRES preconditioned by a
nested-dissection factorisation that is kept for the following solves on the same object; a light solve on a large
3D grid starts from a solve at half the resolution. Times on a 2-CPU machine (PC3S's example unless stated):

| task | earlier Newton | Newton (default) | relaxation (`legacy()`) |
|---|---|---|---|
| dark solve, resolution 20 / 40 / 60 | 1.8 / 10.5 / 128 s | 0.5 / 3.0 / 20 s | 0.8 / 3.7 / 20 s |
| light Bipolar / Floating / Open solve, resolution 40 | 40 / 40 / 66 s | 5.1 / 5.2 / 4.4 s | 3.3 / 3.2 / 5.4 s |
| Lateral (sheet resistance) solve, resolution 40 | 6.9 s | 2.0 s | 13.7 s |
| `surface_parameters`, resolution 40 / 60 | 39 / 446 s | 13 / 98 s | 28 / 152 s |
| `j0_table`, 9 voltages, resolution 40 (notebook 05's emitter) | 140 s | 17 s | 23 s |

The relaxation's results in this table differ from the converged ones by 0.1–11 %; Newton's by less than 1e-7.

**Results and solve order.** The kept factorisation only preconditions each step, so the answer is the same solution of PC3S's equations. Its last digits depend on the solves before it on the same object, at the level of the stop rule (about 1e-8 relative at the default goal). For example, `dark_jv` and `macro_recombination` at the same voltage agree to that level, not bit for bit. `Numerics.legacy()` keeps PC3S's history-independent results.

**FlatBand.** PC3S's flat-band loop stops when the signed largest ψ update falls below the goal, i.e. as soon as that
update is negative, so its FlatBand result (and a dark solve at 0 V) is a partly relaxed ψ. Both solvers keep that
loop, so those results are PC3S's.

Every `SolveResult` carries `residuals`: for ψ, φp and φn, the largest update one more relaxation sweep would make
and the relative residual of the discrete equation, a measure of the distance of a solve from its converged answer. The
table on {doc}`../../modelling/numerics` gives each option's status and the time it saves.

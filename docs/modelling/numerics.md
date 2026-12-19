# Numerical options and their equivalence

The numerical options make picaflor and picaflor-s faster and more accurate without changing the equations they solve.
Each change is an option of {class}`picaflor.numerics.Numerics` or {class}`picaflor_s.numerics.Numerics`. The accepted
options are the defaults (since version 2.0; picaflor's Newton stage since version 2.1), except parallel
workers, which stay opt-in; `Numerics.legacy()` gives the faithful ports this manual describes, PC3D's and PC3S's own
algorithms, bit for bit. A change is accepted when it passes a test whose criterion depends on its class:

| class | kind of change | accepted when |
|---|---|---|
| A | same arithmetic in the same order (vectorising, reusing an identical solve, solving points in parallel) | every output bit for bit, iteration counts equal |
| B | same iteration, different linear algebra | every output within 10⁻¹⁰ relative, iteration counts equal; for a change of the linear solver alone: on every linear system it solves, its residual ‖Ax − b‖/‖b‖ is no larger than the present solver's (or below 10⁻¹³, round-off) |
| C | a different iteration for the same discrete equations | the new solver at a tight goal (10⁻¹⁰) agrees within 10⁻⁶ with the converged reference (below); and at default settings it is at least as close to that reference as the old solver |
| D | a different discretisation of the same model | converges to the old result as its own step is refined, and is within 10⁻³ of it at its default step |

**The converged reference.** The present code is run at goals 10⁻¹⁰, 10⁻¹¹, … until one more
decade of tightening moves no output by more than 10⁻⁸; that run is the reference. Outputs that never settle, and
solves that do not converge at the reference goal, are listed with it and left out of the class C comparison. The
first references, at 10⁻¹⁰ alone, were not converged to 10⁻⁶ on some outputs, so a more accurate solver failed against
them.

**Distances.** A difference is measured on each output's own scale rather than relative to the output, which near-zero outputs dominated. The scales are: for currents, the case's largest current (≈ Jsc); for voltages, its largest voltage; for powers, its largest power; for each column of an I–V table, that column's largest value; for loss-analysis terms, the solve's generation (fractions are taken as they are); for recombination rates, the generation rate; for fields, their largest value; and for picaflor-s solve totals, the solve's total recombination. J0 values stay relative, with floors of 10⁻¹⁵ A/cm² (J01) and
10⁻⁹ A/cm² (J02). Everything else (efficiency, FF, EQE, ρsh, T(λ), …) stays relative.

"Outputs" are everything in the golden reference files plus, on a benchmark set of large domains, the terminal
current, total recombination and converged Γ map of each solve, the light I–V and the EQE (picaflor), and J01, J02, Gsh,
ρsh, T(λ) and every solve's totals (picaflor-s).

## The options and their status

| option | class | status | headline |
|---|---|---|---|
| vectorised 2D surface matrix (in `fast=True`) | A | adopted | PERC 2D 320 h 1.24× |
| `surface_solver="banded"` | A | adopted | IBC 3D 80 h: memory 2.8 GB → 0.12 GB, 1.4×; 100 h runs |
| `surface_solver="sparse"` | B (residual) | adopted | IBC 3D 80 h 3.4× (4.8 s → 1.4 s, 83 MB); a default since version 2.0 |
| `workers` | A | adopted | light I–V 1.1–1.3×, EQE 1.4× with 2 processes |
| picaflor-s `reuse_solves` | A | adopted | `surface_parameters` 1.16–1.19× |
| picaflor-s residuals in `SolveResult` | A | adopted | — |
| picaflor-s `stop="residual"` | C | adopted | more accurate at default goals; more sweeps |
| picaflor-s implicit doping | D | tried, not adopted | PC3S's explicit steps carry ~1 % time error |
| picaflor-s Krylov continuity solves | C | tried, not adopted | slower; less accurate on one case |
| picaflor Broyden element Jacobian | C | tried, not adopted | little to save; less accurate on two golden groups |
| picaflor-s `solver="newton"` | C | adopted | PC3S's equations to round-off in 2–16 steps, every mode; 1.5–10× faster in 1D/2D, 1.6–4× slower in 3D |
| picaflor Anderson-accelerated outer iteration | C | tried, not adopted | 3–40× closer to converged at default goals, but one solve of the point-defect validation case that PC3D itself never settles differs by 4e-6 |
| picaflor-s Newton on 3D grids: analytic Jacobian, nested-dissection block preconditioner with inexact GMRES, factorisation kept across solves, coarse-to-fine start | C | adopted | resolution 40: dark solve 10.5 → 3.0 s, `surface_parameters` 39 → 13 s, 9-voltage `j0_table` 140 → 17 s (relaxation 3.7, 28, 23 s) |
| picaflor `outer="newton"`: PC3D's discrete equations solved by Newton–Krylov after PC3D's iteration | C | adopted; a default since version 2.1 | golden cases at default goals 10⁻⁴–6·10⁻² → 10⁻¹³ from the converged reference; every solve converges, also with `Physics.modern()`, skins, MIS contacts and defects |
| picaflor: the Newton stage's preconditioner with the bulk's exact response and the coupling to the source coefficients ({mod}`picaflor.newton_precond`) | C | adopted (short-circuit loss-analysis terms within 10⁻⁴) | GMRES 4–40× fewer iterations; the same solutions as the Newton stage before it to 10⁻⁸ apart from loss-analysis transport terms at short circuit (round-off, up to 4·10⁻⁵ in either version); 2 more solves of the robustness scan converge |
| picaflor `continuation`: in voltage sweeps a failed Newton point is solved again from a converged neighbour | C | adopted; a default | every point where PC3D's iteration does not converge recovered in the robustness scan (failures 13 → 8 of 300); untouched points bit-identical |
| the accepted options become the defaults; `Numerics.legacy()`; picaflor-s falls back to the relaxation if Newton fails | — | adopted | picaflor: vectorised + sparse (+ Newton stage from version 2.1); picaflor-s: Newton + reuse of solves |
| picaflor `table_reference`: with a bulk lifetime table, the reference diffusion length of the bulk solution and the open-circuit start from the table | D (the truncated series of the source term −L⁻²Γ changes) | adopted; a default since version 2.4 | results with a table change by 110 to 2800 times less than from 20 to 40 harmonics; a 5 ns table returns its quasi-steady-state lifetime in 0.2 s per point instead of failing |
| picaflor `table_resolution`: the Auto resolution takes the diffusion length of a lifetime table, with a `ResolutionWarning` | D | adopted; a default since version 2.4 | the dark current of a 5 ns wafer from 2.05 to 1.31 times the long-base value at Auto (1.02 at the recommended 160) |
| picaflor restarts of single solves and at open circuit (`continuation`, {ref}`restarts`) | C | adopted; a default since version 2.4 | untouched where nothing fails: bit-identical; the class-1 MIS points recovered as single solves |
| picaflor: no Newton stage from a PC3D state that missed its stop test (contact mode), no restart where the Newton stage takes no step while the clip acts | C | adopted; a default since version 2.4 | 14 measured points 898 s → 207 s, 12 converged instead of 10; the dark I–V of a 5 ns wafer 485 s → 44 s |
| picaflor `defect_unknowns`: the bulk-defect states as Newton unknowns | C | adopted; a default since version 2.4 | a strong line defect: every I–V point converges, within 3·10⁻⁹ of PC3D at goal 10⁻⁹, 141 s → 1.6 s; converged solves of defect devices change by at most 1.6·10⁻¹⁰ |
| picaflor `reverse_bias`: below 0 V in contact mode the surface unknown w = ln(n_min/n_min,0) and the bulk series without the clip ({doc}`reverse_bias`) | C | adopted; a default since version 2.4 | solves at 0 V and above bit-identical; below 0 V a shunt carries G_sh·abs(V) within 1.3·10⁻⁴ to −20 V, where PC3D's variables return the short-circuit state |

Times are for a 2-core machine; `tools/benchmark.py` measures them on any machine. They are never a
criterion.

## Findings on the default goals

The convergence goals of PC3D (relative change of the total recombination, 10⁻³ by default) and PC3S (likewise,
10⁻⁴) stop the iterations before their own converged answers by more than their goals suggest. For picaflor-s: 0.1 % on
PC3S's example, 1.4 % for the plane-defect case and 3 % for a light Bipolar solve of an undiffused surface. For picaflor:
10⁻⁴ (normalised) on the golden cases, 1–2 % in total recombination of PERC 2D at 40 and IBC 3D at 20 harmonics, and
4–10 % on fine grids (PERC 2D at 160, IBC 3D at 60). With `Numerics.legacy()` a tighter `convergence` (e.g. 10⁻⁸) is
the way to reduce it. The defaults remove it: picaflor-s's Newton solver and picaflor's Newton stage solve the discrete
equations to round-off rather than stopping at a goal, and also converge where the original iterations do not
(example notebook 10).

Two further findings: PC3S's relaxation stalls in Floating mode (the emitter's electron equation stays 0.2–0.5 %
unsatisfied while the updates fall to 10⁻¹³ V), and its flat-band loop tests the signed largest ψ update, so it stops
as soon as that update is negative (the FlatBand result is a partly relaxed ψ; both solvers keep it). In picaflor, one
short-circuit solve (validation device D3) never settles in state although R_tot does, and the loss
analysis at short circuit carries terms of 10⁵ A/cm² that do not settle at any goal. The cause for D3 is this:
at the point defect PC3D's bulk series gives Γ ≤ 0, PC3D halves Γ there each iteration until it underflows to 0, and
from then on no longer updates that node's damped defect state; the frozen defect rate leaves PC3D's state 0.28 (in
the source terms) from a solution of its own equations. Newton finds the solution (Γ = 0 there); its total recombination
differs from PC3D's tightly converged one by 3.5·10⁻⁴.

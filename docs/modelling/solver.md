# Numerical solution

This page describes how a solve proceeds, how convergence is judged, and the rules PC3D uses to choose between 2D and
3D and to set the resolution. picaflor follows PC3D's call order exactly, so that not only the converged answer but the
iteration path is the same (PC3D's VBA routines are named in brackets). With the default numerics a Newton stage then
solves the same discrete equations to round-off ({ref}`newton-stage`); `Numerics.legacy()` stops after PC3D's steps.

## Outline

The unknowns of the outer iteration are Γ and Ψ on the front and rear surface nodes. Everything in the bulk follows
from them and from the Q source terms through the Fourier solution ({doc}`fourier`).

```text
Initialise: uniform splitting V everywhere                             [InitializeGammaPsi]
Q from G (R = 0, gradients = 0) → C → A, B
4 (2D) or 8 (3D) × { surface gradients → surface recombination → local Newton on Γ → A, B }
bulk Γ, recombination
repeat up to 30 times:                                                    [SolveSurfaces]
    bulk gradients → Q → C → A, B
    coarse Newton adjustment of the surfaces                              [AdjustSurfaces2D/3D]
    4 or 8 × { surface gradients → surface recombination → local Newton on Γ and Ψ → A, B }   [RefineLocal]
    bulk Γ, recombination → convergence test
one full Newton step on each surface                                      [RefineSurfaces]
bulk Γ, recombination
Newton stage on the complete discrete system (default numerics; not in PC3D)
terminal current, loss analysis
```

## Initialisation

The quasi-Fermi potentials on both surfaces are set to the contact potentials, so the splitting is V everywhere. Γ and
Ψ follow from the inverse maps ({doc}`bulk`), with Γ at least the equilibrium minority density, and the same values
fill the bulk. Every solve starts from this state, including every point of an I–V curve.

## The three levels of surface update

**Coarse adjustment** (`AdjustSurfaces`). Each surface is divided into 3 × 3 equal elements (3 in 2D), giving 4 element
nodes per axis. The unknowns are corrections ΔΓ and ΔΨ at the element nodes (16 in 2D, 64 in 3D for both surfaces),
interpolated linearly (bilinearly in 3D) onto the surface nodes. The residuals are the nodal flux errors averaged over
the region around each element node. The Jacobian is built by forward finite differences (ΔΓ = 0.01·Γ(V) + $n_\mathrm{min,eq}$,
ΔΨ = 0.01·Vt), recomputing only the A/B coefficients and surface gradients for each perturbation, and the Newton step is
solved by full matrix inversion. ΔΨ is damped as ΔΨ·Vt/(Vt + |ΔΨ|). This step corrects long-wavelength errors
quickly.

**Local refinement** (`RefineLocal`). At each surface node, a 2 × 2 Newton step on (Γ, Ψ) for the (hole, electron)
errors, with an analytic Jacobian of that node alone: bulk-flux sensitivities from diag(F·K·F⁻¹) with
K = k·coth(kH), the recombination derivative, the centre weight of the lateral stencil and the contact terms. The step
is damped by 0.7. In the initial loops only Γ is updated.

**Full refinement** (`RefineSurfaces`). After the loop, one Newton step on the complete system of each surface
(2·Nx·Ny unknowns) with the nine-point lateral stencil, solved by banded LU decomposition without pivoting.

Throughout, a Γ update that would make Γ ≤ 0 halves Γ instead.

(convergence-test)=
## Convergence test

After each outer iteration the relative change of the total recombination is

$$\varepsilon = \frac{|R_\mathrm{tot}^\mathrm{new} - R_\mathrm{tot}^\mathrm{old}|}{\max(R_\mathrm{tot}^\mathrm{old},\,G_\mathrm{tot})}.$$

The solve has converged when ε is below the goal (`convergence`, default 10⁻³) and the previous ε was below twice the
goal. It is abandoned (marked unconverged) if ε exceeds 1000 or after 30 iterations; the final refinement still runs.
The test measures the remaining change of $R_\mathrm{tot}$, not its distance from the solution. PC3D's iteration
converges slowly, so at the default goal a single solve's total recombination is typically 1–2 % from PC3D's own
converged solution (0.8 % for PC3D's PERC example at 0.55 V), and on fine grids further: 4 % for PERC 2D at 160
harmonics and 10 % for an IBC cell at 60 harmonics. I–V figures of merit move less (10⁻⁵ to
10⁻³). A tighter goal helps at the cost of many iterations; the Newton stage removes the
error.

(newton-stage)=
## Newton stage (default numerics)

PC3D's solution is the fixed point of its outer iteration: the nodal flux balance holds for holes and electrons at
every surface node, and the bulk source coefficients (the Fourier coefficients of the Q terms, `CalculateC`) are those
that the bulk Γ they produce implies. After PC3D's last step, picaflor solves exactly these equations by Newton's method
({mod}`picaflor.outer_newton`, `Numerics(outer="newton")`, the default):

- unknowns ln Γ and Ψ/Vt on the surface nodes (in a contact-mode solve below 0 V, w = ln(n_min/n_min,0) in place of
  ln Γ, {doc}`reverse_bias`) and the scaled source coefficients; residuals the nodal flux errors and
  the change one `CalculateC` would make, evaluated by the solver's own routines, so every physics option is included;
- Jacobian-free Newton–Krylov: GMRES with directional derivatives by finite differences. Its preconditioner
  ({mod}`picaflor.newton_precond`) is block upper triangular: −1 on the source coefficients, the exact coupling
  of the surface equations to them (a finite difference of the surface residual alone, which needs no bulk
  evaluation), and a model of the surface Jacobian in which PC3D's diagonal approximation of the bulk's response is
  replaced by the exact response — diagonal in the lateral Fourier modes, k·coth(kH) on the same face and k/sinh(kH)
  across the wafer. In 2D the model is factorised densely (on the first column of nodes; PC3D's second column is its
  mirror copy); in 3D its Fourier-mode diagonal (4 × 4 per mode) is followed by one correction with PC3D's own surface
  Jacobian (sparse LU). If it cannot be built, PC3D's surface Jacobian alone is used. GMRES stops at a relative 10⁻⁶ or
  an absolute 10⁻¹³ of the scaled residual;
- steps limited per component (|Δ ln Γ| ≲ 1, |ΔΨ| ≲ 5 Vt), or, where that turns the step away from descent, the
  Newton direction scaled to the same largest component; backtracking on the 2-norm of the scaled residual;
- the scaling and the preconditioner are rebuilt at the present state when GMRES stops short or no step descends,
  and before convergence is accepted;
- a longer GMRES (restart 100) where the first stops short;
- it stops when a step is below 10⁻⁹ or the residual below 10⁻¹², provided the residual at the scaling of the final
  state is below 10⁻¹⁰ (or below 10⁻⁹ where the steps have stopped gaining or no step descends any more); it gives up
  after 5 steps gaining less than 1 % near convergence, or 60 steps.

Two details of PC3D's iteration are not functions of the state. Where the bulk series gives Γ ≤ 0, PC3D halves Γ there
each iteration; the Newton stage takes the limit, Γ = 0 (the clip), except in a contact-mode solve below 0 V, where the
series is used as it is ({doc}`reverse_bias`). PC3D keeps the bulk-defect rates as damped states;
the Newton stage keeps them as unknowns of their own (`Numerics.defect_unknowns`, the default):

- the unknown of every defect node d is $v_d = \ln(p n/n_i^2)$ at the node, and the defect's rate there is
  $s_d = I_o\,g\,\mathrm{expm1}(v_d/n)$, with g the node's geometric factor of {doc}`defects`; the source coefficients are
  formed from these rates as PC3D's iteration forms them from its states;
- one more equation per node: $(\Gamma_\mathrm{series}(d) - \Gamma_R(v_d))/d_d = 0$, where Γ_series is the bulk series at
  the node and $\Gamma_R(v) = 2(n_i^2 e^{v} - p_0 n_0)/(p_0 + n_0 + \sqrt{(p_0 - n_0)^2 + 4 n_i^2 e^{v}})$ the excess
  density for which $p n = n_i^2 e^{v}$;
- the row scale $d_d = \max(\Gamma_R'(v_d), \Gamma_\mathrm{res}/10^{-10})$ has a floor set by the resolution of Γ at a
  bulk node, $\Gamma_\mathrm{res} = \epsilon\,\Gamma_\mathrm{ref} \max(1, \max|u_s|) \sqrt{n_s}$ (Γ there is a sum of
  terms from the n_s surface unknowns u_s, each known to ε|u_s|, ε the machine precision, Γ_ref the largest Γ of the
  start), divided by the stage's verification tolerance 10⁻¹⁰;
- the unknown is scaled as $w_d = b_d v_d$ with $b_d = \sqrt{\Gamma_R'(v_d)/d_d}$, so that neither the finite-difference
  steps nor the Krylov vectors become large; its block of the preconditioner is $-b_d$, and it is limited like ln Γ;
- the stage starts from one undamped step of PC3D's own defect update from PC3D's state,
  $s \leftarrow s + (R(\Gamma) - s)/(1 - c\,(\Delta\Gamma/\Delta R)\,R')$.

Near a strong defect Γ at the defect node is a small remainder of the series (6 × 10⁻⁷ of its terms for a line defect of
10⁻⁸ A/cm): with the states at their fixed point (`defect_unknowns=False`) the source rows carry that remainder, which
leaves a residual floor at round-off and a Newton step whose second-order term changes the defect rate by per cents. With
the defect unknowns every point of such a light I–V converges, to PC3D's own iteration at goal 10⁻⁹ within 3 × 10⁻⁹.

The stage usually needs 2–8 steps (up to about 40 near a saturating MIS contact, where PC3D's own answer is far off) and
leaves a residual of 10⁻¹¹ or less. It does not run for the solves PC3D refuses (no light at 0 V or in Voc mode), whose
answer is equilibrium, Γ = 0, and in contact mode at 0 V and above it is not started when PC3D's own iteration did not meet its stop test
(record `not_run`). A dark contact-mode solve at 0 V is one of the refused ones, but PC3D's stop test compares round-off
with round-off there (the change of the total recombination against a recombination and a generation that are both
zero), so its own flag stays False. The record of that solve then holds `deviation`, the largest excess carrier density
of the final state (bulk nodes and both surfaces) relative to the equilibrium minority density
({func}`picaflor.outer_newton.equilibrium_deviation`), and `equilibrium`, True when `deviation` is at most
{data}`~picaflor.outer_newton.EQUILIBRIUM_TOL` = 10⁻⁶ (a quasi-Fermi splitting of 26 nV at 300 K); such a solve counts as
converged. On the PERC 2D example `deviation` is 7 × 10⁻¹⁰ and J(0 V) = −3.2 × 10⁻²⁰ A/cm². The record's own
`converged` stays False and `skipped` stays, so a sweep's other points are unchanged, bit for bit; `Numerics.legacy()`
is unchanged. If it fails, PC3D's result is kept, the restarts below act, and if they fail too an
{class}`~picaflor.numerics.OuterNewtonWarning` is issued. The record of a failed stage (`result.newton`) holds `hint`, the
likely cause, `limit`, the number of the limitation that explains it ({doc}`../limits`: {ref}`L9 <limit-l9>`,
{ref}`L35 <limit-l35>`, {ref}`L36 <limit-l36>` or {ref}`L37 <limit-l37>`), and `clipped`, the number of bulk nodes where
the series of PC3D's state gives Γ ≤ 0 ({func}`picaflor.outer_newton.clipped_nodes`). Its validation ({doc}`../validation`):
within 10⁻¹³ of references converged to 10⁻¹⁵, the returned states are fixed points of PC3D's own iteration, and it
converges for every physics extension.

(restarts)=
## Restarts and continuation (default numerics)

A solve whose Newton stage fails is solved again from a state that converges ({mod}`picaflor.continuation`;
`Numerics(continuation=True)` and `outer="newton"`, the defaults; `Numerics.legacy()` has no restarts). A solve that
converged is never touched.

- **Open circuit.** A solve that did not converge, or ended at a state that is not open circuit (its current is not below
  2 % of the generated current), is started again from the flat-band estimate, which includes a lifetime table, from lower
  voltages, and then by the generation ramp: the cell is solved at a fraction of the generation and carried to the full
  generation in doubling steps, each one Newton's method from the state before. No finite result ends with
  `OpenCircuitError` ({ref}`L11 <limit-l11>`).
- **Single contact-mode solves** (`Simulation.solve(voltage, recover=True)`, the default): the generation ramp at the fixed
  contact voltage (with light), then voltage continuation from the nearest lower voltage that converges, among V − 0.05,
  V − 0.1, V − 0.2, V/2 and V − 0.3 V (not below 0.02 V), in 1, 4 and then 16 steps; below 0 V from the state at 0 V,
  in steps of at most 1 V and then 0.25 V ({doc}`reverse_bias`). The record of a recovered result says
  how (`continued_from_generation` or `continued_from`).
- **Voltage sweeps** (light and dark I–V, {meth}`~picaflor.simulate.Simulation.sweep`): the points are first solved without
  restarts; a failed point is continued from the converged state of the nearest points of the sweep, the contact voltage
  stepped to its own in 1, then 4 steps; a point that is still not recovered then gets the restarts of a single solve.
- **No futile restarts.** A point whose Newton stage took no step from PC3D's state while the clip of Γ ≤ 0 acts is not
  restarted ({func}`picaflor.continuation.recoverable`): the unknowns at the deepest nodes are below what double precision
  resolves there, the equations do not respond to them, and every start meets the same equations
  ({ref}`L36 <limit-l36>`).

The `OuterNewtonWarning` of a failed stage is held back and issued once, only for a result that stays unrecovered (also
with `workers > 1`, whose processes pass no warnings back), so serial and parallel runs behave alike.

(dimension-rule)=
## 2D or 3D

The 3D solver is used if any of the following holds ({meth}`picaflor.device.PC3DDevice.requires_3d`):

- the device uses the 3D layout and any surface table differs between rows;
- the light (spectrum or mono) has a point shape, or a line shape that is not along y (`Side` or `Diagonal`), on
  either side;
- an enabled bulk defect varies along y: a point defect; a line defect not along y, or along y but not spanning the full
  length; a plane defect facing y, or not spanning the full length.

Otherwise the 2D solver runs with two identical lines of nodes in y.

(resolution-rule)=
## Resolution

With `resolution="Auto"` the number of harmonics per axis is chosen as follows ({meth}`picaflor.device.PC3DDevice.harmonics`):

**x and y.** Start from the minority-carrier diffusion length √(Dτ), with Dn·τn for p-type and Dp·τp for n-type. Reduce it to the smallest of these lengths:

- every column width (row length for y) of both surfaces, with the edge columns counted double because they are halves of features;
- the diameter of a point illumination spot on either side, if the front is lit;
- the width of a line of light on either side, if the rear is lit (PC3D tests the line width under this condition), ignoring lines that run along the axis (`Side` lines for x, `Face` lines for y).

With h = round(dimension / smallest length), the number of harmonics is:

| condition | harmonics |
|---|---|
| default | 10 |
| x axis of a 2D problem, or h > 10, or a point defect, or a line defect not along this axis | 20 |
| h > 25 | 40 |

**z.** 20 harmonics, or 40 if floor(H/min(W/$M_x$, L/$M_y$)) > 25, i.e. if the depth would otherwise be much more coarsely
resolved than the lateral directions. $M_y$ here is the Auto value for y (10, 20 or 40) even in 2D, so a very short L
can raise the z resolution of a 2D problem.

**A bulk lifetime table** (`Numerics.table_resolution`, the default; not with `Numerics.legacy()`). The table's diffusion
length is $L_t = \sqrt{D\,\tau_t}$, with D the minority-carrier diffusivity and $\tau_t$ the lifetime that sets the
reference of the bulk solution ({func}`picaflor.srh.table_reference_lifetime`;
{meth}`picaflor.device.PC3DDevice.table_diffusion_length`). Along x and y the rule above uses the shorter of the device's
diffusion length and $L_t$; along z, 40 harmonics when the depth step at 20, H/20, is longer than $L_t/2$. Auto never goes
above 40, PC3D's largest value. When the depth step at the resolution used (Auto or fixed) is still longer than $L_t/2$,
`Simulation` issues a {class}`~picaflor.robust.ResolutionWarning` that names $L_t$, the step, the resolution used and the
smallest resolution 20·2^k whose step is at most $L_t/2$ ({func}`picaflor.robust.recommended_resolution`;
{ref}`L28 <limit-l28>`). A fixed resolution is never changed.

A fixed `resolution` uses the same number on all axes. In 2D, y always has 1 harmonic.

## Terminal quantities

After the final refinement (and the Newton stage): J = q($G_\mathrm{tot}$ − $R_\mathrm{tot}$), the contact-averaged voltages, and, if converged, the free-energy loss
analysis ({doc}`fela`). The macros then apply the series resistance and post-process the I–V table
({doc}`../user_guide/iv_curves`).

## Exceptional cases

- PC3D refuses a solve in Voc mode without light, or at V = 0 without light, and reports a convergence failure if an
  arithmetic error occurs while q·$R_\mathrm{tot}$ > 10⁶ A/cm². picaflor has no such guards: it runs these cases, and a solve
  that produces invalid numbers ends after 30 iterations with `converged=False`.
- PC3D's guard on non-positive lifetimes: an entry ≤ 0 becomes 1 in its unit. (PC3D v1.7 sets a non-positive *hole*
  lifetime to 0; picaflor applies the electron rule to both, which avoids a division by zero.)

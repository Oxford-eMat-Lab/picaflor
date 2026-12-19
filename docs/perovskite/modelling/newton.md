# Newton system and states at rest

## The coupled system

With the transport layers' majority carriers solved (`majority=None` with both mobilities given, or `"solved"`), every
state is one Newton iteration on all unknowns together: ψ on every node; ln a, ln n, ln p on the perovskite's nodes;
ln c on the transport layers' free nodes ({doc}`discretisation`). The rows are Poisson's equation on every node, the
balances of electrons and holes on the perovskite's nodes (with the interface recombination and the skins on the two
interface nodes, {doc}`transport_layers`), the vacancy rows, and the continuity of the majority carriers on the layers'
free nodes. A second ionic species adds ln c on the perovskite's nodes (after ψ, ln a, ln n, ln p) and its rows, in
the same three forms as the vacancies'.

The vacancy rows depend on the state sought:

- a step in time: the balance of the vacancies with the time derivative of {doc}`time`;
- frozen ions: a = the given profile;
- at rest: a = N₀ e^{−(ψ − ψ_a)/V_T} (or the ceiling form) with one more unknown, the level ψ_a, and one more row, the
  mean of a over the perovskite equal to N₀ (see below).

The Jacobian is analytic, with the derivatives of the Scharfetter–Gummel fluxes with respect to ψ. Ordered node by node,
it is a band matrix with seven bands on each side of the diagonal (nine with a second ionic species). Before the solve each row is divided by its largest
entry: the entries span about 23 orders of magnitude, and the scaling makes the pivoting of the banded LU decomposition
(LAPACK's `dgbsv`, called directly on a band array kept between iterations) meaningful.

Each update is limited so that no unknown moves by more than 2 V_T in ψ (and in the level ψ_a), 2 in ln a, and 3 in
ln n, ln p and ln c: the whole step is scaled by 1/max(1, s), with s the largest of these ratios. The iteration stops
when a full step is below 10⁻⁹ in these units, after at most 80 iterations. The residual and the Jacobian are assembled
by a function compiled with numba ({doc}`../user_guide/numerics`), term by term as the numpy assembly, which is the
reference and the fall-back. With a second ionic species, a coupled interface or a sheet of fixed charge, the compiled
assembly adds those terms after the kernel and then divides each row by its largest entry; it equals the numpy
assembly to round-off. The second species' logarithm is limited like the vacancies' (2 per iteration).

An interface whose velocities follow the ions ({doc}`equations`) adds a rank-one term U Vᵀ to the Jacobian for each such
interface: U is the derivative of the interface rate's rows with respect to x = c/c̄, Vᵀ the derivative of x with
respect to the species' logarithms over the width of the coupling. The band factorisation of the Jacobian without it
is used with the Sherman–Morrison–Woodbury formula, so the width may reach beyond the band. With frozen ions x does not
change, and the velocities follow the frozen profile. A sheet of fixed charge adds nothing to the Jacobian.

## States at rest

At rest the vacancies are in equilibrium among themselves (zero vacancy flux) and their number is conserved. The level
ψ_a enters every vacancy row, and the number constraint couples all vacancy densities; the system is the band matrix
bordered by one column (∂F/∂ψ_a) and one row (∂g/∂x of g = mean(a)/N₀ − 1). It is solved with two banded solves per
iteration: for the right-hand side and for the bordering column, and the level's update from the bordering row
(block elimination). The level is the counterpart of the vacancy energy that other codes take as an input
({ref}`LP20 <limit-lp20>`). A second ionic species has its own level ψ_c and number row: three right-hand sides are
solved (the residual and the two level columns), and the 2 × 2 system of the two number constraints gives both level
steps. The state at rest of the Gummel iteration below, which starts the coupled one, then takes both levels (the
tridiagonal Poisson matrix bordered by two columns); it starts from the one-species solution with ψ_c set to give the
second species its number on that potential, and if that fails the second species' charge is raised from 0 to its
value in steps (×4 after a success, ÷4 after a failure).

## Flat transport layers

With `majority="flat"` the transport layers' majority carriers are fixed at their contacts' quasi-Fermi levels, so the
layers have ψ as their only unknown. States at rest and frozen are then found by a Gummel iteration between Poisson's
equation through the stack and the carrier column of the perovskite:

1. Poisson's equation with the perovskite's carriers at fixed quasi-Fermi levels about the potential ψ_ref of the last
   pass, n e^{(ψ − ψ_ref)/V_T} and p e^{−(ψ − ψ_ref)/V_T} (the first pass of a curve with the carriers at φ_n = 0,
   φ_p = V). At rest it is Newton's method on (ψ, ψ_a), the tridiagonal Poisson matrix bordered by the level's column and
   the number row, solved with two tridiagonal solves (LAPACK's `dgtsv`), steps limited to 2 V_T, stopped at an update
   below 10⁻¹² V; a bracketing search on ψ_a is the fall-back.
2. The carriers of the perovskite in that potential: Newton's method in ln n, ln p with the analytic Jacobian (block
   tridiagonal), the step limited to 3.
3. Repeat until the current changes by less than 10⁻⁶ of itself (floor 10⁻³ of q times the generation) and ψ by less
   than 10⁻⁹ V, at most 80 passes (`tol`, `tol_psi`, `max_passes`).

States in time with flat layers use the coupled Newton system above without the layers' unknowns.

## Failures

A Newton iteration that does not converge within its limit, a time step that does not converge after six halvings, or a
march that exceeds `max_steps` ends with `PVKSolveError` ({ref}`LP19 <limit-lp19>`). A state at rest whose solve fails
from its start (far below 0 V, or far in forward bias, the solver's own start is too far from the solution) is first
reached in voltage steps from a state at rest that solves (`start`, else the state at 0 V): each step starts from the
state before, at 0.25 V, is halved when a solve fails and grows by half after a success, up to 0.5 V; the error is
raised only if a step below 1 mV fails. The state at rest does not depend on the path: `rest(-2.0)` and `rest(-5.0)` of
the TiO2 set, lit and dark, equal the states reached in steps of 0.25 V within 10⁻⁹ of the short-circuit current.

## Checks

The identities of every state ({meth}`~picaflor.pvk.stack.PVKStack.identities`): Gauss's law over the stack (the charge of
all interior control volumes against the displacement at the two metals), the vacancy number, and the contact potentials
against their boundary values. On the parameter sets of {doc}`../validation` they hold to 2.8 × 10⁻⁹ of the largest
layer charge and 1.8 × 10⁻¹⁴ in the number.

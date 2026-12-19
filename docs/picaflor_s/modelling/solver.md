# The solver

[VBA: Solver.SolveNodes, InitializePhi, InitializePsi, RefineLocal, Update; Calculations.CalculateRecombination]

PC3S solves the discrete equations of {doc}`equations` by **nonlinear relaxation**: each sweep updates every node of
one variable from the old values of its neighbours (Jacobi). picaflor-s vectorises each sweep over the nodes with the VBA's
operation order inside each update; results equal PC3S's to round-off. This page describes that method,
which is `Numerics.legacy()`. By default picaflor-s solves the same discrete equations by **Newton's method** from the same
initial values and flat-band loop, to round-off rather than to a convergence goal ({doc}`../user_guide/numerics`);
it falls back to the relaxation, with a warning, if Newton fails.

## Initial values

1. **Quasi-Fermi potentials** ({doc}`contacts`): φ_p = V/2, φ_n = −V/2 everywhere in Bipolar, Floating and FlatBand;
   ±V_oc/2 in Open; a linear ramp of the surface carrier in Lateral.
2. **Potential**: local charge neutrality. With N = N_A − N_D and e = exp[(φ_p − φ_n + V_p + V_n)/V_t],

   $$\psi = \begin{cases}\phi_p + V_p - V_t\ln\!\left(\dfrac{N}{2n_i} + \sqrt{\left(\dfrac{N}{2n_i}\right)^2 + e}\right) & N > 0\\[2ex]
   \phi_n - V_n + V_t\ln\!\left(\dfrac{-N}{2n_i} + \sqrt{\left(\dfrac{N}{2n_i}\right)^2 + e}\right) & N \le 0.\end{cases}$$

3. The S and Q_f profiles of {doc}`recombination`.

## Limiting and damping

Every update Δ (of ψ, φ_p or φ_n) is limited before it is applied,

$$\Delta \rightarrow \frac{\Delta\,V_t}{|\Delta| + V_t},$$

so no node moves by more than V_t per sweep. φ updates are multiplied by `damping` (default 1), and under reverse bias
by `damping`·V_t/(|V| + V_t). Contact nodes of a carrier are not updated. Each sweep returns the signed update of
largest magnitude (before limiting).

## The iteration

```text
flat-band loops:  repeat (at most max_iterations times)
                     20 sweeps of ψ
                  until the last sweep's signed largest Δψ < convergence
recombination totals
if (G = 0 and V = 0) or FlatBand: done
outer iterations: repeat (at most max_iterations times)
                     Open only: shift φp by +ΔV/2 and φn by −ΔV/2, ΔV = Vt·ln(G/R_tot)
                     10 loops of:  ψ sweep; σ; φp sweep; φn sweep; recombination
                                   (Lateral: ψ sweep; σ and φ sweep of the surface carrier only)
                     totals R_bulk, R_surf (Lateral: the lateral current I)
                     error ε (below)
                  until ε < convergence and the previous ε < 2·convergence
```

| mode | error ε of an outer iteration |
|---|---|
| Bipolar, Floating | \|R_tot − R_tot,prev\| / max(G, \|R_tot,prev\|) |
| Open | \|G − R_tot\| / G |
| Lateral | \|I − I_prev\| / max(I_prev, I) |
| FlatBand | none: only the flat-band loops run |

The first outer iteration compares with the totals after the flat-band loops, and its "previous ε" is 1, so at least
two outer iterations run. `convergence` (default 10⁻⁴) is relative for ε; the flat-band test compares it with Δψ in
volts ({doc}`faithful`).

## Stopping without convergence

- The iteration limit `max_iterations` (default 500) is reached: `converged=False`, PC3S's "Unsolved".
- |q·R_tot| > 1000 A/cm²: the solve is stopped at once and reported unconverged (a diverging solution).

{class}`~picaflor_s.device.SolveResult` reports `converged`, `iterations` (outer), `flat_band_loops`, the totals and
`history`: for each outer iteration (ε, Δψ, Δφ_p, Δφ_n) with the signed largest updates of its last loop.

## Run time

Each sweep costs O(nodes); the number of outer iterations grows with the resolution and with forward bias. For PC3S's
saved example (3 µm pyramids on a 2 µm base) a 0.5 V Bipolar solve uses 15 525 active nodes and 24 outer iterations at
resolution 40 (about 4 s in picaflor-s on one core), and 50 431 nodes and 37 iterations at "Max" (about 17 s). The tutorials show how J01 and ρsh change with resolution, which sets how fine a grid a result needs.

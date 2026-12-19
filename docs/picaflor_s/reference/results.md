# Results

## `SolveResult` (one solve)

| field | meaning | unit |
|---|---|---|
| `mode` | contact mode code (1 Bipolar, 2 Floating, 3 Open, 4 FlatBand, 5 Lateral) | |
| `voltage` | applied voltage as the solver used it (V; Lateral: V, i.e. the mV input × 10⁻³; Open: 0) | V |
| `converged` | the convergence goal was met within `max_iterations` (PC3S's "Unsolved" if False) | |
| `iterations` | outer iterations used | |
| `flat_band_loops` | loops of 20 ψ sweeps before the outer iterations | |
| `total_recombination` | R_tot = R_bulk + R_surf per projected area (0 in Lateral mode) | cm⁻² s⁻¹ |
| `bulk_recombination` | volume part, including the wafer part of the box | cm⁻² s⁻¹ |
| `surface_recombination` | surface (S) part | cm⁻² s⁻¹ |
| `lateral_current` | current through the mid-plane (Lateral mode) | A |
| `total_generation` | photogeneration per projected area | cm⁻² s⁻¹ |
| `history` | per outer iteration: (error, Δψ, Δφ_p, Δφ_n) of its last loop | –, V |
| `note` | `"null"` when PC3S posts null (Open mode without light), else `""` | |
| `residuals` | for `psi`, `phip`, `phin`: `max_update` (the largest update one more relaxation sweep would make) and `relative` (‖F‖₂/‖Σ\|terms\|‖₂ of the discrete equation) of the final state; `None` for an equation not relaxed in the solve | V, – |

q × a rate (q = 1.6021773 × 10⁻¹⁹ C) is a current density in A/cm².

## `macro_recombination()`

| key | meaning | unit |
|---|---|---|
| `J01` | ideality-1 saturation current density | fA/cm² |
| `J02` | ideality-2 saturation current density | nA/cm² |
| `Gsh` | shunt conductance | mS/cm² |
| `iv` | [(0.3, J), (0.5, J), (0.7, J)] | V, A/cm² |
| `solves` | {V: SolveResult} | |
| `converged` | all three solves converged | |

## `macro_sheet_rho()`

| key | meaning | unit |
|---|---|---|
| `sheet_rho` | sheet resistance (None if the current is ≤ 0) | Ω/sq |
| `voltage` | voltage between the left and right faces | mV |
| `current` | lateral current | A |
| `solve`, `converged` | the Lateral SolveResult and its flag | |

## `macro_spectral()`

| key | meaning | unit |
|---|---|---|
| `rows` | per wavelength: `lam` (nm), `reflected`, `absorbed` (coating), `collected` (⟨Gη⟩/⟨G⟩) as fractions, `transmission` (%) | |
| `dark_solve`, `converged` | the Bipolar 0.5 V solve and its flag | |
| `coll_eff` | collection efficiency η_c at every node | |

## `dark_jv(voltages)`

A list with one dict per voltage: `V` (V), `J` (A/cm²), `J0` = J/(e^{V/V_t} − 1) (A/cm²), `converged`, `iterations`.

## Arrays on the `PC3S` object

See {doc}`../user_guide/results`.

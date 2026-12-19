# Result objects

## Single solves: `Result2D` and `Result3D`

Returned by {meth}`picaflor.simulate.Simulation.solve` and {meth}`~picaflor.simulate.Simulation.solve_voc`
({class}`~picaflor.solver2d.Result2D` in 2D, {class}`~picaflor.solver3d.Result3D` in 3D).

| field | unit | shape (2D / 3D) | meaning |
|---|---|---|---|
| `voltage` | V | scalar | contact voltage of the solve |
| `open_circuit` | bool | scalar | Voc mode |
| `converged` | bool | scalar | PC3D's convergence test met, or the Newton stage converged |
| `iterations` | — | scalar | PC3D's outer iterations (before the Newton stage) |
| `errors` | — | list | convergence error per iteration |
| `j_terminal` | A/cm² | scalar | q($G_\mathrm{tot}$ − $R_\mathrm{tot}$); positive for a generating cell |
| `r_tot`, `g_tot` | cm⁻² s⁻¹ | scalar | total recombination and generation per area |
| `r_defect` | cm⁻² s⁻¹ | scalar | bulk-defect part of `r_tot` |
| `voc_contacts` | V | scalar | contact-averaged φp − φn |
| `gamma` | cm⁻³ | (nx, nz) / (nx, ny, nz) | excess carrier density in the volume |
| `surf_gamma` | cm⁻³ | (2, nx) / (2, nx, ny) | Γ on the front (0) and rear (1) surface |
| `surf_psi` | V | (2, nx) / (2, nx, ny) | Ψ on the surfaces |
| `fela` | W/cm² | dict | free-energy loss analysis (None if not converged) |
| `newton` | — | dict | the Newton stage of the default numerics: `converged`, `steps`, `gmres` (Krylov iterations), `residual` (largest scaled residual of PC3D's equations), `refreshes` (times the scaling and preconditioner were rebuilt), and `skipped` with the reason when the stage did not run (no light at 0 V or in Voc mode: equilibrium), with, for a dark contact-mode solve at 0 V, `deviation` (largest excess carrier density over the equilibrium minority density) and `equilibrium` (True at 10⁻⁶ or below: the solve counts as converged); None with `Numerics(outer="pc3d")` or `legacy()` |

## I–V sweeps: `LightIV`

Returned by the four I–V methods ({class}`~picaflor.iv.LightIV`).

| field | unit | meaning |
|---|---|---|
| `kind` | — | `"Light IV"`, `"Dark IV"`, `"Pseudo IV"`, `"SunsVoc"` |
| `table` | V, A/cm², W/cm² | 51 rows of (V, J, P); unfilled rows are 0 |
| `written` | — | rows filled by PC3D (read by the circuit fit); `fit_rows` gives their (V, J) |
| `isc` | A/cm² | Jsc (light and pseudo I–V) |
| `voc` | V | Voc from the table (light and pseudo I–V) |
| `pmax` | W/cm² | maximum power (light and pseudo I–V) |
| `ff` | — | fill factor (fraction) |
| `efficiency` | % | Pmax/$P_\mathrm{in}$ |
| `illumination_power` | W/cm² | $P_\mathrm{in}$ |
| `voc_mode` | V | Voc of the initial open-circuit solve (light I–V) or the starting estimate |
| `solutions` | — | every solve result, in order |

Table layout by type:

| type | row 0 | row 1 | following rows |
|---|---|---|---|
| Light IV | maximum-power point | V = 0 | the sweep, low to high V |
| Dark IV | — | — | rows 2 … n+1: ($V_\mathrm{terminal}$, \|J\|) |
| Pseudo IV | maximum-power point | (0, Jsc) | rows 2 … n+1: (Voc, Jsc(1 − s), P) |
| SunsVoc | — | rows 1 … n: (Voc, Jsc·s) | |

## Circuit model: `CircuitModel`

Returned by {meth}`~picaflor.simulate.Simulation.iv` ({class}`~picaflor.circuit.CircuitModel`): `jl` (A/cm²), `jo1`
(fA/cm²), `jo2` (nA/cm²), `gsh` (mS/cm²), `rs` (Ω·cm²), `temperature` (°C), `rms` (A/cm², light-type fits), `pmax`
(W/cm²) and `voc` (V) of the fitted circuit when $J_L$ > 0.

## Quantum efficiency: `EQEResult`

Returned by {meth}`~picaflor.simulate.Simulation.eqe_accurate` and {meth}`~picaflor.simulate.Simulation.eqe_fast`
({class}`~picaflor.simulate.EQEResult`): `lam` (nm), `eqe` (%), `iqe` (%), `bias_jsc` (A/cm²), `total_current` (A/cm²),
`warning`.

## Loss analysis: the `fela` dictionary

Keys (W/cm²): `generation`; `recombination`, `transport`, `resistance` and their `_front`, `_rear`, `_bulk` parts
(`resistance_series` instead of `resistance_bulk`); `total_front`, `total_rear`, `total_bulk`, `total`; and `fractions`,
a dictionary of the other keys divided by `generation` (by `total` in the dark). See {doc}`../user_guide/fela`.

## Simulation attributes

{class}`~picaflor.simulate.Simulation`: `dev`, `b3d`, `hx`, `hy`, `hz`, `gen` (cm⁻³ s⁻¹, (nx, ny, nz)), `g_tot`
(cm⁻² s⁻¹), `front_illum`, `rear_illum`, `front`, `rear` ({class}`~picaflor.device.SurfaceNodes`), `optics`, `solver`,
`illumination_power`.

## Surface parameters

The results of PC3S's macros and solves are listed in picaflor-s's {doc}`../picaflor_s/reference/results`.

- {class}`~picaflor.coupling.SurfaceParameters`: `jo1`, `jo2`, `gsh`, signed `sheet_rho`, `lambdas`, `transmission`, `label`.

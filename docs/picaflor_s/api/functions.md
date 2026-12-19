# Function reference

Every public class, method and function of picaflor-s, with its purpose. Generated from the docstrings by
`tools/make_picaflor_s_reference.py`; the tests check that it is current. The VBA column names the PC3S v1.0
routine a function reproduces. Methods of {class}`~picaflor_s.PC3S` defined in the mixin modules
(doping, optics, macros) are listed under {mod}`picaflor_s.solver`, where the class is defined.

## `picaflor_s.device`

Inputs and the result of one solve. See {mod}`picaflor_s.device`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `PC3SDevice` |  | A PC3S device: the textured near-surface region of a wafer, as PC3S's Device, Dashboard and Optics sheets describe it. The defaults are the PC3S v1.0 workbook's saved example (`example`); read a workbook with `from_workbook` or a PC3S device file with `from_file`, or set the fields directly. |  |
| property `PC3SDevice.background_type` |  | PTYPE (1) or NTYPE (2) for the wafer. |  |
| `PC3SDevice.check_bgn` | `()` | The band-gap narrowing model; `"Schenk"` with Boltzmann statistics warns. |  |
| `PC3SDevice.check_mobility` | `()` | The mobility model: `"PC1D"` or `"Klaassen"`, else `ValueError`. |  |
| `PC3SDevice.check_statistics` | `()` | The carrier-statistics and ionisation options and their inputs (no defaults: the docs quote typical values). |  |
| `PC3SDevice.example` | `()` | The PC3S v1.0 workbook's saved example ("Nitride passivated n+"), built without the workbook: equal, field by field, to `from_workbook("PC3S v1.0.xlsm")`. |  |
| `PC3SDevice.from_file` | `(path)` | Read a PC3S device file (saved by PC3S's Save button or by `to_file`); {mod}`picaflor_s.devicefile`. |  |
| `PC3SDevice.from_workbook` | `(path)` | A device from the saved sheet state of a PC3S workbook (.xlsm), read without Excel. |  |
| property `PC3SDevice.ni` |  | Intrinsic density at `temperature_c`, cm⁻³: `si_intrinsic`, or the fit of `ni_model` pinned to `ni25` at 25 °C ({func}`picaflor_s.temperature.ni_pinned`). |  |
| property `PC3SDevice.surface_type` |  | PTYPE or NTYPE: the net doping type at the surface (wafer doping plus the diffusion peak). |  |
| property `PC3SDevice.tau_n` |  | Electron lifetime in s (an entry ≤ 0 becomes 1 s, as PC3S does). |  |
| property `PC3SDevice.tau_p` |  | Hole lifetime in s (an entry ≤ 0 becomes 0, as PC3S does). |  |
| property `PC3SDevice.texture` |  | (texture code, facet angle in rad, texture depth in cm), with zero angle or depth treated as planar. |  |
| `PC3SDevice.to_file` | `(path, results=None)` | Write a PC3S device file that PC3S v1.0 can load; {mod}`picaflor_s.devicefile`. |  |
| property `PC3SDevice.vt` |  | Thermal voltage kT/q at `temperature_c`, V. |  |
| `PC3SDevice.with_temperature` | `(temperature_c, dos=None, auger=None, srh_law=None, srh_coeff=0.0, optics=None)` | Copy of the device at another temperature. The intrinsic density, the mobility and Schenk's narrowing follow `temperature_c` by themselves; each argument converts inputs that hold at one temperature only: `dos` ("green1990" or "t32") scales `nc`, `nv`; `auger="altermatt1997"` scales `auger_p` with C_p(T) (`auger_n` has no temperature law there); `srh_law` ("power", "exp", "multiphonon") with `srh_coeff` scales the SRH lifetimes; `optics="green2022"` scales the absorption column of the spectrum ({mod}`picaflor_s.temperature`). With no argument only the temperature changes. |  |
| class `SolveResult` |  | The result of one PC3S solve (Solver.SolveNodes): totals per projected area and convergence. `converged` is False when the iteration limit was reached (PC3S shows "Unsolved"); `history` holds the convergence record of every outer iteration. |  |

## `picaflor_s.solver`

The simulation: grid, texture, solver, contact modes. See {mod}`picaflor_s.solver`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `PC3S` |  | A PC3S simulation of `dev`: builds the grid, texture and doping on creation (as PC3S's Reset), then runs solves and macros. Holds the grid, the doping and the solution as arrays [i, j, k]. |  |
| `PC3S.arc` | `(pol, angle, lam)` | Reflected and transmitted power fractions (R, T) of the coating stack between the encapsulant and silicon, for polarisation `pol` (1 TE, 2 TM), incidence `angle` (rad) and wavelength `lam` (nm); T is the fraction entering the silicon. | WaveOptics.ARC |
| `PC3S.band_narrowing` | `()` | (V_p, V_n): the band-gap narrowing of each band (V) at every node of the box in the current state; with `bgn = "PC3S"` the static arrays, with `"Schenk"` the state's Schenk narrowing (self-consistent with the carrier densities) plus the defect half. ΔE_g = V_p + V_n. Needs a solve first. |  |
| `PC3S.coordinates` | `()` | Node positions (x, y, z) in µm: three 1D arrays of length nx, ny, nz; z = 0 is the top of the box (the texture peaks), z = H its bottom. |  |
| `PC3S.dark_jv` | `(voltages=(0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7))` | Dark recombination current at each voltage, solved as the Recombination macro solves its three points (Floating or FlatBand if selected, otherwise Bipolar; Dark; generation zero) -> list of dicts with `V` (V), `J` (q·R_tot, A/cm² per projected area), `J0` (J/(exp(V/Vt) − 1), A/cm²), `converged` and `iterations`. A reporting helper: each point is the same independent solve as in `macro_recombination`, so at 0.3, 0.5 and 0.7 V the currents equal the macro's (bit for bit with `Numerics.legacy()`; with the default Newton solver to its stop rule, as earlier solves on the object precondition later ones). |  |
| `PC3S.densities` | `()` | Hole and electron densities (p, n), cm⁻³, of the current state: the Boltzmann expressions of the solver without the surface-node Debye adjustment; zero in the void above the texture. Needs a solve first. |  |
| `PC3S.fca_mean_densities` | `()` | (n̄, p̄), cm⁻³: the mean electron and hole densities of the region with which the free-carrier absorption of the photogeneration is computed (from the doping after a reset, from the solved densities after `solve` with `fca_model` set). |  |
| `PC3S.free_carriers` | `()` | The free carriers of the solved region for the free-carrier absorption of a wafer model: dict(sheet = (N_e, N_h): electrons and holes above the background of the wafer, per projected area, cm⁻² (not below 0); profile: for a planar region, rows (z in µm from the surface, n, p in cm⁻³ above the background), else None; mean = (n̄, p̄) of all carriers of the region, cm⁻³). `sheet` and `profile` have the form that `picaflor.Physics.fca_front` and `fca_rear` take. Needs a solve first (a dark solve gives the densities without injection). |  |
| `PC3S.lateral_current` | `(i)` | Current (A) of the surface layer's majority carrier through the x plane `i` (0-based), with trapezoid and cut-cell weights; Lateral mode reports it for the mid-plane. | Functions.LateralCurrent |
| `PC3S.macro_recombination` | `()` | The Recombination macro: dark solves at 0.3, 0.7 and 0.5 V (Floating or FlatBand if selected, otherwise Bipolar) and a two-diode fit. Returns dict(J01 in fA/cm², J02 in nA/cm², Gsh in mS/cm², iv=[(V, J in A/cm²)], solves, converged: False if any of the three solves reached the iteration limit). | Macros.MacroRecombination |
| `PC3S.macro_sheet_rho` | `()` | The Sheet Rho macro: a dark Lateral solve at `voltage` mV (0.5 if 0) on the grid of the last reset (PC3S does not reset here). Returns dict(sheet_rho in Ω/sq or None, voltage, current in A, solve, converged); raises ValueError for a surface of the wafer's type. | Macros.MacroSheetRho |
| `PC3S.macro_spectral` | `()` | The Spectral macro: collection efficiency from a dark Bipolar solve at 0.5 V, then the optics of a 1 mW/cm² probe at each of `spectral_lambdas`, on the grid of the last reset. Returns dict(rows of lam, reflected, absorbed, collected, transmission in %; dark_solve; coll_eff; converged). | Macros.MacroSpectral / MacroFastSpectral |
| `PC3S.mobilities` | `()` | (μ_n, μ_p), cm²/(V s), at every node of the box in the current state: Klaassen's model with `mobility = "Klaassen"`, PC1D's otherwise (V_t⁻¹ times the diffusivities `Dn`, `Dp`). Needs a solve first; nodes outside the silicon hold zero. |  |
| `PC3S.photogeneration` | `(lam, power)` | Optics of one wavelength `lam` (nm) at `power` (W/cm²): (reflected fraction, coating-absorbed fraction, generation array in cm⁻³ s⁻¹), with the second bounce for facet angles above 30°. | Photogeneration.CalculatePhotogeneration |
| `PC3S.reset` | `()` | Rebuild the grid, texture, doping and transforms from `self.dev` (PC3S's ResetAll / InitializeAll). |  |
| `PC3S.residuals` | `(psi_only=False)` | Residuals of the present state (no state is changed): for ψ, φp and φn, the largest absolute update one more relaxation sweep would make (V; φ at non-contact nodes, as RefineLocal) with σp, σn recomputed from the state, and the relative residual ‖F‖₂/‖Σ\|terms\|‖₂ of the discrete equation. An equation that the solve does not relax (φ in a flat-band solve; the other carrier in Lateral mode) is None. |  |
| `PC3S.solve` | `()` | The Solve button for the device's contact mode, voltage and light setting: the generation if Light (never in Lateral mode), then `solve_nodes`; returns a `SolveResult`. In Open mode without generation PC3S posts "null" and does not solve; the result is then `converged=False, note="null"`. | Solver.Solve |
| `PC3S.solve_generation` | `()` | Set the generation for the device's illumination settings (spectrum and/or monochromatic beam); returns the total generation per projected area, cm⁻² s⁻¹. | Photogeneration.SolveGeneration |
| `PC3S.solve_nodes` | `(mode=None, voltage=None)` | Solve for ψ, φp, φn with the current generation, in contact mode `mode` (1–5) at `voltage` (V; mV in Lateral mode; the device's values if None); returns a `SolveResult`. With `Numerics(reuse_solves=True)` a solve whose inputs equal an earlier one's on this object returns that solve's state and result. | Solver.SolveNodes |
| `PC3S.surface_average` | `(s)` | Trapezoid-weighted average of an (nx, ny) array. |  |
| `PC3S.volume_average` | `(v)` | Trapezoid-weighted average of a volume array over the solution box (inactive nodes count as 0). |  |

## `picaflor_s.macros`

The Recombination, Sheet Rho and Spectral macros; dark J–V; two-diode fit. See {mod}`picaflor_s.macros`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `MacrosMixin` |  | Macro part of {class}`picaflor_s.PC3S` (its methods are listed under PC3S). |  |
| `two_diode_fit` | `(data, inc_gsh, inc_jo2, inc_jo1, vt)` | Weighted (1/J²) least-squares fit of J = Jo1(e^{V/Vt} − 1) + Jo2(e^{V/2Vt} − 1) + Gsh·V to `data` = [(V, J)], with each term included or not; returns (all three ≥ 0, Jo1, Jo2, Gsh) in A/cm² and S/cm². | Functions.TwoDiodeFit |

## `picaflor_s.optics`

Coating optics and photogeneration. See {mod}`picaflor_s.optics`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `OpticsMixin` |  | Optics part of {class}`picaflor_s.PC3S` (its methods are listed under PC3S). |  |

## `picaflor_s.doping`

Diffusion into the texture, band-gap narrowing, defects. See {mod}`picaflor_s.doping`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `DopingMixin` |  | Doping part of {class}`picaflor_s.PC3S`: diffusion, band-gap narrowing, diffusivities and defect masks, run by {meth}`picaflor_s.PC3S.reset`. |  |

## `picaflor_s.statistics`

The Fermi–Dirac integral and the ionised dopant fractions (opt-in). See {mod}`picaflor_s.statistics`.

| name | call | purpose | VBA |
|---|---|---|---|
| `fd_half_quad` | `(eta)` | F_1/2(η) by adaptive quadrature (scipy), for the interpolants and tests. |  |
| `fd_half` | `(eta)` | F_1/2(η) for a real or complex array (complex: the complex-step derivative's imaginary part). |  |
| `ionized_donors` | `(nd, eta_n, ed_over_kt, gd)` | N_D⁺ = N_D/(1 + g_D·exp(η_n + E_d/kT)) (Sze and Ng 2007, ch. 1). |  |
| `ionized_acceptors` | `(na, eta_p, ea_over_kt, ga)` | N_A⁻ = N_A/(1 + g_A·exp(η_p + E_a/kT)). |  |

## `picaflor_s.schenk`

Schenk's 1998 band-gap narrowing (opt-in, for Fermi–Dirac statistics). See {mod}`picaflor_s.schenk`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `SchenkBoltzmannWarning` |  | `bgn = "Schenk"` with Boltzmann statistics (it is meant for Fermi–Dirac statistics); limitation LS10 of the picaflor-s Limits page (`limit`). |  |
| `xc_part` | `(n, p, vt, band)` | Δ^xc_a of Eq. (33) as a narrowing in volts (≥ 0); `band` is `"e"` or `"h"`; n, p cm⁻³; vt = k_B T/q in V. |  |
| `ionic_part` | `(nd, na, vt, band)` | Δ^i_a of Eq. (37) with the device reading of Eq. (39) as a narrowing in volts (≥ 0); nd, na: N_D⁺, N_A⁻ in cm⁻³. |  |
| `narrowing_parts` | `(n, p, nd, na, vt)` | (Δ^xc_e, Δ^xc_h, Δ^i_e, Δ^i_h) as narrowings in volts: carrier densities n, p and dopant densities nd, na (cm⁻³). |  |
| `narrowing` | `(n, p, nd, na, vt)` | The band-gap narrowing ΔE_g = −(Δ_e + Δ_h) in volts (≥ 0), the sum of the four parts of `narrowing_parts`. |  |
| `neutral_narrowing` | `(dop, vt)` | ΔE_g of neutral, uncompensated silicon with `abs(dop)` = N_D or N_A cm⁻³ (n = N_D or p = N_A, no minority carriers): the common case of the paper's figures. `dop` > 0 n-type (donors), < 0 p-type. |  |

## `picaflor_s.klaassen`

Klaassen's 1992 unified mobility (opt-in). See {mod}`picaflor_s.klaassen`.

| name | call | purpose | VBA |
|---|---|---|---|
| `mobility` | `(na, nd, n, p, t)` | (μ_e, μ_h) in cm²/(V s) from the ionised acceptor and donor densities and the electron and hole densities (cm⁻³, arrays of one shape or scalars) at the temperature t (K). |  |

## `picaflor_s.fields`

Node fields for plots: currents, electric field, Gamma correction. See {mod}`picaflor_s.fields`.

| name | call | purpose | VBA |
|---|---|---|---|
| `current_density` | `(s, gamma, carrier, axis, i, j, k, grad_gamma=None)` | Current density (A/cm²) of `carrier` at node (i, j, k) along `axis` (or its magnitude), Gamma-corrected when `gamma` is True with `grad_gamma` = (3, nx, ny, nz) from `calculate_gamma`. | Functions.CurrentDensity |
| `electric_field` | `(s, axis, i, j, k)` | Electric field −∇ψ (V/cm) at node (i, j, k) along `axis` (or its magnitude). | Functions.ElectricField |
| `qgamma` | `(s, carrier, i, j, k)` | Residual (A/cm³) of the discrete continuity equation of `carrier` at node (i, j, k): the error between the local G − R and the divergence of the approximate current; zero on the top and bottom planes, in the void and at contacts. | Functions.Qgamma |
| `top_current` | `(s, carrier)` | Mean z current density (A/cm²) of `carrier` through the top plane k = 0, without Gamma correction. | Functions.TopCurrent |
| `bottom_current` | `(s, carrier)` | Mean z current density (A/cm²) of `carrier` through the bottom plane, without Gamma correction. | Functions.BottomCurrent |
| `calculate_gamma` | `(s, carrier, result)` | The Gamma correction of `carrier`'s current: (Γ (nx, ny, nz), ∇Γ (3, nx, ny, nz)) for the state of the solve whose `SolveResult` is `result` (its totals are used); zeros in Lateral mode, as PC3S returns. | Calculations.CalculateGamma |

## `picaflor_s.materials`

Silicon material functions and VBA numeric helpers. See {mod}`picaflor_s.materials`.

| name | call | purpose | VBA |
|---|---|---|---|
| `exp_power` | `(x)` | exp(x) clipped as PC3S does: 1e-100 below −300, 1e100 above 300 (arrays allowed). | Functions.ExpPower |
| `excel_round` | `(x, digits=0)` | WorksheetFunction.Round: half away from zero. |  |
| `vba_round` | `(x, digits=0)` | VBA Round: banker's rounding. |  |
| `si_electron_diffusivity` | `(na, nd, vt)` | Electron diffusivity Vt·μn, cm²/s, of the PC1D silicon mobility model at acceptor and donor densities NA, ND (cm⁻³, arrays allowed); majority parameters where ND > NA. | Functions.SiElectronDiffusivity |
| `si_hole_diffusivity` | `(na, nd, vt)` | Hole diffusivity Vt·μp, cm²/s, of the PC1D silicon mobility model; majority parameters where NA > ND. | Functions.SiHoleDiffusivity |
| `si_intrinsic` | `(t_kelvin, ni25)` | ni(T), cm⁻³: parabola in ln(ni) against 1/T through (200 K, 4.7e4), (298.15 K, ni25) and (400 K, 5.6e12). | Functions.SiIntrinsicConcentration |

## `picaflor_s.defaults`

PC3S's default spectrum and named coating parameter sets. See {mod}`picaflor_s.defaults`.

| name | call | purpose | VBA |
|---|---|---|---|
| `default_spectrum` | `() -> np.ndarray` | PC3S's default spectrum table, a new (59, 4) array: λ (nm), W/m² per bin, α of Si (cm⁻¹), n of Si. |  |
| `sellmeier_index` | `(name: str, lam_nm)` | Refractive index of a `SELLMEIER` material at λ (nm). |  |
| `coating_table` | `(layers) -> np.ndarray` | PC3S's coating table (6 × 3) from up to three `(name or 5-tuple, thickness_nm)` pairs, the first next to the silicon. Unused columns are zero, as blank cells are in PC3S. |  |

## `picaflor_s.devicefile`

PC3S device files. See {mod}`picaflor_s.devicefile`.

| name | call | purpose | VBA |
|---|---|---|---|
| `device_lines` | `(dev, results: dict \| None = None) -> list` | The lines of a PC3S device file for `dev` (a {class}`picaflor_s.PC3SDevice`); `results` may carry the macro outputs to fill the output cells (keys J01, J02, Gsh, sheet_rho, sheet_rho_voltage, sheet_rho_current, iv, spectral_rows). |  |
| `write_device` | `(dev, path_or_file, results: dict \| None = None) -> None` | Write `dev` as a PC3S device file (CRLF line ends, as PC3S on Windows writes them). |  |
| `parse_lines` | `(lines) -> dict` | {(group, name): raw value string} of a PC3S file; checks the Program line as ReadProgramLine does. |  |
| `read_device` | `(path_or_file, cls=None)` | A {class}`picaflor_s.PC3SDevice` from a PC3S device file (written by PC3S or by picaflor-s). Inputs PC3S does not save keep their PC3SDevice defaults unless the file has a picaflor-s group. |  |
| `read_results` | `(path_or_file) -> dict` | The output cells of a PC3S file (as PC3S saved them), as floats or None when blank. |  |
| `same_device` | `(a, b) -> list` | Names of the PC3SDevice fields that differ between `a` and `b` (arrays compared exactly). |  |
| `save_3d` | `(s, path_or_file) -> None` | Node CSV of a solved state, as PC3S's "Save 3D" button writes it: header `x(µm), y(µm), z(µm), PhiP(V), PhiN(V), Psi(V)`, then one line per node with x fastest, then y, then z (VBA `Str` formatting is replaced by `repr`). | FileHandling.Save3Dcontent |

## `picaflor_s.xlsm`

Reading PC3S workbooks without Excel. See {mod}`picaflor_s.xlsm`.

| name | call | purpose | VBA |
|---|---|---|---|
| `load` | `(path)` | Read every sheet of an .xlsx/.xlsm workbook: {sheet name: {cell reference: value}} (saved values, no formulas). |  |
| `col2n` | `(c)` | Column letters to a 1-based column number ("A" -> 1, "AA" -> 27). |  |
| `n2col` | `(n)` | 1-based column number to column letters. |  |
| `get` | `(sheets, ref)` | Value of "Sheet!A1", or a list of rows for a range "Sheet!A1:C5" (missing cells are None). |  |

## `picaflor_s.data`

Table interpolation. See {mod}`picaflor_s.data`.

| name | call | purpose | VBA |
|---|---|---|---|
| `interpolate_columns` | `(x: float, xs: Sequence[float], ys: Sequence[float], log: bool = False, zero: bool = False) -> float` | Parabolic interpolation of ys(xs) at x, exactly as Functions.InterpolateColumns. |  |
| `default_alpha` | `(lambda_nm: float) -> float` | Si absorption coefficient (cm^-1) from the default table, log-parabolic as PC3D does for Mono. |  |

## `picaflor_s.coupling`

Surface parameters and J0(V) tables in the form a picaflor device takes. See {mod}`picaflor_s.coupling`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `SurfaceParameters` |  | The PC3D surface parameters of one surface region (per unit projected area): the fields of `picaflor.coupling.SurfaceParameters`, so picaflor's `apply_surface` and `apply_spectral` take it as it is. |  |
| `surface_parameters` | `(dev: PC3SDevice, label: str = "", numerics=None) -> SurfaceParameters` | Run the three PC3S macros in the order of the dashboard buttons (Recombination, Sheet Rho, Spectral) and return picaflor's surface parameters of that region: J01, J02, Gsh, sheet resistance signed for PC3D (n-type layer negative) and the spectral transmission. `numerics`: {class}`picaflor_s.numerics.Numerics` (default `Numerics()`; `Numerics.legacy()` for PC3S's own). |  |
| `j0_table` | `(dev: PC3SDevice, voltages=(0.3, 0.7, 0.5), j0_ref=None, numerics=None)` | Injection-dependent J0 from PC3S: the Recombination macro's dark solve (its contact mode) at each voltage. |  |

## `picaflor_s.numerics`

Numerical options of the solver; the default is Newton's method, Numerics.legacy() PC3S's relaxation. See {mod}`picaflor_s.numerics`.

| name | call | purpose | VBA |
|---|---|---|---|
| class `NewtonFallbackWarning` |  | A Newton solve (`solver="newton"`) did not converge or failed; the solve was repeated by PC3S's relaxation. Limitation LS14 of the picaflor-s Limits page (`limit`). |  |
| class `Numerics` |  | Numerical options for {class}`picaflor_s.PC3S`. |  |
| `Numerics.accelerated` | `()` | The defaults (kept as an alias): the reuse of identical solves (bit-identical) and the Newton solve (PC3S's equations to round-off; results differ from `legacy` by the relaxation's own iteration error). The residual stop only concerns the relaxation and so has no effect here. |  |
| `Numerics.as_dict` | `()` | The options as a plain dict (for records and `tools/benchmark.py`). |  |
| `Numerics.check` | `()` | Raise ValueError for an unknown value; returns self. |  |
| property `Numerics.is_default` |  | True when every option has its default. |  |
| `Numerics.legacy` | `()` | PC3S v1.0's own numerics (the numerics before the Newton solver became the default): its relaxation, every solve done afresh. With it picaflor-s reproduces PC3S in Excel and its golden files bit for bit; `Numerics(solver="relaxation")` (with the bit-identical reuse of solves) gives the same results. |  |

## `picaflor_s.newton`

PC3S's equations solved by Newton's method (Numerics(solver="newton")). See {mod}`picaflor_s.newton`.

| name | call | purpose | VBA |
|---|---|---|---|
| `solve_nodes_newton` | `(s, mode=None, voltage=None)` | PC3S's SolveNodes with the fixed point found by Newton's method. |  |

## `picaflor_s.limits`

The register of picaflor-s's limitations (LS1, LS2, …) as data. See {mod}`picaflor_s.limits`.

| name | call | purpose | VBA |
|---|---|---|---|
| `limit_anchor` | `(identifier)` | The anchor of the register entry on `LIMITS_PAGE`, e.g. `"limit-ls14"`. KeyError for an unknown identifier. |  |
| `limit_reference` | `(identifier)` | The sentence that ends a message of a limitation: "See limitation LS14 on the picaflor-s Limits page of the picaflor manual." KeyError for an unknown identifier. |  |
| `with_reference` | `(message, identifier)` | `message` ending with `limit_reference` (added once). |  |

## `picaflor_s.temperature`

Temperature-dependent models (opt-in): intrinsic density, Auger laws, dopant ionisation, free-carrier absorption. See {mod}`picaflor_s.temperature`.

| name | call | purpose | VBA |
|---|---|---|---|
| `auger_coefficients` | `(model, n, p, t)` | (C_n g_eeh, C_p g_ehh), cm⁶/s, of the Auger law `model` at the carrier densities n, p (cm⁻³) and temperature T (K), for the rate (C_n g_eeh n + C_p g_ehh p)(pn − n_i,eff²). Analytic in n and p (the solver differentiates it by complex steps). |  |
| `altermatt2006_terms` | `(n_dop, dopant, t)` | (b, E_dop/kT, 1/g) of the dopant-band model of Altermatt, Schenk, Heiser 2006 at the dopant density (cm⁻³). |  |
| `ionised_fraction_altermatt` | `(n_dop, eta, t, dopant)` | Ionised fraction 1 − b (1 − 1/(1 + exp(η + E_dop/kT)/g)): η the reduced Fermi energy of the majority band ((E_F − E_c)/kT for donors, (E_v − E_F)/kT for acceptors). |  |
| `eg_green1990` | `(t)` | E_g(T), eV (Green 1990, Table IV; 0 to 415 K). |  |
| `ni_fit` | `(t, model)` | n_i(T), cm⁻³, of the published fit named. |  |
| `ni_pinned` | `(t, model, ni25)` | n_i(T) of a fit, pinned to `ni25` at 25 °C by a rigid offset of the band gap: fit(T) [ni25/fit(298.15 K)]^(298.15/T). |  |
| `dos` | `(t, model)` | (N_c, N_v), cm⁻³: "green1990" (Green 1990, Eq. 14, 15) or "t32" (the values of Green at 300 K with T^1.5). |  |
| `cp_altermatt1997` | `(t)` | Auger coefficient C_p(T), cm⁶/s (Altermatt et al. 1997, Eq. 6). |  |
| `srh_tau_factor` | `(t, law, coeff)` | τ(T)/τ(300 K): "power" (T/300)^coeff; "exp" exp(coeff (T/300 − 1)); "multiphonon" (T/300)^−0.5 exp[(coeff/k)(1/T − 1/300)], coeff the capture barrier in eV. |  |
| `alpha_factor_green2022` | `(wavelength_nm, t)` | Factor on the absorption coefficient of silicon at 25 °C for the temperature T: exp[c (T − 298.15)] up to 1030 nm, (T/298.15)^(298.15 c) beyond; c(λ) of Green 2022, interpolated linearly, held at its end values outside 250 to 1450 nm. |  |
| `fca_cross_sections` | `(wavelength_nm, t, model, t_law=linear)` | (σ_n, σ_p), cm²: free-carrier absorption per electron and per hole at the wavelength (nm) and temperature (K). "baker_finch2014": 1.68e-6 λ^2.88 and 1.82e-9 λ^2.18 (λ in cm; heavily doped silicon at 300 K), times T/300 with `t_law = "linear"` (an assumption: the law measured by Svantesson and Nilsson 1979 applied to it) or as it is with `"none"`. "sturm_reaves1992": (1.01e-20, 0.51e-20) T λ² (λ in µm). |  |

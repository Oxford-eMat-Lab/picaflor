# Validation

picaflor was ported routine by routine from the VBA code of the PC3D v1.7 and PC3S v1.0 workbooks, following a written
algorithm specification, and checked at each stage against reference runs of the original programs in Excel.
No tolerance was relaxed during the port.

## Comparisons

| stage | content | references |
|---|---|---|
| constants and tables | physical constants, the default spectrum and absorption tables, unit conversions, the mobility model, the ni(T) fit | re-parsed from the VBA source; workbook cells |
| 1D | the Fourier solver of a laterally uniform cell, closed-form checks of the depth solution | closed forms and PC3D runs |
| optics and I–V | planar optics, light I–V, accurate EQE | PC3D runs on the PERC example and variants |
| 2D | the 2D solver with conductive boundaries | PC3D runs (PERC 2D, high injection, n-type) |
| 3D | the 3D solver, rear point contacts | PC3D runs |
| Lambertian optics | haze, diffuse reflection, non-uniform and buried illumination | PC3D runs |
| PC3S | texture, diffusion, five contact modes, ray optics with coatings, the three macros | PC3S runs |
| coupling | PC3S results written into PC3D devices | consistency |
| rest of PC3D | dark and pseudo I–V, Suns-Voc, circuit fit, fast EQE, FELA, defects, temperature and doping models, optical filter, file writing | PC3D runs |

## Agreement

With `Numerics.legacy()` (PC3D's and PC3S's own numerics), I–V curves, EQE, carrier densities, circuit-model
parameters, loss components and PC3S outputs agree with the originals to numerical round-off, typically 10⁻⁹ to
10⁻¹⁴ relative. Because picaflor follows PC3D's call order, the solver also takes the same iteration path: the iteration
counts are identical. The default numerics of version 2.0 are validated separately (below).

Two documented exceptions in the loss analysis: at short circuit both programs report a meaningless bulk transport term
of order 10⁵ W/cm² ({doc}`modelling/fela`), and there picaflor agrees with PC3D to about 2 × 10⁻⁴ relative rather than
round-off; elsewhere the loss components agree to about 3 × 10⁻¹².

## The v1.0 extensions

The extensions of picaflor 1.0 cannot be compared with PC3D, which does not have them. Each was developed against
criteria written before the code. The references were the published models, independent solvers written
for the purpose, closed forms, and Quokka3 3.1.2. Every test suite was also checked by planting errors in the code:
each planted error had to fail its intended test and no other.

| extension | reference | agreement |
|---|---|---|
| regression lock | the 3 213 reference values of picaflor 0.2, with every switch off | bit for bit, after every change (including the fast solvers and the merge) |
| silicon models | each model's paper | 2.2 × 10⁻¹⁶ |
| silicon models in the solver | independent 1D drift-diffusion solver with the same models (p- and n-type) | Jsc and Voc within 2 × 10⁻⁸ (mesh-extrapolated) |
| silicon models, reduced | picaflor 0.2, with every new code path reduced to PC3D's model | 4–5 × 10⁻¹² (PERC 2D and P3D) |
| matched physics vs Quokka3 | Quokka3 3.1.2 free core, PERC 2D, TOPCon 2D, 2D cut of P3D, three sweeps | Voc within 0.2 mV, FF 0.017 % abs, η 0.008 % abs, Jsc 0.012 %; sweeps track to ≈ 1 % of each change |
| skins: constant tables | PC3D's law | bit-identical |
| skins: J0(Δn), J0(V), surface SRH | independent 1D solver with the same laws | 5 × 10⁻¹² |
| skins: J0(V) from PC3S | PC3S's Recombination macro | bit-identical currents; skin law 10⁻¹² |
| skins vs Quokka3 | PERC with a J0(V) rear table, and a sweep of its strength | Voc +0.02 mV, FF −0.003 % abs; sweep tracks to 1 % (Voc, FF) |
| layouts | every 0.2 reference case rewritten as layouts | bit-identical |
| layouts: 36-region 3D IBC | picaflor mesh convergence | 40 → 80 harmonics: Voc 0.013 mV, FF 0.006 % abs |
| layouts vs Quokka3 | IBC symmetry element in Quokka3's 'IBC' syntax, three meshes | Voc −0.06 mV, Jsc 0.001 %, FF 0.02 % abs, η 0.004 % abs |
| MIS contacts: ohmic limit | constant ρc (φ_B = −0.3 eV) | 8 × 10⁻¹² (2D), 3 × 10⁻¹² (3D), 6 × 10⁻¹³ (1D) |
| vertical resistance | ρc raised by ρv | 1.6 × 10⁻¹⁴ (1D) |
| MIS element | closed form | 2.5 × 10⁻¹⁶ |
| MIS rear contact (TOPCon-like) | independent 1D solver with the same element | ≤ 6 × 10⁻⁸; S-shape V(Jsc/2) within 0.02 mV |
| luminescence | Rau reciprocity with an EQE counting the same photons, at 0.3 V | 2.5 × 10⁻⁴ (PERC 2D, 1D, 3D) |
| luminescence images | picaflor mesh convergence (3D, 20 → 40 harmonics) | 0.6 % pixel-wise, 0.07 % total |
| fast solvers | the standard solvers | bit-identical |
| full-cell network | identical patches; closed-form finger loss; independent continuum solver (2 × 2 cm cell, gradient, edges) | 4 × 10⁻¹⁶; midpoint-rule error 1.2 × 10⁻⁵; Voc, Jsc, FF to round-off |

Quokka3 comparisons used the free core, which runs only simplified 2D syntaxes and its own default models; cases it
cannot run (3D, MIS contacts, luminescence, full cells) were validated against the independent solvers above. Two
findings about PC3D came out of this work and are documented where they matter:
- an O(h²) truncation of contact modes in depth, the reason the 1D comparisons use the mesh-extrapolated limit;
- a cut-off in PC3D's optics at 880–905 nm ({doc}`modelling/luminescence`).

The validation also found two defects in picaflor's own extensions, both fixed and covered by regression tests:
- a singular Jacobian in 1D Voc solves with a saturating MIS contact;
- the loss analysis counting MIS and vertical-resistance contact losses with PC3D's ohmic formula.

## The 2.0 numerics

The default numerics of version 2.0 solve the same equations by different methods, so they were validated against
the equations themselves rather than against the original programs ({doc}`modelling/numerics`). The references were the original iterations run to convergence goals of 10⁻¹⁰ to 10⁻¹⁵, until
one more decade of tightening moved no output by more than 10⁻⁸.

| change | check | result |
|---|---|---|
| vectorised solvers, banded surface step, parallel solves | every reference output | bit for bit |
| sparse surface step | residual of every surface linear system against PC3D's own elimination | never larger; outputs within 10⁻⁷ |
| picaflor-s Newton solver | PC3S's references at 10⁻¹⁰ (eleven cases) | within 8·10⁻⁸; at default goals at least as close as the relaxation |
| picaflor Newton stage | PC3D's references at 10⁻¹⁵ (golden and benchmark cases) | within 10⁻¹³ (10⁻⁹ on the defect, temperature and doping cases); at default goals 10⁻¹³ against the legacy 10⁻⁴ to 6·10⁻² |
| picaflor Newton stage, without references | residual of PC3D's equations at every returned state (190 solves), and one pass of PC3D's own iteration from it | residual ≤ 2.5·10⁻¹¹; the pass changes R_tot by ≤ 7.5·10⁻¹² |
| picaflor Newton stage, modern physics | `Physics.modern()` with skins, MIS contacts and defects, 21 solves | all converge in 2–8 steps, within 4·10⁻¹⁰ of PC3D converged to 10⁻¹² |
| picaflor Newton stage, MIS contacts near saturation | TOPCon with a thick-oxide MIS rear contact (P_t = 0.1, 10⁻³), and the 148 solves of example notebook 5's MIS study | all converge (also where PC3D's iteration does not), residual ≤ 2.5·10⁻¹², fixed points of PC3D's iteration to 4·10⁻¹³ |
| picaflor voltage continuation | the robustness scan run as voltage sweeps; the continued states | every point PC3D's iteration cannot converge recovered, residual ≤ 6·10⁻¹³, the same solution from either neighbour to 10⁻¹³; points that converge bit-identical |
| picaflor Newton stage, faster preconditioner | the previous Newton stage on the golden and benchmark cases; a robustness scan of 300 solves | within 10⁻⁸ (worst 4·10⁻¹³), except loss-analysis transport terms at short circuit, which round-off moves by up to 4·10⁻⁵ in either version; no solve lost, two more converge |

Each test suite was also run against code with planted faults, which it had to catch. Example notebook 10 repeats the
main comparisons.

## Extensions of version 2.1

Each extension of version 2.1 had its acceptance criteria written before its code. Each was checked in four ways. With its switch off, or at a limit, it reproduces the existing result bit for bit. Its model functions agree with formulas or series coded independently. A 1D or 2D case agrees with an independent reference solver (finite differences, `solve_bvp` or a drift-diffusion code). The residual of the discrete equations is small on a 2D or 3D benchmark. The modelling pages give each one's numbers. In short:

| extension | reference | agreement |
|---|---|---|
| defect levels, B–O, τ(Δn) (F1) | 1D finite-difference reference | J 2·10⁻⁸, Voc 7·10⁻¹¹ mV |
| Schottky contacts (F2) | 1D reference with thermionic emission | J 2·10⁻⁸, Voc ≤ 10⁻⁶ mV |
| vertical resistance at skin nodes (F3) | dense solve; 1D reference | 2·10⁻¹⁵; 2·10⁻⁸ |
| analysis functions (F4) | closed forms, 1D reference, hand edits | current-loss balance 10⁻¹⁶; optical balance 9·10⁻¹¹ |
| rear grid (F5) | `solve_bvp` | 3·10⁻¹¹, Voc 5·10⁻¹¹ mV |
| unit-cell metal (F6) | finite-volume reference | 9·10⁻⁶, Voc 5·10⁻⁷ mV |
| tandem (F7) | closed-form series combination | 9·10⁻¹⁶ V inside the bottom table |
| Text-Z optics (F8) | 50-digit formulas; pass-by-pass series; PC3D's optics | 2·10⁻¹⁶; 9·10⁻¹⁵; ≤ 1 % at weak absorption |
| TLS contacts (F9, F15) | 1D reference with the same law | J 1·10⁻¹⁰, Voc ≤ 4·10⁻¹⁰ mV; IBC 3D residual 6·10⁻¹² |
| picaflor-s statistics (F10) | drift-diffusion reference | changes of J_rec to 0.07 % |
| picaflor-s Klaassen mobility (K1) | picaflor's Klaassen model; complex-step Jacobian | 4·10⁻¹⁶ (816 states); Jacobian 5·10⁻¹⁵ |
| picaflor-s Schenk band-gap narrowing (F18) | 50-digit formulas; complex-step Jacobian; FD drift-diffusion reference | 7.6·10⁻¹⁶ (23912 comparisons); Jacobian 8·10⁻¹⁵; n⁺ FD 1.1 % of the change |
| fixed charge (F11) | space-charge drift-diffusion reference; 1D reference | 3.5·10⁻⁴; 4·10⁻¹² |
| small-signal transients (F12) | nonlinear time-domain reference | 10⁻⁸ (PCD) to 5·10⁻⁷ (TPV) of the peak |

Example notebooks 12–15 use these extensions and check their consistency where a closed form exists (the tandem's
series connection, the transients' slowest decay rate, the Text-Z profile's integral).

## Test suite

The test suites of picaflor and picaflor-s hold 380 tests covering the port, the extensions, picaflor-s,
the numerics and the extensions of version 2.1. They are development material, kept with the development archive (`archive/`) and not
published: the tests compare with stored PC3D, PC3S and Quokka3 outputs from that archive. picaflor and picaflor-s do not need
them to run.

The picaflor-s test that recomputes its 17 000-odd stored predictions bit for bit depends on the number of BLAS threads:
with `OPENBLAS_NUM_THREADS=1` about a fifth of case C3's values move in the last digits (at most 5 × 10⁻¹⁴ relative),
because a different thread count sums in a different order. Run the suite with the default thread setting, with
which the predictions were stored; the other picaflor-s tests passed with either setting.

## Other platforms

The stored references come from Linux on x86-64. On another platform the numbers agree to round-off, not bit for bit:
results on another platform differ in the last digits; expect agreement of about 10⁻⁸ relative on the headline numbers.
The comparison was made on Windows with Python 3.12, numpy 2.5.4 and scipy 1.18.1. The headline results (Voc, Jsc, FF, Pmax)
of every stored case agreed to at most 1.5 × 10⁻⁸ relative; over all 297 stored values of a default-physics PERC 2D case the
worst difference was 3.4 × 10⁻⁸; the loss analysis agreed to 7.2 × 10⁻⁵. The residual histories of Newton solves depend on round-off and differ by a few per
cent in their second iteration.

## Scope of the validation

The validation shows that picaflor computes the same results as PC3D and PC3S. It does not by itself validate PC3D's physics
against experiment or against other simulators; for that, see Basore's papers ({doc}`references`), which compare PC3D
with Quokka 2 ({ref}`Basore 2020 <ref-basore2020>`), and the {doc}`limits`.

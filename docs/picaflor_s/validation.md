# Validation

picaflor-s (with `Numerics.legacy()`) is validated against PC3S v1.0 running in Excel, and locked against regressions. The tests are development material, kept locally with
the development archive and not published; each criterion was written before the code it judged.

## Test cases

Eleven cases cover every texture, every contact mode, both wafer types, every diffusion shape, the three profile
shapes of S and Q_f, resolutions 20, 40 and "Max", two temperatures, the three defect types and mixed illumination:

| case | device (changes to PC3S's saved example) | dims |
|---|---|---|
| D | PC3S's example: pyramids 3 µm on 2 µm, Gaussian n⁺ 2 × 10¹⁹ 0.3 µm on p 10¹⁶, Q_f +10¹², S 10³, res 40 | 3D |
| M | planar, metal-contacted n⁺⁺: Gaussian 10²⁰ 0.5 µm, S 10⁷, Q_f 0 | 1D |
| C1 | grooves, erfc n⁺ 10²⁰ 0.4 µm, Linear S 10³→10⁴ and Q_f 10¹²→2 × 10¹¹, res 20 | 2D |
| C2 | inverted pyramids, n 5 × 10¹⁵ wafer, Gaussian p⁺ 10¹⁹ 0.5 µm, Log S 3 × 10³→3 × 10², Log Q_f −10¹²→−5 × 10¹¹, res 20 | 3D |
| C3 | planar, n 10¹⁵, erfc p⁺ 5 × 10¹⁹ 0.3 µm, S 10⁴, Q_f −2 × 10¹², res Max | 1D |
| C4 | pyramids, Gaussian n⁺ 5 × 10¹⁹ 0.2 µm, Log S and Q_f, 50 °C, res 20 | 3D |
| C5 | grooves, no diffusion, Q_f 10¹², S 100, res 20 (Sheet Rho refused) | 2D |
| C6 | grooves with a point defect, res 20 | 3D |
| C7 | planar with a Face line defect | 2D |
| C8 | planar, "Both" illumination (spectrum + 10 mW/cm² at 800 nm) | 1D |
| C9 | planar with a Side plane defect | 2D |

For each case: the three macros (J01, J02, Gsh, the three dark currents, ρsh, the spectral rows), single solves in
Bipolar (light), Floating, FlatBand and Open (light), and node fields (ψ, φ, R, G, current densities with and without
the Gamma correction, electric field) on cuts through the box.

## Against PC3S in Excel

All eleven cases were run in PC3S v1.0 in Excel with a reference macro that records the same quantities, and
compared with picaflor-s's predictions recorded beforehand.

| quantity | agreement |
|---|---|
| J01, J02, Gsh, dark currents, ρsh | to round-off (J01 ≤ 9 × 10⁻¹⁵ relative) |
| spectral transmission | ≤ 4 × 10⁻¹² % absolute |
| single-solve totals, iterations, convergence flags | equal / to round-off |
| node fields on cuts | ≤ 5 × 10⁻⁹ |
| Gamma-corrected currents | within 10⁻⁶ or the quantity's own round-off floor, whichever is larger (38 quantities exceed 10⁻⁶, all within their floors) |

The round-off floor of a Gamma-corrected quantity is measured by perturbing the solved state by 10⁻¹⁵ relative (three
random seeds) and recomputing it ({doc}`modelling/fields`).

The comparison found one difference, in the band-gap narrowing of defect nodes (the double `CalculateBGN` call,
{doc}`modelling/defects`), which put the three defect cases 37–83 % off in J01 before it was reproduced. picaflor
1.0.0's own PC3S port had the same difference and was corrected.

Device files: PC3S v1.0 loads files written by picaflor-s, picaflor-s reads files saved by PC3S, and a device loaded in PC3S
from a picaflor-s file gives the same J01 in Excel.

## Regression lock

The full outputs of the eleven cases (macros, solves and complete node arrays) are stored with the test suite and
must be reproduced bit for bit with `Numerics.legacy()`; they also equal picaflor 1.0.0's corrected PC3S port. Any change to the solver path shows
up here.

The stored outputs come from Linux on x86-64. On another platform the numbers agree to round-off, not bit for bit:
results on another platform differ in the last digits; expect agreement of about 10⁻⁸ relative on the headline numbers
(measured on Windows with Python 3.12, numpy 2.5.4 and scipy 1.18.1; see {doc}`../validation`).

## Inputs without Excel

`PC3SDevice.example()` and PC3S's default tables equal the workbook's saved state field by field and value for
value; device files round-trip exactly.

## Convergence

Every result carries `converged`, `iterations`, `history` and `note`; the Open-without-light "null" path matches
PC3S's Solve button; the known non-converging solves (case M, Bipolar with light and Open) are reported as
`converged=False` after 500 iterations, and the macros' `converged` flags follow their solves.

## Opt-in physics

Fermi–Dirac statistics and incomplete ionisation (F10) agree with a drift-diffusion reference to 0.07 % in J_rec.
Schenk band-gap narrowing (F18) is checked against 50-digit evaluations of Eqs. 33 and 37 of Schenk (1998) (7.6·10⁻¹⁶
over 23912 comparisons), the analytic Newton Jacobian against a complex-step Jacobian (8·10⁻¹⁵), and the n⁺ and p⁺
saturation currents against an independent Fermi–Dirac drift-diffusion calculation (n⁺: 1.10 % of the change in J01).
With `bgn="PC3S"` every result equals that of version 2.1 bit for bit.

## Mobility

Klaassen's mobility in picaflor-s reproduces picaflor's (816 states) to round-off. Its derivative by complex steps equals a
central difference (4·10⁻⁷). At 300 K between 10¹⁵ and 10²⁰ cm⁻³ it is 0.93–1.02 (majority electrons) and 0.88–1.05
(majority holes) times PC3S's mobility; the sheet resistance of five emitters changes by 0 to 6 % and the wafer
resistivity by 1 % or less. The analytic Newton Jacobian equals the complex-step one (5·10⁻¹⁵) and the golden cases
converge without fallback. With `mobility="PC1D"` every result equals that of 2.1.0.

## Tests

The test suite (106 tests) runs locally with the development archive (PC3S workbook, Excel exports, reference kits), which
is not published. With `picaflor_s_NOTEBOOKS=1` it also rebuilds tutorial notebooks 06–09 from their sources and checks
every printed output.

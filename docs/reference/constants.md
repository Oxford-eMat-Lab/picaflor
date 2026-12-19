# Constants and units

## Physical constants

As defined in PC3D v1.7 and used by picaflor ({mod}`picaflor.units`):

| constant | value | name in picaflor |
|---|---|---|
| elementary charge q | 1.6021773 × 10⁻¹⁹ C | `units.Q` |
| thermal voltage at 300 K | 0.025851483 V | `units.VT300` |
| °C to K | + 273.15 | `units.T_OFFSET` |
| h·c | 1239.8424 eV·nm | `units.HC` |
| π | 3.141592654 (PC3D's truncated value, kept for parity) | `units.PI` |

PC3S's constants, the vacuum permittivity among them, are in picaflor-s's {doc}`../picaflor_s/reference/constants`.

## Input units and their conversion

| input | entered in | solver unit | conversion |
|---|---|---|---|
| W, L | mm | cm | × 0.1 |
| H | µm | cm | × 10⁻⁴ |
| lifetimes | µs or ms | s | × 10⁻⁶ or × 10⁻³ (an entry ≤ 0 becomes 1 first) |
| J01 | fA/cm² | A/cm² | × 10⁻¹⁵ |
| J02 | nA/cm² | A/cm² | × 10⁻⁹ |
| Gsh | mS/cm² | S/cm² | × 10⁻³ |
| contact resistivity ρc | mΩ·cm² | conductance $G_c$, S/cm² | $G_c$ = 1000/ρc (0 if ρc ≤ 0) |
| sheet resistance ρsh | Ω/sq, signed | conductance σ, S, signed | σ = 1/ρsh (0 if ρsh = 0) |
| optical properties | % | fraction | × 0.01 |
| spectrum power | W/m² per bin | W/cm² | ÷ 10⁴ |
| temperature | °C | K | + 273.15; Vt = 0.025851483 × T/300 |

Outputs are in solver units: A/cm² for current densities (× 1000 for mA/cm²), W/cm² for power densities (one sun of the
default spectrum is 0.1 W/cm²), V, cm⁻³ and cm⁻² s⁻¹.

## Fixed numerical settings

| setting | value | where |
|---|---|---|
| maximum outer iterations | 30 | solver |
| abort threshold of the convergence error | 1000 | solver |
| local refinement loops per iteration | 4 (2D), 8 (3D) | solver |
| local Newton damping | 0.7 | solver |
| coarse elements per axis | 3 | solver |
| surface sub-grid for parameter averaging | 10 × 10 per node | surface mapping |
| surface layout | 5 × 5 regions | device |
| optical passes | at most 100, until the source changes by < 0.1 % | optics |
| optical small-value threshold | 10⁻³ | optics |
| sinh/cosh argument clamp | ±100 | Fourier |
| I–V table rows | 51 | macros |
| fast-EQE dark bias | 20·Vt | macros |
| accurate-EQE probe | 10⁻³ W/cm², rescaled to 1 % of the bias generation | macros |
| circuit fit: Rs step, maximum | 0.02, 10 Ω·cm² | circuit model |
| PC3S ψ sweeps per flat-band block (blocks repeated until converged), sweeps per outer iteration | 20, 10 | PC3S |

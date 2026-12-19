# Constants

## Physical constants

| name | value | unit | module |
|---|---|---|---|
| `Q_E` | 1.602176634 × 10⁻¹⁹ | C | {mod}`picaflor.pvk.device` |
| `K_B` | 8.617333262 × 10⁻⁵ | eV/K | {mod}`picaflor.pvk.device` |
| `EPS_0` | 8.8541878128 × 10⁻¹⁴ | F/cm | {mod}`picaflor.pvk.device` |

## Thresholds and defaults

| name | value | meaning | module |
|---|---|---|---|
| `ADAPTIVE_RTOL` | 3 × 10⁻⁵ | default local error tolerance of the adaptive time steps | {mod}`picaflor.pvk.stack` |
| `FLAT_LIMIT` | 10⁻³ | indicator J_gen R₀/(kT/q) of a transport layer above which flat layers are warned against ({ref}`LP9 <limit-lp9>`) | {mod}`picaflor.pvk.stack` |
| `LAMBDA_NOTE` | 0.05 | Debye length over thickness above which the reduced model warns ({ref}`LP22 <limit-lp22>`) | {mod}`picaflor.pvk.simulate` |
| `DELTA_NOTE` | 0.05 | carrier density over the vacancy density in the bulk above which the reduced model warns ({ref}`LP23 <limit-lp23>`) | {mod}`picaflor.pvk.simulate` |
| `INTERFACE_NOTE` | 3 × 10⁻³ | the density a transport layer supplies at its interface over the vacancy density, above which the reduced model warns ({ref}`LP24 <limit-lp24>`) | {mod}`picaflor.pvk.simulate` |
| `STATISTICS` | `"boltzmann"`, `"fermi-dirac"`, `"fermi-dirac-bednarczyk"` | the statistics of electrons and holes | {mod}`picaflor.pvk.fermi` |

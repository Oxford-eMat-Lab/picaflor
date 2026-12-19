# Constants and codes

{mod}`picaflor_s.constants` holds PC3S's constants, with PC3S's values:

| name | value | meaning |
|---|---|---|
| `Q` | 1.6021773 × 10⁻¹⁹ | elementary charge, C |
| `EPS0` | 8.85418782 × 10⁻¹⁴ | vacuum permittivity, F/cm |
| `HC` | 1239.8424 | hc, eV nm |
| `VT300` | 0.025851483 | kT/q at 300 K, V |
| `T_OFFSET` | 273.15 | K |
| `PI` | 3.141592654 | PC3S's π |
| `N_PSI_LOOPS`, `N_LOOPS` | 20, 10 | ψ sweeps per flat-band loop; loops per outer iteration |
| `N_MAX_RES` | {1: 100, 2: 80, 3: 60} | node intervals in z for resolution "Max" |

| codes | values |
|---|---|
| doping type | `PTYPE` = 1, `NTYPE` = 2 |
| variable / carrier | `HOLES` = 1, `ELECTRONS` = 2, `PSI` = 3, `COMBINED` = 4 |
| texture (`TEXTURES`) | `PLANAR` = 1, `GROOVES` = 2, `PYRAMIDS` = 3, `INVERTED` = 4 |
| contact mode (`MODES`) | `BIPOLAR` = 1, `FLOATING` = 2, `OPEN` = 3, `FLATBAND` = 4, `LATERAL` = 5 |

`MODES["Floating"]` gives the code for {meth}`~picaflor_s.PC3S.solve_nodes`.

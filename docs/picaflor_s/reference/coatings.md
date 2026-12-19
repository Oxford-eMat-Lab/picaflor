# Coatings and spectrum

## Named coating parameter sets

{data}`picaflor_s.defaults.COATINGS`: name → (n at 2 eV, dn/dE in eV⁻¹, E_g in eV, k_band, k_FCA). Values rounded here;
the code holds the full precision.

| name | n(2 eV) | dn/dE | E_g | k_band | k_FCA | source |
|---|---|---|---|---|---|---|
| `SiO2 (PC3S example)` | 1.45 | 0 | 0 | 0 | 0 | PC3S v1.0 workbook, Optics!F4:F8 |
| `SiN 2.1 (PC3S example)` | 2.1 | 0.2 | 2.5 | 0.2 | 0 | PC3S v1.0 workbook, Optics!G4:G8 |
| `SiO2 (Malitson 1965)` | 1.457 | 0.00948 | 0 | 0 | 0 | {ref}`Malitson 1965 <ref-malitson1965>` |
| `Al2O3 (Malitson-Dodge 1972, o)` | 1.767 | 0.01487 | 0 | 0 | 0 | {ref}`Malitson and Dodge 1972 <ref-malitson1972>` |
| `MgF2 (Dodge 1984, o)` | 1.377 | 0.00498 | 0 | 0 | 0 | {ref}`Dodge 1984 <ref-dodge1984>` |
| `Si3N4 (Philipp 1973)` | 2.012 | 0.0405 | 0 | 0 | 0 | {ref}`Philipp 1973 <ref-philipp1973>` |

For the four Sellmeier materials, n(2 eV) and dn/dE are the value and analytic derivative of the published Sellmeier
formula at 2 eV (coefficients in {data}`picaflor_s.defaults.SELLMEIER`, checked against refractiveindex.info on
12 Oct 2026) and k = 0. They are bulk crystals or glasses; deposited films differ.

The tutorials use two further layers, defined in their notebooks and labelled illustrative:

| layer | n(2 eV) | dn/dE | E_g | k_band | k_FCA | tutorial |
|---|---|---|---|---|---|---|
| a-Si:H-like | 4.3 | 0.3 | 1.7 | 3.0 | 0 | SHJ front |
| ITO-like | 1.95 | −0.1 | 3.8 | 1.0 | 0.0008 | SHJ front |

## The default spectrum

{data}`picaflor_s.defaults.SPECTRUM` (also {func}`~picaflor_s.defaults.default_spectrum`) is PC3S's own table: 59 rows from 310 to
4000 nm with the power per bin (W/m², AM1.5G, summing to 1000 W/m²), the absorption coefficient and the refractive
index of silicon. It is the table PC3S's "Default Spectrum" button writes, value for value.

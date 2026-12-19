# Optical constants

The measured optical constants of {mod}`picaflor.pvk.materials`. `material(name)` returns the complex index n + ik as a
function of the wavelength in nm, linear in the wavelength between the table's points; a wavelength outside the range
raises `ValueError`. `table(name)` returns the table (wavelengths, n, k) and `info(name)` the description, reference,
source file and licence. The tables are the source files' values, unchanged.

| name | material | range (nm) | points | source |
|---|---|---|---|---|
| `MAPbI3_Ball` | CH₃NH₃PbI₃ thin film (ellipsometry) | 301 to 899 | 599 | {ref}`Ball et al. 2015 <ref-pvk-ball2015>` |
| `TiO2_Sarkar` | TiO₂ film, 200 nm on glass | 300 to 1690 | 977 | {ref}`Sarkar et al. 2019 <ref-pvk-sarkar2019>` |
| `ITO_Konig` | ITO, 72 nm film on BK7 | 251.6 to 1000 | 474 | {ref}`König et al. 2014 <ref-pvk-konig2014>` |
| `Au_McPeak` | Au, evaporated, template stripped | 300 to 1700 | 141 | {ref}`McPeak et al. 2015 <ref-pvk-mcpeak2015>` |
| `soda_lime_Rubin` | clear soda-lime silica window glass | 310 to 4600 | 106 (k) | {ref}`Rubin 1985 <ref-pvk-rubin1985>` |
| `spiro_OMeTAD_Shirayama` | spiro-OMeTAD (ellipsometry) | 200 to 1300 | 300 | {ref}`Shirayama et al. 2016 <ref-pvk-shirayama2016>`, through {ref}`Giliberti and Cappelluti 2022 <ref-pvk-giliberti2022>` |
| `Si_Green` | crystalline silicon, intrinsic, 300 K | 250 to 1450 | 121 | {ref}`Green 2008 <ref-pvk-green2008>` |
| `MAPbI3_Phillips` | CH₃NH₃PbI₃ film on a silicon wafer (ellipsometry, oscillator fit) | 300 to 1501.3 | 586 | {ref}`Phillips et al. 2015 <ref-pvk-phillips2015>` |
| `ITO_Minenkov` | ITO, 110 nm film on glass | 191.5 to 1688.7 | 706 | {ref}`Minenkov et al. 2024 <ref-pvk-minenkov2024>` |

All but the spiro-OMeTAD table come from the refractiveindex.info database ({ref}`Polyanskiy 2024 <ref-pvk-polyanskiy2024>`;
CC0 1.0). `MAPbI3_Phillips` and `ITO_Minenkov` reach further into the infrared than `MAPbI3_Ball` and `ITO_Konig`,
which end at 899 and 1000 nm; `Si_Green` serves as the exit medium of a top cell on a silicon cell.
The spiro-OMeTAD table comes from the dataset of Giliberti and Cappelluti (Zenodo, doi:10.5281/zenodo.7116993,
CC BY 4.0): cite it when the table is used. Its values below 240 nm are not physical (an artefact of the source's fit).
The glass's n is its source's dispersion formula, n = 1.5130 − 0.003169 λ² + 0.003962 λ⁻² with λ in µm (0.31 to
4.6 µm), and its k the table.

```python
from picaflor.pvk import materials

for name in materials.MATERIALS:
    w, n, k = materials.table(name)
    print(f"{name:24s} {w[0]:7.1f} to {w[-1]:7.1f} nm, {len(w):4d} points; licence {materials.info(name)['licence'][:24]}")
```

```text
MAPbI3_Ball                301.0 to   899.0 nm,  599 points; licence CC0 1.0 (refractiveindex
TiO2_Sarkar                300.0 to  1690.0 nm,  977 points; licence CC0 1.0 (refractiveindex
ITO_Konig                  251.6 to  1000.0 nm,  474 points; licence CC0 1.0 (refractiveindex
Au_McPeak                  300.0 to  1700.0 nm,  141 points; licence CC0 1.0 (refractiveindex
soda_lime_Rubin            310.0 to  4600.0 nm,  106 points; licence CC0 1.0 (refractiveindex
spiro_OMeTAD_Shirayama     200.0 to  1300.0 nm,  300 points; licence CC BY 4.0 (Giliberti and
Si_Green                   250.0 to  1450.0 nm,  121 points; licence CC0 1.0 (refractiveindex
MAPbI3_Phillips            300.0 to  1501.3 nm,  586 points; licence CC0 1.0 (refractiveindex
ITO_Minenkov               191.5 to  1688.7 nm,  706 points; licence CC0 1.0 (refractiveindex
```

## Materials without a table

C60, PCBM, PTAA and other transport layers have no table ({ref}`LP14 <limit-lp14>`). A table from a published
measurement can be used directly, `OpticalLayer(thickness, (wavelengths_nm, n, k))`, with its source cited.

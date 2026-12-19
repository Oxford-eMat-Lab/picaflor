(spectra-model)=
# Spectrum tables and standard spectra

The light of a device is its spectrum table ({ref}`the spectrum table <spectrum-table>`): one row per wavelength with
the power of the wavelength bin around it, the absorption coefficient of the wafer and the filter. Each row is treated
as monochromatic light at its wavelength ({doc}`optics`). The default is PC3D's table: 59 rows from 310 to 4000 nm
holding 1000 W/m² ({mod}`picaflor.data`). {mod}`picaflor.spectra` holds the ASTM G173-03 reference spectra and puts them on
any wavelength grid; {func}`picaflor.data.spectrum_table` does the same for any spectral irradiance. A table can cover
part of its light; the device then carries the power of the whole light, to which the efficiency is referred. The use
is in {ref}`spectra-ug`.

## The ASTM G173-03 spectra

The package holds the three spectra of ASTM G173-03 ({ref}`ASTM G173-03 <ref-astm-g173>`), computed by that standard
with the SMARTS model, version 2.9.2 ({ref}`Gueymard 2003 <ref-gueymard-smarts>`), at the standard's own resolution:
2002 wavelengths from 280 to 4000 nm, in steps of 0.5 nm to 400 nm, 1 nm to 1700 nm, one point at 1702 nm and 5 nm
from 1705 nm. The numbers are those of the table distributed with pvlib 0.16.1
({ref}`Holmgren et al. 2018 <ref-pvlib>`), headed "ASTM G173-03 Reference Spectra Derived from SMARTS v. 2.9.2",
value for value.

The global and the direct spectrum are used at their nominal powers: the table is multiplied by the nominal power over
its integral, so that photon flux and power both refer to the nominal power ({func}`picaflor.spectra.spectrum`,
{data}`picaflor.spectra.NOMINAL`). {func}`picaflor.spectra.astm_g173` gives the three spectra as distributed.

| name | spectrum | integral over 280–4000 nm as distributed (trapezoid) | used at |
|---|---|---|---|
| `"AM1.5G"`, `"global"` | global (hemispherical) irradiance on a sun-facing surface tilted by 37° | 1000.371 W/m² (the standard states 1000.4) | 1000 W/m², the power of standard test conditions (× 1000/1000.371) |
| `"AM1.5D"`, `"direct"` | direct normal and circumsolar irradiance | 900.139 W/m² (900.1) | 900 W/m² (× 900/900.139) |
| `"extraterrestrial"` | outside the atmosphere | 1347.934 W/m² | as distributed |

## Bins of any grid

A grid of wavelengths λ_k (increasing, any spacing, at least three) has bins whose edges lie half-way between
neighbouring wavelengths; the first and the last bin are as wide on their outer side as on their inner side. The power
of bin k is the integral of the spectral irradiance E(λ) over it,

$$P_k = \int_{\lambda_{k-1/2}}^{\lambda_{k+1/2}} E(\lambda)\,d\lambda,$$

with E linear between the points of the table and zero outside them (outside 280 to 4000 nm for ASTM G173-03, outside
the wavelengths given for {func}`~picaflor.data.spectrum_table`). The photon flux of the bin is the same integral of
E(λ) λ/(hc). The integral is exact for the piecewise linear E, so a coarser or finer grid holds the same power: from 300
to 1200 nm the global spectrum at 1000 W/m² holds 835.7805 W/m² and a photon current of 46.4390 mA/cm² in bins of 1, 5,
10, 20 and 50 nm alike, and an uneven grid holds the power of its range within 10⁻¹².

The absorption coefficient of each row is PC3D's silicon table interpolated as PC3D interpolates it (a parabola through
the logarithms), or a table or a function given; the filter is a number in % or a function of the wavelength, taken at
the row's wavelength.

PC3D's own rows are not half-way bins of this kind: its row at 1120 nm holds 5.61 W/m², where the bin half-way to its
neighbours holds 10.84 W/m² of the global spectrum.

## Incident power

The efficiency of a light I–V is the maximum power over the incident power. The incident power is the power of the
light that falls on the cell, which a table that covers part of the spectrum does not hold: from 300 to 1200 nm the
table holds 835.78 of the global spectrum's 1000 W/m². A device therefore carries the power of its light as
`PC3DDevice.incident_power` (W/m² of one sun):

- `with_spectrum("AM1.5G", …)` (or `"AM1.5D"`, `"extraterrestrial"`) sets it to the spectrum's power of the table
  above, times `scale`, whatever the bins and the range;
- {func}`~picaflor.data.spectrum_table` returns a {class}`~picaflor.data.SpectrumTable`, an array that carries the integral of
  the irradiance over all the wavelengths given (or the value of its argument `incident_power`), and
  `with_spectrum(table)` takes it; an operation on the array (a slice, a product) gives a plain array without it;
- `with_spectrum(table, incident_power=…)` sets it for a table of one's own.

The incident power of a solve is `incident_power` (in place of the table's sum) times the suns on each side and the
averages of the illumination shapes, plus the monochromatic line's power, as before; the filter column does not enter
it. Without the field (None: every device read from a PC3D file, PC3D's default table, a table set as a plain array)
the rule is PC3D's, the sum of the table's power column, and every result is as before, bit for bit.

## Effect of the table on the current

PERC 2D example, global spectrum at 1000 W/m²:

| table | J_sc (mA/cm²) | efficiency of the light I–V |
|---|---|---|
| 1 nm bins, 300–1200 nm | 39.4632 | |
| 5 nm bins, 300–1200 nm | 39.4629 | 20.71917 % |
| 10 nm bins, 300–1200 nm | 39.4637 | |
| 20 nm bins, 300–1200 nm | 39.4488 | |
| 5 nm bins, 280–4000 nm (744 rows) | 39.4703 | 20.72308 % |
| PC3D's table (59 rows) | 39.5229 (+0.152 % against 5 nm bins) | 20.75066 % |
| the global spectrum on PC3D's 59 wavelengths, half-way bins | 39.3502 | |

The two 5 nm tables differ by the generation of the light outside 300 to 1200 nm. Behind a steep filter the
resolution matters more. For a black body at 5778 K scaled to 1000 W/m² between 300 and 1200 nm, behind a logistic
filter edge at 700 nm of width 8 nm, the photon current from a table of 5 nm bins differs from the integral on a
0.5 nm grid by 6.4 × 10⁻⁶ of itself, and from PC3D's 35 wavelengths in that range by 9.7 × 10⁻³.

## Device files

A device file stores the spectrum table as one list of numbers under `Illumination.SpectrumData`, every row, and the
reader takes as many rows as the list holds (at least 60, PC3D's size; a file of PC3D reads as before). The incident
power is written under its own key, `picaflor.Illumination.IncidentPower`, only when the field is set. A table of 180
rows with its incident power reads back equal.

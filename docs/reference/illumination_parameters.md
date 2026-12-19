# Illumination parameters

## `Illumination`

{class}`picaflor.device.Illumination`, the `illumination` field of a device.

| field | unit | default | file key | meaning |
|---|---|---|---|---|
| `spectrum_select` | text | `"Spectrum"` | `Illumination.SpectrumSelect` | `"Spectrum"` (spectrum table), `"Mono"` (monochromatic), `"Both"`, `"None"` (dark) |
| `front_suns` | suns | 1 | `Illumination.FrontSuns` | multiplier of the spectrum table on the front |
| `rear_suns` | suns | 0 | `Illumination.RearSuns` | multiplier of the spectrum table on the rear |
| `front_power` | W/cm² | 0 | `Illumination.FrontPower` | monochromatic power on the front |
| `rear_power` | W/cm² | 0 | `Illumination.RearPower` | monochromatic power on the rear |
| `mono_lambda` | nm | 1000 | `Illumination.MonoWavelength` | monochromatic wavelength (α interpolated from the spectrum table) |
| `optical_filter` | text | `"Disable"` | `Illumination.OpticalFilter` | `"Enable"` applies column 4 of the spectrum table to front light |
| `filter_bandgap` | eV | 1.7 | `Illumination.FilterBandgap` | filter band gap $E_g$ |
| `filter_edge` | eV | 0.3 | `Illumination.FilterEdge` | width ΔE of the filter edge |
| `filter_subgap` | % | 5 | `Illumination.FilterSubgap` | loss below the gap |
| `front` | {class}`~picaflor.device.Shape` | uniform | `Illumination.FrontShape`, `Point…`, `Line…` | spatial shape of the front light |
| `rear` | {class}`~picaflor.device.Shape` | uniform | `Illumination.RearShape`, `RearPoint…`, `RearLine…` | spatial shape of the rear light |

Properties: `b_spectrum` (spectrum light on), `b_mono` (monochromatic light on).

After editing the filter fields, call {meth}`~picaflor.device.PC3DDevice.with_optical_filter` to recompute column 4 of the
spectrum table ({ref}`optical-filter`).

## `Shape`

{class}`picaflor.device.Shape`, the spatial shape of the light on one side ({ref}`illumination-shapes`).

| field | unit | default | meaning |
|---|---|---|---|
| `shape` | text | `"Uniform"` | `"Uniform"`, `"Point"` or `"Line"` |
| `point_x` | % of W | 50 | spot centre, from x = 0 |
| `point_y` | % of L | 50 | spot centre, from y = L towards row 1; for a buried spot (`point_z` > 0) PC3D measures it from y = 0 |
| `point_z` | % of H | 0 | depth of the spot; > 0 is a buried 3D Gaussian source inside the wafer |
| `point_diameter` | mm | 0.1 | spot diameter: I = exp(−r²/r0²), r0 = diameter/2 |
| `line_direction` | text | `"Face"` | `"Face"` (line along y), `"Side"` (along x), `"Diagonal"` |
| `line_shape` | text | `"Gaussian"` | `"Gaussian"` or `"Box"` |
| `line_peak` | % | 50 | line centre: % of W (Face) or % of L from y = L (Side) |
| `line_width` | mm | 0.1 | Gaussian: I = exp(−d²/r0²), r0 = width/2; Box: full width |

A `Point`, or a `Line` that is not `Face`, makes the problem 3D.

(spectrum-table)=
## The spectrum table

`spectrum` is an array of four columns, one row per wavelength. PC3D's files hold 60 rows; rows after the last
wavelength are 0. A table made by {meth}`~picaflor.device.PC3DDevice.with_spectrum` can have any number of rows of
increasing wavelength, and a device file keeps them all ({doc}`../modelling/spectra`).

| column | unit | meaning |
|---|---|---|
| 0 | nm | wavelength, strictly increasing |
| 1 | W/m² | power in the wavelength bin around this row (not a spectral density) |
| 2 | cm⁻¹ | absorption coefficient of silicon at this wavelength |
| 3 | % | optical-filter transmission (100 when the filter is off) |

PC3D's default (and {mod}`picaflor.data`): 59 rows from 310 to 4000 nm, AM1.5G binned to a total of 1000 W/m², silicon
absorption from 1.44 × 10⁶ cm⁻¹ at 310 nm to 10⁻⁶ cm⁻¹ beyond 1360 nm. The ASTM G173-03 spectra in bins of any width:
`dev.with_spectrum("AM1.5G", step=5)` ({mod}`picaflor.spectra`; the global spectrum at 1000 W/m², the direct one at
900 W/m²).

`incident_power` of the device (W/m² of one sun; default None): the power of the light the table was cut from, to which
the efficiency is referred; `with_spectrum` sets it. None: the sum of column 1, PC3D's rule
({doc}`../modelling/spectra`).

`filter_function` of the device (default None): the filter as a function of the wavelength (nm, returning a fraction),
taken by the quantum efficiency at each probe wavelength in place of the parabola through column 3
({ref}`the filter function <filter-function>`). It is not written to device files.

## The spectral transmission table

`spectral` is a (19, 3) array: wavelength (nm), front transmission (%), rear transmission (%). It multiplies each
region's `trans` at every wavelength (parabolic interpolation; constant beyond the table ends). It describes the
anti-reflection coatings and lumped parasitic absorption. PC3S's spectral macro computes it for textured surfaces.

# PC3D device files

PC3D saves a device as a text file of `Sheet.Key=value` lines (its *Save* button) and reads it back with *Load*.
picaflor reads and writes the same format, so devices move freely between picaflor and PC3D v1.7 in Excel.

```python
from picaflor.device import load_pc3d_file, save_pc3d_file, parse_pc3d_text, to_pc3d_text

dev = load_pc3d_file("examples/data/PERC 2D.txt")                      # read
save_pc3d_file(dev, "copy.txt", "examples/data/PERC 2D.txt")           # write, using a PC3D file as template
```

## Format

- One `Key=value` per line, where the key is `Sheet.Name` (for example `Device.Width=1`). Lines without a dotted key
  are ignored, and so are keys picaflor does not use.
- Tables are comma-separated and **row-major**: a 5 × 5 surface table is 25 values, row 1 first. Empty cells read as 0.
- The file must contain a `Program.Name` key whose value starts with `PC3D`; any other file is rejected.
- Encoding: PC3D writes Windows-1252 (the `µ` of `µs` is the byte 0xB5) with CRLF line ends. picaflor reads it as
  latin-1 and writes it the same way.

## Keys and fields

| file key | {class}`~picaflor.device.PC3DDevice` field | unit / values |
|---|---|---|
| `Device.Description` | `description` | text |
| `Device.Enable3D` | `enable3d` | `2D layout` / `3D layout` |
| `Device.Width`, `Device.Length` | `width_mm`, `length_mm` | mm |
| `Device.Height` (older files: `Device.Depth`) | `height_um` | µm |
| `Device.Temperature` | `temperature_c` | °C |
| `Device.SeriesR` | `series_r` | Ω·cm² |
| `Device.Doping` | `doping` | cm⁻³, signed (≥ 0 p-type) |
| `Device.SiDiffusivities` | `si_diffusivities` | `Silicon` (model) / `Manual` |
| `Device.Dn`, `Device.Dp` | `dn_entered`, `dp_entered` | cm²/s |
| `Device.FrontColWidths`, `Device.FrontWidthUnits` | `front.col_widths`, `front.col_units` | 5 values; `%`, `mm`, `fit mm` |
| `Device.FrontRowLengths`, `Device.FrontLengthUnits` | `front.row_lengths`, `front.row_units` | 5 values |
| `Device.FrontContacts` | `front.contact` | 25 values, mΩ·cm² |
| `Device.FrontSheetRho` | `front.sheet_rho` | 25 values, Ω/sq, signed |
| `Device.FrontTransmission` | `front.trans` | 25 values, % |
| `Device.FrontHaze` | `front.haze` | 25 values, % |
| `Device.FrontSpecularReflectance` | `front.spec_ref` | 25 values, % |
| `Device.FrontDiffuseReflectance` | `front.diff_ref` | 25 values, % |
| `Recombination.FrontJo1`, `…Jo2`, `…Gsh` | `front.jo1`, `front.jo2`, `front.gsh` | 25 values; fA/cm², nA/cm², mS/cm² |
| `Device.Rear…`, `Recombination.Rear…` | `rear.…` | as for the front |
| `Device.SpectralTransmission` | `spectral` | 19 × 3: λ (nm), front %, rear % |
| `Recombination.IntrinsicConcentration` | `ni` | cm⁻³ |
| `Recombination.ElectronLifetime`, `…Units` | `tau_n_entered`, `tau_n_units` | value; `µs` / `ms` |
| `Recombination.HoleLifetime`, `…Units` | `tau_p_entered`, `tau_p_units` | value; `µs` / `ms` |
| `Recombination.AugerCoefficient` | `ca` | cm⁶/s |
| `Recombination.EnableDefects` | `enable_defects` | 3 values: `Enable` / `Disable` (point, line, plane) |
| `Recombination.DefectPosition` | `defect_position` | 9 values: x, y, z (%) of point, line, plane |
| `Recombination.DefectIo` | `defect_io` | A, A/cm, A/cm² |
| `Recombination.DefectN` | `defect_n` | ideality factors |
| `Recombination.LineDefectDirection`, `…PlaneDefectDirection` | `line_defect_direction`, `plane_defect_direction` | `Side`, `Face`, `Top` |
| `Illumination.SpectrumSelect` | `illumination.spectrum_select` | `Spectrum`, `Mono`, `Both`, `None` |
| `Illumination.FrontSuns`, `…RearSuns` | `illumination.front_suns`, `rear_suns` | suns |
| `Illumination.FrontPower`, `…RearPower` | `illumination.front_power`, `rear_power` | W/cm² |
| `Illumination.MonoWavelength` | `illumination.mono_lambda` | nm |
| `Illumination.OpticalFilter`, `…FilterBandgap`, `…FilterEdge`, `…FilterSubgap` | `illumination.optical_filter`, `filter_bandgap`, `filter_edge`, `filter_subgap` | `Enable`/`Disable`; eV, eV, % |
| `Illumination.FrontShape`, `…RearShape` | `illumination.front.shape`, `rear.shape` | `Uniform`, `Point`, `Line` |
| `Illumination.PointX`, `PointY`, `PointZ`, `PointDiameter` | `illumination.front.point_x`, … | %, %, %, mm |
| `Illumination.LineDirection`, `LineShape`, `LinePeak`, `LineWidth` | `illumination.front.line_direction`, … | `Side`/`Face`/`Diagonal`; `Gaussian`/`Box`; %; mm |
| `Illumination.RearPoint…`, `Illumination.RearLine…` | `illumination.rear.…` | as for the front |
| `Illumination.SpectrumData` | `spectrum` | 60 × 4 in PC3D's files: λ (nm), W/m², α (cm⁻¹), filter %; a longer table is written and read back whole |
| `picaflor.Illumination.IncidentPower` | `incident_power` | W/m² of one sun; written only when set (picaflor's key, after PC3D's lines) |
| `Dashboard.IVtype`, `IVincrements`, `DarkIVmax` | `iv_type`, `iv_increments`, `dark_iv_max` | |
| `Dashboard.EQEfast`, `EQEside`, `EQEminLambda`, `EQEmaxLambda`, `EQEstepsLambda`, `EQEbias` | `eqe_fast`, `eqe_side`, `eqe_min_lambda`, `eqe_max_lambda`, `eqe_steps`, `eqe_bias` | |
| `Models.EnableTemperature`, `Models.TemperatureExponent` | `enable_temperature_model`, `temp_exponent` | |
| `Models.IntrinsicTemperatureModel` | `temp_ni_model` | 3 × (K, cm⁻³) |
| `Models.OpticsTemperatureModel` | `temp_optics_model` | meV/K, K |
| `Models.SurfaceTemperatureModel` | `temp_surface_model` | exponents for J01, J02, Gsh |
| `Models.EnableDoping`, `Models.BulkDopingModel`, `Models.SurfaceDopingModel` | `enable_doping_model`, `doping_bulk_model`, `doping_surface_model` | |

Not stored in the file: `resolution` and `convergence` (Dashboard cells that PC3D does not save; picaflor uses `"Auto"` and
10⁻³), and the defect damping factors (`defect_damping`, default 0.5).

## Older files

PC3D's backward-compatibility rules are applied when reading: `True`/`False` in enable cells become
`Enable`/`Disable`, the axis names `X-axis`, `Y-axis`, `Z-axis` become `Side`, `Face`, `Top`, and the line shape
`Uniform` becomes `Box`. Files saved by PC3D v1.6 read correctly; the PERC example file was saved by v1.6.

## Writing files

{func}`~picaflor.device.save_pc3d_file` (or {func}`~picaflor.device.to_pc3d_text` for the text) writes over an existing PC3D
file used as a template:

- every key picaflor models is replaced with the device's value;
- everything else in the template (version line, plot settings, the selected view) is kept;
- stored results are cleared: `Data.IVdata`, `Data.EQEdata` and the Dashboard result cells (Jsc, Voc, efficiency, ...)
  are emptied, and `Dashboard.ContactVoltage` is set to 0;
- the diffusivities are written as entered (`dn_entered`, `dp_entered`), not as computed, so a file round-trips
  exactly;
- numbers are written with the shortest text that reads back as the same double.

The file opens in PC3D v1.7 with *Load*.

## picaflor's own keys (v1.0)

Options that PC3D does not have are written as extra lines after PC3D's keys, only when they differ from PC3D:

| key | content |
|---|---|
| `picaflor.Physics.<field>=<value>` | a non-default {class}`~picaflor.physics.Physics` field ({doc}`../reference/physics_parameters`). Tables are written `x:F;x:F;...`, tuples `a,b,c` |
| `picaflor.Generation.<field>=<value>` | a user generation profile ({doc}`../modelling/generation`) |

For example:

```text
picaflor.Physics.radiative=altermatt2005
picaflor.Physics.skin_j0_front=0.5:2.1148;0.6:1.2891;0.65:1.1254;0.7:1.0
picaflor.Physics.skin_j0_x=v
picaflor.Physics.mis_rear=0.45,1.0,112.0,0.0
```

PC3D's *Load* skips keys it does not know, so the file still opens in PC3D v1.7, which then runs its own physics. A
device with default options writes a file identical to picaflor 0.2's. Surface layouts ({doc}`../modelling/layouts`)
are not written: the file holds the device's 5 × 5 tables.

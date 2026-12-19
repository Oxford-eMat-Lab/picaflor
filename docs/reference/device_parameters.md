# Device parameters

Every field of {class}`picaflor.device.PC3DDevice`. Fields without a default must be given when a device is built in
Python. "File key" is the key in a PC3D device file ({doc}`../user_guide/file_format`). PC3D's own default (the value in
a new PC3D workbook or its example) is given where it differs from "required".

## Geometry and global

| field | unit | default | file key | meaning and allowed values |
|---|---|---|---|---|
| `width_mm` | mm | required | `Device.Width` | W, unit-cell width along x (> 0). x = 0 and x = W are mirror planes. |
| `length_mm` | mm | required | `Device.Length` | L, unit-cell length along y (> 0). Enters the equations only in 3D; can change the Auto z resolution in 2D. |
| `height_um` | µm | required | `Device.Height` | H, wafer thickness (> 0). |
| `temperature_c` | °C | required | `Device.Temperature` | Temperature; sets Vt. PC3D default 25. |
| `series_r` | Ω·cm² | required | `Device.SeriesR` | External series resistance (≥ 0): $V_\mathrm{terminal}$ = V − J·Rs. |
| `enable3d` | bool | required | `Device.Enable3D` | `False`: 2D layout (row 1 of the surface tables). `True`: 3D layout (rows 1–5). |
| `description` | text | `""` | `Device.Description` | Free text. |

## Bulk

| field | unit | default | file key | meaning and allowed values |
|---|---|---|---|---|
| `doping` | cm⁻³ | required | `Device.Doping` | Net doping; ≥ 0 p-type, < 0 n-type. Must be large enough for convergence at the intended injection. |
| `si_diffusivities` | bool | required | `Device.SiDiffusivities` | `True`: Dn, Dp from the PC1D silicon mobility model at `doping` ({ref}`mobility-model`). `False`: use the entered values. |
| `dn_entered` | cm²/s | required | `Device.Dn` | Electron diffusivity if `si_diffusivities` is `False` (≤ 0 becomes 1). |
| `dp_entered` | cm²/s | required | `Device.Dp` | Hole diffusivity if `si_diffusivities` is `False` (≤ 0 becomes 1). |
| `ni` | cm⁻³ | required | `Recombination.IntrinsicConcentration` | Intrinsic carrier density. PC3D default 8.56 × 10⁹ (25 °C). |
| `tau_n_entered` | `tau_n_units` | required | `Recombination.ElectronLifetime` | SRH electron lifetime (≤ 0 becomes 1). PC3D default 100 µs. |
| `tau_n_units` | text | required | `Recombination.ElectronLifetimeUnits` | `"µs"` or `"ms"`. |
| `tau_p_entered` | `tau_p_units` | required | `Recombination.HoleLifetime` | SRH hole lifetime (≤ 0 becomes 1). PC3D default 1 ms. |
| `tau_p_units` | text | required | `Recombination.HoleLifetimeUnits` | `"µs"` or `"ms"`. |
| `ca` | cm⁶/s | required | `Recombination.AugerCoefficient` | Auger coefficient (both carriers). PC3D default 8.3 × 10⁻³¹. |

Derived properties (read-only): `width`, `length`, `height` (cm), `vt` (V), `p_type`, `dn`, `dp` (cm²/s, as used),
`tau_n`, `tau_p` (s), `eq` (equilibrium densities), `defects_enabled`.

## Surfaces and optics tables

| field | type | file keys | meaning |
|---|---|---|---|
| `front` | {class}`~picaflor.device.SurfaceSpec` | `Device.Front…`, `Recombination.Front…` | front surface, z = 0 ({doc}`surface_parameters`) |
| `rear` | {class}`~picaflor.device.SurfaceSpec` | `Device.Rear…`, `Recombination.Rear…` | rear surface, z = H |
| `spectral` | array (19, 3) | `Device.SpectralTransmission` | spectral transmission: λ (nm, increasing), front %, rear %; interpolated parabolically |
| `spectrum` | array (rows, 4); 60 rows in PC3D's files | `Illumination.SpectrumData` | spectrum table: λ (nm, increasing), power per bin (W/m²), α (cm⁻¹), filter %; unused rows 0 ({ref}`spectrum-table`) |
| `incident_power` | float or None | `picaflor.Illumination.IncidentPower` (written only when set) | W/m² of one sun: the power of the light the table was cut from, to which the efficiency is referred; None: the sum of the table's power column ({doc}`../modelling/spectra`) |
| `illumination` | {class}`~picaflor.device.Illumination` | `Illumination.…` | the light ({doc}`illumination_parameters`) |

## Run settings

| field | unit | default | file key | meaning and allowed values |
|---|---|---|---|---|
| `resolution` | — | `"Auto"` | not stored | `"Auto"` or harmonics per axis (PC3D: 10, 20, 40) ({ref}`resolution-rule`) |
| `convergence` | — | 0.001 | not stored | relative convergence goal ({ref}`convergence-test`) |
| `iv_type` | text | `"Light IV"` | `Dashboard.IVtype` | `"Light IV"`, `"Dark IV"`, `"Pseudo IV"`, `"SunsVoc"`: default type of {meth}`~picaflor.simulate.Simulation.iv` |
| `iv_increments` | — | 8 | `Dashboard.IVincrements` | number of sweep points (≥ 2) |
| `dark_iv_max` | V | 0.8 | `Dashboard.DarkIVmax` | top contact voltage of a dark I–V |
| `eqe_fast` | text | `"Accurate"` | `Dashboard.EQEfast` | `"Accurate"` or `"Fast"` (informational; call the method you want) |
| `eqe_side` | text | `"Front"` | `Dashboard.EQEside` | `"Front"` or `"Rear"` |
| `eqe_min_lambda`, `eqe_max_lambda` | nm | 300, 1200 | `Dashboard.EQEminLambda`, `…MaxLambda` | EQE wavelength range |
| `eqe_steps` | — | 18 | `Dashboard.EQEstepsLambda` | number of steps (points = steps + 1) |
| `eqe_bias` | suns | 0.35 | `Dashboard.EQEbias` | light bias of the accurate EQE (0 = none) |

## Bulk defects

| field | unit | default | file key | meaning |
|---|---|---|---|---|
| `enable_defects` | text × 3 | all `"Disable"` | `Recombination.EnableDefects` | `"Enable"`/`"Disable"` for (point, line, plane) |
| `defect_position` | % × 9 | ((50, 50, 50), (50, 100, 50), (50, 100, 100)) | `Recombination.DefectPosition` | [type][x, y, z] in % of W, L (from y = L) and H ({doc}`../modelling/defects`) |
| `defect_io` | A, A/cm, A/cm² | (10⁻⁹, 10⁻⁸, 10⁻⁷) | `Recombination.DefectIo` | saturation currents |
| `defect_n` | — | (2, 2, 2) | `Recombination.DefectN` | ideality factors |
| `defect_damping` | — | (0.5, 0.5, 0.5) | not stored | under-relaxation of the defect rates |
| `line_defect_direction` | text | `"Face"` | `Recombination.LineDefectDirection` | `"Side"` (x), `"Face"` (y), `"Top"` (z) |
| `plane_defect_direction` | text | `"Side"` | `Recombination.PlaneDefectDirection` | normal: `"Side"` (x), `"Face"` (y), `"Top"` (z) |

## Models sheet

| field | unit | default | file key | meaning |
|---|---|---|---|---|
| `enable_temperature_model` | text | `"Disable"` | `Models.EnableTemperature` | `"Enable"` makes {meth}`~picaflor.device.PC3DDevice.with_temperature` apply the temperature model ({ref}`temperature-model`) |
| `temp_ni_model` | (K, cm⁻³) × 3 | ((200, 4.7e4), (300, 1e10), (400, 5.6e12)) | `Models.IntrinsicTemperatureModel` | points of the ln ni(1/T) parabola |
| `temp_optics_model` | meV/K, K | (0.473, 636) | `Models.OpticsTemperatureModel` | Varshni β and γ for the band-gap shift of α |
| `temp_exponent` | — | 1 | `Models.TemperatureExponent` | τ ∝ (T/T0)^exponent |
| `temp_surface_model` | — | (2, 1, 0) | `Models.SurfaceTemperatureModel` | J01, J02, Gsh ∝ ni^x |
| `enable_doping_model` | text | `"Disable"` | `Models.EnableDoping` | `"Enable"` makes {meth}`~picaflor.device.PC3DDevice.with_doping` apply the doping model ({ref}`doping-model`) |
| `doping_bulk_model` | cm⁻³, — | (5e15, −0.8) | `Models.BulkDopingModel` | onset and exponent of τ(N) |
| `doping_surface_model` | cm⁻³, — | (9e15, 0.75) | `Models.SurfaceDopingModel` | $N_\mathrm{ref}$ and α of J01(N) for undiffused surfaces |

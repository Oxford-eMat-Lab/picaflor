# Surface parameters

A surface is a {class}`picaflor.device.SurfaceSpec`: a layout of 5 columns (x) by 5 rows (y) and nine 5 × 5 tables, one
value per region. Tables are NumPy arrays indexed `[row, column]`. In a 2D layout only row 1 (`[0, :]`) is read.

## Layout

| field | unit | meaning |
|---|---|---|
| `col_widths` | per `col_units` | widths of columns 1–5, from x = 0 |
| `col_units` | text × 5 | `"%"` of W, `"mm"`, or `"fit mm"` (shares the width left by the other columns equally) |
| `row_lengths` | per `row_units` | lengths of rows 1–5, from y = 0 |
| `row_units` | text × 5 | `"%"` of L, `"mm"`, or `"fit mm"` |

If the widths do not fill W, column 5 extends to x = W; anything beyond W is ignored (likewise for rows and L). Front
and rear layouts are independent.

## Tables

| field | file key (front) | unit | allowed values | meaning |
|---|---|---|---|---|
| `contact` | `Device.FrontContacts` | mΩ·cm² | ≥ 0; 0 = no contact | contact resistivity ρc; > 0 makes the region a contact; $G_c$ = 1000/ρc S/cm² |
| `sheet_rho` | `Device.FrontSheetRho` | Ω/sq | any; sign = layer type, 0 = no layer | signed sheet resistance: > 0 p-type layer (holes), < 0 n-type layer (electrons), 0 no layer |
| `trans` | `Device.FrontTransmission` | % | 0–100 (0 for opaque metal) | transmission of incident light into the wafer, before the spectral factor |
| `haze` | `Device.FrontHaze` | % | 0–100 | diffuse (Lambertian) fraction of transmitted and internally reflected light |
| `spec_ref` | `Device.FrontSpecularReflectance` | % | 0–100 | internal reflectance for specular light |
| `diff_ref` | `Device.FrontDiffuseReflectance` | % | 0–100 | internal reflectance for diffuse light |
| `jo1` | `Recombination.FrontJo1` | fA/cm² | ≥ 0 | J01, ideality-1 recombination current density of the region |
| `jo2` | `Recombination.FrontJo2` | nA/cm² | ≥ 0 | J02, ideality-2 recombination current density |
| `gsh` | `Recombination.FrontGsh` | mS/cm² | ≥ 0 | shunt conductance through the layer |

The rear uses `Device.Rear…` and `Recombination.Rear…`.

## Use of the values

| quantity | conversion | where |
|---|---|---|
| J01, J02, Gsh | × 10⁻¹⁵, × 10⁻⁹, × 10⁻³ to A/cm², A/cm², S/cm²; area-averaged per node | surface recombination ({doc}`../modelling/boundaries`) |
| sheet resistance | σ = 1/ρsh (S), area-averaged per node; quadrant rules for holes and electrons | lateral transport |
| contact | $G_c$ = 1000/ρc (S/cm²), assigned to electrons or holes by the sign of ρsh | contact inflow |
| optics | × 0.01 | photogeneration ({doc}`../modelling/optics`) |

Contact polarity:

| wafer | ρsh < 0 | ρsh = 0 | ρsh > 0 |
|---|---|---|---|
| p-type | electron contact | hole contact | hole contact |
| n-type | electron contact | electron contact | hole contact |

## Values in the example devices

The example devices give an idea of the inputs for common cell types (`examples/`; the TOPCon and IBC values are
illustrative, not calibrated):

| device | region | J01 (fA/cm²) | ρsh (Ω/sq) | ρc (mΩ·cm²) | trans / haze (%) |
|---|---|---|---|---|---|
| PERC (PC3D example) | front Ag finger | 500 | −70 | 1 | 0 / 80 |
| | front passivated emitter | 100 | −70 | — | 97 / 80 |
| | rear local Al contact | 500 | +100 | 1 | 0 / 80 |
| | rear passivated surface | 20 | 0 | — | 0 / 20 |
| TOPCon | front finger on boron emitter | 600 | +150 | 2 | 0 / 80 |
| | front passivated boron emitter | 10 | +150 | — | 97 / 80 |
| | rear finger on n⁺ poly-Si | 40 | −60 | 2 | 0 / 80 |
| | rear passivated n⁺ poly-Si | 2 | −60 | — | 90 / 20 |
| IBC | rear emitter contact / passivated emitter | 600 / 10 | +100 | 2 / — | 0 |
| | rear BSF contact / passivated BSF | 1000 / 15 | −50 | 2 / — | 0 |
| | rear undiffused gap | 5 | 0 | — | 0 |
| | front surface field | 5 | −200 | — | 98 / 80 |

For measured values, J0 is commonly extracted from lifetime test structures ({ref}`Cuevas 2014 <ref-cuevas2014>`),
sheet resistance from four-point probe and ρc from transfer-length measurements; PC3S computes J01, J02, ρsh and the
spectral transmission of textured surfaces from first principles ({doc}`../modelling/pc3s`).

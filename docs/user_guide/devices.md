# Anatomy of a device

A device is a {class}`~picaflor.device.PC3DDevice`. Its fields mirror the input sheets of PC3D and keep PC3D's units.
This page gives the physical meaning of each group of fields and its use in picaflor. The complete list, with
units, defaults and the matching PC3D file keys, is in {doc}`../reference/device_parameters`.

## The unit cell and its coordinates

PC3D simulates a rectangular box of silicon, the **unit cell**, that repeats across the solar cell.

```text
            y (length L)
           ╱
          ╱────────────────────╮        z = 0   front surface (light usually enters here)
         ╱                    ╱│
        ╱────────────────────╱ │        z = H   rear surface
        │                    │ │
   z    │       bulk         │ ╱        x = 0 and x = W, y = 0 and y = L:
   ↓    │                    │╱         mirror-symmetry planes
        ╰────────────────────╯
        x = 0      x (width W)  x = W
```

- **x** runs across the width W (`width_mm`), **y** along the length L (`length_mm`), and **z** through the thickness
  H (`height_um`) from the front surface (z = 0) to the rear surface (z = H).
- All four side faces are **mirror planes** (coordinates and terms of all solvers: {doc}`../modelling/geometry`): no
  current crosses them. The simulated box is therefore the smallest
  piece from which the whole cell is built by reflection. A finger of width w centred at x = 0 appears in the unit
  cell as a column of width w/2 at x = 0, and its mirror image completes it. The finger pitch is 2W if fingers sit
  only at x = 0, or W if there are half-fingers at both x = 0 and x = W.
- In **2D** the device is uniform along y: the solution varies only in x and z. L does not enter the 2D equations, but
  with `resolution="Auto"` a very short L (or very short rows) can raise the number of harmonics in z, as in PC3D
  ({ref}`resolution-rule`).
- The side faces are mirror planes in the *bulk* only. Edge recombination at the real cell perimeter is not modelled.

:::{admonition} Choosing W
:class: tip
Find the smallest repeating unit of the contact pattern and halve it in each direction where the pattern is
mirror-symmetric. For a front grid with finger pitch p and a uniform rear, W = p/2 and the finger occupies
column 1 with half its width ({ref}`fig-unitcell-to-row`). Notebook 3 ({doc}`../tutorials/index`) works through two
examples.
:::

## Geometry and global parameters

| field | meaning |
|---|---|
| `width_mm`, `length_mm` | W and L of the unit cell, mm |
| `height_um` | wafer thickness H, µm |
| `temperature_c` | temperature, °C. It sets the thermal voltage Vt = kT/q (with Vt = 25.851483 mV at 300 K). Through Vt it also changes the silicon-model diffusivities; everything else changes only if the temperature model is enabled ({doc}`defects_models`). |
| `series_r` | external series resistance Rs, Ω·cm². It is added outside the solved box: $V_\mathrm{terminal}$ = V − J·Rs. It stands for everything the unit cell does not contain: finger and busbar resistance, and current crowding a 2D model cannot see. |
| `enable3d` | `True` for PC3D's *3D layout* (all five rows of each surface table are used), `False` for the *2D layout* (only row 1). |
| `description` | free text |

## The bulk

The wafer is uniformly doped and its properties are the same everywhere.

| field | meaning |
|---|---|
| `doping` | net doping, cm⁻³. **The sign gives the type**: `1e16` is p-type, `-1e16` n-type. |
| `si_diffusivities` | `True`: the electron and hole diffusivities follow from the PC1D silicon mobility model at this doping ({ref}`mobility-model`). `False`: the entered values `dn_entered`, `dp_entered` (cm²/s) are used. |
| `ni` | intrinsic carrier density, cm⁻³. It is an input (PC3D default 8.56 × 10⁹ cm⁻³ at 25 °C); there is no band-gap narrowing model in the bulk. |
| `tau_n_entered`, `tau_n_units` | electron SRH lifetime τn and its unit (`"µs"` or `"ms"`) |
| `tau_p_entered`, `tau_p_units` | hole SRH lifetime τp and its unit |
| `ca` | Auger coefficient, cm⁶/s (one coefficient for both carriers; PC3D default 8.3 × 10⁻³¹) |

Bulk recombination is Shockley–Read–Hall through a single mid-gap level plus Auger recombination; see
{doc}`../modelling/materials`. In low injection the **minority-carrier** lifetime dominates: τn in a p-type wafer, τp
in an n-type wafer. Derived quantities are available as properties:

```python
from picaflor.device import load_pc3d_file
from picaflor import materials as mat

dev = load_pc3d_file("examples/data/PERC 2D.txt")
print(dev.vt, dev.dn, dev.dp)               # V, cm2/s, cm2/s (0.025692..., 28.74, 11.04)
print(dev.tau_n, dev.tau_p)                 # s (1e-4, 1e-3)
e = dev.eq                                  # equilibrium: e.p0, e.n0, e.psi_eq, e.n_min_eq
print(f"{mat.resistivity(dev.dn, dev.dp, e):.3f} ohm cm")                                       # 1.452
print(f"{mat.minority_diffusion_length_um(dev.dn, dev.dp, e, dev.tau_n, dev.tau_p):.0f} um")    # 536
```

## The surfaces

The front (`front`, z = 0) and rear (`rear`, z = H) are each a {class}`~picaflor.device.SurfaceSpec`: a grid of
**5 columns along x by 5 rows along y**. Each of the 25 regions has its own surface properties. Every property is a
5 × 5 array indexed `[row, column]`.

### Layout: column widths and row lengths

```{figure} ../_static/figures/unitcell_domain.svg
:name: fig-unitcell-domain
:alt: Two panels. (a) PC3D's PERC 2D example in x and z, to scale: a box 1 millimetre wide and 180 micrometres thick, the front regions at z equal to 0 with the finger at x equal to 0, the rear regions at z equal to H with contacts at both faces, mirror faces at x equal to 0 and x equal to W. (b) The rear surface table of PC3D's IBC 3D example over x and y, 0.5 by 0.25 millimetres: 25 regions of five columns and five rows, with p-type, n-type and contact regions.
:width: 100%

The surface tables on the unit cell (computed from the example devices). (a) PC3D's PERC 2D example in x and z, to scale:
W = 1 mm, H = 180 µm, the front regions at z = 0 and the rear regions at z = H, mirror faces at x = 0 and x = W. (b) The
rear surface table of PC3D's IBC 3D example in x and y, W = 0.5 mm and L = 0.25 mm: 25 regions of five columns and five rows.
Coordinates and terms: {doc}`../modelling/geometry`.
```

- `col_widths` and `col_units` give the five column widths, starting at x = 0. A width is entered in `"%"` of W, in
  `"mm"`, or as `"fit mm"`. All `"fit mm"` columns share equally whatever width the other columns leave. The same rule
  applies to `row_lengths` and `row_units` along y.
- The front and rear have independent layouts: front column 2 has nothing to do with rear column 2.
- In a 2D layout only row 1 is used, and the row lengths do not matter.
- A region may have zero width; it then does not exist.

### Electrical properties of a region

Each region is a **conductive boundary**: a thin layer (diffusion, passivation stack, metal contact) that is not
resolved inside the simulation but described by lumped parameters ({doc}`../modelling/boundaries`).

| table | unit | meaning |
|---|---|---|
| `jo1` | fA/cm² | J01, the recombination current density of the layer with ideality 1: R = J01/q·(np/ni² − 1) evaluated with the carrier densities at the edge of the bulk. This is the usual "J0" of a diffused or passivated surface. |
| `jo2` | nA/cm² | J02, an ideality-2 recombination term: R = J02/q·(exp(V/2Vt) − 1). Typically non-zero only at junction edges, damaged regions or under metal. |
| `gsh` | mS/cm² | Gsh, a shunt conductance through the layer: R = Gsh·V/q. |
| `sheet_rho` | Ω/sq | Sheet resistance of the layer, **signed**: positive for a p-type layer (it conducts holes laterally), negative for an n-type layer (it conducts electrons), 0 for no conductive layer (a passivated, undiffused surface). |
| `contact` | mΩ·cm² | Contact resistivity ρc of a metal contact on this region. 0 means no metal. |

Here V is the local quasi-Fermi-level splitting at the surface, V = Vt·ln(np/ni²).

### Carrier collected by a contact

A metal contact extracts one carrier type. PC3D decides which from the sign of the region's sheet resistance:

| wafer | `sheet_rho` < 0 (n-type layer) | `sheet_rho` = 0 (no layer) | `sheet_rho` > 0 (p-type layer) |
|---|---|---|---|
| p-type | electrons | holes | holes |
| n-type | electrons | electrons | holes |

A contact on an undiffused region therefore contacts the wafer's majority carrier, as an ohmic contact to the base.
A working cell needs at least one electron contact and one hole contact; they are the two terminals of the cell.
Contacts are ideal equipotentials: the metal itself has no resistance in the model (its resistance belongs in
`series_r`), unless a resistive metal is set ({ref}`unit-cell-metal`).

### Optical properties of a region

| table | unit | meaning |
|---|---|---|
| `trans` | % | Transmission of incident light into the wafer through this region. 0 for an opaque metal finger. |
| `haze` | % | Fraction of the transmitted (and of the internally reflected) light that is **diffuse** (Lambertian), the rest being **specular**. Textured surfaces have high haze (e.g. 80 %), planar surfaces low haze. |
| `spec_ref` | % | Internal reflectance for specular light arriving at the surface from inside the wafer. |
| `diff_ref` | % | Internal reflectance for diffuse light arriving from inside. |

The area transmission `trans` is multiplied by the wavelength-dependent **spectral transmission table**
`spectral` (19 rows: wavelength in nm, front %, rear %). The table describes the anti-reflection coating and, in
practice, also lumps in parasitic absorption in the surface layers, which the conductive boundaries do not otherwise
model. {doc}`../modelling/optics` covers the conversion of these numbers into a generation profile.

### From the table to the nodes

The solver works on a grid of nodes, not on regions. Each surface node takes the **area average** of the region
values over the area it represents, sampled on a 10 × 10 sub-grid, so a node on the boundary between a contact and a
passivated region gets a weighted mixture. Two consequences:

- Sheet resistances are averaged as **conductances** (1/ρsh), not resistances.
- A region much narrower than the node spacing is smeared out. Make sure the resolution resolves your smallest
  feature, or check that the results do not change with resolution ({doc}`simulations`).

:::{tip}
**More than 5 × 5 regions, or circles?** picaflor 1.0 can replace a surface's table with a general layout of any number
of rectangles and circles (`front_layout`, `rear_layout`), for IBC cells, point contacts or selective emitters. See
{doc}`../modelling/layouts` and example notebook 4.
:::

## Optics tables and illumination

| field | meaning |
|---|---|
| `spectrum` | the spectrum table, rows of 4 columns: wavelength (nm), power in that wavelength bin (W/m²), absorption coefficient of silicon α (cm⁻¹), optical-filter transmission (%). PC3D's files hold 60 rows (unused rows 0). The default is PC3D's AM1.5G table (1000 W/m² in 59 bins) with its silicon absorption data ({mod}`picaflor.data`); other spectra below. |
| `incident_power` | the power of the light the table was cut from, W/m² of one sun, to which the efficiency is referred; None (PC3D's rule): the sum of the table's power column. Set by `with_spectrum`. |
| `spectral` | spectral transmission of the front and rear surfaces (see above) |
| `illumination` | an {class}`~picaflor.device.Illumination`: the light (`spectrum_select`), its intensity (`front_suns`, `rear_suns`, `front_power`, `rear_power`, `mono_lambda`), the optical filter and the spatial shape on each side ({class}`~picaflor.device.Shape`) |

Light can enter from the front, the rear or both (bifacial). Its shape on each side can be uniform, a Gaussian spot
(on the surface or buried inside the wafer) or a line. See {ref}`illumination-shapes`.

(spectra-ug)=
### Spectra

{meth}`~picaflor.device.PC3DDevice.with_spectrum` gives a device another spectrum table. With the name of a standard
spectrum, `"AM1.5G"`, `"AM1.5D"` or `"extraterrestrial"` (ASTM G173-03, {doc}`../modelling/spectra`), and a bin width
it builds the table in bins of that width, from 300 to 1200 nm unless `lambda_min` and `lambda_max` say otherwise;
without a width each row of the device's own table takes the standard spectrum's power in its bin. The global spectrum
is used at 1000 W/m² and the direct one at 900 W/m². Any other spectral irradiance becomes a table with
{func}`picaflor.data.spectrum_table`.

```python
from picaflor import spectra

std = dev.with_spectrum("AM1.5G", step=5)                # 5 nm bins from 300 to 1200 nm
print(len(std.spectrum), f"rows, {std.spectrum[:, 1].sum():.2f} W/m2 in the table; "
      f"incident power {std.incident_power:.2f} W/m2")
```

```text
180 rows, 835.78 W/m2 in the table; incident power 1000.00 W/m2
```

The table holds the light from 300 to 1200 nm; the device carries the power of the whole spectrum as `incident_power`,
and the efficiency is referred to it ({doc}`../modelling/spectra`). A table of one's own that covers part of its light
takes its power as `with_spectrum(table, incident_power=…)`. Device files keep the table, every row, and its incident
power.

## Run settings

These correspond to the Dashboard of PC3D and are read by the macros:

| field | meaning |
|---|---|
| `resolution` | `"Auto"` or a fixed number of harmonics per axis (10, 20 or 40) |
| `convergence` | relative convergence goal of the solver, default 10⁻³ |
| `iv_type`, `iv_increments`, `dark_iv_max` | default I–V type, number of points, and the top voltage of a dark I–V |
| `eqe_fast`, `eqe_side`, `eqe_min_lambda`, `eqe_max_lambda`, `eqe_steps`, `eqe_bias` | EQE method, illuminated side, wavelength range, steps and light bias |

## Bulk defects and the Models sheet

Bulk defects (a point, a line and a plane of extra recombination inside the wafer), the temperature model, the doping
model and the optical filter are described in {doc}`defects_models`.

## 2D and 3D layouts

`enable3d = False` (*2D layout*) uses row 1 of every surface table: the surfaces vary only along x. With
`enable3d = True` (*3D layout*) all five rows are used. Even then, picaflor (like PC3D) only runs the 3D solver if the
tables actually vary between rows, or the illumination or a defect varies along y. A *3D layout* with identical rows
therefore still runs in 2D.

{meth}`~picaflor.device.PC3DDevice.expand_3d` switches a 2D device to the 3D layout by copying row 1 into rows 2–5, the
same as selecting *3D layout* in PC3D. You can then edit individual rows.

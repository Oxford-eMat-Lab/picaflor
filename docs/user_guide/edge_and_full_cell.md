# Edge cell and full cell

The edge cell ({mod}`picaflor.edge`) gives the current that a cut face adds to, or removes from, a cell as a table
I_e(V, s) in A per cm of edge. The full-cell integrator ({mod}`picaflor.fullcell`, {mod}`picaflor.fullcell_workflow`) places
that table, a unit-cell table and the metallisation geometry (fingers, busbars, sheets, outline) on one lattice and
solves the resulting node network. The equations and algorithms are in {doc}`../modelling/edge_and_full_cell_equations`;
the overview and the checks are in {doc}`../modelling/edge_and_full_cell`. The grid-network class `FullCell`
({doc}`extensions`, {doc}`../modelling/network`) remains for the rectangular finger-and-busbar pattern with a diode edge.

All examples below use the PERC 2D device of `examples/data` with a uniform generation of 40 mA/cm², the unit cell of
notebook 16. The values are illustrative inputs; the numbers printed in the text were obtained at the coarse settings
named in each example (mesh level 0, two periods) and are for reading the behaviour, not for quoting as a
result.

```python
import dataclasses
import numpy as np
from picaflor.device import load_pc3d_file
from picaflor.generation import UserGeneration

Q = 1.6021773e-19
dev = load_pc3d_file("examples/data/PERC 2D.txt")
G = 0.040 / (Q * dev.height)                  # cm^-3 s^-1: 40 mA/cm² over the wafer thickness
dev = dataclasses.replace(dev, series_r=0.0,
                          user_generation=UserGeneration.uniform(G, dev.height_um)).fitted()
```

## Inputs

- **Device.** A picaflor 2D device and a uniform generation `gen` (cm⁻³ s⁻¹ at one sun) that the edge cell uses in place of
  the optical model. The edge cell takes the device's `Physics`, its 2D surface layouts and its line and plane defects
  (after 2.3.0, see "Physics options and layouts" below). It refuses the options that have no cross-section equivalent. A 3D
  device has its own strip ({mod}`picaflor.edge3d`, see "Edge table of a 3D cell" below), which takes the same and in
  addition surface layouts that depend on y, circles and point defects.
- **Series resistance.** `series_r = 0`. The geometry supplies the lateral resistance; a table that already contains a
  series resistance would count it twice. `UnitCellTable.from_simulation` raises an error for `series_r` other than 0, and `fullcell.build` warns
  (`UserWarning`, the run continues) when it is given a table that carries a series resistance. The edge code does not check it: set
  it yourself.
- **Wall.** The cut face, `Wall(kind="srh", s=...)`, `Wall(kind="j0", j01=..., j02=...)` or `Wall(kind="mirror")`, with an
  optional damage strip (`damage_width`, `damage_tau`). The values are inputs; see "Wall parameters" below.
- **Side of the cut.** The strip starts with the unit cell as it is (`Wall.flip = False`): for a device with its finger at
  x = 0, as in PC3D's examples, the wall runs through the middle of a finger. `Wall(..., flip=True)` starts with the
  mirrored unit cell, so the wall is at the middle of a gap, half a pitch from the first finger, which is where a full-cell
  lattice puts its outline ({doc}`../modelling/geometry`, {ref}`fig-edge-strip-2d`). Nothing links the two: choose the side
  that the real cut has. `fullcell_workflow.wall_cut(dev, wall)` returns `"finger"`, `"gap"` or None (cannot tell), and
  `full_cell` warns (`EdgeCutWarning`, naming `flip=True`) when the table it builds cuts through a finger.
- **Voltage and illumination grid.** The first illumination level of a table is the dark one when it is 0. Tables are
  interpolated by PCHIP in voltage and linearly in the illumination, so the grid must be fine where the current
  changes quickly (the examples use 25 mV) and must include every illumination level that the cell uses.

## Edge table

```python
from picaflor.edge import Wall, edge_table_from_device

volts = np.round(np.arange(0.0, 0.75 + 1e-9, 0.025), 4)
et = edge_table_from_device(dev, Wall(kind="srh", s=100.0), volts, suns=(0.0, 1.0),
                            n_periods=2, level=0, gen=G)
print(et(0.0, 1.0), et(0.6, 0.0))      # I_e (A per cm of edge) at short circuit under light, and dark at 0.6 V
```

For this input the output is about −1.2 × 10⁻⁵ and −2.3 × 10⁻⁵ A per cm of edge: negative, so the edge loses current.
The table of 31 voltages and 2 levels took 7 s at these settings; the settings of notebook 16 (`n_periods=4`,
`level=1`) take about 75 s for a table of that size in the cloud workspace.

`n_periods` is the number of mirror-tiled periods of the layout between the wall and the far mirror, and `level` the
mesh refinement (each level doubles the cells in x and in z). The keyword arguments `dx_target` (target cell width in x, default W/12 cm), `nz` (cells in z at level 0,
default 24), `beta_x` and `beta_z` (grading strengths) pass to the edge cell.

### Table use

`et(v, s)` returns I_e for arrays of voltage at one illumination `s`; `et.i_and_di(v, s)` returns the derivative too.
A table with one illumination level is used for every `s`. Outside the grid the table extrapolates, so keep the grid
beyond the voltages that the cell reaches (up to the open-circuit voltage and, for a series-resistance study, above).
The grid may start below 0 V: the edge cells solve in reverse bias ({doc}`../modelling/reverse_bias`).

### Dark diode fit

```python
j0e, ne, residual = et.fit_dark(0.35, 0.55)
```

`fit_dark` fits ln|I_e| of the first illumination level as a straight line in V, which gives J0e in A per cm of edge
and an ideality factor n_e, and returns the largest relative residual of the fit. The fit is a summary of the table,
not an input of the full cell, which uses the table itself. It describes the table only where the dark edge current is a
single exponential. For the table above (S = 100 cm/s, 25 mV grid):

| fit range (V) | J0e (A/cm) | n_e | residual |
|---|---|---|---|
| 0.35 to 0.55 | 1.8 × 10⁻¹⁵ | 1.001 | 0.010 |
| 0.4 to 0.65 | 2.8 × 10⁻¹⁵ | 1.024 | 0.21 |
| 0.4 to 0.7 (the default) | 6.3 × 10⁻¹⁵ | 1.071 | 0.83 |

A residual of order one means that the table is not a single diode over the range: the slope of ln|I_e| changes above
about 0.55 V in this example. Check the residual, choose a range that the table follows, and state the range with the
fitted values. The voltage grid also limits the fit: with a 50 mV grid the same range 0.35 to 0.55 V gave a residual of
0.058.

`fit_dark_window` chooses the range itself:

```python
j0e, ne, residual, (v_lo, v_hi) = et.fit_dark_window(width=0.2)
```

It fits the dark row on every window of `width` V that starts at a table voltage above 0 and ends inside the table, at the
table's own voltages, and returns the fit of the window with the smallest residual and the window. The model keeps the −1
of the diode law, so the low-voltage nodes can be used. For the table above the window is 0.025 to 0.225 V, with
J0e = 1.8 × 10⁻¹⁵ A/cm, n_e = 1.000 and a residual of 2.8 × 10⁻⁷. A window needs at least four nodes (`min_points`) and a dark
current that is a loss at every node; `ValueError` is raised if no window qualifies. State the window with the values:
a fit of the best window is a statement about that window only.

## Edge table of a 3D cell

A device whose surfaces depend on x and on y (rear point contacts, interdigitated back contacts) takes the same function.
It dispatches to the 3D strip of {mod}`picaflor.edge3d`, with the wall at x = 0, one period of the unit cell along the edge and
the wafer in z. The example is the IBC 3D device of `examples/data` with a uniform generation of 40 mA/cm² (illustrative
inputs):

```python
dev3 = load_pc3d_file("examples/data/IBC 3D.txt")
G3 = 0.040 / (Q * dev3.height)
dev3 = dataclasses.replace(dev3, series_r=0.0,
                           user_generation=UserGeneration.uniform(G3, dev3.height_um)).fitted()

et3 = edge_table_from_device(dev3, Wall(kind="srh", s=100.0), (0.0, 0.6), suns=(0.0, 1.0),
                             n_periods=2, level=0, gen=G3, v_step=0.3)
print(et3.v, et3(0.0, 1.0), et3(0.6, 0.0))
```

The table has the voltage nodes 0, 0.3 and 0.6 V, and the output is about −2.6 × 10⁻⁵ A per cm of edge at short circuit
under light and −9.5 × 10⁻⁵ at 0.6 V in the dark. This table of 3 nodes and 2 levels took 15 s on one core of the cloud
workspace.

- **Defaults.** 4 periods, mesh level 0, 8 cells in z (`nz`), at least 3 cells in y in a row of a surface that holds a
  point contact (`ny_contact`), and voltage nodes 0.025 V apart. The nodes are made from the
  lowest to the highest of `voltages`, both ends included; `v_step` sets the spacing and `v_step=0` takes `voltages` as the nodes.
  The returned table has these nodes, not the given voltages. Each node is solved from the previous one.
- **Edge direction.** `edge_along="y"` (default) is the edge that runs along y, so the strip runs along x. `edge_along="x"` is
  the edge along x, solved on the unit cell with x and y exchanged. For a layout that is not symmetric in x and y the two
  tables differ. The full cell takes one table for every side of the outline.
- **Errors of the defaults.** Against mesh level 1 (S = 1000 cm/s, 0 to 0.65 V, dark and one sun), the default table of a
  cell with rear points of 6 % × 10 % differed by up to 1.9 % up to 0.6 V and 3.5 % at 0.65 V, that of IBC 3D by up to
  1.1 %; `nz=12` gives 1.4 %, 2.8 % and 0.6 % at 2.5 times the time. 4 periods against 8 differ by at most 0.08 %. Between the
  nodes the interpolation adds at most 0.31 % at 0.54, 0.615 and 0.665 V; nodes 0.05 V apart gave up to about 3 % where the
  edge current bends (near 0.54 V). A smaller `v_step` reduces it.
- **Run time.** A table with the defaults, 31 voltage nodes, dark and one sun, took 316 s on one core of the cloud
  workspace for IBC 3D; the table of 16 nodes of notebook 16 took 318 s. Refining the mesh costs much more: see {doc}`../modelling/edge3d`.
- **What the strip takes.** The device's `Physics` (the models add 3 to 9 % to the time of a table), surface layouts with
  rectangles and circles (`front_layout`, `rear_layout`), point, line and plane defects (a defect multiplies the time of a
  table by about 4.6), the damage strip of the wall and an edge zone (`zone=...`, uniform along the edge), as the 2D cell
  takes them ({doc}`../modelling/edge3d`).
- **Refused.** `tls_*`, an MS minority path, `skin_rv_*` and `metal_*`, as in 2D, with a message that names the option
  ({ref}`L40 <limit-l40>`). `edge_along="x"` for a 2D device is refused: use `EdgeDevice.perpendicular()` there.
- **Small contacts.** Very small rear contacts do not converge at V = 0 under light at the default meshes (in the measured
  cell, points of 2 % to 4 % of W × 2 % of L failed and points of 2 % × 3 % or 6 % × 2 % solved; round contacts in the
  corner of a 1 mm cell solved from a radius of 60 µm and failed at 50 µm and below); try one solve at 0 V before
  building a table ({ref}`L41 <limit-l41>`).

## Wall parameters

The package computes no wall parameter; each is an input that the user supplies from a measurement, a fit or a
stated assumption. A value taken from the literature must be read in the source, with its measurement conditions
(material, passivation, cutting and treatment of the edge), and cited with the result.

**Recombination velocity S** (`Wall(kind="srh", s=S)`, cm/s). Mid-gap level, equal for both carriers, per area of wall:
$R_w = S\,(pn - n_i^2)/(p + n + 2n_i)$. The loss grows in proportion to S for small S and saturates when S exceeds
about D/L, the diffusion velocity of the bulk (D the minority-carrier diffusivity, L the diffusion length). For this
device D/L is 540 cm/s (D = 28.7 cm²/s, L = 536 µm at low injection). Scan of the edge current at S, one sun and
0 V, and dark at 0.6 V (mesh level 0, two periods):

| S (cm/s) | I_e, 1 sun, 0 V (A/cm) | I_e, dark, 0.6 V (A/cm) |
|---|---|---|
| 1 | −1.2 × 10⁻⁷ | −2.4 × 10⁻⁷ |
| 10 | −1.2 × 10⁻⁶ | −2.4 × 10⁻⁶ |
| 100 | −1.2 × 10⁻⁵ | −2.3 × 10⁻⁵ |
| 1000 | −8.9 × 10⁻⁵ | −1.8 × 10⁻⁴ |
| 10⁴ | −2.6 × 10⁻⁴ | −6.3 × 10⁻⁴ |
| 10⁵ | −3.3 × 10⁻⁴ | −1.0 × 10⁻³ |

The current at 0 V under light rises by the factors 9.97, 9.68 and 7.6 for the successive decades of S from 1 to
1000 cm/s (proportionality would give 10), by 2.9 from 10³ to 10⁴ cm/s and by 1.25 from 10⁴ to 10⁵ cm/s.

**J0 law** (`Wall(kind="j0", j01=..., j02=...)`, A per cm² of wall). The recombination rate is
$R_w = (J_{01}/q)(pn/n_i^2 - 1) + (J_{02}/q)(e^{V_\mathrm{loc}/2V_t} - 1)$. In low injection it coincides with the
recombination-velocity law for $J_{01} = q S n_i^2/(p_0 + n_0 + 2n_i)$. For S = 100 cm/s this is
1.17 × 10⁻¹³ A/cm², and the two laws gave edge currents that differ by 1.0 % at short circuit under light and by 1.7 %
dark at 0.6 V. A $J_{02}$ term has no recombination-velocity counterpart.

**Damage strip** (`damage_width` in cm, `damage_tau` in s). A strip of that width at the wall, through the full
thickness, whose SRH lifetime is `damage_tau`; Auger recombination and the surfaces are unchanged. A positive width
needs a positive lifetime. Scan with S = 100 cm/s (same conditions):

| width (µm) | lifetime (s) | I_e, 1 sun, 0 V (A/cm) | I_e, dark, 0.6 V (A/cm) |
|---|---|---|---|
| none | none | −1.2 × 10⁻⁵ | −2.3 × 10⁻⁵ |
| 5 | 10⁻⁸ | −3.3 × 10⁻⁴ | −1.0 × 10⁻³ |
| 20 | 10⁻⁸ | −3.8 × 10⁻⁴ | −1.8 × 10⁻³ |
| 100 | 10⁻⁸ | −6.7 × 10⁻⁴ | −4.6 × 10⁻³ |
| 20 | 10⁻⁷ | −3.3 × 10⁻⁴ | −9.0 × 10⁻⁴ |
| 20 | 10⁻⁶ | −1.5 × 10⁻⁴ | −3.1 × 10⁻⁴ |

A measured edge current can be reproduced by more than one combination of S and a damage strip, so the parameters are
not unique. Measurements at several voltages and illumination levels, and on cells of different perimeter to area
ratio, restrict the choice; the choice stays with the user.

The damage exists only at the cut face; interior damage is not modelled.

## Physics options and layouts

After version 2.3.0 the edge cell uses the models that the device selects in `Physics`: radiative recombination, the
Auger models, Klaassen mobility, Schenk band-gap narrowing, the n_i models, the skin options (`skin_nieff`, J01 tables,
surface SRH, fixed charge), MIS and MS contacts without a minority path, the contact vertical resistance, extra SRH levels,
the B–O defect and the bulk lifetime table. The models are those of the unit-cell solvers, so the edge current and the
unit-cell current use the same equations. With `Physics()` the numbers are the same as in version 2.3.0.

A device with 2D surface layouts (stripes and halos that depend on x only) gives its regions to the edge cell. A layout that
depends on y or contains a circle is a 3D case: `edge_table_from_device` passes it to the 3D strip.

The line along y and the planes with normal x or z that a 2D device carries are taken as picaflor's own solver realises them at
the device's resolution: on the boxes of the solver's nodes, spread over the edge cell's mesh by the overlap with those boxes,
so that the unit-cell table and the edge table describe the same defect. The edge cells converge with every defect strength
up to the engine's defaults, also where the unit cell's dark I–V does not ({ref}`L9 <limit-l9>`).

These options raise `NotImplementedError` with a message that names the option: `tls_*` (the thin-layer stack), `ms_*` with
a minority path ($A^*_\mathrm{min} > 0$), `skin_rv_*` and `metal_*` (the resistive networks); the message ends with the
sentence on limitation L39. `EdgeDevice.from_pc3d` raises `ValueError` for a 3D device; `edge_table_from_device` takes it
(see "Edge table of a 3D cell").

```python
from picaflor.physics import Physics

dev_m = dataclasses.replace(dev, physics=Physics.modern()).fitted()
et_m = edge_table_from_device(dev_m, Wall(kind="srh", s=100.0), volts, suns=(0.0, 1.0),
                              n_periods=2, level=0, gen=G)
```

## Edge zone

The edge zone describes the strip between the cut face and the first full unit cell: a frame or closing finger, an
unmetallised margin or a region without the emitter. Without a zone the edge table assumes that the unit cell continues up
to the wall.

```python
from picaflor.edge import EdgeZone, ZoneColumn

zone = EdgeZone(
    front=[ZoneColumn(0.3, "mm", contact=1.0, jo1=500.0, transmission=0.9),   # a frame under the front metal
           ZoneColumn(0.2, "mm", jo1=50.0)],                                  # then a bare margin
    rear=[ZoneColumn(0.5, "mm", jo1=500.0)],
)
et_z = edge_table_from_device(dev, Wall(kind="srh", s=100.0), volts, suns=(0.0, 1.0),
                              n_periods=2, level=0, gen=G, zone=zone)
```

The columns are listed from the wall inwards. The front and the rear lists add to the same width, 0.5 mm here. The inputs
are illustrative. The fields of a `ZoneColumn` are in the units of the unit cell's own columns:

| field | meaning |
|---|---|
| `width`, `unit` | width, in `"mm"` or in `"%"` of the unit-cell period W |
| `contact` | contact resistivity (mΩ·cm²); 0 is no contact |
| `sheet_rho` | sheet resistance (Ω/sq); positive for a p-type layer, negative for an n-type layer, 0 for none |
| `jo1`, `jo2`, `gsh` | J01 (fA/cm²), J02 (nA/cm²) and Gsh (mS/cm²) of the column |
| `transmission` | fraction of the one-sun generation that reaches the column, 0 to 1; front columns only |

`EdgeZone(front, rear, tau=None)` takes an optional bulk lifetime `tau` (s, both carriers) for the zone. It replaces the damage
strip of the wall for that width, so `tau` together with `Wall.damage_width` raises an error. A zone of width 0 is no zone.

The table with a zone is the loss against the same area of unit cell: the current of the wall strip with the zone, less the
current of the mirror strip scaled to the same area. A mirror strip carries exactly n times the current of one period, so
the scaling adds no error. A 3D device takes the zone in the same way, uniform along the edge.

**Who holds what.** The network keeps the resistance and the position of a frame line. The edge table keeps the contact, the
recombination, the sheet and the shading of the frame at the edge. A line that the zone describes has `in_edge_zone=True`: it
keeps its resistance in the network and adds no shading, so the shading is counted once, in the `transmission` of the zone.
A frame line without the flag keeps its own shading; set the flag, or `shade_width=0`, on one of the two.

## Mesh and strip length

Mesh level and strip length are the user's choice. Check both:

```python
from picaflor.edge import EdgeDevice, edge_current, richardson

ed = EdgeDevice.from_pc3d(dev, gen=G)
vals = [edge_current(ed, Wall(kind="srh", s=100.0), 0.55, 1.0, n_periods=2, level=l) for l in (0, 1, 2)]
ext, order, diff = richardson(vals)
```

At 0.55 V and one sun the three levels gave −1.6395 × 10⁻⁵, −1.6384 × 10⁻⁵ and −1.6379 × 10⁻⁵ A/cm, an observed order of
1.3 and an extrapolated value of −1.6376 × 10⁻⁵ A/cm: level 0 is 0.1 % from the extrapolated value here. The difference
of the two finest levels is the error estimate that `richardson` returns. `edge_table_from_device` computes one level.

The strip must be longer than the length over which the edge acts, of the order of a few diffusion lengths. Section 2
of notebook 16 shows the error of the table against the strip width in units of L (8.05 × 10⁻³ % at 3.73 L down to
5.5 × 10⁻¹² % at 44.8 L, for L = 536 µm). The package does not extend the strip itself: increase `n_periods` until the
table no longer changes.

## Orientation

The default table is for an edge parallel to the lines of the layout (the fingers), which is exact for the 2D cell.
The full cell takes one table for every side of the outline. For an edge across the lines, build the table from the
area-averaged surfaces:

```python
from picaflor.edge import EdgeTable

perp = EdgeDevice.from_pc3d(dev, gen=G).perpendicular()
wall = Wall(kind="srh", s=100.0)
et_perp = EdgeTable(volts, (0.0, 1.0),
                    np.array([[edge_current(perp, wall, v, s, n_periods=2, level=0) for v in volts]
                              for s in (0.0, 1.0)]))
```

This table is an approximation. The edge loss of the perpendicular table was 9.7 % larger than that of the parallel
table at short circuit under light and 6.9 % larger dark at 0.6 V; the recorded estimate over PERC 2D and TOPCon 2D at
S = 10 and 1000 cm/s is at most 10 % with a median of 2 %. A 3D device has no such approximation: `edge_along` selects the
direction and both are solved on the full layout.

## Full-cell case

A case is a `FullCellCase`: an outline, a lattice of `nx` × `ny` lattice cells and lists of lines, sheets, pads, maps
and an edge law ({ref}`fig-fullcell-lattice`). The cell below is a square of 2 cm with ten fingers and one busbar on the
left edge. The finger pitch is two unit-cell widths, because the PC3D unit cell reaches from the middle of a finger to the
middle of the gap ({ref}`fig-unitcell-to-row`).

```python
from picaflor import fullcell as F

size = 2.0                                  # cm
pitch = 2 * dev.width                       # one finger per two unit-cell widths
nf = int(round(size / pitch))
case = F.FullCellCase(F.Outline(size, size), nf, nf, name="2 cm cell")
for k in range(nf):                         # fingers along x, one lattice row each
    y = (k + 0.5) * size / nf
    case.lines.append(F.Line("finger", 0, y, size, y, w0=40e-4, height=15e-4, rho=3e-6,
                             contact="table", shade_width=0.0))
case.lines.append(F.Line("busbar", 0.0, 0.0, 0.0, size, r_lin=0.02, contact="none",
                         on_boundary=True, feed="start", shade_width=0.0))
```

### Lines

| field | meaning |
|---|---|
| `family` | name of the line type; the loss breakdown lists it |
| `x0, y0, x1, y1` | the ends, along x or along y (cm) |
| `w0`, `w1` | width at the start and, for a tapered line, at the end (cm) |
| `height`, `rho`, `c` | height (cm), resistivity (Ω·cm) and shape factor of the cross-section (resistance per length ρ/(c·w·height)) |
| `r_lin` | resistance per length (Ω/cm), used instead of the cross-section |
| `area` | wire cross-section (cm²), used instead of w and height |
| `contact` | `"table"`: the unit-cell table contains the contact; `"rho_c"`: a link of ρc/(w·length); `"tlm"`: transfer-length contact to the sheet beside the line; `"none"`: no contact |
| `rho_c`, `one_sided` | specific contact resistance (Ω·cm²) and one-sided contact for `"rho_c"` and `"tlm"` |
| `grid` | `"front"`, `"rear"` or, for a back-contact cell, `"rear_p"` and `"rear_n"` |
| `feed`, `r_feed` | the end or ends held at the terminal (`"start"`, `"end"`, `"both"`, `"all"` for a busbar on a column boundary) and the resistance of the feed |
| `shade_width` | width that shades the cell; 0 when the unit-cell table already contains the shading of the line |
| `on_boundary` | a line along y on a column boundary (busbars); it shades half its width on each neighbouring column (after 2.3.0) |
| `in_edge_zone` | the frame line of an edge zone: its shading is in the zone's `transmission`, so the line adds none (after 2.3.0) |

For the fingers of the unit cell, `contact="table"` and `shade_width=0.0` are the right choice when the unit-cell
device has the finger as its contact: the contact resistance and the shading are inside the table, and counting
them again would double them. The metal resistance along the finger is not in the table; the line supplies it.

A busbar is a line with `contact="none"` on a column boundary; a busbarless layout is a wire (`area`) with
`contact="none"` that crosses the fingers; a tapered line has `w1` different from `w0`.

### Sheets, pads, outline, maps

- `Sheet(x0, y0, x1, y1, r_sheet, grid, directions, feed)`: a resistive sheet (TCO, emitter, rear metal) over a
  rectangle, with `directions` `"xy"`, `"x"` or `"y"` and sides (`"left"`, `"right"`, `"bottom"`, `"top"`) held at the terminal.
  Use it only for conduction over more than one pitch; the lateral conduction of one pitch is already in the table.
- `Pad(x, y, grid, terminal)`: a node held at the terminal voltage.
- `Outline(lx, ly, chamfer, polygon)`: a rectangle, a rectangle with cut corners (a pseudo-square wafer) or a polygon.
  A half or segmented cell is a smaller outline with its own lattice and lines; there is no cut object (removed after
  2.3.0; `from_dict` accepts the empty `cuts` list of older files and refuses a non-empty one).
- `Maps(illumination, extra_shading)`: scalars or arrays of shape (`ny`, `nx`) for the illumination in suns and for a
  shading that the table does not contain.
- `x_edges`, `y_edges` of the case give a non-uniform lattice.
- `case.edge`: `EdgeLaw("none")`, `EdgeLaw("diode", j0=..., n=...)` (A per cm of edge) or `EdgeLaw("table")`, with
  `sides` `"all"`, `"x"` or `"y"`. With `"table"` the edge table is passed to the workflow.

## Full-cell run

```python
from picaflor.fullcell_workflow import full_cell

res0 = full_cell(dev, case, volts, suns=(0.0, 1.0))                       # no edge
case_e = dataclasses.replace(case, edge=F.EdgeLaw("table"))
res1 = full_cell(dev, case_e, volts, suns=(0.0, 1.0), wall=Wall(kind="srh", s=100.0),
                 edge_periods=2, edge_level=0, gen=G)
print(res0["iv"]["Pmax"], res1["iv"]["Pmax"])
```

`full_cell` computes the unit-cell table from the device and, if a `wall` is given and no `edge_table`, the edge table;
it builds the network, finds the light I–V and solves at the maximum-power point. The edge elements exist only if the
case's edge law is not `"none"`. A case with `EdgeLaw("table")` and neither a wall nor an edge table runs without an
edge loss and `build` emits a `UserWarning`: give a wall or an edge table. `edge_periods` and `edge_level` default to
None, which takes the defaults of the edge table of the device (4 periods and level 1 for a 2D device; 4 periods, level 0 and
voltage nodes 0.025 V apart for a 3D device). It returns a dictionary with `iv`
(`Isc`, `Voc`, `Vmp`, `Pmax`, `FF`, `Eff`; currents in A, power in W, efficiency in %), `losses`, `solver`, `table` and
`edge_table`. Tables are cached in the process; `cache=False` switches the cache off, and `table=` and `edge_table=`
pass tables made earlier.

For this cell (2 cm, S = 100 cm/s, mesh level 0, two periods, 25 mV grid) the run without the edge gave
Pmax = 80.70 mW and the run with it 80.62 mW, an edge loss of 0.10 % of the maximum power. The runs took 3.4 s and
6.9 s.

### Loss breakdown

```python
lo = res1["losses"]
lo["links"]                 # power dissipated in each family of resistive links (W)
lo["cells"], lo["edge"]     # power of the junction patches and of the edge elements
lo["terminal"], lo["closure"]
```

`links` holds the line families (here `finger` and `busbar`) and, where present, `sheet`, `contact` and `pad`;
`closure` is the terminal power minus (cells + edge − links) and is zero to round-off (−4.6 × 10⁻¹⁶ W here). The
`edge` entry is the power of the edge elements at the maximum-power point. The loss of shading, of the contacts and of the edge are
differences between two runs, which `feature_losses` computes:

```python
from picaflor.fullcell_workflow import feature_losses

fl = feature_losses(case_e, res1["table"], res1["edge_table"])
fl["edge"], fl["shading"], fl["contact"]       # W, positive when the feature loses power
fl["pmax"], fl["pmax_without"]                  # the case as given, and the three runs without a feature
```

The function runs the case as given and three times with one feature switched off, on copies: the shading off (every
line's `shade_width` and `maps.extra_shading` set to 0), the contacts off (every line's `rho_c` set to 0, which covers the
`"rho_c"` and `"tlm"` contacts) and the edge off (`EdgeLaw("none")`). A contact inside the unit-cell table
(`contact="table"`) cannot be switched off this way and is not in the number. For the cell above the edge loss is 0.080 mW
(0.10 % of the maximum power, equal to the difference of the two runs shown earlier); the shading and the contact give 0,
because the lines of this case have `shade_width=0.0` and `contact="table"`.

## Case files

```python
txt = case_e.to_json()
case2 = F.FullCellCase.from_json(txt)
```

`to_dict`, `to_json`, `from_dict` and `from_json` store the lattice, lines, sheets, pads, maps and edge law as
plain numbers and strings (lengths in cm, resistances in Ω, sheet resistances in Ω/sq, resistivities in Ω·cm,
contact resistivities in Ω·cm², currents in A and current densities in A/cm²). Tables are not stored: an
`EdgeLaw("table")` keeps its kind, and the unit-cell table and the edge table are made again or passed to
`full_cell`. The case above, saved and loaded, gave the identical maximum power.

## Other cell types

- `from_fullcell(fc)` converts a `FullCell` of the grid network into a case and its table.
- `ibc_case(lx, ly, n_pairs, nx, r_finger_p, r_finger_n, r_bus_p, r_bus_n, edge)` builds an interdigitated back-contact
  cell: p lines in the even rows, n lines in the odd rows, a busbar of each polarity at the left and right edges. The
  unit-cell table holds the lateral transport between the two lines.
- `finger_unit`, `bus_unit`, `edge_strip` and `opening_rect` build the small units with a uniform current that
  `tools/ga_run.py` compares with the TCO app; they serve for checking a design term by term.

## Checking a result

- **Lattice.** Double `nx` and `ny` (and the number of lines with them) and compare the light I–V; the integrator has
  one node per cell, so a feature narrower than a cell is averaged.
- **Tables.** Refine the voltage grid of the unit-cell and edge tables. A grid of 10 mV in the table of the finger
  design of the checks gave an open-circuit voltage 0.014 mV low, and 1.25 mV removed it.
- **Edge table.** Mesh level and strip length, as above.
- **Closure.** `losses()["closure"]` must be zero to round-off.
- **Series resistance.** The device must have `series_r = 0`.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L39 <limit-l39>`, {ref}`L40 <limit-l40>`, {ref}`L41 <limit-l41>`, {ref}`L45 <limit-l45>`, {ref}`L46 <limit-l46>`, {ref}`L47 <limit-l47>`, {ref}`L48 <limit-l48>`.

- The edge cells (2D and 3D) do not represent `tls_*`, an MS minority path, `skin_rv_*` or `metal_*`. The 3D strip does not
  solve very small rear contacts.
- The table is an infinite-edge value; it is valid for a cell wider than a few diffusion lengths.
- The full cell takes one edge table for the whole outline; an edge across the finger ends is approximate.
- Where an outline has a chamfer or a polygon, the edge length is scaled to the true perimeter, and `sides` "x" or "y" gets its
  share of it (a 4 × 4 cm cell with 1 cm chamfers: 6.828 cm each, 13.657 cm for "all").
- The case does not check that the table excludes what the geometry supplies. The user guarantees the split.
- One unit-cell table serves every patch of a case; a cell made of different devices is not described.

More in {doc}`../limits`.

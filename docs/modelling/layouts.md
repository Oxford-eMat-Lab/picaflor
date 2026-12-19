# Surface layouts

PC3D describes each surface with a table of at most 5 × 5 rectangular regions, set by five column widths and five
row lengths ({doc}`../user_guide/devices`). That covers PERC, TOPCon and simple IBC cells. It does not cover cells with
more structure: an IBC rear with stripes, gaps, halos and contacts; several contact openings per stripe; circular point
contacts; selective emitters with laser lines. picaflor 1.0 replaces the table, when wanted, by a **layout**
({mod}`picaflor.layout`).

## Layouts

A {class}`~picaflor.layout.SurfaceLayout` is a background plus an ordered list of features:

```python
from picaflor.layout import Props, Rect, Circle, SurfaceLayout

emitter = Props(sheet_rho=100.0, jo1=20.0, haze=20.0, spec_ref=90.0, diff_ref=95.0)
contact = Props(contact=1.0, sheet_rho=100.0, jo1=400.0, haze=80.0, spec_ref=70.0, diff_ref=70.0)
rear = SurfaceLayout(background=emitter, features=[Rect(0.0, 0.05, 0.0, 10.0, contact, "line contact"),
                                                    Circle(0.5, 0.5, 0.06, contact, "point contact")])
dev = dataclasses.replace(dev, rear_layout=rear)
```

- {class}`~picaflor.layout.Props` holds PC3D's nine surface properties, in the units of PC3D's tables:
  - `contact`: ρc in mΩ·cm², 0 = no metal;
  - `sheet_rho`: Ω/sq, signed as in PC3D;
  - `trans`, `haze`, `spec_ref`, `diff_ref`: %;
  - `jo1`: fA/cm²; `jo2`: nA/cm²; `gsh`: mS/cm².
- `Rect(x0, x1, y0, y1, props)` (mm) contains the points with x0 < x ≤ x1 and y0 < y ≤ y1. This is PC3D's rule
  for region boundaries (a point on a boundary belongs to the lower region). An edge at 0 or below is open, so x = 0
  is included.
- `Circle(cx, cy, r, props)` (mm) contains the points within r of its centre. A circle centred on a corner or an edge
  of the unit cell is a quarter or half circle in the box, and a full circle once mirrored.
- Later features override earlier ones: list the large regions first and the small ones (halos, contacts) last.
- `PC3DDevice.front_layout` / `rear_layout` replace that surface's table everywhere: in the optics, in the electrical
  solvers, in the Auto resolution and in the 2D/3D decision. A surface without a layout keeps its table.

`SurfaceLayout.from_table(spec, width, length, enable3d)` rewrites a PC3D table as a layout of up to 25 rectangles.

## Mapping onto the nodes

The node values are computed exactly as PC3D maps its tables (`MapSurfaceParameters`). Each node stands for its node
cell of Δx × Δy centred on it (half a node cell at a side face; {doc}`geometry`), sampled on a 10 × 10 sub-grid. Samples outside the unit cell are
reflected back in (mirror symmetry), and the node value is the average of the samples' values. Sheet resistance and
contact resistivity are averaged as conductances ({doc}`boundaries`). Two kernels repeat the arithmetic of the two
mapping routines in picaflor, the vectorised one used by the optics and the 3D solver, and the loop of the 2D solver, so
that a PC3D table expressed as a layout gives **bit-identical** node arrays.

As a result, a feature narrower than a node still contributes its area-weighted J01, J02, Gsh and optical properties:
a 20 µm laser line on a 25 µm grid shares its J0, weighted by area, among the nodes whose cells it overlaps. The nodes cannot represent the current
flow inside a feature narrower than the node spacing, such as the crowding into a narrow contact.

```{figure} ../_static/figures/layout_two_views.svg
:name: fig-layout-two-views
:alt: Three plan views of one rear surface of 0.5 by 0.25 millimetres. (a) The layout: a line contact along y at x equal to 0 and a quarter circle contact at the corner x equal to W, y equal to L. (b) The unit-cell solver: 11 by 11 surface nodes and the contact fraction of each node cell, which blurs the edges of both features over one node cell. (c) The 3D edge strip on one period: 21 by 10 finite-volume cells, with breakpoints at the edges of the line and at the ends and the centre of the circle.
:width: 100%

One illustrative rear layout as the two solvers see it (computed), on the unit cell of PC3D's IBC 3D example,
W = 0.5 mm and L = 0.25 mm. (a) The layout: a line contact along y at x = 0 and a circle centred on the corner (W, L),
a quarter circle in the unit cell. (b) The unit-cell solver at its Auto resolution, 11 × 11 surface nodes: the contact
fraction of each node cell. (c) The 3D edge strip on one period: 21 × 10 finite-volume cells in x and y, with breakpoints at
the rectangle's edges and at the ends and the centre of the circle; a cell that the circle crosses is sampled 16 × 16 times
({doc}`edge3d`).
```

## Resolution and the 2D/3D decision

- **2D or 3D.** A layout whose features do not all span the full length in y requires 3D, like a PC3D table whose rows
  differ in a 3D layout.
- **Auto resolution.** PC3D chooses the harmonics from the narrowest column of its tables, counting the columns at the
  mirror planes twice. With a layout, the narrowest feature along each axis is used the same way (`min_feature`):
  its extent inside the cell, doubled if it touches a mirror plane.

## The layout check

`check_device(dev)` (or `check(layout, ...)` for one face) compares a layout with the node grid that the device's
resolution gives, and returns ranked warnings:

| rank | warning | meaning |
|---|---|---|
| **SERIOUS** | a **contact** narrower than the node spacing (width doubled at a mirror plane) | its current crowding and contact resistance are not resolved; raise the resolution |
| ADVISORY | a region edge between two nodes | the property change is shifted by up to half a node; the area-weighted mapping keeps the region's totals |
| ADVISORY | a non-contact feature narrower than the node spacing | as above |
| ADVISORY | a circle | its edge is drawn on the 10 × 10 sub-grid samples |

`serious(warnings)` filters the serious ones. The check does not change the simulation. It tells you when to check
the result's dependence on resolution, as for any mesh-based simulator.

## Validation

- Every reference case of picaflor 0.2, rewritten as layouts, gives bit-identical results (3 213 values, 0 differences).
- A 36-region 3D IBC unit cell (stripes, 15 halos, 15 point contacts) is mesh-converged in picaflor: from 40 to 80
  harmonics Voc changes by 0.013 mV and FF by 0.006 % absolute.
- A 2D IBC symmetry element, written in Quokka3's simplified 'IBC' syntax, agrees with Quokka3 3.1.2 (free core, three
  meshes): Voc within 0.06 mV, Jsc 0.001 %, FF 0.02 % absolute, efficiency 0.004 % absolute.
- The layout check raises a SERIOUS warning on a deliberately unresolved rear contact and none on the redesigned one.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L24 <limit-l24>`, {ref}`L25 <limit-l25>`.

- Layouts are Python objects and are **not stored in PC3D device files**: `save_pc3d_file` writes the device's
  tables. Keep the script that builds the layouts with the device.
- Features are rectangles and circles; other shapes must be composed from them.
- The unit cell is still a rectangular box with mirror-symmetric side faces.

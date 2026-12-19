(geometry-page)=
# Geometry and meshes

picaflor solves one device in three ways: the unit-cell solver of PC3D on a box between mirror planes, the edge strips on a
strip of that box next to a cut face, and the full-cell network on a lattice of patches. Each has its own coordinates,
its own mesh and its own use of the same words. This page defines them once; the other pages state a convention in one line
and refer here.

## Coordinates

```{figure} ../_static/figures/geometry_axes.svg
:name: fig-geometry-axes
:alt: Three panels. (a) The unit cell in plan view, x across its width W and y along its length L, z into the page from the front, with the finger at x equal to 0 and mirror planes on all four sides. (b) The full cell in plan view with fingers along x, one at the centre of each lattice row of height p, a busbar along y, and one unit cell drawn inside a lattice row with its x along the full cell's y. (c) An edge strip in x and z, the wall at x equal to 0, n_p periods of W and a mirror at the far end.
:width: 100%

The coordinates of the three domains (schematic, not to scale). (a) The unit cell: x across its width W, y along its
length L, z from the front surface into the wafer; its four side faces are mirror planes. (b) The full cell: fingers along
x, one at the centre of each lattice row, so the unit cell's x is the full cell's y. (c) An edge strip: x from the wall at
x = 0 across n_p periods of W to a mirror; z as in the unit cell; the edge runs along y.
```

| domain | x | y | z | code |
|---|---|---|---|---|
| unit cell | across the width W; the first column of a surface table starts at x = 0 | along the length L; the rows of a surface table | from the front (z = 0) to the rear (z = H) | {class}`~picaflor.device.PC3DDevice` |
| 2D edge strip | normal to the wall, from the wall (x = 0) across $n_p$ periods of the unit cell's x | along the wall; uniform | as in the unit cell | {class}`~picaflor.edge.EdgeCell` |
| 3D edge strip | as in the 2D strip | along the wall: one unit-cell length L between mirror planes | as in the unit cell | {class}`~picaflor.edge3d.EdgeCell3D` |
| 3D edge strip, `edge_along="x"` | the unit cell's y (the unit cell is transposed first) | the unit cell's x | as in the unit cell | `EdgeDevice3D.transposed` |
| full cell | along the fingers | across the fingers: the lattice rows | (none: a patch is a point of the network) | {class}`~picaflor.fullcell.FullCellCase` |

For a front grid the unit cell's x runs across the finger and its y along it. The full cell puts its fingers along its own
x ({func}`picaflor.fullcell.from_fullcell`, {class}`picaflor.network.FullCell`), so **the unit cell's x is the full cell's y**, and the
invariant direction of a 2D unit cell is the full cell's x. The edges of the full cell at y = 0 and y = $l_y$ run along
the fingers; their edge strip runs across the fingers, in the full cell's y. The edges at x = 0 and x = $l_x$ cut across the
finger ends ({ref}`fig-edge-orientation`).

## Terms

Each term below has one meaning in this manual.

**unit cell**: the box W × L × H that PC3D solves, between mirror planes on its four side faces; the smallest piece from
which the cell's pattern is built by reflection.

**pitch**: the distance at which a line pattern repeats on the cell (fingers, contact stripes). A finger that sits on one
side face of the unit cell (x = 0) has the pitch 2W, because the unit cell and its mirror image hold one finger between
them. In the full cell the pitch p is the height of a lattice row.

**period**: one tile of an edge strip: the unit cell's width W in x, tiled with every second period reflected; in a 3D
strip also the unit cell's length L along the wall. Two periods make one pitch of a finger at x = 0. A period is not a
pitch.

**surface table**: the 5 × 5 regions of a front or rear surface, set by five **column** widths along x and five **row**
lengths along y ({doc}`../user_guide/devices`). A column and a row are always those of a surface table, unless they are
called a lattice column or a lattice row.

**surface layout**: rectangles and circles that replace a surface table ({doc}`layouts`).

**Fourier node**: a node of the unit-cell solver, at $x_i = iW/M_x$, $y_j = jL/M_y$, $z_k = kH/M_z$ (i = 0 … $M_x$ and so on;
$M$ is the number of harmonics, {doc}`fourier`). A **surface node** is a Fourier node on the front or rear surface.

**node cell**: the area Δx × Δy of the surface that a surface node stands for, centred on the node, cut at the side faces
(a half node cell at a face); its value is the average of 10 × 10 samples ({ref}`fig-unitcell-nodes`).

**finite-volume cell**: a cell of the mesh of an edge strip, between two breakpoints of its graded mesh; the strip's
unknowns sit at the cell centres and at one **strip node** per face on the front, the rear and the wall.

**wall**: the cut face of the cell at x = 0 of an edge strip, which recombines (`Wall`); also called the cut face. A
`Wall(kind="mirror")` is no wall: it is a mirror plane.

**mirror plane**: a plane across which nothing flows and beyond which the device continues as its mirror image.

**mirror reference strip**: the edge strip with a mirror in place of the wall, used to subtract the current of the
uncut device ({doc}`edge_and_full_cell_equations`).

**strip**: an edge strip, 2D ({mod}`picaflor.edge`) or 3D ({mod}`picaflor.edge3d`). The pages also call the 2D strip the
**edge cell**, after its class `EdgeCell`; it is a strip, not a lattice cell or a unit cell.

**lattice**: the rectangular grid of the full cell, `nx` lattice columns by `ny` lattice rows; a **lattice cell** is one
rectangle of it, and an active lattice cell is a **patch**: it draws the current J(V, s) A of its area A from the unit-cell
table and has one network node ({doc}`edge_and_full_cell_equations`, "Lattice and patches"). A **lattice row** holds one
finger at its centre; a **lattice column** may have a busbar on its boundary.

**network node**: an unknown voltage of the full-cell network: the junction node of a patch, a node of a line, a terminal.

A bare "cell" means the solar cell.

## Unit cell and lattice row

```{figure} ../_static/figures/unitcell_to_row.svg
:name: fig-unitcell-to-row
:alt: A band diagram of PC3D's PERC 2D example over x from minus 1 to plus 1 millimetre. The unit cell from 0 to W equal to 1 mm has the front finger of 0.03 mm at x equal to 0 and rear hole contacts at both faces; its mirror image fills minus W to 0. Together they form one lattice row of the full cell, 0 to 2 mm in the full cell's y, with the finger, 0.06 mm wide, at its centre.
:width: 100%

PC3D's PERC 2D example (computed from the device's tables): the unit cell, W = 1 mm, has half of its front finger in the
first column at x = 0; with its mirror image the finger is whole, 0.06 mm wide, and the pattern repeats every
2 mm = 2W, the pitch. The lattice row of the full cell (top axis) spans one pitch with the finger at its centre,
$y_j = (j + \tfrac12)p$.
```

The code counts the columns of a surface table from x = 0 ({func}`picaflor.device.map_surface`). Which column holds a finger
is the device's choice; PC3D's examples put the finger in the first front column, at x = 0, so half the finger is in the
unit cell and the pitch is 2W. The full cell puts the finger at the centre of its lattice row, half a pitch from the row
boundary; the unit cell therefore reaches from the middle of a finger (x = 0) to the middle of the gap (x = W), and two
unit cells, one of them mirrored, make a lattice row.

The same convention decides which side of the unit cell an edge strip cuts. With `Wall.flip = False` (the default) the
strip starts with the layout as it is: for a device with the finger at x = 0 the wall runs through the middle of a finger.
With `Wall.flip = True` the strip starts with the reflected layout: the wall is at the middle of a gap and the first finger
is W from it ({ref}`fig-edge-strip-2d`). A full-cell lattice puts its outline on a lattice-row boundary, half a pitch from
the first finger, which is the cut of `flip=True` for such a device. The code does not link the edge table and the lattice;
choose `flip` for the cut that the cell has. {func}`~picaflor.fullcell_workflow.wall_cut` tells from the front contact of the
first and the last column (every row of them in 3D) whether a wall cuts through the middle of a finger (`"finger"`) or of
a gap (`"gap"`), or that it cannot tell (None: a front layout, no front contact, contacts at both ends).
{func}`~picaflor.fullcell_workflow.full_cell`, when it builds the edge table itself and the wall cuts through a finger, issues
an {class}`~picaflor.fullcell_workflow.EdgeCutWarning` that names the other value of `flip`; it computes nothing differently
and does not examine a table passed to it.

## Three discretisations

```{figure} ../_static/figures/three_discretisations.svg
:name: fig-three-discretisations
:alt: Three panels over the rear surface of the PERC 2D example, whose hole contacts are 0.02 mm wide at both faces. (a) The unit-cell solver: 21 Fourier nodes and the contact fraction of each node cell. (b) The edge strip: 27 finite-volume cells with breakpoints at every region edge; the cells next to the faces are wholly contact. (c) The full-cell lattice: one patch across the pitch with its network node on the finger; the contact is inside the unit-cell table.
:width: 100%

One rear surface in the three discretisations (PERC 2D, computed; the hole contacts are 0.02 mm wide at both faces).
(a) The unit-cell solver at its Auto resolution, 20 harmonics: 21 Fourier nodes, each surface node the average of its
node cell, so a contact narrower than a node cell becomes a fraction of one node. (b) The edge strip on one period:
27 finite-volume cells, with a breakpoint at every region edge, so each cell lies in one region. (c) The full-cell lattice
(schematic): one patch per lattice cell; the contact is inside the unit-cell table.
```

| | unit-cell solver | edge strip | full-cell lattice |
|---|---|---|---|
| unknowns | Γ and Ψ on the surface nodes; the bulk from the Fourier series | Γ and Ψ at the finite-volume cell centres and at the strip nodes on the faces | the voltages of the network nodes |
| mesh | Fourier nodes, evenly spaced, including both faces | breakpoints at every region edge, graded cells between them | `nx` × `ny` lattice cells |
| a surface region | averaged over each node cell (10 × 10 samples, reflected at the faces) | exact: a cell lies in one region | not resolved: inside the unit-cell table |
| a contact | a fraction of one or more surface nodes | its own cells | inside the table (`Line.contact = "table"`) |
| side faces | mirror planes (cosine series) | the wall or a mirror at x = 0, a mirror at the far end | the outline, with edge elements |
| page | {doc}`fourier`, {doc}`boundaries` | {doc}`edge_and_full_cell_equations`, {doc}`edge3d` | {doc}`edge_and_full_cell_equations`, {doc}`network` |

## Mirror symmetry

The unit cell's side faces are mirror planes, and every part of picaflor that touches them keeps the symmetry:

- the bulk solution is a cosine series in x and y, whose derivative vanishes at the side faces ({doc}`fourier`);
- the samples of a node cell that fall outside the unit cell are reflected back in, so the half node cell at a face counts
  its region twice ({ref}`fig-unitcell-nodes`);
- averages over the surface give the nodes on the faces half weight ({doc}`boundaries`);
- a bulk defect on a mirror plane is shared with its image, and its Io is doubled for each mirror plane it lies on
  ({doc}`defects`);
- an edge strip reflects the layout in every second period, ends in a mirror, and is compared with a mirror reference strip
  ({ref}`fig-edge-strip-2d`); a 3D strip keeps the mirror planes of the unit cell at y = 0 and y = L ({ref}`fig-edge-strip-3d`).

A feature on a mirror plane is therefore half in the unit cell: a finger of width w at x = 0 is a column of w/2, and a
circle centred on a corner is a quarter circle ({doc}`layouts`).

## Tables of the full cell

```{figure} ../_static/figures/fullcell_tables.svg
:name: fig-fullcell-tables
:alt: A flow diagram. The unit-cell solver fills the unit-cell table J of V and s in A per square centimetre; the edge strip fills the edge table I_e of V and s in A per cm of edge; both feed the full-cell network, which interpolates them by PCHIP in V and linearly in s. The contact, the sheet and the shading of one pitch are inside the table; the geometry adds lines, busbars, pads, sheets and the outline.
:width: 100%

The two tables of the full cell (schematic). The unit-cell table holds what happens within one pitch, the contact
included; the network adds what extends over more than one pitch.
```

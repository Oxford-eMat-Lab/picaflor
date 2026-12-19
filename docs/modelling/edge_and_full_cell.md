# Edge and full cell

This page gives the overview and the limits. {doc}`edge_and_full_cell_equations` gives the equations and the algorithms
of the code, statement by statement; {doc}`edge3d` describes the edge of a 3D cell. The coordinates of the strips and of the
full cell, and the terms they share with the unit cell, are on {doc}`geometry`; the strips are drawn in
{ref}`fig-edge-strip-2d` and {ref}`fig-edge-strip-3d`, the two tables of the full cell in {ref}`fig-fullcell-tables`.

## Edge cell

`picaflor.edge` solves a 2D finite-volume cross-section of `n_periods` mirror-tiled periods of the device next to a wall
at x = 0. The wall is `Wall(kind="srh", s=...)` (recombination velocity), `Wall(kind="j0", j01=..., j02=...)` (law per wall area)
or `Wall(kind="mirror")`. An optional damage strip has width `damage_width` and lifetime `damage_tau`. The result is the
edge current

    I_e(V, s) = I(wall) − I(mirror)    [A per cm of edge]

computed for both cells with the same mesh settings (the same mesh, unless a damage strip does not coincide with a
region boundary). The function `richardson` extrapolates values from three mesh levels and gives an error estimate;
`edge_table_from_device` computes the table at one mesh level. `EdgeTable` interpolates I_e by PCHIP in V and linearly in the illumination s. `edge_table_from_device`
builds it from a picaflor device.

The edge cell takes the device's models from the same code the unit-cell solvers use: radiative recombination, the
intrinsic Auger model, Klaassen mobility (evaluated at every cell face), Schenk band-gap narrowing and the n_i models,
the skin options (`skin_nieff`, J01 tables, surface SRH, fixed charge), MIS and MS contacts without a minority path,
contact vertical resistance, extra SRH levels, the B–O defect and the bulk lifetime table. With `Physics()` the code is
that of earlier versions. A damage strip replaces the device's SRH lifetimes only. The line and plane defects that a 2D
device can carry are taken as picaflor's own solver realises them at the device's resolution (`EdgeDefects`): each defect sits
on the boxes of the solver's nodes, and the edge cell spreads it over its own mesh cells by the overlap with those boxes, so
the unit-cell table and the edge table describe the same defect. The options that have no cross-section equivalent
(`tls_*`, an MS minority path, `skin_rv_*`, `metal_*`) are refused with a message that names them. A device with 2D surface
layouts (stripes and halos that depend on x only) takes its regions from the layout; a layout with a circle or a
dependence on y is a 3D case.

The edge of a 3D cell (rear point contacts, interdigitated back contacts) is the strip of `picaflor.edge3d`: one period of the
unit cell along the edge and the same edge current per cm of edge. It takes what the 2D cell takes (the device's physics,
the damage strip, the edge zone) and in addition surface layouts with rectangles and circles and point defects; it refuses
the same options. `edge_table_from_device` takes a 3D device and returns its `EdgeTable` ({doc}`edge3d`).

Orientation `parallel` (edge parallel to the lines) is exact. `perpendicular` uses area-averaged surfaces and is
approximate: on PERC 2D and TOPCon 2D the edge current differs from `parallel` by at most 10 % (median 2 %; at most 8 % for a wall
velocity of 1000 cm/s).

## Edge zone

A real cell next to its edge is rarely the unit cell repeated up to the cut: a frame or closing finger, an unmetallised
margin or a region without the emitter lies between the wall and the first full period. The edge zone describes that strip
for the edge table: `EdgeZone(front, rear, tau=None)` with lists of `ZoneColumn(width, unit, contact, sheet_rho, jo1, jo2,
gsh, transmission)` in the units of the unit cell's own columns (mm or % of the period; mΩ·cm², Ω/sq, fA/cm², nA/cm²,
mS/cm²), listed from the wall inwards. The two lists have the same total width; `transmission` (front only) is the share of
the light that reaches the column; `tau` is an optional bulk lifetime in the zone. `edge_table_from_device(..., zone=zone)`
makes the table for that edge. The table is the loss against the same area of unit cell:
I_e = I(wall, zone, n periods) − I(mirror, n periods)·(w_z + nW)/(nW). A mirror strip carries exactly n times the current of
one period, so the scaling is exact. A 3D cell takes the zone too, uniform along the edge.

The frame's line resistance and position belong to the network; its contact, recombination and shading next to the edge
belong to the edge table. A line that the zone describes carries `in_edge_zone=True`: it keeps its resistance in the
network and adds no shading there, so the shading is counted once, in the zone's `transmission`.

## Full cell

`picaflor.fullcell` builds a lattice of patches with fingers, busbars, pads, a TCO sheet, rear grids and an outline, and
solves the resulting node network by damped Newton iteration. The unit-cell table holds the lateral conduction within
one pitch; the geometry supplies lines, sheets, pads, outline and edge, so nothing is counted twice. Interdigitated
back contact (paired p and n rows), busbarless layouts and tapered lines are included. A half, a third or a segmented
cell is a smaller outline with its own `lx`, `ly`, lattice and lines.
`losses()` returns the power loss by link family, with closure to the total power.

`FullCell.edge_table` replaces `j0_edge` by the edge table (both set is an error).

## Workflow

`picaflor.fullcell_workflow.full_cell(dev, case, voltages, suns, wall=...)` builds both tables, caches them and returns
the light I-V, the losses at maximum power and the solver. It imports nothing from `picaflor_s`. Worked examples, the
choice of wall parameters and the case description are in {doc}`../user_guide/edge_and_full_cell`.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L39 <limit-l39>`, {ref}`L40 <limit-l40>`, {ref}`L41 <limit-l41>`, {ref}`L42 <limit-l42>`, {ref}`L44 <limit-l44>`, {ref}`L45 <limit-l45>`, {ref}`L46 <limit-l46>`, {ref}`L47 <limit-l47>`, {ref}`L48 <limit-l48>`, {ref}`L49 <limit-l49>`, {ref}`L50 <limit-l50>`, {ref}`L51 <limit-l51>`.

- The edge acts locally: the edge-cell error of the whole-cell current is at most 0.065 % in the checks (G-E).
- `perpendicular` edges are approximate (area-averaged surfaces): at most 10 % in the edge current on PERC 2D and TOPCon 2D
  (median 2 %), measured with `tools/fc_perp_estimate.py`; the edge current itself costs 1.5 % of the power of a 1 cm cell and 0.4 % of a 4 cm cell (notebook 16, illustrative inputs).
- Interior damage is not modelled; damage exists only at the cut edge.
- The edge cells do not represent `tls_*`, an MS minority path, `skin_rv_*` or `metal_*`: such devices raise an error that
  names the option (2D and 3D alike). The 3D table has nodes 0.025 V apart, and between them the interpolation adds at most
  0.31 % in the checks; very small rear contacts are not solved by the 3D strip ({doc}`edge3d`).
- In the edge cell the skin laws act on the cells that have no contact (the 2D solver's node mask, evaluated per cell); the
  mesh has a breakpoint at every region edge, so a contact is either wholly in or wholly out of a cell.
- Agreement with the TCO app (uniform current, no lateral coupling) is within 5.1e-7 relative for every design and term;
  P8 is compared up to an aspect ratio of 4 of the opening.
- The finger/sheet/busbar reference agrees in Voc to 7.5e-5 mV, in FF to 3.9e-8 and in Isc to 1.3e-15, with a unit-cell
  table on a 1.25 mV voltage grid. The table interpolation limits the Voc of a coarser grid (0.014 mV at 10 mV).

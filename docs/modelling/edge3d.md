# Edge of a 3D cell

{mod}`picaflor.edge3d` computes the edge current of a cell whose surfaces depend on x and on y: rear point contacts, and
interdigitated back contacts with fingers of finite length. It takes the device's physics, its surface tables or surface
layouts and its bulk defects, and the damage strip of the wall and the edge zone, as the 2D cell does. The result is the same quantity as for the 2D cell,

$$I_e(V,s) = \frac{I_\mathrm{wall}(V,s) - I_\mathrm{mirror}(V,s)}{L}\qquad [\mathrm{A\ per\ cm\ of\ edge}],$$

with L the period of the unit cell along the edge, and it is used in the same way: as an {class}`~picaflor.edge.EdgeTable`
in the full-cell integrator. This page gives the equations and the algorithms as the code implements them, the input
that it takes, its limits and how it was checked. The 2D cross-section is described in
{doc}`edge_and_full_cell_equations`; {doc}`edge_and_full_cell` gives the overview, and {doc}`../user_guide/edge_and_full_cell`
shows the calls.

## Domain

The strip holds $n_p$ periods of the unit cell in x, so its length is $L_x = n_p W$. At x = 0 it has the recombining
wall or, for the reference, a mirror; at $x = L_x$ it ends in a mirror. In y the strip holds one period L of the unit cell
with mirror planes at y = 0 and y = L: the wall breaks the symmetry of the unit cell in x only, so the unit cell's symmetry
in y is kept. In z the strip is the wafer, from the front surface (z = 0) to the rear surface (z = H). The periods are tiled
in x with mirror symmetry as in the 2D strip, and `Wall.flip` starts the tiling with the reflected layout (coordinates and
terms: {doc}`geometry`).

```{figure} ../_static/figures/edge_strip_3d.svg
:name: fig-edge-strip-3d
:alt: The rear surface of PC3D's IBC 3D example in the 3D edge strip, in x from the wall and y along the wall: 2 periods of 0.5 millimetre in x, the second mirrored, and one period of 0.25 millimetre in y between mirror planes. The rear point contacts sit in the first row next to y equal to 0. The mesh has 54 by 11 cells in x and y.
:width: 100%

The rear of PC3D's IBC 3D example in the 3D strip (computed from `EdgeCell3D`), 2 periods of W = 0.5 mm in x (the second
mirrored) and one period L = 0.25 mm in y between mirror planes, with the wall at x = 0: 54 × 11 finite-volume cells in x
and y, 8 in z. The default table uses 4 periods; the rows that hold a point contact have at least 3 cells in y.
```

`EdgeDevice3D.from_pc3d(dev, gen, gen_fn)` reads from the device (after `fitted()`) the width W, the length L, the
thickness H, $V_t$, $n_i$, $n_0$, $p_0$, $D_n$, $D_p$, $\tau_n$, $\tau_p$, $C_a$, the polarity of the wafer, and for each
surface either its 5 × 5 table (column widths and row lengths; ρc, ρsh, J01, J02, Gsh in every region, `SurfaceRegions3D`)
or, when the device has one, its surface layout (`front_layout`, `rear_layout`: `LayoutRegions3D`), converted to solver
units as in {doc}`boundaries`. The two faces are independent: a table on one and a layout on the other is allowed. It also
takes the device's `Physics` (section "Physics"), its bulk defects (section "Bulk defects") and, as a field or as the
argument of the table, an edge zone (section "Edge zone"). `EdgeDevice3D.with_physics` sets the physics of a device built
by hand. The photogeneration is a uniform rate G at one sun (`gen`) or a function G(x, y, z) at one sun (`gen_fn`); the
optical model of picaflor is not used, and the optical columns of a layout (transmission, haze, reflectances) are not read:
a layout whose transmission varies needs a `gen_fn`.

## Equations

The unknowns, the finite-volume fluxes, the bulk balance and the wall laws are those of the 2D strip
({doc}`edge_and_full_cell_equations`: finite-volume discretisation, surface nodes, wall), with PC3D's own formulas: Γ and Ψ
at the centre of every cell, and one node per face on the front surface, on the rear surface and on the wall. The bulk
recombination is

$$R = \frac{pn - n_i^2}{(p+n_i)\,\tau_n + (n+n_i)\,\tau_p} + C_a\left[p^2 n + n^2 p - (p_0^2 n_0 + n_0^2 p_0)\right]$$

for Γ > 0 and zero otherwise, with $p = p_0+\Gamma$ and $n = n_0+\Gamma$, when the device has `Physics()`; with other
options the models of the next section replace it. The cell has $n_x n_y n_z$ cells, $n_x n_y$ surface nodes on each of the
two surfaces and $n_y n_z$ wall nodes, and two unknowns per node.

The surface nodes differ from those of the 2D strip in two ways.

- **Node values.** A node covers a rectangle $[x_l, x_r]\times[y_l, y_r]$ of the surface. J01, J02, Gsh, the sheet conductance
  σ = 1/ρsh (signed) and the contact conductance $G_c$ = 1000/ρc are the overlap averages of the region values over that
  rectangle; a region enters the average only if it covers more than $10^{-9}$ of the node's extent in x and in y (the rule
  of the 2D cell, {doc}`edge_and_full_cell_equations`, section "Surface nodes"). The contact conductance goes to electrons
  when ρsh < 0 (p-type wafer) or ρsh ≤ 0 (n-type wafer), otherwise to holes, as in 2D. For a surface layout the node values
  are the averages over 16 × 16 sample points of the node's rectangle (section "Surface layouts").
- **Lateral flow.** A node has neighbours in x and in y. Between two neighbours the face conductance is
  $\sigma_f = (\sigma_a+\sigma_b)/2$ for holes if both σ > 0 and for electrons if both σ < 0, and zero otherwise, multiplied by
  the width of the face and divided by the distance of the nodes: $\Delta y_j / \tfrac12(\Delta x_i+\Delta x_{i+1})$ across x and
  $\Delta x_i / \tfrac12(\Delta y_j+\Delta y_{j+1})$ across y. The inflow follows from the quasi-Fermi potentials as in 2D.

The wall nodes have one node per (y, z) cell face of the wall, of area $\Delta y_j\Delta z_k$. The wall law is that of the 2D
strip: `"srh"` (recombination velocity S), `"j0"` (J01 and J02 per area of wall) or `"mirror"`. The terminal current of a strip is

$$I(V,s) = q\Bigl[\,s\!\sum G\,\Delta V - \sum R\,\Delta V - \sum R_s\,\Delta A\Big|_\mathrm{front}
- \sum R_s\,\Delta A\Big|_\mathrm{rear} - \sum R_w\,\Delta y\,\Delta z\Bigr],$$

positive when delivered, over the strip of length $n_p W$ and width L. The current into the p and n contacts, which the
solver also reports, equals it at convergence. A mirror strip of the same mesh divided by $n_p W L$ is the current density of the unit cell, so
the difference of the two terminal currents, divided by L, is the cost of the cut per cm of edge.

## Physics

The strip takes the device's {class}`~picaflor.physics.Physics` with the code of the 2D cell, which calls the models of
picaflor's own solvers ({class}`~picaflor.simodels.BulkPhysics`, {class}`~picaflor.skins.SkinLaws`,
{class}`~picaflor.contacts.ContactLaws`; imported, not copied). The equations of each model and where it acts are those of
{doc}`edge_and_full_cell_equations`, section "Physics options", with a third direction:

- **Bulk, per cell.** $R(\Gamma)$ is `BulkPhysics.recombination`: SRH with the trap level at $n_\mathrm{i,eff}$, PC3D's
  Auger term or the intrinsic model, radiative recombination, extra SRH levels, the boron–oxygen defect and the lifetime
  table, as selected; zero for Γ ≤ 0.
- **Mobility, per face.** On every face of the mesh, the faces in y included, and on the faces between a surface or wall
  node and its cell, $D_n$ and $D_p$ are `bulk.diffusivities` at the mean $\bar\Gamma = \tfrac12(\Gamma_a+\Gamma_b)$ of the
  two sides (Klaassen mobility), and the fluxes are those of the finite-volume discretisation with these values.
- **Effective intrinsic density.** In the cells through the rate; at a surface or wall node the reference of the laws is
  `skin_nieff`² if set, else $n_\mathrm{i,eff}^2$ at the node's own Γ (Schenk band-gap narrowing, the n_i model), else
  $n_i^2$.
- **Surface laws, per surface node.** The J01, J02 and Gsh terms with that reference, plus, on the nodes without a contact,
  `SkinLaws.rate_and_derivative` (the J01 factor table, surface SRH, the fixed charge through the band bending).
- **Contact laws, per surface node.** `ContactLaws.term` in place of $G_c(V-\phi)$ (MIS, MS without a minority path,
  vertical resistance under the contacts); the terminal currents use the same call.
- **Wall, per wall node.** The SRH wall with $n_\mathrm{i,eff}^2$ at the node; the J0 wall with the reference of the
  surface laws.

The Jacobian takes the derivative of the bulk rate and of the SRH wall as a central difference of the shared rate
functions, the derivative of the surface and J0-wall laws in closed form (only the change of $n_\mathrm{i,eff}$ with Γ as a
difference quotient), the derivative of the face fluxes with respect
to the diffusivities analytically, and `ContactLaws.jacobian_slope` for the contacts. With `Physics()` no model object is
built and the code is PC3D's formulas above.

## Damage strip

`Wall.damage_width` and `damage_tau` act as in the 2D cell: the cells whose centre lies closer to the wall than the width,
over the whole length L and thickness H, have $\tau_n = \tau_p = \tau_d$ in the SRH term (with a `Physics`, the copy of the
bulk models with both SRH lifetimes replaced). The wall cell has a mesh breakpoint at the width; the mirror cell has no
damage and no breakpoint. With `edge_along="x"` the strip lies along the wall of the transposed cell.

## Edge zone

The edge zone ({class}`~picaflor.edge.EdgeZone`, {doc}`edge_and_full_cell`) lies between the wall and the first period and is
uniform along the edge: each front and rear zone column is a column of the strip's surface tables with the same value in
every row. The strip with the zone is $w_z + n_p W$ long. The front columns' `transmission` multiplies the generation of the
cells under them; the zone's `tau` is a damage strip of width $w_z$ (with a wall damage strip it is refused, as in 2D). The
edge current is the loss against the same area of unit cell,

$$I_e(V,s) = \frac{I_\mathrm{wall+zone}(V,s) - I_\mathrm{mirror}(V,s)\,(w_z+n_pW)/(n_pW)}{L},$$

with a mirror strip of $n_p$ periods and no zone. A mirror strip of $n_p$ periods carries exactly $n_p$ times the current
of one period on the mesh, so the factor is exact. With `edge_along="x"` the zone is put on the transposed cell; a width in
% of W is then a per cent of the original L.

## Surface layouts

A surface given as a {class}`~picaflor.layout.SurfaceLayout` (rectangles and circles, in mm; a later feature overrides an
earlier one) is read through `LayoutRegions3D(layout, width, length)`. For every surface node the strip needs J01, J02,
Gsh, the signed sheet conductance and the contact conductance of each carrier; for a layout these are computed per feature
and for the background, and averaged over the midpoints of a 16 × 16 sub-grid of the node's rectangle, each sample taking
the feature that the layout's own lookup gives it (so the precedence and the boundary rule are the layout's). The contact
conductance goes to the carrier as for a table. The mesh has breakpoints at the edges of every rectangle, so the samples
of a node lie in one feature and rectangles are exact; a node cut by a circle carries the fraction of its samples inside.
The contact area of a circle on the nodes is right to $2.2\times10^{-4}$ (two circles) and $9.7\times10^{-4}$ (a quarter
circle in a corner) at mesh level 0, and to $3.3\times10^{-4}$ at level 1. The layout is reflected in every second period,
as the tables are. `LayoutRegions3D.transposed()` exchanges x and y of every feature and W and L.

## Bulk defects

The point, line and plane defects of the device are taken as picaflor's own solver realises them at the device's resolution
({class}`~picaflor.edge.EdgeDefects`, built with {class}`~picaflor.defects.BulkDefects`; {doc}`defects`). The solver has nodes at
$x_a = aW/X$, $y_b = bL/Y$, $z_c = cH/Z$ (X, Y, Z the harmonics of `dev.harmonics(table=True)`); a node stands for the box of
half a node spacing to each side, cut at the faces of the unit cell, and a defect is lumped on the nodes of its point, row
or plane with the coefficient $c_{abc} = I_{o,r}\cdot\mathrm{geo}$ of PC3D's rule (the inverse size of the box across the
defect, and the doubling on a face of the unit cell where PC3D doubles). A cell of the strip's mesh has the rate

$$R_\mathrm{def} = \sum_\mathrm{defects} A_\mathrm{cell}\left[\left(\frac{pn}{n_i^2}\right)^{1/n_d} - 1\right],\qquad
A_\mathrm{cell} = \sum_{abc} c_{abc}\,\varphi_x(\mathrm{cell},a)\,\varphi_y(\mathrm{cell},b)\,\varphi_z(\mathrm{cell},c),$$

with $n_d$ the defect's ideality, $p$ and $n$ the hole and electron densities of the cell, and φ the fraction of the cell's extent along an axis that lies in the node's box. Summed over
the cells, $\sum A_\mathrm{cell}\,\Delta V$ equals the solver's $\sum c_{abc}$ times the box volumes, so the unit-cell table
and the edge table of a full cell carry the same defect on any mesh. The rate is the diode law on both sides of Γ = 0 (for
Γ < 0 the defect generates, by at most $A_\mathrm{cell}$); its derivative $dR/d\Gamma = \sum A_\mathrm{cell}\,
(pn/n_i^2)^{1/n_d}(p+n)/(n_d\,p\,n)$ is in the Jacobian, so the defect is part of the Newton system and needs no damping.
Every period carries the unit cell's defects, reflected with the period; the zone has none. The mesh has breakpoints at
the ends of each defect's boxes in x and in y. A 2D device that picaflor solves in 2D has its defects lifted to two nodes in y.

## Mesh

The mesh in x has breakpoints at every region boundary of the tiled front and rear columns (or, for a layout, at the
edges of its rectangles and at $c-r$, $c$, $c+r$ of its circles), at x = 0, at $L_x$, at the column edges of an edge zone, at
the width of a damage strip and at the ends of a defect's boxes. A segment
of length Δ gets $\max(3, \lceil\Delta/\Delta x_\mathrm{target}\rceil)\cdot 2^\ell$ cells, with $\Delta x_\mathrm{target} = W/12$
and the level ℓ, graded with the tanh mapping of the 2D strip (β = 1.2). The mesh in y has breakpoints at every row boundary of
both surfaces (for a layout, as in x) and at the ends of a defect's boxes; a segment inside the extent of a circle, or a
defect's box thinner than 1.01 node spacings, gets at least 3 cells; any other segment gets $\max(n_{y,\min}, \lceil\Delta/\Delta y_\mathrm{target}\rceil)\cdot 2^\ell$ cells with
$\Delta y_\mathrm{target} = L/4$ and $n_{y,\min}$ = 1, uniform unless `beta_y` is positive. A row of a surface table
that holds a point contact (a contact that does not run through every row of its column; a finger along y is not one)
gets at least `ny_contact` cells: 1 in `EdgeCell3D`, which leaves the rows as they are, and 3 in the edge table
(`TABLE_NY_CONTACT`), because the current that crowds towards a point is otherwise resolved in x but not in y. Layout
surfaces keep their own mesh. The mesh in z has $n_z\cdot 2^\ell$
cells ($n_z$ = 24 in `EdgeCell3D`, 8 in the edge table) with β = 1.6. Each level doubles the cells in x, y and z with the same
mapping. The wall cell and the mirror cell have the same mesh, except for the breakpoints of a damage strip and of a zone,
which the mirror cell lacks.

## Newton iteration

The unknowns of all nodes are solved together by Newton's method with the analytic sparse Jacobian
(`scipy.sparse.linalg.spsolve`).

- **Initial state.** Γ and Ψ are uniform, from the contact splitting V, as in the 2D strip. `solve` accepts a starting
  state.
- **Step.** With the Newton step $(\delta\Gamma, \delta\Psi)$ the step length is $\min(1, 2V_t/\max|\delta\Psi|)$ when
  $\max|\delta\Psi| > 2V_t$ and 1 otherwise. A node whose Γ the step would take below the floor $-\tfrac12\min(n_0, p_0)$ is set
  instead a tenth of the way from the floor to its previous value.
- **Convergence.** The update is $\max\bigl(\max|\delta\Psi|,\ V_t\max(|\delta\Gamma|/\Gamma_\mathrm{ref})\bigr)$ with
  $\Gamma_\mathrm{ref} = \max(|\Gamma|,\,10^{-3}\min(n_0,p_0)+1)$; the iteration stops when it is below $10^{-12}$ with a full
  step and no node at the floor. After 80 iterations without convergence it raises `RuntimeError`.
- **Illumination continuation.** A solve at s > 0 that does not converge from its start state is repeated from the dark state with the
  illumination raised in steps, the first step 0.01 s, doubled after a success and halved after a failure; below a step of
  $10^{-6}$ s it raises `RuntimeError`. A dark solve that fails raises at once.

The edge table solves along the voltage nodes of each illumination row, each node from the state of the previous one,
separately for the wall cell and the mirror cell; each illumination row starts again from the initial state.

## Edge table

`edge_table(dev, wall, voltages, suns, n_periods, level, edge_along, v_step, **mesh)` returns the
{class}`~picaflor.edge.EdgeTable` of $I_e$ at the voltage nodes of `table_voltages`: steps of `v_step` (default 0.025 V) from the lowest to the
highest of `voltages`, both ends included and the last step shortened; with `v_step = 0` the nodes are the given voltages. The
table interpolates between the nodes as the 2D table does (PCHIP in V, linear in s). The defaults are 4 periods, mesh level 0,
8 cells in z and at least 3 cells in y in a row with a point contact (`ny_contact`). `edge_table(..., zone=...)` and `edge_table_from_device(dev3d, zone=...)` take an edge zone.
`edge_table_from_device` takes a 3D device and calls it.

`edge_along` "y" (default) is the strip of this page: the wall at x = 0, the edge along y. `edge_along` "x" is the strip of the
unit cell with x and y exchanged (`EdgeDevice3D.transposed()`, which also exchanges the arguments of `gen_fn`), so the wall runs along
the original x; the unit cell's layouts and defects are transposed with it, and the wall, its damage strip and the zone
belong to the edge. Both orientations resolve the layout in x and y; neither uses area averages across the edge.

## Input and refusals

`EdgeDevice3D.from_pc3d`, and `edge_table_from_device` for a 3D device, raise `NotImplementedError` for the options that the
2D cell refuses: `tls_*`, an MS contact with a minority path ($A^*_\mathrm{min} > 0$), `skin_rv_*` and `metal_*`. The
message names the option and ends with the sentence on limitation L40 of {doc}`../limits` (attribute `limit`). Everything
else the device holds is taken.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L40 <limit-l40>`, {ref}`L41 <limit-l41>`, {ref}`L42 <limit-l42>`.

- Very small rear contacts do not converge at the default meshes: the Newton iteration fails at V = 0 under light, because
  the carrier densities would go below the floor, and the solve ends with a `RuntimeError` that names L41. Measured on a 3D
  PERC cell with points in the edge columns of the first row: points of 2 % to 4 % of W × 2 % of L and of 2 % × 2.5 % fail,
  points of 6 % × 2 %, 2 % × 3 % and larger solve; round contacts in the corner of a 1 mm cell solve from a radius of 60 µm
  and fail at 50 µm and below ({ref}`L41 <limit-l41>` has the tables). picaflor's own 3D solver is also far from converged
  for points of 2 % × 2 % at resolutions 20 and 40. The same error ends a solve far above the open-circuit voltage.
- The table interpolates between its nodes. With the default step of 0.025 V the interpolation adds at most 0.31 % to the edge
  current at 0.54, 0.615 and 0.665 V on IBC 3D (0.31, 0.08 and 0.13 %) and on a 3D cell with rear points (0.22, 0.04 and
  0.06 %); these voltages lie between nodes, and the edge current bends near 0.54 V. Nodes 0.05 V apart gave up to about 3 % at that
  bend. A smaller `v_step` reduces the interpolation error further at the cost of more nodes.
- Measured on IBC 3D and a 3D cell with rear points of 6 % × 10 % of the unit cell (illustrative inputs, S = 1000 cm/s;
  0, 0.3, 0.5, 0.55, 0.6 and 0.65 V, dark and one sun, each point against the table at mesh level 1): the default table
  differs by up to 1.9 % up to 0.6 V and 3.5 % at 0.65 V for the cell with rear points, and by up to 1.1 % for IBC 3D. The
  largest differences lie above the open-circuit voltage and at 0.5 to 0.55 V under light; at 0 V under one sun the
  difference is 0.6 %. With one y cell in the row of the points (`ny_contact=1`) the cell with rear points differed by up to
  5.6 %; 3 y cells in every row gave 1.9 % at ten times the time. `nz=12` brings the defaults to 1.4 %, 2.8 % and 0.6 % at
  2.5 times the time; 4 periods differ from 8 by at most 0.08 %.
- The cost grows with the unknowns; see below. The newer silicon models add 3 to 9 % to a table; a bulk defect multiplies its
  time by about 4.6 (the ends of its boxes refine the mesh).

## Run time

Each Newton iteration solves a sparse system of two unknowns per node with a direct solver, so the cost of a solve grows
faster than the number of unknowns. Measured on one core of the cloud workspace for IBC 3D (illustrative inputs; 4 periods, 8 cells
in z, the y mesh of `EdgeCell3D`, S = 100 cm/s):

| mesh level | unknowns | dark, 0 V, from the start state | dark, one step of 0.05 V from the previous node (7 iterations) | 0.55 V, one sun, from the start state (6 iterations) |
|---|---|---|---|---|
| 0 | 19 584 | 0.4 s | 1.9 s | 1.8 s |
| 1 | 140 544 | 23 s | 175 s | 149 s |

Each node of a table needs one solve for the wall cell and one for the mirror cell, for each illumination. A table with the
defaults (level 0, 31 voltage nodes, dark and one sun) took 316 s on one core of the cloud workspace for IBC 3D, and the table of
16 nodes of notebook 16 (a cell with rear points) 318 s; the 3 y cells in the rows of the points take 1.6 to 1.9 times the
time of one. A table of 12 points (6 voltages, dark and one sun) at level 1 took 71 to 73 minutes, with two tables running
side by side. A table of 16 voltage
nodes, dark and one sun, of a cell with a round rear contact as a layout, the newer models and an edge zone took 70 s, and
320 s with a line defect in the device.

## Verification

The 3D strip was checked against these references:

- A 3D device whose rows are all equal gives the edge current of the 2D strip to $3.1\times10^{-14}$ relative, on equal
  meshes.
- A uniform strip agrees with the closed form of the 2D strip (low injection, uniform generation) to $4.4\times10^{-7}$ after
  extrapolation over mesh levels 1, 2 and 3, with one y cell and with three.
- A device with p and n stripes along y agrees with the 2D strip of the transposed device to $5.6\times10^{-15}$ at 0.4, 0.55
  and 0.65 V. V = 0 does not converge in the 2D strip of the stripes.
- With a wall of no recombination the edge current is zero; the terminal currents into the contacts equal the balance to
  $10^{-8}$ relative and the Newton update at convergence is at most $10^{-10}$.
- The J(V) of the mirror strip, extrapolated from mesh levels 0 and 1, agrees with picaflor's own 3D solver at resolutions 60
  and 80 within three times the difference of the two levels: the ratio is 0.13 to 0.23 on IBC 3D and 0.002 to 0.60 on a 3D cell
  with rear points at 0, 0.4 and 0.55 V and at the open-circuit voltage.
- The edge table at its nodes equals `edge_current` to $3.7\times10^{-15}$ relative at most (IBC 3D and a cell with rear points); the
  table of a 2D device written as a 3D device with equal rows equals the 2D table to $6.8\times10^{-13}$ at worst.
- The table of IBC 3D along x equals the table of the transposed device along y bit for bit; the two orientations of the
  same device differ.

With the physics, the damage strip, the zone, the layouts and the defects:

- **Equal rows.** A 2D device written as a 3D device with equal rows gives the edge current of the 2D cell, on equal
  meshes, at 0 V under one sun and at 0.55 V dark and under one sun: with `Physics.modern()` and with each option alone on
  PERC 2D and TOPCon 2D (40 cases) within $6.4	imes10^{-13}$; with a damage strip within $3.1	imes10^{-15}$; with an edge zone (a frame
  and a margin with its own lifetime) within $4.8	imes10^{-15}$; with y-uniform layouts (IBC 2D layouts) within
  $1.3	imes10^{-15}$; with a line or plane defect within $1.9	imes10^{-14}$. The limit was $10^{-6}$.
- **Stripes in y.** Surfaces that depend on y only, with the modern set, Klaassen, a fixed charge of either sign, MIS and
  surface SRH with Schenk, agree with the 2D cell of the stripes within $2.5	imes10^{-14}$.
- **Closed forms.** The uniform strip with radiative recombination, with Klaassen mobility and with Schenk band-gap narrowing
  agrees with the closed forms within $4.5	imes10^{-7}$; with a damage strip with the two-region closed form within
  $1.1	imes10^{-5}$ after extrapolation over three levels.
- **picaflor's own 3D solver.** With the wall replaced by the mirror, J(V) at 0, 0.4, 0.55 V and at the zero of J(V),
  extrapolated from levels 0 and 1, agrees with picaflor at resolutions 60 and 80 within the tolerance made of three times the
  change between the strip's levels and three times the change between picaflor's resolutions: the modern set on IBC 3D and
  on a cell with rear points, and each of 19 options on the cell with rear points (largest ratio 0.80); three staggered
  rectangular rear pads and a round rear contact as layouts (largest ratio 0.78); a point, a line and a plane defect against
  picaflor at resolutions 20 and 30 and line and plane defects of the 2D cell at 60 and 80 (largest ratio 0.42). The change
  that an option or a defect causes was compared in the same way.
- **Layouts.** The 5 × 5 tables written as 25 rectangles give the same node values within $3.4	imes10^{-14}$ and the same
  strip currents within $6.7	imes10^{-16}$. A zone made of the unit cell's own columns gives the edge current without a zone
  within $1.2	imes10^{-14}$.
- **Defects.** The summed defect rate of the strip's cells equals PC3D's totals within $1.6	imes10^{-15}$ for every kind,
  direction and place (inside, on a face, an edge or a corner; one and two periods); the centroids of the realised defects
  lie at their positions; a weak point on a one-dimensional diode adds 0.99917 (0.3 V) and 0.99925 (0.5 V) of its
  closed-form current, the rest being the dip of the carrier density in its own box.
- **Direction.** More bulk recombination lowers the 1-sun edge current; Schenk raises the dark edge current at 0.55 V; a
  shorter damage lifetime or a wider damage strip lowers the edge current monotonically; a short lifetime in the zone and a
  shaded frame lower it; a stronger defect lowers the strip currents, and raises the edge current less the farther it sits
  from the wall.
- **Newton.** Every solve of these checks converged with an update of at most $9.3	imes10^{-13}$ V, the terminal current
  equal through both contacts and the balance. Planted errors (models applied in the bulk only, the mobility at the cell
  centre, the sign of the fixed charge, the damage on the mirror cell, the mirror reference without its area factor, the
  layout not reflected, the radius taken as the diameter, a defect in the first period only, the y position counted from the
  other face, and others) were each caught by one of these checks.

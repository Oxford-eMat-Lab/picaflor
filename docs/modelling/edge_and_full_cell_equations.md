# Edge cell and full cell: equations and algorithms

This page gives the equations and the algorithms of {mod}`picaflor.edge`, {mod}`picaflor.edge3d`, {mod}`picaflor.fullcell`,
{mod}`picaflor.fullcell_workflow` and the edge-table path of {mod}`picaflor.network`, as the code implements
them. Sections marked "after 2.3.0" describe changes made since version 2.3.0 (the edge cell with the physics options and
the surface layouts, the edge zone, bulk defects, the strip of a 3D cell and its table, the region averages, and the
removal of cuts). Each statement was checked against the source. {doc}`edge_and_full_cell` gives the overview and the limits;
{doc}`network` describes the grid network that the integrator generalises. The bulk and surface equations are those of
{doc}`bulk` and {doc}`boundaries`, with the notation of the {doc}`index`. Lengths are in cm, times in s, potentials in V and
currents in A; a current of the edge cell is per cm of edge length.

## Edge cell

### Domain

The edge cell is a 2D cross-section of a picaflor 2D device next to a cut face. The coordinate x runs from the cut face
(x = 0) across the layout, z from the front surface (z = 0) to the rear surface (z = H). The third direction, along
the edge, is uniform, so every current of the cell is per cm of edge.

The strip holds $n_p$ periods of the unit cell's layout, each of width W, so its length is $L_x = n_p W$. Periods are
tiled with mirror symmetry: the layout is reflected in every second period, which keeps each side face of a period a
mirror plane of the unit cell. With `Wall.flip` the tiling starts with the reflected layout, for a cut at the layout's
x = W side: for a device with its finger at x = 0, the default puts the wall through the middle of a finger and `flip=True`
at the middle of a gap, half a pitch from the first finger, where a full-cell lattice puts its outline ({doc}`geometry`,
section "Unit cell and lattice row").

```{figure} ../_static/figures/edge_strip_2d.svg
:name: fig-edge-strip-2d
:alt: Three edge strips of PC3D's PERC 2D example, each 4 periods of 1 millimetre in x from the wall, with the front regions above and the rear regions below, every second period mirrored, and mirror planes between the periods. (a) A recombining wall with a damage strip and the default Wall.flip false: the wall runs through a front finger; 111 cells in x. (b) Wall.flip true with an edge zone of 0.3 millimetre in front of the periods: the first finger is 1 millimetre from the zone; 112 cells. (c) The mirror reference strip with a mirror at x equal to 0; 108 cells. The ticks above each strip mark the cell edges.
:width: 100%

Edge strips of PC3D's PERC 2D example (computed from `EdgeCell`), 4 periods of W = 1 mm. (a) A recombining wall with a
damage strip, `Wall.flip = False`: the strip starts with the layout as it is, so the wall runs through the middle of the
front finger; 111 finite-volume cells in x (ticks). (b) `Wall.flip = True` with an illustrative edge zone of one column: the
first period is mirrored and the first finger is W from the zone; 112 cells. (c) The mirror reference strip: 108 cells. The
edge current is the wall strip's current less the mirror strip's, scaled to the same area.
```

At $x = L_x$ the strip ends in a mirror (zero flux). At x = 0 the strip has either the wall or, for the
reference, a mirror: the mirror strip is the unit cell without a cut.

`EdgeDevice.from_pc3d` reads from the device (after `fitted()`) the width W, the thickness H, $V_t$, $n_i$, $n_0$,
$p_0$, $D_n$, $D_p$, $\tau_n$, $\tau_p$, $C_a$, the polarity of the wafer, and row 1 of each surface table (column
widths, ρc, ρsh, J01, J02, Gsh), converted to solver units as in {doc}`boundaries`. It takes the surface layouts of the device when it has them (after 2.3.0, below) and the models of the device's `Physics`
(after 2.3.0, below), and its line and plane defects (section "Bulk defects"). It refuses a 3D device (the strip of a 3D
cell is in {mod}`picaflor.edge3d`; section "3D strip" below) and the `Physics` options that the cross-section cannot represent
(section "Physics options"). The photogeneration is a uniform rate G at one
sun, or a function G(x, z) at one sun in strip coordinates; the optical model of picaflor is not used. The device must have
`series_r = 0`; the edge code does not check it, and `UnitCellTable.from_simulation` does.

### Bulk equations

The bulk is solved in the variables Γ and Ψ with the currents and the continuity equations of {doc}`bulk`:

$$\frac{\vec J_p}{q} = -D_p\left[\nabla\Gamma + (p_0+\Gamma)\frac{\nabla\Psi}{V_t}\right],\qquad
\frac{\vec J_n}{q} = D_n\left[\nabla\Gamma - (n_0+\Gamma)\frac{\nabla\Psi}{V_t}\right],$$

$$\nabla\cdot\vec J_p = -q(R - sG),\qquad \nabla\cdot\vec J_n = q(R - sG),$$

with the illumination s in suns. The code does not use the Fourier solution: it discretises these equations
directly, so the cosine basis of the unit-cell solver, which forces zero flux at the side faces, does not restrict the
cut face. The Ψ equation, the ambipolar diffusivity and the splitting constant $L^{-2}$ of {doc}`bulk` do not appear.

The bulk recombination is that of PC3D,

$$R = \frac{pn - n_i^2}{(p+n_i)\,\tau_n + (n+n_i)\,\tau_p} + C_a\left(p^2 n + n^2 p - p_0^2 n_0 - n_0^2 p_0\right),
\qquad p = p_0+\Gamma,\ n = n_0+\Gamma,$$

evaluated only where Γ > 0 (R = 0 elsewhere). The lifetimes $\tau_n$ and $\tau_p$ are uniform except in the damage strip
(below). With a `Physics` that switches models on, the bulk takes the form of the next section.

### Physics options (after 2.3.0)

`EdgeDevice.from_pc3d` carries the `Physics` of the device into the cross-section, and `EdgeDevice.with_physics(physics)` does
the same for a device built by hand. The edge cell calls the code that picaflor's own solvers call
({class}`~picaflor.simodels.BulkPhysics`, {class}`~picaflor.skins.SkinLaws`, {class}`~picaflor.contacts.ContactLaws`); the models are
imported, not copied, so that the unit cell and the edge cell use the same equations. With `Physics()` the code path of the
equations above is used unchanged.

- **Bulk recombination.** $R(\Gamma)$ is `BulkPhysics.recombination`: SRH with the trap level at the effective intrinsic
  density, the Auger model, radiative recombination, extra SRH levels, the Boron–oxygen defect and the lifetime table, as
  selected in `Physics`. In the damage strip the same call is made with both SRH lifetimes set to the damage lifetime, so that
  the damage replaces the device's SRH lifetime and nothing else. $R = 0$ where $\Gamma \le 0$, as in the 2D solver. The
  derivative $dR/d\Gamma$ in the Jacobian is a central difference with the relative step $10^{-5}$ (the step of
  `diffusivity_derivatives`); the residual itself is exact, so the difference quotient only sets the rate of the Newton
  iteration.
- **Equilibrium.** $n_0$, $p_0$ and $n_i$ are the equilibrium values of the bulk model, which band-gap narrowing and the
  intrinsic-density model change.
- **Mobility.** The diffusivities depend on the injection. At each face, $D_n$ and $D_p$ are evaluated at the mean of the
  two cell values $\bar\Gamma$ and the fluxes of the previous section use them; the Jacobian carries
  $\partial D/\partial\Gamma_a = \partial D/\partial\Gamma_b = \tfrac12 D'$. With constant diffusivities the code uses the scalars,
  and the numbers of the earlier code are unchanged.
- **Surface recombination.** The skin rate is that of the 2D solver: $V_\mathrm{loc} = V_t\ln[pn/n_\mathrm{ref}^2]$ with
  $n_\mathrm{ref}^2$ equal to `skin_nieff`² if it is set and otherwise to the local $n_\mathrm{i,eff}^2$ with band-gap narrowing;
  the J01, J02 and Gsh terms as above; and `SkinLaws.rate_and_derivative` (the J01 factor table, the surface SRH and the fixed
  charge) on the nodes of its mask. A node is in the mask when it has a contact ($G_{c,p} > 0$ or $G_{c,n} > 0$); the mesh has
  a breakpoint at every region edge, so a cell is wholly inside or outside a contact. The Jacobian takes the derivative of
  the skin rate in closed form: with $u = pn/n_\mathrm{ref}^2$,
  $dR_s/d\Gamma = \bigl[J_{01}u/(qV_t) + J_{02}\sqrt u/(2qV_t) + G_\mathrm{sh}/q\bigr]\,V_t\bigl[(p+n)/(pn) - (dn_\mathrm{ref}^2/d\Gamma)/n_\mathrm{ref}^2\bigr]$
  plus the derivative of the `SkinLaws` terms; only $dn_\mathrm{ref}^2/d\Gamma$ is a difference quotient (zero without
  band-gap narrowing or with `skin_nieff`). The J0 wall takes $dR_w/d\Gamma = \bigl[J_{01,w}/q + J_{02,w}/(2q\sqrt u)\bigr]\,u\,
  \bigl[(p+n)/(pn) - (dn_\mathrm{ref}^2/d\Gamma)/n_\mathrm{ref}^2\bigr]$. A difference quotient over a step set by the doping
  is not the tangent of the J02 and Gsh terms at the low minority densities of a dark solve at low voltage, and Newton's
  method does not converge with it there.
- **Contacts.** The terms $G_c(V - \phi)$ of the nodal balances are replaced by `ContactLaws.term`, with its slope in the
  Jacobian, for the contact laws that `Physics` selects (metal–insulator–semiconductor, metal–semiconductor without a
  minority path and with image-force lowering, the vertical contact resistance of `contact_rv_*`). The contact resistivity
  comes from the device as in the 2D solver.

The options that have no equivalent in a cross-section are refused with `NotImplementedError`, whose message names the
option and ends with the sentence on limitation L39 of {doc}`../limits` (attribute `limit`); the 3D strip refuses the same
options with L40:

| option | reason |
|---|---|
| `tls_front`, `tls_rear`, `tls_n_front`, `tls_n_rear` | the blocked paths of the thin-layer stack couple the two carriers at the contact node |
| `ms_front`, `ms_rear` with a minority path ($A^*_\mathrm{min} > 0$) | the same coupling |
| `skin_rv_front`, `skin_rv_rear` | the skin's vertical resistance network spans the 3 × 3 stencil of the Fourier solvers |
| `metal_front`, `metal_rear` | the resistive metal network spans the same stencil |

### Finite-volume discretisation

The strip is divided into $n_x \times n_z$ cells of volume $\Delta x_i \Delta z_k$ (per cm of edge). The unknowns are Γ
and Ψ at every cell centre and at one node per cell face on the front surface, on the rear surface and on the wall
(the wall has one node per z cell). The strip has $2\,(n_x n_z + 2 n_x + n_z)$ unknowns.

For a face of area A between two points a and b a distance d apart, with $\bar\Gamma = (\Gamma_a+\Gamma_b)/2$, the
particle flux of holes from a to b and the electron current divided by q in the same direction are

$$F_p = -D_p\left[\frac{\Gamma_b-\Gamma_a}{d} + (p_0+\bar\Gamma)\,\frac{\Psi_b-\Psi_a}{V_t\,d}\right],\qquad
F_n = D_n\left[\frac{\Gamma_b-\Gamma_a}{d} - (n_0+\bar\Gamma)\,\frac{\Psi_b-\Psi_a}{V_t\,d}\right].$$

Between two cells d is the distance of the centres and A the cell size across the flux. Between a surface node and the
adjacent cell, d is half a cell and the same expressions apply with the node's (Γ, Ψ) at one end. The balances of a
bulk cell with centre values $(\Gamma, \Psi)$ are

$$\sum_\mathrm{faces} A\,F_p + (R - sG)\,\Delta x\,\Delta z = 0,\qquad
\sum_\mathrm{faces} A\,F_n - (R - sG)\,\Delta x\,\Delta z = 0,$$

with the sums over the outgoing fluxes. The sign of the second equation is that of $\nabla\cdot\vec J_n = q(R-sG)$.

### Surface nodes

At a front or rear surface node i, of width $\Delta x_i$, the code writes the nodal balance of {doc}`boundaries` in one
dimension, per cm of edge. With $A_p$ and $A_n$ the particle fluxes of holes and electrons that arrive at the node from
the bulk cell through its face (area $\Delta x_i$), the balances are

$$A_p\,\Delta x_i - R_s\,\Delta x_i + \mathrm{Lat}_p + \frac{G_{c,p}}{q}\,(V_p - \phi_p)\,\Delta x_i = 0,\qquad
A_n\,\Delta x_i - R_s\,\Delta x_i + \mathrm{Lat}_n - \frac{G_{c,n}}{q}\,(V_n - \phi_n)\,\Delta x_i = 0 .$$

With the fluxes $F_p$ and $F_n$ of the previous section taken from the node (a) to the bulk cell (b), the arrivals are
$A_p = -F_p$ and $A_n = +F_n$ (the code's $F_n$ is the electron current divided by q, so the electron particle flux is $-F_n$).
The other terms are:

- **Recombination.** $R_s = \dfrac{J_{01}}{q}\left(e^{V_\mathrm{loc}/V_t}-1\right) + \dfrac{J_{02}}{q}\left(e^{V_\mathrm{loc}/2V_t}-1\right) + \dfrac{G_\mathrm{sh}V_\mathrm{loc}}{q}$, with
  $V_\mathrm{loc} = V_t\ln[(p_0+\Gamma)(n_0+\Gamma)/n_i^2]$ at the node, removed from both balances.
- **Node values.** J01, J02, Gsh, the sheet conductance σ = 1/ρsh (signed) and the contact conductance
  $G_c$ = 1000/ρc (zero where ρc ≤ 0, that is without a contact) are the overlap averages of the region values over the
  node's cell $[x_l, x_r]$ (arithmetic averages of conductances, not of resistances). A region enters the average only if
  it covers more than $10^{-9}$ of the cell (`edge.OVERLAP_MIN`). Every region edge is a mesh point, so a cell lies in one
  region; the threshold removes the overlap of about $10^{-16}$ that a mesh point and a region edge differing in their last
  bit would give a cell with the neighbouring region. Without it such a cell carries a sheet conductance of the order of
  $10^{-17}$ of the neighbour, which the rule for lateral flow below turns into half of the neighbour's sheet conductance,
  and a contact conductance that puts the cell into the contact (version 2.3.0 had this error; at the default mesh level it
  changed the edge current of the PERC 2D example by 0.14 %, a 2D layout of IBC by 0.8 % and the 3D table of a cell with rear
  points by 4 %). The contact conductance of a region goes to electrons when ρsh < 0 (p-type wafer) or ρsh ≤ 0 (n-type
  wafer), otherwise to holes.
- **Lateral flow.** Between nodes i and i+1, a distance $d_{i,i+1} = (\Delta x_i + \Delta x_{i+1})/2$ apart, the face
  conductance is $\sigma_f = (\sigma_i+\sigma_{i+1})/2$ for holes if both σ > 0 and for electrons if both σ < 0, and zero
  otherwise. The inflow into node i from node i+1 is $\sigma_f(\phi_{i+1}-\phi_i)/(q\,d_{i,i+1})$, with φ the quasi-Fermi
  potential of the carrier ($\phi_p = \Psi + V_t\ln[(p_0+\Gamma)/p_0]$, $\phi_n = \Psi - V_t\ln[(n_0+\Gamma)/n_0]$). The
  nine-point stencil of the 3D unit cell reduces to this three-point form in 2D.
- **Contacts.** $V_p$ and $V_n$ are 0 and −V for a p-type wafer, V and 0 for an n-type wafer ({doc}`boundaries`).

The unit cell and the edge cell are the same device with one boundary changed: the layout, the material constants and
the surface laws are those of the unit-cell solver, written again for the finite-volume mesh.

### Surface layouts (after 2.3.0)

A device with 2D surface layouts (stripes and halos that depend on x only) gives its regions to the edge cell through
`SurfaceRegions.from_layout(layout, width_cm, length_mm)`. The property runs along x from the segments of the layout (the
code behind `layout.check`), evaluated on a strip that is uniform in y, and is converted to solver units as for the
surface table: J01 from fA/cm² to A/cm², J02 from nA/cm², Gsh from mS/cm², the contact from mΩ·cm² and the signed sheet
resistance. Only the orientation `parallel` is available for a layout. A layout that depends on y or contains a circle is a
3D case: `EdgeDevice.from_pc3d` refuses it, and `edge_table_from_device` passes the device to the 3D strip. The edge cell sees the exact edges of the segments; the unit-cell solver sees them through the
average of a 10 × 10 sub-grid per node, and that difference is part of what the comparison with the unit-cell solver (see Verification) measures.

### Wall

The wall nodes carry two balances without lateral flow and without contacts: the arrival of each carrier from the bulk
(per wall area, with the arrivals $A_p$ and $A_n$ of the previous section) equals the recombination rate,

$$A_p - R_w = 0,\qquad A_n - R_w = 0,$$

with the same recombination rate $R_w$ (cm⁻² s⁻¹, per area of wall) taken from both carriers, so that the wall
conducts no net current. The wall law is one of three kinds:

| `Wall.kind` | recombination rate per wall area |
|---|---|
| `"mirror"` | none: the wall nodes are fixed and there are no faces to the wall; this is the unit cell |
| `"srh"` | $R_w = S\,\dfrac{pn - n_i^2}{p + n + 2n_i}$ with the recombination velocity S in cm/s (mid-gap level, equal velocities of both carriers) |
| `"j0"` | $R_w = \dfrac{J_{01,w}}{q}\left(\dfrac{pn}{n_i^2} - 1\right) + \dfrac{J_{02,w}}{q}\left(e^{V_\mathrm{loc}/2V_t}-1\right)$ with $J_{01,w}$ and $J_{02,w}$ in A per cm² of wall area |

With a `Physics` that switches models on (after 2.3.0), $n_i$ in the wall laws is the effective intrinsic density of the bulk
model at the local injection for `"srh"`, and the same reference as the skins (`skin_nieff`² if set, else $n_i^2$ with
band-gap narrowing) for `"j0"`.

The parameters S, $J_{01,w}$ and $J_{02,w}$ are inputs of the model; none is computed by the package ({doc}`../user_guide/edge_and_full_cell`).

### Damage strip

A strip of width $w_d$ from the wall through the full thickness has the lifetimes $\tau_n = \tau_p = \tau_d$ in the SRH
term: a cell belongs to the strip if its centre has $x < w_d$. The Auger term, the surfaces and the wall law are not
changed. The strip needs $\tau_d > 0$; $w_d = 0$ is no damage. The damage exists only at the cut face; interior damage is
not modelled.

### Bulk defects (after 2.3.0)

A 2D device can carry a line defect along y (a point of the cross-section, A/cm) and plane defects with normal x or z
(lines of the cross-section, A/cm²). The edge cell takes them as picaflor's own 2D solver realises them at the device's
resolution (`EdgeDefects.from_device`, built with {class}`~picaflor.defects.BulkDefects`, {doc}`defects`): the solver has nodes
at $x_a = aW/X$ and $z_c = cH/Z$ (X, Z the harmonics of `dev.harmonics(table=True)`), a node stands for the box of half a
node spacing to each side, cut at the faces of the unit cell, and a defect is lumped on the nodes of its point or row with
the coefficient $c_{ac} = I_{o,r}\cdot\mathrm{geo}$, where geo is the inverse size of the box across the defect and $I_{o,r}$
the strength, doubled on a face of the unit cell where PC3D doubles it (a line on any face, a plane with normal x on its
face). A finite-volume cell has the rate

$$R_\mathrm{def} = \sum_\mathrm{defects} A_\mathrm{cell}\left[\left(\frac{pn}{n_i^2}\right)^{1/n_d} - 1\right],\qquad
A_\mathrm{cell} = \sum_{ac} c_{ac}\,\varphi_x(\mathrm{cell},a)\,\varphi_z(\mathrm{cell},c),$$

with $n_d$ the defect's ideality, $n_i$ the device's (the equilibrium $n_i$ of the bulk models with a `Physics`) and φ the
fraction of the cell's extent along an axis that lies in the node's box. Summed over the cells, $\sum A_\mathrm{cell}\,\Delta V$
is the solver's $\sum c_{ac}$ times the box areas, so the totals are those of PC3D on any mesh: a defect of the edge cell is
the box of the solver's node spacing, not a mathematical point or line, and the unit-cell table and the edge table describe the
same device. The rate is the diode law on both sides of Γ = 0 (for Γ < 0 the defect generates, by at most $A_\mathrm{cell}$);
a rate cut off at Γ = 0 has a kink there that Newton's method does not pass at a few tens of mV in the dark, where Γ at a
strong defect is close to zero. The rate and its derivative $dR_\mathrm{def}/d\Gamma = \sum A_\mathrm{cell}\,(pn/n_i^2)^{1/n_d}
(p+n)/(n_d\,p\,n)$ are part of the Newton system, so the damping factors of PC3D's iteration are not used and the converged
state is the same fixed point. Every period carries the unit cell's defects, reflected with the period; an edge zone has
none; a defect on the face x = 0 of the unit cell lies at the wall in the wall strip. The mesh has breakpoints at the ends of
each defect's boxes in x.

### Edge zone (after 2.3.0)

A real cell next to its edge is rarely the unit cell repeated up to the cut: a frame or closing finger, an unmetallised
margin or a groove changes the contact, the recombination and the shading there. `EdgeZone(front, rear, tau=None)`
describes the strip between the wall and the first full unit cell. `front` and `rear` are lists of `ZoneColumn` objects
listed from the wall inwards. A `ZoneColumn` has the width (`unit` `"mm"` or `"%"` of the unit-cell period W), the contact
resistivity in mΩ·cm², the signed sheet resistance in Ω/sq, J01 in fA/cm², J02 in nA/cm², Gsh in mS/cm², and the
`transmission` (0 to 1), the fraction of the one-sun generation that reaches the column. The transmission is accepted on the
front columns only. The two lists must add to the same width $w_z$; a difference, a negative width, an unknown unit, a
transmission outside 0 to 1, a transmission other than 1 on a rear column and a non-positive `tau` raise `ValueError` with a
message that names the item. A zone of width 0 is no zone.

The strip is the wall, the zone from x = 0 to $w_z$ (not reflected), then $n_p$ periods of the unit cell from $w_z$ on, with
the orientation of the tiling above. The mesh has a breakpoint at every column edge of the zone. The generation of a cell in
the zone is multiplied by the transmission of its front column. With `tau` the zone has that lifetime for both carriers in
the SRH term; this is the damage strip with the width of the zone, so `tau` together with a `Wall.damage_width` is refused.

The edge current with a zone is the loss against the same area of unit cell,

$$I_e(V,s) = I_\mathrm{wall+zone}(V,s) - I_\mathrm{mirror}(V,s)\,\frac{w_z + n_p W}{n_p W},$$

where the mirror strip has $n_p$ periods and no zone. A mirror strip of $n_p$ periods carries $n_p$ times the current of one
period, also on the mesh, so the factor scales it exactly to the area of the strip with the zone: a zone made of the unit
cell's own columns gives the edge current without a zone to $6\times10^{-14}$ at mesh levels 0 and 1 (PERC 2D). Without a
zone the factor is not applied. `edge_table_from_device(..., zone=)` and `edge_current(..., zone=)` take the zone, and
`EdgeDevice.perpendicular()` applies the zone's regions through the same area average (approximate, as for the layouts).

**Who owns what.** The network ({mod}`picaflor.fullcell`) keeps the resistance and the position of a frame line. The edge table
keeps everything of the frame that acts on the cross-section: its contact, the recombination under and beside it, the sheet
and its shading. To count the shading once, a `Line` with `in_edge_zone=True` adds no shading in `build`, neither in a cell
nor on a column boundary; the shading is then the `transmission` of the zone column. A frame line without the flag keeps its
own shading, and the user decides which of the two holds it.

### Mesh

The mesh in x has breakpoints at every region boundary of the tiled front and rear layouts, at x = 0, at $L_x$ (which is
$w_z + n_p W$ with a zone), at every column edge of an edge zone, at the ends of the boxes of a bulk defect and, if a damage strip
is present, at $w_d$. A segment of length Δ between breakpoints gets

$$n = \max\bigl(3,\ \lceil \Delta/\Delta x_\mathrm{target}\rceil\bigr)\cdot 2^{\ell}$$

cells ($\Delta x_\mathrm{target} = W/12$ by default, level ℓ), graded with the tanh mapping

$$x(t) = a + (b-a)\,\frac{1}{2}\left[1 + \frac{\tanh\bigl(\beta(2t-1)\bigr)}{\tanh\beta}\right],\qquad t\in[0,1],$$

which clusters cells at both ends of the segment (β = 1.2 in x). In z the mesh has $n_z\cdot 2^\ell$ cells ($n_z$ = 24)
with the same mapping (β = 1.6), clustered at both surfaces. Each level doubles the number of cells per segment in x and
in z with the same mapping, so that the levels ℓ, ℓ+1, ℓ+2 have mesh widths h, h/2, h/4 for the Richardson
extrapolation.

The wall cell and the mirror cell of one edge current have the same mesh when there is no damage strip. With a damage
strip the wall cell has the extra breakpoint at $w_d$, which the mirror cell lacks, unless $w_d$ coincides with a region
boundary. With an edge zone the mirror cell, which has no zone, lacks the breakpoints of the zone columns
as well.

### Newton iteration

The unknowns of all nodes are solved together by Newton's method with the analytic sparse Jacobian
(`scipy.sparse.linalg.spsolve`).

- **Initial state.** Γ is uniform, from the contact splitting V ($e = e^{V/V_t}-1$):
  $\Gamma_0 = -\tfrac12(p_0+n_0) + \sqrt{\tfrac14(p_0+n_0)^2 + n_i^2\,e}$ if e > 0 and 0 otherwise; Ψ is uniform, the
  potential of the neutral material at that splitting minus its equilibrium value. `solve` accepts a starting state.
- **Step.** After the Newton step $(\delta\Gamma, \delta\Psi)$ the step length λ ≤ 1 is the smallest of: 1; the value that
  keeps every Γ above $-\tfrac12\min(n_0, p_0)$ (0.9 of the distance to that floor for a node whose Γ decreases); and
  $2V_t/\max|\delta\Psi|$ when $\max|\delta\Psi| > 2V_t$. λ is not allowed below $10^{-6}$.
- **Convergence.** The update is $\max\bigl(\max|\delta\Psi|,\ V_t\max(|\delta\Gamma|/\Gamma_\mathrm{ref})\bigr)$ with
  $\Gamma_\mathrm{ref} = \max(|\Gamma|,\,10^{-3}\min(n_0,p_0)+1)$; the iteration stops when it is below `tol` (default
  $10^{-12}$) with λ = 1. After `max_iter` (80) iterations without convergence it raises `RuntimeError`.

The edge table is built with a continuation in V inside each illumination row: each solve starts from the state of the
previous voltage (separately for the wall cell and the mirror cell), and each illumination row starts again from the
initial state. There is no continuation in the illumination.

### Terminal current and edge current

The terminal current of a strip is the generation minus the recombination integrated over the strip, in A per cm of
edge, positive when delivered:

$$I(V,s) = q\Bigl[\,s\!\sum G\,\Delta x\,\Delta z - \sum R\,\Delta x\,\Delta z - \sum R_s\,\Delta x_i\Big|_\mathrm{front}
- \sum R_s\,\Delta x_i\Big|_\mathrm{rear} - \sum R_w\,\Delta z_k\Bigr].$$

The currents into the contacts, which the solver also reports, each equal this current at convergence. The
**edge current** is the difference of the terminal currents of the wall cell and the mirror cell,

$$I_e(V,s) = I_\mathrm{wall}(V,s) - I_\mathrm{mirror}(V,s)\qquad [\mathrm{A\ per\ cm\ of\ edge}],$$

both on the same strip. Negative values are losses. A terminal current of the mirror cell divided by W is the current
density of the unit cell, so the difference removes the part of the current that the unit cell would carry in the
strip, and what is left is the cost of the cut.

### Richardson extrapolation

`richardson((a, b, c), ratio=2)` takes values at the mesh widths h, h/2, h/4. With $d_1 = b-a$ and $d_2 = c-b$ it returns
$(c, \mathrm{nan}, |c-b|)$ when $|d_2| \le 10^{-13}|c|$ (round-off) or when $d_1/d_2 \le 0$ (no monotone convergence).
Otherwise the observed order is $p = \ln|d_1/d_2|/\ln 2$ and the extrapolated value is

$$c + \frac{d_2}{2^{p} - 1},$$

returned with p and $|c-b|$ as the difference of the two finest meshes. `edge_table_from_device` does not call this
function; it computes the table at one mesh level (default 1). The function is a helper for checks and for mesh studies.

### Edge table

`EdgeTable(v, suns, i_e)` stores $I_e$ on a grid of voltages and illumination levels (`i_e` has one row per level). It
interpolates by PCHIP in V (extrapolating beyond the grid with the end pieces of the interpolant) and linearly in s, as
{class}`~picaflor.network.UnitCellTable` does: between two levels
$I_e(V,s) = (1-w)\,I_e(V,s_k) + w\,I_e(V,s_{k+1})$ with $w = (s-s_k)/(s_{k+1}-s_k)$, and w outside [0, 1] beyond the first
and last level. A table with one level returns that level for every s. `i_and_di` returns $I_e$ and
$\partial I_e/\partial V$, which the full-cell Newton iteration needs.

`fit_dark(v_lo, v_hi, vt, n_grid)` fits the first illumination row (intended as the dark row, s = 0) with

$$I_e = -J_{0e}\left(e^{V/(n_e V_t)} - 1\right)$$

by a straight line to $\ln(-I_e)$ against V at `n_grid` voltages over [`v_lo`, `v_hi`] (default 0.4 to 0.7 V,
25 points), with $n_e = 1/(\text{slope}\cdot V_t)$ and $\ln J_{0e}$ the intercept. It returns $J_{0e}$ in A per cm of
edge, $n_e$ and the largest relative residual of the model over the fit voltages. $V_t$ is an argument
(default 0.025693 V). The fit assumes a diode over its range: the residual says how well; a range that includes the
high-injection bend, or a voltage grid too coarse for the PCHIP interpolation of an exponential, gives a large residual.

`fit_dark_window(width=0.2, vt, min_points=4)` fits the same model on the window of that width where it fits best. The
windows $[v_k, v_k + \text{width}]$ start at each table voltage $v_k > 0$ and end inside the table. A window needs at least
`min_points` table nodes and a dark current that is a loss at every node; it is fitted at the table's own nodes, without
interpolation. The fit keeps the $-1$ of the model: a straight line through $\ln|I_e| - \ln(1 - e^{-V/(n_e V_t)})$ against V,
repeated with the new $n_e$ until it changes by less than $10^{-14}$ relative (at most 50 times). The residual is the largest
$|I_\mathrm{model}/|I_e| - 1|$ over the nodes of the window. The method returns $J_{0e}$, $n_e$, the residual and the window
$(v_\mathrm{lo}, v_\mathrm{hi})$ of the window with the smallest residual, and raises `ValueError` if no window qualifies.
`fit_dark` and its defaults are unchanged.

### Domain length

The strip length $n_p W$ is chosen by the user; `edge_table_from_device` uses $n_p$ = 4 and `EdgeCell` uses 1 by default.
The table is the edge current of a cell much wider than the length over which the edge acts, which is of the order of
a diffusion length L; a strip shorter than that gives a different value. The package does not increase $n_p$
automatically and does not compute the acting length. An edge-coupling check compares the direct solution of a strip
with two walls with twice the table value (below), and notebook 16 section 2 shows the error against the strip width in
units of L.

### Orientation

The edge current depends on how the cut lies against the lines of the layout.

- **`parallel`**: the edge runs along the lines (fingers), so the cross-section across the layout resolves the regions
  along x. This is what the default `EdgeDevice` does, and it is exact for the 2D cell.
- **`perpendicular`**: the edge runs across the lines (finger ends). The cross-section lies along a line, and the
  surfaces are replaced by their area averages, `EdgeDevice.perpendicular()`: one region per surface with
  J01, J02 and Gsh as area-weighted means, the sheet conductance 1/ρsh as the area-weighted mean of the signed
  conductances (a net sheet resistance of the resulting sign), and the contact conductance 1000/ρc as the area-weighted
  mean (a contact conductance is zero in a region without a contact). The carrier of the averaged contact follows the
  sign of the averaged sheet conductance by the rule of the surface nodes. This is an approximation: on PERC 2D and
  TOPCon 2D (S = 10 and 1000 cm/s, five voltage and illumination points each) the edge current differs from `parallel`
  by at most 10 % (median 2 %, at most 8 % at 1000 cm/s).

For a 2D device no function takes the orientation as an argument. A `perpendicular` table is made by building an
`EdgeCell` from `EdgeDevice.from_pc3d(dev, gen).perpendicular()`. A 3D device resolves both directions of the layout, and
`edge_table_from_device` takes the orientation as `edge_along` ("y" or "x"; section "3D strip" below).

```{figure} ../_static/figures/edge_orientation.svg
:name: fig-edge-orientation
:alt: Two plan views of a cell with fingers along x. (a) The wall runs along the fingers; the edge strip runs across the fingers and resolves them: the parallel orientation, exact. (b) The wall runs across the finger ends; the edge strip runs along a finger and sees the surfaces as their area averages: the perpendicular orientation, approximate.
:width: 90%

The two orientations of an edge (schematic). (a) `parallel`: the wall runs along the fingers and the strip across them.
(b) `perpendicular`: the wall cuts across the finger ends and the strip runs along a finger with averaged surfaces.
```

### 3D strip (after 2.3.0)

A device whose surfaces depend on x and on y (`requires_3d()` is True: rear point contacts, interdigitated back contacts)
has the strip of {mod}`picaflor.edge3d`: $n_p$ mirror-tiled periods in x with the wall or a mirror at x = 0, one period L in y
with mirror planes at y = 0 and y = L, and the wafer in z. The equations are those of the 2D strip with PC3D's own
formulas or the models of the device's `Physics`; the surface nodes have lateral flow in x and in y, and the unknowns are Γ and
Ψ at $n_x n_y n_z$ cell centres, at $n_x n_y$ nodes on each surface and at $n_y n_z$ nodes on the wall. The edge current is

$$I_e(V,s) = \frac{I_\mathrm{wall}(V,s) - I_\mathrm{mirror}(V,s)}{L}\qquad [\mathrm{A\ per\ cm\ of\ edge}].$$

`edge_table_from_device` takes a 3D device and returns the `EdgeTable` of `edge3d.edge_table`: 4 periods, mesh level 0, 8 cells
in z, at least 3 cells in y in a row with a point contact, voltage nodes 0.025 V apart over the range of the voltages given (`v_step`; 0 takes the voltages as given), each node
solved from the previous one. The strip takes the device's `Physics`, the damage strip, the edge zone (uniform along the edge),
surface layouts with rectangles and circles and point, line and plane defects, with the equations of this page and a third
direction; it refuses the options that the 2D cell refuses. {doc}`edge3d` gives the equations, the mesh, the Newton
iteration, the limits and the checks.

### Verification

The edge cell was checked against these references:

- With the wall replaced by the mirror, the edge current is zero to $10^{-12}$ of J·W, and the mirror strip's J(V)
  agrees with picaflor's 2D J(V) at 0, 0.4, 0.55 V and Voc on PERC 2D and TOPCon 2D, after mesh extrapolation, within
  three times the larger convergence difference of the two. picaflor's `solve_voc` differs by about 1 mV from the zero of
  its own terminal J(V), so the zero of J(V) is used.
- Closed forms of the wall recombination in low injection, of the dark case at a fixed splitting and of the
  damage-strip limits agree to a relative error of $10^{-6}$ after extrapolation (below).
- Sweeps of S, $\tau_d$ and $w_d$ (three values each) change the edge current as expected, each change tracked to 1 %
  of the change.
- The Newton residual is at most $10^{-10}$ on PERC 2D and TOPCon 2D, dark and light, at 0, 0.55 V and Voc, and each
  contact current equals the terminal current.

The changes after 2.3.0 were checked as follows.

- With `Physics()` and no zone, the tables equal those of version 2.3.0 bit for bit (2 devices, 4 walls, 2 mesh
  settings, dark and 1 sun).
- With the mirror wall, $I_e = 0$ and the mirror strip's J(V) agrees with picaflor's 2D J(V) within three times its own
  convergence difference, for `Physics.modern()`, for each option alone and for a 2D layout device.
- Closed forms with the modern models where they reduce (radiative, Klaassen, Schenk) agree to $10^{-6}$. With a damage
  strip and radiative recombination the agreement is $1.6\times10^{-5}$, the discretisation error of the partial strip
  ($3.1\times10^{-5}$ in version 2.3.0).
- A refusal names the option; a layout gives the same properties as the column tables; the edge code calls the picaflor
  model classes and defines no model of its own.
- A zone of width 0 equals the table without a zone bit for bit; closed forms hold for a bare zone and for the zone
  lifetime; a zoned strip equals the same strip built through the region tables ($\le 10^{-9}$); the shading is
  counted once. A zone equal to the unit cell's own columns gives the edge current of one more period to
  $6\times10^{-14}$.
- Strips with two walls (width $2 n_p W + 2\times0.1$ cm for $n_p$ = 1, 2, 3, 4, 6, 8, 12, the frame zone at each wall) were
  solved directly and compared with twice the edge current of a long strip: 16 periods on PERC 2D, $\lceil 8L/W\rceil$ periods
  on TOPCon 2D, with S = 1000 cm/s, 0.55 V, one sun, mesh level 0 and 16 cells in z. On PERC 2D ($L$ = 0.0536 cm) the strips of
  7.5, 11.2, 14.9, 18.7, 26.1, 33.6 and 48.5 L differ from twice the long strip by 0.220, 0.072, 0.024, 0.253, 0.222, 0.429
  and 0.207 %. On TOPCon 2D ($L$ = 0.255 cm) no strip reaches 8 L: the widest is 6.9 L, and the strips of 1.3 to 6.9 L differ by
  0.001 % or less. The differences do not fall steadily with the width. These strips were solved with the region averages of
  version 2.3.0 (section "Surface nodes"), which changed the edge current of PERC 2D by 0.28 % at mesh level 0; TOPCon 2D was
  not affected.
- Bulk defects: the summed rate of the cells equals PC3D's totals to $1.6\times10^{-15}$ for every kind, direction and
  place (inside and on a face; one and two periods); a device with the line along y or a plane gives the same edge current in
  the 2D cell and, written with equal rows, in the 3D strip to $1.9\times10^{-14}$; the shift of J(V) that a line of
  $10^{-10}$ A/cm or a plane of $10^{-11}$ A/cm² causes agrees with picaflor's 2D solver at resolutions 60 and 80 within the
  tolerance made of the two convergence differences (largest ratio 0.42); every strength up to the defaults converged.
- Region averages: no node of any device of the checks (2D and 3D, with and without a zone) has an entry between 0 and
  $10^{-9}$ of the largest; moving every region edge by two units in the last place changes the strip currents by
  $6.7\times10^{-16}$ (with the rule of 2.3.0, by $1.6\times10^{-2}$).
- The 3D strip was checked as listed in {doc}`edge3d`.

The closed form for a semi-infinite strip in low injection with uniform generation, no skin losses and
$D\,\Gamma'(0) = S_\mathrm{eff}\,\Gamma(0)$ at the wall, is

$$\Gamma(x) = G\tau\left[1 - c\,e^{-x/L}\right],\quad c = \frac{S_\mathrm{eff}L}{D+S_\mathrm{eff}L},\quad
\text{wall current } q\,S_\mathrm{eff}\,H\,G\tau\,\frac{D}{D+S_\mathrm{eff}L}\ \text{per cm of edge},$$

with $S_\mathrm{eff} = S(p_0+n_0)/(p_0+n_0+2n_i)$, the low-injection limit of the SRH wall law, $D$ the minority
diffusivity, $\tau$ the low-injection lifetime and $L = \sqrt{D\tau}$. The check uses the finite-strip form of this
solution.

The edge-coupling check solves a strip with two cut edges directly and by the network from the mirror-device table
plus two edge tables; the error of the edge-induced current loss is at most 0.065 %.

## Full cell

### Unit-cell table and geometry

The full cell is a lattice of patches. Each patch draws the current $J(V,s)\,A$ of its area A from a
{class}`~picaflor.network.UnitCellTable`, computed by picaflor for the unit cell. The table already contains the lateral
conduction across one pitch: the sheet, the contacts, ρc, and the shading of the fingers by the pitch. The geometry
supplies what the table does not contain:

- every line along the unit cell's invariant direction, whose resistance along its length the table does not contain
  (fingers),
- busbars, wires, ribbons and pads,
- a sheet that carries current over more than one pitch (TCO, emitter, rear metal),
- the outline and the edge.

This split avoids counting a resistance twice. The unit cell of the table must therefore have `series_r = 0`:
`UnitCellTable.from_simulation` raises `ValueError` if the device has a series resistance and stores `series_r` in the
table (0.0 from `from_simulation`, `None` for a table made from arrays). `build` emits a `UserWarning` and continues when the
table's `series_r` is a number other than 0, because that resistance would be counted twice. The case does not verify that the
table excludes what the geometry supplies, and `FullCellCase.tables`, a mapping from a
region to a table name, is documentation that the code never reads. Whether the geometry and the table overlap
is the user's responsibility.

### Lattice and patches

The outline is a rectangle $l_x \times l_y$, a rectangle with the four corners cut by a leg `chamfer`
(pseudo-square), or a polygon. The lattice has `nx` × `ny` lattice cells, uniform or with given edge positions `x_edges`,
`y_edges`. A lattice cell is active when its centre is inside the outline (point-in-polygon test). Each active lattice cell is a patch of
area $A_{ij} = \Delta x_i\,\Delta y_j$ with a **junction node**; its illumination is

$$s_{ij} = s^\mathrm{map}_{ij}\,\bigl(1 - \min(\mathrm{shade}_{ij}, 0.99)\bigr)\,\bigl(1 - e^\mathrm{map}_{ij}\bigr),$$

with $s^\mathrm{map}$ the illumination map (`Maps.illumination`, suns), $e^\mathrm{map}$ the extra shading
(`Maps.extra_shading`, fraction) and $\mathrm{shade}_{ij}$ the shaded fraction of the lattice cell from the lines inside it
(below). Both maps are scalars or arrays of shape (ny, nx).

```{figure} ../_static/figures/fullcell_lattice.svg
:name: fig-fullcell-lattice
:alt: A pseudo-square cell of 2 by 2 centimetres with chamfered corners on a lattice of 10 by 10 lattice cells. 96 lattice cells whose centres lie inside the outline are active patches. One finger runs along x through the centre of each lattice row, with a network node in each active lattice cell; a busbar runs along y on a lattice-column boundary with a feed at each end. The exposed sides of the active lattice cells form a staircase that carries the edge elements.
:width: 75%

A full-cell case built into its network (computed from `build`; the inputs are illustrative): a pseudo-square of 2 cm
with 0.3 cm chamfers on a lattice of 10 × 10 lattice cells, a pitch of 0.2 cm. 96 lattice cells have their centre inside the
outline and are patches. A finger runs through the centre of each lattice row; a busbar on a lattice-column boundary is fed
at both ends. The exposed sides (red) carry the edge elements: their staircase is scaled to the perimeter of the outline,
7.297 cm, so the edge lengths add up to 7.297 cm.
```

### Nodes

- A line in a lattice cell uses one node per (grid, lattice cell). On the front grid with `contact` "table" or "tlm" the line node is the
  lattice cell's junction node; with "rho_c" or "none", and on the rear grid, it is a new node. Where two lines cross in a lattice cell
  they share the node, so crossings need no extra node: the resolution at a crossing is the lattice resolution.
- The lattice cells of a line are those with a centre within its extent (a vertical line lies in the lattice column
  containing its x; a horizontal line in the lattice row containing its y).
- A line with `on_boundary` = True along y sits on a lattice-column boundary and has one node per active lattice row; the x
  lines of the neighbouring lattice columns end in half-links to it, and the links of the x lines across the boundary are removed.
- Sheets use the junction nodes of the lattice cells inside their rectangle that carry no TLM line.
- Terminals are nodes held at the plus voltage $V_\mathrm{term}$ or at 0 V (minus); a rear lattice cell without a rear line
  uses one common ground node at 0 V.

### Links

A link between two nodes has a resistance and a name, the **family**, used for the loss breakdown.

**Lines.** The resistance of the part of a line between the fractions $t_0 < t_1$ of its length ℓ is
$R = r_\mathrm{lin}\,\ell\,(t_1-t_0)$ with a given resistance per length; $R = \rho\,\ell\,(t_1-t_0)/A_w$ for a wire of
cross-section $A_w$ (`area`); and otherwise

$$R = \frac{\rho}{c\,h}\,\frac{\ell\,(t_1-t_0)}{w}\qquad\text{or, for a tapered line,}\qquad
R = \frac{\rho}{c\,h}\,\ell\,(t_1-t_0)\,\frac{\ln(w_b/w_a)}{w_b-w_a},$$

with the metal resistivity ρ, the shape factor c, the height h and the widths $w_a$, $w_b$ at the ends of the part (linear
taper from `w0` to `w1`); the taper formula is the exact integral of $\rho/(c\,h\,w(t))$. Consecutive nodes of a line
are joined by the resistance of the part between their centres, in the family of the line.

**Contact of a line with the lattice cell.**

| `Line.contact` | link between the line and the junction node(s) |
|---|---|
| `"table"` | none: the unit-cell table contains the contact; the line node is the junction node |
| `"rho_c"` | one link of resistance $\rho_c/(w\,\ell_c)$ in the family "contact", with the line width w at the node and the length $\ell_c$ of line in the lattice cell |
| `"tlm"` | a link to each of the two neighbouring lattice cells across the line, of resistance (half a neighbouring lattice cell of sheet) + (transfer impedance), families "sheet" and "contact"; the lattice cell of the line is excluded from the sheet |
| `"none"` | no contact (a busbar, a wire collecting only from the lines it crosses) |

For the "tlm" contact the transfer length is $L_T = \sqrt{\rho_c/R_\square}$ and, with the width w of the line, the
transfer impedance per length of one side, in Ω·cm, is

$$Z = \frac{\sqrt{\rho_c R_\square}}{\tanh\bigl(w/(2L_T)\bigr)},\qquad
Z_1 = \frac{\sqrt{\rho_c R_\square}}{\tanh\bigl(w/L_T\bigr)}\ \text{if one-sided}.$$

A link joins the line node to the junction node of each neighbouring lattice cell across the line, with the resistance
$R_\square\,(\Delta_\perp/2)/\ell_c + Z/\ell_c$ (Z is $Z_1$ for a one-sided line), where $\Delta_\perp$ is the size of that
lattice cell across the line, $\ell_c$ the length of the line in the lattice cell and $R_\square$ the sheet resistance of the sheet at the
neighbouring lattice cell's centre. A neighbour is skipped if it is outside the outline, inactive or not covered
by a sheet. For $\rho_c \le 0$ the impedance is 0.

**Feeds.** A line with `feed` "start", "end" or "both" is joined at those ends to a terminal node through the resistance
`r_feed`, or half a lattice cell of the line if `r_feed` is not given. The terminal is plus for a front or `rear_p` line and minus
otherwise. A line on a lattice-column boundary uses half the lattice-row spacing of the line; with `feed` "all" every lattice row is joined to the
terminal through zero resistance.

**Busbars on column boundaries.** For each active row, the busbar node is joined to the x line that crosses the boundary on
each side through half a lattice cell of that line (its resistance per length times half the lattice cell width, or the integral for a
tapered line); consecutive rows are joined by the busbar's resistance per length times the row height.

**Sheets.** Adjacent lattice cells inside a sheet are joined in x by
$R_\square\,(x_{c,i+1}-x_{c,i})/\Delta y_j$ and in y by $R_\square\,(y_{c,j+1}-y_{c,j})/\Delta x_i$, in the family
"sheet", for the conduction directions chosen (`directions` "xy", "x" or "y"; "y" gives no coupling along the lines). A
side listed in `feed` ("left", "right", "bottom", "top") joins each exposed lattice cell on that side to the terminal through half a
lattice cell of the sheet: $R_\square\,(\Delta x_i/2)/\Delta y_j$ for the sides along x and $R_\square\,(\Delta y_j/2)/\Delta x_i$
for the others. The terminal is plus for a front sheet and minus otherwise.

**Pads.** A pad joins the node at its position to a terminal through zero resistance, so the nodes merge.

**Half and segmented cells.** A half, a third or a segmented cell is a smaller outline with its own `lx`, `ly`, lattice and
lines. Version 2.3.0 had a `Cut` object that blocked the links across a line; it is removed (after 2.3.0), because a
busbar on a lattice-column boundary ignored it. `FullCellCase.from_dict` accepts a missing or empty `cuts` key, which the cases saved
by version 2.3.0 contain, and raises `ValueError` for a non-empty one.

**Shading.** A line with a node in a lattice cell adds the shaded fraction $s_w\,\ell_c/A_{ij}$ to the lattice cell, where $s_w$ is
`shade_width` or, if it is not given, the width of the line at its midpoint. A line whose shading the unit-cell table
already contains has `shade_width = 0`. A line on a lattice-column boundary (`on_boundary`, along y; after 2.3.0) adds
$\tfrac12 s_w/\Delta x_i$ to each of the two neighbouring lattice columns $i$, in every active lattice cell of the lattice rows that it covers, where
$\Delta x_i$ is the width of lattice column $i$. A line with `in_edge_zone` adds no shading, in a lattice cell or on a boundary: its shading is
the `transmission` of the edge zone ({doc}`edge_and_full_cell`). The clip $\min(\mathrm{shade}, 0.99)$ applies to the sum.
Before this change a line on a lattice-column boundary was not shaded, so a boundary line with a width and no `shade_width` has
more shading now; every case that sets `shade_width = 0` is unchanged.

### Patch current

Each patch is an element between its junction node (top) and the rear node (bottom, the rear grid node of the lattice cell or the
common ground) with the voltage $V_j$ = $V_\mathrm{top} - V_\mathrm{bot}$ and the current

$$I_{ij} = J(V_j, s_{ij})\,A_{ij},\qquad \frac{\partial I_{ij}}{\partial V_j} = \frac{\partial J}{\partial V}\,A_{ij}$$

from the table (PCHIP in V, linear in s). In an interdigitated back contact (`ibc` = True) the lattice rows come in
pairs: a patch joins the node of the p line in the even lattice row and the node of the n line in the odd lattice row below it,
with the area of both rows and the mean of their illuminations; the junction nodes are inert.

### Edge elements

An active lattice cell side is exposed when its neighbour lies outside the lattice, or in an inactive lattice cell. The
edge length $\ell_{ij}$ of a lattice cell is the sum of the lengths of its exposed sides, restricted by `EdgeLaw.sides`: "all",
"x" (the sides whose neighbour is in the x direction) or "y". For an outline with a chamfer or a polygon the staircase
length is scaled to the true perimeter: every $\ell_{ij}$ is multiplied by $P/\ell_\mathrm{stair}$, with
the perimeter P and the staircase length $\ell_\mathrm{stair}$ of all exposed sides, whatever `sides` says. The sides that
`sides` selects therefore receive their share of the true perimeter: a 4 × 4 cm cell with 1 cm chamfers (perimeter
13.657 cm) has an edge length of 13.657 cm for "all" and 6.828 cm for each of "x" and "y". Version 2.3.0 gave the full
perimeter for "x" and "y" as well. A rectangle is not scaled.

An edge element sits between the same two nodes as the patch and has a current from

- the **edge table**, $I = I_e(V_j, s_{ij})\,\ell_{ij}$, with the table of the solver (the argument of `build`, or
  `case.edge_table`), or
- the **diode law**, $I = -J_{0}\,\ell_{ij}\left(e^{V_j/(n V_t)} - 1\right)$ with $J_0$ in A/cm, $V_t = k_B T/q$ for the
  temperature `case.temperature` (298.15 K) and the exponent limited to 200,

and none when `EdgeLaw.kind` is "none". An edge law "table" without an edge table gives no edge current; `build` emits a
`UserWarning` and continues. `FullCell.edge_table` in {mod}`picaflor.network` replaces the scalar
`j0_edge` of the grid network by an edge table; giving both raises `ValueError`.

### Rear

A lattice cell has an equipotential rear at 0 V unless the case has lines on `grid` "rear" (a rear grid like that of
{class}`~picaflor.network.RearGrid`: rear fingers and busbars with their own nodes, fed to the minus terminal) or the lattice cell is
an IBC with the grids "rear_p" and "rear_n" (plus and minus). The patch current then flows between the front junction
node and the rear grid node of its lattice cell.

### Network equations

Nodes joined by zero-resistance links are merged (union-find); a link between the plus and the minus terminal raises
`ValueError`. The unknowns are the voltages of the merged groups that are not terminals. With the conductance matrix
$G$ of the links with R > 0 and the source vector $b$ from the links to the plus terminal, the Kirchhoff condition at every
unknown node is

$$F(\mathbf v) = \sum_{\text{elements at the node}} \pm I_k(V_{j,k}) - \left(G\mathbf v - \mathbf b\right) = 0 ,$$

with plus for the top node and minus for the bottom node of each element. Newton's method with the sparse Jacobian
$G - \operatorname{diag}(\partial I) + \text{off-diagonal terms}$ solves it, starting from $V_\mathrm{term}$ at every node
(or from a given vector). The step is damped, $s = \min(1, 2V_t/\max|\delta v|)$ with $V_t = k_B T/q$ at
`case.temperature`. The iteration stops when $\max|\delta v| < \mathrm{tol}\cdot\max(1, \max|v|)$ ($10^{-12}$) with a full
step, and raises `RuntimeError` after `max_iter` (100) iterations. The terminal current is the sum of all element
currents, positive when delivered. `residual` gives the Kirchhoff residual of the last solution at every unknown node.

`light_iv(p_in, v_hi)` finds $I_{sc}$ at $V_\mathrm{term}$ = 0; raises the trial voltage from 0.5 V in steps of 0.05 V until the
current is not positive, up to `v_hi` (an error beyond); finds $V_{oc}$ by Brent's method on that bracket; and the
maximum power point by a bounded scalar minimisation of $-V\,I(V)$ on $[V_{oc}/2, V_{oc}]$. It returns Isc, Voc,
Vmp, Pmax, FF = Pmax/(Voc Isc) and the efficiency $100\,P_\mathrm{max}/(p_\mathrm{in} A)$ with A the area of the patches
(cm²) and `p_in` in W/cm² (0.1 for one sun).

### Losses

`losses()` returns the powers of the last solution, in W:

- `terminal` = $V_\mathrm{term}\sum I$,
- `cells` = $\sum I_{ij}V_{j}$ over the patch elements and `edge` the same over the edge elements,
- `links`, the dissipation $\sum I_\mathrm{link}^2 R_\mathrm{part}$ of each **family** (the family of each line such as
  "finger" or "busbar", "sheet", "contact", "pad"), with `links_total` their sum,
- `closure` = `terminal` − (`cells` + `edge` − `links_total`), which is zero to round-off.

A link with two parts, such as a TLM contact link, is divided between its families by the part resistances.

`losses()` holds no shading loss and no contact loss: the shading changes the illumination of the patches and enters the
terminal power, and the loss it causes is a difference of two solutions. `fullcell_workflow.feature_losses(case, table,
edge_table=None, p_in=0.1)` computes the three differences. It runs the case as given and three times with one feature
switched off, on copies of the case: shading off (every line's `shade_width` and `maps.extra_shading` set to 0), contacts off
(every line's `rho_c` set to 0, which covers the "rho_c" and "tlm" contacts; a contact inside the unit-cell table,
`contact="table"`, cannot be switched off this way and is not in the number) and the edge off (`EdgeLaw("none")`). It returns
the maximum power of the case (`pmax`), of the three runs (`pmax_without`) and the differences `shading`, `contact` and `edge`
in W, positive when the feature loses power. The edge loss of notebook 16 (section 3) is the same difference.

### Generators

`from_fullcell(fc)` builds the case of the grid network of {doc}`network` from a `FullCell` (fingers along x with the
contact in the table, busbars on column boundaries, pads, edge diode law, rear grid) and returns the case and the table; the
light I–V and the node voltages equal those of `FullCell` to $10^{-12}$.

The designs of the app against which the integrator was compared are built from these functions, which return a
case for a unit that carries one term of the loss of the design:

| function | design | term |
|---|---|---|
| `finger_unit(r_sheet, l, f, length, rho_c, rho_m, c, t)` | P1, P2, P4, P7: one finger and the TCO between it and its neighbours | sheet ("TCO"), contact, finger |
| `bus_unit(r_lin, strip, length)` | P1, P2, P4: a busbar or wire that collects the current of a strip | busbar or mesh |
| `edge_strip(r_sheet, a, fc, rho_c, edges)` | P5: a TCO strip contacted along one or two edges | sheet, contact |
| `opening_rect(r_sheet, a, b)` | P3, P6, P8: a rectangular opening collected on all four edges | sheet |

`ibc_case(...)` builds an interdigitated back-contact cell (p fingers on even lattice rows, n fingers on odd lattice rows, a p busbar at
the left edge and an n busbar at the right edge). A busbarless cell is a wire (a line with `contact` "none" along y)
crossing the fingers; a tapered line is a line with `w1` different from `w0`; a half or segmented cell is a smaller outline. These have no closed form in the app and are checked by the closed forms of their parts and
by an independent continuum solver (see Verification).

### Case description

A `FullCellCase` holds `outline`, `nx`, `ny`, the lists `lines`, `sheets`, `pads`, the `maps`, the `edge` law,
optional `x_edges`, `y_edges`, the `temperature`, the `tables` documentation, a `name`, an `edge_table` object and the
`ibc` flag. `to_dict()` returns nested dictionaries, lists and numbers (NumPy arrays become lists, and the `edge_table`
object is dropped), `to_json()` the JSON text, and `from_dict()` and `from_json()` rebuild the case. An `EdgeLaw` of kind
"table" keeps its kind in the file, but the table object is not stored: it is given again to `build` or `full_cell`.
The diode law has the defaults $n$ = 2 and `sides` = "all". All lengths are in cm,
resistances in Ω, sheet resistances in Ω/sq, resistivities in Ω·cm, contact resistivities in Ω·cm², currents in A and
current densities in A/cm².

### Workflow

`full_cell(dev, case, voltages, suns, wall, ...)` calls, in this order: `UnitCellTable.from_simulation(Simulation(dev),
voltages, suns)`; `edge_table_from_device(dev, wall, voltages, suns, edge_periods, edge_level, gen)` if a wall is given and
no edge table (`edge_periods` and `edge_level` default to None, the defaults of each path: 4 and 1 for a 2D device, 4 and 0 and
the voltage nodes of `edge3d.edge_table` for a 3D device); `build(case, table, edge_table)`; `light_iv(p_in)`; a solution at the maximum power point; and returns
the light I–V, the losses at that point, the solver and the two tables. Both tables are on the same grid of voltages and
illumination levels, and are cached in the process by the device (its `repr`), the wall and the arguments.

### Verification

The full cell was checked against these references:

- The H-pattern case of the grid network reproduces `FullCell` (light I–V, node voltages) to $10^{-12}$.
- Closed forms of a line with uniform current, a tapered line, a sheet fed at one edge and a wire.
- The golden vectors of the TCO app (uniform current, no lateral coupling) agree within $10^{-6}$: the worst relative
  error is 5.1e-7 (P3, P6, P8); P1 5e-10 and 2.9e-9, P2 1.4e-9, P4 2.8e-9, P5 3.7e-11, P7 2.2e-10; P8 for apertures
  of aspect ratio at most 4.
- An independent continuum solver on a finger–sheet–busbar design, mesh-extrapolated: Isc differs by 1.3e-15
  (relative), Voc by 7.5e-5 mV and FF by 3.9e-8, with a unit-cell table on a 1.25 mV grid; a wire design and six
  resistance sweeps agree within 1.2e-4 (against a limit of 1 %).
- An edge-coupling strip with two cut edges: error at most 0.065 %.
- Kirchhoff's law at every node, closure of the losses, symmetry and the zero-resistance limit.

With a table on a 10 mV voltage grid the Voc of the continuum comparison was 0.0138 mV low, which is the PCHIP interpolation of the
exponential in the table; the 1.25 mV grid removed it. The interpolation of the table limits the Voc of a coarser grid.

## Differences from PC3D and from the intended design

| item | PC3D or the intended design | code |
|---|---|---|
| bulk equations | PC3D's Ψ and Γ equations with $D_\mathrm{amb}$ and $L^{-2}$ | the continuity equations for $J_p$ and $J_n$ directly; the same physics, no splitting constant |
| surface lateral stencil | nine-point bilinear stencil of PC3D's surface equations | three-point stencil in x |
| mesh grading | graded geometrically towards the wall | tanh grading in each segment |
| domain length | $n_p$ grown until $I_e$ changes by less than $10^{-4}$; the acting length reported | $n_p$ chosen by the caller; no acting length |
| continuation | in V and s from the equilibrium state | in V within each illumination row from the uniform initial state |
| Richardson extrapolation | applied to the edge table | a helper; the table is at one mesh level |
| orientation | `parallel` and `perpendicular` tables | 2D: `parallel` by default, `perpendicular` through `EdgeDevice.perpendicular()`; 3D: `edge_along` "y" or "x" |
| table and geometry | the case declares what the table excludes and a mismatch raises an error | `from_simulation` raises for `series_r ≠ 0` and `build` warns for a table that carries one; `tables` is not read |
| shading and contact losses | computed as differences with and without the term | `losses()` lists link families only; `feature_losses` computes the differences |
| edge cell physics | the options of `Physics` | the options of the 2D solver except the thin-layer stack, the MS minority path and the two resistive networks; 2D layouts; a 3D cell through `picaflor.edge3d` with the same options, layouts with rectangles and circles, the damage strip and the zone (after 2.3.0) |
| bulk defects | PC3D's rate on the solver's nodes, updated with damping factors in its iteration, zero where Γ ≤ 0 | the same defects on the boxes of the solver's nodes, spread over the finite-volume cells; the diode law on both sides of Γ = 0 inside the Newton system (after 2.3.0) |

The first two rows are differences of method with the same physics. The other rows are limits of the present version: the
domain length, continuation, Richardson extrapolation, orientation, mesh grading, the table and geometry, the loss
breakdown and the physics options.

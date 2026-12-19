# Full-cell network

PC3D, like Quokka3's unit-cell solvers, simulates a **unit cell**: a small box between mirror planes, standing for an
infinite, uniformly illuminated cell with equipotential metal. A real cell has fingers and busbars of finite
resistance, pads where it is connected, edges that recombine, and often non-uniform light (shading by the busbars, a
gradient across a module, a partially shaded cell). {mod}`picaflor.network` adds these by the usual
two-level approach. picaflor's unit cell provides the local current–voltage characteristic, and a resistive grid
network connects many such patches.

## The unit-cell table

{class}`~picaflor.network.UnitCellTable` stores the terminal current density J(V, s) of a unit cell (A/cm², positive
when delivered):

- V is the voltage of the patch's front grid against the rear;
- s is the local illumination in suns (s = 0 is dark).

`UnitCellTable.from_simulation(sim, voltages, suns)` fills it by solving picaflor's unit cell at each voltage, with the
generation scaled by each s. The unit cell's own series resistance must be 0: the grid supplies it. Between the
tabulated points J is interpolated by PCHIP in V (shape-preserving, with a continuous derivative for Newton's method)
and linearly in s. At a tabulated point the table returns the stored value exactly.

## The grid

{class}`~picaflor.network.FullCell` describes a rectangular cell, Lx × Ly (cm):

- **Fingers** run along x, one per pitch p = Ly/n_fingers, at y_j = (j + ½)p, the centre of lattice row j (coordinates and
  terms: {doc}`geometry`, {ref}`fig-unitcell-to-row`). Each finger is split into nx lattice columns of width Δx = Lx/nx,
  with a node at each lattice-column centre (the midpoint rule). Neighbouring finger nodes are
  joined by r_finger·Δx (r_finger in Ω/cm).
- **Busbars** run along y at positions `busbars_x`, which must lie on lattice-column boundaries. A busbar node sits where it
  crosses each finger, and the finger nodes on either side join it through half a lattice column of finger,
  r_finger·Δx/2. Neighbouring busbar nodes are joined by r_busbar·p.
- **Pads** join the busbars to the terminal at the cell's ends (`pads="both ends"`, `"start"`, `"end"`) through half a
  pitch of busbar, or at every crossing (`"all"`, an ideal busbar). A link of zero resistance merges its two nodes
  into one unknown.
- **Patches.** Each finger node draws the current of its patch, Δx·p wide: I = J(V_node, s_node)·Δx·p.
  `illumination` (suns per node) and `shading` (fraction removed per node) give s_node.
- **Edges.** Each node on the perimeter (`edges="all"`, `"x"`: finger ends, `"y"`: outer finger rows, `"none"`)
  loses an edge recombination current J0_edge·ℓ·(e^{V/n_edge·kT} − 1), with ℓ its length of edge. Without a rear
  grid the rear is equipotential at 0 V.

## The rear grid

`FullCell(rear_grid=RearGrid(r_finger, busbars_x, r_busbar, pads))` adds a rear metal grid on the same
patches: one rear finger per lattice row, along x at the front fingers' y positions, over the same nx lattice columns, with the
front grid's rules for busbars, pads and zero-resistance links. Each patch then sits between a front node (V_f) and
a rear node (V_r): it delivers I = J(V_f − V_r, s)·Δx·p into the front grid and draws the same current from the rear
grid; the edge J0 acts on V_f − V_r too. The front pads are at the terminal voltage, the rear pads at 0 V, and
Newton's method solves the front and rear node voltages together. A rear grid whose links are all of zero resistance
leaves V_r ≡ 0 and the present solve. `rear_link_losses()` returns the ohmic power in the rear grid of the last
solve, `last_rear_v` its patch voltages.

r_finger is per lattice row: a rear with k fingers per front pitch (the usual bifacial layout) enters as the single
finger's resistance per length divided by k.

Kirchhoff's current law at every node is solved by Newton's method with a sparse Jacobian. Steps are limited to
2kT per iteration. `solve(V_term)` returns the node voltages and the terminal current. `light_iv(p_in)` returns Isc,
Voc, the maximum-power point, FF and efficiency of the whole cell (Voc by bracketing, the maximum power by a bounded
scalar search). `link_losses` returns the ohmic power in the grid.

## Validation

- **Identical patches.** With uniform light, no edges and zero grid resistance, the full cell equals the unit
  cell's table to 4 × 10⁻¹⁶.
- **Finger loss.** For a current source on a resistive finger, the network's power loss agrees with the closed form
  I²R/3 within the midpoint rule's error, which falls as nx⁻² (1.2 × 10⁻⁵ at the resolution used).
- **Full cell.** A 2 × 2 cm PERC cell with finger resistance, a 30 % illumination gradient and edge recombination
  agrees with an independent continuum solver (one ordinary differential equation per finger, solved with
  `solve_bvp`) in Voc, Jsc and FF to round-off.
- **Rear grid**. No rear grid and an ideal rear grid give the present network bit for bit. A rear
  finger's and a rear busbar's losses agree with the closed form to 1.2 × 10⁻⁵ at 200 nodes and to 2 × 10⁻¹⁶ after
  Richardson extrapolation. The two-grid cell (rear finger 1 Ω/cm) agrees with an independent continuum solver of a
  front and a rear finger per finger half to 3 × 10⁻¹¹ in current and 5 × 10⁻¹¹ mV in Voc (Richardson over 40, 80
  and 160 nodes per half), and a sweep of the rear finger resistance tracks it to 3 × 10⁻⁸ of each change.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L38 <limit-l38>`.

- Without `rear_grid` the rear is an equipotential at 0 V. The rear grid uses the front grid's patches: its fingers
  run along x at the front fingers' rows (a denser rear grid enters through its resistance per lattice row).
- Each patch follows the unit-cell table, which assumes the local structure repeats. The table carries no lateral
  current between patches except through the grid; gradients over distances comparable to the diffusion length
  are not resolved.
- The edge J0 is an input: the unit cell has no recombining side face. The edge cell ({doc}`edge_and_full_cell`) computes the
  edge current from a wall recombination velocity or a wall J0, which are inputs of that model.
- Steady state; no thermal coupling.

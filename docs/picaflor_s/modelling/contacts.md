# Contact modes

[VBA: Solver.InitializePhi, SolveNodes; Functions.Contact, LateralCurrent, CurrentDensity]

The box has no metal. A **contact** is a set of nodes where a carrier's quasi-Fermi potential is held at its initial
value; the contact mode sets the nodes, the carrier and the reported quantities. `voltage` is in V, except in
Lateral mode (mV).

| mode | φ_p held at | φ_n held at | initial φ_p, φ_n | output |
|---|---|---|---|---|
| Bipolar | bottom plane if the wafer is p-type, else surface nodes | surface nodes if the wafer is p-type, else bottom plane | +V/2, −V/2 | R_tot at V |
| Floating | bottom plane | bottom plane | +V/2, −V/2 | R_tot at V |
| Open | nowhere | nowhere | ±V_oc/2 | R_tot = G, the splitting |
| FlatBand | (not solved) | (not solved) | +V/2, −V/2 | R_tot at uniform splitting V |
| Lateral | left and right faces (x = 0, x = W), surface carrier only | — | ramp of the surface carrier | lateral current I |

## Bipolar

The **wafer's minority carrier** is held at the surface nodes and its **majority carrier** at the bottom of the box:
for a p-type wafer, φ_n = −V/2 on the surface and φ_p = +V/2 at the bottom. This is the condition of a diffused
emitter (opposite type) at forward bias V: the emitter's majority carrier is extracted at the surface as by a contact,
and the junction sits inside the box. The solve gives the recombination of the emitter, the space-charge region and the
wafer part of the box at junction voltage V. It is the default of the Recombination macro.

For a surface of the wafer's own type (a high–low junction, no diffusion) Bipolar holds the wafer's minority carrier at
the surface, which is not a physical condition there; use Floating.

## Floating

Both quasi-Fermi potentials are held at the bottom plane, V apart; the surface floats. The bottom plane is then a
quasi-neutral wafer at implied voltage V, and the solve gives the recombination of everything above it — the
"dark saturation current of a passivated surface" of lifetime and J0 measurements. Use it for high–low junctions
(n⁺ on n, p⁺ on p), undiffused passivated surfaces, and diffused emitters that are not contacted.

## Open

No contacts. The initial splitting is

$$V_\mathrm{oc,0} = V_t\ln\frac{G\,|N_\mathrm{wafer}|\,\tau_n}{n_i^2}\qquad(0\ \text{if any factor is zero}),$$

and at the start of every outer iteration the splitting is shifted by V_t ln(G/R_tot), until R_tot = G. It needs light:
with no generation PC3S posts "null" and {meth}`~picaflor_s.PC3S.solve` returns `converged=False, note="null"`. The result
is the open-circuit state of the box alone (wafer part included), not of a cell.

## FlatBand

Uniform splitting V (φ_p = V/2, φ_n = −V/2 everywhere); only Poisson's equation is relaxed (the flat-band loops), then
the recombination is evaluated. It is the "uniform quasi-Fermi level" approximation: no transport limitation, a lower
bound on the recombination at implied voltage V. Comparing it with Floating gives the weight of transport in the diffused
layer.

## Lateral

Only the majority carrier of the **surface layer** (holes for a p-type surface) is solved; the other quasi-Fermi
potential stays at 0. Its potential is held on the whole left face (+V/2) and the whole right face (−V/2) of the box,
with a linear ramp as the initial guess; illumination is forced off. The output is the current through the mid-plane
x = (M_x/2)Δx,

$$I = \sum_{j,k} w_{jk}\,J_x\,\Delta y\,\Delta z\qquad(\mathrm{A}),$$

with trapezoid weights halved at the box faces and reduced at surface nodes by the area fraction of the cut cell
(1/2 on facets; on pyramids 3/4, 3/8, 1/2, 1/4 at the valley edge, the ridge, the valley corner and the tip; on
inverted pyramids 1/4, 5/8, 1/2, 3/4 at the ridge, the diagonal, the ridge corner and the pit). The box is as long as
it is wide, so V/I is the sheet resistance in Ω/sq ({doc}`macros`). Lateral mode needs at least 2D: a planar surface
is solved as a 2D slab.

# Device architectures

This page lists the silicon cell architectures within picaflor 1.0 and the set-up of each one, from PC3D's
original inputs and the v1.0 extensions. The unit cell is always a rectangular box with mirror-symmetric side faces
({doc}`devices`). Choose the smallest box that, mirrored, rebuilds the cell's pattern.

## Summary

| architecture | 2D/3D | description | extensions used |
|---|---|---|---|
| Al-BSF, PERT (full-area rear contact) | 2D | front finger + full-area rear contact | optional: silicon models, J0(V) |
| PERC with line openings | 2D | rear table: local contacts in a passivated rear | optional: J0(Δn) rear passivation, ρv under the contacts |
| PERL / PERC with point contacts | 3D | rear table or `Circle` features at the cell corners | layouts (circles) |
| Selective emitter, laser lines | 2D/3D | extra regions under and around the fingers | layouts if more than 5 regions |
| TOPCon (front junction, rear passivating contact) | 2D | full-area rear contact with an MIS element | MIS contact, J0(V) front emitter from PC3S |
| TOPCon rear junction, poly-Si front contacts | 2D | as above, with the roles swapped | MIS contact |
| Heterojunction (approximation) | 2D | full-area contacts on both sides, each with an MIS element | MIS contacts |
| IBC with line contacts | 2D | rear layout: emitter, gap, BSF, halos, contacts | layouts |
| IBC with point contacts | 3D | rear layout with circles | layouts |
| Bifacial cells | 2D/3D | rear transmission, rear suns, rear spectral column | — (PC3D) |
| Bottom cell of a tandem | 2D/3D | optical filter on the spectrum, or a user G(z) | optional: user generation |
| Full cell: fingers, busbars, edges, shading | — | unit-cell table + grid network | full-cell network |

## Diffused cells: Al-BSF, PERT, PERC, PERL

These are PC3D's native cells, and notebooks 1 to 3 build them ({doc}`../tutorials/index`). Additions in v1.0:

- **Silicon models** (`Physics.modern()`) for high-lifetime wafers, where intrinsic recombination and band-gap
  narrowing matter.
- **Rear passivation** that depends on injection: `skin_j0_rear` with `skin_j0_x="dn"` (from lifetime-test data,
  J0(Δn)) or `"v"`; or surface SRH with `skin_srh_rear`.
- **Local contacts**: `contact_rv_rear` for the resistance through the local BSF, and point contacts as `Circle`
  features centred on the unit cell's corners (a quarter circle in the box).

## Selective emitters and laser-doped lines

A selective emitter has a heavy diffusion under the finger and a light one between, often with a transition region and
a laser-damaged edge. Each is a region with its own sheet resistance and J01. PC3D's table allows five regions across
the cell, which is often enough in 2D. With more, or with 3D features (dashed lines, dots), use a layout
({doc}`../modelling/layouts`). Run `check_device` to see whether the node grid resolves the narrow regions.

## TOPCon and other passivating contacts

A tunnel-oxide passivating contact (SiO₂/n⁺ poly-Si, or p⁺ poly-Si) collects majority carriers over the whole surface.
They tunnel through the oxide everywhere, then flow laterally in the poly-Si to the metal fingers. In picaflor:

- describe the surface as **one full-area contact** (`contact` > 0 everywhere), with ρc for the poly-Si/metal stack
  and J01 for the passivation quality (a few fA/cm²);
- put the oxide in series as an **MIS element**: `mis_rear=(φ_B, P_t, A*, ρ_par)`, with A* for the collected carrier.
  P_t ≈ 1 with φ_B ≈ 0.4–0.5 eV gives a low-loss contact; a thicker oxide (smaller P_t) or a higher barrier
  produces the S-shaped I–V of a blocking contact;
- for a front boron emitter, derive J0(V) from PC3S (`picaflor_s.coupling.j0_table`) and use it with
  `skin_j0_front`, `skin_j0_x="v"`;
- or describe the contact by Quokka3's transport-layer law, `tls_rear=(φ_B,el, A*_el, A*_hol, Δ_el, Δ_hol)`:
  the band offsets set its selectivity, the barrier its resistance; and put the oxide's resistance at every
  node of the poly-Si with `skin_rv_rear` ({ref}`tls-contacts`, {ref}`skin-vertical-resistance`).

Neglected: the lateral resistance of the poly-Si between fingers (small at 30–100 Ω/sq and ~1 mm pitch;
add it to Rs if needed), and parasitic absorption in the poly-Si, which goes into the rear optical inputs.

Example notebook 5 builds such a cell step by step; notebook 13 uses the transport-layer law and the vertical
resistance at every node.

## Heterojunction cells (approximation)

A silicon heterojunction (a-Si:H(i)/a-Si:H(p, n)/ITO on both sides) has no diffusion in the wafer. Within picaflor's
conductive-boundary model it can be **approximated** as:

- full-area contacts on both faces, with ρc for the contact stack (ITO/a-Si:H and metal) and J01 for the passivation;
- an MIS element on each face for the transport barrier of the heterointerface (the band offset and the
  intrinsic layer), with φ_B and P_t fitted to measured or TCAD contact behaviour; or, closer to Quokka3, a
  transport-layer selective contact (`tls_*`) whose offsets block the other carrier;
- the ITO's lateral resistance outside picaflor: in Rs, or with the full-cell network.

picaflor does not solve the heterointerface band structure; the approximation describes the contact's I–V, not its
physics.

## Interdigitated back contact (IBC)

The smallest unit cell of an IBC cell with line contacts is **half a pitch**: from the middle of a p contact (x = 0)
to the middle of the neighbouring n contact (x = W). Inside it, the rear holds:

- the emitter stripe from x = 0;
- a gap;
- the BSF stripe up to x = W;
- halos and contacts on top, centred on the mirror planes (each is half its true width in the box).

The front is one uniform layout background (the front-surface field and the optics). With point contacts, use a
square box with circles at opposite corners (3D). Example notebook 4 builds both and runs a pitch study.

Version 2.1 adds two IBC-specific options: a transport-layer selective stack per contact polarity (`tls_rear` for the hole
contacts, `tls_n_rear` for the electron contacts; {ref}`tls-contacts`) and the fingers' own resistance inside the
unit cell (`metal_rear`, lines along y to pads at y = 0 and y = L; {ref}`unit-cell-metal`). Example notebook 13 uses
both.

## Bifacial cells and albedo

PC3D's inputs already cover bifacial operation:
- the rear area transmission of each rear region (`trans`, 0 under metal);
- the rear column of the spectral transmission table;
- the rear illumination (`rear_suns`).

PC3D quotes efficiency against the total incident power (front + rear).

## Bottom cells of tandems

PC3D v1.7's optical filter (`with_optical_filter`) multiplies the incident spectrum by a transmission column, standing
for a top cell that absorbs the short wavelengths. For a filtered spectrum computed elsewhere (transfer-matrix,
ray tracing), give the bottom cell's generation directly as a user G(z) ({doc}`../modelling/generation`). A
two-terminal tandem with a lumped top cell, connected in series with luminescent coupling, is in {doc}`../modelling/tandem`.

## Full cells

A unit cell assumes an infinite, uniformly illuminated cell with equipotential metal. The full-cell network
({doc}`../modelling/network`) adds:
- finger and busbar resistance;
- the position of the pads;
- recombination at the cell edges;
- illumination and shading maps.

It is built on a unit-cell table computed by picaflor. Use it for busbar and finger optimisation, half-cells with cut
edges, partial shading, and the gap between unit-cell and cell efficiency.

## Architectures outside picaflor

- Doping gradients in the bulk (graded wafers, bulk diffusions, epitaxial layers), and space-charge regions that
  reach far into the bulk. The bulk is quasi-neutral and uniformly doped ({doc}`../limits`).
- Metal-wrap-through cells, and other features that break the mirror symmetry of the unit cell (except at the
  full-cell level, through the network).
- Rear metal grids with their own resistance as a grid of fingers and busbars in the unit cell: the full-cell network
  has a rear grid ({doc}`../modelling/network`), and the unit cell a resistive metal of lines or a sheet
  ({ref}`unit-cell-metal`).
- Non-silicon absorbers that need different physics. Other materials can be approximated by their α, D, τ and n_i,
  within the same assumptions.
- Transient behaviour in 2D and 3D, large-signal transients, impedance, and temperature distributions (small-signal
  PCD, TPV and TPC of 1D cells are in {ref}`transient-model`).

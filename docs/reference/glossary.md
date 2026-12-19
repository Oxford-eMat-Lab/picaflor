# Glossary

Accurate EQE
: PC3D's quantum-efficiency method with a light bias and one short-circuit solve per wavelength.

ambipolar diffusivity
: $D_\mathrm{amb}$ = 2DnDp/(Dn + Dp), the diffusivity of electron–hole pairs moving together in high injection; the
  constant
  coefficient of PC3D's Γ equation.

avoidable light-trapping loss
: the generation current an ideal Lambertian wafer would have, minus the device's own
  (`analysis.lambertian_reference`).

bifacial
: illuminated from both sides (`rear_suns` > 0 with a transparent rear).

boron–oxygen (B–O) defect
: a recombination centre of boron-doped Czochralski silicon that forms under light (light-induced degradation) and can
  be deactivated (regeneration); `Physics.bo_defect`.

collection efficiency
: probability that a carrier generated at a point is collected at short circuit; from the reciprocity theorem it
  equals
  the normalised excess pn product of a dark forward-bias solution.

conductive boundary
: a thin surface layer represented by lumped parameters (J0, sheet resistance, contact resistance, optics) instead of
  being resolved by the mesh.

contact mode
: a solve at a fixed voltage between the electron and hole contacts.

current loss analysis (CLA)
: the split of the ideal current (every incident photon one electron) into optical losses, recombination by region and
  the terminal current (`analysis.current_losses`).

DCT-I
: type-I discrete cosine transform: a cosine series on M + 1 evenly spaced nodes including both ends.

edge strip
: the finite-volume cross-section of the cell next to a cut face: $n_p$ periods of the unit cell between the wall and a
  mirror, 2D ({mod}`picaflor.edge`, also called the edge cell) or 3D ({mod}`picaflor.edge3d`); {doc}`../modelling/geometry`.

excess carrier density (Γ)
: n − n0 = p − p0 in the quasi-neutral bulk.

excess potential (Ψ)
: deviation of the electrostatic potential from its equilibrium value.

FELA
: free-energy loss analysis.

finite-volume cell
: a cell of the graded mesh of an edge strip, between two breakpoints; {doc}`../modelling/geometry`.

fit mm
: a column (or row) unit meaning "share the remaining width equally".

fixed charge (Q_f)
: charge per area in a passivation layer, which bends the bands at the surface and moves the surface carrier densities
  (accumulation, depletion, inversion); `Physics.skin_charge_*`.

Fourier node
: a node of the unit-cell solver, evenly spaced and including both side faces; a surface node is a Fourier
  node on the front or rear surface.

harmonics
: number of Fourier terms per axis; the number of nodes is one more.

haze
: fraction of light that is diffuse (Lambertian) rather than specular.

image-force lowering
: the reduction of a Schottky barrier by the field of the depletion region and the carrier's image charge in the
  metal; `Physics.ms_image_*`.

J01, J02
: saturation current densities of the ideality-1 and ideality-2 recombination terms of a surface region.

Lambertian
: a diffuse angular distribution with radiance independent of direction (intensity ∝ cos θ).

lattice
: the grid of the full cell, `nx` lattice columns by `ny` lattice rows; a lattice row holds one finger at its centre.

luminescent coupling
: the part of a tandem top cell's radiative recombination that the bottom cell absorbs and collects.

mirror plane
: a plane across which nothing flows and beyond which the device continues as its mirror image; the four side
  faces of the unit cell.

mirror reference strip
: the edge strip with a mirror in place of the wall; its current is subtracted from the wall strip's.

MS contact (Schottky contact)
: a metal–semiconductor contact: carriers cross the barrier φ_B by thermionic emission; `Physics.ms_*`.

network node
: an unknown voltage of the full-cell network: the junction node of a patch, a node of a line, a terminal.

node cell
: the area Δx × Δy of the surface that a surface node stands for, centred on the node (half a node cell at a side
  face).

patch
: an active lattice cell of the full cell: it draws J(V, s)·A from the unit-cell table.

PCD
: photoconductance decay: the decay of the excess carriers of a wafer after the light is switched off
  (`transient.pcd`).

period
: one tile of an edge strip: the unit cell's width W in x (the length L along the wall of a 3D strip). Two periods make
  one pitch of a finger at x = 0.

pitch
: the distance at which a line pattern repeats on the cell; 2W for a finger on one side face of the unit cell.

pseudo I–V
: an I–V curve without series resistance, built from open-circuit voltages at varying illumination.

QSSPC
: quasi-steady-state photoconductance: the effective lifetime τ_eff = Δn_av/G under slowly varying light
  (`analysis.qss_lifetime`).

quasi-Fermi potential (φp, φn)
: the potentials whose gradients drive the hole and electron currents; their difference is the local splitting
  (implied voltage).

quasi-neutrality
: equal excess densities of electrons and holes; it replaces Poisson's equation in the bulk.

Richardson constant (A*)
: the prefactor of thermionic emission over a barrier, A/(cm² K²): 112 for electrons and 32 for holes in silicon.

selectivity
: the ratio of a contact's conductance for the carrier it collects to its recombination of the other carrier.

sheet resistance
: lateral resistance of a thin layer, in Ω/sq; signed in PC3D to give the layer type.

skin
: Quokka3's generalisation of the conductive boundary.

Suns-Voc
: open-circuit voltage as a function of illumination intensity.

surface table
: the 5 × 5 regions of a surface, set by five column widths along x and five row lengths along y.

Text-Z model
: optics lumped into the external transmission T_ext(λ) and the path-length enhancement Z(λ); the fraction absorbed in
  the wafer is 1 − exp(−αZW) (`picaflor.textz`).

TLS contact
: transport-layer selective contact: a Schottky-type contact law with band offsets of the layers between metal and
  wafer, which block the carrier the contact does not collect; `Physics.tls_*`, `tls_n_*`.

TPV, TPC
: transient photovoltage and photocurrent: the response of the cell's voltage at open circuit, or its current at short
  circuit, to a small step in the light (`transient.tpv`, `transient.tpc`).

two-terminal tandem
: two cells stacked optically and connected in series, carrying the same current (`picaflor.tandem`).

unit cell
: the smallest box from which the cell is built by mirror reflection; coordinates and terms of every domain:
  {doc}`../modelling/geometry`.

Voc mode
: a solve at open circuit, with the minority-carrier contacts disconnected.

wall
: the recombining cut face of an edge strip at x = 0 (`Wall`).

The terms of the perovskite module (vacancy, Debye length, stabilised and frozen J–V, hysteresis, preconditioning,
skins of a transport layer) are in its own glossary, {doc}`../perovskite/reference/glossary`.


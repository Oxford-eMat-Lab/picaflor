# Modelling guide

The modelling guide describes the physics picaflor solves, how each physical property enters the model and where the
models come from. The first part gives the equations of PC3D v1.7 and PC3S v1.0 as coded, with their numerical
details. Where PC3D's implementation differs from a textbook form or from the published papers, the page says so. The
second part describes the opt-in extensions added since version 1.0. With the extensions off, PC3D's model is
unchanged.

**PC3D and PC3S**

| page | contents |
|---|---|
| {doc}`concept` | the two-region concept: quasi-neutral bulk plus conductive-boundary surfaces |
| {doc}`geometry` | coordinates and terms of the unit cell, the edge strips and the full cell; their meshes; mirror symmetry |
| {doc}`bulk` | the quasi-neutral drift-diffusion equations in the variables Γ and Ψ |
| {doc}`fourier` | the Fourier-series solution of the bulk equations |
| {doc}`boundaries` | the surface flux balance: surface recombination, lateral transport, contacts, Voc mode |
| {doc}`solver` | the iteration, convergence test, 2D/3D choice and resolution rules |
| {doc}`materials` | equilibrium, mobility, SRH and Auger recombination, ni, temperature and doping models |
| {doc}`optics` | photogeneration: specular and Lambertian light, multiple passes, illumination shapes, filter; Text-Z optics |
| {doc}`defects` | point, line and plane bulk defects |
| {doc}`fela` | the free-energy loss analysis |
| {doc}`circuit` | the two-diode circuit model fit |
| {doc}`pc3s` | PC3S (the picaflor-s add-on): drift-diffusion, diffusion and optics inside a textured surface |

**Extensions**

| page | contents |
|---|---|
| {doc}`extensions` | how the extensions enter PC3D's equations, the `Physics` switches, validation approach |
| {doc}`silicon_models` | radiative (Trupke, Altermatt), Niewelt Auger, Klaassen mobility with variable-D equations, Schenk BGN, Couderc n_i; SRH through defect levels, boron–oxygen, lifetime curves |
| {doc}`temperature_models` | silicon models against temperature: band gap, densities of states, n_i, doping-only narrowing, ionisation, mobility, radiative and photon recycling, Auger, SRH laws and defect library, Fermi–Dirac statistics; temperature ranges |
| {doc}`temperature_device` | a cell at another temperature: surfaces and absorption, the preset, sweeps and coefficients, edge cells, metals of a full cell |
| {doc}`free_carrier_absorption` | free-carrier absorption: cross-sections, surface regions and regions per sheet resistance, the pass optics, Text-Z optics, coupling to the solution, the spectrum-table form |
| {doc}`skins` | injection-dependent J0 (Δn or V), surface SRH, J0(V) from PC3S; fixed charge, vertical resistance at every skin node |
| {doc}`contacts` | MIS contacts, vertical resistance under contacts, their numerics and losses; Schottky and transport-layer selective contacts, resistive metal in the unit cell |
| {doc}`layouts` | rectangles and circles per surface, mapping, resolution, the layout check |
| {doc}`generation` | user-defined G(z) and G(x, z), spectral projection |
| {doc}`spectra` | the spectrum table, the ASTM G173-03 spectra on any wavelength grid, the incident power |
| {doc}`luminescence` | PL/EL spectra and images by reciprocity, photon recycling |
| {doc}`network` | full cells: fingers, busbars, pads, edges, illumination maps; a rear grid |
| {doc}`edge_and_full_cell` | the edge cell (recombining wall, cut-edge damage) and the geometry-driven full cell |
| {doc}`edge3d` | the edge of a 3D cell: the strip with the wall, the edge current per length of edge, the edge table, limits and checks |
| {doc}`edge_and_full_cell_equations` | equations and algorithms of the edge cell and the full-cell integrator, and their differences from the design records |
| {doc}`tandem` | two-terminal tandems with a lumped top cell and luminescent coupling |
| {doc}`transient` | small-signal transients of 1D cells: PCD, TPV, TPC |
| {doc}`reverse_bias` | contact voltages below 0 V: the surface unknown of the Newton stage, the bulk below equilibrium, the start from 0 V |

```{toctree}
:hidden:
:maxdepth: 1

concept
geometry
bulk
fourier
boundaries
solver
materials
optics
defects
fela
circuit
pc3s
extensions
silicon_models
temperature_models
temperature_device
free_carrier_absorption
skins
contacts
layouts
generation
spectra
luminescence
network
edge_and_full_cell
edge3d
edge_and_full_cell_equations
tandem
transient
reverse_bias
numerics
```

## Notation

| symbol | meaning | unit |
|---|---|---|
| x, y, z | coordinates of the unit cell: across W, along L, into the wafer from the front (other domains: {doc}`geometry`) | cm |
| W, L, H | unit-cell width, length and thickness | cm |
| N | net bulk doping, signed (N ≥ 0 p-type) | cm⁻³ |
| n0, p0 | equilibrium electron and hole densities | cm⁻³ |
| Γ | excess carrier density: n = n0 + Γ, p = p0 + Γ | cm⁻³ |
| Ψ | excess electrostatic potential (deviation from equilibrium) | V |
| φp, φn | hole and electron quasi-Fermi potentials | V |
| $V_\mathrm{loc}$ | local quasi-Fermi-level splitting, Vt·ln(np/ni²) | V |
| Dn, Dp | electron and hole diffusivities (uniform) | cm²/s |
| $D_\mathrm{amb}$ | 2DnDp/(Dn + Dp) | cm²/s |
| Vt | thermal voltage kT/q | V |
| τn, τp | SRH lifetimes | s |
| $C_a$ | Auger coefficient | cm⁶/s |
| G, R | volume generation and recombination rates | cm⁻³ s⁻¹ |
| J01, J02, Gsh | surface recombination parameters | A/cm², A/cm², S/cm² |
| σ | signed sheet conductance of a surface layer, 1/ρsh | S |
| $G_c$ | contact conductance, 1/ρc | S/cm² |
| q | elementary charge, 1.6021773 × 10⁻¹⁹ C | C |

Internal units are cm, s, V and A throughout.

## Main sources

- P. A. Basore, "Multidimensional Fourier-series solution of the quasi-neutral drift-diffusion equations",
  IEEE J. Photovoltaics 10, 905–911 (2020) — the PC3D solver ({ref}`Basore 2020 <ref-basore2020>`).
- P. A. Basore, "Efficient computation of multidimensional Lambertian optical absorption", IEEE J. Photovoltaics (2019)
  — the PC3D optics ({ref}`Basore 2019 <ref-basore2019>`).
- R. Brendel, "Modeling solar cells with the dopant-diffused layers treated as conductive boundaries",
  Prog. Photovolt. 20, 31–43 (2012) — the conductive-boundary model ({ref}`Brendel 2012 <ref-brendel2012>`).
- P. A. Basore, "3D numerical solutions inside the pyramid", SiliconPV 2021 — PC3S ({ref}`Basore 2021 <ref-basore2021>`).
- The VBA source code of PC3D v1.7 and PC3S v1.0, from which picaflor was ported routine by routine.

The full list is in {doc}`../references`.

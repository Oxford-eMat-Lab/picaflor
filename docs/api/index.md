# API reference

Every public module, class and function of the `picaflor` package, generated from the docstrings. Most users need only
{mod}`picaflor.simulate` and {mod}`picaflor.device` (and {mod}`picaflor.coupling` to write surface parameters into a device).
Docstrings name the PC3D VBA routine each function ports, as `[VBA: Module.Routine]`.

## Running simulations

| module | contents |
|---|---|
| {doc}`picaflor.simulate <simulate>` | The `Simulation` class: set-up of a device and PC3D's macros (single solves, I–V types, EQE). |
| {doc}`picaflor.device <device>` | PC3D devices: the data model, the device file format, surface mapping, illumination maps and the PC3D models that edit a device. |
| {doc}`picaflor.iv <iv>` | I–V sweeps (light, dark, pseudo, Suns-Voc) and their post-processing (Isc, Voc, Pmax). |
| {doc}`picaflor.circuit <circuit>` | The two-diode circuit model fitted after each I–V. |
| {doc}`picaflor.defects <defects>` | Bulk defects and the free-energy loss analysis. |
| {doc}`picaflor.robust <robust>` | The sentences that end a solve or a quantum efficiency that cannot be made; the warnings, among them `ModelRangeWarning`; the register of limitations. |

## Extensions (v1.0)

| module | contents |
|---|---|
| {doc}`picaflor.physics <physics>` | The `Physics` options: opt-in switches saved with the device. |
| {doc}`picaflor.simodels <simodels>` | Radiative, Niewelt Auger, Klaassen mobility, Schenk BGN, Couderc n_i; the bulk physics the solvers use. |
| {doc}`picaflor.tmodels <tmodels>` | Temperature-dependent silicon models, the defect library, photon recycling, Fermi–Dirac statistics, free-carrier absorption, a device and a full cell at another temperature. |
| {doc}`picaflor.skins <skins>` | Injection-dependent J0 tables and surface SRH. |
| {doc}`picaflor.metal <metal>` | Resistive metal in the unit cell. |
| {doc}`picaflor.tandem <tandem>` | Two-terminal tandem with a lumped top cell. |
| {doc}`picaflor.textz <textz>` | Text-Z optics. |
| {doc}`picaflor.spectra <spectra>` | The ASTM G173-03 spectra on any wavelength grid; spectrum tables and photon fluxes. |
| {doc}`picaflor.transient <transient>` | Small-signal transients of 1D devices: PCD, TPV, TPC. |
| {doc}`picaflor.skinrv <skinrv>` | Vertical resistance between bulk and skin. |
| {doc}`picaflor.analysis <analysis>` | Current losses, series resistance, temperature coefficients, optical balance, Lambertian reference, QSS lifetime, fitting. |
| {doc}`picaflor.srh <srh>` | Bulk SRH through defect levels, boron–oxygen, lifetime curves. |
| {doc}`picaflor.contacts <contacts>` | MIS and Schottky contacts, vertical resistance under contacts. |
| {doc}`picaflor.layout <layout>` | General surface layouts and the layout check. |
| {doc}`picaflor.generation <generation>` | User-defined generation profiles. |
| {doc}`picaflor.luminescence <luminescence>` | PL/EL spectra and images, photon bookkeeping, photon recycling. |
| {doc}`picaflor.network <network>` | Full-cell grid network over unit-cell tables. |
| {doc}`picaflor.edge <edge>` | The edge of a cell: a 2D cross-section with a recombining wall, an edge zone, and the edge current per length. |
| {doc}`picaflor.edge3d <edge3d>` | The edge of a 3D cell: the strip with the wall and the edge table of a cell whose surfaces depend on x and y. |
| {doc}`picaflor.fullcell <fullcell>` | Geometry-driven full-cell integrator: lines, sheets, pads and the outline over unit-cell tables. |
| {doc}`picaflor.fullcell_workflow <fullcell_workflow>` | Whole-cell workflow: unit-cell table, edge table and geometry in one call. |
| {doc}`picaflor.quokka3 <quokka3>` | Quokka3 settings writer and results reader. |

## Surface parameters

| module | contents |
|---|---|
| {doc}`picaflor.coupling <coupling>` | Writing surface parameters (J01, J02, Gsh, sheet resistance, spectral transmission) into a PC3D device. |

PC3S is the picaflor-s add-on (`picaflor_s`), with its own API reference: {doc}`../picaflor_s/api/index`, with every function in
one table in {doc}`../picaflor_s/api/functions`. {mod}`picaflor_s.coupling` computes the surface parameters for
{mod}`picaflor.coupling`.

## Physics and numerics

| module | contents |
|---|---|
| {doc}`picaflor.materials <materials>` | Material models: equilibrium, PC1D mobility, recombination, ni(T). |
| {doc}`picaflor.state <state>` | Maps between (Γ, Ψ) and the quasi-Fermi potentials. |
| {doc}`picaflor.lambertian <lambertian>` | Photogeneration with specular and Lambertian light in 2D and 3D. |
| {doc}`picaflor.solver2d <solver2d>` | The 2D solver. |
| {doc}`picaflor.solver3d <solver3d>` | The 3D solver. |
| {doc}`picaflor.solver2d_fast <solver2d_fast>`, {doc}`picaflor.solver3d_fast <solver3d_fast>` | Vectorised solvers, bit-identical (used by the default numerics). |
| {doc}`picaflor.numerics <numerics>` | Numerical options of the solvers (numerics project); defaults: vectorised solvers, sparse surface step and the Newton stage; `Numerics.legacy()`: PC3D's. |
| {doc}`picaflor.outer_newton <outer_newton>` | The Newton stage of the default numerics: PC3D's discrete equations solved by Newton–Krylov after PC3D's iteration. |
| {doc}`picaflor.newton_precond <newton_precond>` | The Newton stage's preconditioner: the bulk's exact response to the surface values and the coupling to the source coefficients. |
| {doc}`picaflor.continuation <continuation>` | Voltage continuation in contact-mode sweeps: failed Newton points solved again from a converged neighbour. |
| {doc}`picaflor.reverse <reverse>` | Reverse bias: the surface unknown of the Newton stage below 0 V and the bulk below equilibrium. |
| {doc}`picaflor.fourier <fourier>` | The DCT-I machinery and depth functions. |

## Support

| module | contents |
|---|---|
| {doc}`picaflor.units <units>` | Physical constants and unit conversions. |
| {doc}`picaflor.data <data>` | Default optical tables and PC3D's table interpolation. |
| {doc}`picaflor.xlsm <xlsm>` | Reading cell values from Excel workbooks without Excel. |

## Development modules

| module | contents |
|---|---|
| {doc}`picaflor.solver1d <solver1d>` | The laterally uniform solver used during development and in the 1D validation of the v1.0 models. |
| {doc}`picaflor.optics <optics>` | Planar optics for laterally uniform devices (development). |
| {doc}`picaflor.cell1d <cell1d>` | A laterally uniform cell (development). |
| {doc}`picaflor.cell2d <cell2d>` | A 2D cell with supplied generation (development). |

```{toctree}
:hidden:
:maxdepth: 1

simulate
device
iv
circuit
defects
robust
physics
simodels
tmodels
skins
metal
tandem
textz
spectra
transient
skinrv
analysis
srh
contacts
layout
generation
luminescence
network
edge
edge3d
fullcell
fullcell_workflow
quokka3
coupling
materials
state
lambertian
solver2d
solver3d
solver2d_fast
solver3d_fast
numerics
outer_newton
newton_precond
continuation
reverse
fourier
units
data
xlsm
solver1d
optics
cell1d
cell2d
```

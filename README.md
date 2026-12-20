<img src="docs/_static/logo/picaflor_logo_white_800.png" alt="picaflor: solar cell device simulation" width="400">

# picaflor

The name is Andean Spanish for hummingbird. Releases up to 2.3.0 were published as PyC3D. Developed in the
Electronic Materials group, Department of Materials, University of Oxford.

A Python port of Paul Basore's solar-cell simulators **PC3D** (v1.7) and **PC3S** (v1.0), which run in Microsoft
Excel. picaflor runs the same physics from Python, with no Excel needed, and reproduces the original programs' results to
numerical round-off.

- **PC3D** simulates a whole silicon solar cell in 1D, 2D or 3D. The wafer bulk is solved as a quasi-neutral region
  with Fourier series laterally and exact functions in depth, which makes it fast. The thin surface layers (diffusions,
  passivation, metal contacts) are *conductive boundaries*, each described by a few lumped parameters: J01, J02, Gsh,
  sheet resistance and contact resistivity. Optics include specular and Lambertian light trapping.
- **PC3S** simulates the textured near-surface region itself (fully coupled drift-diffusion inside pyramids or
  grooves, with ray optics and anti-reflection coatings), and computes the surface parameters that PC3D needs.

**picaflor-s** (`picaflor_s`, version 2.4, installed with picaflor) is the add-on for the surface region: PC3S as a package of its
own, equal to PC3S in Excel to round-off with `Numerics.legacy()` (by default it solves PC3S's equations by
Newton's method, closer to their converged answer than PC3S's own relaxation), with PC3S's device files, a coating library, its own manual section and
four example notebooks. It computes surface parameters that become inputs of a picaflor device, and it is where the
interface physics will be extended. picaflor runs without it: `picaflor` imports nothing from `picaflor_s`. PC3S lives only
here: picaflor 1.0.0's own copy of PC3S has been removed.

**Version 1.0** extends PC3D towards the physics of modern full-device simulators such as Quokka3. All of it is
opt-in: with the extensions off and `numerics=Numerics.legacy()`, picaflor reproduces PC3D v1.7 bit for bit.

**Version 2.0** (picaflor and picaflor-s): by default both codes return the converged solution of the original programs'
equations. picaflor runs PC3D's iteration with vectorised solvers and a sparse surface step, then solves PC3D's equations
to round-off by Newton's method (PC3D's own single solves stop 1–10 % short of that in total recombination, its I–V figures of merit 10⁻⁵–10⁻³);
picaflor-s solves PC3S's equations by Newton's method. `picaflor.numerics.Numerics.legacy()` and
`picaflor_s.numerics.Numerics.legacy()` give PC3D's and PC3S's own algorithms, bit for bit (manual: "Numerical options",
example notebook 10).

**Version 2.1** (picaflor and picaflor-s) adds further opt-in models and analyses towards Quokka3 (list below,
example notebooks 11–15). With every new switch off, the results are those of 2.0.

**Version 2.3** (picaflor and picaflor-s) adds the edge cell and a geometry-driven full-cell integrator to picaflor, and Schenk
band-gap narrowing and Klaassen mobility to picaflor-s (example notebook 16). All of it is opt-in.

**Version 2.4** (picaflor and picaflor-s) extends the edge cell: the modern physics and 2D surface layouts, an edge zone, and the
edge of a 3D cell with its edge table (`picaflor.edge3d`). Failures of the solver end with a sentence that names what failed
(`picaflor.robust`), and the quantum efficiency works with Text-Z optics.

## Capabilities

- Light I–V, Dark I–V, Pseudo I–V and Suns-Voc, each with PC3D's two-diode circuit fit.
- Quantum efficiency ("Accurate" with light bias, and "Fast").
- Free-energy loss analysis (FELA): recombination, transport and resistance losses, front, rear and bulk.
- 2D and 3D unit cells: lines and points of metal, local contacts, rear point contacts, any 5 × 5 surface layout.
- Uniform, line, point and buried illumination; front, rear and bifacial light.
- Bulk defects (point, line, plane); temperature and doping models; optical filter.
- Reading and writing PC3D device files (`.txt`), so a device can be moved between picaflor and PC3D.
- With picaflor-s: J01, J02, Gsh, sheet resistance and spectral transmission of a textured surface, fed into a PC3D
  device automatically.

Perovskite cells with mobile ions (`picaflor.pvk`, separate from the silicon solvers): a planar perovskite between an
electron and a hole transport layer in one dimension, with one mobile vacancy species. Poisson's equation and the
drift-diffusion equations are solved through the whole stack by Newton's method; stabilised and frozen J–V curves,
scans with adaptive time steps and hysteresis, preconditioning, voltage steps, open-circuit photovoltage and impedance,
transport layers solved or flat with their minority carriers as skins, Boltzmann or Fermi–Dirac statistics, and
transfer-matrix optics with measured optical constants. Compared with ChargeTransport.jl on twelve parameter cases;
numbered limitations LP1, LP2, … in the manual. `import picaflor` does not load it:

    from picaflor.pvk import Perovskite, PVKStack, PVKStackDevice, StackLayer, beer_lambert, standard_figure

New in 1.0 (opt-in, `picaflor.physics.Physics` and new modules):

- **Modern silicon models**: radiative recombination (Trupke B_low, Altermatt B_rel), Niewelt 2022 Auger, Klaassen
  mobility with locally varying diffusivities, Schenk band-gap narrowing, Couderc n_i (`Physics.modern()`).
- **Injection-dependent surfaces**: J0 as a function of Δn or of the local voltage, surface SRH, and J0(V) computed
  by PC3S for a textured emitter.
- **MIS and tunnel-oxide contacts** (thermionic emission with tunnelling, S-shaped I–V) and vertical resistance under
  contacts.
- **General surface layouts**: any number of rectangles and circles per surface (IBC cells, point contacts, selective
  emitters), with a layout check that ranks unresolved features.
- **User-defined generation** G(z) or G(x, z).
- **Luminescence**: PL and EL spectra and images by reciprocity, photon bookkeeping and photon recycling.
- **Full cells**: a grid network of fingers, busbars and pads over picaflor unit-cell tables, with edge recombination and
  illumination maps; an edge cell (a recombining wall) and a geometry-driven full-cell integrator.
- **Quokka3 bridge**: writes Quokka3 settings files and reads its results; picaflor and Quokka3 3.1.2 agree within
  0.2 mV in Voc with matched physics.
- **Converged, fast solves**: vectorised (bit-identical) solvers, a sparse surface step and a Newton stage that solves
  PC3D's equations to round-off, all on by default; `Numerics.legacy()` for PC3D's own numerics,
  `Numerics(workers=N)` for parallel solves.

New in 2.1 (opt-in; each switch off reproduces the results above):

- **Bulk SRH** through any number of defect levels, the boron–oxygen defect and measured lifetime curves τ(Δn).
- **Contacts**: Schottky (MS) contacts with image-force lowering and a minority path; transport-layer selective (TLS)
  contacts with band offsets, one stack per contact polarity; a vertical resistance between bulk and skin at every skin node.
- **Fixed charge** over the surface SRH, through a quasi-equilibrium space-charge region.
- **Resistive metal** in the unit cell (lines from a pad edge, or a sheet) and a **rear grid** in the full-cell network.
- **Analysis**: current losses, Rs(J) and Rs(MPP), temperature coefficients, the Lambertian reference, QSS lifetime and a
  fit helper.
- **Two-terminal tandem** with a lumped top cell and luminescent coupling; **Text-Z optics** (4n², Green, McIntosh,
  Z tables, extended Basore).
- **Small-signal transients** of 1D devices: photoconductance decay, TPV and TPC.
- **picaflor-s**: Fermi–Dirac statistics and incomplete ionisation.

Example notebooks 11–15 use the version 2.1 extensions, and notebooks 1, 2, 4 and 5 end with the analysis steps.

New in 2.3 (opt-in; defaults unchanged):

- **Edge cell** (`picaflor.edge`): a 2D cross-section of the cell next to a cut face, with a recombining wall and an optional
  damage strip. It gives the edge current as a table I_e(V, s) in A per cm of edge.
- **Full-cell integrator** (`picaflor.fullcell`, `picaflor.fullcell_workflow`): fingers, busbars, pads, sheets and an outline on
  one lattice, with the unit-cell table and the edge table, and a loss breakdown. Example notebook 16.
- **picaflor-s**: Schenk band-gap narrowing for Fermi–Dirac statistics (`bgn="Schenk"`) and Klaassen's unified mobility
  (`mobility="Klaassen"`).

New in 2.4 (opt-in unless stated; defaults unchanged):

- **Edge cell**: the modern physics, 2D surface layouts, line and plane defects, and an edge zone (frame, margin, groove)
  between the wall and the unit cell.
- **Edge of a 3D cell** (`picaflor.edge3d`): the strip of a cell with rear point contacts or interdigitated back contacts, and its
  edge table, with the device's physics, surface layouts, bulk defects, the damage strip and the edge zone;
  `fullcell_workflow.full_cell` uses it for a 3D device. `EdgeTable.fit_dark_window` and
  `fullcell_workflow.feature_losses` are new.
- **Solver failures** (`picaflor.robust`): bulk defects, the open-circuit solve and the quasi-steady-state lifetime end with a
  sentence instead of a numerical error, and the open-circuit solve restarts after a failure. A quantum efficiency with a
  user generation now ends with a sentence (before, it ignored the generation).

## Documentation

The full manual (user guide, physics and modelling guide, parameter reference and API reference) is in `docs/`,
written for Sphinx and set up for Read the Docs (`.readthedocs.yaml`). To build it locally:

    python -m pip install -r docs/requirements.txt
    python -m sphinx -b html docs docs/_build/html

## Installation

picaflor needs Python 3.10 or later, NumPy and SciPy. To install the released version from PyPI:

    python -m pip install picaflor

To install the current state of the repository from GitHub instead:

    python -m pip install "git+https://github.com/Oxford-eMat-Lab/picaflor.git"

To work with the example notebooks, clone the repository and, from a terminal (for Anaconda users: the Anaconda
Prompt) in its folder:

    python -m pip install -e .

The `-e` (editable) install registers this folder with Python, so `import picaflor` works from anywhere and changes in
the folder take effect immediately. The example notebooks also need Jupyter, matplotlib and pandas:

    python -m pip install -e ".[examples]"

Other extras: `quokka3` (h5py, for Quokka3's .h5 results), `dev` (pytest, for the local test suite), `docs` (the manual's build tools).

The package is installed and imported as `picaflor` (`import picaflor as pf`). The same package holds the surface add-on,
`picaflor-s` (imported as `picaflor_s`), and the browser interface (imported as `picaflor_ui`, started with the command
`picaflor-ui`).

## Interface

picaflor comes with an interface that runs in the browser: the inputs of a cell in tabs, the solve, and the results as
charts and tables. The physics runs in Python on this computer, and nothing leaves the computer. After the installation:

    picaflor-ui

opens it at `http://127.0.0.1:8765/` (`python -m picaflor_ui` does the same; `--port 9000` for another port,
`--no-browser` to start without opening a browser; Ctrl+C stops it). From a copy of the repository,
`python gui/run_gui.py` starts it without an installation of the interface. Its own page is `gui/README.md`. The package of a
release carries both built manuals (this one and the interface's guide), which the Manual button of an installed interface
shows at once and without a network; their formulas are drawn by a copy of MathJax inside the package (MathJax 4 and its
font, Apache License 2.0, unchanged; the licence file lies beside it). The interface started from a copy of the repository
shows the pages built there.

## Quick start

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")   # a PC3D device file
sim = Simulation(dev)                          # chooses 2D or 3D and the resolution as PC3D does

iv = sim.light_iv()                            # Light I–V: iv.voc, iv.isc, iv.ff, iv.efficiency, iv.table
print(f"Voc {iv.voc:.4f} V, Jsc {1000 * iv.isc:.2f} mA/cm2, FF {100 * iv.ff:.2f} %, eff {iv.efficiency:.2f} %")

r = sim.solve(0.55)                            # one operating point, 0.55 V at the contacts (PC3D's Contact mode)
r = sim.solve_voc()                            # open circuit (PC3D's Voc mode): r.voc_contacts
eqe = sim.eqe_accurate()                       # eqe.lam, eqe.eqe, eqe.iqe, eqe.total_current
scan, model = sim.iv("Dark IV")                # "Light IV", "Dark IV", "Pseudo IV", "SunsVoc" + circuit model
losses = r.fela                                # free-energy loss analysis of that solve (W/cm2)
```

With the v1.0 extensions:

```python
from picaflor.physics import Physics

modern = dataclasses.replace(dev, physics=Physics.modern())                   # modern silicon models
mis = dataclasses.replace(dev, physics=Physics(mis_rear=(0.45, 1.0, 32.0, 0.0)))   # an MIS rear hole contact
iv_modern = Simulation(modern).light_iv()                  # default numerics: converged by the Newton stage
```

A device is an ordinary Python object; change any input with `dataclasses.replace`:

```python
thin = dataclasses.replace(dev, height_um=120)                      # 120 µm wafer
hot = dataclasses.replace(dev, enable_temperature_model="Enable").with_temperature(50)
filtered = dev.with_optical_filter(True)
from picaflor.device import save_pc3d_file
save_pc3d_file(thin, "thin cell.txt", "examples/data/PERC 2D.txt")       # opens in PC3D v1.7
```

## Examples

The `examples` folder has fifteen Jupyter notebooks, saved with their results, that explain every input and output:
01–05 use picaflor (each ending with the loss and characterisation analysis), 06–09 the picaflor-s add-on, 10 compares the
default numerics with the legacy algorithms, and 11–15 use the version 2.1 extensions (11 a catalogue; 12 lifetime and
recombination, 13 contacts and metal, 14 Text-Z optics, 15 tandem). The device files they read are in `examples/data/`; the files they write go to
`examples/output/` (not part of the repository).

picaflor (cells):

- `01_PERC_2D.ipynb`: the PERC cell distributed with PC3D. It covers parameters and their meaning, simulation set-up,
  I–V, carrier-density maps, circuit model, EQE, loss analysis, dark I–V and Suns-Voc, and a lifetime study.
- `02_TOPCon_2D.ipynb`: builds a TOPCon cell in Python and compares it with PERC. It also covers bifacial operation
  and a contact-recombination study.
- `03_building_devices.ipynb`: builds devices from scratch with every field written out: a 2D TOPCon cell and a 3D
  IBC cell with rear point contacts.
- `04_IBC_layouts.ipynb` (v1.0): an IBC cell from general surface layouts, the layout check, a pitch study, point
  contacts in 3D, and export to Quokka3.
- `05_TOPCon_advanced.ipynb` (v1.0): a TOPCon cell with the new physics switched on step by step (silicon models,
  J0(V) from PC3S, an MIS tunnel contact, surface SRH), luminescence, and a full cell with fingers and busbars.

picaflor-s (surfaces; inputs illustrative):
- `06_picaflor_s_example_emitter.ipynb`: PC3S's own example (n⁺ emitter on pyramids) without Excel: the three macros, the
  doping inside the pyramid, the device file.
- `07_picaflor_s_TOPCon_front.ipynb`: a boron emitter on pyramids with Al₂O₃/SiNₓ: doping on the texture, ρsh, optics,
  J01 and J0(V), recombination maps, spectral transmission and AM1.5G current, a resolution study.
- `08_picaflor_s_SHJ_front.ipynb`: a heterojunction front as an equivalent surface (S, Q_f) with absorbing a-Si:H/ITO
  coatings from your own n, k parameters; J0(V) into high injection, an S × Q_f study, parasitic absorption.
- `09_picaflor_s_TOPCon_rear.ipynb`: a 50 nm n⁺ in-diffusion on a planar fine grid; J01, inside the high–low junction, a
  peak × S study, grid and box checks.

Numerics:
- `10_numerics.ipynb`: the default numerics against the legacy algorithms in picaflor and picaflor-s: accuracy against a
  converged reference and against cost, the legacy error on fine grids, residuals of the equations, I–V figures of
  merit, the modern physics, and a picaflor-s solve where PC3S's relaxation stalls.

Version 2.1 extensions (inputs not in the example device files are illustrative):
- `11_version_2_1_extensions.ipynb`: a one-page catalogue, each extension once on the example cells.
- `12_lifetime_and_recombination.ipynb`: τ(Δn) from defect levels, the boron–oxygen defect and a lifetime table; a
  simulated QSSPC measurement; surface recombination under a fixed charge; photoconductance decay, TPV and TPC.
- `13_contacts_and_metal.ipynb`: Schottky contacts with image-force lowering; transport-layer selective contacts; an IBC
  rear with a hole- and an electron-selective stack; resistance at every skin node; resistive metal fingers in 3D.
- `14_textz_optics.ipynb`: the Text-Z light-trapping models against PC3D's optics and its Lambertian reference.
- `15_tandem.ipynb`: a two-terminal tandem with a lumped top cell on a picaflor bottom cell: current matching and
  luminescent coupling.

Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing in picaflor-s are in notebook 9, section 5. Klaassen mobility in picaflor-s (`mobility="Klaassen"`) is described in the manual's picaflor-s section ("Mobility").

## picaflor-s, the surface add-on

```python
from picaflor_s import PC3S, PC3SDevice

dev = PC3SDevice.example()                 # PC3S's saved example, no Excel needed
s = PC3S(dev)
rec = s.macro_recombination()              # {'J01': 47.37 fA/cm², 'J02': ..., 'Gsh': ..., 'converged': True, ...}
rho = s.macro_sheet_rho()                  # {'sheet_rho': 87.07 Ω/sq, ...}
spec = s.macro_spectral()                  # 19 wavelengths: reflected, absorbed, collected, transmission (%)
jv = s.dark_jv((0.5, 0.6, 0.7))            # J and J0(V)

dev.to_file("my_surface.txt")              # PC3S's own file format (loads in PC3S v1.0)
dev2 = PC3SDevice.from_file("my_surface.txt")
```

The manual's picaflor-s section (`docs/picaflor_s/`) has a user guide (including the representation of diffused emitters,
heterojunctions and passivating contacts), every equation and numerical step as coded, and references of every input
field and function. Devices can also be read from a PC3S workbook (`PC3SDevice.from_workbook("PC3S v1.0.xlsm")`;
PC3S is at www.pc3d.info).

## From picaflor-s into a picaflor cell

`picaflor_s.coupling` packages picaflor-s's results in the form a picaflor device takes (it imports nothing from picaflor):

```python
from picaflor_s import PC3SDevice
from picaflor_s.coupling import surface_parameters, j0_table
from picaflor.coupling import apply_surface, apply_spectral

emitter = surface_parameters(PC3SDevice.example())     # J01, J02, Gsh, signed sheet resistance, T(λ)
dev = apply_spectral(apply_surface(dev, "front", emitter, columns=[2, 3, 4, 5]), "front", emitter)
tab = j0_table(PC3SDevice.example(), voltages=(0.5, 0.6, 0.65, 0.7))   # J0(V) for Physics.skin_j0_front
```

## Package layout

    src/picaflor/device.py       PC3D device files (read/write), surface layouts, resolution, temperature/doping models
    src/picaflor/simulate.py     Simulation: the PC3D macros (I–V types, EQE) on the 2D or 3D solver
    src/picaflor/solver2d.py     2D solver (Fourier bulk + conductive-boundary surfaces)
    src/picaflor/solver3d.py     3D solver
    src/picaflor/lambertian.py   optics: specular and Lambertian light, non-uniform and buried illumination
    src/picaflor/iv.py           I–V sweeps and their analysis (Isc, Voc, Pmax)
    src/picaflor/circuit.py      two-diode circuit model fit
    src/picaflor/defects.py      bulk defects and the free-energy loss analysis
    src/picaflor/coupling.py     surface parameters (e.g. from picaflor-s) -> PC3D surface tables
    src/picaflor/physics.py      v1.0: the Physics options (opt-in switches, saved in device files)
    src/picaflor/simodels.py     v1.0: radiative, Niewelt Auger, Klaassen mobility, Schenk BGN, Couderc n_i
    src/picaflor/skins.py        v1.0: injection-dependent J0 and surface SRH
    src/picaflor/contacts.py     v1.0: MIS contacts and vertical resistance under contacts
    src/picaflor/layout.py       v1.0: general surface layouts and the layout check
    src/picaflor/generation.py   v1.0: user-defined generation
    src/picaflor/luminescence.py v1.0: PL/EL spectra and images, photon recycling
    src/picaflor/network.py      v1.0: full-cell grid network
    src/picaflor/quokka3.py      v1.0: Quokka3 settings writer and results reader (with a vendored HDF5 reader)
    src/picaflor/solver2d_fast.py, solver3d_fast.py   v1.0: vectorised solvers, bit-identical
    src/picaflor/numerics.py     2.0: numerical options (defaults, Numerics.legacy())
    src/picaflor/outer_newton.py 2.0: the Newton stage (PC3D's equations solved to round-off)
    src/picaflor/sparse_surface.py, parallel.py   2.0: sparse/banded surface step, parallel solves
    src/picaflor/newton_precond.py, continuation.py   2.0: Newton preconditioner; voltage continuation in sweeps
    src/picaflor/srh.py          2.1: bulk SRH through defect levels, the boron–oxygen defect
    src/picaflor/skinrv.py       2.1: vertical resistance between bulk and skin at every skin node
    src/picaflor/metal.py        2.1: resistive metal in the unit cell
    src/picaflor/analysis.py     2.1: current losses, Rs(J) and Rs(MPP), temperature coefficients, optical balance,
                              Lambertian reference, QSS lifetime, fit helper
    src/picaflor/tandem.py       2.1: two-terminal tandem with a lumped top cell
    src/picaflor/textz.py        2.1: Text-Z optics
    src/picaflor/transient.py    2.1: small-signal transients (PCD, TPV, TPC) of 1D devices
    src/picaflor/pvk/            2.4: perovskite cells with mobile ions in 1D (stack solver, reduced model, protocols,
                              transfer-matrix optics, measured optical constants, the register of limitations);
                              imported on its own: from picaflor.pvk import PVKStack, PVKStackDevice, ...
    src/picaflor/materials.py, state.py, units.py, data.py, fourier.py, optics.py, solver1d.py, cell1d.py, cell2d.py,
    xlsm.py                   material models, constants, tables and lower-level pieces

    src/picaflor_s/                the picaflor-s add-on (independent of picaflor): device (inputs, results), solver, doping,
                              optics, macros, fields, materials, defaults (spectrum, coatings), devicefile, xlsm;
                              numerics and newton (2.0: Newton solver), statistics (2.1: Fermi–Dirac statistics,
                              incomplete ionisation), schenk (F18: band-gap narrowing), klaassen (K1: mobility);
                              coupling (results in the form a picaflor device takes)
    examples/                 notebooks 01-19, example_helpers.py, data/ (device files the notebooks read)

## Validation

picaflor was ported routine by routine from the VBA code inside the PC3D and PC3S workbooks. It was checked against
reference runs of the original programs in Excel on PERC, high-injection, n-type, 3D point-contact, non-uniform
illumination, bulk-defect, temperature- and doping-model and textured-surface cases. With `Numerics.legacy()`, I–V
curves, EQE, carrier densities, circuit-model parameters, loss components and PC3S outputs agree with the originals to
numerical round-off, typically 1e-9 to 1e-14 relative, and the solver follows the same iteration path, so the
iteration counts are identical. The 2.0 default numerics were validated against references converged to 1e-15 and by
residuals of the discrete equations (`archive/numerics/`).

The 1.0 extensions were validated against their published models (to 2e-16), independent 1D drift-diffusion and
full-cell solvers written for the purpose, closed forms, and Quokka3 3.1.2 with matched physics (Voc within 0.2 mV).
With every extension off and `Numerics.legacy()`, picaflor 1.0 reproduces all 3 213 reference values of 0.2 bit for bit.

The 2.1 extensions were validated step by step against the papers' equations coded independently,
independent reference solvers (1D drift-diffusion with each new law, a finite-volume metal line, a two-grid network,
a 1D Poisson–drift-diffusion solver for picaflor-s, a time-stepping transient solver), closed forms and limits in which
each model reduces to an existing one; with every new switch off, 2.0's results are reproduced bit for bit.

picaflor-s (with `Numerics.legacy()`) was compared with PC3S v1.0 in Excel on eleven cases covering every texture, contact mode, diffusion shape and
defect type: J01, J02, Gsh, ρsh, spectral transmission, single solves and node fields agree to round-off.

The test suites (380 tests) are development material, kept with the development archive and not published; picaflor
and picaflor-s do not need them to run.

## Model limits

The core limits are those of PC3D:
- the bulk is quasi-neutral and uniformly doped (no space-charge region or doping gradient inside the simulated
  domain);
- Boltzmann statistics (picaflor-s has Fermi–Dirac statistics as an option since 2.1);
- surface layers described by lumped parameters (conductive boundaries);
- a unit cell with mirror-symmetric side faces.

Version 1.0 lifts several of PC3D's other limits, all opt-in: constant diffusivities, the missing radiative term,
constant surface J0, ohmic-only contacts, the 5 × 5 surface tables, and the unit cell only. Version 2.1 adds
injection-dependent bulk lifetime, Schottky and selective contacts, resistive metal, transients and a tandem; doping
profiles in the bulk, non-uniform meshes and multiple domains would need a new bulk solver and are not planned.

The manual's Limits page (`docs/limits.md`) is a numbered register of every known limitation, L1, L2, … (LS1, LS2, … for
picaflor-s), each with what happens, when, why, how large the error is and what to do. A warning or error of the engine that
comes from one of them names its number and carries it as the attribute `limit`.

## Credits and citation

PC3D and PC3S were written by Paul A. Basore, who distributes them as open source, free of charge, at
www.pc3d.info. picaflor is a Python implementation of his programs, developed and distributed also as open source.
He asks only that the programs be cited in any resulting publication. If you use picaflor, please cite the
original programs and papers:

- P. A. Basore, PC3D 2019 [Online], http://www.pc3d.info (with the date of download).
- P. A. Basore, PC3S 2020 [Online], http://www.pc3d.info (with the date of download).
- P. A. Basore, "Multidimensional Fourier-series solution of the quasi-neutral drift-diffusion equations," *IEEE J.
  Photovoltaics*, 2020, doi:10.1109/JPHOTOV.2020.2966831.
- P. A. Basore, "Efficient computation of multidimensional Lambertian optical absorption," *IEEE J. Photovoltaics*,
  2019, doi:10.1109/JPHOTOV.2018.2882180.
- P. A. Basore, "3D numerical solutions inside the pyramid," SiliconPV 2021 (PC3S).
- R. Brendel, "Modeling solar cells with the dopant-diffused layers treated as conductive boundaries," *Prog.
  Photovolt. Res. Appl.* 20, 31–43 (2012), doi:10.1002/pip.954 (the conductive-boundary model and FELA).

The example device `examples/data/PERC 2D.txt` is based on the PERC example distributed with PC3D v1.7.

## Licence

picaflor, including picaflor-s, is © 2026 Sebastian Bonilla and is licensed under the
[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0); see `LICENSE`.
You may use, change and redistribute it for any noncommercial purpose, including research and teaching at universities
and public research organisations. Every copy must carry the licence and its two "Required Notice" lines: the
copyright, and the acknowledgement of PC3D and PC3S. Commercial use needs a licence from the copyright holder.

picaflor is an implementation of Paul A. Basore's PC3D and PC3S, which he distributes free of charge; please acknowledge
them by citing his programs and papers (above).

Versions up to 0.2.0 were published under CC BY-NC 4.0, which still applies to copies of those versions. The vendored HDF5 reader (`src/picaflor/_vendor/pyfive`) keeps its BSD-3-Clause
licence.

## Use of AI

Sebastian Bonilla conceived the project and designed and directed its testing, scenarios and validation.
All of the code was written by Claude, the AI model of Anthropic.

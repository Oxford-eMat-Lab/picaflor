# Examples

Jupyter notebooks on the set-up and use of picaflor and its picaflor-s add-on, with short explanations of every input
and result. They are saved with their outputs, so you can read them without running anything.

## picaflor: cells

| notebook | content |
|---|---|
| `01_PERC_2D.ipynb` | PC3D's PERC example (`data/PERC 2D.txt`): reading a device file and the meaning of each parameter, the simulation set-up (2D/3D, resolution, photogeneration), one operating point, light I–V, carrier-density maps, the two-diode circuit model, quantum efficiency, free-energy loss analysis, dark I–V and Suns-Voc, a bulk-lifetime study, and the loss and characterisation analysis (current losses, Lambertian reference, optical balance, series resistance, temperature coefficients). |
| `02_TOPCon_2D.ipynb` | Building a TOPCon cell in Python (front boron emitter, full-area rear n⁺ poly-Si passivating contact), saving it as a PC3D file, a resolution check, comparison with PERC (I–V, Γ maps, EQE, losses), bifacial operation, a front-contact recombination study and the loss and characterisation analysis. |
| `03_building_devices.ipynb` | Building devices from scratch, every field written out: a 2D TOPCon cell (it reproduces notebook 2) and a 3D IBC cell with rear point contacts. Unit-cell choice with mirror planes, 5 × 5 surface layouts, a top view of the rear and its mirror images, rear-surface and cross-section carrier maps, losses compared with TOPCon, and a contact-spacing study. |
| `04_IBC_layouts.ipynb` | *v1.0 extensions.* An IBC cell built from general surface layouts (`picaflor.layout`): the half-pitch unit cell between mirror planes, the ranked layout check and resolution, the default and legacy numerics, carrier maps and losses, a pitch and emitter-fraction study, the modern silicon models, point contacts in 3D with circles, export to Quokka3's 'IBC' syntax, and the loss and characterisation analysis (current losses, optical balance, series resistance). |
| `05_TOPCon_advanced.ipynb` | *v1.0 extensions.* The TOPCon cell with the new physics switched on step by step: modern silicon models, a front J0(V) computed by PC3S, the rear tunnel-oxide contact as an MIS element (and its S-shaped I–V), vertical contact resistance and surface SRH, losses and the device file, EL/PL spectra and photon recycling, a 4 × 4 cm full cell with fingers, busbars, edges and a rear grid, and the loss and characterisation analysis. |

Start with notebook 1. Notebooks 4 and 5 show the extensions of picaflor 1.0. Every cell notebook ends with the same
loss and characterisation analysis (`picaflor.analysis`): notebook 1, section 9 explains it.

## Version 2.1 extensions

| notebook | content |
|---|---|
| `11_version_2_1_extensions.ipynb` | A one-page catalogue: each version 2.1 extension once on the example cells, with a table of light I–V figures. |
| `12_lifetime_and_recombination.ipynb` | Lifetime analysis: bulk lifetime curves τ(Δn) from defect levels, the boron–oxygen defect and a lifetime table, and their effect on the cell; a simulated QSSPC measurement (τ_eff against Δn); surface recombination under a fixed charge (accumulation, depletion, inversion); photoconductance decay, transient photovoltage and photocurrent. |
| `13_contacts_and_metal.ipynb` | Physical contact laws and metal: Schottky contacts and image-force lowering; transport-layer selective contacts (selectivity against resistance); an IBC rear with a hole- and an electron-selective stack; resistance at every node of a conducting layer against under the contacts only; resistive metal fingers in a 3D unit cell. |
| `14_textz_optics.ipynb` | Text-Z optics: the light-trapping models (single pass, 4n², Green, McIntosh, extended Basore), the generation current against PC3D's optics and its Lambertian reference, the generation profile, the cell under each model, light trapping against wafer thickness. |
| `15_tandem.ipynb` | A two-terminal tandem with a lumped top cell on a picaflor bottom cell: the light passed to the bottom cell, the tandem I–V and its subcells, current matching against the top-cell band gap, luminescent coupling, PERC against TOPCon as bottom cell. |
| `16_full_cell.ipynb` | A full cell from a unit-cell table and an edge table: edge currents against the distance to the wall (wall recombination 10 and 1000 cm/s), the loss breakdown of a 4 cm cell with one busbar (fingers, busbar, edge, closure), and the edge loss against the cell size. |
| `20_temperature.ipynb` | Temperature: the silicon models against temperature (intrinsic density, radiative and Auger coefficients, mobility, dopant ionisation), a cell from −20 to 75 °C with `Physics.temperature_set()`, its temperature coefficients and what carries them, the choice of models, and every option by quantity: band gap, densities of states, Fermi–Dirac statistics, photon recycling, the defect library, free-carrier absorption, a full cell at another temperature, and the picaflor-s options. |

Fermi–Dirac statistics, incomplete ionisation, Schenk band-gap narrowing and Klaassen mobility in picaflor-s are in notebook 9, section 5 (Schenk also in notebook 7, section 9, and notebook 8, section 5).

## picaflor-s: surfaces

The picaflor-s add-on (`picaflor_s`) computes the surface parameters a cell simulation takes as inputs. Each notebook assembles a
complete surface simulation and explains every calculation.

| notebook | surface |
|---|---|
| `06_picaflor_s_example_emitter.ipynb` | PC3S's own saved example (n⁺ emitter on pyramids, SiO₂/SiN), without Excel: the three macros, the doping inside the pyramid, the device file. |
| `07_picaflor_s_TOPCon_front.ipynb` | A boron p⁺ emitter on pyramids with Al₂O₃/SiNₓ: the grid, the diffusion on the texture, sheet resistance, coating optics, J01 and J0(V), where the recombination happens, spectral transmission and the AM1.5G current, a resolution study. |
| `08_picaflor_s_SHJ_front.ipynb` | A heterojunction front as an equivalent c-Si surface (S, Q_f) with absorbing a-Si:H and ITO coatings built from your own n, k parameters: J0(V) into high injection, an S × Q_f study, parasitic absorption by wavelength band. |
| `09_picaflor_s_TOPCon_rear.ipynb` | The n⁺ in-diffusion under a poly-Si rear contact (erfc, 50 nm) on a fine planar grid: J01 and its ideality, inside the high–low junction, peak doping × S study, opt-in physics (Fermi–Dirac, incomplete ionisation, Schenk, Klaassen mobility), grid and box checks. |

## Numerics

| notebook | content |
|---|---|
| `10_numerics.ipynb` | *Version 2.0.* `Numerics()` and `Numerics.legacy()` in picaflor and picaflor-s, and the advantage of the defaults: one operating point against a reference converged to 10⁻¹²; accuracy against cost for PC3D's convergence goal; growth of the legacy error with the grid (2D and 3D); the residual of PC3D's equations and one more pass of PC3D's own iteration as reference-free checks; light I–V figures of merit; the modern physics; picaflor-s's relaxation against Newton, including a Floating solve where the relaxation stalls; uses of the legacy numerics. |

The process, passivation and coating values of notebooks 2–3 and 6–9, and the inputs of notebooks 11–16 that are not
in the example device files, are illustrative, typical-order numbers, not calibrated devices; each notebook says
which inputs come from a source.

## Running them

From a terminal in the picaflor folder, once:

    python -m pip install -e ".[examples]"     # picaflor and picaflor-s, plus jupyterlab, matplotlib and pandas

(An Anaconda base environment already has Jupyter, matplotlib and pandas; `python -m pip install -e .` is enough
there, and the notebooks also run without installing anything as long as they are opened from this folder.)

then

    jupyter lab

and open `examples/01_PERC_2D.ipynb`. Run the cells from top to bottom (Shift+Enter). VS Code's notebook editor works
as well. On a 2-core machine with the default numerics, notebooks 1, 2, 4 and 10 run in under a minute, 3 in
about a minute (its 3D studies) and 5 in about three minutes (mostly the thick-oxide MIS study, where the Newton stage
works hardest); notebook 7 (3D, with a resolution study) takes several minutes. Of notebooks 11–16, 11, 12 and 14
run in about a minute, 15 in about four minutes and 13 in about nine (its image-force case takes five) and 16 in about three (two edge tables take 75 s each).

## Files

- `example_helpers.py`: the tables and plots used by the notebooks (no physics; every simulation call goes to
  `picaflor`), among them the current-loss table and bars (`cla_table`, `cla_bars`) of the analysis sections. `apply_style()` sets the figure style for publication: Arial at 12–16 pt, a black frame on all four sides
  with inward ticks, Tableau colours and the gist_earth colour map. `panel_labels()` adds a, b, c panel letters, and
  `save_figure(fig, "fig1.pdf")` saves with editable text (PDF/SVG) or at 300 dpi (PNG/TIFF).
- `data/`: device files the notebooks read.
  - `PERC 2D.txt`: a PERC device based on the example distributed with PC3D v1.7 (P. A. Basore).
  - `TOPCon 2D.txt`: the TOPCon device of notebook 2 as a PC3D file (it opens in PC3D v1.7 in Excel); notebook 5
    starts from it.
  - `IBC 3D.txt`: the IBC device of notebook 3 (it opens in PC3D's 3D layout).
- `output/`: created when you run the notebooks; it holds the files they write (PC3D and PC3S device files, the
  Quokka3 settings of notebook 4) and is not part of the repository.

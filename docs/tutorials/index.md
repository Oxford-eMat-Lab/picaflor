# Tutorials

The tutorials are the example notebooks in the `examples` folder, shown here with their saved outputs. Notebooks 01–05
use picaflor. Notebooks 06–09 use the picaflor-s add-on (`picaflor_s`). Notebook 10 compares the default numerics of both with the
legacy algorithms. Notebooks 11–15 use the extensions of version 2.1: 11 is a one-page catalogue and 12–15 explain the
analyses the extensions add. Notebook 16 covers the edge cell and the full cell. Notebooks 17–19 use the perovskite
module `picaflor.pvk` ({doc}`../perovskite/index`). Notebook 20 covers the silicon models against temperature and
free-carrier absorption. To run the notebooks, see
{doc}`../installation`, then open them from the `examples` folder. They read device files from `examples/data/` and
write files to `examples/output/`.

## picaflor: cells

| notebook | content |
|---|---|
| 01. PERC in 2D | PC3D's PERC example: reading a device file and the meaning of each parameter; the simulation set-up (2D/3D, resolution, photogeneration); one operating point; light I–V; carrier-density maps; the two-diode circuit model; quantum efficiency; free-energy loss analysis; dark I–V and Suns-Voc; a bulk-lifetime study; the loss and characterisation analysis: current losses, Lambertian reference, optical balance, series resistance, temperature coefficients. |
| 02. TOPCon in 2D | building a TOPCon cell in Python; saving it as a PC3D file; a resolution check; comparison with PERC (I–V, Γ maps, EQE, losses); bifacial operation; a front-contact recombination study; the loss and characterisation analysis. |
| 03. Building devices | building devices from scratch with every field written out: a 2D TOPCon cell and a 3D IBC cell with rear point contacts; unit-cell choice with mirror planes; 5 × 5 surface layouts; top views and their mirror images; carrier maps; losses; a contact-spacing study. |
| 04. IBC with layouts (v1.0) | an IBC cell built from general surface layouts: the half-pitch unit cell; the layout check and resolution; the default and legacy numerics; carrier maps and losses; a pitch and emitter-fraction study; the modern silicon models; point contacts in 3D with circles; export to Quokka3's 'IBC' syntax; the loss and characterisation analysis (current losses, optical balance, series resistance). |
| 05. Advanced TOPCon (v1.0) | a TOPCon cell with the v1.0 physics switched on step by step: modern silicon models; a front J0(V) computed by PC3S; the rear tunnel-oxide contact as an MIS element and its S-shaped I–V; vertical contact resistance and surface SRH; losses and the device file; EL/PL spectra, profiles and photon recycling; a 4 × 4 cm full cell with fingers, busbars, edges and a rear grid; the loss and characterisation analysis. |

```{toctree}
:glob:
:maxdepth: 1

0[1-5]*
```

## picaflor-s: surfaces

Each assembles a complete surface simulation step by step and explains every calculation. Process, passivation and
coating values are **illustrative**: typical magnitudes chosen to show the method, not measurements or fits.

| notebook | surface | content |
|---|---|---|
| 06. picaflor-s: PC3S's example emitter | n⁺ emitter on pyramids, p-type wafer, SiO₂/SiN | PC3S's saved example without Excel: the grid, the three macros, the doping inside the pyramid, the device file. |
| 07. picaflor-s: TOPCon front | boron p⁺ emitter on pyramids, n-type wafer, Al₂O₃/SiNₓ | the grid and the textured box; the diffusion on the texture (doping map, profiles under tip, facet and valley); sheet resistance; coating optics; J01, J02 and J0(V); where the recombination happens (map, depth table, volume vs surface); spectral transmission and the AM1.5G current; a resolution study with extrapolation; saving the device. |
| 08. picaflor-s: SHJ front | undiffused n-type pyramids with an equivalent a-Si:H/ITO surface | representing a heterojunction by S, Q_f and absorbing coatings; building coatings from your own n, k parameters; Floating mode; J0(V) and high injection; S × Q_f study; reflection and parasitic absorption by wavelength band, compared with SiNₓ; the spectral transmission; why Sheet Rho is refused. |
| 09. picaflor-s: TOPCon rear | planar n⁺ in-diffusion from poly-Si on n-type (erfc, 50 nm) | a shallow, heavily doped profile at fine grid and its band-gap narrowing; Floating mode; J01 and its ideality; inside the high–low junction (ψ, φ, densities; Auger vs SRH vs surface); peak doping × S study; grid and box checks with a Richardson estimate; the wafer's own contribution; the limits of PC3S's physics above 10²⁰ cm⁻³. |

```{toctree}
:glob:
:maxdepth: 1

0[6-9]*
```

## Numerics

| notebook | content |
|---|---|
| 10. Numerics: defaults and legacy | `Numerics()` and `Numerics.legacy()` in picaflor and picaflor-s; one operating point against a reference converged to 10⁻¹²; accuracy against cost for PC3D's convergence goal; growth of the legacy error with the grid in 2D and 3D; the residual of PC3D's equations and a pass of PC3D's own iteration as reference-free checks; light I–V figures of merit; the modern physics with the default numerics; picaflor-s's relaxation against Newton, including Floating mode where the relaxation stalls; uses of the legacy numerics. |

```{toctree}
:glob:
:maxdepth: 1

10*
```

## Version 2.1 extensions

| notebook | content |
|---|---|
| 11. Version 2.1 extensions | each version 2.1 extension once on the example cells, with illustrative inputs: defect-level and boron–oxygen SRH; a Schottky rear contact; vertical resistance under the rear poly-Si; current losses; a rear grid in the full-cell network; a resistive unit-cell metal; a two-terminal tandem with luminescent coupling; Text-Z optics; a TLS rear contact; Fermi–Dirac statistics and incomplete ionisation in picaflor-s; fixed charge in the surface SRH; photoconductance decay, TPV and TPC. |
| 12. Lifetime and recombination | bulk lifetime curves τ(Δn) from defect levels, the boron–oxygen defect and a lifetime table, and their effect on the cell; a simulated QSSPC measurement; surface recombination under a fixed charge (accumulation, depletion, inversion); photoconductance decay, transient photovoltage and photocurrent. |
| 13. Contacts and metal | Schottky contacts and image-force lowering; transport-layer selective contacts (selectivity against resistance); an IBC rear with a hole- and an electron-selective stack; resistance at every node of a conducting layer against under the contacts only; resistive metal in a 3D unit cell. |
| 14. Text-Z optics | the light-trapping models (single pass, 4n², Green, McIntosh, extended Basore); the generation current against PC3D's optics and its Lambertian reference; the generation profile; the cell under each model; light trapping against wafer thickness. |
| 15. Two-terminal tandem | a lumped top cell on a picaflor bottom cell: the light passed down, the tandem I–V and its subcells, current matching, luminescent coupling, PERC and TOPCon bottom cells. |

Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing in picaflor-s are in notebook 9, section 5 (with Schenk also in notebook 7, section 9, and notebook 8, section 5).

```{toctree}
:glob:
:maxdepth: 1

1[1-5]*
```

## Edge cell and full cell

| notebook | content |
|---|---|
| 16. The edge and the whole cell | the unit-cell table and the edge tables; the edge effect against the distance from the edge; a 4 cm × 4 cm cell with its loss breakdown; edge loss against cell size. |

```{toctree}
:glob:
:maxdepth: 1

16*
```

## Temperature

The PERC 2D example with **illustrative** inputs; the models, their sources and ranges are on
{doc}`../modelling/temperature_models`.

| notebook | content |
|---|---|
| 20. Temperature | the silicon models against temperature (intrinsic density, radiative and Auger coefficients, mobility, dopant ionisation); a cell from −20 to 75 °C with `Physics.temperature_set()`; temperature coefficients and what carries them; the choice of models; every option by quantity; band gap, densities of states, Fermi–Dirac statistics and photon recycling; the defect library; free-carrier absorption, with a region from picaflor-s and the coupled solve; a full cell at another temperature; the picaflor-s options; chromium in the defect library, the photon recycling of Fell et al. 2021, the mobility of Mnatsakanov et al. 2004, free-carrier absorption per region and in Text-Z optics. About six minutes. |

```{toctree}
:glob:
:maxdepth: 1

20*
```

## Perovskite cells with mobile ions

The TiO2 / MAPbI3 / spiro-OMeTAD cell with IonMonger's default parameters ({doc}`../perovskite/reference/parameter_sets`);
variations of it are labelled illustrative. Times on one core of an Intel Xeon at 2.1 GHz.

| notebook | content |
|---|---|
| 17. The stack solver | the device; equilibrium and the stabilised J–V curve with its figures of merit; the frozen curve; scans from 10⁻³ to 10³ V/s and the hysteresis index; band diagrams and the vacancies at the interfaces; the vacancy density and how far the ions lag; the standard figure. About 20 s. |
| 18. Transients and measurement protocols | the carriers' storage; preconditioning and the scan that follows; a voltage step; the open-circuit photovoltage from 1 ns with and without the storage; a voltage pulse; impedance and capacitance from 1 mHz to 1 MHz. About 20 s. |
| 19. Optics | the measured optical constants; reflection and absorption in each layer by wavelength behind glass; the transfer-matrix generation profile against Beer–Lambert; the cell under AM1.5; the perovskite's thickness. About 3 s. |

```{toctree}
:glob:
:maxdepth: 1

1[7-9]*
```

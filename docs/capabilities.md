# picaflor and picaflor-s against Quokka3, capability by capability

{doc}`comparison` compares the two approaches. This page lists Quokka3's capabilities item by item, with
the support in picaflor (with picaflor-s) for each: full, partial or none, so the limits of picaflor are explicit.
The Quokka3 column summarises its public documentation (the
[Modelling Guide](https://www.quokka3.com/docs/modelling-guide/), the
[Settings Reference](https://www.quokka3.com/docs/settings/) and the
[feature list](http://v1.quokka3.com/Features.html), read in October 2026). Several of its solvers are marked beta
there. Check Quokka3's documentation for its current state.

**Key:** ✔ the same capability; ◐ partly, or by another route (said how); ✘ not available.

The extensions of version 2.1 have example notebooks: the analysis steps close notebooks 1, 2, 4 and 5; notebook 11 lists
every extension once; 12 (lifetime and recombination), 13 (contacts and metal), 14 (Text-Z optics) and 15 (tandem)
explain the analyses they add ({doc}`tutorials/index`). Items labelled **New in 2.1:** were added in that version.

## Solvers and numerics

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| quasi-neutral bulk solver in 1D, 2D and 3D with lumped skins (steady state) | the same model in 1D, 2D and 3D: PC3D's conductive boundaries, solved to round-off by Newton's method ({doc}`modelling/solver`) | ✔ |
| finite volumes on a non-uniform, automatically refined mesh; millions of elements (PETSc) | Fourier series laterally on uniform nodes, exact sinh/cosh in depth; up to about 100 harmonics per direction (IBC 3D at 80 harmonics: 55 s per solve) | ◐ no local refinement: small features need many harmonics everywhere |
| equivalent-circuit bulk model | — | ✘ |
| resistive mode (TLM test structures) | — | ✘ |
| 1D detailed solver (PC1D-like: full Poisson and drift-diffusion, Fermi–Dirac statistics, incomplete ionisation, general SRH, MS/MIS contacts, surface charge) | picaflor-s solves the full Poisson and drift-diffusion equations of the surface region in 1D, 2D or 3D with PC3S's physics: Boltzmann statistics, simple band-gap narrowing, surface charge, mid-gap surface SRH ({doc}`picaflor_s/limits`); **New in 2.1:** opt-in Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing ({doc}`picaflor_s/modelling/statistics`); opt-in Klaassen mobility ({doc}`picaflor_s/modelling/materials`) | ◐ surface region only, no metal–semiconductor contacts |
| skin solver: lumped skin parameters (J0,skin, sheet resistance, collection) from a detailed 1D skin | picaflor-s: J01, J02, Gsh, ρsh, spectral transmission and J0(V) of a diffused surface, also on textured surfaces in 2D and 3D, from a simulated diffusion process ({doc}`picaflor_s/index`) | ✔ (more geometry; contact resistivity of Schottky contacts ✘) |
| multiscale solver: detailed skins coupled to the bulk solver (single point, injection-dependent, full coupling) | picaflor-s's J0(V) table as an injection-dependent skin in picaflor ({doc}`user_guide/pc3s`) | ◐ one-way and injection-dependent; no full coupling |
| transient solver (1D detailed, beta) | **New in 2.1:** small-signal transients of 1D devices — photoconductance decay, TPV, TPC — by time-stepping the linearised quasi-neutral equations per Fourier mode ({ref}`transient-model`) | ◐ 1D, small signal, quasi-neutral bulk |
| ion transport for perovskites (1D detailed, beta) | — | ✘ |

## Geometry

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| unit cells with mirror-symmetric edges; rectangular features and circles | the same; any number of rectangles and circles per surface ({doc}`modelling/layouts`) | ✔ |
| simplified syntaxes: front and rear contact unit cell, IBC, full cell | device files and layouts for these cells ({doc}`user_guide/architectures`); picaflor writes Quokka3's unit-cell and IBC syntaxes ({doc}`user_guide/quokka3`) | ✔ |
| full cell: distributed metal resistance, busbars, pads, edges, process inhomogeneities | full-cell network over a unit-cell table: fingers, busbars, pads, edge recombination, illumination and shading maps, and a rear grid ({doc}`modelling/network`) | ◐ the rear grid on the front grid's patches; the edge loss is an input: the edge J0 of the network, or the wall of the edge cell |
| multi-domain (reduced-size) simulations | — | ✘ |
| finite-difference lateral metal model in the unit cell | a resistive metal on each face: lines along x or y from a pad edge, or a sheet ({ref}`unit-cell-metal`) | ◐ metal regions follow the contacts; pads on a cell edge only |

## Bulk physics

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| uniform background doping, or N_A/N_D depth profiles | uniform doping only | ✘ doping profiles |
| intrinsic recombination (Auger, radiative) | Niewelt 2022 Auger, radiative with B_rel ({doc}`modelling/silicon_models`) | ✔ |
| SRH: τ–E_t, σ–E_t–N_t (also general and depth profiles of N_t), boron–oxygen (Altermatt 2011), lifetime curves and lifetime images | any number of levels by τ–E_t or σ–E_t–N_t, boron–oxygen (Altermatt 2011), lifetime curves τ(Δn) ({ref}`srh-levels`); point, line and plane bulk defects as local diodes ({doc}`modelling/defects`) | ◐ uniform in the wafer: no N_t profile, no lifetime images, no general (trapping) SRH |
| mobility, band-gap narrowing, n_i models | Klaassen mobility (injection-dependent D), Schenk band-gap narrowing (injection-dependent n_i,eff), Couderc n_i; doping-only and temperature-dependent alternatives, incomplete ionisation and Fermi–Dirac statistics in the bulk ({doc}`modelling/temperature_models`) | ✔ |
| temperature 250–350 K; temperature-coefficient light J–V | any device temperature: PC3D's temperature model ({ref}`temperature-model`), or silicon models that follow the temperature with surface tables and absorption scaled by them ({doc}`modelling/temperature_device`); temperature sweeps and coefficients of the light I–V ({doc}`user_guide/temperature`) | ◐ neither edits surface layouts |

## Surfaces, skins and contacts

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| lumped skins: sheet resistance, J0,skin (also injection-dependent), generation current, collection efficiency | sheet conductance, J01, J02, Gsh; J01 as a table in Δn or in the local voltage ({doc}`modelling/skins`); the layer's collection through PC3S's spectral transmission | ✔ |
| surface SRH boundary | mid-gap surface SRH with S_n0, S_p0 | ✔ |
| vertical skin resistivity | vertical resistance between bulk and skin at every skin node, contacted or not ({ref}`skin-vertical-resistance`) | ✔ (one value per face) |
| ohmic contacts with contact resistivity | ρc at every contact node | ✔ |
| MIS contacts (tunnelling, ohmic fraction) | MIS contacts: thermionic emission with a tunnelling probability, parallel ohmic path ({doc}`modelling/contacts`) | ✔ |
| MS (Schottky) contacts | MS contacts: thermionic emission over φ_B for the collected carriers and over E_g − φ_B for the minority carriers, optional image-force lowering ({doc}`modelling/contacts`) | ✔ (minority path only at contacts of the wafer's majority polarity) |
| TLS (transport-layer) contacts | Quokka3's MS current law with band offsets for both carriers, at contacts of either polarity ({ref}`tls-contacts`) | ◐ lumped, one stack per contact polarity; no band-bending boundary |
| fixed surface charge | in picaflor-s (Q_f in the surface region); **New in 2.1:** in picaflor's skins, Q_f over the surface SRH through a quasi-equilibrium space-charge region ({ref}`skin-fixed-charge`) | ✔ (on the surface SRH; not on a diffused skin's J01) |

## Optics

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| defined generation (uniform, current density, depth profile) | user G(z) or G(x, z) ({doc}`user_guide/extensions`) | ✔ |
| Text-Z model with light-trapping models (4n², Green, parameterised Z, extended Basore model) | PC3D's model; and the Text-Z model with 4n², Green, McIntosh's parameterised Z, a Z(α) table and the extended Basore model as a user generation ({ref}`textz-model`) | ◐ no parasitic absorption in the trapped passes (A_ppp), depth profile only |
| ray tracing / transfer matrix of the surfaces, SunSolve import | picaflor-s: thin-film optics of up to three coatings on textured facets (two bounces); a SunSolve G(z) can be imported as a user generation | ◐ |
| bifacial and rear illumination, monochromatic illumination, illumination footprints | rear illumination and albedo, monochromatic EQE; illumination maps at the full-cell level | ◐ no footprint in the unit cell |
| reflection/absorption/transmission (RAT) solution | the optics' balance per wavelength ({doc}`user_guide/analysis`), closing to 10⁻¹⁰ (PC3D's two lateral averages) | ✔ |

## Luminescence and tandems

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| PL and EL spectra and images, hyperspectral maps, detection optics and camera sensitivity | PL and EL spectra and images by reciprocity, with a detector response ({doc}`modelling/luminescence`) | ✔ |
| photon reabsorption and photon recycling | photon recycling as an effective radiative rate: Niewelt's fits or Fell's model of the thickness, temperature and carrier densities ({ref}`photon recycling <temperature-photon-recycling>`) | ◐ |
| two-terminal tandems with a lumped top cell, luminescent coupling; three-terminal | a lumped two-diode top cell over the picaflor bottom cell, in series, with luminescent coupling ({doc}`modelling/tandem`) | ◐ two-terminal only; no junction resistivity or lateral subcell conductance |

## Simulation types, sweeps and loss analysis

| Quokka3 | picaflor / picaflor-s | |
|---|---|---|
| single operating point (V, J, Voc, Jsc, MPP) | single solves in contact or open-circuit mode; contact voltages below 0 V with the junctions in reverse bias ({doc}`modelling/reverse_bias`) | ✔ |
| light and dark J–V, Suns-Voc, QE curve | light and dark I–V, pseudo I–V, Suns-Voc, fast and accurate EQE ({doc}`user_guide/iv_curves`, {doc}`user_guide/eqe`) | ✔ |
| EL/PL solution types | luminescence on any solved state | ✔ |
| Rs-curve, Rs at MPP | Rs(J) and Rs(MPP) from a light and a pseudo I–V ({doc}`user_guide/analysis`); PC3D's two-diode fit | ✔ |
| skin solution types (skin QE, skin single point) | picaflor-s's Recombination, Sheet Rho and Spectral macros | ✔ |
| parameter sweeps (two groups), optimisation and curve fitting | any Python loop over device parameters, parallel independent solves (`Numerics(workers=N)`); a least-squares fit helper on device parameters ({doc}`user_guide/analysis`) | ✔ |
| power loss analysis (free-energy based), current loss analysis, avoidable light-trapping losses | free-energy loss analysis per region and mechanism ({doc}`user_guide/fela`); current loss analysis and a Lambertian reference ({doc}`user_guide/analysis`) | ◐ the Lambertian reference needs surface tables, not layouts |
| HDF5 output, probes | Python objects and NumPy arrays | ◐ no HDF5 output, no probes |
| GUI, command line, cloud computing | Python library and notebooks | ◐ |

## Perovskite cells (`picaflor.pvk`)

A separate module of picaflor for planar perovskite cells with mobile ions, in one dimension ({doc}`perovskite/index`); it
does not enter the silicon solvers above, and this page does not compare it with Quokka3.

- Poisson's equation and the drift-diffusion equations of electrons, holes and one mobile vacancy species through ETL,
  perovskite and HTL, solved together by Newton's method; the vacancies at rest, frozen or moving in time.
- Transport layers doped or undoped, their majority carriers solved, their minority carriers as skins with J₀ from the
  state; ohmic or Schottky contacts; interface recombination; a ceiling of the vacancy density; Boltzmann or
  Fermi–Dirac statistics.
- Stabilised and frozen J–V curves, scans at any rate with adaptive second-order time steps, figures of merit by root
  finding, hysteresis.
- Preconditioning, voltage steps, light and voltage pulses, open-circuit photovoltage from nanoseconds (with the
  carriers' storage), small-signal impedance.
- Beer–Lambert or transfer-matrix generation with measured optical constants and an incoherent glass superstrate.
- Compared with ChargeTransport.jl on twelve parameter cases ({doc}`perovskite/validation`); its limits are numbered
  LP1, LP2, … on {doc}`perovskite/limits`.

## Capabilities beyond Quokka3

- **Textured surfaces in detail.** picaflor-s simulates the diffusion process and the coupled Poisson and drift-diffusion
  equations inside pyramids and grooves in 3D, with coating optics, and hands J0(V), ρsh and T(λ) to the cell model.
- **PC3D and PC3S compatibility.** Their device files run unchanged, and `Numerics.legacy()` reproduces both programs
  bit for bit.
- **Checked numerics.** The default numerics solve the discrete equations to round-off, and every solve can be checked
  without a reference (its residual, and one more pass of PC3D's own iteration); in voltage sweeps a point that does
  not converge is continued from a converged neighbour.
- **Open source in Python** (PolyForm Noncommercial), scriptable end to end.

## The limits in one list

Quokka3 capabilities absent from picaflor:
- non-uniform meshes;
- bulk doping profiles;
- defect-density profiles, lifetime images and general (trapping) SRH;
- the TLS band-bending boundary;
- metal regions and pads of any shape in the unit cell (picaflor: lines from a cell edge, or a sheet);
- multi-domain simulation;
- transient simulation in 2D and 3D, and large-signal transients (picaflor: 1D small signal);
- ions and perovskite layers in the silicon cell model, and in 2D and 3D (`picaflor.pvk` simulates a planar perovskite
  cell with mobile ions in 1D on its own);
- Fermi–Dirac statistics at the surfaces of the cell solver (picaflor's options act in the quasi-neutral bulk, where the
  surfaces are J0 tables; picaflor-s has both for surface regions, with Schenk band-gap narrowing as an option);
- three-terminal tandems, and tandem junction resistivity and lateral subcell conductance;
- ray tracing or SunSolve built in, and A_ppp in the Text-Z passes;
- temperature coefficients and the Lambertian reference of devices with surface layouts (both work on PC3D's surface
  tables);
- a GUI and cloud computing.

Within the shared scope — the quasi-neutral bulk with lumped surfaces, in 1D, 2D and 3D — the two codes agree with
matched physics within 0.2 mV in Voc and a few hundredths of a per cent in FF and efficiency
({doc}`user_guide/quokka3`, {doc}`validation`). {doc}`limits` is the numbered register of the limitations of picaflor's
own model.

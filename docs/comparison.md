# picaflor, PC3D and Quokka3

picaflor's long-term aim is to approach the capability of Quokka3 (A. Fell, quokka3.com), the most widely used
conductive-boundary simulator. This page compares the two as of picaflor 2.4, to help you choose. Quokka3 features are summarised from its public documentation; check there for the current state.

## Shared foundations

Both codes split the cell into a quasi-neutral bulk and thin surface layers described by lumped parameters
(conductive boundaries in PC3D, "skins" in Quokka3; {ref}`Fell et al. 2017 <ref-fell2017>`), solve unit cells with
mirror-symmetric edges, and report I–V curves, quantum efficiency and free-energy loss analysis.

## Differences

| aspect | picaflor 2.0 (PC3D v1.7 + opt-in extensions) | Quokka3 |
|---|---|---|
| numerical method | Fourier series laterally, exact sinh/cosh in depth, uniform nodes; PC3D's iteration, then Newton–Krylov on the discrete equations to round-off (default since 2.0) | finite volumes on a non-uniform orthogonal mesh, solved by Newton's method |
| bulk doping | uniform | uniform (quasi-neutral bulk) |
| mobility | PC1D model at the bulk doping (PC3D), or Klaassen with local injection dependence (picaflor-s: PC1D model, or opt-in Klaassen) | doping- and injection-dependent models (e.g. Klaassen) |
| intrinsic recombination | PC3D's SRH + single Auger coefficient, or Niewelt 2022 Auger + radiative with B_rel; SRH through defect levels, the boron–oxygen defect and measured τ(Δn) curves | Niewelt 2022, radiative with B_rel, general SRH |
| band-gap narrowing | none (PC3D), or Schenk 1998, injection-dependent; in picaflor-s, PC3S's two-parameter model or, opt-in, Schenk 1998 with Fermi–Dirac statistics and incomplete ionisation | Schenk and others |
| surface recombination | constant J01, J02, Gsh (PC3D); J0(Δn) or J0(V) tables; mid-gap surface SRH, with a fixed charge; J0(V) from PC3S | constant or injection-dependent J0, SRH surface models, lumped skins from detailed simulation |
| contacts | ohmic ρc (PC3D); MIS, Schottky and transport-layer selective contacts (a stack per polarity); vertical resistance under contacts and under skins; equipotential metal, or a resistive metal of lines or a sheet in the unit cell | ohmic and MIS-type contacts, vertical skin resistance, metal and pad layers |
| surface layout | 5 × 5 tables (PC3D), or any number of rectangles and circles with a layout check | general rectangles; simplified syntaxes for front/rear-contact and IBC cells |
| optics | specular + Lambertian sheets with Basore's Fourier Lambertian model; the Text-Z model; or a user G(z), G(x, z) | Text-Z model with lumped external transmission and light-trapping parameters; extended Basore model for escape and luminescence |
| luminescence | PL/EL spectra and images by reciprocity; photon recycling as an effective rate | PL/EL, photon recycling |
| transients | small-signal transients of 1D cells: PCD, TPV, TPC | transient solver |
| analysis | FELA; current losses, Rs(J), temperature coefficients, optical balance, Lambertian reference, QSS lifetime, fitting | power and current loss analysis, Rs, temperature coefficients, RAT, fitting |
| full cells | grid network over unit-cell tables: fingers, busbars, pads, edges, illumination maps; a geometry-driven integrator (`picaflor.fullcell`) with a loss breakdown and an edge cell with a recombining wall for 2D and 3D cells (`picaflor.edge`, `picaflor.edge3d`) | full-cell and multi-domain approaches, perimeter and busbar effects |
| tandems | optical filter on the incident spectrum, or a user generation; a two-terminal tandem with a lumped top cell and luminescent coupling | top-cell equivalent-circuit coupling, luminescent coupling |
| surface simulation | PC3S: 3D drift-diffusion and optics in textured surfaces, coupled to PC3D; picaflor-s adds opt-in Fermi–Dirac statistics, incomplete ionisation, Schenk band-gap narrowing and Klaassen mobility for heavy doping | detailed skin solver |
| platform | Python + NumPy/SciPy, source available (PolyForm Noncommercial 1.0.0) | compiled application with GUI, command line and cloud compute |

## Agreement

With matched physics (`Physics.quokka3_free`) and the same generation, picaflor 1.0 and Quokka3 3.1.2 agree within 0.2 mV
in Voc and a few hundredths of a percent in Jsc, FF and efficiency. The cases are PERC, TOPCon, a cut of a PERC 3D cell,
a PERC with an injection-dependent rear J0, and an IBC symmetry element. Parameter sweeps track each other's changes
to about 1 %. The bridge and the benchmark are described in {doc}`user_guide/quokka3`.

## Not (yet) in picaflor

- A JAX backend with gradients (planned, optional).
- Doping gradients in the bulk, three-terminal tandems, transient simulation in 2D and 3D and with large signals.

{doc}`capabilities` goes through Quokka3's capabilities one by one; {doc}`limits` lists the limits of picaflor.

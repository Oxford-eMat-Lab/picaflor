# API reference

Every public module of the `picaflor_s` package, generated from the docstrings. Most users need only
{class}`~picaflor_s.device.PC3SDevice` and {class}`~picaflor_s.PC3S`. Docstrings name the PC3S v1.0 VBA routine each function
reproduces, as `[VBA: Module.Routine]`. {doc}`functions` lists every function with its purpose in one table.

```{toctree}
:maxdepth: 1

functions
device
solver
macros
optics
doping
statistics
schenk
klaassen
fields
materials
constants
defaults
devicefile
xlsm
data
coupling
numerics
newton
limits
temperature
pc3s
```

| module | contents |
|---|---|
| {doc}`picaflor_s.device <device>` | PC3SDevice, SolveResult. |
| {doc}`picaflor_s.solver <solver>` | PC3S: grid, texture, averages, surface S and Q, recombination, the relaxation solver, contact modes, lateral current. |
| {doc}`picaflor_s.macros <macros>` | Recombination, Sheet Rho, Spectral; dark J–V; two-diode fit. |
| {doc}`picaflor_s.optics <optics>` | Coating optics (TE/TM) and photogeneration with two bounces. |
| {doc}`picaflor_s.doping <doping>` | Diffusion into the texture, band-gap narrowing (with the double CalculateBGN call), defect masks. |
| {doc}`picaflor_s.statistics <statistics>` | The Fermi–Dirac integral F_1/2 and the ionised dopant fractions (opt-in Fermi–Dirac statistics and incomplete ionisation). |
| {doc}`picaflor_s.schenk <schenk>` | Schenk's 1998 band-gap narrowing for Fermi–Dirac statistics (opt-in, `bgn = "Schenk"`). |
| {doc}`picaflor_s.fields <fields>` | Current density, electric field, Q-gamma, top and bottom currents, the Gamma correction. |
| {doc}`picaflor_s.materials <materials>` | PC1D mobility, n_i(T), ExpPower, Excel and VBA rounding. |
| {doc}`picaflor_s.constants <constants>` | Physical constants, mode, carrier and texture codes. |
| {doc}`picaflor_s.defaults <defaults>` | PC3S's spectrum, named coating parameter sets, Sellmeier data, coating_table. |
| {doc}`picaflor_s.devicefile <devicefile>` | PC3S's device-file format, read and written. |
| {doc}`picaflor_s.xlsm <xlsm>` | Reading saved cell values of PC3S workbooks. |
| {doc}`picaflor_s.data <data>` | PC3S's parabolic table interpolation. |
| {doc}`picaflor_s.coupling <coupling>` | Surface parameters and J0(V) tables in the form a picaflor device takes. |
| {doc}`picaflor_s.numerics <numerics>` | Numerical options of the solver; default: Newton and the reuse of identical solves; `Numerics.legacy()`: PC3S's relaxation. |
| {doc}`picaflor_s.newton <newton>` | PC3S's equations solved by Newton's method (the default solver). |
| {doc}`picaflor_s.limits <limits>` | The register of picaflor-s's limitations (LS1, LS2, …) as data; the anchor and the sentence of each. |
| {doc}`picaflor_s.temperature <temperature>` | Temperature-dependent models (opt-in): fits of n_i(T), Auger laws, the dopant ionisation of Altermatt 2006, the absorption against temperature of Green 2022, free-carrier absorption. |
| {doc}`picaflor_s.pc3s <pc3s>` | Every name of picaflor 1.0.0's single-module PC3S port, in one namespace. |

The package root re-exports `PC3SDevice`, `SolveResult`, `PC3S` and `two_diode_fit`; `picaflor_s.__version__` is the
version.

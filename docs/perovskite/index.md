# Perovskite cells with mobile ions

`picaflor.pvk` simulates a planar perovskite solar cell in one dimension: an electron transport layer, the perovskite and a
hole transport layer between two metals, with mobile vacancies in the perovskite and, optionally, a second mobile ionic
species of either sign. It is part of
picaflor and independent of the silicon engine: it imports nothing from it except PC3D's AM1.5 table, and `import picaflor`
does not load it.

```python
from picaflor.pvk import Perovskite, PVKStack, PVKStackDevice, StackLayer, beer_lambert, standard_figure
```

## What it solves

The drift-diffusion equations of electrons and holes, the vacancies and Poisson's equation through the whole stack
({doc}`modelling/equations`):

- the ions at rest (the stabilised J–V curve), frozen (a fast scan after a pre-bias), or moving in time: scans with
  fixed or adaptive second-order time steps, and their figures of merit by root finding; a second ionic species
  ({doc}`user_guide/devices`);
- measurement protocols: preconditioning, voltage steps, light pulses, open-circuit photovoltage, small-signal impedance;
  the carriers' storage for times below a microsecond;
- the transport layers' majority carriers solved, or at their contacts' quasi-Fermi levels; their minority carriers as
  skins whose saturation current density follows from the state; ohmic or Schottky contacts; doped or undoped layers;
  interface recombination, with velocities that may follow the ions at the interface; a sheet of fixed charge at either
  interface; a ceiling of the vacancy density;
- Boltzmann or Fermi–Dirac statistics of electrons and holes;
- generation by Beer–Lambert or by transfer matrices with measured optical constants and an incoherent glass superstrate;
  the external quantum efficiency of the stack;
- band diagrams, densities and the standard figure;
- a two-terminal tandem on a silicon cell of picaflor, with stabilised curves, scans and hysteresis
  ({doc}`user_guide/tandem`).

It does not describe lateral structure, more than two ionic species or luminescence, and the light absorbed in the
transport layers generates no carriers. The full list is the register on {doc}`limits`.

## Two solvers

| solver | model | use |
|---|---|---|
| {class}`~picaflor.pvk.stack.PVKStack` (the default) | the drift-diffusion model through the stack, all unknowns in one Newton iteration ({doc}`modelling/newton`) | every calculation |
| {class}`~picaflor.pvk.simulate.PVKSimulation` | the reduced surface polarisation model: one ionic state, closed-form boundary layers ({doc}`modelling/reduced_model`) | insight and speed where its assumptions hold |

The stack solver agrees with ChargeTransport.jl within 0.01 mV of V_oc at rest and 0.11 mV in scans on eleven of twelve
parameter cases, the twelfth differing by that code's evaluation of an interface ({doc}`validation`), and a stabilised point takes about 7 ms on one core with the compiled assembly. The reduced
model is wrong where a transport layer supplies carriers above about 0.2 % of the vacancy density, where the ions lag
the voltage by more than about 0.3 V, and for flat bands, undoped transport layers or Schottky contacts; that is why the
stack solver is the default.

## Relation to the silicon engine

The module shares picaflor's units (cm, s, V, A/cm²), its sign convention (forward bias positive, the current positive when
the cell delivers power), the AM1.5 table of PC3D, and the idea of a skin: a thin layer described by its saturation
current density. It does not share PC3D's quasi-neutral formulation: a perovskite cell has space charge throughout.

## Pages

| to... | read |
|---|---|
| run a first calculation | {doc}`quickstart` |
| describe a cell and run the calculations | {doc}`user_guide/index` |
| read the equations | {doc}`modelling/index` |
| look up a parameter, a parameter set or an optical constant | {doc}`reference/index` |
| see the comparisons with other codes | {doc}`validation` |
| check where the model is not valid | {doc}`limits` |
| look up a function or class | {doc}`api/index` |
| work through examples | notebooks 17 to 19 in {doc}`../tutorials/index` |

```{toctree}
:maxdepth: 2
:hidden:

quickstart
user_guide/index
modelling/index
reference/index
validation
limits
api/index
```

## Credits

The model follows the published work of the groups behind IonMonger and ChargeTransport.jl
({doc}`../references`); no code of either simulator is in picaflor. Cite the model papers and, for the optical constants,
the measurement of each material you use.

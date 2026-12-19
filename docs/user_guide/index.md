# User guide

The user guide explains how to use picaflor. Each page covers one task. The physics behind the calls is in the
{doc}`modelling guide <../modelling/index>`; every parameter is in the {doc}`reference <../reference/index>`.

## Set up a device

| page | content |
|---|---|
| {doc}`workflow` | the three steps of a simulation: define the device, prepare the simulation, solve |
| {doc}`devices` | the parts of a device and what each field means |
| {doc}`building` | building a 2D TOPCon cell and a 3D IBC cell in Python |
| {doc}`modifying` | editing a device, the cell-change methods of PC3D, parameter studies |
| {doc}`file_format` | reading and writing PC3D device files |
| {doc}`architectures` | the silicon cell architectures picaflor can describe, and how |
| {doc}`defects_models` | bulk defects, temperature, doping models and the optical filter |
| {doc}`pc3s` | surface parameters from the picaflor-s add-on |

## Run and analyse

| page | content |
|---|---|
| {doc}`simulations` | the `Simulation` object, single solves and sweeps |
| {doc}`iv_curves` | light, dark, pseudo and Suns-Voc curves, and the two-diode fit |
| {doc}`eqe` | external and internal quantum efficiency |
| {doc}`fela` | the free-energy loss analysis |
| {doc}`analysis` | current losses, series resistance, temperature coefficients, optical balance, lifetime |
| {doc}`plotting` | maps and figures from the results |

## Extensions and numerics

| page | content |
|---|---|
| {doc}`extensions` | the opt-in models beyond PC3D: switches, inputs and checks |
| {doc}`temperature` | a cell and a full cell at another temperature, the choice of models, free-carrier absorption |
| {doc}`edge_and_full_cell` | the edge cell and the full-cell integrator |
| {doc}`numerics` | default and legacy numerical options |
| {doc}`quokka3` | the bridge to Quokka3 |

```{toctree}
:hidden:
:maxdepth: 1

workflow
devices
building
modifying
file_format
architectures
defects_models
pc3s
simulations
iv_curves
eqe
fela
analysis
plotting
extensions
temperature
edge_and_full_cell
numerics
quokka3
```

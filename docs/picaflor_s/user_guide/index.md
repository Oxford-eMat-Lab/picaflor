# User guide

Describing a surface in picaflor-s, running PC3S's calculations on it, and reading the results. The physics behind each
step is in the {doc}`../modelling/index`; every input field is listed in {doc}`../reference/parameters`.

```{toctree}
:maxdepth: 1

devices
simulations
surfaces
optics
results
files
coupling
temperature
numerics
```

## The workflow in one picture

```text
PC3SDevice  ──►  PC3S(dev)  ──►  macro_recombination()  ──►  J01, J02, Gsh
(inputs)         (grid,          macro_sheet_rho()       ──►  ρsh
                 texture,        macro_spectral()        ──►  T(λ), R(λ), A(λ)
                 diffusion)      solve(), dark_jv()      ──►  totals, fields, maps
                                 to_file()               ──►  a PC3S device file
```

1. **Describe** the surface: texture, diffusion, wafer, passivation (S, Q_f), coatings, temperature ({doc}`devices`,
   {doc}`surfaces`, {doc}`optics`, {doc}`temperature`).
2. **Build** the simulation, `PC3S(dev)`: this runs the diffusion into the texture and sets up the grid.
3. **Run** the macros or single solves ({doc}`simulations`).
4. **Inspect** totals, maps and profiles ({doc}`results`); check resolution and convergence.
5. **Save** the device (and results) in PC3S's own file format ({doc}`files`), or pass J01, ρsh and T(λ) to a cell
   simulator: {mod}`picaflor_s.coupling` hands them to picaflor ({doc}`coupling`).

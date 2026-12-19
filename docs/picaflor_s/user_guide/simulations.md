# Running simulations

## The simulation object

```python
from picaflor_s import PC3S
s = PC3S(dev)
```

`PC3S(dev)` performs PC3S's Reset: the dimensionality (1D, 2D or 3D), the grid, the textured surface and its
volume fractions, the diffusion into the texture, band-gap narrowing, diffusivities and defect masks. After it, the
grid and the doping are available ({doc}`results`). {meth}`~picaflor_s.PC3S.reset` repeats it for `s.dev`.

## The three macros

```python
rec = s.macro_recombination()    # dict: J01 (fA/cm²), J02 (nA/cm²), Gsh (mS/cm²), iv, solves, converged
rho = s.macro_sheet_rho()        # dict: sheet_rho (Ω/sq), voltage (mV), current (A), solve, converged
spec = s.macro_spectral()        # dict: rows (lam, reflected, absorbed, collected, transmission), coll_eff, converged
```

Run them in this order on one object ({doc}`../modelling/macros`). Each sets its own contact mode, voltage and light;
`s.dev` afterwards holds the macro's results (as PC3S's sheet would). Sheet Rho raises `ValueError` for a surface of the
wafer's type.

## Single solves

```python
r = s.solve()                    # the Solve button: dev's contact mode, voltage and illumination
r = s.solve_nodes(mode, voltage) # SolveNodes with the current generation (mode: 1–5, see picaflor_s.constants.MODES)
G = s.solve_generation()         # the generation for dev's illumination; returns the total, cm⁻² s⁻¹
```

A {class}`~picaflor_s.device.SolveResult` has `converged`, `iterations`, `flat_band_loops`, `total_recombination`,
`bulk_recombination`, `surface_recombination` (cm⁻² s⁻¹), `total_generation`, `lateral_current` (A), `history` and
`note`. Multiply a rate by q = 1.602 × 10⁻¹⁹ C for A/cm².

`solve()` computes the generation when `illumination="Light"`; `solve_nodes()` uses whatever generation the object
holds (zero after a reset). For an illuminated Bipolar solve at V:

```python
s = PC3S(replace(dev, illumination="Light", contact_mode="Bipolar", voltage=0.6))
r = s.solve()
j_net = 1.602e-19 * (r.total_generation - r.total_recombination)   # net current of the box, A/cm²
```

## Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing

These are device inputs, off by default (PC3S's own physics); see {doc}`../modelling/statistics` for the equations.

```python
dev2 = replace(dev, statistics="Fermi-Dirac", ionization="incomplete",
               nc=2.86e19, nv=3.10e19, bgn="Schenk")
s = PC3S(dev2)
rec = s.macro_recombination()
dbgn = s.band_narrowing()          # the full shift per node, V (Schenk: state-dependent)
```

`statistics` is "Boltzmann" or "Fermi-Dirac"; `ionization` is "full" or "incomplete" (with `ed`, `ea`, `gd`, `ga`);
`bgn` is "PC3S" or "Schenk". Schenk with Boltzmann statistics is allowed but raises `SchenkBoltzmannWarning`. With
`bgn="Schenk"` the `vp_*` and `vn_*` inputs are ignored.

## Mobility model

```python
dev3 = replace(dev, mobility="Klaassen")   # default "PC1D": PC3S's mobility, fixed per node
s = PC3S(dev3)
mu_n, mu_p = s.mobilities()                # cm²/(V s) at every node, in the current state (solve first)
```

With `mobility="Klaassen"` the mobilities follow the doping and the carrier densities at every node ({doc}`../modelling/materials`);
it combines with the statistics and band-gap narrowing options.

## Dark J–V

```python
for p in s.dark_jv((0.5, 0.55, 0.6, 0.65, 0.7)):
    print(p["V"], p["J"], p["J0"], p["converged"])
```

`dark_jv` solves each voltage as the Recombination macro does. Use it to see whether J0(V) is flat (ideal) or how it
bends, before trusting a three-point J01/J02 split.

## Choosing the contact mode

| surface | mode for J0 | why |
|---|---|---|
| diffused emitter (opposite type), contacted | Bipolar | the emitter's majority carrier is extracted at the surface |
| diffused emitter, not contacted (between fingers, in J0 test structures) | Floating | the surface floats; both carriers referenced to the wafer |
| high–low junction (n⁺ on n, p⁺ on p), undiffused passivated surface | Floating | no junction; Bipolar would hold the minority carrier at the surface |
| upper bound of the passivation quality | FlatBand | no transport limitation |

Recombination uses Floating or FlatBand if selected, Bipolar otherwise. {doc}`surfaces` says which choice each common
surface needs.

## Resolution

`resolution` is the number of node intervals in z (default 40); `"Max"` is 100, 80, 60 in 1D, 2D, 3D. Results depend
on it, most strongly for thin, steep diffusions and for ρsh on textures. Always run at least two resolutions; the
tutorials show resolution studies with a linear extrapolation in 1/M. The grid spacing is printed by `s.dz` (cm) and
the texture fixes Δx = Δz/tan θ ({doc}`../modelling/geometry`).

Rules of thumb from the tutorials:

- Δz should be a small fraction of the diffusion depth: the TOPCon-rear tutorial resolves a 50 nm erfc profile with a
  planar 1 µm box at "Max" (Δz = 10 nm), and shows the remaining grid error.
- `base_height_um` only needs to reach below the space-charge region; a larger base costs nodes and adds wafer
  recombination to R_bulk.

## Convergence

`convergence` (default 10⁻⁴) and `max_iterations` (default 500) are as in PC3S. Check `converged` on every result. If
a solve does not converge, try a lower `damping` (e.g. 0.5) or a different resolution, and look at `history`: it shows
how the error and the updates evolved. Every solve starts from the flat-band guess, so there is no continuation from
a previous voltage.

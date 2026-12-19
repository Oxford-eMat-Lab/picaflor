# Results, maps and checks

After `PC3S(dev)` and a solve, the object holds the grid and the solution as arrays indexed [i, j, k] (x, y, z),
0-based, with z = 0 at the top of the box (the texture peaks) and z = H at the bottom.

## Grid and doping (after the reset)

| attribute | meaning | unit |
|---|---|---|
| `s.ndim` | 1, 2 or 3 | |
| `s.nx`, `s.ny`, `s.nz` | node counts | |
| `s.dx`, `s.dy`, `s.dz`; `s.W`, `s.L`, `s.H` | spacings; box size | cm |
| `s.coordinates()` | node positions x, y, z (three 1D arrays) | µm |
| `s.active`, `s.surf` | masks of silicon nodes and of surface nodes | bool |
| `s.ks` | first silicon node of each column (i, j) | |
| `s.VF`, `s.vfs` | volume fractions (volume array; surface nodes) | |
| `s.NA`, `s.ND` | acceptor and donor densities | cm⁻³ |
| `s.Vp`, `s.Vn` | band-gap narrowing (with `bgn="Schenk"`: only the state-independent defect part; use `s.band_narrowing()` for the full shift) | V |
| `s.Dp`, `s.Dn` | PC1D diffusivities (not used with `mobility="Klaassen"`; `s.mobilities()` gives µ_n, µ_p of either model in the current state) | cm²/s |
| `s.resistivity` | wafer resistivity | Ω cm |
| `s.defect` | defect mask | bool |

## Solution (after a solve)

| attribute | meaning | unit |
|---|---|---|
| `s.psi`, `s.phip`, `s.phin` | ψ, φ_p, φ_n | V |
| `s.densities()` | p, n (zero in the void) | cm⁻³ |
| `s.R` | volume recombination | cm⁻³ s⁻¹ |
| `s.sR`, `s.sS`, `s.sQ` | surface recombination (per facet area), S, Q_f at each surface node | cm⁻² s⁻¹, cm/s, cm⁻² |
| `s.generation`, `s.total_generation` | generation; its total per projected area | cm⁻³ s⁻¹; cm⁻² s⁻¹ |
| `s.volume_average(v)` | trapezoid average of a volume array (× `s.H` for a total per projected area) | |
| `s.surface_average(a)` | trapezoid average of an (nx, ny) array | |

Currents, the electric field and the Gamma correction are functions in {mod}`picaflor_s.fields` ({doc}`../modelling/fields`).
`picaflor_s.devicefile.save_3d(s, path)` writes x, y, z, φ_p, φ_n, ψ for every node as PC3S's "Save 3D" does.

## Maps and profiles

```python
import numpy as np
s = PC3S(dev)
r = s.solve()                                   # dev's contact mode, voltage and light
x, y, z = s.coordinates()
p, n = s.densities()
j = s.ny - 1                                    # the face y = L (through the pyramid tip)
slice_nd = np.where(s.active[:, j, :], s.ND[:, j, :], np.nan)   # void as NaN for plotting
tip_profile = s.NA[0, j, s.ks[0, j]:]           # depth profile under the tip
```

Where in the box the recombination happens:

```python
w = s.wvol * s.R                                # volume-average weights × R
share_by_depth = w.sum(axis=(0, 1)) / w.sum()   # fraction of R_bulk in each z plane
```

The tutorials build these plots (doping slices with the void masked, profiles under the tip, facet and valley,
recombination maps, and depth tables).

## Checks worth making

1. **Convergence**: `converged` on every result and macro.
2. **Resolution**: repeat at two or three resolutions; the change shows the grid error ({doc}`simulations`).
3. **Box size**: R_bulk includes the wafer part; check it with a no-diffusion, S = 0 box.
4. **Ideality**: compare J0(V) from `dark_jv` with the three-point J01.

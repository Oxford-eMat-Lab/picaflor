# Results, maps and plots

picaflor returns NumPy arrays and plain numbers; it does not depend on a plotting library. Content: the usual figures
from the results with matplotlib, and the helpers used by the example notebooks.

## Coordinates of the nodes

```python
import numpy as np
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

sim = Simulation(load_pc3d_file("examples/data/PERC 2D.txt"))
r = sim.solve(0.55)
d = sim.dev
x_um = np.linspace(0, 1e4 * d.width, sim.hx + 1)      # node positions across the width, µm
z_um = np.linspace(0, d.height_um, sim.hz + 1)         # node depths, µm
```

In 2D `r.gamma` has shape (nx, nz); in 3D (nx, ny, nz), with y nodes from y = 0 (row 1) to y = L.

## A carrier-density map

```python
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

fig, ax = plt.subplots(figsize=(6, 3))
m = ax.pcolormesh(x_um, z_um, r.gamma.T, shading="gouraud", cmap="gist_earth", norm=LogNorm())
ax.invert_yaxis()                                      # front surface at the top
ax.set_xlabel("x (µm)"); ax.set_ylabel("z (µm)")
fig.colorbar(m, label="Γ (cm$^{-3}$)")
```

At short circuit Γ falls to almost zero at a collecting junction; use the values one node inside (or `vmin` from the
positive values) if a log colour scale is dominated by those nodes.

## An I–V curve

```python
iv = sim.light_iv()
rows = sorted(row for row, w in zip(iv.table, iv.written) if w and row[1] != 0)
V = [row[0] for row in rows]
J = [1000 * row[1] for row in rows]
fig, ax = plt.subplots()
ax.plot(V, J, "o-")
ax.set_xlabel("Voltage (V)"); ax.set_ylabel("Current density (mA/cm$^2$)")
```

## The example helpers

`examples/example_helpers.py` holds the tables and plots of the notebooks. It is not part of the `picaflor` package
(import it from the `examples` folder). Highlights:

| function | purpose |
|---|---|
| `apply_style()` | publication style: Arial (or Liberation Sans) 12–16 pt, black frame on all four sides with inward ticks, Tableau 10 colours, `gist_earth` colour map, TrueType fonts in PDF/SVG |
| `panel_labels(axes)` | adds bold a, b, c … labels to a row of panels |
| `save_figure(fig, path)` | saves PDF/SVG with editable text, or PNG/TIFF at 300 dpi |
| `bulk_table(dev)`, `surface_table(dev, side)`, `surface_glossary()` | pandas tables of a device's inputs and their meaning |
| `draw_layout(dev)` | cross-section of a 2D unit cell with its surface regions |
| `draw_surface_map(dev, side, unfold=False)` | top view of a surface layout, optionally with its mirror images |
| `surface_field_map(ax, dev, field, title)` | map of a surface quantity (e.g. `r.surf_gamma[1]`) |
| `gamma_map(ax, dev, gamma, title)` | Γ(x, z) cross-section |
| `fela_table(results)`, `fela_bars(ax, results)` | loss-analysis table and stacked bars for several devices |

```python
import sys
sys.path.insert(0, "examples")
from example_helpers import apply_style, gamma_map, fela_bars
apply_style()
fig, ax = plt.subplots(figsize=(7, 3))
gamma_map(ax, sim.dev, r.gamma, "PERC at 0.55 V")
```

## Saving results

Results are NumPy arrays and dataclasses, so the usual tools apply: `numpy.savetxt` for tables, `numpy.savez` for
fields, or pandas for anything tabular. To keep a device, save it as a PC3D file ({doc}`file_format`).

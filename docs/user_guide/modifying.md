# Modifying a device

Devices are Python dataclasses, so a modified device is made by copying with changes. Content: the common
edits, the methods that reproduce PC3D's cell-change behaviour, and parameter studies.

## Changing a scalar field

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
thin = dataclasses.replace(dev, height_um=120)                         # thickness
long_life = dataclasses.replace(dev, tau_n_entered=1, tau_n_units="ms")  # τn = 1 ms
n_type = dataclasses.replace(dev, doping=-1e16)                        # n-type wafer of the same doping
fixed_res = dataclasses.replace(dev, resolution=40)                    # 40 harmonics per axis
```

{func}`dataclasses.replace` returns a new device and leaves the original unchanged.

:::{note}
Changing `doping` with `replace` changes only the doping. If `si_diffusivities` is `True`, the diffusivities follow
automatically (they are computed from the doping). Lifetimes and surface J0 stay as they are unless you use
{meth}`~picaflor.device.PC3DDevice.with_doping` with the doping model enabled (below).
:::

## Changing a surface

Surfaces and the illumination are nested dataclasses. Replace them in two steps:

```python
import numpy as np

jo1 = np.array(dev.rear.jo1, dtype=float)    # copy the table first
jo1[0, 1:4] = 10                             # row 1, columns 2-4: passivated rear J01 = 10 fA/cm2
better_rear = dataclasses.replace(dev, rear=dataclasses.replace(dev.rear, jo1=jo1))
```

:::{warning}
`dataclasses.replace` makes a *shallow* copy: the new device shares the NumPy tables of the old one. Writing into a
table in place (`dev.rear.jo1[0, 1] = 10`) would change **both** devices. Always copy a table with `np.array(...)`
before editing it, as above.
:::

Changing the layout works the same way, e.g. a wider front finger:

```python
front = dataclasses.replace(dev.front, col_widths=[4, 0.2425, 0.2425, 0.2425, 0.2425])   # column 1: 4 % of W
wide_finger = dataclasses.replace(dev, front=front)
```

## Changing the illumination

```python
il = dev.illumination
half_sun = dataclasses.replace(dev, illumination=dataclasses.replace(il, front_suns=0.5))
bifacial = dataclasses.replace(dev, illumination=dataclasses.replace(il, rear_suns=0.2))   # needs rear trans > 0
mono = dataclasses.replace(dev, illumination=dataclasses.replace(il, spectrum_select="Mono",
                                                                  front_power=0.01, mono_lambda=900))
dark = dataclasses.replace(dev, illumination=dataclasses.replace(il, spectrum_select="None"))
```

A spot of light (e.g. for a light-beam-induced-current map) uses the shape of the front illumination:

```python
from picaflor.device import Shape
spot = dataclasses.replace(il, front=Shape(shape="Point", point_x=25, point_y=50, point_diameter=0.05))
spot_dev = dataclasses.replace(dev, illumination=spot)     # a point needs the 3D solver
```

## Methods that edit like PC3D does

Some cells in PC3D trigger extra edits when changed. These methods reproduce them and return a new device:

| method | purpose |
|---|---|
| {meth}`~picaflor.device.PC3DDevice.with_temperature` | Sets the temperature. If `enable_temperature_model == "Enable"`, it also recomputes ni, shifts the absorption coefficients with the band gap, scales the lifetimes and scales J01, J02 and Gsh, as PC3D's temperature model does ({ref}`temperature-model`). |
| {meth}`~picaflor.device.PC3DDevice.with_doping` | Sets the bulk doping. If `enable_doping_model == "Enable"`, it also rescales the lifetimes and the J01 of undiffused surface regions ({ref}`doping-model`). |
| {meth}`~picaflor.device.PC3DDevice.with_optical_filter` | Switches the optical filter on or off and recomputes the filter column of the spectrum table ({ref}`optical-filter`). |
| {meth}`~picaflor.device.PC3DDevice.expand_3d` | Switches to the 3D layout and copies row 1 of every surface table into rows 2–5. |
| {meth}`~picaflor.device.PC3DDevice.fitted` | Resolves the `fit mm` columns and rows into widths in mm (done automatically by `Simulation`). |

```python
hot = dataclasses.replace(dev, enable_temperature_model="Enable").with_temperature(50)
print(dev.ni, hot.ni)            # ni follows the temperature model
filtered = dev.with_optical_filter(True, bandgap=1.68)   # e.g. under a perovskite top cell
```

Each call starts from the device's current values, as PC3D edits its cells, and rounds the edited cells as PC3D
does. Going to 50 °C and back to 25 °C therefore restores the original values only to within that rounding.

## Writing surface parameters computed by picaflor-s

{func}`~picaflor.coupling.apply_surface` writes J01, J02, Gsh and the sheet resistance of a
{class}`~picaflor.coupling.SurfaceParameters` (or the same fields from {func}`picaflor_s.coupling.surface_parameters`) into chosen
regions, and {func}`~picaflor.coupling.apply_spectral` replaces a column of the spectral transmission table. See
{doc}`pc3s`.

## Parameter studies

Build each variant, simulate it and collect the numbers. Each `Simulation` is independent.

```python
rows = []
for tau_us in [50, 100, 200, 500, 1000]:
    d = dataclasses.replace(dev, tau_n_entered=tau_us, tau_n_units="µs")
    iv = Simulation(d).light_iv()
    rows.append((tau_us, iv.voc, 1000 * iv.isc, 100 * iv.ff, iv.efficiency))
for r in rows:
    print("tau_n = {:5d} us: Voc {:.4f} V, Jsc {:.2f} mA/cm2, FF {:.2f} %, eff {:.2f} %".format(*r))
```

Studies run in parallel with `concurrent.futures.ProcessPoolExecutor`, because each simulation is independent.

### Studies of a geometric dimension

Because the unit cell is defined by W and L, changing a pitch means changing W or L. Columns given in `%` scale with
W; columns given in `mm` keep their size; `fit mm` columns absorb the difference. Choose the units of your columns so
that the right features scale. For example, notebook 3 varies the contact spacing of the IBC cell by changing L with the
contact row given in mm.

## Reading back the simulated device

`Simulation` stores the device it actually simulates in `sim.dev` (fitted). The node values of the surface parameters
are in `sim.front` and `sim.rear` ({class}`~picaflor.device.SurfaceNodes`, solver units):

```python
sim = Simulation(dev)
print(sim.dev.front.col_widths)          # fit mm columns resolved, in mm
print(sim.front.jo1[:, 0])               # J01 on the front nodes along x, A/cm2
print(sim.front.gcn[:, 0])               # electron contact conductance, S/cm2
```

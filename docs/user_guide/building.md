# Building a device

A device can be read from a PC3D file ({doc}`file_format`) or built entirely in Python. This page builds two devices
from scratch: a 2D TOPCon cell and a 3D interdigitated-back-contact (IBC) cell. Notebook 3 in
{doc}`../tutorials/index` does the same with plots at every step.

## Recipe

1. **Choose the unit cell** (W, L, H) from the symmetry of the contact pattern ({doc}`devices`).
2. **Choose 2D or 3D.** If every surface is uniform along one direction (lines of metal, line diffusions), use the
   2D layout with x across the lines. If a surface varies in both directions (point contacts, dots, crossing lines),
   use the 3D layout.
3. **Write the bulk**: doping (sign = type), lifetimes, ni, Auger coefficient, diffusivities.
4. **Write each surface**: the column layout, then the nine 5 × 5 tables.
5. **Add the optical tables** (spectrum and spectral transmission) and the illumination.
6. **Check** the layout, the resolution and the results' sensitivity to resolution.

## Shared building blocks

The spectrum table and the spectral transmission table are needed by every device. PC3D's default spectrum (AM1.5G
with silicon absorption data) is in {mod}`picaflor.data`:

```python
import numpy as np
from picaflor import data
from picaflor.device import PC3DDevice, SurfaceSpec, Illumination

def am15g_spectrum():
    """PC3D's default spectrum table: λ (nm), power per bin (W/m²), α of Si (1/cm), filter (%)."""
    t = np.zeros((60, 4))
    n = len(data.DEFAULT_LAMBDA_NM)
    t[:n, 0] = data.DEFAULT_LAMBDA_NM
    t[:n, 1] = data.DEFAULT_POWER_W_PER_M2
    t[:n, 2] = data.DEFAULT_SI_ALPHA_PER_CM
    t[:n, 3] = 100.0
    return t

SPECTRUM = am15g_spectrum()

SPECTRAL = np.array([            # λ (nm), front (%), rear (%): from PC3D's PERC example
    [300, 60, 37], [350, 80, 50], [400, 90, 64], [450, 98, 83], [500, 100, 93], [550, 100, 98], [600, 100, 100],
    [650, 100, 99], [700, 100, 98], [750, 99, 96], [800, 99, 94], [850, 98, 92], [900, 98, 90], [950, 98, 88],
    [1000, 98, 87], [1050, 97, 85], [1100, 97, 84], [1150, 96, 83], [1200, 96, 82]], dtype=float)
```

Two small helpers make the 5 × 5 tables easier to write:

```python
FIT = "fit mm"

def table(*rows):
    """5 x 5 table from rows of five values (one per column).
    table(r) repeats r in all rows; table(r1, rest) uses r1 for row 1 and rest for rows 2-5;
    table(r1, r2, r3, r4, r5) gives every row."""
    rows = [np.asarray(r, dtype=float) for r in rows]
    if len(rows) == 1:
        rows = rows * 5
    elif len(rows) == 2:
        rows = [rows[0]] + [rows[1]] * 4
    return np.vstack(rows)

def surface(col_widths, col_units, row_lengths=(0, 0, 0, 0, 0), row_units=(FIT,) * 5, **tables):
    """A SurfaceSpec; all nine tables must be given."""
    return SurfaceSpec(col_widths=list(col_widths), col_units=list(col_units),
                       row_lengths=list(row_lengths), row_units=list(row_units), **tables)
```

## Example 1: a 2D TOPCon cell

An n-type wafer with a front boron emitter contacted by fingers and a full-area rear n⁺ poly-Si/SiOx passivating
contact, also with fingers.

**Unit cell.** Front finger pitch 1.3 mm, so W = 0.65 mm with half a front finger (16.25 µm = 2.5 % of W) at x = 0.
The rear fingers are twice as dense, so there are half rear fingers at both x = 0 and x = W (3 % of W each).

```python
front = surface(
    col_widths=[2.5, 0, 0, 0, 0], col_units=["%", FIT, FIT, FIT, FIT],
    contact=table([2, 0, 0, 0, 0]),              # mΩ·cm²: metal on column 1 only
    sheet_rho=table([150, 150, 150, 150, 150]),  # Ω/sq; positive = p-type emitter, so the finger collects holes
    jo1=table([600, 10, 10, 10, 10]),            # fA/cm²: under the metal / passivated emitter
    jo2=table([0, 0, 0, 0, 0]),                  # nA/cm²
    gsh=table([0, 0, 0, 0, 0]),                  # mS/cm²
    trans=table([0, 97, 97, 97, 97]),            # %: the finger shades its area
    haze=table([80, 80, 80, 80, 80]),            # %: textured front
    spec_ref=table([70, 50, 50, 50, 50]),        # % internal reflectance, specular light
    diff_ref=table([70, 92, 92, 92, 92]))        # % internal reflectance, diffuse light

rear = surface(
    col_widths=[3, 0, 0, 0, 3], col_units=["%", FIT, FIT, FIT, "%"],
    contact=table([2, 0, 0, 0, 2]),
    sheet_rho=table([-60, -60, -60, -60, -60]),  # negative = n-type poly-Si: the rear fingers collect electrons
    jo1=table([40, 2, 2, 2, 40]),
    jo2=table([0, 0, 0, 0, 0]), gsh=table([0, 0, 0, 0, 0]),
    trans=table([0, 90, 90, 90, 0]),             # rear light can enter (bifacial)
    haze=table([80, 20, 20, 20, 80]),
    spec_ref=table([70, 85, 85, 85, 70]),
    diff_ref=table([70, 88, 88, 88, 70]))

topcon = PC3DDevice(
    width_mm=0.65, length_mm=1.0, height_um=150, enable3d=False,
    temperature_c=25, doping=-5e15, ni=8.56e9, ca=8.3e-31,
    si_diffusivities=True, dn_entered=0, dp_entered=0,
    tau_n_entered=2, tau_n_units="ms", tau_p_entered=2, tau_p_units="ms",
    series_r=0.15,
    front=front, rear=rear,
    spectrum=SPECTRUM, spectral=SPECTRAL, illumination=Illumination(),
    description="TOPCon cell built from scratch")
```

Every field without a default must be given. `Illumination()` is one sun of the spectrum table on the front.

```python
from picaflor.simulate import Simulation

sim = Simulation(topcon)
iv = sim.light_iv()
print(sim.b3d, sim.hx, sim.hz)
print(f"Voc {iv.voc:.4f} V, Jsc {1000 * iv.isc:.2f} mA/cm2, FF {100 * iv.ff:.2f} %, eff {iv.efficiency:.2f} %")
```

```text
False 20 20
Voc 0.7111 V, Jsc 39.47 mA/cm2, FF 82.08 %, eff 23.04 %
```

The device values are illustrative, typical-order numbers, not a calibrated cell.

## Example 2: a 3D IBC cell with rear point contacts

An n-type IBC cell: p⁺ emitter fingers and n⁺ back-surface-field (BSF) fingers alternate on the rear, and each finger
is contacted through a row of point openings in the dielectric. The front has a light n⁺ front-surface field and no
metal.

**Unit cell.** Across the fingers (x): half an emitter finger at x = 0, half a BSF finger at x = W, separated by an
undiffused gap. Along the fingers (y): half a contact opening at y = 0 (row 1), the rest passivated. The contact
spacing along the fingers is 2L. Because the contacts vary along y, this needs the **3D layout**.

```python
rear_ibc = surface(
    col_widths=[0.06, 0, 0.04, 0.10, 0.04], col_units=["mm", FIT, "mm", "mm", "mm"],
    row_lengths=[0.04, 0, 0, 0, 0], row_units=["mm", FIT, FIT, FIT, FIT],
    #               emitter  emitter  gap   BSF   BSF
    #               +contact                      +contact
    contact=  table([2,      0,       0,    0,    2   ],     # row 1: the contact openings (mΩ·cm²)
                    [0,      0,       0,    0,    0   ]),    # rows 2-5: no metal
    sheet_rho=table([100,    100,     0,    -50,  -50 ]),    # p⁺ emitter (+), undiffused gap (0), n⁺ BSF (−)
    jo1=      table([600,    10,      5,    15,   1000],     # fA/cm², row 1: metal-contacted spots
                    [10,     10,      5,    15,   15  ]),    # rows 2-5: passivated
    jo2=table([0] * 5), gsh=table([0] * 5),
    trans=table([0] * 5),                                     # no light through the rear
    haze=     table([80,     20,      20,   20,   80  ], [20] * 5),
    spec_ref= table([85,     95,      95,   95,   85  ], [95] * 5),
    diff_ref= table([85,     95,      95,   95,   85  ], [95] * 5))

front_ibc = surface(
    col_widths=[0, 0, 0, 0, 0], col_units=[FIT] * 5,
    contact=table([0] * 5), sheet_rho=table([-200] * 5), jo1=table([5] * 5), jo2=table([0] * 5),
    gsh=table([0] * 5), trans=table([98] * 5), haze=table([80] * 5), spec_ref=table([50] * 5),
    diff_ref=table([92] * 5))

ibc = PC3DDevice(
    width_mm=0.5, length_mm=0.25, height_um=160, enable3d=True,
    temperature_c=25, doping=-1.5e15, ni=8.56e9, ca=8.3e-31,
    si_diffusivities=True, dn_entered=0, dp_entered=0,
    tau_n_entered=5, tau_n_units="ms", tau_p_entered=5, tau_p_units="ms",
    series_r=0.1,
    front=front_ibc, rear=rear_ibc,
    spectrum=SPECTRUM, spectral=SPECTRAL, illumination=Illumination(),
    description="IBC cell with rear point contacts")

sim = Simulation(ibc)
iv = sim.light_iv()
print(sim.b3d, (sim.hx, sim.hy, sim.hz))
print(f"Voc {iv.voc:.4f} V, Jsc {1000 * iv.isc:.2f} mA/cm2, FF {100 * iv.ff:.2f} %, eff {iv.efficiency:.2f} %")
```

```text
True (20, 10, 20)
Voc 0.7085 V, Jsc 41.28 mA/cm2, FF 81.34 %, eff 23.79 %
```

Points to note:

- The Auto resolution uses 20 harmonics along x and z but 10 along y: the shortest row length is 0.05 mm (the five
  `fit mm` rows of the front over L = 0.25 mm), so h = 0.25/0.05 = 5, below the threshold of 10. Notebook 3 checks that a fixed
  resolution of 40 changes the result little.
- The front of an IBC cell has no contacts. The front n⁺ layer has a sheet resistance (−200 Ω/sq), so it carries
  lateral electron current, but no metal; its role here is passivation (low J01).
- The emitter contact sits on a positive sheet resistance, so it collects holes; the BSF contact sits on a negative one,
  so it collects electrons.
- The undiffused gap (sheet resistance 0) has no lateral conduction of its own.

## Saving a device

{func}`~picaflor.device.save_pc3d_file` writes a PC3D device file that PC3D v1.7 opens. It needs an existing PC3D file as a
template, from which it keeps everything picaflor does not model (version line, plot settings):

```python
from picaflor.device import save_pc3d_file, load_pc3d_file
save_pc3d_file(topcon, "my TOPCon.txt", "examples/data/PERC 2D.txt")
same = load_pc3d_file("my TOPCon.txt")
```

## Checklist and common mistakes

- **Sign of the doping and of the sheet resistance.** A wrong sign silently turns an emitter into a BSF and swaps
  which carrier a contact collects. Check that the device has one electron contact and one hole contact.
- **Half features.** Features at x = 0 or x = W are halves; their full width is twice the column width.
- **Contacts on undiffused regions.** A contact on a region with sheet resistance 0 collects the wafer's majority
  carrier (an ohmic base contact, as under a PERC rear contact on a p-type wafer). A minority-carrier contact needs a
  layer of the opposite type under it.
- **Opaque metal.** Set `trans` to 0 under a front finger, otherwise the metal is transparent.
- **`fit mm` columns.** If no column is `fit mm`, make the widths add up to W yourself. Any shortfall is given to
  column 5 (it always extends to x = W) and anything beyond W is cut off.
- **Resolution.** Run once with `resolution=40` and compare. Features narrower than the node spacing are averaged
  over a node ({doc}`simulations`).
- **3D layout without variation.** If all rows are equal, picaflor runs the 2D solver even with `enable3d=True`.

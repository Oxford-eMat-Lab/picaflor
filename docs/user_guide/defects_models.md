# Bulk defects, temperature, doping and the optical filter

These features come from PC3D's *Recombination* and *Models* sheets and the filter cells of its *Illumination* sheet.
The physics is in {doc}`../modelling/defects` and {doc}`../modelling/materials`.

The examples on this page start from the PERC example:

```python
import dataclasses
from picaflor.device import load_pc3d_file
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")
sim = Simulation(dev)
```

## Bulk defects

A bulk defect is extra, localised recombination inside the wafer: a **point** (for example a precipitate), a **line**
(a dislocation or a laser-damaged track) or a **plane** (a grain boundary or a damaged layer). Each behaves as a diode
with saturation current Io and ideality n:

$$J_\mathrm{def} = I_o\left[\exp\!\left(\frac{V_\mathrm{loc}}{n V_t}\right) - 1\right],$$

where $V_\mathrm{loc}$ is the local quasi-Fermi-level splitting at the defect. Io is per defect for a point (A), per unit length for
a line (A/cm) and per unit area for a plane (A/cm²).

| field | meaning |
|---|---|
| `enable_defects` | `("Enable"/"Disable",) * 3` for (point, line, plane) |
| `defect_position` | `((x, y, z), (x, y, z), (x, y, z))` in % of W, L and H. For a point, its location. For a line, the position of the line in the two directions across it, and its extent from 0 to the given % along its own axis. For a plane, its position along its normal and its extent from 0 to the given % in the other two directions. |
| `defect_io` | (A, A/cm, A/cm²) |
| `defect_n` | ideality factors |
| `line_defect_direction` | axis of the line: `"Side"` (x), `"Face"` (y) or `"Top"` (z) |
| `plane_defect_direction` | normal of the plane: `"Side"` (x), `"Face"` (y) or `"Top"` (z) |
| `defect_damping` | under-relaxation of the defect rate between iterations (default 0.5; not stored in PC3D files) |

As for all lateral positions, y is measured from y = L towards row 1, as in PC3D.

```python
import dataclasses
dev_def = dataclasses.replace(
    dev,
    enable_defects=("Disable", "Disable", "Enable"),            # a plane
    plane_defect_direction="Side",                               # normal along x: a vertical grain boundary
    defect_position=((50, 50, 50), (50, 100, 50), (50, 100, 100)),   # plane at x = 50 % of W, full height
    defect_io=(1e-9, 1e-8, 1e-12))                               # 1 pA/cm2
r = Simulation(dev_def).solve(0.6)
print(r.r_defect)                                                # defect recombination, cm-2 s-1
```

A defect that varies along y (a point, a line not along y, a plane facing y) makes the problem 3D. The defect is lumped
onto the nearest nodes, so its position is rounded to the node grid; check the resolution.

(temperature-model-ug)=
## Temperature

`temperature_c` always sets the thermal voltage. With the **temperature model** enabled
(`enable_temperature_model="Enable"`), {meth}`~picaflor.device.PC3DDevice.with_temperature` also edits the device the way
PC3D edits its cells when the temperature changes:

- **ni** from a fit through three (T, ni) points (`temp_ni_model`, default 200 K: 4.7 × 10⁴, 300 K: 10¹⁰,
  400 K: 5.6 × 10¹² cm⁻³);
- **absorption coefficients** shifted in photon energy by the change of the silicon band gap (Varshni form with
  `temp_optics_model` = (β, γ) = (0.473 meV/K, 636 K));
- **lifetimes** scaled by (T/T0)^`temp_exponent` (default exponent 1);
- **J01, J02 and Gsh** scaled by (ni/ni0)^x with x = `temp_surface_model` (default 2, 1, 0).

```python
d = dataclasses.replace(dev, enable_temperature_model="Enable")
for t in (25, 50, 75):
    iv = Simulation(d.with_temperature(t)).light_iv()
    print(t, f"{iv.voc:.4f} V", f"{iv.efficiency:.2f} %")
```

Without the model, `with_temperature` only changes `temperature_c` (and so Vt and, with `si_diffusivities`, the
diffusivities); this rarely suits a temperature study, because ni is then unchanged. The alternative is a set of
silicon models that follow the temperature, with surface tables and absorption scaled by them ({doc}`temperature`).

## Doping

With the **doping model** enabled (`enable_doping_model="Enable"`), {meth}`~picaflor.device.PC3DDevice.with_doping` also
rescales:

- the **bulk lifetimes**, as τ ∝ (N/$N_\mathrm{onset}$)^exponent above $N_\mathrm{onset}$ (`doping_bulk_model` = (5 × 10¹⁵ cm⁻³, −0.8));
- the **J01 of undiffused surface regions** (sheet resistance 0 and J01 > 0), as
  J01 ∝ 1/[1 + (N/$N_\mathrm{ref}$)^α] (`doping_surface_model` = (9 × 10¹⁵ cm⁻³, 0.75)): a passivated surface's J0 falls as the
  wafer doping rises.

```python
d = dataclasses.replace(dev, enable_doping_model="Enable")
for n in (5e15, 1e16, 3e16):
    print(n, d.with_doping(n).tau_n)
```

(optical-filter-ug)=
## Optical filter

The filter models light that has passed through something above the cell, typically the top cell of a tandem. It
transmits photons below a band gap and blocks those above it, with a linear edge:

| field | meaning |
|---|---|
| `illumination.optical_filter` | `"Enable"` / `"Disable"` |
| `illumination.filter_bandgap` | band gap $E_g$ of the filter, eV (default 1.7) |
| `illumination.filter_edge` | width ΔE of the absorption edge, eV (default 0.3) |
| `illumination.filter_subgap` | sub-gap loss, % (default 5) |

{meth}`~picaflor.device.PC3DDevice.with_optical_filter` switches it and writes the filter column (column 4) of the
spectrum table: (100 − subgap) % for photon energies below $E_g$, 0 above $E_g$ + ΔE, linear in between. The filter acts on
**front** light only (spectrum and monochromatic); rear light is unfiltered.

```python
bottom_cell = dev.with_optical_filter(True, bandgap=1.68, edge=0.1, subgap=5)
iv = Simulation(bottom_cell).light_iv()
print(f"{1000 * iv.isc:.2f} mA/cm2")
```

The efficiency of a filtered cell is still referred to the unfiltered incident power, as in PC3D.

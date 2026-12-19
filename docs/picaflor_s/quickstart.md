# Quickstart

## A device

A {class}`~picaflor_s.device.PC3SDevice` holds every input of PC3S's Device, Dashboard and Optics sheets. Its defaults are
PC3S's saved example ("Nitride passivated n+"); change any field by keyword:

```python
from picaflor_s import PC3S, PC3SDevice
from picaflor_s.defaults import coating_table

dev = PC3SDevice(
    texture_type="Pyramids", texture_angle_deg=54.7, texture_depth_um=3.0, base_height_um=2.0,
    doping_type="n-type", doping=5e15, tau_n_us=5000.0, tau_p_us=5000.0,
    diffusion_type="p-type", diffusion_shape="gaussian", diffusion_peak=1.5e19, diffusion_depth_um=0.5,
    charge_peak=-2e12, charge_valley=-2e12, s_peak=3000.0, s_valley=3000.0,
    coating=coating_table((("Al2O3 (Malitson-Dodge 1972, o)", 5.0), ("SiN 2.1 (PC3S example)", 75.0))),
    contact_mode="Bipolar", resolution=40,
)
```

## A simulation

`PC3S(dev)` builds the grid, the texture and the doping. The macros then run in the order of PC3S's buttons:

```python
s = PC3S(dev)
rec = s.macro_recombination()      # dark solves at 0.3, 0.5, 0.7 V; two-diode fit
print(rec["J01"], rec["J02"], rec["Gsh"])          # fA/cm², nA/cm², mS/cm²
rho = s.macro_sheet_rho()          # Lateral solve; Ω/sq
spec = s.macro_spectral()          # rows of λ, reflected, absorbed, collected, transmission (%)
jv = s.dark_jv((0.5, 0.6, 0.7))    # J and J0(V) at any voltages
```

A single solve, as PC3S's Solve button runs it, uses the device's contact mode, voltage and light setting:

```python
from dataclasses import replace
r = PC3S(replace(dev, contact_mode="Open", illumination="Light")).solve()
print(r.converged, r.iterations, r.total_recombination, r.total_generation)
```

## Numerics

By default picaflor-s solves PC3S's equations by Newton's method, to round-off. `PC3S(dev, numerics=Numerics.legacy())`
(with `from picaflor_s.numerics import Numerics`) runs PC3S's own relaxation and gives PC3S's numbers bit for bit; at its
convergence goal those can be up to a few per cent from the converged solution ({doc}`user_guide/numerics`, example
notebook 10).

## Files

```python
dev.to_file("my_surface.txt")                 # PC3S's own device-file format (PC3S v1.0 loads it)
dev = PC3SDevice.from_file("my_surface.txt")
dev = PC3SDevice.from_workbook("PC3S v1.0.xlsm")   # the saved state of a PC3S workbook
```

Next: {doc}`user_guide/index` for every step in detail, the {doc}`../tutorials/index` for complete surfaces (TOPCon front
and rear, SHJ front), and {doc}`modelling/index` for the physics.

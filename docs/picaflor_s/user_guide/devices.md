# Describing a device

A {class}`~picaflor_s.device.PC3SDevice` is a dataclass with one field per input cell of PC3S's Device, Dashboard and
Optics sheets. Fields not given keep their defaults, which are PC3S's saved example ("Nitride passivated n+": a
p-type wafer with an n⁺ Gaussian diffusion on 3 µm pyramids, SiO₂/SiN coating).
{meth}`PC3SDevice.example() <picaflor_s.device.PC3SDevice.example>` returns that example; start from it or from scratch:

```python
from dataclasses import replace
from picaflor_s import PC3SDevice

dev = PC3SDevice()                                   # PC3S's example
dev2 = replace(dev, diffusion_peak=5e19, resolution=30)   # a copy with changes
```

A `PC3SDevice` is not changed by the simulation; to vary an input, make a new one with `dataclasses.replace` and a new
`PC3S` object.

## The groups of inputs

| group | fields | page |
|---|---|---|
| texture | `texture_type`, `texture_angle_deg`, `texture_depth_um`, `base_height_um` | {doc}`../modelling/geometry` |
| diffusion | `diffusion_type`, `diffusion_shape`, `diffusion_peak`, `diffusion_depth_um` | {doc}`../modelling/doping` |
| wafer | `doping_type`, `doping`, `tau_n_us`, `tau_p_us` | {doc}`../modelling/materials` |
| passivation | `s_peak`, `s_valley`, `s_shape`, `charge_peak`, `charge_valley`, `charge_shape` | {doc}`../modelling/recombination` |
| material | `ni25`, `temperature_c`, `permittivity`, `auger_p`, `auger_n`, `vp_slope`, `vp_onset`, `vn_slope`, `vn_onset` | {doc}`../modelling/materials` |
| statistics and band-gap narrowing (opt-in) | `statistics`, `ionization`, `nc`, `nv`, `ed`, `ea`, `gd`, `ga`, `bgn` | {doc}`../modelling/statistics` |
| mobility (opt-in) | `mobility` | {doc}`../modelling/materials` |
| defects | `defect_enable`, `defect_position`, `line_defect_direction`, `plane_defect_direction`, `defect_tau_n_ns`, `defect_tau_p_ns`, `defect_bgn` | {doc}`../modelling/defects` |
| simulation | `resolution`, `contact_mode`, `voltage`, `illumination`, `convergence`, `max_iterations`, `damping` | {doc}`simulations` |
| optics | `coating`, `encapsulation_index`, `spectrum`, `spectrum_select`, `front_suns`, `front_power`, `mono_lambda`, `spectral_lambdas` | {doc}`optics` |
| text | `description` | |

## Units and conventions

- Lengths in µm (`*_um`), angles in degrees, densities in cm⁻³, Q_f in cm⁻² (signed, units of q), S in cm/s,
  lifetimes in µs (wafer) and ns (defects), temperature in °C.
- `diffusion_peak` is the surface concentration the process gives **on a planar wafer**; the texture changes it
  ({doc}`../modelling/doping`).
- `voltage` is in V, except in Lateral mode (mV).
- Strings are PC3S's own: `"Pyramids"`, `"p-type"`, `"gaussian"`, `"Uniform"`, `"Bipolar"`, `"Enable"`…
  ({doc}`../reference/parameters` lists every allowed value).

## Derived properties

| property | value |
|---|---|
| `dev.vt` | thermal voltage at `temperature_c`, V |
| `dev.ni` | intrinsic density at `temperature_c`, cm⁻³ |
| `dev.texture` | (texture code, angle in rad, depth in cm), planar if angle or depth is 0 |
| `dev.surface_type` | 1 (p-type) or 2 (n-type): the net type at a planar surface |
| `dev.tau_n`, `dev.tau_p` | lifetimes in s, with PC3S's handling of entries ≤ 0 |
| `dev.background_type` | 1 or 2 for the wafer |

## Labelling your inputs

The tutorial devices are labelled *illustrative*: their passivation (S, Q_f) and coating parameters are plausible
values chosen to show the method, not measurements. Put the source of your own values in `description`; it is saved
in the device file.

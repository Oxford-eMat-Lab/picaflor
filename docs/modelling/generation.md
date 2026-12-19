# User-defined generation

PC3D computes the photogeneration G(x, y, z) from its optical model ({doc}`optics`). For some work the generation
should be an input instead:
- to use generation from a ray tracer or a wave-optics calculation;
- to model a non-standard illumination;
- in a code-to-code comparison, so that two simulators solve the same electrical problem.

{class}`picaflor.generation.UserGeneration`, set as `PC3DDevice.user_generation`, replaces the optical generation in
every electrical solve.

```python
from picaflor.generation import UserGeneration, beer_lambert_profile

dev = dataclasses.replace(dev, user_generation=UserGeneration(z_um=z, g=g))         # G(z), cm⁻³ s⁻¹
dev = dataclasses.replace(dev, user_generation=UserGeneration(z_um=z, x_um=x, g=g2d))   # G(x, z), 2D
dev = dataclasses.replace(dev, user_generation=beer_lambert_profile(dev))           # a synthetic G(z)
```

## The profile

- `z_um`: depth positions from the front, µm, strictly increasing and covering [0, H].
- `x_um` (2D only): lateral positions, µm, covering [0, W]. In 3D a G(z) profile is used for every (x, y).
- `g`: values in cm⁻³ s⁻¹, row-major [ix, iz] in 2D.
- The profile is taken as piecewise linear on its own grid.

## Mapping onto PC3D's nodes

`projection="spectral"` (default) projects the depth profile exactly onto PC3D's cosine basis, cos(pπz/H) for
p = 0 … Mz. The integrals of the piecewise-linear profile are evaluated analytically. The node values are then the
truncated series at the nodes, so the solver's DCT recovers exactly those coefficients. A steep near-surface profile
(the first micrometres absorb the blue light) is thus represented without the sampling error of node interpolation.
`projection="linear"` interpolates the profile onto the node positions z_k = k·H/Mz instead. In the comparisons that
motivated the projection, the linear mapping lost up to 0.6 % of the collected current at 20–160 harmonics, against
10⁻⁴ to 4 × 10⁻⁶ with the projection. In 2D the lateral direction is interpolated linearly onto the nodes.

With `conserve=True` (default), the node field is then scaled so that its trapezoidal integral, the one PC3D uses for
G_tot and R_tot, equals the profile's own integral (trapezoid in z, averaged over x in 2D). The two codes of a
comparison then see the same total generation, as PC3D's own optics guarantee by rescaling.

## A synthetic profile for comparisons

{func}`~picaflor.generation.beer_lambert_profile` builds a laterally uniform G(z) from the device's own spectrum table:
planar two-pass Beer–Lambert absorption through the front spectral transmission,

$$G(z) = \sum_\lambda \Phi_\lambda\,T_f(\lambda)\,\alpha(\lambda)\left[e^{-\alpha z} + R_b\,e^{-\alpha(2H - z)}\right],$$

with R_b the rear reflectance (0.9 by default), on a grid refined towards the front. It is an input shared by both
codes of a benchmark, **not** a model of the device's optics (it has no light trapping beyond two passes).

## Storage

The profile is saved in the device file as `picaflor.Generation.*` lines, which PC3D ignores.

## Validation

With the generation picaflor's optics produce for PERC 2D supplied back as a user profile (linear mapping, on the node
grid), the node generation is identical and the light I–V is bit-identical to the optical solve with the same G_tot.
The profile integrals give G_tot to 10⁻¹³. The benchmark against Quokka3 used this
route for every case ({doc}`../validation`).

# Reference

Look-up tables of every input, output and constant. For the meaning of the physics behind each parameter, follow the
links to the {doc}`../modelling/index`.

```{toctree}
:maxdepth: 1

device_parameters
surface_parameters
illumination_parameters
physics_parameters
temperature_options
results
constants
glossary
```

- {doc}`device_parameters`: every field of {class}`~picaflor.device.PC3DDevice`, its unit, default and PC3D file key.
- {doc}`surface_parameters`: the surface layout and the nine 5 × 5 tables of {class}`~picaflor.device.SurfaceSpec`.
- {doc}`illumination_parameters`: {class}`~picaflor.device.Illumination` and {class}`~picaflor.device.Shape`.
- {doc}`physics_parameters`: every option of {class}`~picaflor.physics.Physics` (the v1.0 extensions), and the other
  device and simulation fields added in v1.0.
- {doc}`temperature_options`: the options of the temperature-dependent silicon models and of free-carrier absorption,
  by quantity, with the defect library, the metals of a full cell and the temperature ranges of the sources.
- {doc}`results`: the content of every result object.
- {doc}`constants`: physical constants, unit conversions and fixed numerical settings.
- {doc}`glossary`: terms and symbols.

The {doc}`../api/index` documents every module, class and function. The picaflor-s add-on has its own reference:
{doc}`../picaflor_s/reference/index` (every {class}`~picaflor_s.device.PC3SDevice` field with its PC3S cell and file key, in
{doc}`../picaflor_s/reference/parameters`).

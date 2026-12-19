# Extensions beyond PC3D

picaflor 1.0 adds physics and device descriptions that PC3D v1.7 does not have. They were designed so that picaflor remains a
faithful port. Every extension is **opt-in**: with every switch at its default and `Numerics.legacy()`, picaflor runs
PC3D's code paths unchanged and reproduces picaflor 0.2, and therefore PC3D v1.7, bit for bit (3 213 reference values,
0 differences). With the default numerics the same equations are solved to round-off ({doc}`numerics`).

This page describes how the extensions enter PC3D's model. The following pages give each model's equations, sources,
numerical treatment and validation.

| page | extension | enters |
|---|---|---|
| {doc}`silicon_models` | radiative recombination (Trupke, Altermatt), Niewelt Auger, Klaassen mobility, Schenk band-gap narrowing, Couderc n_i | bulk recombination R, diffusivities D(Γ), n_i,eff, equilibrium |
| {doc}`skins` | injection-dependent J0 (tables in Δn or V), surface SRH, J0(V) from PC3S | surface recombination R_s |
| {doc}`contacts` | MIS contacts (thermionic emission with tunnelling), vertical resistance under contacts | contact terms of the surface balance |
| {doc}`layouts` | any number of rectangles and circles per surface; layout check | surface mapping, resolution |
| {doc}`generation` | user-defined G(z) or G(x, z) | photogeneration G |
| {doc}`luminescence` | PL and EL spectra and images, photon bookkeeping, photon recycling | post-processing of a solution |
| {doc}`network` | full cell: fingers, busbars, pads, edges, illumination maps | post-processing of unit-cell tables |

The Quokka3 bridge ({doc}`../user_guide/quokka3`) and the vectorised solvers complete the release. Every extension
is solved by the default Newton stage as well ({doc}`numerics`).

Version 2.1 adds further opt-in models, each behind its own switch and validated against
independent references:

| page | extension | enters |
|---|---|---|
| {ref}`srh-levels` | SRH through any number of defect levels, the boron–oxygen defect, measured τ(Δn) curves | bulk recombination R |
| {doc}`contacts` | Schottky (MS) contacts with image-force lowering and a minority path; transport-layer selective contacts, with a stack per contact polarity; resistive metal in the unit cell | contact terms of the surface balance; the metal's own potential |
| {ref}`skin-vertical-resistance` | resistance between the bulk and the skin at every conducting node | the skin's own potential |
| {ref}`skin-fixed-charge` | fixed charge over the surface SRH, through a quasi-equilibrium space-charge region | surface recombination R_s |
| {doc}`network` | a rear grid in the full-cell network | post-processing of unit-cell tables |
| {ref}`tandem-model` | a two-terminal tandem with a lumped top cell and luminescent coupling | the bottom cell's spectrum; series connection |
| {ref}`textz-model` | Text-Z optics: T_ext and Z with the 4n², Green, McIntosh, Z(α) and extended Basore models | photogeneration G (a user generation) |
| {ref}`transient-model` | small-signal transients of 1D cells: PCD, TPV, TPC | linearised equations around a steady state |
| {doc}`../picaflor_s/modelling/statistics` | Fermi–Dirac statistics and incomplete ionisation in picaflor-s | picaflor-s's densities and Poisson's equation |

The analysis functions (current losses, series resistance, temperature coefficients, optical balance, Lambertian
reference, QSS lifetime, fitting) work on solved cells and change no equation ({doc}`../user_guide/analysis`).
Example notebooks 11–15 use every version 2.1 extension ({doc}`../tutorials/index`).

## The switches: `Physics`

The options travel with the device as {class}`picaflor.physics.Physics`, a frozen dataclass in the `physics` field of
{class}`~picaflor.device.PC3DDevice`:

```python
from picaflor.physics import Physics

dev = dataclasses.replace(dev, physics=Physics.modern(skin_j0_rear=((0.6, 1.5), (0.7, 1.0)), skin_j0_x="v"))
```

- `Physics()` is PC3D v1.7.
- `Physics.modern()` switches on the five silicon models together.
- `Physics.quokka3_free(skin_nieff)` reproduces the models of the free Quokka3 core.
- `physics.with_(...)` returns a copy with some fields changed, validated by {meth}`~picaflor.physics.Physics.check`.

Every field is described in {doc}`../reference/physics_parameters`.

`save_pc3d_file` writes every non-default field as a `picaflor.Physics.<name>=<value>` line. PC3D's file reader skips
keys it does not know, so the file still opens in PC3D v1.7, which then runs its own physics. A device with default
physics writes a file identical to one from picaflor 0.2.

## Place of each extension in the equations

PC3D's bulk equations ({doc}`bulk`), in Γ and Ψ, are

$$\nabla^2\Psi = Q_\Psi,\qquad \nabla^2\Gamma - L^{-2}\Gamma = Q_\Gamma ,$$

with all non-linearity in the source terms, and the surface flux balance ({doc}`boundaries`) is

$$E_p = F_p - R_s + \mathrm{Lat}_p + \frac{1}{q}T_p = 0,\qquad E_n = F_n - R_s + \mathrm{Lat}_n - \frac{1}{q}T_n = 0,$$

where PC3D's contact terms are $T_p = G_{c,p}(V_p - \phi_p)$ and $T_n = G_{c,n}(V_n - \phi_n)$.

The extensions change only these ingredients:

1. **Bulk models** change R (radiative, Niewelt Auger, SRH with n_i,eff), the equilibrium densities n0 and p0
   (n_i,eff from Couderc and Schenk), and the diffusivities. With an injection-dependent mobility, D_n(Γ) and
   D_p(Γ) vary through the cell, and picaflor uses the exact quasi-neutral Q terms for variable D ({doc}`silicon_models`).
   The left-hand operators stay linear with constant coefficients, so the Fourier solution ({doc}`fourier`) is
   unchanged.
2. **Skin laws** add to R_s and to its derivative in the surface Jacobian ({doc}`skins`).
3. **Contact laws** replace T_p and T_n by the MIS element or the series resistance, and the contact conductance in the
   Jacobian by the law's slope ({doc}`contacts`).
4. **Layouts** replace PC3D's 5 × 5 tables in the mapping of surface properties onto nodes, in the optics and in the
   Auto resolution ({doc}`layouts`).
5. **User generation** replaces the optical model's G(x, y, z) in electrical solves ({doc}`generation`).

The 1D, 2D and 3D solvers and the fast solvers share these hooks. When a hook's switch is off, the hook is not called,
which is how the PC3D paths stay bit-identical.

Luminescence ({doc}`luminescence`) and the full-cell network ({doc}`network`) work on converged solutions and do not
change the solve.

## Validation of the extensions

Each extension had written pass criteria, fixed before its code and checked by
tests that are part of the test suite ({doc}`../validation`). The references are independent:

- the published equations and tables of each model, to round-off;
- independent solvers written for the purpose: a 1D finite-volume and `solve_bvp` drift-diffusion code with the same
  physics, and a continuum solver for the full-cell network;
- Quokka3 3.1.2 (free core), with the same physics in both codes;
- closed forms (the ohmic limit of an MIS contact, the J0 law of a constant table, reciprocity).

Each test suite was also checked by planting errors in the code ("dry runs"): every planted error had to fail its
intended test and no other.

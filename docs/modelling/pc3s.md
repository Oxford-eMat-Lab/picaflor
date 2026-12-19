# PC3S physics

PC3S computes the surface parameters PC3D needs by solving the full semiconductor equations inside the near-surface
region of a textured wafer ({ref}`Basore 2021 <ref-basore2021>`). It is the picaflor-s add-on, `picaflor_s`, and its physics and
numerics are described in full, as coded, in picaflor-s's {doc}`../picaflor_s/modelling/index`.

In brief: unlike PC3D, PC3S is not quasi-neutral. It solves Poisson's equation and the two continuity equations in a
small box that holds one symmetric piece of the texture (a planar slab, half a V-groove, or a quarter of an upright or
inverted pyramid) above a thin planar base, so space-charge regions, surface charge and band bending are resolved
({doc}`../picaflor_s/modelling/geometry`, {doc}`../picaflor_s/modelling/equations`). The dopant profile comes from a simulation of
the diffusion into the textured surface ({doc}`../picaflor_s/modelling/doping`), the optics from thin-film optics of up to
three coatings on the facets with two bounces ({doc}`../picaflor_s/modelling/optics`), and PC3S's three macros reduce the
solutions to J01, J02 and Gsh, the sheet resistance and the spectral transmission ({doc}`../picaflor_s/modelling/macros`).

How these results enter a picaflor device is in {doc}`../user_guide/pc3s`.

# Doping by diffusion

[VBA: Doping.CalculateDoping, SolveTimeStep, DopantIncrease; Functions.SurfaceType]

PC3S does not map a planar profile onto the texture: it **simulates the diffusion process on the textured surface**.
Dopant enters through the facets, and peaks, edges and valleys receive different amounts per volume, so the profile
depends on position.

## The diffusion equation

Fick's law with a constant diffusivity, ∂N/∂t = D∇²N, is integrated to D·t = d²/4, where d = √(4Dt) is
`diffusion_depth_um`. With D = 1 the time step and the number of steps are

$$n_\mathrm{steps} = \mathrm{round}\!\left[\left(\frac{2d}{\Delta z}\right)^2\right] + 10,\qquad \Delta t = \frac{d^2/4}{n_\mathrm{steps}}.$$

Each step is explicit: at every active node,

$$\Delta N = \frac{\Delta t}{f_v}\Big[k_x^2(N_{i-1} + N_{i+1}) + k_y^2(N_{j-1} + N_{j+1}) + k_z^2(N_{k-1} + N_{k+1})
- 2(k_x^2 + k_y^2 + k_z^2)N\Big],$$

with mirror neighbours at the box faces, the node itself for neighbours in the void, f_v the volume fraction
({doc}`geometry`) and k² = 1/Δ² (zero in the dimensions not solved). Negative results are set to zero.

## Diffusion shapes

| `diffusion_shape` | initial condition | during the diffusion | on a planar surface |
|---|---|---|---|
| `"gaussian"` | a dose N_0·√π·d/(cos θ·Δz) on every surface node | all nodes evolve (fixed dose, drive-in) | Gaussian, surface N_0 |
| `"erfc"` | N_0 on every surface node | surface nodes held at N_0 (constant source) | erfc, surface N_0 |
| `"none"` | nothing | — | no diffusion; `diffusion_peak` ignored |

N_0 is `diffusion_peak`, the surface concentration the process gives **on a planar surface**. The factor 1/cos θ puts
the planar dose per projected area onto the larger facet area. In 1D the surface node is reset to N_0 after the
diffusion (the discrete solution's error at the surface).

## Texture effects

On pyramids the tip and the convex edges receive dopant from several facets but have little volume to spread it into,
so their surface concentration and junction depth exceed the planar values; concave valleys receive less per volume.
In PC3S's saved example (2 × 10¹⁹ cm⁻³ planar-equivalent, d = 0.3 µm) the tip reaches 5.3 × 10¹⁹ cm⁻³; in the
TOPCon-front tutorial (1.5 × 10¹⁹ cm⁻³, d = 0.5 µm) the tip reaches 4.2 × 10¹⁹ cm⁻³ and the facets and the valley floor
1.6–1.7 × 10¹⁹ cm⁻³.

## Total doping and surface type

The diffused dopant is added to the wafer doping (`doping`, of type `doping_type`) at every active node, giving N_A and
N_D. The **surface type** is the sign of the net doping at a planar surface,

$$N_s = \pm N_\mathrm{wafer} \pm N_0\quad(+\ \text{for p-type}),\qquad \text{p-type surface if } N_s > 0.$$

A diffused layer of the wafer's type (a high–low junction, e.g. n⁺ on n) or no diffusion gives a surface of the
wafer's type; the Sheet Rho macro needs a surface of the opposite type ({doc}`macros`).

## Wafer resistivity

The wafer's equilibrium densities follow from neutrality,
ψ_b = ±V_t·asinh(N/2n_i) (negative for p-type), n_b = n_i·e^{ψ_b/V_t}, p_b = n_i·e^{−ψ_b/V_t}, and

$$\rho = \frac{V_t}{q\,(p_b D_p + n_b D_n)}$$

with the diffusivities of {doc}`materials` at (p_b, n_b) as acceptor and donor densities.

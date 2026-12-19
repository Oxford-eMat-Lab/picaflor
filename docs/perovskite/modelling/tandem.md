# Tandem on silicon

The equations of the two-terminal tandem of {mod}`picaflor.pvk.tandem`: the perovskite stack in series with a silicon
cell of picaflor. Units: V, A/cm² (positive for photocurrent), Ω cm², C/cm². The use is on
{doc}`../user_guide/tandem`; the limitations are {ref}`LP28 <limit-lp28>` to {ref}`LP31 <limit-lp31>`.

## Circuit

Two cells in series carry one current density J. With V_top and V_b the voltages of the perovskite cell and of the
silicon cell,

$$V = V_\mathrm{top} + V_b - V_\mathrm{ic}(J), \qquad V_\mathrm{ic}(J) = J R + n V_T \ln\!\left(1 + \frac{J}{J_0}\right).$$

V_ic is the drop over the interconnect: a resistor R and, optionally, a diode of saturation current J₀ and ideality n
that conducts in the direction of the photocurrent. For J ≪ J₀ the diode is the resistance n V_T / J₀; a large J₀ is a
diode with a low turn-on voltage. No recombination junction is resolved.

The top cell's current is the stack's terminal current J_top(V_top, t) of {doc}`equations` and {doc}`time`. The
bottom cell is its steady curve J_b(V_b) under the light that reaches it, taken at every instant, with three optional
terms:

$$J = \left[J_b(V_b) - \frac{V_b}{R_\mathrm{sh}}\right] M(V_b) + \eta J_\mathrm{rad} - \frac{dQ}{dt}.$$

- **Reverse bias.** R_sh is an added shunt. M is Miller's multiplication factor of the reverse current,
  M = 1 / (1 − (|V_b| / V_br)^m) for V_b < 0 and 1 otherwise, with the breakdown voltage V_br and the exponent m, an
  input without a default. Both keep J falling with V_b.
- **Luminescent coupling.** The bottom cell collects the fraction η of the top cell's radiative recombination
  current, J_rad = q ∫ B (n p − n_i² γ_n γ_p) dx over the perovskite (γ = 1 with Boltzmann statistics,
  {doc}`statistics`). η is a number, or a profile w(x) computed from the optics, which weights the recombination at
  each depth (below).
- **Stored charge.** Q(V_b) = q H ⟨Γ⟩ is the charge of the excess carriers in the wafer (H its height, ⟨Γ⟩ the mean
  excess density of the steady solve at V_b), taken to follow the bottom voltage. dQ/dt uses the variable-step
  second-order backward formula over the accepted steps of the march (first order on the first step and after a jump).

## The bottom curve

{class}`~picaflor.pvk.tandem.BottomCurve` is a table (V_k, J_k) of the terminal voltage, V = V_contact − J R_s for a
picaflor device with a lumped series resistance, from contact-mode solves of the device under the filtered light
(0 V to V_oc + 60 mV in 10 mV steps by default; with `reverse=V_min` the table starts at V_min < 0, in steps of
`reverse_step`, 0.05 V by default, up to 0 V, solved by the silicon engine in reverse bias,
{doc}`../../modelling/reverse_bias`). Between points the monotone piecewise cubic of SciPy's
`PchipInterpolator`, so J_b never rises where the table does not; below the first voltage the straight line through the first two points; above the
last, the recombination current continued exponentially.

## Solving the circuit

For a trial V_top the voltage left for the bottom cell and the interconnect is U = V − V_top, and V_b is the root of

$$g(V_b) = V_b - V_\mathrm{ic}\big(J(V_b)\big) - U = 0,$$

which rises strictly with V_b, so the root is unique also where J_b is flat. A stabilised point (the ions at rest) is
the root in V_top of J_top,rest(V_top) − J(V − V_top) = 0, found by Brent's method. In time, the stack's march takes
the rest of the circuit as a load: the voltage of each step is an unknown and the step solves
J_step(V_top) − J(V(t) − V_top) = 0 ({doc}`time`). A scan is this march with V(t) a ramp.

Where one cell limits, the tandem's short-circuit current is the smaller of the two cells' own, the other cell sits
near its open circuit, and a bottom cell that limits is in reverse bias by about the top cell's voltage. The hysteresis
of the tandem is the top cell's own along the voltage path the circuit gives it: in a bottom-limited tandem the top
cell stays near its open circuit for the whole scan, so the tandem's hysteresis index can be much smaller than that of
the top cell scanned alone, and of the other sign.

## Optics of the top cell on silicon

{func}`~picaflor.pvk.tandem.tandem_optics` runs the transfer matrices of {doc}`optics` with the silicon as the exit
medium, at the wavelength bins of the bottom device's spectrum table. It gives the generation in the perovskite and the
transmittance T(λ) into the silicon, which multiplies the filter column of the bottom device's spectrum
({func}`~picaflor.pvk.tandem.filtered`); the bottom device is then solved with a front transmission of 100 %, because T
already is the fraction that enters the silicon.

**Oblique incidence.** `TransferMatrix(angle=θ₀)`: in layer j, cos θ_j = √(1 − (n₀ sin θ₀ / n_j)²) with complex
indices, on the branch of the forward wave. With c = cos θ, from medium a to b,

$$r_s = \frac{n_a c_a - n_b c_b}{n_a c_a + n_b c_b}, \quad t_s = \frac{2 n_a c_a}{n_a c_a + n_b c_b}, \qquad
r_p = \frac{n_b c_a - n_a c_b}{n_b c_a + n_a c_b}, \quad t_p = \frac{2 n_a c_a}{n_b c_a + n_a c_b}.$$

Unpolarised light is the mean of the two polarisations.

**Pyramids.** `texture="pyramids"`: conformal layers on upright pyramids with (111) facets (base angle
α = arctan √2 = 54.74°). Light at normal incidence on the cell meets a facet at θ₁ = α and its reflection meets the
neighbouring facet at θ₂ = 180° − 3α = 15.79°. With R_k, T_k, A_jk of the two incidences,

$$R = R_1 R_2, \qquad T = T_1 + R_1 T_2, \qquad A_j = A_{j1} + R_1 A_{j2},$$

and the generation likewise along the facet's normal. The junction area per cell area is a = √3, so the generation is
written per junction area (divided by a), the stack is solved per junction area, and the tandem multiplies its
current by a (`PVKTandem(area_factor=a)`). At equal absorbed light the top cell's open-circuit voltage is then lower by
n V_T ln a, n its ideality there.

**Every ray path, with polarisation.** `texture=PyramidTexture(...)` ({mod}`picaflor.pvk.texture`). The texture is the
upper envelope of square-based pyramids of one facet angle, the layers follow the facets, and a ray is followed along
its specular reflections until it leaves upwards; what a facet transmits enters the silicon. The facets have five
orientations (four facets and the floor), so a ray's directions depend only on the sequence of orientations it meets:
the rays are grouped by sequence into paths i with weights w_i. On regular (111) pyramids at normal incidence the paths
are exact: a ray reflected from a facet at (x₀, y₀) (|y₀| ≤ x₀ ≤ a/2, a the base) always meets the facing facet of the
neighbour, at θ₂; it returns towards its own pyramid rising with slope 7/(4√2), below the facet's √2, and meets its
first facet again where |y₀| ≤ 9x₀ − 4a, a region of 1/9 of the facet, at θ₃ = 360° − 5α = 86.32°. So path A (θ₁, θ₂)
has weight 8/9 and path B (θ₁, θ₂, θ₃) 1/9, and all incidences of a ray lie in one plane. For another facet angle and
for a random texture (apex positions uniform in a periodic box, heights uniform between 1 − s and 1 of the largest,
the bases covering the box four times over; a model whose numbers are inputs) the paths come from a ray tracer: each
pyramid is the intersection of four half-spaces, and rays that start on a square grid are followed from facet to
facet.

At an incidence with ray direction d and outward normal n, the unit vectors s = d × n/|d × n| and p = d × s span the
field; the reflected direction is d′ = d − 2(d·n)n and p′ = d′ × s. With `polarisation="tracked"` the field E is
carried as a vector for two orthogonal input polarisations of half the power each:

$$E' = r_s\,(E\cdot s)\,s + r_p\,(E\cdot p)\,p', \qquad
\Delta T = |E\cdot s|^2\,T_s + |E\cdot p|^2\,T_p, \qquad \Delta A_j = |E\cdot s|^2 A_{js} + |E\cdot p|^2 A_{jp},$$

with r, T, A_j of the planar stack at the local angle for s and p (Fresnel's convention, r_p = −r_s at normal
incidence; the s and p fields are orthogonal everywhere in a planar isotropic stack, so their absorptions add without
a cross term). What is left of the field when the ray leaves is R. With `polarisation="mean"` each incidence takes the
mean of s and p, as `texture="pyramids"` does; path A alone with the mean is that model. On regular pyramids s stays s
and p stays p, so the tracked result is the mean of the two polarisations' products; on a random texture the planes
of incidence turn and the two mix. The area factor is 1/cos α.

## A textured interface on planar stacks

**Thickness average.** `thickness_average` takes the optics as the weighted mean over planar coherent stacks, one for
each listed thickness (every combination for several layers): R, T and the layers' absorption are the means, and a
member whose perovskite thickness d_m differs from the layer's own d enters the generation as (d_m/d) g_m(z d_m/d).
It is an incoherent mean: thicknesses that vary over lengths far above the wavelength.

**Graded interface.** `graded` puts N coherent sublayers over a height h between the last layer and the silicon.
Sublayer k has the silicon's volume fraction f_k (linear in depth, or u² for upright pyramids) and Bruggeman's
effective permittivity of the filling medium (ε₁) and silicon (ε₂),

$$f\,\frac{\varepsilon_2 - \varepsilon}{\varepsilon_2 + 2\varepsilon} + (1 - f)\,\frac{\varepsilon_1 - \varepsilon}{\varepsilon_1 + 2\varepsilon} = 0,
\qquad \varepsilon = \frac{b + \sqrt{b^2 + 8\varepsilon_1\varepsilon_2}}{4}, \quad b = f(2\varepsilon_2 - \varepsilon_1) + (1 - f)(2\varepsilon_1 - \varepsilon_2),$$

the root with the larger imaginary part. The power absorbed in a sublayer is divided between the two media as
f Im ε₂ : (1 − f) Im ε₁; the silicon's part counts as light into the silicon, the rest is the row "graded interface"
of the photon balance.

## Light that changes in time

With `illumination=g(t)` the bottom curves are solved at the given `levels` (suns), and between two neighbouring
levels J_b and Q are linear in g at equal voltage; at a level, that level's curve itself. A step of g is a jump of the
march ({doc}`time`).

## Light returning from the silicon

The silicon cell traces the light that its rear sends back to the front with its own optics, which take two internal
reflectances of the front, one for specular and one for diffuse light, per surface region. In a device file they are
those of the silicon cell's own front. Under the top cell they are the stack's reflectances for light arriving from
the silicon: {meth}`~picaflor.pvk.tandem.TandemOptics.front_internal` computes, with the silicon (the real part n_Si of
its index) as the incidence medium and air as the exit medium,

$$R_\mathrm{spec}(\lambda) = R(\lambda;\, 0), \qquad R_\mathrm{diff}(\lambda) = 2\int_0^1 R(\lambda;\, \mu)\, \mu\, d\mu
= \frac{2}{n_\mathrm{Si}^2}\int_0^{n_\mathrm{Si}} R(\lambda;\, s)\, s\, ds,$$

R unpolarised, s = n_Si sin θ the in-plane index, R_spec at normal incidence (on pyramids at the facet angle,
54.74°). The integral runs on panels between the media's indices, each with a change of variable that removes the
square-root singularity of R at a critical angle (96 nodes per panel). The silicon takes one number for each, so the
spectra are averaged over its spectrum's bins with weights S_k = ∂G_k/∂r, the change of the photogeneration of bin k
with the scalar r (the silicon's own optics, only bin k lit), found as a fixed point from the flux-weighted means
(three iterations). To first order this gives the photogeneration of the spectral reflectances applied bin by bin.
`BottomCurve.from_device(front_internal=…)` puts the two scalars into every front region that transmits light;
regions that do not (the metal) keep the file's values.

## The coupling fraction from the optics

{meth}`~picaflor.pvk.tandem.TandemOptics.coupling_profile` computes the share w_Si(x) of the radiative recombination at
each depth of the perovskite that enters the silicon, by reciprocity: the photon flux that depth x emits into an outer
medium M is the absorption at x of light incident from M times M's black-body radiance n_M² L₀, and the internal
emission per volume is 4π n_r² α L₀ (van Roosbroeck and Shockley), so

$$w_M(x) = \frac{\sum_\lambda L_0\, 2\pi \int_0^{n_M} a_M(x;\, s)\, s\, ds}{\sum_\lambda 4\pi n_r^2 \alpha L_0},
\qquad L_0 \propto E^2 e^{-E/kT},$$

with a_M the absorbed power per depth for light from M at in-plane index s (the transfer matrices of {doc}`optics`),
α = 4πk/λ and n_r the real part of the perovskite's index, on a grid of 1 nm. In-plane indices above n_r are included:
waves evanescent in the perovskite that couple into a denser medium. The emission starts at the perovskite's band gap
E_c − E_v of the stack: absorption that an optical table gives below the gap does not emit. With a glass sheet in
front, light emitted into the glass that its outer face reflects returns through the stack in part to the silicon. On
pyramids each facet is planar; light that leaves a facet's front is counted as lost.

The coupling current is then

$$J_c = a\, c\, q \int w_\mathrm{Si}(x)\, B\,(n p - n_i^2 \gamma_n \gamma_p)\, dx,$$

a the area factor and c (`collection`, default 1) the share of the photons entering the silicon that it collects (an
input; 1 is an ideal silicon cell). The scalar η of the profile is the depth mean of w_Si. A constant profile gives the
result of the number η.

# Optics and photogeneration

[VBA: WaveOptics.ARC; Photogeneration.SolveGeneration, CalculatePhotogeneration, OriginOnSurface;
Functions.InterpolateColumns]

Light arrives at normal incidence on the wafer plane. It meets each facet at the texture angle θ, passes the coating
stack into silicon (part reflected, part absorbed in the coatings), and generates carriers along straight refracted
rays. For θ > 30° the light reflected by the first facet meets the opposite facet and gets a second chance.

## Silicon

The spectrum table (`spectrum`, up to 59 rows) gives, per wavelength λ (nm): the power of the bin (W/m²), the
absorption coefficient α of silicon (cm⁻¹) and its refractive index n_Si. Values between rows are interpolated by
PC3S's parabolic interpolation through three neighbouring rows; outside the table the end values are used. The complex
index of silicon is n_Si + iκ with κ = αλ/4π. PC3S's default table ({mod}`picaflor_s.defaults`) is AM1.5G binned into 59
bins summing to 1000 W/m², with PC3S's α and n of silicon.

## The coating stack

Up to three layers (`coating`, a 6 × 3 table, **column 0 next to the silicon**). Each layer has a thickness d (nm) and a
dispersion model in the photon energy E = hc/λ:

$$n(E) = n_{2\,\mathrm{eV}} + \frac{dn}{dE}\,(E - 2\ \mathrm{eV}),\quad n \ge 1;\qquad
k(E) = k_\mathrm{FCA}\left(\frac{\lambda}{\lambda_{E_g}}\right)^{3} + k_\mathrm{band}\left(\frac{E}{E_g} - 1\right)^{2}\Big|_{E > E_g},$$

with λ_Eg = hc/E_g. E_g ≤ 0 means no band edge; the free-carrier term is then the constant k = k_FCA. The free-carrier
term rises as λ³ (transparent conductive oxides); the band term starts at E_g (absorbing nitrides, amorphous silicon).
A layer of zero thickness is optically absent. The medium above the stack has index `encapsulation_index` (1 for air,
≈ 1.5 under glass or EVA).

`coating_table` builds the table from named parameter sets ({mod}`picaflor_s.defaults`: PC3S's example SiO₂ and SiN, and
Sellmeier-derived SiO₂, Al₂O₃, MgF₂, Si₃N₄) or from your own five numbers per layer ({doc}`../user_guide/optics`).

## Reflection and transmission

For each polarisation (TE, TM) the reflected fraction R and the fraction T transmitted into silicon follow from the
standard recursion of Fresnel coefficients over the stack ({ref}`Macleod <ref-macleod>`). With s_m = sin θ_m from
Snell's law (n_m s_m constant, complex) and c_m = √(1 − s_m²),

$$r_{ab}^\mathrm{TE} = \frac{n_ac_a - n_bc_b}{n_ac_a + n_bc_b},\qquad
r_{ab}^\mathrm{TM} = \frac{n_bc_a - n_ac_b}{n_bc_a + n_ac_b},\qquad
\rho_m = \frac{r_{m} + \rho_{m+1}e^{2i\beta_m}}{1 + r_{m}\rho_{m+1}e^{2i\beta_m}},\quad \beta_m = \frac{2\pi}{\lambda}n_mc_md_m,$$

R = |ρ₁|² and T = Re(n_Si c_Si)/Re(n₁c₁)·|t|², where t is the product of the layer transmission factors. The light is
half TE, half TM; the coating absorption is A = 1 − R − T for each polarisation, weighted.

## Generation along rays

The light transmitted into a facet travels at angle θ − θ_t from the wafer normal, with θ_t = asin(n_enc sin θ /
n_Si) the refraction angle. For each node PC3S traces the ray back to its origin on each facet orientation it can come
from (two for grooves, four for pyramids), checks that the origin lies on that facet and above the node, and adds

$$G = \Phi_\mathrm{Si}\,c\,\alpha\,e^{-\alpha s},$$

with s the path length from the origin, Φ_Si the photon flux transmitted into silicon (per projected area) and c = cos θ
for the first pass. On a planar surface G = Φ_Si α e^{−αz}. Absorption is neglected (G = 0) when αH ≤ 10⁻⁶, and the
generation in the box is scaled down when its total exceeds Φ_Si (a coarse grid can over-count rays).

## The second bounce

For θ > 30° (π/6) the light reflected by the first facet strikes the neighbouring facet at incidence π − 3θ (15.9°
for 54.7° pyramids). PC3S computes R, T and A there again, adds that coating absorption, and traces the second-pass
generation with the same construction, using the refraction angle of the new incidence, c = cos(π − 3θ), and the
reflected flux of the first pass. For θ > 45° the reflected beam reaches only the lower part of the opposite facet,
below

$$z_\mathrm{min} = \frac{2d}{1 - \tan\theta\,\tan 2\theta}$$

from the peaks (0.40 d for 54.7° pyramids); for 30° < θ ≤ 45° it reaches the whole facet. The reported reflectance is the fraction reflected after
the second bounce; further bounces are neglected (real textures are not periodic). For θ ≤ 30° the first reflection
leaves the wafer.

## The spectrum

`SolveGeneration` (run by {meth}`~picaflor_s.PC3S.solve` when `illumination="Light"`, or by
{meth}`~picaflor_s.PC3S.solve_generation`) sums the generation of every spectrum row up to the row of the largest λ (power
× `front_suns`), and/or of a monochromatic beam (`mono_lambda`, `front_power` in W/cm²), as `spectrum_select` says
("Spectrum", "Mono", "Both"). Photon flux per bin: Φ = Pλ/(q·hc).

## Omissions from the optics

Light trapping from the rear (the box is the front region only, and light leaving its bottom is not returned),
oblique or diffuse incidence, encapsulant absorption, rounding of pyramid tips and valleys, and parasitic absorption in
the silicon beyond band-to-band (free-carrier absorption in the diffused layer).

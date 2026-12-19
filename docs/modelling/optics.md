# Optics and photogeneration

PC3D computes the photogeneration rate G(x, y, z) before the electrical solve. The surfaces are thin optical sheets
with a specular and a Lambertian component; the bulk is a uniform absorber with absorption coefficient α(λ). Lambertian
light is propagated with Basore's Fourier extension of Green's analytic approximation, which follows how the angular
distribution of scattered light changes with depth ({ref}`Basore 2019 <ref-basore2019>`,
{ref}`Green 2002 <ref-green2002>`). The implementation is {class}`picaflor.lambertian.Photogeneration`.

## Inputs

- **Spectrum table** (`spectrum`): wavelength λ, power per bin P (W/m²), α (cm⁻¹) and the filter transmission (%). Each
  row is treated as monochromatic light at its wavelength. The default is PC3D's AM1.5G table in 59 bins totalling
  1000 W/m², with PC3D's silicon absorption coefficients ({mod}`picaflor.data`); the ASTM G173-03 spectra in bins of any
  width, or any spectral irradiance, give tables of any number of rows ({doc}`spectra`).
- **Spectral transmission** (`spectral`): front and rear transmission t(λ) in %, interpolated (parabolically) at each
  wavelength.
- **Surface regions**: area transmission T, haze h, specular and diffuse internal reflectances $R_s$ and $R_d$, mapped onto
  the nodes like the electrical parameters.
- **Illumination**: suns of the spectrum on each side, monochromatic power and wavelength, the illumination shape on
  each side, and the optical filter.

For the monochromatic line and the EQE probes, α and the filter are interpolated from the spectrum table (α
log-parabolically, the filter by a parabola through three rows). For the EQE a device can carry the filter as a function
of the wavelength instead ({ref}`below <filter-function>`).

## Light entering the wafer

At each surface node the incident photon flux Φ = Pλ/(q·hc) (hc = 1239.8424 eV·nm) is split into a specular and a
diffuse part:

$$\Phi_\mathrm{spec} = I\,T\,t(\lambda)\,(1-h)\,\Phi,\qquad \Phi_\mathrm{diff} = I\,T\,t(\lambda)\,h\,\Phi,$$

where I is the illumination-shape factor of the node (1 for uniform light). T·t(λ) is the fraction that enters the
silicon; everything else (reflection, shading, absorption in coatings and doped layers) is lost.

## Propagation through the wafer

**Specular light** travels straight through: the flux reaching the opposite surface is $\Phi_\mathrm{spec}e^{-\alpha H}$.

**Diffuse light** is Lambertian at the surface it leaves, but oblique rays are absorbed faster, so the distribution
collimates with depth. For uniform illumination, Green's approximation gives the transmitted flux as $e^{-\gamma\alpha z}$ with

$$\gamma = \frac{2+\xi}{1+\xi},\qquad \xi = a(\alpha z)^b,\quad a = 0.935,\ b = 0.67,$$

so γ falls from 2 (a fully Lambertian distribution, mean path twice the thickness) towards 1 (collimated) as αz
grows. For laterally non-uniform diffuse light, PC3D expands the flux in the same cosine harmonics as the electrical
solver; each harmonic, with effective wavenumber $k_\mathrm{eff} = \sqrt{k_m^2 + k_n^2}$, is transmitted across the wafer as

$$\frac{\tilde F_{mn}(H)}{\tilde\Gamma_{mn}} = \frac{2}{1+e^{c\,k_\mathrm{eff}H}}\,e^{-\gamma\alpha H},\qquad
\gamma = \frac{2+\xi}{1+\xi+d\,k_\mathrm{eff}H},\quad c = 0.91,\ d = 0.40$$

(Basore 2019, Eq. 12). The factor $2/(1 + e^{c k_\mathrm{eff} H})$ describes lateral spreading, which washes out short-wavelength
patterns. Harmonics with γαH ≥ 10 or $k_\mathrm{eff}H$ ≥ 10 are taken as fully absorbed or spread.

## Reflection at the surfaces and multiple passes

Light arriving at a surface from inside is reflected with the region's internal reflectances. Specular light keeps a
fraction (1 − h) specular (reflectance $R_s$) and scatters a fraction h into diffuse light (reflectance $R_d$). Diffuse
light arriving after crossing the wafer is treated as a mix of a nearly collimated part, of weight (2 − g), and a still
Lambertian part, of weight (g − 1), with g = (2 + ξ)/(1 + ξ) evaluated for the full thickness:

$$\Phi^\mathrm{refl}_\mathrm{spec} = \Phi^\mathrm{in}_\mathrm{spec}R_s(1-h) + \Phi^\mathrm{in}_\mathrm{diff}R_s(2-g)(1-h),$$

$$\Phi^\mathrm{refl}_\mathrm{diff} = \Phi^\mathrm{in}_\mathrm{spec}R_dh + \Phi^\mathrm{in}_\mathrm{diff}R_d\left[(g-1) + h(2-g)\right].$$

(The interpretation of the (2 − g) and (g − 1) weights is ours; the expressions are PC3D's.) The fluxes leaving each
surface are the entering light plus the reflected light. Passes are repeated, front to rear and back, until the total
source flux changes by less than 0.1 % (at most 100 passes). This is PC3D's light trapping: there is no ray tracing
inside the wafer, and a surface's escape loss is 1 − R.

## Generation profiles

After the passes, each surface emits a total specular and diffuse flux into the wafer, and the generation is the sum
of four contributions (specular and diffuse, from the front and from the rear).

**Specular**, at depth z from the emitting surface:

$$G(z) = \Phi_\mathrm{spec}\,\alpha\,e^{-\alpha z}.$$

**Diffuse**, per harmonic (Basore 2019, Eq. 11):

$$\frac{\tilde A_{mn}(z)}{\alpha\tilde\Gamma_{mn}} = \gamma'\,\frac{2}{1+e^{c\,k_\mathrm{eff}z}}\,e^{-\gamma\alpha z},\quad
\gamma = \frac{2+\xi}{1+\xi+d\,k_\mathrm{eff}z},\quad \gamma' = \gamma - \frac{b\,\xi}{(1+\xi)^2},\quad
\xi = a(\alpha z)^b,$$

with a = 0.935, b = 0.67, c = 0.88, d = 0.47, transformed back to the nodes. For uniform light ($k_\mathrm{eff}$ = 0) this reduces
to Green's absorption profile.

Each profile is then normalised so that its integral over the nodes equals the analytically absorbed flux,
$\langle\Phi_\mathrm{spec}\rangle(1 - e^{-\alpha H})$ for specular light and $\tilde\Phi_{00}(1 - e^{-g\alpha H})$ for diffuse light, which removes the discretisation
error of a coarse depth grid. Generation values below 10⁻³·α·Φ̄ (Φ̄ the mean flux emitted by the surfaces) are set to
zero, and depths where $e^{-\alpha z} < 10^{-3}$ receive no generation from that surface. Wavelengths with αH·100 below 10⁻³ (essentially transparent) are skipped.

The total generation per unit area $G_\mathrm{tot}$ (cm⁻² s⁻¹) is the sum of the absorbed fluxes; q·$G_\mathrm{tot}$ is the photogenerated
current density, and it is the $G_\mathrm{tot}$ used in the terminal current.

(illumination-shapes)=
## Illumination shapes

The illumination-shape factor I(x, y) of each side ({func}`picaflor.device.illumination_uniformity`):

| shape | I(x, y) |
|---|---|
| Uniform | 1 |
| Point (on the surface) | exp(−r²/r0²), r0 = diameter/2, centred at (x0, y0) |
| Line, Gaussian | exp(−d²/r0²), r0 = width/2, d the distance from the line |
| Line, Box | 1 within width/2 of the line, 0 elsewhere |

A `Face` line runs along y (it varies in x), a `Side` line along x, and a `Diagonal` line from corner to corner.
Because the side faces are mirror planes, a spot at the centre of the unit cell represents an array of spots with the
unit-cell pitch.

**Buried point source.** A point with depth `point_z` > 0 is not absorbed from the surface; instead a 3D Gaussian
generation exp(−r²/r0²) centred at depth z0 inside the wafer receives the photon flux of the spot
({meth}`~picaflor.lambertian.Photogeneration.buried`). The flux is doubled for each mirror plane the centre lies on. As coded in PC3D, the y position of a
buried spot is measured from y = 0 (row 1), whereas a surface spot's is measured from y = L. This
mimics, for example, two-photon or infrared excitation focused inside the wafer.

The efficiency of a cell under shaped illumination is referred to the incident power weighted by the average of I over
the surface.

(optical-filter)=
## Optical filter

With the filter enabled, the fourth column of the spectrum table holds a transmission that multiplies the **front**
light (spectrum and monochromatic). {meth}`~picaflor.device.PC3DDevice.with_optical_filter` computes it from the band gap
$E_g$, edge width ΔE and sub-gap loss s of the filter, for photon energy E = hc/λ:

$$F(E) = \min\left\{100 - s,\ \max\left[0,\ 100\,\frac{(E_g+\Delta E) - E}{\Delta E}\right]\right\}\ \%,$$

i.e. (100 − s) % below $E_g$, falling linearly to 0 at $E_g$ + ΔE. With ΔE = 0 the filter is a step at $E_g$. It represents a
top cell or any filter above the device; rear light is not filtered.

(filter-function)=
**The filter at the wavelengths of a quantum efficiency.** The spectrum's rows are filtered by the column at their own
wavelengths. A quantum efficiency probes wavelengths between the rows, where PC3D interpolates the column by a parabola
through three rows; next to a steep edge the parabola overshoots and can fall below zero. With
`PC3DDevice.filter_function` set (a function of the wavelength in nm that returns the filter as a fraction; default
None) `eqe_fast` and `eqe_accurate` take the filter from it at each probe wavelength; the rows of the spectrum are still
filtered by the column. On the PERC 2D example under a logistic filter edge at 700 nm, 8 nm wide, with an EQE every
10 nm and no bias light, the EQE with the function equals the filter times the EQE without a filter within 3.2 × 10⁻¹⁶;
the parabola is off by up to 22.2 % absolute and goes down to −7.5 %. {func}`picaflor.pvk.tandem.filtered`, the silicon
cell under a perovskite top cell, sets the function. Without it the results are those of PC3D, bit for bit.

(textz-model)=
## Text-Z optics

Example notebook 14 uses this model ({doc}`../tutorials/index`).

Version 2.1 adds a second optical model next to PC3D's ({mod}`picaflor.textz`): the Text-Z model of
{ref}`Fell et al. 2016 <ref-fell2016>`, also Quokka3's. The optics are lumped into the external transmission T_ext(λ)
and the path-length enhancement Z(λ). The fraction generated in the wafer is A_G = 1 − exp(−αZW), and the profile is

$$G(\zeta,\lambda) = \Phi T_\mathrm{ext}\frac{\alpha}{\cos\theta_1}e^{-\alpha\zeta/\cos\theta_1}
+ \frac{\Phi T_\mathrm{ext}}{W}\left(e^{-\alpha l_1} - e^{-\alpha ZW}\right),\qquad l_1 = \frac{W}{\cos\theta_1}:$$

the first pass at the bulk angle θ_1, the rest spread evenly over the thickness. When ZW < l_1 the remainder is 0 and
the first pass is scaled to A_G. The result replaces picaflor's optics as a user generation ({doc}`generation`), each
wavelength's profile scaled on its depth grid so that its integral is Φ T_ext A_G exactly.

| model | Z |
|---|---|
| `"4n2"` | 4n² (the weak-absorption limit) |
| `"green"` | Green 2002: 4 + ln(n² + (1 − n²)e^{−4αW})/(αW) |
| `"mcintosh"` | Z_∞ + ln(Z_0/Z_∞ − (Z_0/Z_∞ − 1)e^{−αZ_∞Z_pW})/(αZ_pW) (Fell 2016, Eq. (7)) |
| `"user"` | a Z(α) table, linear in ln α |
| `"basore"` | the extended Basore model: A from the pass series with first-pass reflectances R_f1, R_b1, later ones R_fn, R_bn, and specular or diffuse faces; Z from A = 1 − e^{−αZW} |

A diffuse pass transmits T_n = e^{−x}(1 − x) + x²E_1(x), x = αW (exact Lambertian); a specular pass at θ_1,
exp(−αW/cos θ_1). n, Z_0, Z_∞, Z_p and the reflectances are inputs without defaults.

Validation: the Z formulas equal their 50-digit evaluation to 2 × 10⁻¹⁶; every model's profile integrates to
Φ T_ext A_G to 4 × 10⁻¹⁶; the extended model equals an explicit pass-by-pass sum to 9 × 10⁻¹⁵ and conserves light
to 9 × 10⁻¹⁶; a single pass (Z = 1) gives PC3D's planar G_tot to 10⁻¹⁶. Against PC3D's Lambertian optics at weak
absorption the extended model's ideal case differs by about 1 % (αW = 10⁻²…10⁻⁴), the light PC3D's multipass iteration
leaves in flight when it stops. With that light followed by PC3D's own passes to the end, the difference is
1.7 × 10⁻³, 1.5 × 10⁻³ and 5.7 × 10⁻⁴ at αW = 10⁻², 10⁻³, 10⁻⁴, within the 1 % of the test; it does not
vanish as αW → 0, because PC3D's diffuse transport differs slightly from the exact Lambertian pass. Jsc with
T_ext = 1 (PERC 2D spectrum, 180 µm, n = 3.5, illustrative): 4n² 44.63, Green 44.11, exact Lambertian 44.04, single
pass 39.50 mA/cm².

Spectral option. The light I–V needs only the sum of the wavelengths, one depth profile. With `spectral=True` the
generation of a single wavelength can also be asked for (`TextZ.monochromatic`): the same profile, on the same depth grid
and scaled to the same Φ T_ext A_G, for one row of the spectrum, or for any wavelength with its absorption coefficient
and photon flux; a wavelength that PC3D's optics skip (αW·100 below 10⁻³) has no generation. The sum of the one-wavelength
generations over the spectrum table equals the summed generation to 10⁻¹². The quantum efficiency tasks scan with it
({doc}`../user_guide/eqe`).

Limits: no parasitic absorption in the light-trapping passes (A_ppp), free-carrier absorption only with `Physics.fca_model`
({doc}`free_carrier_absorption`; the surface regions lumped with the bulk), front light
only, the profile in depth only (laterally uniform), and no luminescence escape or reabsorption functions.

## Omissions from the optical model

- Wave optics in the coatings and reflection at oblique angles: these are lumped into T and t(λ) (PC3S computes them
  for textured surfaces, {doc}`pc3s`).
- Parasitic absorption in the doped surface layers and free-carrier absorption in the bulk, except as lumped into t(λ)
  or the internal reflectances, or with `Physics.fca_model` ({doc}`free_carrier_absorption`).
- Ray tracing of the real texture inside the wafer; light trapping is described by the haze and reflectances only.
- Photon recycling and luminescence.

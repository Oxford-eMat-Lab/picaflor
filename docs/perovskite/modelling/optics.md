# Optics

The generation G(z) in the perovskite is a function of depth given to `PVKStackDevice.generation`: Beer–Lambert
({func}`~picaflor.pvk.device.beer_lambert`, {doc}`equations`) or transfer matrices ({func}`~picaflor.pvk.optics.tmm_generation`).
Either is scaled by the illumination factor of a state or a protocol (1: as given, 0: dark).

## Transfer matrices

Coherent transfer matrices at normal incidence ({ref}`Pettersson et al. 1999 <ref-pvk-pettersson1999>`) for a stack of
layers between a semi-infinite incidence medium of real index n_in and a semi-infinite exit medium n_out. With the complex
index ñ_j = n_j + ik_j of layer j and ξ_j = 2πñ_j/λ, the interface matrix of j|k is

$$I_{jk} = \frac{1}{t_{jk}}\begin{pmatrix}1 & r_{jk}\\ r_{jk} & 1\end{pmatrix},\qquad
r_{jk} = \frac{\tilde n_j - \tilde n_k}{\tilde n_j + \tilde n_k},\quad t_{jk} = \frac{2\tilde n_j}{\tilde n_j + \tilde n_k},$$

and the layer matrix diag(e^{−iξd}, e^{iξd}). The field in layer j at the distance z from its first face, for a unit
incident amplitude, is

$$E_j(z) = E_j^+\bigl(e^{i\xi_jz} + r''_j\,e^{i\xi_j(2d_j - z)}\bigr),\qquad
E_j^+ = \frac{S''_{11}}{S'_{11}S''_{11} + S'_{12}S''_{21}\,e^{2i\xi_jd_j}},\qquad r''_j = \frac{S''_{21}}{S''_{11}},$$

with S′ the product of the matrices before layer j and S″ that after it. The power absorbed per unit volume over the
incident intensity is Q_j(z) = α_j n_j |E_j(z)|²/n_in with α_j = 4πk_j/λ, and

$$G(z) = \sum_\lambda \Phi_\lambda\,Q(z, \lambda),$$

Φ_λ the incident photon flux of each wavelength bin. The fraction absorbed in a layer is the Gauss–Legendre integral of
Q over its thickness (64 points by default). With the light through the HTL the stack is reversed and z measured from
the ETL interface as before.

## Incoherent superstrate

A glass sheet on the side of the light (`superstrate`) is treated by intensities. The coherent stack is computed with the
glass as its incidence medium (its reflectance R_s and transmittance T_s, and the profile |E|²). With R_ag, T_ag and
R_ga, T_ga the Fresnel intensities of the glass's outer face from outside and from inside, and P = e^{−4πk_g d_g/λ} one
pass through the glass, the intensity that reaches the stack scales the coherent profile by

$$\frac{T_{ag}\,P}{1 - R_sR_{ga}P^2},\qquad
R = R_{ag} + \frac{T_{ag}T_{ga}R_sP^2}{1 - R_sR_{ga}P^2},\qquad T = \frac{T_sT_{ag}P}{1 - R_sR_{ga}P^2}.$$

The glass's absorption is the rest of the power balance, 1 − R − T − Σ A_j: in an absorbing incidence medium the cross
term of the incident and reflected waves makes 1 − R_s differ from the power entering the stack by about k_g/n_g
(10⁻⁶ for soda-lime glass), so the intensity series alone does not close the balance.

## Optical constants

{mod}`picaflor.pvk.materials` holds measured n and k for six materials ({doc}`../reference/optical_constants`), linear in the
wavelength between the table's points; a wavelength outside the table raises `ValueError`. The glass's n is its source's
dispersion formula n = A + Bλ² + Cλ⁻² (λ in µm, 0.31 to 4.6 µm) and its k the table. An `OpticalLayer` also takes a
complex number, a function of the wavelength or a table (wavelengths, n, k), interpolated linearly.

The tables are taken as given ({ref}`LP32 <limit-lp32>`). For a generation computed from them the photons absorbed in
the perovskite are kept per wavelength bin, Φ_k A_k, and `subgap_absorption` reports

$$J_\text{below} = q \sum_{\lambda_k > \lambda_c} \Phi_k A_k, \qquad \lambda_c = \frac{hc}{E_g - \Delta},$$

with E_g = E_c − E_v of the stack and Δ = 0.1 eV, next to the total. `PVKStack` warns when J_below exceeds 1 % of the
total. Δ and the 1 % decide only when the message appears.

## Spectrum

{func}`~picaflor.pvk.optics.am15_photon_flux` converts PC3D's AM1.5 table (power per wavelength bin) to photons per bin,
Φ = P λ/(hc), at the table's wavelengths or at given ones by linear interpolation of the power per bin. The second form
is right only on a grid of about the table's spacing (10 to 40 nm between 300 and 800 nm): it takes a bin's power as if
the bin were as wide as the table's, so a 10 nm grid from 300 to 800 nm gives a photon current of 76.4 mA/cm² where the
spectrum holds 27.6 mA/cm².

`am15_photon_flux(wavelengths, "AM1.5G")` (also `"AM1.5D"`, `"extraterrestrial"`) gives the photon flux of each bin of
the grid from the ASTM G173-03 spectrum, the integral of E(λ) λ/(hc) over the bin, with edges half-way between the
wavelengths ({doc}`../../modelling/spectra`): the photon flux between two wavelengths does not depend on the grid (from
345 to 805 nm within 10⁻⁹ for steps of 1, 2, 5 and 10 nm).

## What is left out

Oblique incidence, scattering, textures and incoherent layers other than the superstrate ({ref}`LP13 <limit-lp13>`);
generation in the transport layers ({ref}`LP12 <limit-lp12>`); materials without a table ({ref}`LP14 <limit-lp14>`).
The method equals the `tmm` package of S. J. Byrnes to 1.3 × 10⁻¹⁵ in reflectance and 3.1 × 10⁻¹⁵ in the profiles
({doc}`../validation`).

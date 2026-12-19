# Luminescence

Photoluminescence (PL) and electroluminescence (EL) images are among the most used characterisation tools for silicon
cells. They map the quasi-Fermi-level splitting, and through it the recombination and transport losses.
{mod}`picaflor.luminescence` computes the luminescence that leaves a simulated cell, from any converged solution, without
changing the solve.

## Reciprocity

The emission is computed from the collection, by the reciprocity between the two
({ref}`Rau 2007 <ref-rau2007>`; {ref}`Donolato 1985 <ref-donolato1985>`). The photon flux escaping through one side
per unit area and wavelength is

$$\phi(\lambda) = \phi_\mathrm{bb}(\lambda)\;\frac{1}{A}\int_V K(\lambda, \mathbf r)\left(e^{\Delta\eta(\mathbf r)/kT} - 1\right)dV .$$

- **K(λ, r)** is the generation at r per unit photon flux incident at λ on that side: the absorption probability density
  of picaflor's own optics. It is computed with exactly the optics call that the Accurate EQE makes, including the optical
  filter column of the spectrum table ({func}`~picaflor.luminescence.escape_kernel`). By reciprocity, the same function
  gives the probability that a photon emitted at r leaves through that side.
- **Δη(r)** = Vt·ln(np/n_i,eff²) is the local quasi-Fermi-level splitting of the solution
  ({func}`~picaflor.luminescence.delta_eta_factor` returns e^{Δη/kT} − 1 on the nodes).
- **φ_bb(λ)** = 2πc/λ⁴ / (e^{hc/λkT} − 1) is the hemispherical black-body photon flux.

{func}`~picaflor.luminescence.spectrum` integrates this at a list of wavelengths and returns the area-averaged spectrum
and, at each wavelength, the depth-integrated value at every lateral node.
{func}`~picaflor.luminescence.image` weights these with a detector response (camera quantum efficiency × filter, a
callable of λ; 1 by default) and sums them over the wavelengths (trapezoid). The result is an EL or PL image on the
lateral nodes: a profile in 2D, a map in 3D.

```python
from picaflor import luminescence as lum

sol = sim.solve_voc()                                   # PL at open circuit (or sim.solve(V, False, 0 * sim.gen, 0.0) for EL)
sp = lum.spectrum(sim, sol, np.arange(900, 1251, 5.0))  # sp.lam, sp.flux, sp.image
img, total, _ = lum.image(sim, sol, lams, response=lambda lam: camera_qe(lam))
```

**When reciprocity holds.** The reciprocity relation is exact when the carrier transport is linear in the excess
density, i.e. at low injection, and in 1D it remains accurate well above. In 2D and 3D at high injection,
non-linear lateral transport (current crowding to the contacts) breaks the linearity: the spectrum is then an
approximation. The images keep the local Δη, as a camera records it.

## Photon bookkeeping and photon recycling

With a radiative model on ({doc}`silicon_models`), the photons emitted inside the wafer can be counted.
{func}`~picaflor.luminescence.emission_balance`:

- takes the spontaneous emission at each node as the model's radiative rate, R_rad = B·(np − n_i,eff²);
- spreads it over wavelength as s(λ) ∝ α(λ)·φ_bb(λ), the van Roosbroeck–Shockley shape with a constant refractive
  index ({ref}`van Roosbroeck and Shockley 1954 <ref-vanroosbroeck1954>`);
- gives each emitted photon an escape probability through each side, f(λ, r) = K(λ, r)/(4 n_r² α(λ)), with
  n_r = 3.6.

It returns the total emission and the parts escaping through the front, through the rear and reabsorbed.
{func}`~picaflor.luminescence.photon_recycling_factor` returns the reabsorbed fraction f_PR. A reabsorbed photon generates
a new electron-hole pair, so the net radiative loss is (1 − f_PR) of the emission. Setting
`Physics(b_scale=1 − f_PR)` is the usual effective-rate treatment of photon recycling.

## Validation

- **Reciprocity against the EQE.** At 0.3 V, the EL spectrum agrees with the Rau relation built from an EQE that
  counts the same photons to 2.5 × 10⁻⁴ (PERC 2D, a laterally uniform PERC and PERC 3D with point contacts). At 0.55 V
  the 2D and 3D cases deviate by about 1 %: the non-linearity described above.
- **Bookkeeping.** The escape probabilities stay below 1 at every node and wavelength, and the escape split is
  physical (for PERC: 14 % front, 0 % rear, 86 % reabsorbed). In the current implementation "reabsorbed" is the
  remainder, so the sum itself is an identity.
- **Images.** The area average of an image equals its total, and 3D images converge to 0.6 % pixel-wise from 20 to 40
  harmonics.

**A finding about PC3D's optics.** The comparison revealed that PC3D's optics drop up to 1.6 × 10⁻³ of the absorbed
photons from the node generation at 880–905 nm (a cut-off on small absorption increments, `SMALL_DELTA`), while its
Accurate EQE still counts them. picaflor reproduces PC3D here; the reciprocity test uses an EQE consistent with the node
generation.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L32 <limit-l32>`.

- Lateral photon spreading inside the wafer is neglected in the images. A photon is attributed to the lateral node
  where it was emitted.
- A constant refractive index; no free-carrier absorption.
- The optics are PC3D's: specular and Lambertian sheets with fixed reflectances. Detailed escape cones and
  angle-resolved emission are not modelled.

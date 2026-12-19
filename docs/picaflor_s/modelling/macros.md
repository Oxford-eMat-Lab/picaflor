# The macros

[VBA: Macros.MacroRecombination, MacroSheetRho, MacroSpectral, MacroFastSpectral; Functions.TwoDiodeFit]

PC3S's three output buttons turn a surface into the inputs of a cell simulator: J01, J02 and Gsh; the sheet
resistance; and the spectral transmission. picaflor-s runs them as {meth}`~picaflor_s.PC3S.macro_recombination`,
{meth}`~picaflor_s.PC3S.macro_sheet_rho` and {meth}`~picaflor_s.PC3S.macro_spectral`; each returns a dict that includes
`converged`.

## Recombination: J01, J02, Gsh

1. Mode: Floating or FlatBand if the device is set to one of them, otherwise Bipolar. Light off. The grid is reset.
2. Three independent dark solves at 0.3, 0.7 and 0.5 V, each from the flat-band initial guess:
   J(V) = q·R_tot (A/cm², projected area).
3. A weighted least-squares fit of the two-diode equation

$$J(V) = J_{01}\left(e^{V/V_t} - 1\right) + J_{02}\left(e^{V/2V_t} - 1\right) + G_\mathrm{sh}V,$$

with weights 1/J² (relative errors). With three points and three unknowns the fit passes through the points. If an
element is negative, the fit is repeated with fewer terms, in this order: if G_sh < 0, without G_sh; then, if the
current J01 < 0, without J01; then, if the current J02 < 0, without J02. Each refit starts from the full set minus one
term.

Output: `J01` (fA/cm²), `J02` (nA/cm²), `Gsh` (mS/cm²), the three (V, J) points `iv`, and the three solves.

J01 is the saturation current density of the surface region **including the wafer part of the box**
({doc}`recombination`). J02 collects recombination with ideality 2 (space-charge region, and anything that grows like
it between 0.3 and 0.7 V); Gsh the part linear in V. For a surface whose recombination departs from ideality at high
injection (Auger in a lightly doped wafer, a surface under weak inversion), three points can split the curve into
unphysical J02 or Gsh; {meth}`~picaflor_s.PC3S.dark_jv` gives J and J0(V) = J/(e^{V/V_t} − 1) at any voltages, solved
the same way (at 0.3, 0.5 and 0.7 V equal to the macro's bit for bit).

## Sheet Rho

1. Requires a surface of the type opposite to the wafer (a junction): otherwise PC3S refuses ("requires a dissimilar-type
   diffused layer") and picaflor-s raises `ValueError`.
2. A Lateral solve ({doc}`contacts`) at `voltage` mV (0.5 mV if `voltage` is 0), dark, on the grid of the last reset
   (no reset).
3. ρ_sh = 0.001·V/I (Ω/sq), I the current through the mid-plane; `None` if I ≤ 0.

The result is the sheet resistance of the diffused layer as it lies in the texture: the current follows the facets,
peaks and valleys, so it differs from the planar value of the same process. The p–n junction isolates the layer from
the wafer, whose minority carrier is not solved.

## Spectral

1. A dark Bipolar solve at 0.5 V on the grid of the last reset.
2. The collection efficiency at every node from the reciprocity theorem ({ref}`Donolato 1985 <ref-donolato1985>`,
   {ref}`Green 1997 <ref-green1997>`):

   $$\eta_c = \frac{e^{(\phi_p - \phi_n)/V_t} - 1}{\max\left(e^{(\phi_p - \phi_n)/V_t} - 1\right)},$$

   normalised to its largest value in the box.
3. For each wavelength of `spectral_lambdas` (default 300–1200 nm in 50 nm steps): the optics of a 1 mW/cm² probe
   gives the reflected fraction R, the coating absorption A and the generation G, and

   $$T(\lambda) = (1 - R - A)\,\frac{\langle G\,\eta_c\rangle}{\langle G\rangle}\times 100\ \%.$$

Output: per wavelength `reflected`, `absorbed`, `collected` (⟨Gη_c⟩/⟨G⟩) and `transmission` (%), plus the dark solve
and the η_c array. T(λ) is the fraction of incident photons that enter the silicon and whose carriers reach the wafer:
reflection, coating absorption and the loss of carriers generated in the diffused layer, in one number per wavelength.
Multiplied by the photon flux of a spectrum and summed, it gives the current the front delivers to the wafer
(tutorials).

## Order of use

PC3S's buttons do not reset the grid for Sheet Rho and Spectral; a contact-mode change between Recombination and them
does not matter, since each sets its own mode. Recombination resets with the device's resolution, so run the three in
the order Recombination, Sheet Rho, Spectral on one {class}`~picaflor_s.PC3S` object, or create a new one after changing the
device.

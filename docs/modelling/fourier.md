# Fourier-series solution

PC3D solves the linear bulk problems of {doc}`bulk` with Fourier series laterally and exact hyperbolic functions in
depth ({ref}`Basore 2020 <ref-basore2020>`, Sections III–VI). This page describes the method as coded.

## Lateral basis and nodes

With mirror symmetry on the four side faces, every field is a cosine series in x and y:

$$f(x, y) = \sum_{m=0}^{M_x}\sum_{n=0}^{M_y} \tilde f_{mn}\cos(k_m x)\cos(k_n y),
\qquad k_m = \frac{m\pi}{W},\quad k_n = \frac{n\pi}{L}.$$

The Fourier nodes are evenly spaced and include both side faces, $x_i$ = W·i/$M_x$ for i = 0 … $M_x$, so the harmonics m = 0 … M are as
many as the nodes (M + 1). Elsewhere in this manual, "M harmonics" (10, 20, 40) means this M. The transform from nodes to harmonics and back is a **type-I discrete cosine transform**:

$$f_i = \sum_m \tilde f_m \cos\!\left(\frac{\pi m i}{M}\right) \quad(\text{matrix } F_{im} = \cos(\pi m i/M)),
\qquad \tilde f = F^{-1} f .$$

PC3D builds F and inverts it numerically ({func}`picaflor.fourier.f2r`, {func}`~picaflor.fourier.r2f`). In 2D, $M_y$ = 1 and
there are two identical lines of nodes in y, at y = 0 and y = L (coordinates and terms: {doc}`geometry`). The same machinery runs along z for the particular solution, with
$k_p$ = pπ/H.

PC3D uses π = 3.141592654 (its truncated constant), and picaflor keeps it for parity.

## Solution of the Γ equation

For ∇²Γ − L⁻²Γ = $Q_\Gamma$ with the surface values Γ(x, y, 0) = $\Gamma_\mathrm{front}$ and Γ(x, y, H) = $\Gamma_\mathrm{rear}$:

1. Transform $Q_\Gamma$ on the volume nodes into harmonics Q̃_mnp (3D transform).
2. The particular solution has coefficients

   $$\tilde C_{mnp} = \frac{\tilde Q_{mnp}}{k_m^2 + k_n^2 + k_p^2 + L^{-2}} .$$

3. The homogeneous solution of each lateral mode decays from both surfaces with
   $k_{mn} = \sqrt{k_m^2 + k_n^2 + L^{-2}}$. Its amplitudes are set so that the total matches the surface values:

   $$\tilde A_{mn} = \tilde\Gamma^\mathrm{front}_{mn} + \sum_p \tilde C_{mnp},\qquad
   \tilde B_{mn} = \tilde\Gamma^\mathrm{rear}_{mn} + \sum_p \tilde C_{mnp}\cos(p\pi).$$

4. The solution is

   $$\Gamma(x,y,z) = \sum_{mn}\cos(k_mx)\cos(k_ny)\left[\tilde A_{mn}\frac{\sinh k_{mn}(H-z)}{\sinh k_{mn}H}
   + \tilde B_{mn}\frac{\sinh k_{mn}z}{\sinh k_{mn}H}\right]
   - \sum_{mnp}\tilde C_{mnp}\cos(k_mx)\cos(k_ny)\cos(k_pz).$$

The sinh and cosh functions clamp their argument at ±100 to avoid overflow.

## Solution of the Ψ equation

∇²Ψ = $Q_\Psi$ is solved the same way with $k_{mn} = \sqrt{k_m^2 + k_n^2}$ (no L⁻²) and $\tilde C_{mnp} = \tilde Q_{mnp}/(k_m^2 + k_n^2 + k_p^2)$. The
uniform harmonic $\tilde Q_{000}$ cannot be divided by zero; it is carried by a parabola instead:

$$\Psi \mathrel{+}= -\tfrac12\,C_{\Psi o}\,z(H-z),\qquad C_{\Psi o} = \tilde Q_{\Psi,000},$$

whose Laplacian is $C_{\Psi o}$. For $k_{mn}$ = 0 the sinh ratios become (H − z)/H and z/H.

## Gradients and the low-pass filter

The currents need ∇Γ and ∇Ψ. Lateral derivatives turn cos into −k·sin; the depth derivative of the sinh terms gives
±k·cosh terms, and of cos($k_p$ z) gives −$k_p$·sin($k_p$ z). A truncated cosine series rings near steep features (the Gibbs
phenomenon), and differentiation amplifies this. PC3D therefore multiplies every **sinusoidal** derivative term by a
low-pass (Lanczos-type) factor

$$\operatorname{sinc}(m) = \frac{\sin(\pi m/M)}{\pi m/M},\qquad \operatorname{sinc}(0) = 1,$$

which removes the highest harmonic from the derivatives ({func}`picaflor.fourier.sin_terms`). The cosh terms are not
filtered, so the surface-normal fluxes, which use only the A and B terms because sin($k_p$ z) vanishes at both faces,
are exact for the given surface values.

## Positivity guard

If a reconstructed bulk Γ is not positive, the node keeps half its previous value, so that it tends to 0 over the
iterations; the Newton stage takes that limit, Γ = 0 (the clip). It happens where the true Γ is a small part of the terms
of the series, so that the truncation error of the series is larger than Γ itself: next to a strong point or plane bulk
defect, which pulls Γ close to zero at its node ({ref}`L9 <limit-l9>`), and deep in the wafer behind a short diffusion
length, where Γ has fallen to exp(−z/L) of its surface value ({ref}`L36 <limit-l36>`). There the discrete equations are
not smooth, and the Newton stage may not converge.

## Reference diffusion length and resolution with a lifetime table

The splitting constant L⁻² of the Γ equation ({doc}`bulk`) enters the depth functions through $k_{mn}$ and the particular
solution through its denominator. With a bulk lifetime table it comes from the table ({func}`picaflor.srh.table_reference_lifetime`,
`Numerics.table_reference`), so the exact depth functions decay with the table's diffusion length. The Auto resolution
also takes that length into account ({ref}`resolution-rule`): a cosine series in depth cannot follow a decay much shorter
than its node spacing, and with a depth step longer than half the diffusion length the bulk recombination current comes
out too large ({ref}`L28 <limit-l28>`).

## Speed

Only the four surface arrays (Γ and Ψ at the front and rear) are unknowns of the outer iteration; the bulk follows
from them and Q by transforms. The cost is dominated by surface computations and a few 3D transforms per iteration,
and it grows less than linearly with the number of volume nodes in Basore's tests, compared with the quadratic growth of
a finite-difference solver with a banded matrix ({ref}`Basore 2020 <ref-basore2020>`, Fig. 7).

# Bulk equations

This page derives the equations PC3D solves in the wafer bulk, following {ref}`Basore (2020) <ref-basore2020>`
(Sections II–III).

## Variables

The bulk is uniformly doped with net doping N (N ≥ 0 p-type). In equilibrium (Boltzmann statistics, full ionisation),

$$\psi_\mathrm{eq} = -\operatorname{sgn}(N)\,V_t \ln\!\left[\frac{|N|}{2n_i} + \sqrt{\left(\frac{N}{2n_i}\right)^2 + 1}\right],
\qquad n_0 = n_i e^{\psi_\mathrm{eq}/V_t},\qquad p_0 = n_i e^{-\psi_\mathrm{eq}/V_t}.$$

Under quasi-neutrality the excess densities of electrons and holes are equal:

$$n = n_0 + \Gamma,\qquad p = p_0 + \Gamma .$$

The second variable is the **excess electrostatic potential** Ψ, the deviation of the potential from its uniform
equilibrium value. The quasi-Fermi potentials follow from (Γ, Ψ):

$$\phi_p = \Psi + V_t\ln\frac{p_0+\Gamma}{p_0},\qquad \phi_n = \Psi - V_t\ln\frac{n_0+\Gamma}{n_0},$$

and the local splitting is

$$V_\mathrm{loc} = \phi_p - \phi_n = V_t \ln\frac{(p_0+\Gamma)(n_0+\Gamma)}{n_i^2}.$$

The inverse maps, used to initialise a solve at a given splitting, are

$$\Gamma = -\frac{p_0+n_0}{2} + \sqrt{\left(\frac{p_0+n_0}{2}\right)^2 + n_i^2\left(e^{(\phi_p-\phi_n)/V_t}-1\right)}$$

(zero if φp ≤ φn) and, for a p-type wafer,
$\Psi = \phi_p - V_t\ln\left[a + \sqrt{a^2 + e^{(\phi_p-\phi_n)/V_t}}\right] - \psi_\mathrm{eq}$ with $a = (p_0 - n_0)/(2n_i)$ (mirror form for n-type).
These are {func}`picaflor.state.function_gamma`, {func}`~picaflor.state.function_psi`, {func}`~picaflor.state.phi_p` and
{func}`~picaflor.state.phi_n`.

## Currents and continuity

With uniform diffusivities Dn and Dp (Einstein relation μ = D/Vt), the hole and electron current densities are

$$\vec J_p = -qD_p\nabla\Gamma - qD_p\,(p_0+\Gamma)\,\frac{\nabla\Psi}{V_t},
\qquad
\vec J_n = qD_n\nabla\Gamma - qD_n\,(n_0+\Gamma)\,\frac{\nabla\Psi}{V_t},$$

and continuity in steady state is

$$\nabla\cdot\vec J_p = -q(R-G),\qquad \nabla\cdot\vec J_n = q(R-G),$$

so the total current $\vec J_p + \vec J_n$ is divergence-free. Equivalently, $\vec J_p = -(qD_p p/V_t)\nabla\phi_p$ and
$\vec J_n = -(qD_n n/V_t)\nabla\phi_n$.

## The Ψ and Γ equations

Expanding the divergences with constant D and subtracting the two continuity equations eliminates ∇²Γ:

$$\nabla^2\Psi = Q_\Psi,\qquad
Q_\Psi = \frac{(R-G)\,V_t\,\dfrac{D_n-D_p}{D_nD_p} - 2\,\nabla\Gamma\cdot\nabla\Psi}{p_0+n_0+2\Gamma}.$$

Adding them eliminates the drift term in Γ:

$$\nabla^2\Gamma = \frac{R-G}{D_\mathrm{amb}} - \frac{p_0-n_0}{2V_t}\,\nabla^2\Psi,
\qquad D_\mathrm{amb} = \frac{2D_pD_n}{D_p+D_n}.$$

No approximation beyond quasi-neutrality and constant diffusivities has been made. $D_\mathrm{amb}$ is the high-injection
ambipolar diffusivity, but it appears here as an exact constant; the injection dependence of minority-carrier
transport enters through $Q_\Psi$ and R(Γ).

To make the Γ equation better conditioned, PC3D adds −Γ·L⁻² to both sides:

$$\nabla^2\Gamma - L^{-2}\,\Gamma = Q_\Gamma,\qquad
Q_\Gamma = \frac{R-G}{D_\mathrm{amb}} - \frac{p_0-n_0}{2V_t}\,Q_\Psi - L^{-2}\,\Gamma .$$

L⁻² is a numerical splitting constant, not a physical input: L⁻² = 1/(Dn·τn) for a p-type wafer and 1/(Dp·τp) for an
n-type wafer, clamped to at least 1 cm⁻². Because the same term is added on both sides, the solution of the continuous
equations does not depend on it; it only makes the left-hand operator resemble the physical minority-carrier diffusion
equation, so that $Q_\Gamma$ is small and the iteration converges quickly.

With a bulk lifetime table (`Physics.bulk_tau_table`) and the default numerics (`Numerics.table_reference`), τ in L⁻² is
the lifetime of the table that sets the reference ({func}`picaflor.srh.table_reference_lifetime`: the table's shortest
lifetime for a total table, its combination with the device lifetime for an extrinsic one), for every solve of the
simulation; PC3D takes the device lifetime, which knows nothing of the table, and with a table far shorter than it the
passes of its iteration diverged. The discrete equations depend on L⁻² only through the truncated Fourier series of the
source term −L⁻²Γ: changing the reference changed converged results by 110 to 2800 times less than going from 20 to 40
harmonics (at most 1.7 × 10⁻⁵ of Jsc at a point of an I–V).

## Solving a non-linear problem with linear operators

The left-hand sides, ∇²Ψ and ∇²Γ − L⁻²Γ, are linear with constant coefficients. All non-linearity is in the source
terms $Q_\Psi$ and $Q_\Gamma$, which depend on Γ, ∇Γ, ∇Ψ, R and G. PC3D evaluates the Q terms on every volume node from the
previous iterate, holds them fixed while solving the linear problems (with the surface values as boundary conditions),
and repeats: a Picard iteration on Q ({doc}`solver`). The linear problems with mirror-symmetric side faces are solved
exactly with Fourier series ({doc}`fourier`).

Only Γ and the gradients of Ψ are needed during the solve. Ψ in the bulk is not reconstructed; the results hold Γ in the
volume and Γ and Ψ on the surfaces.

## Recombination and generation

R is the bulk recombination rate (SRH plus Auger, plus bulk defects if enabled; {doc}`materials`, {doc}`defects`),
evaluated only where Γ > 0. G is the photogeneration rate from the optical model ({doc}`optics`), computed once before
the electrical solve and fixed during it.

## Omissions from the bulk model

- No Poisson equation: space-charge regions inside the bulk are not modelled (they are part of the boundaries).
- Uniform doping and uniform, injection-independent diffusivities.
- Boltzmann statistics; no band-gap narrowing in the bulk (ni is an input).
- No radiative recombination term (it can be lumped into τ or $C_a$).
- Steady state only.

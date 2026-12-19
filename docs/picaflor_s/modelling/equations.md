# Equations and discretisation

[VBA: Solver.Update, RefineLocal; Calculations.CalculateRecombination]

## The equations

Unknowns: ψ, φ_p, φ_n at every active node. With σ_p = q p D_p/V_t and σ_n = q n D_n/V_t, the hole and electron
currents are J_p = −σ_p∇φ_p and J_n = −σ_n∇φ_n (drift and diffusion together, band-gap narrowing included through p
and n). PC3S solves

$$\nabla^2\psi = -\frac{q}{\varepsilon}\,(p - n + N_D - N_A),$$

$$\nabla\cdot(\sigma_p\nabla\phi_p) = q(R - G),\qquad \nabla\cdot(\sigma_n\nabla\phi_n) = -q(R - G),$$

with ε = ε_r ε₀. At the surface the boundary conditions are the sheet charge Q_f (Poisson) and the surface
recombination R_s (continuity); the mirror faces carry no flux; the contacts are in {doc}`contacts`.

## Finite differences

Each node i has six neighbours (fewer in 2D and 1D, where k_x² or k_y² is zero), with k_x² = 1/Δx² and so on. A
neighbour outside the box is replaced by its mirror image; a neighbour in the void above the texture is replaced by
the node itself, so its term drops out ({doc}`geometry`). Surface nodes carry their volume fraction f_v.

### Poisson

The update of ψ at node i is one Newton step of the local equation,

$$\Delta\psi_i = \frac{\dfrac{\sum_\mathrm{nb}k^2\psi_\mathrm{nb} + (q/\varepsilon)\,\tilde\rho_i}{2\sum k^2} - \psi_i}
{1 + \dfrac{(q/\varepsilon)(p_i + n_i)\,f_v}{2V_t\sum k^2}},\qquad
\tilde\rho_i = (p - n + N_D - N_A)_i\,f_v + \frac{Q_f}{L}\Big|_\text{surface nodes},$$

with Σk² = k_x² + k_y² + k_z² and L = Δz·cos θ. The denominator is the derivative of the space charge with respect to
ψ at fixed quasi-Fermi potentials. At surface nodes with |Q_f| > V_tε/(qL) the majority density is Debye-adjusted
({doc}`recombination`).

### Continuity

The conductance between node i and a neighbour is the geometric mean √(σ_iσ_nb). The update makes the net outflow
of each node equal its net recombination:

$$\sum_\mathrm{nb}k^2\sqrt{\sigma_{p,i}\sigma_{p,\mathrm{nb}}}\;(\phi_{p,i} - \phi_{p,\mathrm{nb}}) =
q\left[(G - R)_i\,f_v - \frac{R_s}{L}\Big|_\text{surface}\right],$$

and the same for electrons with the right-hand side negated. Solved for φ_i with the neighbours fixed,

$$\phi_{p,i}^\mathrm{new} = \frac{\sum k^2 s_\mathrm{nb}\phi_\mathrm{nb} + q\,[\,\cdot\,]/s_i}{\sum k^2 s_\mathrm{nb}},
\qquad s = \sqrt{\sigma},$$

which is the form the code uses (it stores s = √σ, computed from the current ψ and φ before each φ sweep). The
geometric mean keeps the scheme well behaved across the many decades of density between a diffused layer and the
wafer; where σ changes fast between nodes the discretisation error grows (see the resolution studies in the
tutorials).

R_s/L puts the surface rate per facet area into the surface cell; R is evaluated with the Debye-adjusted densities at
surface nodes, R_s with the unadjusted ones.

## Currents

The node current density (plots, {doc}`fields`) uses the same conductance:

$$J_{p,x}(i) = \frac{s_{i-1}s_i(\phi_{i-1} - \phi_i) + s_{i+1}s_i(\phi_i - \phi_{i+1})}{2\Delta x},$$

doubled where one side is a boundary (one-sided difference), and similarly in y and z. Lateral mode integrates
J_x over the mid-plane of the box ({doc}`contacts`).

## Omissions from the equations

- Field-dependent mobility. Carrier–carrier scattering is in PC3S's mobility only through the doping; `mobility="Klaassen"`
  adds it ({doc}`materials`). Fermi–Dirac statistics, incomplete ionisation and Schenk
  band-gap narrowing are not in PC3S; picaflor-s offers them as opt-in options ({doc}`statistics`).
- Tunnelling, thermionic emission, heterointerfaces: the coatings are optical only, and a passivating contact or an
  amorphous layer can enter only as Q_f and S ({doc}`../user_guide/surfaces`).
- Time dependence, temperature gradients, photon recycling.

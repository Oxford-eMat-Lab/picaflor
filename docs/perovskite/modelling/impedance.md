# Small-signal impedance

{func}`~picaflor.pvk.protocols.impedance` linearises the stack about a steady state with the ions at rest (a state of
{meth}`~picaflor.pvk.stack.PVKStack.rest`, in the light or the dark of that state).

## Linear system

With x the unknowns of the coupled system ({doc}`newton`) the semi-discrete equations are M ẋ = −F(x, V), with M the
mass on the diagonal: the control volume times a on the vacancy rows (with a second ionic species the control volume
times c on its rows too, and its charge flux in the ions' current) and, with the carriers' storage, dS/dx on the
carriers' rows ({doc}`time`); 0 elsewhere. For a small sinusoidal voltage δV e^{iωt},

$$(J_{ss} + i\omega M)\,\delta x = -\frac{\partial F}{\partial V}\,\delta V,$$

with J_ss the steady Jacobian, taken from the Jacobian of an implicit Euler step of length 1 (J_ss + M), and ∂F/∂V a
central difference of the residual at fixed unknowns (the Dirichlet value of ψ at the HTL's metal moves with V). The rows
are divided by their largest entry before the banded complex solve; without the scaling the admittance at 10⁻⁶ Hz was
wrong by a factor of 7.

## Conservation of the ions

The rows of one ionic species sum to zero in J_ss: the fluxes between its nodes cancel in pairs and the perovskite's
faces block. J_ss alone is therefore singular, and only iωM makes the system regular, so that at very low frequency
round-off would be amplified as 1/ω. The sum of a species' rows of the full system is

$$i\omega \sum_j \mathrm{vol}_j\, a_j\, \delta u_j = 0, \qquad u = \ln a,$$

(the right-hand side has no entry on the ions' rows): the number of ions does not change. One row of each species (its
last node, k) is replaced by this statement, Σ_j m_j δu_j = 0 with m_j = vol_j a_j / (vol_k a_k), and its right-hand
side by 0. For ω > 0 the solution is the same; at ω = 0 the system is the linearised problem of the states at rest, so
the admittance is defined down to f = 0, where it is the slope of the stabilised curve.

The new row is full over the species' nodes. With B the band matrix whose row k is the unit row and w = m − e_k the
system is (B + e_k wᵀ) δx = b, solved with the band factorisation of B for the right-hand sides b and e_k (one e_k per
species) and the Sherman–Morrison–Woodbury formula,

$$\delta x = y - Z\,(I + W^{T} Z)^{-1} W^{T} y, \qquad y = B^{-1} b,\; Z = B^{-1} E,$$

with E and W the columns e_k and w of the species (a 1 × 1 or 2 × 2 system).

## Current

$$\delta J = \delta J_{carriers} + \delta J_{ion} + i\omega\,\frac{\varepsilon}{b}\,\delta e,\qquad e = \psi(0) - \psi(b),$$

the first two as central differences of the balance current and of the mean vacancy flux along Re δx and Im δx (with
the storage, the carriers' part is the perovskite's average of q(F_p − F_n), differentiated with a step of 10⁻⁴ of the
largest component; 10⁻⁶ without). The admittance is Y = −δJ/δV (the module's J is positive when the cell delivers
power) and Z = 1/Y. `Impedance.parts` keeps the three parts.

## Limits

At low frequency Y → −dJ/dV of the states at rest; at high frequency Re Y → −dJ/dV of the frozen states and
Im Y/ω → −(ε/b) de/dV of the frozen states. Without the carriers' storage the high-frequency capacitance misses the
chemical capacitance of the carriers ({ref}`LP15 <limit-lp15>`); impedance about a state of a scan and large signals are
outside the method ({ref}`LP16 <limit-lp16>`). The measured agreement with these limits and with a sinusoid marched in
time is on {doc}`../validation`.

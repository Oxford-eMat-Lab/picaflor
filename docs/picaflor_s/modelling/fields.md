# Node fields and the Gamma correction

[VBA: Calculations.CalculateGamma, CalculateTransforms; Functions.CurrentDensity, Qgamma, ElectricField, TopCurrent,
BottomCurrent]

PC3S computes these quantities for its plots. They change no solver output. {mod}`picaflor_s.fields` provides them as
functions of a solved {class}`~picaflor_s.PC3S` object; indices are 0-based, `carrier` is `HOLES` (1) or `ELECTRONS` (2),
`axis` 1, 2, 3 (x, y, z) or 4 (magnitude).

| function | returns | unit |
|---|---|---|
| `current_density(s, gamma, carrier, axis, i, j, k, grad_gamma=None)` | the node current density, optionally Gamma-corrected | A/cm² |
| `electric_field(s, axis, i, j, k)` | −∇ψ by central differences | V/cm |
| `qgamma(s, carrier, i, j, k)` | the residual of the discrete continuity equation at a node | A/cm³ |
| `top_current(s, carrier)`, `bottom_current(s, carrier)` | the mean z current density through the top (k = 0) and bottom planes | A/cm² |
| `calculate_gamma(s, carrier, result)` | Γ and ∇Γ on the grid | A/cm, A/cm² |

## Current density and electric field

Central differences of {doc}`equations`, one-sided (and doubled) at the box faces; neighbours in the void are replaced
by the node itself. In the void both are zero. The Gamma-corrected current is defined for the modes that extract
current through the bottom plane (Bipolar, Floating, FlatBand, Open).

## Reason for the correction

The relaxation stops at a finite convergence goal, so the discrete continuity equation of {doc}`equations` holds only
approximately at each node. The residual (`qgamma`),

$$Q_\gamma = \nabla\cdot\mathbf J \mp q\left[(G - R)f_v - R_s/L\right]\qquad(-\ \text{holes},\ +\ \text{electrons}),$$

with ∇·**J** the solver's own discrete divergence (geometric-mean conductances, k² weights, mirror and void
neighbours), is the error between the local G − R and the divergence of the approximate current. It is set to zero on
the top and bottom planes, in the void and at the carrier's contact nodes, which the boundary terms below handle. PC3S
subtracts a gradient field ∇Γ that removes it, so that current-flow plots conserve charge.

## The Gamma correction

Γ solves ∇²Γ = Q_γ in the box with zero normal derivative on all faces, by a cosine series on the node grid
(the transforms of `CalculateTransforms`): with Q̂_mnp the cosine coefficients of Q_γ and
k²_mnp = (mπ/W)² + (nπ/L)² + (pπ/H)²,

$$\hat\Gamma_{mnp} = -\hat Q_{mnp}/k^2_{mnp}\quad(k^2 > 0),\qquad \hat\Gamma_{000} = 0.$$

A polynomial in z is then added,

$$\Gamma \mathrel{+}= g_1\zeta + \tfrac12 g_2\zeta^2,\qquad \zeta = z/H,$$

with g₁, g₂ chosen from the top and bottom currents, the surface recombination at the corner node and the total
G − R so that the corrected flux through the top and bottom planes matches the requirement of the contact mode (for
example, all of q(G − R_tot) leaves through the bottom in Floating mode). The corrected current is
**J** − ∇Γ. In Lateral mode Γ = 0.

`calculate_gamma` needs the {class}`~picaflor_s.device.SolveResult` of the state (its totals enter g₁ and g₂). The cosine
transforms are dense matrix products: fine for 2D, slow for 3D at high resolution.

## Accuracy

Γ amplifies round-off: Q_γ is the small residual of a nearly converged solution, and in some cases a perturbation of
the solved state at the 10⁻¹⁵ level changes Γ far more than 10⁻¹⁵ relative. The comparison with PC3S in Excel measured this round-off floor
for every case and compares picaflor-s with PC3S within 10⁻⁶ or the floor, whichever is larger ({doc}`../validation`).

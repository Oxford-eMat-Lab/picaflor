# Transport layers

A transport layer ({class}`~picaflor.pvk.stack.StackLayer`) has both bands. Its majority carriers (electrons in the ETL,
holes in the HTL; the sign of `doping` says which) are in the solve; its minority carriers enter as a skin at the
interface with the perovskite.

## Majority carriers solved

With `majority_mobility` given on both layers (the default `majority=None` then solves them, as does
`majority="solved"`), the majority density c of each layer is an unknown on every node of the layer, as ln c, with

- steady continuity without generation or recombination, F_{j+1/2} − F_{j−1/2} = 0, with the Scharfetter–Gummel flux of
  the layer's mobility (D = μ V_T);
- at the metal, the quasi-Fermi level of the contact (φ_n = 0 at the ETL metal, φ_p = V at the HTL metal): the neutral
  density at an ohmic contact, N e^{−B/V_T} behind a barrier B;
- at the interface node, shared with the perovskite, the quasi-Fermi level continuous ({doc}`equations`); the node's
  balance takes the layer's flux, the perovskite's flux, the generation and recombination of the perovskite's half, and
  the interface recombination with the skin's loss, one majority carrier per event;
- in Poisson's equation the layer's charge with c in place of the density at the contact's level. The minority density
  of the layer stays at the other contact's level; it is negligible in the charge.

The terminal voltage is then V itself. The terminal current is taken from the balance of the perovskite; it equals q
times the majority flux into either metal to the round-off of the exchange fluxes
({meth}`~picaflor.pvk.stack.PVKStack.majority_currents`, {meth}`~picaflor.pvk.stack.PVKStack.exchange_fluxes`).

## Majority carriers flat

With `majority="flat"`, or by default when a `majority_mobility` is missing, each layer's majority carriers sit at their
contact's quasi-Fermi level everywhere in the layer: φ_n = 0 in the ETL and φ_p = V in the HTL. The layers then carry
current with no drop of their quasi-Fermi level and no resistive loss. This is exact for a layer that conducts well and
wrong for an undoped or poorly conducting one ({ref}`LP9 <limit-lp9>`). The indicator

$$\frac{J_{gen}R_0}{kT/q},\qquad R_0 = \frac{d}{q\mu|C|},\qquad J_{gen} = q\int_0^b G\,dz,$$

the voltage that the generated current would drop across the neutral layer over the thermal voltage
({meth}`~picaflor.pvk.stack.PVKStack.flat_indicator`; infinite for an undoped layer), decides the warning: above 10⁻³
(`FLAT_LIMIT`) `PVKFlatLayersWarning` is given. The limit was set on twelve parameter cases.

A first-order resistance of a flat layer is available as
{meth}`~picaflor.pvk.stack.PVKStack.layer_resistance`, R = ∫dx/(qμc) with the majority density of the state, and
{meth}`~picaflor.pvk.stack.PVKStack.terminal_voltage` = V − J(R_E + R_H); it holds while JR ≪ kT/q and not where a layer is
depleted ({ref}`LP10 <limit-lp10>`). With the majority carriers solved, the drop of the majority quasi-Fermi level across
a layer equals JR within 10⁻⁴ on the triple-cation stack.

## Minority carriers as skins

The minority carriers that leave the perovskite into a transport layer (holes into the ETL, electrons into the HTL)
diffuse there and recombine, in the layer and at its metal. In the potential ψ of the state their density m obeys

$$\frac{dF}{dx} = -k(x)\,(m - m_{eq}),\qquad F = -D\left(m' \mp m\frac{\psi'}{V_T}\right)\quad
(-\ \text{electrons},\ +\ \text{holes}),$$

with D = `minority_mobility` × V_T, m_eq the density at the layer's own majority quasi-Fermi level, k = β c (radiative
with the majority density c of the state, `radiative`) or 1/τ (`lifetime`), and m = m_eq at the metal (a perfect sink).
The equation is linear in the excess, which at the interface is m_eq(Y − 1) with Y = e^{ΔE_F/kT} the splitting between
the perovskite's minority quasi-Fermi level and the layer's level there. It is solved once for Y − 1 = 1 by
Scharfetter–Gummel fluxes on the layer's nodes (one tridiagonal system); the flux into the layer plus the recombination
of the first half cell is J₀/q. Because the majority density on the perovskite side of the interface is tied to the
layer's level, Y = np/n_i² with the perovskite's densities at the interface, and the loss

$$J_{skin} = J_0\left(\frac{np}{n_i^2} - 1\right)$$

is added to the interface recombination of that face: in the carrier column, in the coupled system and through the
balance in the terminal current. J₀ depends on the state through ψ and c and is recomputed at every iteration. With
Fermi–Dirac statistics the majority density is by F₁/₂, the minority's equilibrium density is smaller by γ = e^{−μ} of a
degenerate majority, and the loss is J₀(np/(n_i²γ_nγ_p) − 1).

A layer with `j0` given keeps that value (no recomputation); a layer with neither `j0` nor `minority_mobility` has no
skin. The closed form for a neutral layer of thickness d and doping N with a flat potential,

$$J_0 = q\,\frac{n_{i,layer}^2}{N}\,\frac{D}{L}\coth\frac{d}{L},\qquad L = \sqrt{D\tau},\quad \tau = \frac{1}{\beta N}\ \text{or the lifetime}$$

(D/d for L → ∞), is {meth}`~picaflor.pvk.stack.PVKStackDevice.skin_j0`. On the TiO2 set at 1.15 V the state's J₀ is 0.80
(ETL) and 0.83 (HTL) of the closed form. {meth}`~picaflor.pvk.stack.PVKStack.skin_losses` returns the two losses of a state.

## What is left out

The minority carriers of a transport layer carry no current in the coupled system and their charge is taken at the other
contact's level; the layers have no generation ({ref}`LP8 <limit-lp8>`, {ref}`LP12 <limit-lp12>`). Against
ChargeTransport.jl, which solves both carriers in every layer, the module is within 0.01 mV of the open-circuit voltage
at rest on eleven of twelve parameter cases ({doc}`../validation`).

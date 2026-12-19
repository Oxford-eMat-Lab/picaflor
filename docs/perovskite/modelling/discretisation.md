# Discretisation

## Grid

One grid runs from the ETL's metal to the HTL's metal, with a node on each interface of the perovskite. In the perovskite
it has `nodes` intervals (default 300), graded towards both faces by a hyperbolic tangent so that a fifth of the nodes
lie within one Debye length L_D of each face (the rule of {ref}`IonMonger <ref-pvk-ionmonger>`). Each transport layer
has `layer_nodes` intervals (default 120) graded the same way with the layer's own Debye length for its doping
(√(ε V_T/(q|C|)), with |C| at least 10¹⁰ cm⁻³), at most the layer's thickness. The grid's convergence is on
{ref}`LP17 <limit-lp17>`.

## Control volumes

Node-centred finite volumes: the control volume of a node is the half cell on each side. At an interface node each half
takes its own layer's properties: its permittivity in the cell, its charge, generation and recombination in its half
(the perovskite half of the node carries the perovskite's generation and recombination; the layer half carries the
layer's majority carriers). Poisson's equation in a node's volume reads

$$c_{j-1/2}(\psi_{j-1} - \psi_j) + c_{j+1/2}(\psi_{j+1} - \psi_j) + q\sum_{k} w_{k,j}\,\rho_{k,j} = 0,\qquad
c_{j+1/2} = \frac{\varepsilon_{j+1/2}}{h_{j+1/2}},$$

with w_k,j the half-cell widths of the node in layer k and ρ_k,j/q = p − n + C + a − N₀ evaluated with that layer's
band edges and densities of states; with a second ionic species the perovskite's half adds z (c − N₂). A sheet of fixed
charge at an interface (`fixed_charge_etl`, `fixed_charge_htl`) adds the constant q Q_f to the row of the node the two
layers share: no Jacobian term, and the jump of the displacement across the node is q Q_f plus the node's volume charge.
The two metal nodes carry the Dirichlet values of the contacts ({doc}`equations`).

## Scharfetter–Gummel fluxes

Between nodes j and j + 1 of a cell of length h, with Δ = (ψ_{j+1} − ψ_j)/V_T and B(x) = x/(eˣ − 1):

$$F_n = -\frac{D_n}{h}\bigl[B(\Delta_n)\,n_{j+1} - B(-\Delta_n)\,n_j\bigr],\qquad
F_p = -\frac{D_p}{h}\bigl[B(-\Delta_p)\,p_{j+1} - B(\Delta_p)\,p_j\bigr],$$

$$F_a = -\frac{D_I}{h}\bigl[B(-\Delta_a)\,a_{j+1} - B(\Delta_a)\,a_j\bigr].$$

With Boltzmann statistics Δ_n = Δ_p = Δ_a = Δ. The same fluxes, with the layer's mobility, carry a transport layer's
majority carriers. A second ionic species of charge number z takes the vacancies' form with its own potential step,

$$F_c = -\frac{D_2}{h}\bigl[B(-\Delta_c)\,c_{j+1} - B(\Delta_c)\,c_j\bigr],\qquad
\Delta_c = z\,\Delta + \mu_{c,j+1} - \mu_{c,j},$$

with μ_c = −ln(1 − c/N_c) under a ceiling and 0 without one ({doc}`equations`).

## Excess chemical potential

Where a density is not of Boltzmann form, the flux keeps the Scharfetter–Gummel form with the potential replaced by an
effective one that includes the excess chemical potential μ ({ref}`Farrell et al. 2017 <ref-pvk-farrell2017>`):

- vacancies with a ceiling N_a: μ_a = −ln(1 − a/N_a), Δ_a = Δ + μ_a,j+1 − μ_a,j. Zero flux then gives
  a/(1 − a/N_a) ∝ e^{−ψ/V_T}, the distribution at rest of {doc}`equations`;
- electrons and holes with Fermi–Dirac statistics: μ = η − l with l = ln(n/N) and η the argument of F₁/₂,
  Δ_n = Δ − (μ_n,j+1 − μ_n,j) and Δ_p = Δ + (μ_p,j+1 − μ_p,j) ({doc}`statistics`).

The scheme is exact for the zero-current state and keeps the densities positive.

## Unknowns

The unknowns are ψ on every node, ln a, ln n and ln p on the perovskite's nodes and, with the transport layers' majority
carriers solved, ln c on the layers' free nodes (the interface nodes take c from the perovskite's n and p, {doc}`equations`).
A second ionic species adds the logarithm of its density as a fifth unknown on each perovskite node.
Logarithmic unknowns keep the densities positive through the iteration and make the steps of the Newton iteration
comparable across the many orders of magnitude of the densities ({doc}`newton`).

## Integrals

The terminal current's integrals of G and R are sums over the control volumes of the perovskite's nodes; the mean ionic
current is (q/b) Σ h (F_a + z F_c) over the perovskite's cells (F_a alone with one species); the mean vacancy density,
which fixes the level at rest, is the trapezoidal rule of a over the perovskite's nodes, and the second species' mean
density, which fixes its own level, the same sum of c.

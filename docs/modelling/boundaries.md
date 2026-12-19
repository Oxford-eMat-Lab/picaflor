# Conductive boundaries

The front and rear surfaces are thin sheets that exchange carriers with the bulk, recombine them, conduct them
laterally and pass them to the metal. PC3D writes this as a flux balance for holes and for electrons at every surface
node ({ref}`Basore 2020 <ref-basore2020>`, Section VII; {ref}`Brendel 2012 <ref-brendel2012>`).

## Mapping the surface tables onto nodes

Each surface node stands for its **node cell**, Δx × Δy centred on it (half a node cell at a side face; coordinates and
terms: {doc}`geometry`). Its parameters are the **area averages** of the region values over the node cell, sampled on a
10 × 10 sub-grid; samples falling outside the unit cell are reflected back in (mirror symmetry; {ref}`fig-unitcell-nodes`). Inputs are converted to solver units on the way: J01 × 10⁻¹⁵ A/cm²,
J02 × 10⁻⁹ A/cm², Gsh × 10⁻³ S/cm², optical percentages × 0.01. The sheet resistance is averaged as a signed
conductance σ = 1/ρsh, and the contact resistivity as a conductance $G_c$ = 1000/ρc (ρc in mΩ·cm²)
({func}`picaflor.device.map_surface`).

```{figure} ../_static/figures/unitcell_nodes.svg
:name: fig-unitcell-nodes
:alt: The first six surface nodes of the PERC 2D front over x from minus 0.075 to 0.275 millimetre. Node 0 at x equal to 0 has a half node cell; its ten samples that fall below x equal to 0 are reflected into the unit cell. The front finger covers 0 to 0.03 mm, so node 0 has the contact fraction 1 and node 1, at 0.05 mm, the fraction 0.1; the other nodes have none.
:width: 100%

Surface nodes of PC3D's PERC 2D front at its Auto resolution (computed from `map_surface`): 20 harmonics give 21 Fourier
nodes 0.05 mm apart. Each node stands for its node cell (dashed; half a node cell at x = 0) and averages 10 samples in each
direction; the samples of node 0 that fall below x = 0 are reflected back into the unit cell. The finger covers 0.03 mm
from x = 0, so node 0 is wholly contact and node 1 has the contact fraction 0.1.
```

## The nodal flux balance

At each surface node, for holes (p) and electrons (n), in particles per unit area and time:

$$E_p = F_p - R_s + \mathrm{Lat}_p + \frac{G_{c,p}}{q}\,(V_p - \phi_p) = 0,$$

$$E_n = F_n - R_s + \mathrm{Lat}_n - \frac{G_{c,n}}{q}\,(V_n - \phi_n) = 0 .$$

The four terms are described below. The unknowns are Γ and Ψ at each surface node; through the bulk solution they set
the fluxes F and through φp, φn the lateral and contact terms.

### Flux from the bulk

The carrier fluxes arriving at the front surface (z pointing into the wafer) are

$$F_p = D_p\left(\partial_z\Gamma + (p_0+\Gamma)\frac{\partial_z\Psi}{V_t}\right),\qquad
F_n = D_n\left(\partial_z\Gamma - (n_0+\Gamma)\frac{\partial_z\Psi}{V_t}\right),$$

with the opposite sign at the rear. The normal gradients come from the A and B terms of the Fourier solution.

### Surface recombination

$$R_s = \frac{J_{01}}{q}\left(e^{V_\mathrm{loc}/V_t} - 1\right) + \frac{J_{02}}{q}\left(e^{V_\mathrm{loc}/2V_t} - 1\right)
+ \frac{G_\mathrm{sh}V_\mathrm{loc}}{q},$$

with $V_\mathrm{loc}$ = Vt·ln[(p0 + Γ)(n0 + Γ)/ni²] evaluated with Γ at the surface node, i.e. at the edge of the bulk. The same
$R_s$ is removed from both balances, so a non-contacted surface recombines equal numbers of electrons and holes.

- The J01 term is the classic J0 description of a diffused or passivated surface ({ref}`Cuevas 2014 <ref-cuevas2014>`):
  its recombination is proportional to np/ni² − 1. It uses ni, not an effective ni, because the J0 value already
  contains the layer's properties.
- J01, J02 and Gsh are constants: they do not depend on the injection level. A J0 that rises at high injection, or an
  undiffused surface whose effective recombination velocity depends on injection, is approximated by a constant
  (Brendel models undiffused surfaces with an SRH velocity instead; see the comparison below).

### Lateral flow in the surface layer

A doped surface layer conducts its majority carriers along the surface: holes in a p-type layer (σ > 0), electrons in
an n-type layer (σ < 0). The divergence of the sheet current, (1/q)∇·(σ∇φ), is discretised with a bilinear,
nine-point stencil. Each node has four quadrant conductances (top-right, top-left, bottom-left, bottom-right); a
quadrant's conductance is the mean of the σ values of its four corner nodes, and it conducts holes only if all four are
positive, electrons only if all four are negative. The inflow from one quadrant is

$$\frac{\sigma_Q}{8}\left\{\frac{\Delta x}{\Delta y}\left[3(\phi_{i,j'}-\phi_{i,j}) + (\phi_{i',j'}-\phi_{i',j})\right]
+\frac{\Delta y}{\Delta x}\left[3(\phi_{i',j}-\phi_{i,j}) + (\phi_{i',j'}-\phi_{i,j'})\right]\right\},$$

summed over the quadrants and divided by q·Δx·Δy (i′, j′ are the neighbours in the quadrant's direction; neighbours
outside the cell are mirrored). In 2D, φ is uniform in y and only the x terms remain. Because the minority carrier of
a layer has zero quadrant conductance, minority carriers arriving from the bulk can only recombine in the layer or
pass into a contact, which is Brendel's minority-carrier condition.

### Contacts

A node under metal exchanges carriers with the metal through $G_c$. The contact is assigned to **one** carrier by the
polarity of the region's sheet resistance ({doc}`../user_guide/devices`): for a p-type wafer, ρsh < 0 gives an electron
contact and ρsh ≥ 0 a hole contact; for an n-type wafer, ρsh ≤ 0 gives an electron contact and ρsh > 0 a hole
contact. The metal is an ideal equipotential at the contact potential:

| wafer | $V_p$ (hole contacts) | $V_n$ (electron contacts) |
|---|---|---|
| p-type | 0 | −V |
| n-type | +V | 0 |

so V is the splitting applied between the two contact types. The metal's own lateral resistance is not modelled; it
belongs in the external series resistance.

## Terminal current and voltage

The terminal current density is the difference between total generation and total recombination per unit area,

$$J = q\,(G_\mathrm{tot} - R_\mathrm{tot}),\qquad
R_\mathrm{tot} = \langle R_s\rangle_\mathrm{front} + \langle R_s\rangle_\mathrm{rear} + H\langle R\rangle_\mathrm{bulk},$$

where the averages use trapezoidal node weights (half weights on edge nodes). The terminal voltage includes the
external series resistance, $V_\mathrm{terminal}$ = V − J·Rs.

(voc-mode)=
## Voc mode

At open circuit no net current leaves the cell. PC3D's Voc mode implements this by changing the boundary conditions:

1. The contacts of the **dissimilar** (minority-carrier, emitter) type are removed from the flux balance and the
   Jacobians, so no current can flow through the terminals.
2. At contacted nodes whose layer conducts the contact's carrier (σ > 0 under a hole contact, σ < 0 under an electron
   contact), the sheet conductance is multiplied by (1 + $G_c$·$A_\mathrm{eff}$), with $A_\mathrm{eff}$ = W·L in 3D and W² in
   2D. This includes the disconnected minority-type contacts (for example the front fingers of a PERC cell); contacts
   on undiffused regions (σ = 0) are not affected. It makes the metallised area highly conductive laterally, standing
   in for current that would flow along the metal between contacts.
3. The solve starts from a flat-band estimate of Voc (below).
4. The open-circuit voltage is reported as the area-weighted (trapezoidal) average of φp over all hole-contact nodes
   minus that of φn over all electron-contact nodes, on both surfaces (`voc_contacts`).

The flat-band estimate ({func}`picaflor.iv.voc_estimate`) iterates five times:

$$J_0 = \langle J_{01}\rangle_\mathrm{front} + \langle J_{01}\rangle_\mathrm{rear}
+ \frac{q n_i^2 H}{(n_0+\Gamma)\tau_p + (p_0+\Gamma)\tau_n} + q n_i^2 H C_a (n_0+p_0+2\Gamma),
\qquad V_\mathrm{oc} = V_t\ln\left(1 + \frac{qG_\mathrm{tot}}{J_0}\right),$$

with Γ recomputed from $V_\mathrm{oc}$ each time.

## Comparison with Brendel's conductive-boundary model

| | Brendel 2012 | PC3D |
|---|---|---|
| balance in a diffused layer | tangential divergence of majority current = flux from bulk − j0 recombination | same, as a finite-volume nodal balance |
| minority carriers in a diffused layer | flux into the layer = its j0 recombination | same (zero minority sheet conductance) |
| recombination law | j0·(np/ni² − 1), n and p on the bulk side, ni | same, plus J02 and Gsh terms |
| undiffused (passivated) surfaces | SRH velocity: S(np − ni²)/(n + p + 2ni) | J01 law (equivalent in low injection) |
| metal | finite metal sheet resistance, φ fixed at one point | equipotential metal, contact resistance ρc, the rest in Rs |
| bulk | full drift-diffusion with Poisson, PC1D-type recombination | quasi-neutral, SRH + single-coefficient Auger |

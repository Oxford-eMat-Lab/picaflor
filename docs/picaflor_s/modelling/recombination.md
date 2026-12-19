# Recombination and the surface

[VBA: Calculations.CalculateRecombination, CalculateSurfaceVelocity, CalculateSurfaceCharge; Solver.Update]

## Volume recombination

At every active node,

$$R = \frac{pn - n_{ie}^2}{\tau_n(p + n_{ie}) + \tau_p(n + n_{ie})} + (C_p\,p + C_n\,n)(pn - n_{ie}^2)
\;\Big[+\ \frac{pn - n_{ie}^2}{\tau_{n,d}(p + n_{ie}) + \tau_{p,d}(n + n_{ie})}\ \text{at defect nodes}\Big].$$

- **SRH** ({ref}`Shockley and Read 1952 <ref-srh>`, {ref}`Hall 1952 <ref-hall1952>`) with a single mid-gap level
  (n₁ = p₁ = n_ie). Using n_ie, not n_i, makes the SRH rate rise with band-gap narrowing.
- **Auger**: C_p·p²n + C_n·n²p, constant coefficients (no Coulomb enhancement, no injection dependence).
- **Defect SRH** ({doc}`defects`): a second mid-gap term with lifetimes `defect_tau_n_ns`, `defect_tau_p_ns`.

No radiative term. The lifetimes are the same everywhere outside defects, whatever the doping.

## Surface recombination

At each surface node, per unit facet area,

$$R_s = S\,\frac{pn - n_{ie}^2}{p + n + 2n_{ie}}\qquad(\mathrm{cm^{-2}\,s^{-1}}),$$

the SRH expression for a mid-gap surface level with equal capture velocities S_n = S_p = S. The surface velocity is a
single number per node: there is no separate S_n0, S_p0 and no dependence of S on doping or injection.

## Profiles from peak to valley

S and the fixed charge Q_f each take a peak value, a valley value and a shape (`s_peak`, `s_valley`, `s_shape`;
`charge_peak`, `charge_valley`, `charge_shape`). With f the fractional distance from the peak (0) to the valley (1),

| texture | f (0-based i, j) |
|---|---|
| Grooves | i/M_x |
| Pyramids | max(i/M_x, (M_y − j)/M_y) |
| Inverted | max(i/M_x, j/M_y) |

| shape | value |
|---|---|
| `"Uniform"` | the peak value everywhere (also on a planar surface, whatever the shape) |
| `"Linear"` | peak + (valley − peak)·f |
| `"Log"` | exp[ln peak + (ln valley − ln peak)·f]; for Q_f, of the magnitudes, with the **sign of the peak** |

For `"Log"`, an S entry ≤ 0 becomes 1 cm/s and a Q_f entry of 0 becomes 1 cm⁻².

## Fixed charge

Q_f (cm⁻², signed, in units of q) is the charge in the dielectric at the interface. It enters Poisson's equation as a
sheet charge spread over the surface cell, Q_f/L with L = Δz·cos θ the cell thickness normal to the facet
({doc}`equations`). Negative Q_f (Al₂O₃) accumulates holes on p-type and inverts lightly doped n-type surfaces; positive
Q_f (SiNₓ) does the opposite.

## Debye-length adjustment of surface nodes

The surface cell (thickness L) can be much thicker than an accumulation or inversion layer, whose width is of the
order of the Debye length of the majority carrier. PC3S therefore corrects the **majority** density of a surface node
(the larger of p and n); the minority density is left unchanged. For electrons as majority carrier,

$$L_D = \sqrt{\frac{2V_t\,\varepsilon}{q\,n}},\qquad
n' = \begin{cases} N_D + (n - N_D)\,L_D/L & L_D < L\\ n & \text{otherwise}\end{cases},\qquad
n'' = n'\sqrt{n'/N_D}\ \ \text{if } N_D > \frac{2V_t\varepsilon}{qL^2}\ \text{and}\ n' > N_D,$$

and the same for holes with N_A. The correction is used

- in the volume recombination of every surface node, always;
- in the space charge of Poisson's equation at surface nodes where |Q_f| > V_t ε/(qL);
- **not** in the surface rate R_s, which uses the unadjusted densities.

It changes nothing at interior nodes and is not applied by {meth}`~picaflor_s.PC3S.densities`.

## Totals

Totals are per unit **projected** area:

$$R_\mathrm{bulk} = \langle R\rangle\,H,\qquad R_\mathrm{surf} = \frac{\langle R_s\rangle_s}{\cos\theta},\qquad
R_\mathrm{tot} = R_\mathrm{bulk} + R_\mathrm{surf},$$

with the volume and surface averages of {doc}`geometry`. A solve reports all three (`bulk_recombination`,
`surface_recombination`, `total_recombination`, cm⁻² s⁻¹); q·R_tot is the recombination current density.

R_bulk includes the whole box: the diffused layer **and** the undiffused wafer of thickness ≈ b below the texture. Set
the wafer lifetimes high (ms) when only the surface region is wanted, or subtract the wafer's own contribution (see the
tutorials).

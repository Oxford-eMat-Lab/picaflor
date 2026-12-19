# Bulk defects

PC3D can add three localised recombination centres to the uniform bulk: a point, a line and a plane
({mod}`picaflor.defects`). Each is a diode in the bulk, with a saturation current Io and an ideality factor n:

$$J_\mathrm{def} = I_o\left[\exp\!\left(\frac{V_\mathrm{loc}}{nV_t}\right)-1\right],\qquad
V_\mathrm{loc} = V_t\ln\frac{(p_0+\Gamma)(n_0+\Gamma)}{n_i^2},$$

with Io per defect (A), per unit length (A/cm) or per unit area (A/cm²) for a point, line or plane. An ideality of 2
describes recombination through deep levels in a depletion region around the defect (as at a charged grain boundary
or dislocation); 1 describes recombination that scales like the bulk.

## Placement on the grid

A defect is lumped onto the nodes nearest to its position:

- **point**: the node at (x, y, z) rounded to the grid;
- **line**: the nodes along its axis (`Side` = x, `Face` = y, `Top` = z), from 0 to the given percentage of that
  dimension, at the rounded position in the other two directions;
- **plane**: the nodes in the plane normal to its direction (`Side` = x, `Face` = y, `Top` = z) at the rounded position,
  extending from 0 to the given percentages in the other two directions.

The recombination of a node is converted to a volume rate by dividing by the node's share of the volume (for example
X·Y·Z/(q·W·L·H) for a point, with X, Y, Z the numbers of node intervals). A defect on a mirror plane is shared with its
image, so its Io is doubled for each mirror plane it lies on.

## Relaxation

A defect is a strongly non-linear, localised sink, which would destabilise the Picard iteration. PC3D therefore relaxes
the defect rate between iterations:

$$R_\mathrm{def} \leftarrow R_\mathrm{def} + \delta\,(R_\mathrm{target} - R_\mathrm{def}),\qquad
\delta = \frac{d}{1 - c\,\dfrac{\Delta\Gamma}{\Delta R}\,\dfrac{\partial R_\mathrm{def}}{\partial\Gamma}},$$

where d is the damping input (`defect_damping`, default 0.5), c = 1, 2, 4 for a point, line and plane, and ΔΓ/ΔR is
the response of Γ at a central node to a unit recombination there with the surfaces held fixed
({func}`picaflor.defects.delta_gamma_delta_r`). The relaxed rate is part of the solver state and restarts from zero at
each solve.

As coded in PC3D, the point defect and the `Face` and `Top` planes use the undoubled Io in the rate, while the Jacobian
estimate uses the edge-doubled Io; picaflor keeps these asymmetries for parity.

## Effect on dimensionality and resolution

A point defect, a line not along y (or not spanning L) and a plane facing y (or not spanning L) make the problem 3D
({ref}`dimension-rule`). Point defects and lines across an axis also raise the Auto resolution of that axis to at least
20 harmonics ({ref}`resolution-rule`).

The defect recombination is reported separately as `result.r_defect` (cm⁻² s⁻¹) and is included in the bulk term of
the loss analysis.

## Strong defects

A defect with a large saturation current is a nearly perfect sink: it pins the carrier density where it sits, and the
solution no longer depends on Io. PC3D's own iteration can then stop at a state that satisfies its convergence test but
is not an open-circuit state (the whole generation flows out of the contacts). picaflor accepts an open-circuit state only
when it is converged, its voltage is finite and below 2 V, and its current is below 2 % of the generated current. If the
sweep reaches no sign change of the current, it is extended in growing voltage steps and refined at the crossing; a state
that is not finite ends the solve of that point instead of a numerical error. A case for which no usable open-circuit
voltage is found, or whose dark curve has fewer than five points, ends with a sentence that names the kind of defect and
asks for a smaller saturation current or for the defect to be switched off (`picaflor.robust.BulkDefectError`, a
`RuntimeError`; {ref}`L8 <limit-l8>`). The default strengths of the engine (10⁻⁹ A, 10⁻⁸ A/cm, 10⁻⁷ A/cm²) are in this
range.

Near a strong defect Γ at the defect node is a small remainder of the bulk Fourier series, so the Newton stage of the
default numerics keeps the defect states as unknowns of their own ({ref}`newton-stage`); with them the light solves of the
measured cases converge. Next to a strong point or plane defect the series can give Γ ≤ 0 in dark solves at low forward
bias; such points keep PC3D's result with a warning, and `Simulation` warns when it is set up for such a defect
(`picaflor.robust.StrongDefectWarning`; {ref}`L9 <limit-l9>`).

## Edge cells

The edge cells ({mod}`picaflor.edge`, {mod}`picaflor.edge3d`) take the defects of the device as this page describes them, on the
boxes of the solver's nodes at the device's resolution, and spread each box over their own finite-volume cells by the
overlap; the totals are those of the rule above on any mesh ({doc}`edge_and_full_cell_equations`, section "Bulk defects").
Their rate is the diode law on both sides of Γ = 0 and is part of their Newton system, without damping factors. They
converged with every strength up to the engine's defaults, dark and under light, also where the unit cell's dark I–V does
not.

```{figure} ../_static/figures/defect_boxes.svg
:name: fig-defect-boxes
:alt: Two panels in x and z near x equal to 0.4 millimetre of PC3D's PERC 2D example. (a) The unit-cell solver: a plane defect normal to x is lumped on a column of 13 nodes, each with a box of half a node spacing to each side, from the front to 60 per cent of the thickness. (b) The edge strip: its finite-volume cells take the rate coefficient of the boxes in proportion to their overlap; cells across the lower end of the boxes take part of it.
:width: 100%

A plane defect normal to x at 40 % of W, from the front to 60 % of H, in PC3D's PERC 2D example (computed; the position
is illustrative). (a) The unit-cell solver lumps it on its 13 nodes, each standing for a box of half a node spacing to each
side (0.05 mm in x). (b) The edge strip spreads each box over its finite-volume cells by their overlap, so the total rate is
that of (a) on any mesh.
```

# Modelling guide

The physics and numerics of PC3S v1.0 as coded, and so of picaflor-s 2.0. Each page names the VBA routines it describes,
as `[VBA: Module.Routine]`; the Python source carries the same names in its docstrings. Where the VBA does something
that a reader would not expect from the equations alone, the page says so; these points are collected in
{doc}`faithful`.

```{toctree}
:maxdepth: 1

geometry
doping
materials
recombination
statistics
equations
solver
contacts
optics
macros
fields
defects
temperature
faithful
```

## The PC3S problem

PC3S solves the semiconductor equations — Poisson's equation and the two continuity equations — in the silicon of a
small box that contains one symmetric piece of the surface texture. Unlike a quasi-neutral wafer simulator, it
resolves space charge: the depletion region of a junction, the accumulation or inversion layer under a charged
dielectric, and the band bending of a high–low junction. Its job is to turn a description of a surface (texture,
diffusion, passivation, coatings) into the few numbers a cell simulator needs: the saturation currents J01 and J02
and the shunt conductance Gsh, the sheet resistance, and the spectral transmission.

## Variables and units

| symbol | meaning | unit |
|---|---|---|
| ψ | electrostatic potential | V |
| φp, φn | hole and electron quasi-Fermi potentials | V |
| p, n | hole and electron densities | cm⁻³ |
| N_A, N_D | acceptor and donor densities | cm⁻³ |
| V_p, V_n | band-gap narrowing of the valence and conduction band | V |
| n_i, n_ie | intrinsic and effective intrinsic density | cm⁻³ |
| D_p, D_n | diffusivities (V_t·µ) | cm²/s |
| σ_p, σ_n | conductivities q·p·D_p/V_t, q·n·D_n/V_t | S/cm |
| G, R | volume generation and recombination rates | cm⁻³ s⁻¹ |
| R_s | surface recombination rate | cm⁻² s⁻¹ |
| S, Q_f | surface recombination velocity; fixed charge density (signed, in units of q) | cm/s; cm⁻² |
| V_t | thermal voltage kT/q | V |

Lengths are in cm inside the solver and in µm at the interface (`*_um` fields). Totals of generation and
recombination are per unit **projected** (wafer) area, cm⁻² s⁻¹; currents q × total in A/cm². The sign convention
of the potentials makes p = n_i·exp[(φp − ψ + V_p)/V_t] and n = n_i·exp[(ψ − φn + V_n)/V_t]; a forward bias V
appears as φp − φn = V.

## From inputs to results

1. **Reset** ({doc}`geometry`, {doc}`doping`): the grid, the texture, the diffusion, band-gap narrowing,
   diffusivities, defect masks.
2. **Optics** ({doc}`optics`), when illuminated: the generation at every node.
3. **Solve** ({doc}`equations`, {doc}`solver`, {doc}`contacts`): ψ, φp, φn at every node for the contact mode and
   voltage; totals of recombination and generation; the lateral current in Lateral mode.
4. **Macros** ({doc}`macros`): sequences of solves that produce J01/J02/Gsh, ρsh and the spectral transmission.

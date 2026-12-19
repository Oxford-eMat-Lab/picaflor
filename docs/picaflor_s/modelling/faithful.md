# Faithful to PC3S: points to know

picaflor-s reproduces PC3S v1.0 as coded (with `Numerics.legacy()`; the default Newton solver solves the same equations), including behaviour a reader might not expect from the equations. These
points are kept on purpose (results equal PC3S's). Opt-in physics that changes them belongs to later
releases.

## Inputs

1. **Lifetime entries ≤ 0**: τ_n becomes 1 s, τ_p becomes 0 (the SRH term then has τ_n(p + n_ie) only).
2. **Log profiles**: an S entry ≤ 0 becomes 1 cm/s; a Q_f entry of 0 becomes 1 cm⁻²; a logarithmic Q_f profile keeps
   the sign of the peak value everywhere.
3. **Zero angle or depth** makes any texture planar.
4. **Surface type** is decided from the wafer doping and the planar `diffusion_peak`, not from the simulated profile.
5. **Temperature** changes V_t, n_i and the mobilities only.

## Grid and doping

6. Two roundings: Excel's (half away from zero) for M_x, VBA's banker's rounding for surface nodes and defect
   positions ({doc}`geometry`).
7. In 1D the surface node is reset to `diffusion_peak` after the diffusion.
8. **Defect band-gap narrowing** comes from two calls of `CalculateBGN`: the full `defect_bgn` in a band whose dopant
   is at or below the onset, half of it above ({doc}`defects`). picaflor 1.0's port added the half once; corrected in
   picaflor's unreleased fix of 13 Oct 2026.
9. π = 3.141592654.

## Physics

10. Mobility: the majority-carrier set applies where the carrier's own dopant strictly exceeds the other; where
    N_A = N_D both carriers use the minority set.
11. The Debye adjustment is applied to the volume recombination of every surface node, to the space charge only where
    |Q_f| > V_tε/(qL), and never to R_s ({doc}`recombination`).
12. R_bulk includes the undiffused wafer in the box.

## Solver

13. The flat-band loops stop when the **signed** largest Δψ of the last sweep is below `convergence`: the relative goal
    (10⁻⁴) is used as a voltage, and a large negative update also ends the loops.
14. Convergence needs two successive outer iterations below the goal (the second-last below twice the goal), so at
    least two run.
15. |q·R_tot| > 1000 A/cm² ends the solve as unconverged.
16. Under reverse bias the φ damping is reduced by V_t/(|V| + V_t).
17. Open mode starts from V_t ln(G|N|τ_n/n_i²) with τ_n whatever the wafer type; without generation PC3S posts "null"
    and does not solve.
18. Lateral mode forces the light off, holds the whole left and right faces (all depths) and solves only the surface
    layer's majority carrier.

## Optics

19. E_g ≤ 0 removes the band term and makes the free-carrier term the constant k_FCA.
20. Generation is zero where αH ≤ 10⁻⁶, and is scaled down when the box total exceeds the transmitted flux.
21. The second bounce is traced with the same ray construction as the first, using the refraction angle of the
    second incidence; the reported reflectance is the one after the second bounce.
22. Only spectrum rows up to the row of the largest wavelength are used.

## Macros

23. Recombination solves at 0.3, 0.7, 0.5 V, each from the flat-band guess; the two-diode fallbacks run in the order
    G_sh, J01, J02, each refit checked against the previous one ({doc}`macros`).
24. Sheet Rho and Spectral do not reset the grid; Sheet Rho uses 0.5 mV when `voltage` is 0 and refuses a surface of
    the wafer's type.
25. Spectral normalises the collection efficiency to its largest value in the box.

## Additions to PC3S (no change to results)

- {meth}`~picaflor_s.PC3S.dark_jv`, {meth}`~picaflor_s.PC3S.densities`, {meth}`~picaflor_s.PC3S.coordinates`: reporting helpers.
- `SolveResult.history` and `converged` flags on the macros.
- Reading and writing PC3S device files ({mod}`picaflor_s.devicefile`) and workbooks ({mod}`picaflor_s.xlsm`) without Excel.
- Named coating parameter sets ({mod}`picaflor_s.defaults`).

## Opt-in physics (off by default)

- Fermi–Dirac statistics and incomplete ionisation ({doc}`statistics`). With them on, the surface-node Debye
  adjustment of point 11 uses the ionised dopant densities.
- Klaassen's unified mobility, `mobility="Klaassen"` ({doc}`materials`). It replaces PC1D's doping-only mobility by one that
  depends on the ionised dopants and the carrier densities at each node. Default `mobility="PC1D"` is unchanged and the device
  file gains the key `Mobility` only when it is set.
- Schenk (1998) band-gap narrowing, `bgn="Schenk"` ({doc}`statistics`). It replaces PC3S's two-parameter model per node;
  the shift is split equally between the bands, and with incomplete ionisation its ionic part uses the ionised dopant
  densities. Default `bgn="PC3S"` is unchanged and the device file gains the key `BGN` only when it is set.

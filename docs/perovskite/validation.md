# Validation

What the module was compared with, on which cases, how close it is, and where the differences come from. Differences
are module minus reference. Times were measured on one core of an Intel Xeon at 2.1 to 2.3 GHz under Linux; the
parameter sets are on {doc}`reference/parameter_sets`.

## Against ChargeTransport.jl

{ref}`ChargeTransport.jl <ref-pvk-chargetransport>` 1.11.0 solves the same drift-diffusion model with both carriers in
every layer and Voronoi finite volumes. It was run on its own parameter files (the TiO2, PCBM and triple-cation sets),
with Boltzmann statistics for electrons and holes unless stated, on the module's node coordinates, with holds at listed
voltages for the stabilised curve and scans of 400 implicit Euler steps per branch from equilibrium (light on at
t = 0). The figures of merit of both codes are read from their sampled curves in the same way. ChargeTransport.jl is a
reference, not the truth: the module was not tuned to it, and its own differences were measured (below).

```{figure} ../_static/figures/perovskite/pvk_val_tio2.svg
:width: 100%

The TiO2 set. (a) Stabilised curve and scans at 0.04 V/s from equilibrium: the module (lines; adaptive time steps)
and ChargeTransport.jl (circles). (b) Band edges and quasi-Fermi levels at the stabilised maximum power point, 1.050 V;
ChargeTransport.jl's quasi-Fermi levels are drawn where the module has the same carriers (the minority carriers of the
transport layers are skins in the module). V_oc differs by +0.007 mV at rest and +0.034 and +0.024 mV in the forward and
reverse scans.
```

Stack solver with the transport layers' majority carriers solved (the default), scans of 400 BDF2 steps per branch:

| case | ΔJ_sc (%) | ΔV_oc at rest (mV) | ΔFF (points) | ΔP_max (%) | scans ΔV_oc fwd / rev (mV) | scans ΔP_max fwd / rev (%) |
|---|---|---|---|---|---|---|
| TiO2 set | +0.008 | +0.01 | −0.001 | +0.007 | +0.03 / +0.02 | +0.003 / −0.012 |
| TiO2 set, interface recombination | +0.008 | −0.10 | −0.078 | −0.093 | +0.93 / +0.29 | +0.004 / −0.226 |
| TiO2 set, N₀ = 10¹⁶ to 3 × 10¹⁸ cm⁻³ | +0.001 to +0.006 | 0.00 to +0.01 | 0.000 to −0.001 | +0.001 to +0.005 | 0.00 to +0.06 | −0.008 to +0.016 |
| PCBM set | +0.002 | 0.00 | 0.000 | +0.002 | −0.01 / 0.00 | −0.002 / −0.003 |
| PCBM set, interface recombination | +0.002 | −0.01 | +0.001 | +0.004 | −0.03 / +0.11 | +0.008 / +0.056 |
| PCBM set, N₀ = 10¹⁹ cm⁻³ | +0.004 | 0.00 | 0.000 | +0.004 | −0.01 / −0.01 | +0.002 / +0.002 |
| triple-cation set | 0.000 | 0.00 | 0.000 | −0.001 | 0.00 / +0.05 | −0.002 / −0.003 |

On eleven of the twelve cases the module is within 0.01 mV of V_oc at rest and 0.11 mV in scans, and within 0.06 % of
P_max. The twelfth, the TiO2 set with interface recombination, differs by ChargeTransport.jl's evaluation of an interior
interface: where a parameter file sets no interface values (the TiO2 file), it takes the band edges and densities of
states of the cell listed first next to the interface (the TiO2's at the TiO2/perovskite interface), while the module
evaluates both interfaces on the perovskite side. With the module's velocities scaled so that its rate equals
ChargeTransport.jl's, the difference is +0.006 mV at rest, +0.03 mV in adaptive scans and 0.000 mV with
ChargeTransport.jl's own time scheme ({ref}`LP20 <limit-lp20>`): the case's definition, not an error of either code. Along the scans up to 1 V the current differs by at most 0.1 % of J_sc (the PCBM set with interface recombination;
0.014 % on the others).

```{figure} ../_static/figures/perovskite/pvk_val_pcbm_triple_cation.svg
:width: 100%

(a) The PCBM set at 0.04 V/s and (b) the triple-cation set at 1 V/s (undoped transport layers, Schottky contacts):
the module (lines), ChargeTransport.jl (circles) and the reduced model's stabilised curve (dashed). The reduced model's
V_oc is high by about 190 mV and 40 mV ({ref}`LP26 <limit-lp26>`).
```

```{figure} ../_static/figures/perovskite/pvk_val_ion_density.svg
:width: 100%

The TiO2 set with the vacancy density varied from 10¹⁶ to 1.6 × 10¹⁹ cm⁻³ at 0.04 V/s: the differences in (a) V_oc and
(b) P_max of the stabilised curve and the two scans. The module's scans are adaptive here; ChargeTransport.jl's 400
implicit Euler steps carry the larger part of the scans' differences.
```

**Fermi–Dirac statistics.** With Bednarczyk's form of F₁/₂ in both codes: the TiO2 set at rest within +0.008 % of J_sc,
+0.004 mV of V_oc, +0.007 % of P_max; scans within 0.034 mV. The triple-cation set at rest within 0.0005 (every figure),
scans within 0.052 mV. The PCBM set with both layers' doping times four (n/N_c up to 0.84): −0.001 mV, +0.003 %. The
change Fermi–Dirac minus Boltzmann on that set is +0.1079 mV of V_oc in the module and +0.1069 mV in
ChargeTransport.jl, +0.0140 % and +0.0139 % of P_max. ChargeTransport.jl did not find its vacancy energy for the PCBM
set with Fermi–Dirac statistics.

**A second ionic species.** ChargeTransport.jl was run with a fourth carrier in the perovskite (charge number +1 or −1,
Fermi–Dirac statistics of order −1 with the vacancies' ceiling, its own diffusivity and mean density): the TiO2 set with
N₂ = N₀, D₂ = D_I/10, scanned from the dark equilibrium to 1.25 V and back at 0.04 V/s. For either sign the module is
within 0.010 % of J_sc along the scans up to 1 V, +0.031 to +0.035 mV of V_oc and −0.008 to +0.005 % of P_max; at
equilibrium both species' profiles agree within 0.03 % of their mean densities. ChargeTransport.jl's own run with the
fourth carrier at 10⁻⁹ N₀ reproduces its three-carrier run within 1.3 × 10⁻⁸ of J_sc.

**Vacancy density 10¹⁷ cm⁻³ on the PCBM set.** ChargeTransport.jl solved it on the PCBM set's grid: the module is within
−0.001 % of J_sc and −0.002 mV of V_oc at rest; in scans with ChargeTransport.jl's own time scheme within 0.002 mV, with
the module's adaptive scheme within 0.028 mV, the difference being ChargeTransport.jl's time error.

**A voltage step from 1 ns.** The TiO2 set under light, 0 to 0.9 V in 1 ns from the state at rest at 0 V, against
ChargeTransport.jl with its step growth reduced to 1.002 per step (7265 steps, 139 s; with growths of 1.05 and 1.01 its
curve moves towards that one, so it is converged). With the carriers' storage the module is within 5.05 × 10⁻³ of
max(|J|, qG) from 2 ns to 10 ms, 7.9 × 10⁻⁴ below 1 µs; without the storage it is wrong by up to 1.39 times that scale
below a few microseconds ({ref}`LP15 <limit-lp15>`). The march takes 2.9 to 3.4 s with storage.

```{figure} ../_static/figures/perovskite/pvk_val_voltage_step.svg
:width: 70%

The TiO2 set, 0 to 0.9 V in 1 ns under light: ChargeTransport.jl (grey), the module with the carriers' storage (blue)
and without it (dashed), after the ramp. Without the storage the carriers follow at once and the charging of the cell
over the first microseconds is missing.
```

## Photovoltage from 1 ns

No comparison code was run for the photovoltage. With the carriers' storage the open-circuit voltage after the light is
switched on is resolved from 1 ns on the TiO2, triple-cation and PCBM sets (27 of 27 outputs from 1 ns to 10⁴ s); from
10⁻⁴ s on it agrees with the march without storage within 0.019, 0.011 and 0.006 mV. Halving rtol changes it by
0.0052, 0.0026 and 0.0039 mV. Without the storage and without the floor of 1 µs, the march stops before 1 µs on all
three sets (the open-circuit step has no solution there, {ref}`LP15 <limit-lp15>`).

```{figure} ../_static/figures/perovskite/pvk_val_photovoltage.svg
:width: 70%

Open-circuit voltage after the light is switched on at t = 0 from the state at rest in the dark: with the carriers'
storage (lines) from 1 ns, without it (circles) from 1 µs, where it jumps at once to the open-circuit voltage of the
frozen ions.
```

## Against the resolved reference

The test reference is an independent solver of the parent model (potential and quasi-Fermi potentials of every species
on every node, Voronoi finite volumes, Scharfetter–Gummel fluxes, implicit Euler with an exact Jacobian), written without
reference to the module. Its steady current on the TiO2 set equals ChargeTransport.jl's to six digits
(14.321666 against 14.321675 mA/cm²). Against it, the reduced model on set A: stabilised J_sc +0.009 % and V_oc +0.03 mV;
scans at 100 mV/s, reverse +0.015 % and −0.15 mV, forward +0.025 % and −0.67 mV (the hysteresis of the reference is
40 mV, V_oc 0.955 and 0.915 V).

## Against closed forms and limits

| check | result |
|---|---|
| skin J₀ of a neutral layer, closed form against the state's solution | 10⁻⁸ to 8 × 10⁻⁷ |
| F₁/₂ against quadrature; its inverse | 1.4 × 10⁻¹⁴; 4.9 × 10⁻¹⁶ |
| Fermi–Dirac against Boltzmann in the non-degenerate limit (N_c, N_v × 100, triple-cation set) | V_oc 0.00044 mV |
| slow scan against the states at rest (N₀ = 1.6 × 10¹⁹ and 10¹⁷ cm⁻³) | 8.2 × 10⁻⁶ and 1.0 × 10⁻³ of J_sc |
| fast scan, 10⁴ V/s, against the frozen states | 9.2 × 10⁻⁶ and 3.7 × 10⁻⁸ |
| preconditioning for 10⁴ s against the state at rest | 1.3 × 10⁻¹⁴ of qG |
| voltage step: J(10⁴ s) against the state at rest; J(1 µs) against the frozen state | 4.2 × 10⁻¹⁴; 6.1 × 10⁻⁶ (TiO2 set), 5.7 × 10⁻⁵ (triple-cation) of qG |
| photovoltage at 10⁴ s against the stabilised V_oc | 5.9 × 10⁻⁸ mV |
| impedance at low frequency against −dJ/dV at rest | 2.2 × 10⁻⁵ (TiO2 set), 6.9 × 10⁻⁵ (triple-cation) |
| impedance at 10⁻⁷ to 10⁻¹⁴ Hz and at f = 0 against −dJ/dV at rest (TiO2 set, 0.9 V; one species and a second of either sign) | 2.1 × 10⁻⁵ at every frequency |
| impedance at 10⁻¹⁰ to 10⁻¹⁴ Hz against its value at f = 0 | 6.5 × 10⁻¹⁰ (one species), 1.8 × 10⁻⁹ (two) |
| number of each ionic species in the small-signal solution, 0 to 10⁶ Hz | 3.2 × 10⁻¹⁹ (one species), 1.6 × 10⁻¹⁷ (two) |
| impedance at high frequency against −dJ/dV of the frozen states | 3.0 × 10⁻⁴, 3.2 × 10⁻⁴ |
| impedance against a small sinusoid marched in time | 4.8 × 10⁻⁴, 1.7 × 10⁻³ |
| Gauss's law over the stack; vacancy number | 2.8 × 10⁻⁹ of the largest layer charge; 1.8 × 10⁻¹⁴ |
| two ionic species: each number at rest; over scans and a transient | 1.7 × 10⁻¹⁴; 2.1 × 10⁻¹⁴ |
| two ionic species: the second species at rest against its closed form | 3.7 × 10⁻¹⁴ |
| two species of the same charge and diffusivity against one of the summed density: ψ, a + c, J at rest; a BDF2 scan | 5.2 × 10⁻¹⁴ V, 9.8 × 10⁻¹⁴, 3.0 × 10⁻¹⁴; 2.7 × 10⁻¹² of the generated current |
| a second species of 10⁻⁹ N₀ against none, in a scan | 2.4 × 10⁻¹¹ (+1), 2.7 × 10⁻¹¹ (−1) of the generated current |
| two ionic species: relaxation for 1.2 × 10⁵ s against the state at rest at 0.8 V (a, c, J) | 9.1 × 10⁻⁸, 9.7 × 10⁻⁸, 7.9 × 10⁻¹¹ at most |
| root of `scan_figures`: \|J(V_oc)\|/J_sc | 3.5 × 10⁻⁹ |

## Against the `tmm` package

The transfer matrices against the `tmm` package of S. J. Byrnes (coherent, position resolved): reflectance to
1.3 × 10⁻¹⁵, transmittance 6.9 × 10⁻¹⁷, absorption profiles 3.1 × 10⁻¹⁵; R + T + ΣA − 1 within 1.3 × 10⁻¹⁵. With the
incoherent glass superstrate against `tmm`'s incoherent method: reflectance 5.0 × 10⁻¹⁶, transmittance 1.3 × 10⁻¹⁸, the
glass's absorption 5.2 × 10⁻¹⁵, the layers' 5.3 × 10⁻¹⁵. In the limit of weak absorption (k/n = 2 × 10⁻⁵) the profile
equals Beer–Lambert within 1.7 × 10⁻¹⁰.

## Compiled against numpy assembly

The residual and the Jacobian of the two assemblies agree to 1.9 × 10⁻¹⁴ to 3.5 × 10⁻¹³ of each row's largest entry
(Fermi–Dirac: 9.5 × 10⁻¹³); 100-step scans to 3.3 × 10⁻¹⁵ to 4.2 × 10⁻¹³ of qG. Adaptive scans, whose step choice depends
on the last digits, agree within about 10⁻⁸ of max(qG, |J|). With a second ionic species: the band matrix to
1.7 × 10⁻¹⁴, the residual to 1.6 × 10⁻¹⁶ and the level columns to 3.4 × 10⁻¹⁴; states at rest to 1.2 × 10⁻¹³ V in ψ and
2.6 × 10⁻¹³ in the densities, BDF2 scans to 1.2 × 10⁻¹², adaptive scans to 2.3 × 10⁻¹⁰ of J_sc.

## Computing times

| calculation | picaflor.pvk | ChargeTransport.jl |
|---|---|---|
| a state at rest | 7 to 9 ms | about 1 s |
| a scan step | 1.7 ms (adaptive, compiled) to 5 ms (400 steps) | about 20 ms |
| two adaptive scans and the stabilised curve of a case | 0.7 to 1.0 s | 35 to 46 s for the holds and 16 s for the two scans |
| the voltage step from 1 ns | 2.9 to 3.4 s | 13.6 to 139 s (step growth 1.05 to 1.002) |

The reduced model takes about 7 ms per stabilised point and 3.5 ms per scan step; the resolved reference 31 to 34 s per
16 points.

(transient-model)=
# Small-signal transients

Example notebook 12 uses this model ({doc}`../tutorials/index`).

Version 2.1 adds small-signal transients of a laterally uniform (1D) device ({mod}`picaflor.transient`):
photoconductance decay (PCD), transient photovoltage (TPV) and transient photocurrent (TPC). Quokka3 has its transient
solver in the 1D detailed solver; picaflor's works on PC3D's quasi-neutral 1D equations (`picaflor.solver1d`).

## Model

Around a steady state of the 1D solver under the generation G, the generation steps from G + δG to G at t = 0 and the
response is followed in time. With PC3D's fluxes towards the front, f_p = D_p(Γ' + pΨ'/V_t) and
f_n = D_n(Γ' − nΨ'/V_t), both continuity equations read ∂Γ/∂t = f' − R + G, so f_p − f_n = c(t) is uniform in depth and

$$\Psi' = V_t\,\frac{c - (D_p - D_n)\Gamma'}{D_p p + D_n n},\qquad f_p = D_a\Gamma' + c\,t_p,\qquad
D_a = \frac{D_pD_n(p + n)}{D_pp + D_nn},\quad t_p = \frac{D_pp}{D_pp + D_nn}.$$

These equations are linearised around the steady state: the bulk term ∂R/∂Γ of the device's bulk model, the
surfaces' ∂R_s/∂Γ of its skin law, and the contacts g_c(V − φ) with the contact voltage held (open circuit: PC3D's
rule, the contacts of one polarity dropped). The potential enters through δφ_p = δΨ + V_tδΓ/p,
δφ_n = δΨ − V_tδΓ/n and δΨ(H) − δΨ(0) = ∫δΨ'dz.

## Discretisation

δΓ(z, t) is a sum of PC3D's z modes cos(kπz/H), k = 0…Mz, plus the pair sinh(q(H − z))/sinh(qH), sinh(qz)/sinh(qH)
(q = π/H) that carries the surface slopes (PC3D's own solution has the same pair). Galerkin's method with the
surface balances as natural boundary conditions gives M ȧ = A x + b(t); the unknowns are the mode amplitudes, δc,
δΨ(0) and the four contact inflows (ideal contacts do not enter as a penalty). The products are integrated on a grid
four times finer than PC3D's nodes, where the trapezoid rule is exact for the cosine series. Time integration is BDF2
(the first step BDF1) with a fixed step; the error is second order in Δt and falls fast with Mz.

## Outputs

| function | device state | outputs |
|---|---|---|
| `pcd(dev, G, dt, n)` | a wafer: contacts removed; one majority-carrier contact on the rear anchors the potential and carries no current | δΔn averaged over the thickness, photoconductance δσ = q∫δ(μ_n n + μ_p p)dz, τ_eff(t) = −δΔn/(dδΔn/dt) |
| `tpv(dev, G, dt, n)` | open circuit | δV(t) by picaflor's Voc convention |
| `tpc(dev, G, dt, n, voltage=0)` | contact mode at V | δJ(t), the hole current through the hole contacts |
| `SmallSignal1D(...).rates()` | any | the decay rates of the semi-discrete operator |

The response is linear in δG (default 10⁻³ G); `TransientResult` holds the time series.

## Validation

- A uniform wafer decays with the time constant 1/(∂R/∂Γ) to 10⁻¹⁰ after Richardson extrapolation in Δt (BDF2's
  order 2 confirmed), with PC3D's and the modern bulk models.
- The slowest decay rates of a symmetric wafer agree with the closed form κ + D_aα² (α tan(αH/2) = S/D_a and
  α cot(αH/2) = −S/D_a) to 10⁻⁸.
- Against an independent finite-volume time-stepping solver of the full nonlinear quasi-neutral equations (a 10⁻⁶
  step in G): PCD 10⁻⁸, TPV 5 × 10⁻⁷ and TPC 2 × 10⁻⁷ of the waveform's peak.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L60 <limit-l60>`.

- 1D devices only, small signal only (no large-signal transients), steady-state contact voltage held.
- PC3D's contact law and the skin laws; MIS, MS, TLS contacts and `contact_rv_*` are refused.
- No trapping, no time dependence of the optics; the generation step has the shape of δG given.
- The steady state comes from `Solver1D`, which does not converge for every high-injection wafer (an undiffused
  wafer without surface recombination at G = 3 × 10¹⁹ cm⁻³ s⁻¹ in open circuit, for instance).

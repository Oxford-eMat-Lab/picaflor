# Carrier statistics and dopant ionisation

PC3S uses Boltzmann statistics and fully ionised dopants. picaflor-s keeps both as the defaults and adds two opt-in
models, for heavily doped regions where neither holds: diffused emitters near 10²⁰ cm⁻³ and the
in-diffused tails of poly-Si contacts. With both options off, every result equals PC3S's
({doc}`faithful`); the options are fields of {class}`~picaflor_s.PC3SDevice` ({doc}`../reference/parameters`).

(fermi-dirac-statistics)=
## Fermi–Dirac statistics

With `statistics="Fermi-Dirac"` the densities are

p = N_v F_1/2(η_p),  n = N_c F_1/2(η_n),  η_p = x_p + ln(n_i/N_v),  η_n = x_n + ln(n_i/N_c),

where x_p = (φ_p − ψ + V_p)/V_t and x_n = (ψ − φ_n + V_n)/V_t are PC3S's Boltzmann exponents — so band-gap narrowing
enters as before — and F_1/2(η) = (2/√π)∫₀^∞ t^{1/2}/(1 + e^{t−η}) dt is the normalised Fermi–Dirac integral
(Sze and Ng 2007, ch. 1). For η ≪ 0, F_1/2(η) → e^η and the Boltzmann densities return.

The recombination excess becomes pn − n_ie²·γ_pγ_n, with γ = F_1/2(η)/e^η the degeneracy factor of each carrier,
so that it vanishes in equilibrium; the SRH and Auger expressions are otherwise unchanged ({doc}`recombination`).

F_1/2 is evaluated in {mod}`picaflor_s.statistics`: the series Σ(−1)^{k+1}e^{kη}/k^{3/2} for η ≤ −4, Chebyshev
interpolants on [−4, 0], [0, 6], [6, 20] and [20, 60] made at import from adaptive quadrature, and the Sommerfeld
expansion above 60. Its relative error is below 10⁻¹³ on [−60, 120]. Every branch is analytic in η, so the default
Newton solver's complex-step Jacobian applies unchanged.

(incomplete-ionisation)=
## Incomplete ionisation

With `ionization="incomplete"` Poisson's equation uses the ionised dopant densities (Sze and Ng 2007, ch. 1)

N_D⁺ = N_D / (1 + g_D exp(η_n + E_d/kT)),  N_A⁻ = N_A / (1 + g_A exp(η_p + E_a/kT)),

with η from the selected statistics, E_d = E_c − E_D and E_a = E_A − E_v the dopant levels and g_D, g_A the
degeneracy factors. The densities N_D, N_A that set the mobilities and the band-gap narrowing stay the total
densities. The surface-node Debye adjustment ({doc}`recombination`) uses the ionised densities.

This form has no Mott transition: above about 10¹⁹ cm⁻³ real dopants become fully ionised as their levels merge into
the band, while this expression keeps a large neutral fraction. It is an upper bound on the effect of ionisation in
heavy doping.

(schenk-band-gap-narrowing)=
## Band-gap narrowing after Schenk

PC3S's narrowing, V = 14 mV·ln(N/1.4 × 10¹⁷ cm⁻³) in the band of the doped type only, is an *apparent* narrowing: it was
fitted to measured n·p products under Boltzmann statistics, so it already contains the effect of degeneracy. With
`statistics="Fermi-Dirac"` the degeneracy is counted a second time, and J01 of a heavy emitter falls by a factor of 2 to
3.5 (notebook 9, section 5). Setting `bgn="Schenk"` replaces it with the *true* narrowing of Schenk (1998), a function
of the carrier and dopant densities that is meant to be used with Fermi–Dirac statistics.

The shift of a band is the sum of an exchange–correlation part (Eq. 33 of the paper, a function of the electron and hole
densities n and p) and an ionic part (Eq. 37). In the ionic part the paper's densities are the carrier densities of a
neutral crystal; the device reading of the paper's Eq. 39 is used instead: the total ion density is N_D + N_A and the
mean ion pair density is α_e N_D + α_h N_A, so that the ionic part depends on the dopants only. With incomplete
ionisation the dopant densities in it are the ionised ones, N_D⁺ and N_A⁻, computed from the node's own state: the ions
left behind. The total narrowing is ΔE_g = Δ_e + Δ_h; **both bands narrow by ΔE_g/2** (towards the middle of the gap),
which is how the narrowing enters the exponents x_p and x_n above, and the effective intrinsic density is
n_ie = n_i·exp(ΔE_g/2V_t) as in PC3S.

The shift depends on n and p, and n and p depend on the shift. At every node the two are solved together by a fixed-point
iteration on u = ΔE_g/2 (u₀ = 0, stopped when it changes by less than 10⁻¹⁶ V). The map is a contraction, with a factor
of 0.2 at the states tested (10¹⁴–10²¹ cm⁻³ and the emitters tested); if it ever fails to converge, picaflor-s raises a
`FloatingPointError` and does not continue with an unconverged shift. Every operation is analytic, so the complex-step
Jacobian of the Newton solver applies unchanged, and the shift is a function of the node's own state only, so the
stencil of the equations keeps its form. The surface-node Debye adjustment and the tables of
`coupling.surface_parameters` do not change. The mobility is chosen separately (`mobility`, {doc}`materials`); with `mobility="Klaassen"`
it follows the ionised dopant densities and the carrier densities that these options set.

Consequences of the choice of model:

- With `bgn="Schenk"` the fields `vp_slope`, `vn_slope`, `vp_onset` and `vn_onset` have no effect.
- `defect_bgn` is still added: half of it to each band at the defect nodes, once on top of the Schenk shift (PC3S's
  double call of `CalculateBGN` does not apply).
- The ionic part does not weaken under injection; the exchange–correlation part grows with n and p and does.
- picaflor's `schenk_bgn` uses the carrier densities in the ionic part. In depletion regions, where the carriers
  are few, that reading gives an ionic term that grows without bound; Eq. 39 does not. In neutral regions the two agree
  to 10⁻¹² meV. picaflor-s therefore does not call picaflor's function (the two packages are independent); the exchange–correlation
  part and the ionic part with n = N_D, p = N_A agree with it to 10⁻¹⁵.
- `bgn="Schenk"` with Boltzmann statistics is allowed and gives a `SchenkBoltzmannWarning`: the narrowing is derived for
  degenerate statistics, and with Boltzmann statistics neither the shift nor the densities count the degeneracy.
  At very high carrier densities the fixed point then has no solution and picaflor-s stops with an error.

The apparent narrowing V_t·ln(np/n_i²) of neutral silicon at 300 K with this model (full ionisation) is 28, 52 and
60 meV for n-type silicon at 10¹⁸, 10¹⁹ and 10²⁰ cm⁻³ (31, 58 and 77 meV for p-type). The unified fit of Klaassen,
Slotboom and de Graaff gives 29, 61 and 92 meV at the same doping, and del Alamo and Swanson's fit for n-type silicon
(Eq. 11 of their 1987 paper) gives 7, 50 and 93 meV. The model is within 10 meV of the unified fit up to 10¹⁹ cm⁻³ and
32 meV (n-type) or 15 meV (p-type) below it at 10²⁰ cm⁻³; with incomplete ionisation it is lower still (54 meV for
n-type at 10²⁰ cm⁻³). The consequence is that J01 of a heavy n⁺ emitter with Schenk and Fermi–Dirac statistics is about
one third of the value with Boltzmann statistics and PC3S's narrowing, and close to the value with Fermi–Dirac
statistics and PC3S's narrowing (notebook 9, section 5).

## Inputs

| field | meaning | typical value (300 K) |
|---|---|---|
| `statistics` | `"Boltzmann"` (default) or `"Fermi-Dirac"` | |
| `ionization` | `"full"` (default), `"incomplete"`, or `"altermatt2006"` with `donor` and `acceptor` ({doc}`temperature`) | |
| `nc`, `nv` | effective densities of states at the device temperature, cm⁻³ (either option) | 2.86 × 10¹⁹, 3.10 × 10¹⁹ (Green 1990) |
| `ed`, `ea` | dopant levels, eV | 0.045 (phosphorus), 0.045 (boron) |
| `gd`, `ga` | degeneracy factors | 2, 4 |
| `bgn` | `"PC3S"` (default) or `"Schenk"` | |

`bgn` needs no further input and is meant for `statistics="Fermi-Dirac"`. The other fields have no defaults: picaflor-s refuses an option whose inputs are missing. The typical values are quoted, not
built in; N_c and N_v are not scaled with `temperature_c` (`with_temperature(T, dos=...)` converts them,
{doc}`temperature`).

## Effect

On a planar erfc emitter with a 2 × 10²⁰ cm⁻³ surface concentration (illustrative; Bipolar, dark, 0.6 V), the
recombination current changes by −65 % with Fermi–Dirac statistics, −65 % with incomplete ionisation and −70 % with
both. An independent 1D drift–diffusion solver gives the same changes within 0.1 % of each change (picaflor-s 2.1). Notebook 9 lists J01 and the sheet resistance of the TOPCon tail with each combination.

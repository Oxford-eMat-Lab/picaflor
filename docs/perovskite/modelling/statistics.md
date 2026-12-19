# Statistics

## Electrons and holes

`PVKStackDevice.statistics` sets the statistics of electrons and holes in all three layers:

| value | density | use |
|---|---|---|
| `"boltzmann"` (default) | n = N_c e^η | non-degenerate layers ({ref}`LP4 <limit-lp4>`) |
| `"fermi-dirac"` | n = N_c F₁/₂(η) | degenerate layers |
| `"fermi-dirac-bednarczyk"` | n = N_c F₁/₂(η) by Bednarczyk's approximation | comparisons with ChargeTransport.jl |

with η = (ψ − φ_n − E_c)/V_T for electrons and (φ_p − ψ + E_v)/V_T for holes, and F₁/₂ the normalised Fermi–Dirac
integral

$$F_{1/2}(\eta) = \frac{2}{\sqrt{\pi}}\int_0^\infty \frac{t^{1/2}}{1 + e^{t - \eta}}\,dt$$

({ref}`Sze and Ng 2007 <ref-sze2007>`, chapter 1). The vacancies are not affected (their statistics are on
{doc}`equations`).

## The integral F₁/₂

{mod}`picaflor.pvk.fermi` evaluates F₁/₂ in four pieces: the series Σ (−1)^{k+1} e^{kη}/k^{3/2} for η ≤ −4; Chebyshev
interpolants of degree 48 on [−4, 0], [0, 6], [6, 20] and [20, 60], made at the first use from adaptive quadrature at
the Chebyshev points; and the Sommerfeld expansion above 60. Its derivative F₋₁/₂ comes from the same pieces (term by
term, the Chebyshev derivative). The inverse is Newton's method on ln F from the approximation of
{ref}`Joyce and Dixon <ref-pvk-joyce1977>` below y = 8 and the degenerate limit above, each entry iterated until its step
is below 10⁻¹⁴ of max(1, |η|). F₁/₂ agrees with the quadrature to 1.4 × 10⁻¹⁴ and the inverse to 4.9 × 10⁻¹⁶. The
Bednarczyk form ({ref}`Bednarczyk and Bednarczyk 1978 <ref-pvk-bednarczyk1978>`) is

$$F_{1/2}(\eta) \approx \left[\tfrac{3}{4}\sqrt{\pi}\,a^{-3/8} + e^{-\eta}\right]^{-1},\qquad
a = \eta^4 + 33.6\,\eta\,\bigl(1 - 0.68\,e^{-0.17(\eta + 1)^2}\bigr) + 50.$$

## The equations with Fermi–Dirac statistics

With l = ln(n/N) the unknown, the excess chemical potential is μ = η − l, with dμ/dl = F₁/₂(η)/F₋₁/₂(η) − 1 (0 for
Boltzmann statistics). The equations change in these places:

- fluxes: B(Δψ/V_T − Δμ_n) for electrons and B(Δψ/V_T + Δμ_p) for holes ({doc}`discretisation`);
- recombination: np − n_i² γ_n γ_p in every term, γ = e^{−μ};
- the densities of flat transport layers, the metals' majority densities and the potential of an ohmic contact by F₁/₂;
- the shared interface nodes at equal quasi-Fermi levels, η_E = η_P − (E_c,E − E_c,P)/V_T;
- the skins' J₀ with the majority density by F₁/₂ and the minority's equilibrium density smaller by γ of a degenerate
  majority; the loss J₀(np/(n_i²γ_nγ_p) − 1) ({doc}`transport_layers`).

The compiled assembly evaluates F₁/₂, F₋₁/₂ and the inverse per node by the same pieces.

## Effect

On the TiO2 set, whose transport layers are degenerate near the open-circuit voltage (n/N_c 0.44 in the TiO2,
p/N_v 1.16 in the spiro-OMeTAD at 1.15 V), Fermi–Dirac statistics lower the stabilised V_oc by 2.03 mV against Boltzmann
statistics; with Boltzmann skins on Fermi–Dirac layers V_oc was 1.33 mV low against ChargeTransport.jl, the reason the
skins carry γ. In the non-degenerate limit (every N_c, N_v of the triple-cation set times 100) Fermi–Dirac and
Boltzmann statistics agree within 0.00044 mV of V_oc.

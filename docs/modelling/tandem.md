(tandem-model)=
# Two-terminal tandem

Example notebook 15 uses this model ({doc}`../tutorials/index`).

Version 2.1 adds a two-terminal tandem: a lumped top cell over a picaflor bottom cell ({mod}`picaflor.tandem`). It
follows Quokka3's tandem model ({ref}`Fell et al. 2017 <ref-fell2017>`; Quokka3 Modelling Guide, "Tandem modeling" and
"Tandem: top cell luminescence").

## Top cell

The top cell (`TopCell`) is defined by its optics and a junction law.

| input | meaning |
|---|---|
| `absorptance` | A_gen(λ): the fraction of the incident light absorbed in the top cell's active layer, ((λ nm, A), ...) |
| `reflectance`, `parasitic` | R_ext(λ) and A_ext(λ): light reflected, and absorbed in the top cell's other layers |
| `j01`, `j02`, `n1` | J01 (with ideality n1) and J02 (ideality 2), A/cm² |
| `rs`, `rsh` | series and shunt resistance, Ω·cm² |
| `eg`, `n_index`, `eta_ext` | band gap (eV), refractive index and external radiative efficiency: J01 from the radiative limit |
| `jsc` | the top cell's Jsc, if not computed from A_gen |

The tables are linear in λ and 0 outside their range. The junction law is

$$J = J_\mathrm{sc} - J_{01}\left(e^{V_j/(n_1V_t)} - 1\right) - J_{02}\left(e^{V_j/2V_t} - 1\right) - \frac{V_j}{R_\mathrm{sh}},\qquad
V_j = V + J R_s,$$

with J_sc = q Σ Φ_bin A_gen(λ_bin) over the bottom device's spectrum table.

## Radiative recombination and luminescent coupling

The top cell's radiative recombination follows from its absorptance by detailed balance:

$$J_{01,r,\mathrm{mf}} = q\,\frac{2\pi}{h^3c^2}\int E^2 A_\mathrm{gen}(E)\,e^{-E/kT}\,dE,\qquad J_{01,r} = f_g\,J_{01,r,\mathrm{mf}},\qquad
f_g = 1 + n^2.$$

A fraction η_lc = (f_g − 1)/f_g of it leaves through the top cell's rear. With luminescent coupling on, this current
η_lc·J01,r(e^{V_j/V_t} − 1) is collected by the bottom cell (quantum efficiency 1 there, as Quokka3 assumes). With
`eta_ext` given, J01 = J01,SQ,mf·(1/(1 − η_lc) + (1 − η_ext)/η_ext), with the radiative limit of a step at E_g,
J01,SQ,mf = q(2π/(h³c²))·kT·e^{−E_g/kT}·(E_g² + 2kT·E_g + 2(kT)²).

## Bottom cell and series connection

The bottom cell is the picaflor device under T_ext = 1 − R_ext − A_ext − A_gen: the spectrum table's filter column is
multiplied by T_ext (front light only). Its J–V comes from a contact-mode sweep from 0 V to its Voc + 30 mV.

At each current J, the tandem's voltage is

$$V(J) = V_\mathrm{top}(J) + V_\mathrm{bottom}(J - J_\mathrm{lc}(J)),$$

with V_bottom from monotone (PCHIP) interpolation of the bottom table. Voc = V(0), Jsc is the zero of V(J), and Pmax
the maximum of J·V(J). The efficiency uses the device's unfiltered incident power.

A top cell that limits the current and has no shunt reaches its saturation current J_ph + J01 + J02 within a part in
10¹² at a junction voltage of about −0.2 V, while the tandem's short circuit lies near −V_bottom on its junction: there
V(J) is vertical to the last digit of a double and has no zero in J. The curve is then taken with the top junction
voltage u as the variable ({func}`~picaflor.tandem.figures_by_junction`):

$$J(u) = J_\mathrm{top}(u),\quad J_\mathrm{lc}(u) = \eta_\mathrm{lc} J_{01,r}\,\mathrm{expm1}(u/V_t),\quad
V(u) = u - J(u) R_s + V_\mathrm{bottom}\big(J(u) - J_\mathrm{lc}(u)\big),$$

which rises with u; u_oc from J(u_oc) = 0, u_sc from V(u_sc) = 0, Jsc = J(u_sc), Pmax the maximum of J(u)·V(u) on
[u_sc, u_oc]. `Tandem.light_iv` uses it only where the search in J finds no zero, so every tandem that had a Jsc keeps
it bit for bit.

## Validation

- The series combination of two closed-form diode curves equals their sum to round-off; with the bottom as a 1 mV
  table, Voc, Jsc and Pmax agree to 2 × 10⁻¹⁰.
- The luminescent-coupling bookkeeping (the bottom's extra current, f_g(1 − η_lc) = 1, the radiative split) holds
  to 4 × 10⁻¹⁶; the radiative integral of a step equals its closed form to 6 × 10⁻¹¹ (1.5–1.9 eV).
- The bottom cell under the filter column equals picaflor under a spectrum filtered by hand to 4 × 10⁻¹⁶ (PERC 2D,
  TOPCon 2D), and the tandem without coupling equals the series combination built from that table and the top
  cell's closed form to 9 × 10⁻¹⁶ V wherever the bottom table covers the current. At a bottom-limited Jsc the bottom
  voltage comes from the extrapolated table, where a 4 × 10⁻¹⁶ difference in the table gives 10⁻⁸ V, half the
  extrapolation's own first-order error.
- No coupling equals η_lc = 0 bit for bit, and a clear top cell leaves the bottom cell unchanged bit for bit.
- A shunt-free top cell that limits the current: Voc, Jsc, Pmax and FF equal those of the same tandem with
  R_sh = 10¹² Ω cm² (solved in J) within 1.4 × 10⁻¹⁰; Pmax is never below the largest J·V of 4001 equal steps of u and
  within 3.6 × 10⁻⁷ of it; the last row of the curve lies at V = 0 within 10⁻⁹ V with J = Jsc.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L23 <limit-l23>`.

- Two terminals, steady state. No three-terminal tandems, no lateral conductance between the subcells, no junction
  resistivity.
- The top cell is lumped (a two-diode law); its J–V does not depend on the bottom cell.
- The luminescent current is collected with quantum efficiency 1 and adds no generation profile to the bottom cell.
- The bottom cell's table starts at 0 V: beyond its current at 0 V, its voltage is extrapolated linearly from the
  table's first two points (a bottom-limited Jsc is approximate). The engine solves the cell below 0 V
  ({doc}`reverse_bias`), but the table's interpolation needs a current that falls strictly with the voltage, which a
  reverse branch without a shunt does not give.
- The filter applies to front light only.

# Injection-dependent skins

PC3D's surface recombination law ({doc}`boundaries`) has three constant parameters:

$$R_s = \frac{J_{01}}{q}\left(e^{V_\mathrm{loc}/V_t} - 1\right) + \frac{J_{02}}{q}\left(e^{V_\mathrm{loc}/2V_t} - 1\right)
+ \frac{G_\mathrm{sh}V_\mathrm{loc}}{q},\qquad V_\mathrm{loc} = V_t\ln\frac{np}{n_i^2}.$$

Real surfaces are not constant. A diffused emitter's J0 changes with the operating point as its space-charge region
and surface charge respond. A passivated undiffused surface recombines through interface states, with a recombination
velocity that depends on injection. In Quokka3's terms ({ref}`Fell et al. 2017 <ref-fell2017>`), such a "skin" is
described by a J0(V), a J0(Δn) or an S_eff(Δn).

picaflor 1.0 adds two opt-in laws ({mod}`picaflor.skins`), set per face in {class}`~picaflor.physics.Physics`:

| switch | meaning |
|---|---|
| `skin_j0_front`, `skin_j0_rear` | a table ((x, F), ...): the J01 of the selected nodes of that face is multiplied by F(x) |
| `skin_j0_x` | `"dn"`: x = Δn at the skin (cm⁻³), F linear in ln Δn; `"v"`: x = the local splitting V_loc (V), F linear in V |
| `skin_j0_apply` | `"passivated"` (default): nodes without a contact; `"all"`: every node of the face |
| `skin_srh_front`, `skin_srh_rear` | (S_n0, S_p0) in cm/s: mid-gap surface SRH added on the selected nodes |
| `skin_charge_front`, `skin_charge_rear` | Q_f in cm⁻² (signed, units of q): a fixed charge over the surface SRH of that face ({ref}`skin-fixed-charge`) |

A face with neither law runs PC3D's law unchanged.

## Injection-dependent J0

At a selected node with excess density Γ, the J01 term becomes

$$\frac{J_{01}\,F(x)}{q}\left(e^{V_\mathrm{loc}/V_t} - 1\right),\qquad
x = \begin{cases}\ln\Gamma & \texttt{skin\_j0\_x = "dn"}\\ V_\mathrm{loc} & \texttt{skin\_j0\_x = "v"}\end{cases}$$

F is interpolated linearly in x between the table rows and held constant beyond its ends. The table is therefore
relative: the region's J01 is the reference, and F scales it. To use absolute J0 values J0(x), set the region's J01 to
a reference J0_ref and give F = J0(x)/J0_ref. J02 and Gsh are not scaled.

The solver's surface Jacobian needs dR_s/dΓ. picaflor adds

$$\frac{\partial}{\partial\Gamma}\left[\frac{J_{01}(F-1)}{q}\left(e^{V_\mathrm{loc}/V_t}-1\right)\right]
= \frac{J_{01}}{q}\left[(F-1)\frac{e^{V_\mathrm{loc}/V_t}}{V_t}\frac{dV_\mathrm{loc}}{d\Gamma} + \frac{dF}{dx}\frac{dx}{d\Gamma}\left(e^{V_\mathrm{loc}/V_t}-1\right)\right]$$

to PC3D's derivative, with dV_loc/dΓ = Vt(p + n)/(pn), and dx/dΓ = 1/Γ ("dn") or dV_loc/dΓ ("v"). dF/dx is the
table's slope inside its range and 0 outside it.

The reference density in e^{V_loc/V_t} = np/n_i² is the one the J01 law uses: PC3D's n_i by default, the local n_i,eff
with band-gap narrowing, or the constant `skin_nieff` ({doc}`silicon_models`).

### J0(V) from PC3S

PC3S, the picaflor-s add-on, solves the textured near-surface region itself ({doc}`pc3s`). Its *Recombination* macro fits
J01, J02 and Gsh through dark solves at 0.3, 0.5 and 0.7 V. {func}`picaflor_s.coupling.j0_table` runs the same dark solves
(in the macro's contact mode) at any voltages and returns

$$J_0(V) = \frac{J_\mathrm{rec}(V)}{e^{V/V_t} - 1},$$

with the rows ((V, J0(V)/J0_ref), ...) ready for `skin_j0_front` or `skin_j0_rear` with `skin_j0_x="v"`, and J0_ref
(by default J0 at the highest voltage) for the region's J01:

```python
from picaflor_s.coupling import j0_table

tab = j0_table(pc3s_device, voltages=(0.5, 0.6, 0.65, 0.7))
phys = Physics.modern(skin_j0_front=tab["rows"], skin_j0_x="v")
# and set the J01 of the passivated front regions to 1e15 * tab["j0_ref"] (fA/cm²)
```

The PC3S voltage is the splitting across the simulated box, the analogue of the local splitting picaflor uses for x.

## Surface SRH

`skin_srh_front = (S_n0, S_p0)` adds Shockley–Read–Hall recombination through mid-gap interface states
({ref}`Aberle 2000 <ref-aberle2000>`):

$$R_\mathrm{SRH,s} = \frac{np - n_{i,\mathrm{eff}}^2}{\dfrac{n + n_{i,\mathrm{eff}}}{S_{p0}} + \dfrac{p + n_{i,\mathrm{eff}}}{S_{n0}}}$$

(cm⁻² s⁻¹), with n, p the densities at the bulk edge of the surface node. This is the undiffused-surface law of
Brendel's conductive-boundary model ({doc}`boundaries`). It depends on injection by construction: its effective
velocity S_eff = R/Δn varies between low-injection and high-injection limits set by S_n0, S_p0 and the doping. It is
added to PC3D's law; set the region's J01 to 0 to use it alone. Its Γ-derivative goes into the Jacobian analytically.

(skin-fixed-charge)=
## Fixed charge

Example notebook 12 uses this model ({doc}`../tutorials/index`).

`Physics.skin_charge_front`, `skin_charge_rear` = Q_f (cm⁻², signed, in units of q) put a fixed charge in the
dielectric over the surface SRH of that face (`skin_srh_*` must be set): a charged passivation layer such as AlOₓ
(negative) or SiNₓ (positive). The charge bends the bands under the surface, and the surface SRH sees the densities
at the surface of that space-charge region rather than at the bulk edge. picaflor's bulk stays quasi-neutral up to the
surface node; the space-charge region is lumped into the law, in quasi-equilibrium (flat quasi-Fermi levels across
it), as in the algorithm of {ref}`Girisch et al. 1988 <ref-girisch1988>` used by
{ref}`Aberle et al. 1992 <ref-aberle1992>`. With p, n the bulk-edge densities of the node and u = ψ_s/V_t the band
bending, Gauss's law

$$Q_f = \operatorname{sign}(u)\sqrt{\frac{2\varepsilon V_t}{q}}\sqrt{p\,(e^{-u} + u - 1) + n\,(e^{u} - u - 1)}$$

gives u at every node (Newton's method, safeguarded), and

$$R_\mathrm{SRH,s} = \frac{np - n_{i,\mathrm{eff}}^2}{\dfrac{n e^{u} + n_{i,\mathrm{eff}}}{S_{p0}} + \dfrac{p e^{-u} + n_{i,\mathrm{eff}}}{S_{n0}}}.$$

ε = ε_r ε_0 with `skin_charge_eps_r` = 11.9. Q_f = 0 is the mid-gap law above, unchanged. The derivative includes the
change of u with Γ (implicit function theorem). The fixed charge acts on the surface SRH only: it does not change
the J01 law of the face, and there is no interface-trap charge or trap distribution.

The law agrees with an independent drift–diffusion solution of the space-charge region (p- and n-type 10¹⁶ cm⁻³,
|Q_f| up to 3 × 10¹² cm⁻², S up to 1000 cm/s, Δn 10¹²–10¹⁶ cm⁻³) to 3.5 × 10⁻⁴, and with picaflor-s's planar solves to
1.1 % for |Q_f| ≤ 10¹¹ cm⁻². For stronger charge picaflor-s's surface node does not resolve the accumulation or inversion
layer (its S_eff changes by tens of per cent with the node spacing), so picaflor-s is no reference there.

(skin-vertical-resistance)=
## Vertical resistance between bulk and skin

Example notebook 13 uses this model ({doc}`../tutorials/index`).

`Physics.skin_rv_front`, `skin_rv_rear` = ρ_v (Ω·cm²) put a resistance between the bulk edge and the skin at
every node whose skin conducts (sheet conductance σ ≠ 0), contacted or not: a tunnel oxide under a poly-Si layer, a
resistive interlayer. It is Quokka3's vertical skin resistivity, ρ_skin = (φ_skin − φ_maj,bulk)/J. Each skin node then
has its own potential φ_s for the skin's majority carrier (holes where σ > 0, electrons where σ < 0), and with
g_v = 1/ρ_v the skin balances, node by node,

$$q\,\mathrm{Lat}(\phi_s) + g_v\,(\phi_c - \phi_s) + g_c\,(V - \phi_s) = 0,$$

with Lat PC3D's lateral flow-in on the skin's conductances (the same stencil, now acting on φ_s), φ_c the carrier's
quasi-Fermi level at the bulk edge and g_c the node's contact conductance (with `contact_rv_*` in series; 0 for the
polarity PC3D disconnects in Voc mode). The bulk edge receives g_v(φ_s − φ_c) in place of PC3D's lateral and contact
terms. The skin system is linear: one sparse factorisation per face and carrier ({mod}`picaflor.skinrv`), solved for
δ = φ_s − φ_c so that no absolute potentials cancel.

- **1D**: no lateral current, so ρ_v acts only under a contact, in series with it; it is the same as `contact_rv_*`.
- **Contacts**: the contact term sits on the skin side. Under a contact, ρ_v covers the whole node, where
  `contact_rv_*` covers the contacted area; the two coincide at full coverage. MIS and MS contacts cannot be combined
  with ρ_v on the same face.
- **Voc mode**: the contacts of the disconnected polarity float at the skin potential, and Voc takes φ_s there; the
  kept polarity keeps PC3D's bulk-edge convention.
- **Losses**: the vertical loss g_v(φ_c − φ_s)² is resistance of the face; the lateral transport and the contact
  losses use φ_s.
- **Numerics**: the Jacobians take the derivative of the vertical inflow, g_v(g_v A⁻¹ − I) with A the skin matrix,
  probed on PC3D's 3×3 neighbour pattern (nine solves, row sums exact). On IBC 3D (Resolution 20, ρ_v = 2 mΩ·cm²)
  a solve takes about 15 times longer than without ρ_v (19 s against 1.2 s at 0.55 V): the Newton stage's GMRES
  needs more iterations. On TOPCon 2D a light I–V takes 20 % longer.

On TOPCon 2D (60 Ω/sq rear poly-Si, fingers at 0.65 mm), ρ_v of 1–100 mΩ·cm² lowers J(0.55 V) by 1.15–1.6 times the
lumped estimate (dJ/dV)·ρ_v·J; the excess falls with ρ_v as the current spreads more evenly over the oxide.

## Validation

- A constant table (F ≡ 1), in Δn and in V, applied to passivated nodes or to all, gives results bit-identical to
  PC3D's law on the golden cases.
- In 1D, against the independent finite-volume solver with the same skin laws (a J0(Δn) table, a J0(V) table and
  the SRH law), the Mz-extrapolated results agree to 5 × 10⁻¹².
- The PC3S route reproduces PC3S's *Recombination* macro currents bit for bit. The resulting skin law equals
  J0_ref·F(V)·(e^{V/V_t} − 1) to 10⁻¹² in a picaflor cell.
- **Vertical resistance**: ρ_v = 0 is PC3D bit for bit; 1D ρ_v equals `contact_rv` bit for bit; a
  laterally uniform 2D cell gives the same results as `contact_rv` to 8 × 10⁻¹⁴; ρ_v → 0 is linear to 10⁻⁴. The skin
  solve equals an independent dense solve of the same equations to 2 × 10⁻¹⁵ (Kirchhoff 2 × 10⁻¹⁴), and the 1D cell
  agrees with the independent finite-volume solver to 2 × 10⁻⁸ (Voc 4 × 10⁻¹⁰ mV).
- **Fixed charge**: Q_f = 0 is the mid-gap law bit for bit; the law against an independent
  space-charge solution 3.5 × 10⁻⁴, against picaflor-s (|Q_f| ≤ 10¹¹ cm⁻²) 1.1 %; a 1D cell against the independent
  finite-volume solver with the law 4 × 10⁻¹² (Jsc, Voc, Γ at Voc; Mz-extrapolated).
- Against Quokka3 3.1.2 (free core): a PERC cell with a J0(V) table on its passivated rear agrees within
  0.02 mV in Voc and 0.003 % absolute in FF, and a sweep of the table's strength tracks Quokka3's change to 1 % (Voc,
  FF) and 7 % (Jsc, whose change is only 0.003 mA/cm²).

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L16 <limit-l16>`.

- One table per face, applied to the selected nodes of that face; different regions of one face cannot have
  different tables (combine regions' J01 values with one relative table).
- J02 and Gsh stay constant.
- ρ_v: one value per face, the same for every skin node of the face; not with MIS or MS contacts on that face.
- The SRH law is mid-gap with one level. **New in 2.1:** a fixed charge Q_f over it ({ref}`skin-fixed-charge`), in
  quasi-equilibrium, Boltzmann statistics, one value per face; no interface-trap charge, and it does not act on a
  diffused skin's J01 (model a charged emitter through PC3S or a J0 table).

# MIS and Schottky contacts, vertical resistance, resistive metal

PC3D's contacts are ohmic ({doc}`boundaries`). At a contacted node, the carrier the contact collects flows into the
metal at a rate proportional to the quasi-Fermi-level difference:

$$T_p = G_{c,p}\,(V_p - \phi_p),\qquad T_n = G_{c,n}\,(V_n - \phi_n),$$

with G_c = 1/ρc. Two common contacts are not ohmic:

- **MIS and tunnel-oxide contacts** (Al/AlOx/Si, SiO₂/poly-Si passivating contacts, thin-oxide Schottky contacts).
  Majority carriers cross a barrier by thermionic emission, attenuated by tunnelling through the insulator. Their I–V
  is exponential, and a high barrier or a thick oxide limits the current: the cell's I–V turns S-shaped.
- **Metal–semiconductor (Schottky) contacts**: metal directly on silicon. The collected carriers cross the barrier
  φ_B by thermionic emission, without an insulator; the other carriers cross the complementary barrier E_g − φ_B into
  the same metal, so a low barrier for one carrier is a recombination path for the other.
- **Resistance across the skin** between the bulk edge and the metal: the vertical path through a diffused layer, a
  poly-Si layer or a resistive interlayer. PC3D has no resistance across a surface layer; ρc is the only resistance
  between metal and bulk.

picaflor 1.0 adds both ({mod}`picaflor.contacts`), per face, in {class}`~picaflor.physics.Physics`:

| switch | meaning |
|---|---|
| `mis_front`, `mis_rear` | (φ_B in eV, P_t, A* in A/(cm²K²), ρ_par in Ω·cm², 0 = none): an MIS element at every contact node of the face |
| `contact_rv_front`, `contact_rv_rear` | ρ_v in Ω·cm²: a vertical resistance in series under every contact of the face |
| `ms_front`, `ms_rear` | (φ_B in eV, A*_maj, A*_min in A/(cm²K²)): a metal–semiconductor contact at every contact of the face |
| `ms_image_front`, `ms_image_rear` | (N in cm⁻³, ψ_bi in V[, ε_r]): image-force lowering of that barrier |

## The contact element

At a contacted node, let u be the quasi-Fermi-level difference **in the extraction direction**: u = φp − Vp for holes
and u = Vn − φn for electrons. The element puts the MIS junction in series with the contact and vertical resistances:

$$M(x) = J_s\left(e^{x/V_t} - 1\right) + \frac{x}{\rho_\mathrm{par}},\qquad
u = (\rho_c + \rho_v)\,M(x) + x,$$

where x is the part of u across the MIS junction. The saturation current is

$$J_s = A^*\,T^2\,P_t\,\exp\!\left(-\frac{\phi_B}{kT}\right),$$

thermionic emission over a barrier φ_B with a tunnelling probability P_t through the insulator
({ref}`Card and Rhoderick 1971 <ref-card1971>`). A* is the effective Richardson constant: 112 A/(cm² K²) for electrons
and 32 A/(cm² K²) for holes in silicon. The optional parallel ohmic conductance 1/ρ_par represents pinholes or local
breakthrough. ρc is the face's contact resistivity (from the region's `contact` value).

The current density that leaves through the contact is M(x). At a node covering only part of a contact (an edge node),
it is scaled by the node's contact coverage f = G_c,node·ρc. In the flux balance it replaces PC3D's terms: the hole
term becomes −f·M(x(−Δ)) and the electron term f·M(x(Δ)), with Δ = V_contact − φ.

For a given u, the equation u = (ρc + ρv)·M(x) + x is solved for x at every node by a bracketed Newton iteration
started from its asymptotic solution, using expm1 to avoid cancellation at small x. Its slope,

$$\frac{dT}{du} = \frac{f\,M'(x)}{1 + (\rho_c + \rho_v)\,M'(x)},\qquad M'(x) = \frac{J_s}{V_t}e^{x/V_t} + \frac{1}{\rho_\mathrm{par}},$$

replaces G_c in the surface Jacobian.

**Limits of the element.**
- For a low barrier (φ_B ≲ −0.1 eV in practice), J_s is huge, x → 0 and the element reduces to the ohmic contact,
  with ρc + ρv.
- In forward extraction the current grows exponentially with x.
- In the blocking direction it saturates at −J_s: when J_s is comparable to the current a contact must carry, the cell
  becomes current-limited and its I–V S-shaped.

**Without an MIS element**, `contact_rv_*` alone gives a linear contact with resistance ρc + ρv:
T = f·u/(ρc + ρv). A vertical resistance ρv is equivalent to raising ρc by ρv. This is exact in 1D, and in 2D/3D
contact-mode solves (see Voc mode below).

## Metal–semiconductor (Schottky) contacts

Example notebook 13 uses this model ({doc}`../tutorials/index`).

`ms_front`, `ms_rear` = (φ_B, A*_maj, A*_min) put a metal–semiconductor contact at every contact of the face, as
Quokka3's MS contact defines it: thermionic emission over the barrier, no insulator, and the two barriers adding up to
the band gap (Φ_B,el + Φ_B,hol = E_g).

**Collected carriers.** φ_B is the barrier of the carriers the contact collects (holes at a hole contact, electrons at
an electron contact). Their path is the element above with P_t = 1 and no parallel path, in series with ρc + ρv:
`ms = (φ_B, A*, 0)` is the same contact as `mis = (φ_B, 1, A*, 0)`, bit for bit.

**Image-force lowering** (`ms_image_*` = (N, ψ_bi[, ε_r]), ε_r = 11.9 by default). The field of the depletion region
and the carrier's image charge in the metal lower the barrier by Δφ, which depends on the voltage x across the barrier
({ref}`Sze and Ng 2007 <ref-sze2007>`, §3.2.3 and §3.2.4):

$$J_s(x) = A^*T^2\exp\!\left(-\frac{\phi_B - \Delta\phi(x)}{kT}
ight),\qquad
\Delta\phi = \sqrt{\frac{q\,E_m}{4\pi\varepsilon_s}},\qquad
E_m = \sqrt{\frac{2qN\,\max(\psi_\mathrm{bi} - x - kT/q,\ 0)}{\varepsilon_s}},$$

with ε_s = ε_r ε₀. The lowering falls in forward extraction and grows in the blocking direction, so the blocked current
no longer saturates at −J_s. N is the doping next to the contact and ψ_bi its band bending at equilibrium:
qψ_bi = φ_B − (E_F − E_v) for holes, φ_B − (E_c − E_F) for electrons. Both are inputs (picaflor has no N_C, N_V model to
derive ψ_bi from). Quokka3's MS contact has no lowering term.

**Minority path** (A*_min > 0). At the contacts of the wafer's majority polarity (hole contacts on a p-type wafer,
electron contacts on an n-type one), the minority carriers cross the barrier E_g − φ_B into the same metal:

$$J_\mathrm{min} = f\,A^*_\mathrm{min}T^2\exp\!\left(-\frac{E_g - \phi_B}{kT}
ight)\left(e^{u_\mathrm{min}/V_t} - 1
ight),$$

with u_min the minority carriers' quasi-Fermi-level difference to the metal of that contact (V_p − φ_n for electrons
at a hole contact, φ_p − V_n for holes at an electron contact) and E_g Pässler's E_g(T)
({ref}`Pässler 2002 <ref-passler2002>`). It is a term in the minority-carrier balance of the node, so it acts
as recombination at the contact: R_tot includes it (J_terminal = q(G_tot − R_tot) holds), and the loss analysis counts
it as recombination at that face, with power J_min·u_min. The barrier for the minority carriers is not lowered. At the
contacts of the other polarity the minority path is off: there the node's "minority" density is the wafer's majority
density, and the lumped skin between them stands in for the carriers on the metal side.

**Open circuit.** PC3D's Voc mode disconnects the contacts of one polarity and keeps the others (the wafer's majority
polarity). With a minority path the kept contacts carry current, so Voc is the quasi-Fermi level of the disconnected
carriers minus the metal potential of the kept contacts (without a minority path: minus the kept carriers'
quasi-Fermi level, as PC3D). In 1D, the open-circuit Voc equals the zero of the contact-mode current to
10⁻¹⁰ mV.

A low barrier for the collected carriers is a high one for the minority carriers, and the reverse. In the 1D
TOPCon-like test cell (n-type, 1e15 cm⁻³, the rear electron contact metal on silicon), φ_B = 0.25 eV with A*_min = 32
lowers Voc to 0.552 V (0.713 V without the minority path): the contact limits Voc. There the contact is
already a near-perfect sink for holes (J0 ≈ 6 × 10⁻⁹ A/cm²), so Voc is set by the transport of holes to the rear and
changes by less than 1 mV when φ_B moves by 50 meV.

## Numerical treatment

- **Saturated contacts.** With ρ_par = 0, deep in the blocking direction the element's slope underflows to exactly
  0. In a Voc solve, the contact that remains is then the only anchor of the absolute potential, and the surface
  Jacobian becomes singular. The solvers therefore use the slope floored at 10⁻⁶ times the element's slope at u = 0,
  f·M′(0)/(1 + (ρc + ρv)M′(0)). The floor acts only beyond about 14 Vt into saturation and never exceeds the
  series-limited forward slope. It changes the Newton direction, never the residual, so converged solutions are
  unchanged.
- **Step limit.** With a contact law active, the 1D solver's surface Newton limits each Ψ step to 10 Vt
  (`solver1d.PSI_STEP_CAP`), as circuit simulators limit junction voltages. Without it, the first step can throw Ψ deep
  into the saturated branch, and the outer iteration then needs hundreds of iterations to walk back.
- **Very high barriers in 1D Voc solves.** Above about φ_B = 0.68 eV (J_s/Vt < 10⁻³ S/cm² with P_t = 1), the absolute
  potential in a 1D Voc solve is anchored so weakly that its round-off noise exceeds the outer tolerance. The solve then
  runs to its iteration limit and reports `converged = False`, although Voc, a difference of quasi-Fermi levels, is
  right to 10⁻¹⁶. Voc does not depend on the element in 1D (no current crosses the remaining contact).
- **Voc mode in 2D and 3D.** PC3D's Voc mode multiplies the sheet conductance of contacted nodes by (1 + G_c·A_eff),
  a lateral shortcut for current along the metal ({ref}`Voc mode <voc-mode>`). That shortcut keeps PC3D's G_c; the
  contact laws act only on the contact terms.
- **Iteration cap.** Strongly non-linear contacts may need more than PC3D's 30 outer iterations:
  `Simulation(dev, max_iterations=100)`.

## Losses

The free-energy loss analysis ({doc}`fela`) counts the power dissipated in a contact as current × drop. PC3D writes
this as G_c·Δ², which assumes the ohmic law. With a contact law, picaflor uses the law's own current: T(Δ)·Δ, summed over
the contact nodes. The power lost in the MIS junction, in ρc and in ρv is then the contact-resistance loss of the
face, and the energy balance (generation − losses − output) closes as well as for PC3D's ohmic contacts.

## Validation

- **Ohmic limit.** φ_B = −0.3 eV with P_t = 1 equals a constant-ρc contact to 8 × 10⁻¹² (PERC 2D),
  3 × 10⁻¹² (PERC 3D with point contacts) and 6 × 10⁻¹³ (1D). The approach to the limit is monotonic.
- **Vertical resistance.** ρv = 0.5 mΩ·cm² equals ρc raised by 0.5 mΩ·cm² to 1.6 × 10⁻¹⁴ in 1D, and to 10⁻¹³ in 2D
  contact-mode solves.
- **Element.** The node element equals its closed form to 2.5 × 10⁻¹⁶ (200 points × 6 elements), and its slope equals
  a central difference to 10⁻⁷.
- **Independent 1D solver.** A TOPCon-like cell with an MIS rear electron contact (φ_B = 0.45 eV) agrees with the
  independent finite-volume solver with the same element to ≤ 6 × 10⁻⁸ on the Mz-extrapolated limit. At a high
  barrier (0.62 eV, S-shaped I–V), the voltage at half of Jsc agrees within 0.02 mV.
- **Schottky contacts**. MS with P_t = 1 equals MIS bit for bit (1D cell, TOPCon 2D light I–V
  with both numerics). Δφ, J_s(x), the element and its slope equal the formulas coded independently from Sze and Ng to
  3 × 10⁻¹⁴, and the element solve equals brentq to 10⁻¹⁴. Against the independent 1D finite-volume solver with the
  same law: currents and R_tot to ≤ 2 × 10⁻⁸, the voltage at half of Jsc of an S-shaped I–V (φ_B 0.62 eV with image force) and
  the contact-limited Voc to ≤ 10⁻⁶ mV; a barrier sweep and an image-force sweep track it to 3 × 10⁻⁸ of each change.
- **Regression tests** cover the saturated Voc solve (φ_B 0.45–0.80 eV) and the energy balance of the loss analysis
  with MIS and ρv contacts.

## Limits

Numbered in the register of {doc}`../limits`: {ref}`L17 <limit-l17>`, {ref}`L18 <limit-l18>`, {ref}`L19 <limit-l19>`.

- The element sits **at the contacts**, between the skin and the metal. It does not act on non-contacted skins: a
  passivating contact that collects over the whole rear must be described as a full-area contact (see
  {doc}`../user_guide/architectures`), and a tunnel oxide under a non-contacted poly-Si layer is not modelled.
- One element per face, the same at every contact node of the face; MIS and MS cannot both be set on one face.
- MIS: no minority-carrier tunnelling, interface-state charging or Fermi-level pinning; a two-terminal law for the
  collected carrier.
- MS: the minority path only at contacts of the wafer's majority polarity, without image-force lowering; ψ_bi and N
  are inputs; the band gap in the minority barrier is the unnarrowed E_g(T).
- A minority path on small contacts is a near-point sink: the lateral Fourier series needs more harmonics there than
  the Auto resolution gives. In the TOPCon 2D example (φ_B = 0.25 eV on the 3 % rear fingers) the current at 0.55 V
  rises by 2 % from Auto to 80 harmonics, and the loss analysis' balance (generation − losses − output) is off by 7 %
  at Auto and 4.5 % at 80 harmonics (1.2–1.6 % without the minority path). Check the resolution.

(tls-contacts)=
## Transport-layer selective (TLS) contacts

Example notebook 13 uses this model ({doc}`../tutorials/index`).

Quokka3's detailed solver treats a transport-layer contact like a Schottky contact: both carriers cross into the metal
by thermionic emission over their own barrier, Φ_B,el + Φ_B,hol = E_g, with band offsets of a buffer layer added to
the barriers; the layer's band bending only sets the electrostatic boundary. Version 2.1 brings this current law
to picaflor's lumped contacts: `Physics.tls_front`, `tls_rear` = (φ_B,el, A*_el, A*_hol, Δ_el, Δ_hol). A second
stack per contact polarity is possible: with `Physics.tls_n_front`, `tls_n_rear` set (the same five numbers), the face's electron
contacts use that stack and `tls_<side>` serves its hole contacts only.

- Barriers: Φ_el = φ_B,el + Δ_el, Φ_hol = E_g(T) − φ_B,el + Δ_hol (E_g unnarrowed, Pässler).
- At every contact of the face, the carrier of the contact's polarity is collected through the thermionic element
  (A*·T²·e^{−Φ/kT}(e^{u/kT} − 1), in series with ρc and `contact_rv_*`), and the other carrier crosses into the same
  metal over its barrier: J_blk = f·A*·T²·e^{−Φ_blk/kT}(e^{u/kT} − 1), counted as contact recombination. Unlike the MS
  minority path ({doc}`contacts`, above), the blocked path acts at contacts of either polarity.
- Open circuit: PC3D disconnects one polarity, whose metal then floats. At each of its contact nodes the metal takes the
  potential at which the collected and the blocked currents into it are equal, and the carriers recombine there at that
  current. Voc keeps F2's convention (the kept contacts' metal potential); with the blocked path closed it differs from
  PC3D's convention (the kept carrier's quasi-Fermi level at the contact) by 10⁻⁸ relative.
- With Δ_el = Δ_hol = 0 at contacts of the wafer's majority polarity it is the MS contact with a minority path,
  bit for bit.
- Per polarity: hole contacts collect holes with J0,hol of `tls_<side>` and pass electrons with its J0,el;
  electron contacts collect electrons with J0,el of `tls_n_<side>` and pass holes with its J0,hol. Equal stacks give the
  single law bit for bit, and on a face with one polarity the other stack has no effect.

Validation: the 1D cell with a TLS on its front hole contact (holes over 0.2 eV, electrons blocked) agrees with the
independent finite-volume solver with the same law to 1.6 × 10⁻⁸ in J and R_tot and 3.5 × 10⁻¹⁰ mV in Voc (the blocked
path lowers Voc by 20 mV); an offset sweep tracks it to 5 × 10⁻¹¹ of each change. The law functions equal the
formulas to 2 × 10⁻¹⁶ and the elements equal brentq to 2 × 10⁻¹⁴. PERC 2D (electron contacts of the minority
polarity) and TOPCon 2D converge. With a stack per polarity, a 1D cell with both polarities on its rear agrees with
the finite-volume solver to 1.3 × 10⁻⁸ in J and R_tot and 5 × 10⁻¹¹ mV in Voc, and a sweep of the electron stack's
Δ_hol tracks it to 4 × 10⁻¹¹ of each change; IBC 3D with a hole and an electron stack converges (residual 6 × 10⁻¹²).

Limits: without `tls_n_<side>`, one TLS serves every contact of the face, so a face with both polarities (an IBC
rear) has one collected barrier of at least E_g/2 and its contacts block (the Newton stage does not converge on IBC 3D);
set a stack per polarity there. No
band-bending boundary and no tunnelling through an insulator; not with MIS, MS, `skin_rv_*` or a resistive metal on the
same face.

(unit-cell-metal)=
## Resistive metal in the unit cell

Example notebook 13 uses this model ({doc}`../tutorials/index`).

PC3D's metal is an equipotential: every contact of one polarity sits at the terminal voltage, and the metal's
resistance enters only through the external Rs or the full-cell network ({doc}`network`). Version 2.1 adds an
opt-in metal with a finite sheet resistance inside the unit cell, Quokka3's 'finite-differences' metal model
({ref}`Fell et al. 2017 <ref-fell2017>`): div(σ_met ∇φ_met) = J_cont − J_pad.

| switch | meaning |
|---|---|
| `metal_front`, `metal_rear` | R_sh of the metal (Ω/sq); 0 = PC3D's equipotential metal |
| `metal_links_front`, `metal_links_rear` | `"x"` or `"y"`: one metal line per row or column, along that axis; `"xy"`: a sheet |
| `metal_pad_front`, `metal_pad_rear` | the pad edge `"x0"`, `"x1"`, `"y0"` or `"y1"`, or `"a/b"` for holes/electrons |

- **Nodes.** For lines, every line that holds contact nodes of a polarity is metal from the pad edge to its farthest
  contact node: a finger running to its busbar, also across passivated nodes. A sheet covers the whole face (one
  polarity per face only).
- **Links.** Neighbouring metal nodes along the chosen axes are joined by the conductance (node width across the
  link)/(R_sh · node spacing). Node areas carry PC3D's half weights at the cell edges: no current leaves the cell
  except at the pad. A line of width w in the cell with a resistance r (Ω/cm) has R_sh = r·w.
- **Pad.** The metal nodes on the pad edge sit at the terminal potential of PC3D's contact term, as if a busbar or a
  wider finger ran along that edge outside the cell.
- **Balance.** At every other metal node,

  $$\mathrm{Lat}_\mathrm{met}(\phi_m)_i + g_i\,(\phi_{c,i} - \phi_{m,i}) = 0,$$

  with g PC3D's contact conductance (with `contact_rv_*` in series). The bulk edge then receives g·(φ_m − φ_c) in
  place of g·(V − φ_c). The metal system is linear: one sparse factorisation per face, carrier and mode
  ({mod}`picaflor.metal`), solved for the offset u = φ_m − V from the pad.
- **Voc mode.** The polarity PC3D disconnects keeps PC3D's treatment (no contact current, the lateral shortcut, the
  contact average for Voc); the kept polarity's metal is resistive with its pad at its contact potential.
- **Losses.** The contact loss at metal nodes is g·(φ_m − φ_c)², and the metal's own loss Σ G·(Δφ_m)² is added; both
  are resistance of the face ({doc}`fela`).
- **Numerics.** The Jacobians take the derivative of the contact term, g(M⁻¹g) − g with M the metal matrix, probed
  on PC3D's 3×3 neighbour pattern (row sums exact), as for the vertical skin resistance ({ref}`skin-vertical-resistance`).

### Validation

- R_sh = 0 is PC3D's code path; R_sh → 0 approaches PC3D linearly (10⁻⁴…10⁻² Ω/sq, to 2 × 10⁻⁵, PERC 2D and
  IBC 3D).
- The metal solve equals an independent dense solve of the same equations to 5 × 10⁻¹³, and its pad current equals
  the sum of the contact currents to 6 × 10⁻¹⁵ (lines in 2D and 3D, both polarities, a sheet).
- A single line contact on a uniform bulk-edge potential reproduces the transmission line, φ_m − φ_c =
  (V − φ_c)·cosh(k(L − x))/cosh(kL) with k = √(g·R_sh): second order in the node spacing, 4 × 10⁻¹¹ after
  extrapolation (far-end drop and pad current).
- Against an independent 2D finite-volume solver of PC3D's equations with the same metal (a laterally uniform PERC
  cell, 50 Ω/sq rear metal along x, illustrative), the extrapolated currents agree to 9 × 10⁻⁶ (largest at 0.55 V,
  where picaflor's convergence with resolution is not yet second order), Voc to 5 × 10⁻⁷ mV, and the metal's effect on
  J(0.55 V) for 20, 50 and 100 Ω/sq to 0.05–0.5 %.
- The default numerics converge with the metal on PERC 2D, TOPCon 2D and IBC 3D (residual ≤ 10⁻¹², light I–V of the
  2D cells); solve times are those without the metal.

### Limits

Numbered in the register of {doc}`../limits`: {ref}`L21 <limit-l21>`.

- One R_sh, one link pattern and one pad edge per face (pads may differ by polarity).
- Lines run along x or y only; a metal grid with both lines and a sheet, or several pads on one face, is not
  modelled. In 2D only lines along x and pads x0 or x1.
- Not with MIS or MS contacts or `skin_rv_*` on the same face; not in 1D.
- The pad is ideal (no pad resistance, no current outside the cell's edge).

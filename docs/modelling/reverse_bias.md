(reverse-bias)=
# Reverse bias

Contact voltages below 0 V are solved with the default numerics: the junctions of the cell go into reverse bias, so a
shunt carries G_sh·|V| and a diode its saturation current. The method is a change of the surface unknown of the Newton
stage ({ref}`newton-stage`) for these solves only ({mod}`picaflor.reverse`, switch `Numerics.reverse_bias`, on by
default), with the same unknown at the surfaces of the 1D solver and at every node of the edge cells. It covers every
option of the engine. Every solve at 0 V and above, and every open-circuit solve, is computed as before, bit for bit.
The use is in {ref}`reverse-bias-ug`; breakdown is not modelled ({ref}`L79 <limit-l79>`).

## Why PC3D's variables stop at 0 V

PC3D's surface unknowns are the excess density Γ and the excess potential Ψ. The junction voltage of a surface node is

$$V_j = V_t \ln\frac{(p_0 + \Gamma)(n_0 + \Gamma)}{n_i^2},$$

with n_i the effective intrinsic density. Under a junction in reverse the minority density falls to
n_min,0 e^{V_j/V_t}, so

$$\Gamma = n_\mathrm{min,0}\left(e^{V_j/V_t} - 1\right) < 0 .$$

Γ tends to −n_min,0, and below about V_j = −0.9 V (e^{V_j/V_t} ≈ 6 × 10⁻¹⁶ at 25 °C) n_min,0 + Γ rounds to zero in
double precision: Γ carries no digit of V_j. PC3D replaces Γ ≤ 0 at a surface node by the equilibrium minority density,
and the Newton stage's unknown ln Γ needs Γ > 0. With these variables no junction goes below 0 V, and a solve below 0 V
returns the short-circuit state: shunts and saturation currents carry no reverse current. This is what picaflor returned
before version 3.0.0, with an `OuterNewtonWarning`, and what it returns with `Numerics(reverse_bias=False)`.

## The surface unknown below 0 V

For a contact-mode solve below 0 V the Newton stage takes as surface unknown, in place of ln Γ,

$$w = \ln\frac{n_\mathrm{min}}{n_\mathrm{min,0}},\qquad \Gamma = n_\mathrm{min,0}\,\mathrm{expm1}(w),$$

with n_min the minority density of the wafer at the node (electrons in a p-type wafer). Far in forward bias
w ≈ ln Γ − ln n_min,0; in reverse w follows V_j/V_t. The solver keeps w beside Γ (its attribute `sW`) and takes every
surface quantity from (Γ, w) without forming n_min,0 + Γ:

$$\ln\frac{n_\mathrm{min}}{n_\mathrm{min,0}} = w,\qquad \ln\frac{n_\mathrm{maj}}{n_\mathrm{maj,0}} =
\mathrm{log1p}\!\left(\frac{\Gamma}{n_\mathrm{maj,0}}\right),\qquad n_\mathrm{min} = n_\mathrm{min,0}\,e^{w},$$

$$V_j = V_t\left(w + \mathrm{log1p}\!\left(\frac{\Gamma}{n_\mathrm{maj,0}}\right) + \ln\frac{p_0 n_0}{n_{i,\mathrm{eff}}^2}\right).$$

These enter the quasi-Fermi potentials, the surface recombination (J01, J02, G_sh), the contacts, the diagonal and
neighbour terms of the surface Jacobian (2D and 3D), and the laws of the non-ideal skins ({doc}`skins`), which are given
the densities p and n of the state. The options that act on the surfaces take the state the same way:

- the contact laws (MIS, contact resistance, transport-layer stacks) act on the quasi-Fermi potentials of the state,
  and their slopes go through dΓ/dw;
- the minority-carrier path of a Schottky contact takes the solver's own quasi-Fermi potentials (PC3D's are floored
  where Γ ≤ 0, with which its reverse current would come out below that of the same cell without the path);
- the neighbour terms of vertical skin resistance and of resistive metal in the unit cell divide by the state's
  densities, as the base terms do. The preconditioner's change of variable is dΓ/dw = n_min. A step of w is limited to
max(5, |V|/(8 V_t)), so that the junctions reach the contact voltage in about eight steps, and w starts no lower than
V/V_t − 5: no junction lies far below the contacts.

## The bulk below equilibrium

Under a junction in reverse the excess density of the base is negative over its whole depth. PC3D sets Γ = 0 where its
bulk series is not positive and the bulk rate to zero where Γ ≤ 0, which is not smooth and leaves out the thermal
generation of the base. With the reverse-bias unknown the series of Γ is used as it is. With PC3D's bulk law the rate is
taken at every Γ:

$$R = \frac{p n - n_i^2}{(p + n_i)\,\tau_n + (n + n_i)\,\tau_p} + C_a\left[(p^2 n + n^2 p) - (p_0^2 n_0 + n_0^2 p_0)\right],
\qquad p = p_0 + \Gamma,\ n = n_0 + \Gamma,$$

which is negative where p n < n_i²: the thermal generation, the base's part of the saturation current. The law is
algebraic, so it stays smooth through Γ = 0 and through Γ = −n_min,0, which the series can pass by its ripple. The
bulk models of `Physics` that replace PC3D's law ({doc}`silicon_models`, for example `Physics.modern()`) are taken at
every Γ as well, with the densities kept above 10⁻³⁰ of their equilibrium values
(`BulkPhysics.recombination(…, below=True)`); the Auger laws and the photon-recycling tables hold their excess density
at 0 or at their lower end; a lifetime table gives Γ/τ with τ at its lowest injection. Above equilibrium these rates
are unchanged, bit for bit.

Bulk defects start below equilibrium too: the defect unknowns of the Newton stage allow the state of a defect node
below its equilibrium value, and every defect node is started from the series at any Γ. A defect generates at most its
saturation current. A strong defect pins the bulk at its node, and its generation is then limited by the transport to
it: the point defect of the PERC 2D example (10⁻⁹ A, ideality 2) generates 6 × 10⁻⁷ of its saturation current at −1 and
−2 V (at −1 V, Γ at its node is −0.01 cm⁻³, where the base's minority density is 7327 cm⁻³); the same defect at 10⁻⁶ of its
strength generates 0.29 of its saturation current at −2 V, at 10⁻⁹ 0.75.

## Starting a solve below 0 V

PC3D's iteration runs first, as for every solve; below 0 V its state is only a start, and the Newton stage runs from it
also where PC3D's iteration did not meet its stop test (above 0 V such a stage is not started, {ref}`L35 <limit-l35>`).
The scale of the excess density is at least n_min,0: in the dark below 0 V every Γ is of that order.

Far below 0 V in the dark PC3D's state is no usable start. A single solve whose Newton stage fails is then solved again
from the state at 0 V ({mod}`picaflor.continuation`): first the generation ramp of every single solve ({ref}`restarts`),
then the contact voltage stepped from 0 V to its own in steps of at most 1 V, and if that fails in steps of at most
0.25 V. The dark state at 0 V is equilibrium, which is exact and needs no Newton stage, and is accepted as the start.
In a voltage sweep a failed point is first continued from the converged state of its neighbours, as at any voltage.

## Which solves use it

| solve | unknown below 0 V |
|---|---|
| 2D and 3D unit cells, contact mode below 0 V, `outer="newton"`, `Numerics.reverse_bias=True` (the defaults), with any option | w at the surface nodes |
| contact mode at 0 V and above; open circuit | ln Γ, as before (`sW` is None) |
| `Numerics(reverse_bias=False)` | ln Γ: the short-circuit state below 0 V, with a warning |
| `Numerics.legacy()` (no Newton stage) | PC3D's iteration only: the short-circuit state below 0 V |
| the 1D solver ({mod}`picaflor.solver1d`, so also {mod}`picaflor.cell1d` and {mod}`picaflor.transient`), contact mode below 0 V | w at its two surface nodes, the bulk not clipped |
| the edge cells ({mod}`picaflor.edge`, {mod}`picaflor.edge3d`), below 0 V | w at every node |

The 1D solver and the edge cells each have a class attribute `reverse_bias` (True; False gives the behaviour before
version 3.0.0). In the 1D solver PC3D's fixed point over the bulk runs with the surface unknowns (w_f, Ψ_f, w_r, Ψ_r)
in its 4 × 4 surface Newton step, with the chain rule dΓ/dw in its Jacobian. In the edge cells every node's density is
taken from w in the bulk, surface, wall and defect laws and in the potentials of the contacts and the lateral sheet
flow, the Γ columns of the Jacobian are multiplied by n_min, a step of w is limited as above and Ψ to 2 V_t, and a point
that fails from its start is reached from the state at 0 V in voltage steps of at most 1 V. Edge currents and edge
tables can include negative voltages. No breakdown, tunnelling or avalanche is modelled ({ref}`L79 <limit-l79>`).

## Checks

Measured on the example devices (PERC 2D, TOPCon 2D, IBC 3D) and on a cell made from PERC 2D with uniform surfaces
(full-area contacts, J01 = 5 fA/cm² on both faces, no J02):

- Every solve at 0 V and above is bit for bit as before: light solves at 0, 0.3 and 0.55 V, a dark solve at 0.5 V, the
  open-circuit solve and the figures of the light I–V of the three example devices.
- A shunt G_sh = 0.1 mS/cm² on the uniform cell: J(V) − J(0) = G_sh |V| within 1.3 × 10⁻⁴ of itself at −0.1, −0.5,
  −1.2, −5 and −20 V.
- The diode's symmetry in the dark, with J₀ taken from the dark current at +0.05 V: the dark current at −0.05, −0.2,
  −1 and −5 V equals −J₀ expm1(V/V_t) within 5 × 10⁻¹¹ (uniform cell), 1.8 × 10⁻¹¹ (TOPCon 2D) and 1.8 × 10⁻¹⁰
  (IBC 3D). PERC 2D, with J02, saturates: 1.00035 × 10⁻⁹ A/cm² at −1, −2 and −5 V.
- The slope of the light current is continuous through 0 V: dJ/dV over [−1 mV, 0] and [0, 1 mV] agree within 4 % on
  the four devices (PERC 2D 2.75 × 10⁻⁸ and 2.80 × 10⁻⁸ S/cm²), and J does not fall from 0 V to −1.2 V.
- Light and dark solves converge without a warning at −0.1, −0.5 and −1.2 V on the four devices, at −5 V on PERC 2D
  and at −20 V on the shunted cell; also with `Physics.modern()` and with three non-ideal skins (surface SRH, surface
  SRH with a fixed charge, a J₀ table in the local voltage) on PERC 2D and surface SRH on IBC 3D; the loss analysis of
  a solve at −0.5 V is finite.

With the options, on PERC 2D (each option alone) and on the uniform cell:

- The dark current at −0.05, −0.2 and −1 V of the uniform cell with each option equals −J₀ expm1(V/V_t) within
  2.5 × 10⁻¹⁰ (`Physics.modern()`, J₀ = 2.3763 × 10⁻¹³ A/cm²), 3.1 × 10⁻¹⁰ (minority path), 5.6 × 10⁻¹¹ (MIS),
  5.0 × 10⁻¹¹ (contact resistance), 4.9 × 10⁻¹¹ (transport-layer stack), 5.1 × 10⁻¹¹ (skin resistance) and
  5.0 × 10⁻¹¹ (metal). With the example's bulk defects PERC 2D saturates (the currents at −1 and −2 V within 3.5 × 10⁻⁹
  of each other).
- Each option at a vanishing strength equals the cell without it: within 2.2 × 10⁻¹⁶ (the minority path exactly); the
  defects at 10⁻¹² of their strength against 10⁻¹⁵ within 7.5 × 10⁻¹¹. With `Physics.modern()` the base's rate is odd in
  Γ at low injection: R(−g)/R(g) + 1 = 7.3 × 10⁻¹¹ at g = 0.5 n_min,0.
- Light and dark solves converge without a warning at −0.1, −0.5, −1.2 and −5 V on PERC 2D with each option, and at −0.5
  and −1.2 V on IBC 3D with the newer models and with skin resistance; the slope is continuous through 0 V within 10 %.

The 1D solver and the edge cells (the 1D cell of the uniform surfaces; the edge cells of TOPCon 2D and IBC 3D without
J02, as the mirror cell and with a recombining wall of S = 10⁵ cm/s):

- A front shunt of 0.1 mS/cm² on the 1D cell: the dark current equals −G_sh·abs(V) − J₀ expm1(V/V_t) within 3.1 × 10⁻⁶ at
  −0.1, −0.5, −1.2 and −5 V; on the 2D edge cell of TOPCon 2D the current carries G_sh·abs(V) times the strip's front
  width within 1.1 × 10⁻⁵ at −0.5 and −1.2 V under light.
- The dark current at −0.05, −0.2 and −1 V follows −J₀ expm1(V/V_t) within 7.0 × 10⁻¹² (1D, PC3D's models),
  2.0 × 10⁻¹⁰ (1D, `Physics.modern()`), 1.8 × 10⁻¹¹ and 8.8 × 10⁻¹¹ (TOPCon 2D edge cell, mirror and wall),
  1.8 × 10⁻¹⁰ and 1.1 × 10⁻⁹ (IBC 3D strip); the edge current of TOPCon 2D within 9.1 × 10⁻¹¹.
- Light and dark converge at −0.1, −0.5, −1.2 and −5 V (1D and the 2D edge cells) and at −0.5 and −1.2 V (the 3D strips).

Six light points from +1 mV to −1.2 V take 0.3 s on the 2D devices and 2.4 s on IBC 3D; three dark points 0.7 s (2.4 s
on TOPCon 2D, whose points below −1.05 V are reached from 0 V; 6.7 s on IBC 3D); a 3D edge strip's dark solve 4 s at
−0.5 V and 8 s at −1.2 V (one core of a cloud machine). The robustness scans of the Newton stage ({doc}`numerics`)
cover 0 V and above only; below 0 V the cases above are what has been measured.

(pvk-equations)=
# Governing equations

Units, symbols and signs are on {doc}`index`.

## Poisson's equation

Through the ETL, the perovskite and the HTL,

$$-\frac{d}{dx}\left(\varepsilon\frac{d\psi}{dx}\right) = q\,(p - n + C + a - N_0),$$

with C the doping of the transport layers (0 in the perovskite; a second ionic species adds z (c − N₂) there, see
below) and a − N₀ the vacancies and their immobile
counter-charge (perovskite only). With Boltzmann statistics

$$n = N_c\,e^{(\psi - \varphi_n - E_c)/V_T},\qquad p = N_v\,e^{(\varphi_p - \psi + E_v)/V_T};$$

with Fermi–Dirac statistics the exponentials are F₁/₂ of the same arguments ({doc}`statistics`).

## Electrons and holes in the perovskite

$$\frac{\partial n}{\partial t} + \frac{\partial F_n}{\partial x} = G - R,\qquad
\frac{\partial p}{\partial t} + \frac{\partial F_p}{\partial x} = G - R,$$

so that J = q(F_p − F_n) is the current density in the sign of the module (positive for photocurrent).

$$F_n = -D_n\left(n' - n\frac{\psi'}{V_T}\right),\qquad F_p = -D_p\left(p' + p\frac{\psi'}{V_T}\right).$$

Without the carriers' storage (the default, {doc}`time`) the time derivatives are left out: the carriers follow the ions
and the voltage at once ({ref}`LP15 <limit-lp15>`).

Recombination in the perovskite, radiative and Shockley–Read–Hall through a mid-gap level
({ref}`LP6 <limit-lp6>`):

$$R = \beta\,(np - n_i^2) + \frac{np - n_i^2}{\tau_n(p + n_i) + \tau_p(n + n_i)},\qquad
n_i^2 = N_cN_v\,e^{-(E_c - E_v)/V_T}.$$

The SRH term is present when both lifetimes are finite.

## Vacancies

The vacancies move in the perovskite only, with no flux through its two interfaces ({ref}`LP2 <limit-lp2>`):

$$\frac{\partial a}{\partial t} + \frac{\partial F_a}{\partial x} = 0,\qquad
F_a = -D_I\left(a' + a\frac{\psi'}{V_T}\right)\quad\text{(Boltzmann)},$$

and with a ceiling N_a the flux carries the excess chemical potential μ_a = −ln(1 − a/N_a)
({doc}`discretisation`). Zero flux gives the distribution at rest

$$a = N_0\,e^{-(\psi - \psi_a)/V_T}\quad\text{or}\quad a = \frac{N_a}{1 + e^{(\psi - \psi_a)/V_T}},$$

with the level ψ_a fixed by the number of vacancies, the mean of a over the perovskite equal to N₀ ({doc}`newton`,
{ref}`LP3 <limit-lp3>`, {ref}`LP20 <limit-lp20>`).

## A second ionic species

A second mobile species (`second_species`, off by default) has the charge number z = +1 or −1, the mean density N₂ on
an immobile background of charge −z and the same density, the diffusivity D₂ and, optionally, a ceiling N_c. Its
density c adds z (c − N₂) to the charge of Poisson's equation, and it moves as the vacancies do, with its own charge:

$$\frac{\partial c}{\partial t} + \frac{\partial F_c}{\partial x} = 0,\qquad
F_c = -D_2\left(c' + z\,c\,\frac{\psi'}{V_T} + c\,\mu_c'\right),\qquad \mu_c = -\ln(1 - c/N_c)\ \text{(0 without a ceiling)},$$

with no flux through the two interfaces. At rest

$$c = N_2\,e^{-z(\psi - \psi_c)/V_T}\quad\text{or}\quad c = \frac{N_c}{1 + e^{z(\psi - \psi_c)/V_T}},$$

with its own level ψ_c fixed by its own number. Each species keeps its number; nothing converts one into the other
({ref}`LP2 <limit-lp2>`). With z = −1 and N₂ = N₀ the two backgrounds cancel: a pair of mobile species of opposite
charge and no fixed charge. Two species of the same charge and diffusivity (and ceilings in proportion to their
densities) are one species of the summed density, which the solver reproduces to round-off. The terminal current
carries the charge flux of both, F_a + z F_c, in place of F_a. On the grid the flux is the vacancies' form with the
potential step multiplied by z ({doc}`discretisation`); ln c is a fifth unknown on each perovskite node and ψ_c a
second level at rest ({doc}`newton`); the perovskite's grid is graded with the Debye length of N₀ + N₂. The impedance
carries the second species' mass and flux beside the vacancies' ({doc}`impedance`), and a tandem takes a top cell with
two species ({doc}`tandem`).

## Transport layers

In each transport layer the majority carriers (electrons in the ETL, holes in the HTL) obey steady continuity without
generation or recombination, F′ = 0, with a drift-diffusion flux of mobility μ (`majority_mobility`); or, with
`majority="flat"`, they sit at the quasi-Fermi level of their contact (φ_n = 0 in the ETL, φ_p = V in the HTL;
{ref}`LP9 <limit-lp9>`). The minority carriers of a layer are in Poisson's equation at the other contact's quasi-Fermi
level and carry no current in the solve; their recombination enters as a skin at the interface
({doc}`transport_layers`, {ref}`LP8 <limit-lp8>`).

## Contacts

At the ETL metal (x = −b_E) and the HTL metal (x = b + b_H):

- the potential: ψ = ψ_E and ψ = ψ_H + V. An ohmic contact takes the potential at which the layer is neutral,
  N_v e^{(E_v − ψ)/V_T} − N_c e^{(ψ − E_c)/V_T} + C = 0 (by F₁/₂ with Fermi–Dirac statistics). A contact with a barrier
  B (`barrier_etl`, `barrier_htl`, eV) takes ψ = E_c − B, B the distance of the metal's Fermi level below the layer's
  conduction band (the convention of ChargeTransport.jl's Schottky contacts, for both contacts);
- the majority carriers: their contact's quasi-Fermi level, so the density is that of the neutral layer at an ohmic
  contact and N exp(−B/V_T) behind a barrier.

## Interfaces of the perovskite

The nodes at x = 0 and x = b are shared by the perovskite and the transport layer. The quasi-Fermi levels are continuous
there ({ref}`LP7 <limit-lp7>`): with Boltzmann statistics the layer's majority density at the shared node is

$$c_E = n\,\frac{N_c^E}{N_c}\,e^{-(E_c^E - E_c)/V_T}\ \ (\text{ETL}),\qquad
c_H = p\,\frac{N_v^H}{N_v}\,e^{(E_v^H - E_v)/V_T}\ \ (\text{HTL}),$$

with n, p the perovskite's densities at the node. The potential and the displacement are continuous. The node's control
volume balances the layer's flux, the perovskite's flux, the generation and recombination of its perovskite half, and
the interface recombination with the loss of the skin; each event takes one majority carrier of the layer.

Interface recombination, both densities on the perovskite side (the form of ChargeTransport.jl):

$$R_s = \frac{np - n_i^2}{(p + n_i)/v_n + (n + n_i)/v_p}.$$

A device of the reduced model, whose interface law (IonMonger's) carries the factors k_E, k_H of the band offsets,
converts with v_n,E → v_n,E/k_E and v_p,H → v_p,H/k_H ({meth}`~picaflor.pvk.stack.PVKStackDevice.from_device`).

## Generation

G(z) is a function of the depth in the perovskite (`PVKStackDevice.generation`), zero in the transport layers
({ref}`LP12 <limit-lp12>`): Beer–Lambert,

$$G(z) = \Phi\,\alpha\,e^{-\alpha z}\quad(\text{light through the ETL}),\qquad
G(z) = \Phi\,\alpha\,e^{-\alpha(b - z)}\quad(\text{through the HTL}),$$

or the transfer-matrix profile of {doc}`optics`, scaled by the illumination factor of a state or protocol.

## Terminal current

Without the carriers' storage,

$$J = q\left(\int_0^b G\,dz - \int_0^b R\,dz - R_{s,E} - R_{s,H} - \frac{J_{skin,E} + J_{skin,H}}{q}\right)
+ \frac{q}{b}\sum_j h_j F_{a,j+1/2} + \frac{\varepsilon_p}{b}\frac{d}{dt}\bigl(\psi(0) - \psi(b)\bigr),$$

the carriers' part from the balance of the perovskite (as PC3D's terminal current q(G_tot − R_tot)), and the mean
ionic and displacement currents of the perovskite. With the storage the current is the perovskite's average of the total
current ({doc}`time`).

## What the model rests on

The parent model is that of {ref}`Abdel et al. 2021 <ref-pvk-abdel2021>` with one vacancy species; the recombination
terms and the built-in voltage V_bi = E_c^E − E_v^H − V_T ln(N_c^E N_v^H/(d_E d_H)) are those of
{ref}`IonMonger <ref-pvk-ionmonger>`. The module was compared with ChargeTransport.jl on twelve parameter cases and with
an independent resolved solver of the parent model ({doc}`../validation`).

## Interface velocities set by the ions

An interface law may set its velocities from a mobile ionic species at the interface. With x = c / c̄, c the
species' density at the interface (at the perovskite's node there, or the volume-weighted mean over a width w from
the interface) and c̄ its mean density in the perovskite, each velocity named by the coupling is

$$v = v_0\, g(x), \qquad g(x) = x^{\gamma}\ \text{(power)}, \quad 1 + \beta (x - 1)\ \text{(linear)},$$

or a function given with its derivative, held between optional bounds. The interface rate keeps its form,
(np − n_i²) / ((p + n_i)/v_n + (n + n_i)/v_p). The solver evaluates the velocities at each Newton iterate's ions. The
dependence on the ions enters the Jacobian as a rank-one term per coupled interface, U Vᵀ, with U = ∂r/∂x on the rows of
the interface rate and Vᵀ = ∂x/∂ln c_j on the species' nodes in the width. The term is solved with the band
factorisation and the Sherman–Morrison–Woodbury formula, so the width may exceed the band. With frozen ions the
velocities follow the frozen profile.

## Fixed charge at the interfaces

A sheet of fixed charge Q_f (elementary charges per cm², either sign) at the ETL/perovskite or the perovskite/HTL
interface sits at the node the two layers share and enters Poisson's equation there:

$$\sum_{\text{links}} \varepsilon\,\frac{\psi_j - \psi_i}{h} + q \sum_k w_k\, \rho_k + q\, Q_f = 0 .$$

It is a constant term: the carriers' equations and the interface law are unchanged. The sheet bends the bands at the
interface and so changes the electron and hole densities there (at equilibrium by exp(±Δψ/V_T)), and with them the
interface recombination: field-effect passivation. The transport layer's charge, the carriers and the mobile ions screen
it as Poisson's equation and their own equations give. Fixed charge has been reported as one cause of field-effect
passivation at perovskite/transport-layer interfaces: probably positive at a perovskite/LiF/C60 interface (Menzel et
al., *Adv. Energy Mater.* **12**, 2201109 (2022), doi:10.1002/aenm.202201109), and negative or positive with ALD Al₂O₃ or
SiO₂ interlayers (Yang et al., *Nat. Energy* **9**, 37–46 (2024), doi:10.1038/s41560-023-01377-7). The density of such
charge at these interfaces is not established; values of 10¹¹ to 10¹³ cm⁻² are known for the same oxides on silicon.

Which sign passivates depends on the carrier that limits the interface law at the operating point. In
R = (np − n_i²) / ((p + n_i)/v_n + (n + n_i)/v_p) the holes limit the rate when (n + n_i)/v_p is much larger than
(p + n_i)/v_n, and a positive sheet, which repels them, lowers it; in the opposite case the electrons limit it and a
negative sheet lowers it. Positive charge at the ETL and negative charge at the HTL passivate when, as the law weighs
them, each transport layer's own carrier is the plentiful one at its interface. Three things can reverse that. A band
offset ΔE between the perovskite and a transport layer leaves the perovskite side of the interface with about
exp(−ΔE/kT) of the layer's carrier density. A built-in voltage below the operating voltage reverses the band bending at
the contacts. Mobile ions at rest screen the perovskite, so the potential V_bi − V falls across the transport layers,
which are depleted below V_bi and accumulated above it. In IonMonger's form of the interface law the traps take the
transport layer's majority carriers; in the stack this is the law with v_n / k_E at the ETL and v_p / k_H at the HTL,
k being the ratio of the perovskite-side density to the layer's (as in `PVKStackDevice.from_device`).

Mobile ions at rest keep their number, so they cannot cancel a sheet: they move its compensating band bending to the
other interface, whose recombination can then rise. A large charge of the sign that passivates its own interface does
not by itself raise V_oc.

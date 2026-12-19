# Modelling guide

The equations of `picaflor.pvk` as the code solves them. The stack solver ({class}`~picaflor.pvk.stack.PVKStack`, the
default) solves the drift-diffusion model of a planar perovskite cell with one mobile vacancy species through the whole
stack; the reduced model ({class}`~picaflor.pvk.simulate.PVKSimulation`) is the surface polarisation model and has a page of
its own. Each page gives the continuous equations, the discrete equations as they are assembled, the boundary and
interface conditions, the solution method and what it rests on. Where an approximation is made the page says what it
leaves out and links its entry on {doc}`../limits`.

```{toctree}
:maxdepth: 1

equations
discretisation
newton
transport_layers
time
figures_of_merit
statistics
optics
tandem
impedance
reduced_model
```

## Units, symbols and signs

Units are those of the code: cm, s, V, cm⁻³, A/cm², and energies in eV used as volts. The depth x (z in the
perovskite) is 0 at the interface of the electron transport layer (ETL) with the perovskite and b at its interface with
the hole transport layer (HTL); the ETL lies at x < 0 and the HTL at x > b. The applied voltage V is forward bias and the
current J is positive when the cell delivers power, as in the rest of picaflor.

| symbol | quantity | unit |
|---|---|---|
| ψ | electrostatic potential, with n = N_c exp((ψ − φ_n − E_c)/V_T) | V |
| φ_n, φ_p | quasi-Fermi potentials of electrons and holes | V |
| n, p | electron and hole densities | cm⁻³ |
| a | vacancy density (perovskite only) | cm⁻³ |
| N₀ | mean vacancy density, also the density of the immobile counter-charge | cm⁻³ |
| N_a | ceiling of the vacancy density (optional) | cm⁻³ |
| C | doping of a transport layer, donors positive and acceptors negative | cm⁻³ |
| E_c, E_v | conduction and valence band edges | eV |
| N_c, N_v | effective densities of states | cm⁻³ |
| ε = ε_r ε₀ | permittivity | F/cm |
| V_T = kT/q | thermal voltage | V |
| D_n, D_p, D_I | diffusivities of electrons, holes and vacancies | cm²/s |
| μ | mobility of a transport layer's carriers | cm²/(V s) |
| G, R | generation and recombination rates | cm⁻³ s⁻¹ |
| F_n, F_p, F_a | particle fluxes of electrons, holes and vacancies in +x | cm⁻² s⁻¹ |
| b | thickness of the perovskite | cm |
| L_D = √(ε V_T/(q N₀)) | Debye length of the vacancies | cm |

The ETL contact is the energy reference: the electron quasi-Fermi level of the ETL contact is 0 and the hole
quasi-Fermi level of the HTL contact is V. A band edge relative to the Fermi level of the ETL contact is E_c − ψ.

## Origins

The model is the three-layer drift-diffusion model with one mobile vacancy species of
{ref}`Abdel et al. 2021 <ref-pvk-abdel2021>` (the form of ChargeTransport.jl) and of IonMonger
({ref}`Courtier et al. 2019c <ref-pvk-ionmonger>`), which differ in the minority carriers of the transport layers; the
module takes the transport layers' majority carriers into the solve and their minority carriers as skins
({doc}`transport_layers`). The recombination terms, the built-in voltage and the sign conventions are IonMonger's. The
reduced model is that of {ref}`Courtier et al. 2019a <ref-pvk-courtier2019>` and {ref}`Clarke et al. 2023b <ref-pvk-clarke2023>`.

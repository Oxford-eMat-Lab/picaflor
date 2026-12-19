# Parameters

Every field of the device classes of `picaflor.pvk`, with its unit and default ("—": required). Units are those of the
code: cm, s, V, eV, cm⁻³, A/cm². Energies are absolute (relative to the vacuum level, as in the parameter sets), so only
their differences matter.

## Stack solver

### PVKStackDevice

{class}`~picaflor.pvk.stack.PVKStackDevice`: the cell of the stack solver.

| field | unit | default | meaning |
|---|---|---|---|
| `etl` | — | — | the electron transport layer, a `StackLayer` |
| `absorber` | — | — | the perovskite, a `Perovskite` |
| `htl` | — | — | the hole transport layer, a `StackLayer` |
| `temperature` | K | 298.15 | temperature; sets V_T = kT/q |
| `generation` | cm⁻³ s⁻¹ | None | a function of the depth z (cm) in the perovskite, 0 at the ETL interface; None: dark |
| `recombination_etl` | — | None | `InterfaceRecombination` at the ETL interface, both densities on the perovskite side |
| `recombination_htl` | — | None | the same at the HTL interface |
| `barrier_etl` | eV | None | None: ohmic contact; else the metal's Fermi level below the ETL's conduction band |
| `barrier_htl` | eV | None | the same at the HTL's metal (below the HTL's conduction band) |
| `vacancy_limit` | cm⁻³ | None | None: Boltzmann vacancies; else the ceiling N_a of the vacancy density |
| `statistics` | — | `"boltzmann"` | electrons and holes: `"boltzmann"`, `"fermi-dirac"`, `"fermi-dirac-bednarczyk"` |
| `second_species` | — | None | None: one mobile ionic species (the vacancies); else a second one, a `MobileIon` |
| `fixed_charge_etl` | cm⁻² | 0.0 | fixed charge at the ETL/perovskite interface, in elementary charges per area (positive or negative) |
| `fixed_charge_htl` | cm⁻² | 0.0 | the same at the perovskite/HTL interface |

### MobileIon

{class}`~picaflor.pvk.stack.MobileIon`: a second mobile ionic species of the perovskite ({ref}`LP2 <limit-lp2>`).

| field | unit | default | meaning |
|---|---|---|---|
| `charge` | — | — | charge number, +1 or −1 |
| `density` | cm⁻³ | — | mean density N₂, also the density of its immobile counter-charge |
| `diffusivity` | cm²/s | — | diffusivity D₂ |
| `limit` | cm⁻³ | None | None: Boltzmann; else the ceiling of the density |

### StackLayer

{class}`~picaflor.pvk.stack.StackLayer`: a transport layer with both bands.

| field | unit | default | meaning |
|---|---|---|---|
| `thickness` | cm | — | thickness |
| `eps_r` | — | — | relative permittivity |
| `Ec` | eV | — | conduction band edge |
| `Ev` | eV | — | valence band edge |
| `Nc` | cm⁻³ | — | effective density of states of the conduction band |
| `Nv` | cm⁻³ | — | effective density of states of the valence band |
| `doping` | cm⁻³ | 0.0 | donors positive (an ETL), acceptors negative (an HTL), 0 undoped |
| `minority_mobility` | cm²/(V s) | None | mobility of the minority carriers; with it the layer's skin J₀ is computed from the state |
| `majority_mobility` | cm²/(V s) | None | mobility of the majority carriers; with it on both layers they are solved |
| `radiative` | cm³/s | 0.0 | radiative coefficient of the layer (the skin's recombination when `lifetime` is None) |
| `lifetime` | s | None | minority-carrier lifetime of the layer (the skin's recombination) |
| `j0` | A/cm² | None | the skin's saturation current density, given; overrides the computed one |

### Perovskite

{class}`~picaflor.pvk.device.Perovskite`: the absorber (both solvers).

| field | unit | default | meaning |
|---|---|---|---|
| `thickness` | cm | — | thickness b |
| `eps_r` | — | — | relative permittivity |
| `Ec` | eV | — | conduction band edge |
| `Ev` | eV | — | valence band edge |
| `Nc` | cm⁻³ | — | effective density of states of the conduction band |
| `Nv` | cm⁻³ | — | effective density of states of the valence band |
| `Dn` | cm²/s | — | electron diffusivity (μ_n V_T) |
| `Dp` | cm²/s | — | hole diffusivity (μ_p V_T) |
| `vacancy_density` | cm⁻³ | — | mean vacancy density N₀, also the density of the immobile counter-charge |
| `vacancy_diffusivity` | cm²/s | — | vacancy diffusivity D_I (μ_a V_T) |
| `tau_n` | s | inf | SRH lifetime of electrons (inf: no SRH; both lifetimes finite for the SRH term) |
| `tau_p` | s | inf | SRH lifetime of holes |
| `radiative` | cm³/s | 0.0 | radiative coefficient β |

### InterfaceRecombination

{class}`~picaflor.pvk.device.InterfaceRecombination`: SRH recombination at an interface.

| field | unit | default | meaning |
|---|---|---|---|
| `v_n` | cm/s | — | recombination velocity of electrons |
| `v_p` | cm/s | — | recombination velocity of holes |
| `ion_coupling` | — | None | None: fixed velocities; else an `IonCoupling` that sets them from the ions at the interface (stack only) |

### IonCoupling

{class}`~picaflor.pvk.device.IonCoupling`: the velocities of an interface law set by a mobile ionic species at the
interface, v = v_0 g(x), x = c / c̄ ({doc}`../modelling/equations`).

| field | unit | default | meaning |
|---|---|---|---|
| `species` | — | `"vacancy"` | the species whose density sets the velocities: `"vacancy"` or `"second"` (the stack's `second_species`) |
| `form` | — | `"power"` | `"power"` (g = x^γ), `"linear"` (g = 1 + β (x − 1)), or a function g(x) |
| `gamma` | — | 1.0 | the exponent γ of the power form |
| `beta` | — | 0.0 | the slope β of the linear form |
| `dg` | — | None | the derivative g′(x) of a form given as a function |
| `applies_to` | — | ('v_n', 'v_p') | the velocities that follow g |
| `width` | nm | None | None: the density at the perovskite's node at the interface; else the mean over this width, or `"debye"` for the ions' Debye length |
| `v_min` | cm/s | None | lower bound of a coupled velocity (the linear form holds it at 10⁻¹² v_0 at least) |
| `v_max` | cm/s | None | upper bound of a coupled velocity |

## Reduced model

### PVKDevice

{class}`~picaflor.pvk.device.PVKDevice`: the cell of the reduced model.

| field | unit | default | meaning |
|---|---|---|---|
| `etl` | — | — | a `TransportLayer` or a `SelectiveContact` |
| `absorber` | — | — | the perovskite, a `Perovskite` |
| `htl` | — | — | a `TransportLayer` or a `SelectiveContact` |
| `temperature` | K | 298.15 | temperature |
| `generation` | cm⁻³ s⁻¹ | None | a function of z in the perovskite; None: dark |
| `recombination_etl` | — | None | `InterfaceRecombination` in IonMonger's form (with the factor k_E) |
| `recombination_htl` | — | None | the same at the HTL (with k_H) |

### TransportLayer

{class}`~picaflor.pvk.device.TransportLayer`: a doped transport layer of the reduced model (majority band only).

| field | unit | default | meaning |
|---|---|---|---|
| `thickness` | cm | — | thickness |
| `eps_r` | — | — | relative permittivity |
| `doping` | cm⁻³ | — | density of the majority carrier (positive for both layers) |
| `dos` | cm⁻³ | — | effective density of states of the majority band |
| `band_edge` | eV | — | the majority band's edge (E_c of the ETL, E_v of the HTL) |
| `other_band_edge` | eV | None | the other band's edge: drawn only; required to convert to the stack |

### SelectiveContact

{class}`~picaflor.pvk.device.SelectiveContact`: a quasi-metallic contact without a layer.

| field | unit | default | meaning |
|---|---|---|---|
| `fermi_level` | eV | — | the contact's Fermi level |

## Optics

### OpticalLayer

{class}`~picaflor.pvk.optics.OpticalLayer`: a layer of the optical stack.

| field | unit | default | meaning |
|---|---|---|---|
| `thickness` | cm | — | thickness |
| `index` | — | — | complex index n + ik: a number, a function of the wavelength (nm), or a table (wavelengths nm, n, k) |
| `name` | — | None | a label |

## Solver options

The options of {class}`~picaflor.pvk.stack.PVKStack` and of its methods are on {doc}`../user_guide/simulations`; those of the
protocols on {doc}`../user_guide/protocols`.

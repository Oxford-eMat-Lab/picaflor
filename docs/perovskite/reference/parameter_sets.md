# Parameter sets

The parameter sets used in the examples and on {doc}`../validation`. Units: nm for thicknesses, eV, cm⁻³, cm²/(V s) for
mobilities, cm²/s for diffusivities, s, cm³/s, cm/s, cm⁻² s⁻¹, cm⁻¹. ETL / perovskite / HTL in that order where three
values are given. Values varied in the validation (the vacancy density, the photon flux, interface velocities) are test
inputs, not material data.

## The TiO2 set

TiO2 / MAPbI3 / spiro-OMeTAD: the parameter file `Params_PSC_TiO2_MAPI_spiro.jl` of ChargeTransport.jl
({ref}`ChargeTransport.jl <ref-pvk-chargetransport>`, version 1.11.0), whose header calls it the default parameters of
IonMonger ({ref}`Courtier et al. 2019c <ref-pvk-ionmonger>`). It is the set of the {doc}`../quickstart`.

| quantity | value |
|---|---|
| temperature | 298 K |
| thickness | 100 / 400 / 200 nm |
| ε_r | 10 / 24.1 / 3 |
| E_c | −4.0 / −3.7 / −3.4 eV |
| E_v | −5.8 / −5.4 / −5.1 eV |
| N_c | 5 × 10¹⁹ / 8.1 × 10¹⁸ / 5 × 10¹⁹ cm⁻³ |
| N_v | 5 × 10¹⁹ / 5.8 × 10¹⁸ / 5 × 10¹⁹ cm⁻³ |
| μ_n = μ_p | 3.89 / 66.2 / 0.389 cm²/(V s) |
| doping | donors 10¹⁸ (TiO2), acceptors 10¹⁸ (spiro-OMeTAD) cm⁻³ |
| vacancies | N₀ = 1.6 × 10¹⁹ cm⁻³, ceiling 10²¹ cm⁻³, μ_a = 3.93 × 10⁻¹² cm²/(V s) |
| perovskite recombination | τ_n = 3 × 10⁻⁹ s, τ_p = 3 × 10⁻⁷ s, β = 3.6 × 10⁻¹² cm³/s |
| transport layers | radiative 6.8 × 10⁻¹¹ (TiO2) and 6.3 × 10⁻¹¹ (spiro-OMeTAD) cm³/s, no SRH |
| interfaces | no interface recombination |
| light | Beer–Lambert through the ETL, Φ = 9.4 × 10¹⁶ cm⁻² s⁻¹, α = 1.3 × 10⁵ cm⁻¹ |

In the module: the layers' majority and minority mobilities as above (the majority carriers solved, the minority
carriers as skins with the radiative coefficients above), the ceiling as `vacancy_limit`, D = μV_T in the perovskite.
The validation also uses this set with interface recombination (v_n = 10 and v_p = 10⁵ cm/s at the ETL, v_n = 10⁷ and
v_p = 10 cm/s at the HTL; test inputs), with vacancy densities from 10¹⁶ to 3 × 10¹⁸ cm⁻³, and with Fermi–Dirac
statistics.

## The PCBM set

PCBM / MAPbI3 / PEDOT:PSS: the parameter file `Params_PSC_PCBM_MAPI_Pedot.jl` of ChargeTransport.jl 1.11.0.

| quantity | value |
|---|---|
| temperature | 300 K |
| thickness | 60 / 300 / 50 nm |
| ε_r | 3 / 23 / 4 |
| E_c | −3.8 / −3.8 / −3.0 eV |
| E_v | −6.2 / −5.4 / −5.1 eV |
| N_c = N_v | 10¹⁹ / 10¹⁹ / 10²⁰ cm⁻³ |
| μ_n = μ_p | 10⁻³ / 20 / 0.1 cm²/(V s) |
| doping | donors 2.09 × 10¹⁸ (PCBM), acceptors 2.09 × 10¹⁸ (PEDOT:PSS) cm⁻³ |
| vacancies | N₀ = 10¹⁸ cm⁻³, ceiling 10²⁰ cm⁻³, μ_a = 10⁻¹⁰ cm²/(V s) |
| perovskite recombination | τ_n = τ_p = 10⁻⁷ s, β = 3.6 × 10⁻¹⁸ cm³/s as the file gives it |
| transport layers | τ = 10⁻⁶ s; radiative 6.8 × 10⁻¹⁷ and 6.3 × 10⁻¹⁷ cm³/s as the file gives them |
| interfaces | the file's velocities: v_n = 10, v_p = 10⁵ cm/s at the ETL; v_n = 10⁷, v_p = 10 cm/s at the HTL |
| light | Beer–Lambert through the ETL, Φ = 8 × 10¹⁶ cm⁻² s⁻¹, α = 1.3 × 10⁵ cm⁻¹ |

The radiative coefficients of this file are 10⁶ smaller than those of the TiO2 file for the same materials; the
published table of set B has 3.6 × 10⁻¹² cm³/s for the perovskite. The comparison takes the file as it is. The
validation uses the set without interface recombination (the PCBM set) and with the file's velocities, and with vacancy
densities of 10¹⁷ and 10¹⁹ cm⁻³ and both layers' doping times four.

## The triple-cation set

C60 / triple-cation perovskite / PTAA: the parameter file `Params_PSC_C60_TripleCation_PTAA.jl` of ChargeTransport.jl
1.11.0, whose header cites Thiesbrummel et al., Nature Energy (2024).

| quantity | value |
|---|---|
| temperature | 300 K |
| thickness | 30 / 400 / 10 nm |
| ε_r | 5 / 22 / 3.5 |
| E_c | −3.9 / −3.9 / −2.5 eV |
| E_v | −5.9 / −5.53 / −5.5 eV |
| N_c = N_v | 10²⁰ / 2.2 × 10¹⁸ / 10²⁰ cm⁻³ |
| μ_n = μ_p | 10⁻² / 1 / 10⁻⁴ cm²/(V s) |
| doping | 10¹⁴ cm⁻³ in both layers (undoped in effect) |
| vacancies | N₀ = 6 × 10¹⁶ cm⁻³, ceiling 10²¹ cm⁻³, μ_a = 1.93 × 10⁻⁸ cm²/(V s) |
| perovskite recombination | τ_n = τ_p = 2 × 10⁻⁷ s, β = 3 × 10⁻¹¹ cm³/s |
| contacts | Schottky: 0.05 eV below the C60's conduction band, 2.95 eV below the PTAA's |
| light | Beer–Lambert through the HTL, Φ = 1.42 × 10¹⁷ cm⁻² s⁻¹, α = 6.34 × 10⁴ cm⁻¹ |

Scans of this set run at 1 V/s. The validation also uses it with N₀ = 10¹⁸ cm⁻³ and with Fermi–Dirac statistics.

## Set A

{ref}`Courtier et al. 2019a <ref-pvk-courtier2019>`, Table 1: a single perovskite layer between quasi-metallic
contacts (TiO2 / MAPbI3 / spiro-OMeTAD as contacts), for the reduced model.

| quantity | value |
|---|---|
| temperature | 298 K |
| thickness | 600 nm (also 150 nm in the tests) |
| ε_r | 24.1 |
| E_c, E_v | −3.7, −5.4 eV |
| N_c, N_v | 8.1 × 10¹⁸, 5.8 × 10¹⁸ cm⁻³ |
| D_n = D_p | 1.7 cm²/s |
| vacancies | N₀ = 1.6 × 10¹⁹ cm⁻³, D_I = 2.4 × 10⁻¹² cm²/s |
| recombination | τ_n = 3 × 10⁻¹² s, τ_p = 9 × 10⁻¹⁰ s; no interface recombination |
| contacts | Fermi levels −4.0 eV (ETL side) and −5.0 eV (HTL side) |
| light | Beer–Lambert through the ETL, Φ = 9.5 × 10¹⁶ cm⁻² s⁻¹, α = 6.1 × 10⁴ cm⁻¹ |

The photon flux, the two lifetimes and the vacancy diffusivity were fitted by the authors to measured J–V curves.

## Set B

{ref}`Abdel et al. 2023 <ref-pvk-abdel2023>`, Table 1: PCBM / MAPbI3 / PEDOT:PSS in the dark, for the reduced model.

| quantity | value |
|---|---|
| temperature | 300 K |
| thickness | 85 / 300 / 30 nm |
| ε_r | 3 / 23 / 4 |
| E_c | −3.8 / −3.8 / −3.0 eV |
| E_v | −6.2 / −5.4 / −5.1 eV |
| N_c = N_v | 10¹⁹ / 10¹⁹ / 10²⁰ cm⁻³ |
| μ_n = μ_p | 10⁻³ / 20 / 0.1 cm²/(V s) |
| doping | donors 2.09 × 10¹⁸ (PCBM), acceptors 2.09 × 10¹⁸ (PEDOT:PSS) cm⁻³ |
| vacancies | N₀ = 1.0 × 10¹⁸ cm⁻³, μ_a = 10⁻¹⁰ cm²/(V s) (D_I = 2.59 × 10⁻¹² cm²/s) |
| perovskite recombination | β = 3.6 × 10⁻¹² cm³/s, τ_n = τ_p = 10⁻⁷ s; none in the transport layers |
| protocol | dark; scan 0 to 1.2 V at 40 mV/s from equilibrium |

The published dark current at 1.2 V is about 19 to 20 mA/cm² for a vacancy ceiling of 100 N₀ (read from the paper's
Fig. 9, where ChargeTransport.jl and IonMonger agree).

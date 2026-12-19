# Glossary

vacancy
: A missing ion in the perovskite lattice, mobile and charged; the module's one mobile ionic species (positively
  charged, of mean density N₀, on an immobile background of the same density).

vacancy level
: ψ_a, the potential that fixes the vacancies at rest, a = N₀ e^{−(ψ−ψ_a)/V_T}; set by the number of vacancies. Other codes
  take the corresponding vacancy energy as an input.

Debye length
: L_D = √(εV_T/(qN)), the length over which a mobile charge of density N screens a potential; for the vacancies of a
  perovskite with N₀ = 1.6 × 10¹⁹ cm⁻³, 1.5 nm. The ionic boundary layers at the interfaces are a few Debye lengths
  thick when accumulated and wider when depleted.

ionic boundary layer
: The region next to an interface of the perovskite where the vacancies accumulate or deplete and screen the field.

at rest
: The ions in equilibrium among themselves at the present voltage and light (no vacancy flux); a state at rest is a point
  of the stabilised J–V curve.

stabilised J–V
: The J–V curve with the ions at rest at every voltage: the limit of a very slow scan.

frozen J–V
: The J–V curve with the vacancy profile held as it was at a pre-bias: the limit of a very fast scan.

scan
: A J–V measurement in time at a constant voltage rate; the ions move during it.

hysteresis
: The difference between a reverse scan (from high to low voltage) and a forward scan. The hysteresis index of the module
  is (P_max,rev − P_max,fwd)/P_max,rev; it is negative for inverted hysteresis.

preconditioning
: Holding a voltage (and light) for a time before a measurement, to set the ions' state.

transport layer
: The electron (ETL) or hole (HTL) transport layer between the perovskite and a metal; selective for one carrier by its
  band offsets and doping.

majority carriers solved, flat
: The two descriptions of a transport layer's majority carriers: their density solved with drift-diffusion and
  continuity, or held at the contact's quasi-Fermi level (no drop across the layer).

skin
: A layer described by its saturation current density J₀ at an interface rather than resolved: here the minority
  carriers of a transport layer, whose loss is J₀(np/n_i² − 1). The term is PC3D's.

surface polarisation model
: The reduced model: the ionic boundary layers as non-linear capacitances described by one charge, the bulk field
  uniform, the carriers quasi-steady.

carriers' storage
: The time derivatives of the electron and hole densities in the equations (`carrier_storage=True`); without it the
  carriers follow at once.

photovoltage
: The open-circuit voltage as a function of time after a change of the light.

Scharfetter–Gummel flux
: The exponentially fitted finite-volume flux of drift and diffusion between two nodes, exact for a constant field.

excess chemical potential
: μ = η − ln(n/N): the part of the chemical potential of a degenerate species beyond the Boltzmann form; it enters the
  fluxes of Fermi–Dirac carriers and of vacancies with a ceiling.

BDF2
: The second-order backward differentiation formula, the module's time-stepping method.

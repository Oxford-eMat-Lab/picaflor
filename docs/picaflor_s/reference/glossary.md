# Glossary

box
: The solution domain: the smallest symmetric piece of the texture above a planar base, with mirror side faces.

base
: The planar silicon below the texture valleys included in the box (`base_height_um`).

surface node
: The first silicon node of a column; it carries the surface recombination, the fixed charge and a volume fraction.

volume fraction (f_v)
: The share of a surface node's control volume that is silicon.

void
: The nodes above the textured surface (outside the silicon); inactive.

projected area
: Wafer area (per cm² of wafer), as opposed to facet area (larger by 1/cos θ). All totals and currents are per
  projected area.

planar-equivalent peak
: `diffusion_peak`: the surface concentration the diffusion process gives on a planar wafer.

surface type
: The doping type of a planar surface after the diffusion; a surface of the wafer's type has no p–n junction.

contact mode
: Which nodes hold which quasi-Fermi potential: Bipolar, Floating, Open, FlatBand, Lateral.

flat-band loops
: The initial relaxation of ψ alone, in groups of 20 sweeps.

outer iteration
: Ten loops of (ψ, φ_p, φ_n, recombination) followed by the convergence test.

J01, J02, Gsh
: The two-diode parameters fitted by the Recombination macro.

J0(V)
: J/(e^{V/V_t} − 1) at one voltage; constant for an ideal surface.

spectral transmission
: The fraction of incident photons, per wavelength, that enter the silicon and whose carriers are collected
  (Spectral macro).

equivalent surface
: S and Q_f chosen to represent layers PC3S does not model (a-Si:H, poly-Si, oxides).

illustrative
: An input chosen to show the method, not measured or fitted.

Fermi–Dirac statistics
: Carrier densities from the Fermi–Dirac integral (`statistics="Fermi-Dirac"`), needed above about 10¹⁹ cm⁻³; opt-in.

incomplete ionisation
: Dopants that are not all ionised at high doping (`ionization="incomplete"`); opt-in.

Schenk band-gap narrowing
: The Schenk (1998) model (`bgn="Schenk"`): exchange–correlation plus ionic terms from the local carrier and dopant
  densities, split equally between the bands; opt-in.

Klaassen mobility
: The unified mobility model of Klaassen (1992) (`mobility="Klaassen"`): depends on the doping and the carrier densities at each node; opt-in.

faithful
: Reproducing PC3S v1.0 as coded ({doc}`../modelling/faithful`).

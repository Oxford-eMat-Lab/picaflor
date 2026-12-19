# Representing solar-cell surfaces

PC3S solves crystalline silicon only: diffused layers, the wafer, and the electrostatics and recombination at the
interface. Everything outside the silicon — dielectrics, amorphous or polycrystalline layers, oxides, metal — enters
through four handles:

| handle | fields | represents |
|---|---|---|
| surface recombination velocity | `s_peak`, `s_valley`, `s_shape` | the interface defect density (chemical passivation) |
| fixed charge | `charge_peak`, `charge_valley`, `charge_shape` | the dielectric charge, or the band bending a doped layer induces (field-effect passivation) |
| diffusion | `diffusion_*` | dopant in the crystalline silicon |
| coatings | `coating`, `encapsulation_index` | the optical stack: reflection and parasitic absorption |

The table below lists common surfaces and how the tutorials set them up. All values in the tutorials are
*illustrative*.

| surface | diffusion | S, Q_f | coatings | mode | tutorial |
|---|---|---|---|---|---|
| p⁺ boron emitter on n-type, AlOₓ/SiNₓ (TOPCon, n-PERT front) | p-type Gaussian, 1.5 × 10¹⁹, 0.5 µm | 3000 cm/s, −2 × 10¹² cm⁻² | Al₂O₃ 5 nm + SiN 75 nm | Bipolar | 07 ({doc}`../../tutorials/index`) |
| n⁺ phosphorus emitter on p-type, SiO₂/SiNₓ (PERC front) | n-type Gaussian, 2 × 10¹⁹, 0.3 µm | 1000 cm/s, +1 × 10¹² cm⁻² | SiO₂ 5 nm + SiN 70 nm | Bipolar | 06 (PC3S's example) |
| heterojunction front (a-Si:H(i)/(n), ITO) | none | low S (≈ 2 cm/s), equivalent Q_f > 0 | absorbing a-Si:H and ITO layers | Floating | 08 |
| TOPCon rear (SiOₓ/n⁺ poly-Si on n-type) | n-type erfc, high peak, tens of nm | S at the oxide, Q_f = 0 | none (rear) | Floating | 09 |
| undiffused passivated surface (lifetime sample) | none | S, Q_f of the dielectric | as measured | Floating | |
| high–low junction (n⁺ on n, p⁺ on p: BSF, FSF) | wafer type | S, Q_f | | Floating | |

## Diffused emitters (opposite type to the wafer)

The diffusion is simulated in the texture: give the planar process (`diffusion_peak`, `diffusion_depth_um`, shape)
and PC3S produces the enhanced doping at peaks and edges. Choose the shape from the process: `"gaussian"` for a
drive-in from a limited dose (most boron and phosphorus emitters after drive-in), `"erfc"` for a constant-source
diffusion. Use Bipolar for J01 (the emitter's majority carrier is extracted at the surface, as under the metal grid of
a cell) and Sheet Rho for ρsh. The passivation enters as S and Q_f at the dielectric interface. The TOPCon-front tutorial shows
how the recombination splits between the emitter volume and the surface, and where in the texture it happens.

## Heterojunction and other contact stacks

PC3S has no heterointerface, band offsets or tunnelling. An a-Si:H(i)/(n) stack on c-Si is represented by an
**equivalent c-Si surface**: a low S for the a-Si:H(i) passivation and an effective fixed charge for the band bending
the doped layer induces (positive for electron-selective (n) stacks, negative for hole-selective (p) stacks). The
a-Si:H and ITO are absorbing coating layers. Fit S and Q_f to a measured lifetime or J0 of the passivated wafer, then
use the model within its resolution: the texture, the injection dependence of J0 and the optics. Charge transport
through the stack and lateral conduction in the ITO are outside PC3S. Use Floating mode (there is no junction in the
c-Si).

## Passivating contacts (TOPCon / POLO)

The poly-Si layer and the tunnel oxide are not modelled. PC3S does resolve the **in-diffusion of dopant
from the poly-Si into the wafer**: a shallow, highly doped erfc profile (tens of nm, 10¹⁹–10²⁰ cm⁻³) with S as the
recombination at the oxide. Use Floating mode and a fine grid in z (a planar box of 1 µm at "Max" gives Δz = 10 nm).
Recombination in the poly-Si itself and at the metal is not included. Above about 10²⁰ cm⁻³ the physics of
PC3S (Boltzmann statistics, the fixed band-gap narrowing model, constant Auger coefficients) is beyond its range of
validity (Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing are available as options,
{doc}`../modelling/statistics`); the TOPCon-rear tutorial states the consequences.

## High–low junctions and undiffused surfaces

A diffusion of the wafer's own type (`diffusion_type` = `doping_type`) gives an n⁺/n or p⁺/p junction; no diffusion
(`diffusion_shape="none"`) gives a bare passivated surface. Both have a surface of the wafer's type, so use Floating
(Bipolar would fix the minority carrier at the surface, which is not physical there), and Sheet Rho is refused.

## The wafer part of the box

The box includes `base_height_um` of undiffused wafer below the texture, and its recombination is part of J01. Two
options, both used in the tutorials:

- set the wafer lifetimes high (e.g. 5 ms) so that the wafer contributes little, and report its contribution
  (solve the same box with no diffusion and S = 0);
- or subtract the wafer's own contribution computed that way.

Keep `base_height_um` small (1–2 µm) but larger than the space-charge region.

## Lifetimes and Auger

`tau_n_us`, `tau_p_us` apply to every node outside defects, in the diffused layer too. PC3S has no doping-dependent
SRH lifetime; if the emitter's SRH matters, represent it by a lower lifetime and check that the wafer part does not
dominate. The Auger coefficients are constants (no Coulomb enhancement).

## Textures

| texture | box | typical use |
|---|---|---|
| `"Pyramids"`, 54.7° | quarter pyramid, 3D | alkaline-etched (100) wafers |
| `"Inverted"` | quarter inverted pyramid, 3D | lithographic textures |
| `"Grooves"` | half V-groove, 2D | fast 2D approximation of a texture |
| `"Planar"` | slab, 1D | polished or rear surfaces, thin diffusions needing fine Δz |

Pyramid height (`texture_depth_um`) sets the box size and, through the node counts, the resolution: a 3 µm pyramid on
a 2 µm base at resolution 40 has Δz = 0.125 µm. For a very shallow diffusion on a textured surface, compare with a
planar 1D box at fine Δz (scaled by the facet area 1/cos θ) for the error of the coarse grid.

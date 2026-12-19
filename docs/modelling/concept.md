# Concept: quasi-neutral bulk and conductive boundaries

A silicon wafer solar cell has very different length scales. The wafer is 100–200 µm thick and the contact pattern
repeats every 0.1–2 mm, but the doped surface layers, the space-charge regions next to them and the surface texture
are only about 1 µm deep. Resolving both in one numerical mesh is expensive. PC3D (like Quokka and the model of
Brendel) avoids it by splitting the cell into two regions:

```text
   ┌──────────────────────────────────────────────┐   front conductive boundary (z = 0):
   │ J01, J02, Gsh · σ (sheet) · ρc (metal) · T,R │   lumped parameters, no thickness
   ├──────────────────────────────────────────────┤
   │                                              │
   │   quasi-neutral bulk: uniform doping,        │   solved: Γ(x, y, z), Ψ(x, y, z)
   │   drift-diffusion with n − n0 = p − p0 = Γ   │
   │                                              │
   ├──────────────────────────────────────────────┤
   │ J01, J02, Gsh · σ · ρc · T, R                │   rear conductive boundary (z = H)
   └──────────────────────────────────────────────┘
```

## The bulk

The bulk is uniformly doped and **quasi-neutral**: at every point the excess electron and hole densities are equal,
n − n0 = p − p0 = Γ. This is accurate away from the surfaces, where any charge imbalance is screened within a Debye
length (tens of nanometres or less in a doped wafer). Quasi-neutrality removes Poisson's equation: the electric field
is no longer found from the charge but from the requirement that the total current be divergence-free. The drift-
diffusion equations then reduce to two equations in Γ and the excess potential Ψ that are almost linear
({doc}`bulk`), which PC3D solves with Fourier series ({doc}`fourier`). The basis makes the four side faces mirror
planes automatically.

The bulk model places **no restriction on the injection level**: Γ can exceed the doping (high injection), and the
non-linear terms are carried in the iteration.

## The conductive boundaries

Everything within about a micrometre of each surface is collapsed into a boundary condition with no thickness: the
doped layer, its space-charge region, the passivation layer and the metal–silicon interface. Each surface region is
described by:

- **recombination**: J01 and J02 terms and a shunt conductance Gsh, as functions of the quasi-Fermi-level splitting at
  the edge of the bulk;
- **lateral conduction**: a sheet conductance σ that carries majority carriers of the layer along the surface (holes in a
  p-type layer, electrons in an n-type layer);
- **contacts**: a contact conductance $G_c$ = 1/ρc to a metal held at the contact potential;
- **optics**: transmission into the wafer, the fraction scattered (haze), and the internal reflectances.

The boundary links the bulk to the outside world: the carrier flux arriving from the bulk, recombination in the layer,
lateral flow in the layer and current into the metal balance at every surface node ({doc}`boundaries`).

This is the **conductive-boundary** (CoBo) model introduced by {ref}`Brendel (2012) <ref-brendel2012>` and used by
PC2D, Quokka ({ref}`Fell 2013 <ref-fell2013>`) and PC3D. Quokka3 generalises the boundary as a "skin"
({ref}`Fell et al. 2017 <ref-fell2017>`) with injection-dependent recombination and a vertical resistance; PC3D's
boundary is the simpler, injection-independent form ({doc}`../comparison`).

## Origin of the surface parameters

The lumped parameters are inputs. They are normally measured (J0 from lifetime test structures, sheet resistance
from four-point probe, ρc from TLM, reflectance and EQE for the optics) or computed by a detailed simulation of the
surface region. PC3S ({doc}`pc3s`) is Basore's tool for the second route: it solves the full equations inside one
piece of the surface texture (the smallest symmetric one) and returns exactly the parameters PC3D needs.

## Limits of the concept

The concept assumes that the surface layers are thin compared with the lateral scales and that the processes inside
them are quasi-one-dimensional. It is not suitable when the doped regions are deep relative to the wafer, when lateral
transport inside a space-charge region matters (for example a junction edge or an inversion layer carrying current),
or when the bulk is not uniformly doped. See {ref}`L2 <limit-l2>` and {ref}`L3 <limit-l3>` in {doc}`../limits`.

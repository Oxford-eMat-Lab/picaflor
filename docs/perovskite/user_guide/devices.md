# Devices

Units on this page: cm, s, V, eV, cm⁻³, A/cm². Every field with its unit and default is on
{doc}`../reference/parameters`.

## Layers

A stack is an electron transport layer (ETL), the perovskite and a hole transport layer (HTL), between two metals. The
light enters through the ETL or the HTL (the generation says which).

**The perovskite** ({class}`~picaflor.pvk.device.Perovskite`) has its thickness, permittivity, band edges and effective
densities of states, the diffusivities of electrons and holes (D = μV_T), the mean vacancy density N₀ (`vacancy_density`,
also the density of the immobile counter-charge) and the vacancy diffusivity D_I. Recombination: SRH lifetimes `tau_n`,
`tau_p` (infinite by default: no SRH; both must be finite for the SRH term) and the radiative coefficient `radiative`
(cm³/s).

**A transport layer** ({class}`~picaflor.pvk.stack.StackLayer`) has both bands (`Ec`, `Ev`, `Nc`, `Nv`), its permittivity and
`doping`: positive for donors (an ETL), negative for acceptors (an HTL), 0 for an undoped layer. Then:

- `majority_mobility` (cm²/(V s)): with it on both layers the solver solves the layers' majority carriers (the default);
  without, they are held flat at their contacts' quasi-Fermi levels and `PVKFlatLayersWarning` is given
  ({ref}`LP9 <limit-lp9>`);
- `minority_mobility` with `lifetime` (s) or `radiative` (cm³/s): the layer's minority-carrier loss as a skin, its J₀
  computed from the state; or `j0` (A/cm²) given directly; with neither, no minority loss ({ref}`LP8 <limit-lp8>`).

## The cell

{class}`~picaflor.pvk.stack.PVKStackDevice` assembles the layers with:

- `temperature` (K, default 298.15): the thermal voltage ({ref}`LP5 <limit-lp5>`);
- `generation`: a function of the depth z in the perovskite (cm⁻³ s⁻¹), 0 at the ETL interface; None for a dark cell
  ({doc}`optics`);
- `recombination_etl`, `recombination_htl`: {class}`~picaflor.pvk.device.InterfaceRecombination` (v_n, v_p in cm/s) at each
  interface, with both densities taken on the perovskite side; its optional `ion_coupling` lets the velocities follow
  the ions (section "Interface velocities set by the ions" below);
- `fixed_charge_etl`, `fixed_charge_htl`: a sheet of fixed charge at each interface, in elementary charges per cm²,
  either sign (default 0; section "Fixed charge at the interfaces" below);
- `barrier_etl`, `barrier_htl`: None for an ohmic contact, else the distance B (eV) of the metal's Fermi level below the
  conduction band of the adjacent layer (a Schottky contact, the convention of ChargeTransport.jl for both contacts);
- `vacancy_limit`: None for Boltzmann vacancies, else the ceiling N_a of the vacancy density ({ref}`LP3 <limit-lp3>`);
- `second_species`: None (one mobile ionic species), else a second one (section "A second ionic species" below);
- `statistics`: `"boltzmann"` (default), `"fermi-dirac"` or `"fermi-dirac-bednarczyk"` for electrons and holes
  ({doc}`../modelling/statistics`, {ref}`LP4 <limit-lp4>`). Change it when a layer is degenerate (a density near its
  effective density of states).

A few properties of the device of the quickstart:

```python
print(f"n_i = {dev.ni:.3e} cm-3, Debye length {1e7 * dev.debye_length:.2f} nm, "
      f"lambda = {dev.validity()['lambda']:.4f}")
print(f"skin J0 (closed form): ETL {dev.skin_j0(dev.etl):.2e}, HTL {dev.skin_j0(dev.htl):.2e} A/cm2")
```

```text
n_i = 2.889e+04 cm-3, Debye length 1.46 nm, lambda = 0.0037
skin J0 (closed form): ETL 1.48e-24, HTL 6.14e-24 A/cm2
```

## Transport layers solved or flat

`PVKStack(majority=None)` (the default) solves the layers' majority carriers when both have `majority_mobility`, else
holds them flat with a warning. `majority="solved"` requires the mobilities; `majority="flat"` holds them flat and warns
only where the layer conducts too poorly, by the indicator J_gen R₀/(kT/q) of each layer
({doc}`../modelling/transport_layers`):

```python
import warnings
from picaflor.pvk import PVKFlatLayersWarning

flat = PVKStack(dev, majority="flat")
print("indicator J_gen R0 / kT:", ", ".join(f"{x:.1e}" for x in flat.flat_indicator()))
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    undoped = StackLayer(thickness=20e-7, eps_r=3.0, Ec=-3.4, Ev=-5.1, Nc=5e19, Nv=5e19, doping=0.0)
    PVKStack(PVKStackDevice(etl, pvk, undoped, temperature=T))
for x in w:
    print(type(x.message).__name__, x.message.limit)
```

```text
indicator J_gen R0 / kT: 9.4e-06, 1.9e-04
PVKFlatLayersWarning LP9
```

The flat option is 15 to 40 % faster per scan step; the full solve costs nothing extra at rest.

## Contacts with a barrier

A contact with a barrier takes the barrier height instead of the neutral potential of the layer; the triple-cation set
of the validation has 0.05 eV at the ETL and 2.95 eV at the HTL on undoped layers ({doc}`../reference/parameter_sets`).
For example, the quickstart's cell with a 0.4 eV barrier at the ETL's metal:

```python
import dataclasses

barrier = PVKStack(dataclasses.replace(dev, barrier_etl=0.4))
g = barrier.figures()
print(f"Voc {g['Voc']:.4f} V, FF {100 * g['FF']:.2f} %")
```

```text
Voc 1.1913 V, FF 84.34 %
```

The TiO2 doped to 10¹⁸ cm⁻³ screens the barrier within a few nanometres of the metal: V_oc is unchanged and the fill
factor falls by 0.02 points against the ohmic contact. On an undoped layer the same barrier sets the field across it.

## A second ionic species

By default the perovskite has one mobile species, the vacancies of `Perovskite`. A second one is added with
`second_species`, a {class}`~picaflor.pvk.stack.MobileIon`: its `charge` (+1 or −1), its mean `density` (cm⁻³, held on an
immobile background of the opposite charge), its `diffusivity` (cm²/s) and, optionally, a `limit` (the largest
density; None: Boltzmann). The two species may have the same charge or opposite charges; each keeps its own number
({doc}`../modelling/equations`, {ref}`LP2 <limit-lp2>`). States carry the second species as `ions2`, scans and
transients its number as `number2`. The impedance and the tandem take a cell with two species as they take one;
`frozen` and `frozen_iv` are given the state whose ions are held.

```python
import dataclasses
from picaflor.pvk import MobileIon

for charge in (+1, -1):
    ion = MobileIon(charge=charge, density=pvk.vacancy_density, diffusivity=0.1 * pvk.vacancy_diffusivity)
    two = PVKStack(dataclasses.replace(dev, second_species=ion))
    rest = two.rest(0.0)
    fw = two.scan(0.0, 1.2, 0.1, steps=200, start=rest)
    rv = two.scan(1.2, 0.0, 0.1, steps=200, start=fw.last)
    f, r = two.scan_figures(fw), two.scan_figures(rv)
    print(f"charge {charge:+d}: Pmax forward {1e3 * f['Pmax']:.2f}, reverse {1e3 * r['Pmax']:.2f} mW/cm2; at rest the "
          f"second species lies between {rest.ions2.min() / ion.density:.2f} and {rest.ions2.max() / ion.density:.2f} "
          f"of its mean, the vacancies between {rest.vacancies.min() / pvk.vacancy_density:.2f} and "
          f"{rest.vacancies.max() / pvk.vacancy_density:.2f}")
```

```text
charge +1: Pmax forward 14.68, reverse 15.02 mW/cm2; at rest the second species lies between 0.62 and 1.51 of its mean, the vacancies between 0.63 and 1.50
charge -1: Pmax forward 14.68, reverse 15.02 mW/cm2; at rest the second species lies between 0.65 and 1.55 of its mean, the vacancies between 0.65 and 1.54
```

With the vacancies alone the same scans give 14.65 and 15.01 mW/cm² and the vacancies lie between 0.51 and 1.74 of
their mean at rest: two species share the screening, so each is displaced less, and a species of charge −1 gathers
where the vacancies are depleted. In this illustrative set the sign of the second species changes the curve far less
than its density and diffusivity do.

## Interface velocities set by the ions

An {class}`~picaflor.pvk.device.IonCoupling` given to an interface law makes its velocities v_0 g(x), with x the density of
an ionic species at the interface over its mean ({doc}`../modelling/equations`): `species` (`"vacancy"` or `"second"`),
`form` (`"power"` with `gamma`, `"linear"` with `beta`, or a function with its derivative `dg`), `applies_to` (the
velocities it scales), `width` (None for the interface node, a width in nm or `"debye"` for a mean over that depth) and
optional bounds `v_min`, `v_max`. Here both interfaces get 10³ cm/s, fixed or proportional to the vacancy density:

```python
import dataclasses
from picaflor.pvk import InterfaceRecombination, IonCoupling

fixed = InterfaceRecombination(v_n=1e3, v_p=1e3)
coupled = InterfaceRecombination(v_n=1e3, v_p=1e3, ion_coupling=IonCoupling(species="vacancy", form="power", gamma=1.0))
for name, law in (("fixed velocities", fixed), ("v = v0 (c/c_mean)", coupled)):
    s = PVKStack(dataclasses.replace(dev, recombination_etl=law, recombination_htl=law))
    f = s.figures(step=0.05)
    st = s.rest(f["Voc"])
    print(f"{name}: Voc {f['Voc']:.4f} V, FF {100 * f['FF']:.2f} %; vacancies at the interfaces at Voc "
          f"{st.vacancies[0] / pvk.vacancy_density:.2f} (ETL) and {st.vacancies[-1] / pvk.vacancy_density:.2f} (HTL) of the mean")
```

```text
fixed velocities: Voc 1.1304 V, FF 80.77 %; vacancies at the interfaces at Voc 2.21 (ETL) and 0.34 (HTL) of the mean
v = v0 (c/c_mean): Voc 1.1290 V, FF 80.82 %; vacancies at the interfaces at Voc 2.19 (ETL) and 0.34 (HTL) of the mean
```

At V_oc the vacancies gather at the ETL, so the coupled velocities there are about twice v_0 and at the HTL a third of
it. The velocities are values of this illustration, not measured ones. The small-signal impedance and the reduced model
refuse a coupled interface ({ref}`LP34 <limit-lp34>`).

## Fixed charge at the interfaces

`fixed_charge_etl` and `fixed_charge_htl` put a sheet of fixed charge (elementary charges per cm², positive or negative)
at the node the perovskite shares with the layer ({doc}`../modelling/equations`). Here a sheet of ±10¹² cm⁻² at the ETL
interface, with both interfaces at 10³ cm/s:

```python
law = InterfaceRecombination(v_n=1e3, v_p=1e3)
base = dataclasses.replace(dev, recombination_etl=law, recombination_htl=law)
for q in (-1e12, 0.0, 1e12):
    s = PVKStack(dataclasses.replace(base, fixed_charge_etl=q))
    f = s.figures(step=0.05)
    st = s.rest(f["Voc"])
    print(f"Q_f at the ETL {q:+.0e} cm-2: Voc {f['Voc']:.4f} V, FF {100 * f['FF']:.2f} %; "
          f"at Voc n/p at the ETL interface {st.n[0] / st.p[0]:.2e}")
```

```text
Q_f at the ETL -1e+12 cm-2: Voc 1.1267 V, FF 81.65 %; at Voc n/p at the ETL interface 2.28e-02
Q_f at the ETL +0e+00 cm-2: Voc 1.1304 V, FF 80.77 %; at Voc n/p at the ETL interface 7.11e-02
Q_f at the ETL +1e+12 cm-2: Voc 1.1310 V, FF 81.61 %; at Voc n/p at the ETL interface 1.91e-01
```

The sheet bends the bands at the interface and changes n/p there; on this set the positive sheet raises V_oc by 0.6 mV and
the negative one lowers it by 3.7 mV. Which sign passivates depends on the carrier that limits the interface rate, on the
band offsets and on the ions, which move the compensating band bending to the other interface; the modelling page
explains the cases. The sheet densities are illustrative.

## A device of the reduced model

A device of the reduced model ({class}`~picaflor.pvk.device.PVKDevice`) converts with
{meth}`~picaflor.pvk.stack.PVKStackDevice.from_device`. The reduced model's transport layer has only its majority band, so
`other_band_edge` must be set and the minority carriers' effective density of states is given; interface velocities are
mapped from the reduced model's form (with the factors k_E, k_H) to the stack's. A `SelectiveContact` has no layer and is
refused.

```python
from picaflor.pvk import PVKDevice, TransportLayer

red = PVKDevice(TransportLayer(100e-7, 10.0, 1e18, 5e19, -4.0, other_band_edge=-5.8), pvk,
                TransportLayer(200e-7, 3.0, 1e18, 5e19, -5.1, other_band_edge=-3.4), temperature=T,
                generation=dev.generation)
conv = PVKStackDevice.from_device(red, etl_minority_dos=5e19, htl_minority_dos=5e19)
print(conv.etl.doping, conv.htl.doping, conv.etl.majority_mobility)
```

```text
1e+18 -1e+18 None
```

The converted layers have no mobilities, so a `PVKStack` of `conv` holds them flat with a warning; give
`majority_mobility` (and the skins' inputs) to solve them.

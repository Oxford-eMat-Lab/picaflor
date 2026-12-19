# Tandem on silicon

A two-terminal tandem: the perovskite stack on a silicon cell of picaflor, in series. The silicon cell is any picaflor
device, in one, two or three dimensions; it enters as its current–voltage curve under the light the top cell lets
through. The equations are on {doc}`../modelling/tandem`.

## The pieces

`silicon` is any picaflor device, here the PERC example file of the repository (`examples/data`, so the example runs from
the repository's root folder); `dev` is the `PVKStackDevice` of the {doc}`../quickstart`.

```python
import numpy as np
from picaflor.pvk import OpticalLayer, PVKStack, materials
from picaflor.pvk.tandem import BottomCurve, Interconnect, PVKTandem, tandem_optics
from picaflor.device import load_pc3d_file
import dataclasses

silicon = load_pc3d_file("examples/data/PERC 2D.txt")
m = materials.material
layers = [OpticalLayer(100e-7, m("TiO2_Sarkar"), "TiO2"), OpticalLayer(400e-7, m("MAPbI3_Phillips"), "MAPbI3"),
          OpticalLayer(200e-7, m("spiro_OMeTAD_Shirayama"), "spiro-OMeTAD"), OpticalLayer(20e-7, m("ITO_Minenkov"), "ITO")]
optics = tandem_optics(layers, 1, silicon, m("Si_Green"))          # the perovskite is layer 1 of the list

top = PVKStack(dataclasses.replace(dev, generation=optics.generation))
bottom = BottomCurve.from_device(silicon, transmission=optics.transmission, front_transmission=100.0)
tandem = PVKTandem(top, bottom, interconnect=Interconnect(resistance=1.0))

c = optics.currents()
print(f"reflected {c['reflected']:.2f}, perovskite {c['MAPbI3']:.2f}, into the silicon {c['transmitted']:.2f} mA/cm²")
```

```text
reflected 8.71, perovskite 21.81, into the silicon 20.73 mA/cm²
```

- {func}`~picaflor.pvk.tandem.tandem_optics` gives the generation of the perovskite and the transmittance into the
  silicon from one transfer-matrix calculation; `optics.currents()` is the photon balance (mA/cm²). The layer
  thicknesses of the example and the interconnect's 1 Ω cm² are illustrative.
  <!-- examples: expect PVKSubgapAbsorptionWarning -->
  Making the stack gives `PVKSubgapAbsorptionWarning` ({ref}`LP32 <limit-lp32>`): 10.6 % of the perovskite's
  21.81 mA/cm² comes from photons beyond 775 nm, more than 0.1 eV below the set's gap of 1.70 eV, where the
  MAPbI3_Phillips table still absorbs; that light does not reach the silicon.
- {class}`~picaflor.pvk.tandem.BottomCurve` holds the silicon cell's curve. `from_device` solves the device under the
  filtered light; `from_function` and the constructor take a curve of your own. Without optics, give `transmission` as a
  table ((nm, fraction), …) or a function of the wavelength.
- {class}`~picaflor.pvk.tandem.Interconnect` is the series element between the cells: a resistance and, with `j0`, a
  diode.

## Stabilised curve and scans

```python
f = tandem.figures()                       # Jsc, Voc, Pmax, FF, efficiency, Jsc_top, Jsc_bottom, limiting
curve = tandem.stabilised_iv(np.linspace(0.0, f["Voc"], 41))
h = tandem.hysteresis(0.1)                 # forward and reverse scans at 0.1 V/s and the hysteresis index
point = tandem.point(1.5)                  # one stabilised point: V, J, V_top, V_bottom, V_interconnect
print(f"J_sc {1e3 * f['Jsc']:.2f} mA/cm², V_oc {f['Voc']:.3f} V, FF {f['FF']:.3f}, efficiency {f['efficiency']:.2f} %, "
      f"limited by the {f['limiting']} cell")
print(f"at 1.5 V: J {1e3 * point.J:.2f} mA/cm², top cell {point.V_top:.3f} V, silicon {point.V_bottom:.3f} V; "
      f"hysteresis index at 0.1 V/s {h['HI']:.4f}")
```

```text
J_sc 13.40 mA/cm², V_oc 1.836 V, FF 0.891, efficiency 21.93 %, limited by the bottom cell
at 1.5 V: J 13.40 mA/cm², top cell 1.167 V, silicon 0.347 V; hysteresis index at 0.1 V/s -0.0010
```

The silicon cell limits here: the top cell stays near its open circuit (1.167 V) at every tandem voltage up to about
1.6 V, so the tandem's hysteresis index is small, where the same top cell scanned alone at 1 V/s has 0.05
({doc}`simulations`; {doc}`../modelling/tandem`).

`figures` names the cell that limits the current. `scan` and `transient` march the tandem voltage in time with the
top cell's ions moving; every result carries the two cell voltages and the interconnect's drop at each point.

## Options

| option | argument | effect |
|---|---|---|
| luminescent coupling | `PVKTandem(coupling=η)` | the bottom cell collects the fraction η of the top cell's radiative recombination; η is an input |
| computed luminescent coupling | `PVKTandem(coupling=optics.coupling_profile(top))` | the share of the radiative recombination at each depth that enters the silicon, from the optics by reciprocity; `collection=` the share of it the silicon collects (default 1); `.eta` the depth mean |
| the silicon's front internal reflectance from the stack | `BottomCurve.from_device(front_internal=optics.front_internal(silicon))` | the two internal reflectances of the silicon's front (specular, diffuse) computed from the top stack in place of the file's; metal regions keep theirs; `.spec`, `.diff` the scalars, `.specular`, `.diffuse` the spectra |
| stored charge of the silicon | `BottomCurve.from_device(stored_charge=True)` | scans include the charging current dQ/dt of the wafer |
| reverse bias of the silicon | `BottomCurve.from_device(reverse=-1.5, reverse_step=0.05)` | the table starts at that voltage, the silicon cell solved below 0 V by the engine, so its own shunts and saturation currents give its reverse branch ({doc}`../../modelling/reverse_bias`) |
| a shunt and breakdown of the silicon | `shunt=`, `breakdown=`, `breakdown_exponent=` of `BottomCurve` | an added shunt and Miller's breakdown, for a bottom cell that limits the current (the engine has no breakdown, {ref}`L79 <limit-l79>`) |
| pyramids | `tandem_optics(texture="pyramids")` with `PVKTandem(area_factor=optics.area_factor)` | conformal layers on upright pyramids: two incidences, junction area √3 |
| pyramids, every path | `tandem_optics(texture=PyramidTexture(kind="regular"))` or `kind="random"` ({mod}`picaflor.pvk.texture`), with the same `area_factor` | every ray path at normal incidence with its polarisation: regular (111) pyramids in closed form, a random model texture by ray tracing (`rays`, `pyramids`, `height_spread`, `seed`, or one's own `positions`) |
| thickness average | `tandem_optics(thickness_average={3: [20e-7, 40e-7]})` or `{3: (thicknesses, weights)}` | the optics are the weighted mean over planar stacks with each thickness of layer 3 (an interface that is rough over lengths far above the wavelength); planar stacks only |
| graded interface | `tandem_optics(graded=GradedInterface(height, profile="linear", material=None))` | sublayers of an effective medium (Bruggeman) between the last layer and the silicon, for a texture small against the wavelength; `material` is the medium that fills the texture (default the last layer's: see {ref}`LP30 <limit-lp30>`); the silicon's part of the sublayers' absorption counts as light into the silicon |
| oblique incidence | `TransferMatrix(angle=, polarisation=)` | any angle, s, p or unpolarised light |
| light that changes in time | `tandem.transient(times, voltage, illumination=g, levels=[…])` with a {class}`~picaflor.pvk.tandem.SiliconBottom` | the silicon's curves are solved at the levels and interpolated in between |

`PVKStack.transient(load=f)` is the general form of the march with a circuit: `f(V, t)` is the current the circuit
carries at the cell voltage V ({doc}`protocols`).

## Quantum efficiency of the two cells

`top.eqe(optics)` is the top cell's quantum efficiency at the optics' wavelengths (the differential response to
monochromatic light on the bias light, {doc}`simulations`). The silicon cell's is the silicon engine's
(`Simulation(filtered(silicon, optics.transmission, 100.0)).eqe_accurate()`): the device that
{func}`~picaflor.pvk.tandem.filtered` returns takes the top cell's transmittance at each wavelength itself, not from the
wavelengths of its spectrum table.

## Relation to `picaflor.tandem`

{mod}`picaflor.tandem` is the tandem of the silicon engine with a lumped top cell (optical tables and a two-diode law):
steady, without ions. Use it when the top cell is known only by its diode parameters; use {mod}`picaflor.pvk.tandem`
when the top cell is a perovskite stack and its ions matter (scans, hysteresis, preconditioning).

## Limits

Current that spreads sideways between the cells and a transit time of the silicon's charge are not in the model
({ref}`LP28 <limit-lp28>`, {ref}`LP29 <limit-lp29>`). The silicon traces the light that returns to its front with its
own optics; without `front_internal` its front internal reflectances are the file's ({ref}`LP30 <limit-lp30>`). The
computed coupling has its own limits ({ref}`LP31 <limit-lp31>`).

# Temperature and free-carrier absorption

How to simulate a cell at another temperature with the silicon models that follow it, and how to add free-carrier
absorption. The models are described on {doc}`../modelling/temperature_models`,
{doc}`../modelling/temperature_device` and {doc}`../modelling/free_carrier_absorption`; the options with their values
on {doc}`../reference/temperature_options`. Example notebook 20 ({doc}`../tutorials/index`) goes through all of them.

The examples run from the root of the repository; the PERC 2D example has PC3D's temperature model disabled. They take
about a minute together.

## A cell at another temperature

Give the device a set of models that follow the temperature, then take the device to the temperature wanted:

```python
import dataclasses

from picaflor.device import load_pc3d_file
from picaflor.physics import Physics
from picaflor.simulate import Simulation

dev = load_pc3d_file("examples/data/PERC 2D.txt")          # entered for 25 °C
cell = dataclasses.replace(dev, physics=Physics.temperature_set(dopant="B"))
hot = cell.with_temperature(60.0)
iv = Simulation(hot).light_iv()
print(f"Voc {1000 * iv.voc:.1f} mV, efficiency {iv.efficiency:.2f} %")
```

`Physics.temperature_set()` holds Couderc's n_i pinned to 9.65 × 10⁹ cm⁻³ at 300 K, Schenk's band-gap narrowing,
Klaassen's mobility, the radiative coefficient of Nguyen 2014, the Auger law of Black 2026, the surface law
`skin_tlaw="nieff"` and the absorption law `optics_tlaw="green2022"`; `dopant="B"` (or `"P"`, `"As"`, `"Al"`) adds the
incomplete ionisation of Altermatt 2006. Override any field with a keyword:
`Physics.temperature_set(intrinsic="niewelt2022")`.

Always take a temperature from the device at the temperature its inputs were entered for, as above. Do not chain
conversions (`dev.with_temperature(60.0).with_temperature(25.0)`): the J0 tables are scaled from the temperature of the
device that holds them, and the rigid shift of the absorption edge (`optics_tlaw="eg_shift"`) is not reversible on the
table.

**Surfaces.** Keep `skin_tlaw="nieff"` (or PC3D's temperature model) whenever `ni_model` follows the temperature. A
device whose n_i rises with T while its J0 tables stay fixed gives a temperature coefficient of V_oc of the wrong sign,
without a warning ({ref}`L64 <limit-l64>`). For a surface whose J0 rises faster or slower than n_i,eff², add
`skin_gamma` and `skin_ea` ({doc}`../modelling/temperature_device`).

## Sweeps and temperature coefficients

```python
from picaflor import analysis

for row in analysis.temperature_sweep(cell, (25.0, 45.0, 65.0)):
    print(f"{row['temperature_c']:5.1f} °C  Voc {1000 * row['voc']:.1f} mV  efficiency {row['efficiency']:.2f} %")

coef, (low, high) = analysis.temperature_coefficients(cell, 25.0, delta=5.0)
print(f"dVoc/dT {1000 * coef['voc']:.3f} mV/K, efficiency {coef['efficiency']:.4f} %abs/K")
```

Both solve the light I–V of `cell.with_temperature(T)` at each temperature; the coefficients are central differences
over ±`delta`. A face given as a surface layout follows the temperature as its tables would: every region
gets the factors of the face's tables ({doc}`../modelling/temperature_device`).

## Choosing the models

Each model has its own field; set them on `Physics` or derive a variant with `with_`:

```python
import warnings

from picaflor.robust import ModelRangeWarning

ph = Physics(ni_model="sproul1993", ni_300=9.65e9, bgn="schenk1998", mobility="dorkel1981",
             radiative="altermatt2005", b_low="nguyen2014", intrinsic="altermatt1997",
             skin_tlaw="nieff", optics_tlaw="green2022")
cold = dataclasses.replace(dev, physics=ph).with_temperature(-90.0)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    Simulation(cold)
for w in caught:
    if isinstance(w.message, ModelRangeWarning):
        print(w.message.limit, "-", w.message)
```

At −90 °C the Dorkel–Leturcq mobility (200 to 600 K) is used outside its range: the simulation runs, with one
`ModelRangeWarning` that names the model, the temperature and the range ({ref}`L63 <limit-l63>`). The ranges are
{data}`picaflor.tmodels.RANGES`.

Notes:

- `ni_300` pins any `ni_model` other than `"input"` to a value at 300 K and keeps its temperature dependence.
- `ni_model="dos"`, both ionisation models, `statistics="fermi_dirac"` and the defect library need `dos_model`.
- The ionisation models need `dopant`, which must match the type of the bulk; the ionised density is that of
  equilibrium, also under injection ({ref}`L71 <limit-l71>`).
- Doping-only mobility models (`"lattice"`, `"masetti1983"`, `"arora1982"`, `"reggiani2002"`, `"mnatsakanov2004"`)
  do not depend on the carriers; Dorkel–Leturcq and Klaassen do. Mnatsakanov's law covers 50 to 1000 K and is a law of
  majority carriers ({ref}`L70 <limit-l70>`).
- `photon_recycling` needs `radiative` on. `"niewelt2022_planar"` and `"niewelt2022_diffuse"` are fits at 300 K of the
  wafer thickness; `"fell2021_planar"` and `"fell2021_diffuse"` compute the reabsorbed fraction at the device's
  temperature, thickness and carrier densities (250 to 350 K; {ref}`L76 <limit-l76>`). The function itself is
  {func}`~picaflor.tmodels.f_reabs_fell2021`.
- Your τn and τp describe SRH only once an Auger or radiative model is on ({doc}`extensions`).

## Defects and lifetime laws

```python
ph = Physics.temperature_set(dos_model="sentaurus_formula1", srh_defects=(("Fe_i", 1e12), ("Ti", 1e11)),
                             srh_tau_law="power", srh_tau_coeff=-1.5)
iv = Simulation(dataclasses.replace(dev, physics=ph).with_temperature(50.0)).light_iv()
print(f"Voc {1000 * iv.voc:.1f} mV")
```

The library holds chromium too, after two sources: `"Cr_i"` and `"CrB"` (Sun et al. 2014) and `"Cr_i_schmidt2007"`,
`"CrB_schmidt2007"` (Schmidt et al. 2007). {func}`~picaflor.tmodels.defect_level` gives a level and its lifetimes:

```python
from picaflor import tmodels

for name in ("CrB", "CrB_schmidt2007"):
    et, tn0, tp0 = tmodels.defect_level(name, 1e11, 300.0, "passler2002", "green1990", "none")
    print(f"{name}: E_t - E_i {et:+.3f} eV, tau_n0 {1e6 * tn0:.0f} us, tau_p0 {1e6 * tp0:.0f} us")
```

`srh_defects` adds levels of the library ({ref}`defect library <temperature-defect-library>`), each with its own capture law;
`srh_tau_law` makes the device's τn, τp (entered at 300 K), its `srh_levels` and the boron–oxygen level follow the
temperature. {func}`~picaflor.tmodels.level_from_ec` turns a depth below the conduction band into the `E_t − E_i` that
`srh_levels` takes.

## A full cell at another temperature

Build the unit-cell and edge tables from the device at the temperature, and give the metal grid the temperature
coefficient of its metal:

```python
import numpy as np

from picaflor import fullcell as fc
from picaflor import tmodels
from picaflor.fullcell_workflow import full_cell

unit = dataclasses.replace(dev, physics=Physics.temperature_set(), series_r=0.0)
pitch = 2 * unit.width_mm / 10.0                       # cm
case = fc.FullCellCase(fc.Outline(2.0, 20 * pitch), 10, 20, name="illustrative grid")
for j in range(20):
    y = (j + 0.5) * pitch
    case.lines.append(fc.Line("finger", 0.0, y, 2.0, y, w0=30e-4, height=15e-4, rho=3.0e-6, contact="table"))
case.lines.append(fc.Line("busbar", 0.0, 0.0, 0.0, 20 * pitch, w0=0.05, height=15e-4, rho=3.0e-6, contact="none",
                          on_boundary=True, feed="start", shade_width=0.0, rho_c=1e-3))
volts = tuple(np.round(np.arange(0.0, 0.741, 0.02), 3))
grid = tmodels.fullcell_case_at_temperature(case, 50.0, reference_c=25.0, tcr="Ag")
r = full_cell(unit.with_temperature(50.0), grid, voltages=volts)
print(f"50 °C: efficiency {r['iv']['Eff']:.2f} %")
```

`tcr` takes `"Ag"`, `"Cu"`, `"Al"` ({data}`picaflor.tmodels.TCR`), a number in 1/K, or a mapping from a line's `family` to
either; `sheet_tcr` does the same for the sheets; contact resistivities are left as given ({ref}`L74 <limit-l74>`). The
grid above is illustrative. A full cell takes about half a minute.

## Free-carrier absorption

**A heavily doped region given by its sheet densities.** Here 3 × 10¹⁵ electrons per cm² at the front (an
illustrative value), the bulk's own carriers included:

```python
ph = Physics.temperature_set().with_(fca_model="baker_finch2014", fca_front=(3e15, 0.0))
lossy = dataclasses.replace(dev, physics=ph)
g0 = Simulation(dataclasses.replace(dev, physics=Physics.temperature_set())).g_tot
g1 = Simulation(lossy).g_tot
print(f"generation lost to free carriers: {100 * (1 - g1 / g0):.2f} %")

from picaflor.analysis import optical_balance
rat = optical_balance(Simulation(lossy), 1100.0)                  # photon fluxes at one wavelength
print(f"at 1100 nm: {100 * rat['A_fca'] / rat['incident']:.2f} % of the incident light to free carriers")
```

`fca_rear` takes the region at the rear in the same form; `fca_bulk=False` leaves out the bulk's carriers.
`fca_model="sturm_reaves1992"` is the law of lightly doped silicon and injected carriers. Baker-Finch's fit is at 300 K;
by default it is multiplied by T/300, an assumption (`fca_t_law="none"` to leave it out; {ref}`L66 <limit-l66>`).

**Regions with their own sheet densities.** A face whose surface tables or layout have regions of different sheet
resistance can give each its own free carriers. In the PERC example the rear contact columns have 100 Ω/sq; here
2 × 10¹⁵ holes per cm² under them only (an illustrative value), the rest of the rear without:

```python
local = Physics.temperature_set().with_(fca_model="baker_finch2014", fca_bulk=False,
                                        fca_rear_by_sheet=((100.0, 0.0, 2e15),))
whole = local.with_(fca_rear_by_sheet=(), fca_rear=(0.0, 2e15))
plain = Simulation(dataclasses.replace(dev, physics=Physics.temperature_set())).g_tot
for label, ph_k in (("under the contacts", local), ("whole rear", whole)):
    g = Simulation(dataclasses.replace(dev, physics=ph_k)).g_tot
    print(f"{label}: {100 * (1 - g / plain):.4f} % of the generation")
```

A row is (sheet resistance in Ω/sq, signed as in the surface tables, N_e, N_h in cm⁻²); a region takes the row whose
sheet resistance equals its own, and the others keep `fca_front` or `fca_rear`. `fca_front_by_sheet` does the same at
the front ({doc}`../modelling/free_carrier_absorption`).

**A region from picaflor-s.** A solved picaflor-s region gives its free carriers in the form the option takes: the sheet
densities, and for a planar region the depth profile, which resolves the competition with band-to-band absorption
inside the region:

```python
from picaflor_s import PC3S, PC3SDevice

region = PC3S(dataclasses.replace(PC3SDevice(), resolution=40, texture_type="Planar", illumination="Dark",
                                  voltage=0.0))
region.solve()
carriers = region.free_carriers()
print(f"{carriers['sheet'][0]:.3e} electrons per cm², {len(carriers['profile'])} rows")
profiled = dataclasses.replace(dev, physics=Physics.temperature_set().with_(fca_model="baker_finch2014",
                                                                             fca_front=carriers["profile"]))
```

**The bulk's carriers from the solution.** `fca_dn` is one excess density for the bulk's absorption;
{func}`~picaflor.tmodels.fca_coupled_solve` takes it from the solution instead, at one operating point:

```python
from picaflor import tmodels

sim = Simulation(profiled)
sc, info = tmodels.fca_coupled_solve(sim, 0.0)                         # short circuit
oc, info_oc = tmodels.fca_coupled_solve(sim, 0.65, open_circuit=True)  # open circuit, from 0.65 V
print(f"Jsc {1000 * sc.j_terminal:.3f} mA/cm², mean Δn {info['dn']:.2e} cm⁻³, {info['passes']} passes")
print(f"Voc {1000 * oc.voc_contacts:.1f} mV, mean Δn {info_oc['dn']:.2e} cm⁻³")
```

It uses the volume mean of the excess density, not its profile ({ref}`L68 <limit-l68>`).

**The spectrum-table form.** {func}`~picaflor.tmodels.device_with_fca` writes the absorption into the spectrum table of
a copy of the device, the regions spread over the wafer: for optics that read the table without PC3D's pass optics,
such as the generation given to an edge table. Apply `with_temperature` first.

```python
table_form = tmodels.device_with_fca(dev.with_temperature(25.0), front_sheet=(3e15, 0.0))
```

**Text-Z optics.** With `fca_model` set, the generation of Text-Z optics carries the free-carrier absorption, and
{meth}`TextZ.j_fca <picaflor.textz.TextZ.j_fca>` gives the current it takes:

```python
from picaflor.textz import TextZ

tz = TextZ(t_ext=0.93, model="green", n=3.6)
front = dataclasses.replace(dev, physics=Physics.temperature_set().with_(fca_model="baker_finch2014",
                                                                          fca_front=(3e15, 0.0)))
print(f"J_G {1000 * tz.jg(front):.2f} mA/cm², free carriers {1000 * tz.j_fca(front):.2f} mA/cm²")
```

Text-Z spreads the surface regions over the thickness with the bulk and takes one region per face: rows per sheet
resistance are refused ({ref}`L67 <limit-l67>`).

`cell1d` and a given generation profile are without the option; with a given profile the engine warns
({ref}`L72 <limit-l72>`).

## picaflor-s

The picaflor-s options (`ni_model`, `auger_model`, `ionization="altermatt2006"`, `fca_model`, `with_temperature`) are on
{doc}`../picaflor_s/user_guide/temperature`.

## Messages

| message | meaning | entry |
|---|---|---|
| `ModelRangeWarning` | a model is used outside the temperature range its source states | {ref}`L63 <limit-l63>` |
| a `UserWarning` that `fca_model` does not change a given generation profile | the device has a given generation profile | {ref}`L72 <limit-l72>` |
| `ValueError` naming the wafer thickness of photon recycling | Niewelt's fits: the thickness is outside 1 µm to 1 mm; Fell's model: a thickness ≤ 0 | {ref}`L76 <limit-l76>` |
| `ValueError` that Text-Z optics need one region per face | `fca_*_by_sheet` with Text-Z optics | {ref}`L67 <limit-l67>` |

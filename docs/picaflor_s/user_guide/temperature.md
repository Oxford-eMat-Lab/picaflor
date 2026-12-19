# Temperature and free-carrier absorption

The picaflor-s options that make more of the model follow the temperature, and free-carrier absorption in the
photogeneration. The models are on {doc}`../modelling/temperature`; the fields on {doc}`../reference/parameters`.
Each option is off at its default, where picaflor-s is PC3S. The examples use the default emitter on a planar surface
(a one-dimensional solve) and take a few seconds; a textured surface takes the same options.

## Intrinsic density and Auger recombination

```python
import dataclasses

from picaflor_s import PC3S, PC3SDevice

base = dataclasses.replace(PC3SDevice(), texture_type="Planar", voltage=0.5, resolution=40)
r0 = PC3S(base).solve().total_recombination
for model in ("niewelt2022", "black2026", "altermatt1997", "sentaurus"):
    r = PC3S(dataclasses.replace(base, auger_model=model)).solve().total_recombination
    print(f"auger_model={model!r}: {r / r0:.3f} of the constant coefficients")
```

`ni_model` takes a published fit of n_i(T) (`"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"`), pinned
to `ni25` at 25 °C; `auger_model` an Auger law evaluated from the local densities at the device temperature in place of
`auger_n` and `auger_p`. picaflor-s does not warn when a fit is used outside its temperature range
({ref}`LS18 <limit-ls18>`, {ref}`LS19 <limit-ls19>`).

## Dopant ionisation

```python
full = PC3S(dataclasses.replace(base, nc=2.86e19, nv=3.1e19)).solve().total_recombination
partial = PC3S(dataclasses.replace(base, nc=2.86e19, nv=3.1e19, ionization="altermatt2006",
                                   donor="P", acceptor="B")).solve().total_recombination
print(f"with the Altermatt 2006 ionisation: {partial / full:.3f} of full ionisation")
```

`ionization="altermatt2006"` needs `nc` and `nv`; `donor` is `"P"` or `"As"`, `acceptor` `"B"` or `"Al"`
({ref}`LS20 <limit-ls20>`). `ionization="incomplete"` is the fixed-level form with your own levels ({doc}`../modelling/statistics`).

## A device at another temperature

```python
cool = PC3SDevice(ni_model="sproul1993", nc=2.86e19, nv=3.1e19)        # inputs entered for 25 °C
hot = cool.with_temperature(50.0, dos="green1990", auger="altermatt1997", srh_law="power", srh_coeff=-1.5,
                            optics="green2022")
res = PC3S(dataclasses.replace(hot, texture_type="Planar", voltage=0.5, resolution=40)).solve()
print(f"{hot.temperature_c:.0f} °C: nc {hot.nc:.3e} cm⁻³, total recombination {res.total_recombination:.3e}")
```

{meth}`~picaflor_s.device.PC3SDevice.with_temperature` converts the inputs that hold at one temperature only: `nc` and `nv`
(`dos="green1990"` or `"t32"`; they are 0, unused, unless set for Fermi–Dirac statistics or incomplete
ionisation), `auger_p` (`auger="altermatt1997"`), the SRH lifetimes (`srh_law` with `srh_coeff`) and
the absorption column (`optics="green2022"`). Each conversion is a ratio of its law at the two temperatures; take a
temperature from the device at the temperature its inputs were entered for, not through a chain.

## Free-carrier absorption

```python
lit = dataclasses.replace(PC3SDevice(), texture_type="Planar", resolution=40, illumination="Light", voltage=0.0)
plain = PC3S(lit)
plain.solve()
lossy = PC3S(dataclasses.replace(lit, fca_model="baker_finch2014"))
lossy.solve()
n_mean, p_mean = lossy.fca_mean_densities()
print(f"generation lost to free carriers: {100 * (1 - lossy.total_generation / plain.total_generation):.2f} %, "
      f"{lossy.fca_passes} passes, mean n {n_mean:.2e} cm⁻³")
```

`fca_model` (`"baker_finch2014"` or `"sturm_reaves1992"`, with `fca_t_law` as in the silicon engine) absorbs the light
with the free carriers of the region at their mean density; `solve()` computes the generation again from the solved
densities ({ref}`LS21 <limit-ls21>`).

**The free carriers for a wafer simulation.** After a solve, {meth}`~picaflor_s.solver.PC3S.free_carriers` returns the
region's free carriers above the wafer's background in the form picaflor's `Physics.fca_front` and `fca_rear` take:

```python
region = PC3S(dataclasses.replace(PC3SDevice(), resolution=40, texture_type="Planar", illumination="Dark",
                                  voltage=0.0))
region.solve()
carriers = region.free_carriers()
print(f"sheet {carriers['sheet'][0]:.3e} electrons and {carriers['sheet'][1]:.3e} holes per cm²")
print(f"profile of {len(carriers['profile'])} rows to {carriers['profile'][-1][0]:.2f} µm")
```

`sheet` is (N_e, N_h) in cm⁻²; `profile` (planar regions only) rows (z in µm, n, p in cm⁻³); `mean` the mean densities
of all carriers of the region. A dark solve gives them without injection. Pass `carriers["profile"]` or
`carriers["sheet"]` to picaflor ({doc}`../../user_guide/temperature`).

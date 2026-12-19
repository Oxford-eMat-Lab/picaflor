# Optics

Units on this page: cm for thicknesses, nm for wavelengths, cm⁻³ s⁻¹ for the generation, cm⁻² s⁻¹ for photon fluxes,
A/cm² (printed in mA/cm²). The generation is a function of the depth z in the perovskite (0 at the ETL interface),
given as `PVKStackDevice.generation`. Light absorbed in the transport layers, the electrodes and the glass generates no
carriers ({ref}`LP12 <limit-lp12>`).

## Beer–Lambert

{func}`~picaflor.pvk.device.beer_lambert` takes a photon flux (cm⁻² s⁻¹), an absorption coefficient (cm⁻¹), the perovskite's
thickness and the side of the light: G(z) = Φα e^{−αz} through the ETL, Φα e^{−α(b−z)} through the HTL. The parameter
sets of the validation use it.

## Transfer matrices

{func}`~picaflor.pvk.optics.tmm_generation` computes G(z) of the perovskite in a coherent stack at normal incidence
({doc}`../modelling/optics`), with an optional incoherent superstrate (glass) on the side of the light. The layers are
{class}`~picaflor.pvk.optics.OpticalLayer` (thickness in cm, the index as a complex number, a function of the wavelength
in nm, or a table (wavelengths, n, k)), listed from the ETL side to the HTL side whichever side the light enters; the
perovskite is given by its index in the list. {func}`~picaflor.pvk.optics.am15_photon_flux` gives the photon flux per
wavelength bin of PC3D's AM1.5 table, or, with a spectrum named (`am15_photon_flux(lam, "AM1.5G")`), of the ASTM
G173-03 spectrum in bins of any grid ({doc}`../modelling/optics`). The measured optical constants of {mod}`picaflor.pvk.materials` are listed on
{doc}`../reference/optical_constants`.

The quickstart's cell under glass, with an ITO front electrode and a gold back contact (100 nm and 80 nm, illustrative):

```python
import dataclasses
from picaflor.pvk import OpticalLayer, am15_photon_flux, tmm_generation
from picaflor.pvk import materials

lam, phi = am15_photon_flux()
keep = (lam >= 310) & (lam <= 895)                    # inside every table's range
lam, phi = lam[keep], phi[keep]
names = ["ITO_Konig", "TiO2_Sarkar", "MAPbI3_Ball", "spiro_OMeTAD_Shirayama", "Au_McPeak"]
d = [100e-7, 100e-7, 400e-7, 200e-7, 80e-7]
layers = [OpticalLayer(x, materials.material(m), name=m) for x, m in zip(d, names)]
glass = OpticalLayer(0.1, materials.material("soda_lime_Rubin"))
G = tmm_generation(layers, 2, lam, phi, through="ETL", superstrate=glass)

q = 1.602176634e-19
tm = G.matrix
print(f"incident {1e3 * q * phi.sum():.2f} mA/cm2: reflected {1e3 * q * phi @ tm.R:.2f}, "
      f"glass {1e3 * q * phi @ tm.A_superstrate:.2f}")
for j, m in enumerate(names, start=1):
    print(f"  absorbed in {m}: {1e3 * q * phi @ tm.absorption(j, points=256):.2f} mA/cm2")
```

```text
incident 32.55 mA/cm2: reflected 3.22, glass 0.74
  absorbed in ITO_Konig: 0.35 mA/cm2
  absorbed in TiO2_Sarkar: 0.10 mA/cm2
  absorbed in MAPbI3_Ball: 28.02 mA/cm2
  absorbed in spiro_OMeTAD_Shirayama: 0.00 mA/cm2
  absorbed in Au_McPeak: 0.12 mA/cm2
```

The photon current absorbed in the perovskite, q∫G, is `q * G.absorbed`. With the device's generation replaced:

```python
optical = PVKStack(dataclasses.replace(dev, generation=G))
f = optical.figures(step=0.05)
print(f"q int G {1e3 * q * G.absorbed:.3f} mA/cm2; Jsc {1e3 * f['Jsc']:.3f} mA/cm2, Voc {f['Voc']:.4f} V, "
      f"FF {100 * f['FF']:.2f} %")
```

```text
q int G 28.019 mA/cm2; Jsc 27.987 mA/cm2, Voc 1.2173 V, FF 84.84 %
```

The parameter set's own Beer–Lambert generation (9.4 × 10¹⁶ cm⁻² s⁻¹ at α = 1.3 × 10⁵ cm⁻¹) gives J_sc = 14.96 mA/cm²;
the measured constants under the AM1.5 spectrum give 27.99 mA/cm² for the same cell.

<!-- examples: expect PVKSubgapAbsorptionWarning -->
Making this stack gives `PVKSubgapAbsorptionWarning` ({ref}`LP32 <limit-lp32>`): the set's band gap is 1.70 eV, and
the MAPbI3 table still absorbs beyond 775 nm, more than 0.1 eV below it. That light is part of the 28.02 mA/cm²
(section "Absorption below the gap" below).

## Light through the HTL

With `through="HTL"` the list is reversed internally: the light meets the last layer first, and `n_in`, `n_out` are the
media on the HTL and ETL sides. The superstrate is on the side of the light.

## Other materials

C60, PCBM, PTAA and other layers have no table in the module ({ref}`LP14 <limit-lp14>`). Give a layer's index from a
published measurement as a table, `OpticalLayer(thickness, (wavelengths_nm, n, k))`, or a function of the wavelength in
nm returning n + ik, and cite its source. A wavelength outside a table raises `ValueError`.

## Absorption below the gap

An optical table is used as it is given ({ref}`LP32 <limit-lp32>`). If the perovskite's table absorbs below the band
gap of the stack it is used with, that light generates carriers and does not reach what lies behind the perovskite.
`PVKStack` gives `PVKSubgapAbsorptionWarning` when more than 1 % of the generation comes from photons more than 0.1 eV
below the gap, and keeps the numbers as `stack.subgap`; `subgap_absorption(generation, gap)` returns them for a
generation made by `tmm_generation` or `tandem_optics`:

```python
from picaflor.pvk import subgap_absorption
report = subgap_absorption(G, dev.absorber.Ec - dev.absorber.Ev)
print(f"beyond {report.cutoff:.0f} nm: {report.below:.3f} of {report.total:.3f} mA/cm2 ({100 * report.fraction:.2f} %)")
```

```text
beyond 775 nm: 4.950 of 28.019 mA/cm2 (17.67 %)
```

Whether the absorption is real is for the user of the table to decide; to leave it out, give the layer an index
whose extinction coefficient is zero beyond the gap.

## Other generation profiles

Any function of z in cm⁻³ s⁻¹ is accepted as `generation`, for example a profile computed elsewhere (a textured front,
oblique light; {ref}`LP13 <limit-lp13>`) and interpolated on the perovskite's depth. The `illumination` factor of the
states, scans and protocols scales it.

# Coatings and illumination

## Building a coating stack

`coating` is PC3S's 6 × 3 table: one column per layer, **column 0 next to the silicon**, rows d (nm), n at 2 eV,
dn/dE (eV⁻¹), E_g (eV), k_band, k_FCA ({doc}`../modelling/optics`). Build it with
{func}`~picaflor_s.defaults.coating_table` from up to three (material, thickness) pairs, innermost first:

```python
from picaflor_s.defaults import coating_table, COATINGS

coat = coating_table([("Al2O3 (Malitson-Dodge 1972, o)", 5.0),    # next to Si
                      ("SiN 2.1 (PC3S example)", 75.0)])          # outer layer
dev = replace(dev, coating=coat)
print(list(COATINGS))      # the named parameter sets
```

| name | n(2 eV) | source |
|---|---|---|
| `"SiO2 (PC3S example)"` | 1.45 | PC3S's saved example |
| `"SiN 2.1 (PC3S example)"` | 2.1 (dn/dE 0.2, absorbing above 2.5 eV) | PC3S's saved example |
| `"SiO2 (Malitson 1965)"` | from the Sellmeier formula | fused silica |
| `"Al2O3 (Malitson-Dodge 1972, o)"` | from the Sellmeier formula | sapphire, ordinary ray |
| `"MgF2 (Dodge 1984, o)"` | from the Sellmeier formula | ordinary ray |
| `"Si3N4 (Philipp 1973)"` | from the Sellmeier formula | stoichiometric nitride |

The Sellmeier-derived sets take the value and slope of n at 2 eV and k = 0; PC3S's linear n(E) departs from the full
curve away from 2 eV ({func}`~picaflor_s.defaults.sellmeier_index` gives it). Deposited films (ALD AlOₓ, PECVD SiNₓ of
other compositions, a-Si:H, ITO) differ from these bulk values: use your own parameters.

## Your own optical data

A layer can be given as five numbers instead of a name — (n at 2 eV, dn/dE, E_g, k_band, k_FCA):

```python
asi = (4.3, 0.3, 1.7, 3.0, 0.0)          # a-Si:H-like (illustrative), SHJ tutorial
ito = (1.95, -0.1, 3.8, 1.0, 0.0008)     # ITO-like (illustrative)
coat = coating_table([(asi, 10.0), (ito, 75.0)])
```

To use measured n(λ), k(λ), choose the five numbers so that PC3S's formulas follow your data over the wavelengths that
matter (300–1200 nm): n(2 eV) and dn/dE from the slope of n against E = 1239.84/λ near 2 eV; E_g and k_band from the
onset and rise of k at short wavelength; k_FCA from k in the infrared. Plot the formulas over your data before using
them (the SHJ tutorial plots n and k of its two layers).

```{note}
**Planned.** A coating stack built directly from tabulated n(λ), k(λ) per layer
(arrays or a λ–n–k text file, any number of layers), and a helper that fits PC3S's parameters to such data, with an
example notebook on building a stack from your own n, k data. picaflor-s 2.0 has the five-number form above.
```

## The encapsulant

`encapsulation_index` is the medium above the stack: 1 for air (default), about 1.5 for glass or EVA. It changes the
reflection and the refraction into silicon; the encapsulant's own absorption is not modelled.

## Illumination

| field | meaning |
|---|---|
| `illumination` | `"Light"` or `"Dark"`: whether {meth}`~picaflor_s.PC3S.solve` computes the generation |
| `spectrum_select` | `"Spectrum"`, `"Mono"` or `"Both"` |
| `spectrum` | (rows, 4): λ (nm), W/m² per bin, α of Si (cm⁻¹), n of Si; default PC3S's AM1.5G table |
| `front_suns` | multiplier of the spectrum's powers |
| `mono_lambda`, `front_power` | monochromatic wavelength (nm) and power (W/cm²) |
| `spectral_lambdas` | wavelengths of the Spectral macro's output (default 300–1200 nm, 50 nm steps) |

The spectrum table also carries the silicon optical constants; replace columns 2 and 3 to use other data for silicon.

## Optics without a solve

{meth}`~picaflor_s.PC3S.photogeneration` gives the optics of one wavelength without solving the electrical problem:

```python
s = PC3S(dev)
R, A, G = s.photogeneration(600.0, 0.001)   # λ in nm, power in W/cm²
```

R and A are the reflected and coating-absorbed fractions after two bounces; G is the generation at every node
(cm⁻³ s⁻¹). {meth}`~picaflor_s.PC3S.arc` gives the planar stack's R and T for one polarisation and incidence angle. The
tutorials use these to compute reflectance spectra, parasitic absorption and the current lost to each.

## Rear surfaces

PC3S illuminates the surface from outside. For a rear surface leave the light off and do not use the Spectral macro;
the optics of a rear (light arriving from the wafer) is outside PC3S.

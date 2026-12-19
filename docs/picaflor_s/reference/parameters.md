# Input parameters

Every field of {class}`~picaflor_s.device.PC3SDevice`: meaning and unit, default (PC3S's saved example), the
cell of the PC3S v1.0 workbook it corresponds to, and its key in a PC3S device file (`picaflor_s.` keys are
picaflor-s's additions, ignored by PC3S). Generated from the code by `tools/make_picaflor_s_reference.py`.

## Texture

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `texture_type` | `"Planar"`, `"Grooves"` (2D V-grooves), `"Pyramids"` or `"Inverted"` pyramids | `"Pyramids"` | Device!B5 | `Device.TextureType` |
| `texture_angle_deg` | facet angle to the wafer plane, degrees (54.7 = (111) facets on (100) Si) | `54.7` | Device!J5 | `Device.TextureAngle` |
| `texture_depth_um` | height of the texture features (valley to peak), µm | `3` | Device!D5 | `Device.TextureDepth` |
| `base_height_um` | thickness of planar silicon below the texture valleys included in the domain, µm | `2` | Device!G5 | `Device.BaseHeight` |

## Diffusion

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `diffusion_type` | dopant type of the diffused surface layer: `"n-type"` or `"p-type"` | `"n-type"` | Device!B8 | `Device.DiffusionType` |
| `diffusion_shape` | `"gaussian"` (fixed dose, drive-in), `"erfc"` (constant surface concentration) or `"none"` | `"gaussian"` | Device!J8 | `Device.DiffusionShape` |
| `diffusion_peak` | surface dopant concentration the diffusion would give on a planar surface, cm⁻³ | `2e19` | Device!D8 | `Device.DiffusionPeak` |
| `diffusion_depth_um` | diffusion depth parameter √(4Dt), µm | `0.3` | Device!G8 | `Device.DiffusionDepth` |

## Wafer

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `doping_type` | wafer (background) doping type: `"p-type"` or `"n-type"` | `"p-type"` | Device!B10 | `Device.BaseDopingType` |
| `doping` | wafer doping, cm⁻³ (magnitude) | `1e16` | Device!D10 | `Device.BaseDoping` |
| `tau_n_us` | SRH electron lifetime, µs | `10` | Device!C18 | `Device.TauN` |
| `tau_p_us` | SRH hole lifetime, µs | `100` | Device!C19 | `Device.TauP` |

## Surface: passivation and charge

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `s_peak` | surface recombination velocity at the peaks, cm/s | `1000` | Device!D16 | `Device.PeakSRV` |
| `s_valley` | surface recombination velocity at the valleys, cm/s | `1000` | Device!H16 | `Device.ValleySRV` |
| `s_shape` | variation of S from peak to valley: `"Uniform"`, `"Linear"` or `"Log"` | `"Uniform"` | Device!K16 | `Device.SRVshape` |
| `charge_peak` | fixed charge density in the dielectric at the texture peaks, cm⁻² (signed, q units) | `1e12` | Device!D13 | `Device.PeakCharge` |
| `charge_valley` | fixed charge density at the texture valleys, cm⁻² | `1e12` | Device!H13 | `Device.ValleyCharge` |
| `charge_shape` | variation of the charge from peak to valley: `"Uniform"`, `"Linear"` or `"Log"` | `"Uniform"` | Device!K13 | `Device.ChargeShape` |

## Material

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `ni25` | intrinsic carrier density at 25 °C, cm⁻³ (scaled to `temperature_c`) | `8.56e9` | Device!G18 | `Device.Intrinsic25C` |
| `temperature_c` | temperature, °C | `25` | Device!O16 | `Device.Temperature` |
| `permittivity` | relative permittivity of silicon used in Poisson's equation | `11.9` | Device!O13 | `Device.Permittivity` |
| `auger_p` | Auger coefficient of the hole term Cp, cm⁶/s | `9.9e-32` | Device!K18 | `Device.AugerP` |
| `auger_n` | Auger coefficient of the electron term Cn, cm⁶/s | `2.2e-31` | Device!K19 | `Device.AugerN` |
| `vp_slope` | band-gap narrowing in the valence band: slope of Vp = slope·ln(NA/onset), V | `0.014` | Device!O20 | `Device.ValenceBGNslope` |
| `vp_onset` | acceptor density above which valence-band narrowing starts, cm⁻³ | `1.4e17` | Device!O21 | `Device.ValenceBGNonset` |
| `vn_slope` | conduction-band narrowing slope (Vn = slope·ln(ND/onset)), V | `0.014` | Device!O23 | `Device.ConductionBGNslope` |
| `vn_onset` | donor density above which conduction-band narrowing starts, cm⁻³ | `1.4e17` | Device!O24 | `Device.ConductionBGNonset` |

## Defects

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `defect_enable` | (point, line, plane) defect switches | `('Disable', 'Disable', 'Disable')` | Device!C22:C24 | `Device.DefectEnable` |
| `defect_position` | [point, line, plane][x, y, z] positions, % of the domain (default: the workbook example) | `((50.0, 0.0, 50.0), (50.0, 100.0, 50.0), (50.0, 100.0, 100.0))` | Device!E22:G24 | `Device.DefectPosition` |
| `line_defect_direction` | line defect axis: `"Side"`, `"Face"` or `"Top"` | `"Face"` | Device!D23 | `Device.LineDefectDirection` |
| `plane_defect_direction` | plane defect normal: `"Side"`, `"Face"` or `"Top"` | `"Side"` | Device!D24 | `Device.PlaneDefectDirection` |
| `defect_tau_n_ns` | electron lifetime inside defect nodes, ns | `1` | Device!J22 | `Device.DefectTauN` |
| `defect_tau_p_ns` | hole lifetime inside defect nodes, ns | `10` | Device!J23 | `Device.DefectTauP` |
| `defect_bgn` | extra band-gap narrowing inside defect nodes, eV (split equally between the bands) | `0.1` | Device!J24 | `Device.DefectBGN` |

## Simulation (Dashboard)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `resolution` | nodes along z minus one (int), or `"Max"` (100, 80, 60 in 1D, 2D, 3D) | `40` | Dashboard!D3 | `picaflor_s.Resolution` |
| `contact_mode` | `"Bipolar"`, `"Floating"`, `"Open"`, `"FlatBand"` or `"Lateral"` | `"Bipolar"` | Dashboard!D2 | `Dashboard.ContactMode` |
| `voltage` | applied voltage, V (mV in Lateral mode) | `0.5` | Dashboard!G1 | `Dashboard.ContactVoltage` |
| `illumination` | dashboard light setting; generation is used once {meth}`picaflor_s.PC3S.solve_generation` has run | `"Dark"` | Dashboard!G2 | `Dashboard.Illumination` |
| `convergence` | relative convergence goal | `0.0001` | Dashboard!D4 | `picaflor_s.Convergence` |
| `max_iterations` | maximum outer iterations | `500` |  | `picaflor_s.MaxIterations` |
| `damping` | damping of the quasi-Fermi potential updates | `1` | Dashboard!D20 | `picaflor_s.Damping` |

## Optics

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `coating` | (6, 3) coating layers: rows d (nm), n at 2 eV, dn/dE (1/eV), Eg (eV), k band, k FCA; column 1 = next to Si; default the workbook example | SiO₂ 5 nm + SiN 2.1 70 nm | Optics!F3:H8 | `Illumination.CoatingData` |
| `encapsulation_index` | refractive index of the medium above the coatings (1 = air) | `1` | Optics!G10 | `Illumination.EncapsulationIndex` |
| `spectrum` | (rows ≤ 59, 4): λ (nm), power per bin (W/m²), α of Si (cm⁻¹), refractive index of Si; default PC3S's own ({mod}`picaflor_s.defaults`) | PC3S's AM1.5G table (59 rows) | Optics!A14:D72 | `Illumination.SpectrumData` |
| `spectrum_select` | `"Spectrum"`, `"Mono"` or `"Both"` | `"Spectrum"` | Optics!B2 | `Illumination.SpectrumSelect` |
| `front_suns` | multiplier of the spectrum table | `1` | Optics!C5 | `Illumination.FrontSuns` |
| `front_power` | monochromatic power, W/cm² | `1` | Optics!C8 | `Illumination.FrontPower` |
| `mono_lambda` | monochromatic wavelength, nm | `1000` | Optics!C9 | `Illumination.MonoWavelength` |
| `spectral_lambdas` | wavelengths of the spectral-transmission output, nm | 300–1200 nm, 19 values | Dashboard!K11:K29 | `picaflor_s.SpectralLambdas` |

## Text

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `description` | free text (Device!N2) | PC3S's example text |  | `Device.Description` |

## Carrier statistics and ionisation (opt-in)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `statistics` | `"Boltzmann"` (PC3S) or `"Fermi-Dirac"` | `"Boltzmann"` |  | `picaflor_s.Statistics` |
| `ionization` | `"full"` (PC3S) or `"incomplete"` | `"full"` |  | `picaflor_s.Ionization` |
| `nc` | effective density of states of the conduction band at the device temperature, cm⁻³ (needed by either option) | `0` |  | `picaflor_s.Nc` |
| `nv` | effective density of states of the valence band, cm⁻³ | `0` |  | `picaflor_s.Nv` |
| `ed` | donor level below the conduction band, E_c − E_D, eV (incomplete ionisation) | `0` |  | `picaflor_s.Ed` |
| `ea` | acceptor level above the valence band, E_A − E_v, eV | `0` |  | `picaflor_s.Ea` |
| `gd` | donor degeneracy factor | `0` |  | `picaflor_s.Gd` |
| `ga` | acceptor degeneracy factor | `0` |  | `picaflor_s.Ga` |
| `donor` | donor species for `ionization = "altermatt2006"`: `"P"` or `"As"` | `"P"` |  | `picaflor_s.Donor` |
| `acceptor` | acceptor species for `ionization = "altermatt2006"`: `"B"` or `"Al"` | `"B"` |  | `picaflor_s.Acceptor` |

## Band-gap narrowing (opt-in)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `bgn` | `"PC3S"` (0.014 V·ln(N/1.4e17) per band, an apparent narrowing) or `"Schenk"` (Schenk 1998, for Fermi–Dirac statistics; {mod}`picaflor_s.schenk`) | `"PC3S"` |  | `picaflor_s.BGN` |

## Mobility (opt-in)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `mobility` | `"PC1D"` (PC3S: PC1D's mobility at the total doping, fixed per node) or `"Klaassen"` (Klaassen 1992, depends on the doping and the carrier densities; {mod}`picaflor_s.klaassen`) | `"PC1D"` |  | `picaflor_s.Mobility` |

## Intrinsic density and Auger recombination against temperature (opt-in)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `ni_model` | `"PC3S"` (PC3S: a parabola in ln n_i against 1/T through `ni25`) or a published fit pinned to `ni25` at 25 °C: `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"` ({mod}`picaflor_s.temperature`) | `"PC3S"` |  | `picaflor_s.NiModel` |
| `auger_model` | `"constant"` (`auger_p`, `auger_n`) or an Auger law evaluated at the device temperature from the local densities: `"niewelt2022"`, `"black2026"`, `"altermatt1997"`, `"sentaurus"` ({mod}`picaflor_s.temperature`) | `"constant"` |  | `picaflor_s.AugerModel` |

## Free-carrier absorption (opt-in)

| field | meaning | default | cell | file key |
|---|---|---|---|---|
| `fca_model` | free-carrier absorption in the photogeneration: `"none"` (PC3S), `"baker_finch2014"` (heavily doped silicon; Baker-Finch et al. 2014) or `"sturm_reaves1992"` (∝ T λ²): the light is absorbed with α + α_FCA of the region's mean carrier densities and α/(α + α_FCA) of it generates carriers | `"none"` |  | `picaflor_s.FcaModel` |
| `fca_t_law` | with `fca_model = "baker_finch2014"`: `"linear"` (its 300 K fit times T/300, an assumption) or `"none"` | `"linear"` |  | `picaflor_s.FcaTLaw` |

## Allowed values

| field | values |
|---|---|
| `texture_type` | `"Planar"`, `"Grooves"`, `"Pyramids"`, `"Inverted"` |
| `diffusion_type`, `doping_type` | `"p-type"`, `"n-type"` |
| `diffusion_shape` | `"gaussian"`, `"erfc"`, `"none"` |
| `s_shape`, `charge_shape` | `"Uniform"`, `"Linear"`, `"Log"` |
| `defect_enable` | three of `"Enable"`, `"Disable"` (point, line, plane) |
| `line_defect_direction`, `plane_defect_direction` | `"Side"`, `"Face"`, `"Top"` |
| `resolution` | an integer ≥ 2, or `"Max"` |
| `contact_mode` | `"Bipolar"`, `"Floating"`, `"Open"`, `"FlatBand"`, `"Lateral"` |
| `illumination` | `"Dark"`, `"Light"` |
| `spectrum_select` | `"Spectrum"`, `"Mono"`, `"Both"` |
| `statistics` | `"Boltzmann"`, `"Fermi-Dirac"` |
| `ionization` | `"full"`, `"incomplete"`, `"altermatt2006"` |
| `donor`, `acceptor` | `"P"`, `"As"`; `"B"`, `"Al"` |
| `ni_model` | `"PC3S"`, `"sproul1991"`, `"misiakos1993"`, `"sproul1993"`, `"trupke2003"` |
| `auger_model` | `"constant"`, `"niewelt2022"`, `"black2026"`, `"altermatt1997"`, `"sentaurus"` |
| `fca_model` | `"none"`, `"baker_finch2014"`, `"sturm_reaves1992"` |
| `fca_t_law` | `"linear"`, `"none"` |
| `bgn` | `"PC3S"`, `"Schenk"` |
| `mobility` | `"PC1D"`, `"Klaassen"` |

# References and citation

## Citing picaflor

PC3D and PC3S are distributed free of charge by Paul A. Basore at www.pc3d.info. He asks that the programs be cited in
any resulting publication, with the date of download. If you use picaflor, please cite:

- P. A. Basore, PC3D 2019 [Online], http://www.pc3d.info (with the date of download).
- P. A. Basore, PC3S 2020 [Online], http://www.pc3d.info (with the date of download).
- the papers describing the methods: {ref}`Basore 2020 <ref-basore2020>`, {ref}`Basore 2019 <ref-basore2019>` and, if you use PC3S,
  {ref}`Basore 2021 <ref-basore2021>`;
- picaflor (S. Bonilla, 2026), with the version you used; if you use the picaflor-s add-on (`picaflor_s`), say so and give the
  picaflor-s version (`picaflor_s.__version__`).

## PC3D, PC3S and their methods

(ref-basore2020)=
**[Basore 2020]** P. A. Basore, "Multidimensional Fourier-series solution of the quasi-neutral drift-diffusion
equations," *IEEE J. Photovoltaics* **10**, 905–911 (2020). doi:10.1109/JPHOTOV.2020.2966831.
The PC3D solver: quasi-neutral (Γ, Ψ) formulation, Fourier-series solution, conductive-boundary surfaces, iteration,
validation against Quokka 2.

(ref-basore2019)=
**[Basore 2019]** P. A. Basore, "Efficient computation of multidimensional Lambertian optical absorption," *IEEE J.
Photovoltaics* (2019). doi:10.1109/JPHOTOV.2018.2882180.
PC3D's Lambertian optics: Fourier extension of Green's approximation for non-uniformly illuminated Lambertian surfaces.

(ref-basore2021)=
**[Basore 2021]** P. A. Basore, "3D numerical solutions inside the pyramid," SiliconPV 2021.
PC3S: diffusion profile on textured surfaces, 3D drift-diffusion, double-bounce optics with coatings.

(ref-pc3d)=
**[PC3D website]** P. A. Basore, PC3D and PC3S, http://www.pc3d.info. Program downloads, examples and descriptions.

(ref-pc2d)=
**[Basore and Cabanas-Holmen 2011]** P. A. Basore and K. Cabanas-Holmen, "PC2D: A circular-reference spreadsheet solar
cell device simulator," *IEEE J. Photovoltaics* **1**, 72–77 (2011). doi:10.1109/JPHOTOV.2011.2166376.

(ref-basore1990)=
**[Basore 1990]** P. A. Basore, "Numerical modeling of textured silicon solar cells using PC-1D," *IEEE Trans. Electron
Devices* **37**, 337–343 (1990). doi:10.1109/16.46362.

(ref-pc1d)=
**[Clugston and Basore 1997]** D. A. Clugston and P. A. Basore, "PC1D version 5: 32-bit solar cell modeling on personal
computers," *Proc. 26th IEEE Photovoltaic Specialists Conference*, 207 (1997). Source of the silicon mobility model
used by PC3D and PC3S.

## Conductive boundaries, skins and loss analysis

(ref-brendel2012)=
**[Brendel 2012]** R. Brendel, "Modeling solar cells with the dopant-diffused layers treated as conductive boundaries,"
*Prog. Photovolt. Res. Appl.* **20**, 31–43 (2012). doi:10.1002/pip.954.
The conductive-boundary model; compared with PC3D in {doc}`modelling/boundaries`.

(ref-brendel2008)=
**[Brendel et al. 2008]** R. Brendel, S. Dreissigacker, N.-P. Harder and P. P. Altermatt, "Theory of analyzing free
energy losses in solar cells," *Appl. Phys. Lett.* **93**, 173503 (2008).
The free-energy loss analysis.

(ref-fell2013)=
**[Fell 2013]** A. Fell, "A free and fast three-dimensional/two-dimensional solar cell simulator featuring conductive
boundary and quasi-neutrality approximations," *IEEE Trans. Electron Devices* **60**, 733–738 (2013).
doi:10.1109/TED.2012.2231415. Quokka.

(ref-fell2014)=
**[Fell et al. 2014]** A. Fell, K. C. Fong, K. R. McIntosh, E. Franklin and A. W. Blakers, "3-D simulation of
interdigitated-back-contact silicon solar cells with Quokka including perimeter losses," *IEEE J. Photovoltaics* **4**,
1040 (2014). Quokka for IBC cells, FELA validated against Sentaurus.

(ref-fell2016)=
**[Fell et al. 2016]** A. Fell, K. R. McIntosh and K. C. Fong, "Simplified device simulation of silicon solar cells using
a lumped parameter optical model," *IEEE J. Photovoltaics* **6**, 611–616 (2016). doi:10.1109/JPHOTOV.2016.2528407.

(ref-fell2017)=
**[Fell et al. 2017]** A. Fell, J. Schön, M. C. Schubert and S. W. Glunz, "The concept of skins for silicon solar cell
modeling," *Sol. Energy Mater. Sol. Cells* **173**, 128–133 (2017).

(ref-quokka3)=
**[Quokka3]** A. Fell et al., Quokka3 documentation, https://quokka3.com/docs/.

## Optics

(ref-green2002)=
**[Green 2002]** M. A. Green, "Lambertian light trapping in textured solar cells and light-emitting diodes: analytical
solutions," *Prog. Photovolt. Res. Appl.* **10**, 235–241 (2002). doi:10.1002/pip.404.
The analytic approximation (ξ = 0.935(αz)^0.67) extended by Basore 2019.

(ref-green1997)=
**[Green 1997]** M. A. Green, "Generalized relationship between dark carrier distribution and photocarrier collection in
solar cells," *J. Appl. Phys.* **81**, 268–271 (1997).
The reciprocity theorem behind the fast EQE and PC3S's spectral macro.

(ref-macleod)=
**[Macleod]** H. A. Macleod, *Thin-Film Optical Filters*, CRC Press. Thin-film reflection and transmission used by
PC3S's coating model.

(ref-malitson1965)=
**[Malitson 1965]** I. H. Malitson, *J. Opt. Soc. Am.* **55**, 1205 (1965). Fused silica, 20 °C, 0.21–3.71 µm;
Sellmeier formula of picaflor-s's SiO₂ coating set.

(ref-malitson1972)=
**[Malitson and Dodge 1972]** I. H. Malitson and M. J. Dodge, *J. Opt. Soc. Am.* **62**, 1405 (1972); M. J. Dodge,
*Handbook of Laser Science and Technology IV* (CRC, 1986). Sapphire, ordinary ray, 20 °C, 0.2–5 µm; picaflor-s's Al₂O₃ set.

(ref-dodge1984)=
**[Dodge 1984]** M. J. Dodge, *Appl. Opt.* **23**, 1980 (1984). MgF₂, ordinary ray, 19 °C, 0.2–7 µm; picaflor-s's MgF₂ set.

(ref-philipp1973)=
**[Philipp 1973]** H. R. Philipp, *J. Electrochem. Soc.* **120**, 295 (1973), with the Sellmeier fit of T. Bååk,
*Appl. Opt.* **21**, 1069 (1982). Si₃N₄, 0.207–1.24 µm; picaflor-s's Si₃N₄ set. The coefficients of the four sets were
checked against refractiveindex.info on 12 Oct 2026.

(ref-astm-g173)=
**[ASTM G173-03]** ASTM International, *Standard Tables for Reference Solar Spectral Irradiances: Direct Normal and
Hemispherical on 37° Tilted Surface*, ASTM G173-03 (West Conshohocken, PA). The reference spectra of
{mod}`picaflor.spectra`; the standard states integrated irradiances of 900.1 W/m² (direct) and 1000.4 W/m² (hemispherical
on the tilted surface).

(ref-gueymard-smarts)=
**[Gueymard 2003]** C. A. Gueymard, *SMARTS code, version 2.9.2: user's manual*, Solar Consulting Services (revised March
2003). The model with which the spectra of ASTM G173-03 were computed.

(ref-pvlib)=
**[Holmgren et al. 2018]** W. F. Holmgren, C. W. Hansen and M. A. Mikofski, "pvlib python: a python package for modeling
solar energy systems," *J. Open Source Softw.* **3**(29), 884 (2018). doi:10.21105/joss.00884. The ASTM G173-03 table of
{mod}`picaflor.spectra` is the one distributed with pvlib 0.16.1 (`pvlib/data/ASTMG173.csv`, BSD 3-Clause licence).

## Material models

(ref-caughey1967)=
**[Caughey and Thomas 1967]** D. M. Caughey and R. E. Thomas, "Carrier mobilities in silicon empirically related to
doping and field," *Proc. IEEE* **55**, 2192–2193 (1967). The functional form of the mobility model.

(ref-srh)=
**[Shockley and Read 1952]** W. Shockley and W. T. Read, "Statistics of the recombinations of holes and electrons,"
*Phys. Rev.* **87**, 835–842 (1952).

(ref-hall1952)=
**[Hall 1952]** R. N. Hall, "Electron-hole recombination in germanium," *Phys. Rev.* **87**, 387 (1952).

(ref-sproul1991)=
**[Sproul and Green 1991]** A. B. Sproul and M. A. Green, "Improved value for the silicon intrinsic carrier
concentration from 275 to 375 K," *J. Appl. Phys.* **70**, 846–854 (1991).

(ref-altermatt2003)=
**[Altermatt et al. 2003]** P. P. Altermatt, A. Schenk, F. Geelhaar and G. Heiser, "Reassessment of the intrinsic
carrier density in crystalline silicon in view of band-gap narrowing," *J. Appl. Phys.* **93**, 1598–1604 (2003).

(ref-varshni1967)=
**[Varshni 1967]** Y. P. Varshni, "Temperature dependence of the energy gap in semiconductors," *Physica* **34**,
149–154 (1967).

(ref-thurmond1975)=
**[Thurmond 1975]** C. D. Thurmond, "The standard thermodynamic functions for the formation of electrons and holes in
Ge, Si, GaAs, and GaP," *J. Electrochem. Soc.* **122**, 1133–1141 (1975).

(ref-niewelt2022)=
**[Niewelt et al. 2022]** T. Niewelt et al., "Reassessment of the intrinsic
bulk recombination in crystalline silicon," *Sol. Energy Mater. Sol. Cells* **235**, 111467 (2022).

(ref-fell2015)=
**[Fell et al. 2015]** A. Fell, K. R. McIntosh, P. P. Altermatt, G. J. M. Janssen, R. Stangl, A. Ho-Baillie,
H. Steinkemper, J. Greulich, M. Müller, B. Min, K. C. Fong, M. Hermle, I. G. Romijn and M. D. Abbott, "Input parameters
for the simulation of silicon solar cells in 2014," *IEEE J. Photovoltaics* **5**, 1250–1263 (2015).
doi:10.1109/JPHOTOV.2015.2430016. The parameter sets of modern silicon simulation.

(ref-couderc2014)=
**[Couderc et al. 2014]** R. Couderc, M. Amara and M. Lemiti, "Reassessment of the intrinsic carrier density
temperature dependence in crystalline silicon," *J. Appl. Phys.* **115**, 093705 (2014). The n_i,0(T) model
(`ni_model="couderc2014"`).

(ref-passler2002)=
**[Pässler 2002]** R. Pässler, "Dispersion-related description of temperature dependencies of band gaps in
semiconductors," *Phys. Rev. B* **66**, 085201 (2002). E_g(T) used with Couderc's n_i.

(ref-schenk1998)=
**[Schenk 1998]** A. Schenk, "Finite-temperature full random-phase approximation model of band gap narrowing for silicon
device simulation," *J. Appl. Phys.* **84**, 3684–3695 (1998). Band-gap narrowing (`bgn="schenk1998"`).

(ref-trupke2003)=
**[Trupke et al. 2003]** T. Trupke, M. A. Green, P. Würfel, P. P. Altermatt, A. Wang, J. Zhao and R. Corkish,
"Temperature dependence of the radiative recombination coefficient of intrinsic crystalline silicon," *J. Appl. Phys.*
**94**, 4930–4937 (2003). B_low.

(ref-altermatt2005)=
**[Altermatt et al. 2005]** P. P. Altermatt, F. Geelhaar, T. Trupke, X. Dai, A. Neisser and E. Daub, "Injection
dependence of spontaneous radiative recombination in c-Si: experiment, theoretical analysis, and simulation," *Proc.
5th Int. Conf. on Numerical Simulation of Optoelectronic Devices (NUSOD)*, 47–48 (2005). B_rel
(`radiative="altermatt2005"`).

(ref-richter2012)=
**[Richter et al. 2012]** A. Richter, S. W. Glunz, F. Werner, J. Schmidt and A. Cuevas, "Improved quantitative
description of Auger recombination in crystalline silicon," *Phys. Rev. B* **86**, 165202 (2012).

(ref-klaassen1992a)=
**[Klaassen 1992a]** D. B. M. Klaassen, "A unified mobility model for device simulation—I. Model equations and
concentration dependence," *Solid-State Electron.* **35**, 953–959 (1992). Mobility (`mobility="klaassen1992"`).

(ref-klaassen1992b)=
**[Klaassen 1992b]** D. B. M. Klaassen, "A unified mobility model for device simulation—II. Temperature dependence of
carrier mobility and lifetime," *Solid-State Electron.* **35**, 961–967 (1992).

(ref-cuevas2014)=
**[Cuevas 2014]** A. Cuevas, "The recombination parameter J0," *Energy Procedia* **55**, 53–62 (2014).

(ref-altermatt2011)=
**[Altermatt 2011]** P. P. Altermatt, "Models for numerical device simulations of crystalline silicon solar cells—a
review," *J. Comput. Electron.* **10**, 314–330 (2011). The boron–oxygen defect, Eq. (9) (`bo_defect`).

## Temperature-dependent silicon models

The sources of {doc}`modelling/temperature_models`, {doc}`modelling/temperature_device` and
{doc}`modelling/free_carrier_absorption`. Couderc 2014, Pässler 2002, Altermatt 2003, Sproul and Green 1991, Trupke
2003, Niewelt 2022, Richter 2012, Klaassen 1992 and Green 1990 are listed above.

(ref-sentaurus2016)=
**[Sentaurus Device M-2016.12]** Synopsys, *Sentaurus Device User Guide*, version M-2016.12 (2016). Band gap (Eq. 157,
158, Table 36), densities of states (Eq. 178 to 186, Tables 38, 39), intrinsic density (Eq. 155), doping-only
band-gap narrowing (Eq. 163 to 166, Tables 34, 37), fixed-level ionisation (Eq. 212 to 215, Table 42), mobility (Eq. 243
to 248, Tables 46 to 49, 56), Auger recombination (Eq. 417 to 419, Table 78), SRH lifetime laws (Eq. 380 to 383).

(ref-black2026)=
**[Black et al. 2026]** L. E. Black, Y. Zhu, Z. Hameiri and D. H. Macdonald, "Temperature dependence of Auger
recombination in crystalline silicon from 117–463 K," *Sol. Energy Mater. Sol. Cells* **295**, 113985 (2026),
doi:10.1016/j.solmat.2025.113985. `intrinsic="black2026"`.

(ref-bludau1974)=
**[Bludau et al. 1974]** W. Bludau, A. Onton and W. Heinke, *J. Appl. Phys.* **45**, 1846 (1974). The band gap below
300 K in Green's Table IV.

(ref-sproul1993)=
**[Sproul and Green 1993]** A. B. Sproul and M. A. Green, *J. Appl. Phys.* **73**, 1214 (1993), Eq. 7.
`ni_model="sproul1993"`.

(ref-misiakos1993)=
**[Misiakos and Tsamakis 1993]** K. Misiakos and D. Tsamakis, *J. Appl. Phys.* **74**, 3293 (1993), Eq. 3.
`ni_model="misiakos1993"`.

(ref-nguyen2014)=
**[Nguyen et al. 2014]** H. T. Nguyen, S. C. Baker-Finch and D. Macdonald, *Appl. Phys. Lett.* **104**, 112105 (2014),
doi:10.1063/1.4869295, Eq. 3 and 5. `b_low="nguyen2014"`.

(ref-altermatt2006a)=
**[Altermatt et al. 2006, part I]** P. P. Altermatt, A. Schenk and G. Heiser, *J. Appl. Phys.* **100**, 113714 (2006).
Incomplete ionisation of phosphorus.

(ref-altermatt2006b)=
**[Altermatt et al. 2006, part II]** P. P. Altermatt, A. Schenk, B. Schmithüsen and G. Heiser, *J. Appl. Phys.* **100**,
113715 (2006), Eq. 6a, 6b, Table I. `ionisation="altermatt2006"`.

(ref-steinkemper2016)=
**[Steinkemper et al. 2016]** H. Steinkemper, P. P. Altermatt and M. Hermle, *AIP Advances* **6**, 125202 (2016), Eq. 1 to
3, Table I. The device form of the dopant-band model; aluminium.

(ref-dorkel1981)=
**[Dorkel and Leturcq 1981]** J. M. Dorkel and Ph. Leturcq, *Solid-State Electron.* **24**, 821 (1981), Eq. 1 to 7.
`mobility="dorkel1981"`.

(ref-kerr2002)=
**[Kerr and Cuevas 2002]** M. J. Kerr and A. Cuevas, *J. Appl. Phys.* **91**, 2473 (2002), Eq. 20.
`intrinsic="kerr2002"`.

(ref-altermatt1997)=
**[Altermatt et al. 1997]** P. P. Altermatt, J. Schmidt, G. Heiser and A. G. Aberle, *J. Appl. Phys.* **82**, 4938
(1997), Eq. 5a to 6, Table I. `intrinsic="altermatt1997"`.

(ref-rein2005)=
**[Rein 2005]** S. Rein, *Lifetime Spectroscopy* (Springer, 2005), Eq. 3.14, 3.15, Sect. 3.5, 4.6, Table 6.1. The
multiphonon lifetime law and the defect library.

(ref-green2022)=
**[Green 2022]** M. A. Green, *Prog. Photovolt. Res. Appl.* **30**, 164 (2022), Table 1 and Eq. 1 to 4; corrigendum
*Prog. Photovolt. Res. Appl.* **30**, 1144 (2022). `optics_tlaw="green2022"`, `tmodels.n_green2022`.

(ref-bakerfinch2014)=
**[Baker-Finch et al. 2014]** S. C. Baker-Finch et al., *J. Appl. Phys.* **116**, 063106 (2014), Eq. 9 and 10.
`fca_model="baker_finch2014"`.

(ref-mnatsakanov2004)=
**[Mnatsakanov et al. 2004]** T. T. Mnatsakanov, M. E. Levinshtein, L. I. Pomortseva and S. N. Yurkov, "Universal
analytical approximation of the carrier mobility in semiconductors for a wide range of temperatures and doping
densities," *Semiconductors* **38**, 56 (2004), doi:10.1134/1.1641133, Eq. 1 to 3 and its table (silicon).
`mobility="mnatsakanov2004"`.

(ref-fell2021)=
**[Fell et al. 2021]** A. Fell, T. Niewelt, B. Steinhauser, F. D. Heinz, M. C. Schubert and S. W. Glunz, "Radiative
recombination in silicon photovoltaics: modeling the influence of charge carrier densities and photon recycling,"
*Sol. Energy Mater. Sol. Cells* **230**, 111198 (2021), doi:10.1016/j.solmat.2021.111198, Eq. 14 to 19.
`photon_recycling="fell2021_planar"`, `"fell2021_diffuse"`.

(ref-schmidt2007cr)=
**[Schmidt et al. 2007]** J. Schmidt, R. Krain, K. Bothe, G. Pensl and S. Beljakowa, "Recombination activity of
interstitial chromium and chromium-boron pairs in silicon," *J. Appl. Phys.* **102**, 123701 (2007),
doi:10.1063/1.2822452. `srh_defects` entries `"Cr_i_schmidt2007"`, `"CrB_schmidt2007"`.

(ref-sun2014cr)=
**[Sun et al. 2014]** C. Sun, F. E. Rougieux and D. Macdonald, "Reassessment of the recombination parameters of
chromium in n- and p-type crystalline silicon and chromium-boron pairs in p-type crystalline silicon," *J. Appl. Phys.*
**115**, 214907 (2014), doi:10.1063/1.4881497, Table II. `srh_defects` entries `"Cr_i"`, `"CrB"`.

(ref-sturm1992)=
**[Sturm and Reaves 1992]** J. C. Sturm and C. M. Reaves, *IEEE Trans. Electron Devices* **39**, 81 (1992).
`fca_model="sturm_reaves1992"`.

(ref-svantesson1979)=
**[Svantesson and Nilsson 1979]** K. G. Svantesson and N. G. Nilsson, *J. Phys. C* **12**, 3837 (1979). Free-carrier
absorption against temperature at 1.06 µm, 195 to 372 K, Eq. 6 and Table 1; the law of `fca_t_law="linear"`.

## Surfaces, contacts and luminescence (v1.0)

(ref-aberle2000)=
**[Aberle 2000]** A. G. Aberle, "Surface passivation of crystalline silicon solar cells: a review," *Prog. Photovolt.
Res. Appl.* **8**, 473–487 (2000). Surface SRH (`skin_srh_*`).

(ref-girisch1988)=
**[Girisch et al. 1988]** R. B. M. Girisch, R. P. Mertens and R. F. De Keersmaecker, "Determination of Si–SiO₂
interface recombination parameters using a gate-controlled point-junction diode under illumination," *IEEE Trans.
Electron Devices* **35**, 203 (1988). The surface SRH under a fixed charge with a quasi-equilibrium space-charge
region (`skin_charge_*`).

(ref-aberle1992)=
**[Aberle et al. 1992]** A. G. Aberle, S. Glunz and W. Warta, "Impact of illumination level and oxide parameters on
Shockley–Read–Hall recombination at the Si–SiO₂ interface," *J. Appl. Phys.* **71**, 4422 (1992). The same
algorithm applied to charged passivation layers (`skin_charge_*`).

(ref-card1971)=
**[Card and Rhoderick 1971]** H. C. Card and E. H. Rhoderick, "Studies of tunnel MOS diodes I. Interface effects in
silicon Schottky diodes," *J. Phys. D: Appl. Phys.* **4**, 1589–1601 (1971). Thermionic emission through a thin
insulator, the MIS element.

(ref-sze2007)=
**[Sze and Ng 2007]** S. M. Sze and K. K. Ng, *Physics of Semiconductor Devices*, 3rd ed. (Wiley, 2007), §3.2.3
(depletion field of a metal–semiconductor contact) and §3.2.4 (image-force lowering). The image-force lowering of the
Schottky contacts (`ms_image_*`); ε_r = 11.9 for silicon. Chapter 1: the Fermi–Dirac integral F_1/2 and the
ionised fraction of dopants, the forms of picaflor-s's Fermi–Dirac statistics and incomplete ionisation,
and the typical dopant levels quoted there (0.045 eV for phosphorus and boron).

(ref-green1990)=
**[Green 1990]** M. A. Green, "Intrinsic concentration, effective densities of states, and effective mass in
silicon," *J. Appl. Phys.* **67**, 2944–2954 (1990). N_c = 2.86 × 10¹⁹ and N_v = 3.10 × 10¹⁹ cm⁻³ at 300 K, the
values picaflor-s's docs quote for the Fermi–Dirac option.

(ref-rau2007)=
**[Rau 2007]** U. Rau, "Reciprocity relation between photovoltaic quantum efficiency and electroluminescent emission of
solar cells," *Phys. Rev. B* **76**, 085303 (2007). Luminescence by reciprocity.

(ref-donolato1985)=
**[Donolato 1985]** C. Donolato, "A reciprocity theorem for charge collection," *Appl. Phys. Lett.* **46**, 270–272
(1985).

(ref-vanroosbroeck1954)=
**[van Roosbroeck and Shockley 1954]** W. van Roosbroeck and W. Shockley, "Photon-radiative recombination of electrons
and holes in germanium," *Phys. Rev.* **94**, 1558–1560 (1954). The spectral shape of spontaneous emission.

## Perovskite module

The module `picaflor.pvk` ({doc}`perovskite/index`) is written from the published equations of the papers below; no code of
the simulators named here is in picaflor. If you use the module, cite the model papers it follows and, for the optical
constants, the measurement of each material you use ({doc}`perovskite/reference/optical_constants`).

(ref-pvk-courtier2019)=
**[Courtier et al. 2019a]** N. E. Courtier, J. M. Foster, S. E. J. O'Kane, A. B. Walker, G. Richardson, "Systematic
derivation of a surface polarisation model for planar perovskite solar cells," *Eur. J. Appl. Math.* **30**, 427–457
(2019). doi:10.1017/S0956792518000207. The surface polarisation model (the module's reduced model), the layer
relations, parameter set A.

(ref-pvk-courtier2019b)=
**[Courtier et al. 2019b]** N. E. Courtier, J. M. Cave, J. M. Foster, A. B. Walker, G. Richardson, "How transport layer
properties affect perovskite solar cell performance: insights from a coupled charge transport/ion migration model,"
*Energy Environ. Sci.* **12**, 396–409 (2019). doi:10.1039/C8EE01576G. The three-layer model with doped transport layers.

(ref-pvk-ionmonger)=
**[Courtier et al. 2019c]** N. E. Courtier, J. M. Cave, A. B. Walker, G. Richardson, J. M. Foster, "IonMonger: a free and
fast planar perovskite solar cell simulator with coupled ion vacancy and charge carrier dynamics," *J. Comput.
Electron.* **18**, 1435–1449 (2019). doi:10.1007/s10825-019-01396-2. The recombination terms, the built-in voltage, the
sign conventions, the grid rule, and the default parameter set (the module's TiO2 set).

(ref-pvk-ionmonger2)=
**[Clarke et al. 2023a]** W. Clarke, L. J. Bennett, Y. Grudeva, J. M. Foster, G. Richardson, N. E. Courtier, "IonMonger
2.0: software for free, fast and versatile simulation of current, voltage and impedance response of planar perovskite
solar cells," *J. Comput. Electron.* **22**, 364–382 (2023). doi:10.1007/s10825-022-01988-5. Impedance and transient
protocols of a drift-diffusion code.

(ref-pvk-clarke2023)=
**[Clarke et al. 2023b]** W. Clarke, M. Cowley, M. Wolf, P. Cameron, A. Walker, G. Richardson, "Inverted hysteresis as a
diagnostic tool for perovskite solar cells: insights from the drift-diffusion model," *J. Appl. Phys.* **133**, 095001
(2023). doi:10.1063/5.0136683. The surface polarisation model with transport layers and its assumptions.

(ref-pvk-abdel2021)=
**[Abdel et al. 2021]** D. Abdel, P. Vágner, J. Fuhrmann, P. Farrell, "Modelling charge transport in perovskite solar
cells: potential-based and limiting ion depletion," *Electrochim. Acta* **390**, 138696 (2021).
doi:10.1016/j.electacta.2021.138696. The potential-based drift-diffusion model with vacancies of limited density.

(ref-pvk-abdel2023)=
**[Abdel et al. 2023]** D. Abdel, N. E. Courtier, P. Farrell, "Volume exclusion effects in perovskite charge transport
modeling," *Opt. Quantum Electron.* **55**, 884 (2023). doi:10.1007/s11082-023-05125-9. The effect of the vacancy
ceiling; parameter set B.

(ref-pvk-farrell2017)=
**[Farrell et al. 2017]** P. Farrell, T. Koprucki, J. Fuhrmann, "Computational and analytical comparison of flux
discretizations for the semiconductor device equations beyond Boltzmann statistics," *J. Comput. Phys.* **346**,
497–513 (2017). doi:10.1016/j.jcp.2017.06.023. The excess-chemical-potential form of the Scharfetter–Gummel flux.

(ref-pvk-chargetransport)=
**[ChargeTransport.jl]** D. Abdel, P. Farrell, J. Fuhrmann, ChargeTransport.jl (Julia package), version 1.11.0;
doi:10.5281/zenodo.6257906. The code the module was compared with ({doc}`perovskite/validation`); its parameter files of
the TiO2, PCBM and triple-cation stacks are the module's parameter sets.

(ref-pvk-pettersson1999)=
**[Pettersson et al. 1999]** Pettersson, Roman and Inganäs, *J. Appl. Phys.* **86**, 487 (1999). The transfer-matrix
method of the optics.

(ref-pvk-joyce1977)=
**[Joyce and Dixon 1977]** Joyce and Dixon, *Appl. Phys. Lett.* **31**, 354 (1977). The approximation of the
inverse Fermi–Dirac integral that starts the module's Newton iteration.

(ref-pvk-bednarczyk1978)=
**[Bednarczyk and Bednarczyk 1978]** Bednarczyk and Bednarczyk, *Phys. Lett. A* **64**, 409 (1978). The
approximation of F₁/₂ used by ChargeTransport.jl (`statistics="fermi-dirac-bednarczyk"`).

(ref-pvk-ball2015)=
**[Ball et al. 2015]** J. M. Ball, S. D. Stranks, M. T. Hörantner, S. Hüttner, W. Zhang, E. J. W. Crossland,
I. Ramirez, M. Riede, M. B. Johnston, R. H. Friend, H. J. Snaith, "Optical properties and limiting photocurrent of
thin-film perovskite solar cells," *Energy Environ. Sci.* **8**, 602–609 (2015). Optical constants of CH₃NH₃PbI₃.

(ref-pvk-sarkar2019)=
**[Sarkar et al. 2019]** S. Sarkar, V. Gupta, M. Kumar, J. Schubert, P. T. Probst, J. Joseph, T. A. F. König,
"Hybridized guided-mode resonances via colloidal plasmonic self-assembled grating," *ACS Appl. Mater. Interfaces*
**11**, 13752–13760 (2019). Optical constants of a TiO₂ film.

(ref-pvk-konig2014)=
**[König et al. 2014]** T. A. F. König, P. A. Ledin, J. Kerszulis, M. A. Mahmoud, M. A. El-Sayed, J. R. Reynolds,
V. V. Tsukruk, "Electrically tunable plasmonic behavior of nanocube-polymer nanomaterials induced by a redox-active
electrochromic polymer," *ACS Nano* **8**, 6182–6192 (2014). Optical constants of ITO.

(ref-pvk-mcpeak2015)=
**[McPeak et al. 2015]** K. M. McPeak, S. V. Jayanti, S. J. P. Kress, S. Meyer, S. Iotti, A. Rossinelli, D. J. Norris,
"Plasmonic films can easily be better: rules and recipes," *ACS Photonics* **2**, 326–333 (2015). Optical constants of
evaporated gold.

(ref-pvk-rubin1985)=
**[Rubin 1985]** M. Rubin, "Optical properties of soda lime silica glasses," *Sol. Energy Mater.* **12**, 275–288
(1985). Optical constants of clear soda-lime glass.

(ref-pvk-green2008)=
**[Green 2008]** M. A. Green, "Self-consistent optical parameters of intrinsic silicon at 300 K including temperature
coefficients," *Sol. Energ. Mater. Sol. Cells* **92**, 1305–1310 (2008). Optical constants of crystalline silicon.

(ref-pvk-phillips2015)=
**[Phillips et al. 2015]** L. J. Phillips, A. M. Rashed, R. E. Treharne, J. Kay, P. Yates, I. Mitrovic, A. Weerakkody,
S. Hall, K. Durose, "Dispersion relation data for methylammonium lead triiodide perovskite deposited on a (100)
silicon wafer using a two-step vapour-phase reaction process," *Data in Brief* **5**, 926–928 (2015). Optical constants
of CH₃NH₃PbI₃ to 1500 nm.

(ref-pvk-minenkov2024)=
**[Minenkov et al. 2024]** A. Minenkov, S. Hollweger, J. Duchoslav, O. Erdene-Ochir, M. Weise, E. Ermilova, A. Hertwig,
M. Schiek, "Monitoring the electrochemical failure of indium tin oxide electrodes via operando ellipsometry," *ACS Appl.
Mater. Interfaces* **16**, 9517–9531 (2024). Optical constants of ITO to 1690 nm.

(ref-pvk-shirayama2016)=
**[Shirayama et al. 2016]** M. Shirayama et al., "Optical transitions in hybrid perovskite solar cells: ellipsometry,
density functional theory, and quantum efficiency analyses for CH₃NH₃PbI₃," *Phys. Rev. Applied* **5**, 014012 (2016).
doi:10.1103/PhysRevApplied.5.014012. Optical constants of spiro-OMeTAD.

(ref-pvk-giliberti2022)=
**[Giliberti and Cappelluti 2022]** G. Giliberti, F. Cappelluti, "Database of optical parameters for the simulation of
perovskite/silicon solar cells," Zenodo, version 1.0.0 (2022), doi:10.5281/zenodo.7116993, licence CC BY 4.0. The
source of the spiro-OMeTAD table; cite it when that table is used.

(ref-pvk-polyanskiy2024)=
**[Polyanskiy 2024]** M. N. Polyanskiy, *Sci. Data* **11**, 94 (2024). The refractiveindex.info database (CC0 1.0), the
source of the other eight tables.

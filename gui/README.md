# picaflor (version 3.0.1)

A browser program for picaflor. The physics runs in Python on this computer; the page sends the inputs and draws the
results. Nothing leaves the computer.

## Start

From the repository root, in an Anaconda Prompt with picaflor installed (`python -m pip install -e ".[examples]"`):

```
python gui\run_gui.py
```

The interface is part of the package `picaflor` (import `picaflor_ui`), so with picaflor installed the command `picaflor-ui`
starts it from any folder (`python -m picaflor_ui` does the same). Installed from a wheel, without the repository, it keeps
its runs and uploads in `%LOCALAPPDATA%\picaflor interface` (or the folder named by `picaflor_ui_HOME`), and its Manual
button says where the manual is: the package holds the program, not the manual.

The browser opens at `http://127.0.0.1:8765/`. Another port: `python gui\run_gui.py --port 9000`. No browser:
`--no-browser`. Stop with Ctrl+C in the window.

## Manual

The Manual button at the top right of the page opens the manual in a new tab, at `http://127.0.0.1:8765/manual/`. It has
five parts: a user guide of this page, the Python user guide, the physics, the tutorials and the reference. The user guide of
this page is built from its own sources and the other four parts are the pages of the engine documentation, which the
server shows from where they were built and does not copy. Build both once, from the repository root:

```
python -m pip install -r docs\requirements.txt
python tools\build_docs.py
python gui\tools\build_manual.py
```

then start the page with `python gui\run_gui.py` and press Manual. Before the builds exist the button opens a page that
names the command to run. The pictures and the tables of controls of the user guide are made from the running page by
`python gui\tools\make_ui_screenshots.py`; run it again after a change of the page, and then build the manual again.
The equations of the engine pages are drawn by a script that is loaded from the internet; offline they show as source text.

## Content

- `run_gui.py` launcher (sets one BLAS thread, which avoids a large slowdown in the solver).
- `picaflor_ui/` server (standard library only), case handling, job runner, and `static/` (HTML, CSS, JavaScript).
- `presets/` base device files behind the PERC and TOPCon examples of the Start tab. A file opened from the Start tab is stored in `uploads/`.
- `runs/` every run with its inputs (`case.json`) and results (`result.json`).
- `tests/` `python -m pytest gui/tests` (the browser tests need Playwright and Chrome).
- Tabs: Start, Geometry, Bulk, Surfaces, Optics, Problem; then Solve, Results (with the two-diode fit panel) and Save.
  Under "Measurements", at the right-hand end: Transients (photoconductance decay, transient photovoltage and transient
  photocurrent of the wafer of the case, to compare with lifetime measurements) and Luminescence (electroluminescence and
  photoluminescence maps, drawn as images). The Problem tab has three more cards: a lifetime from steady-state illumination
  (the effective lifetime against excess carrier density under uniform generation), temperature coefficients (Voc, Jsc, fill
  factor and efficiency per kelvin, absolute and relative) and the series resistance at the maximum power point (found from
  the Light I–V and the Pseudo I–V, which must both be on).
  Geometry starts with the choice 2D or 3D. In 2D the cell is five columns across the width. In 3D it is five columns and
  five rows, and each of the 25 regions of the front and of the rear surface has its own contact resistivity, sheet
  resistance, J01, J02, Gsh (Surfaces tab) and transmission, haze and internal reflectances (Optics tab). Click a region
  in the grid or in the drawing to edit it. Switching from 2D to 3D copies the columns into all rows; switching back keeps
  row 1. When all rows are equal the cell is solved as 2D.
  The silicon models (radiative recombination, Auger, mobility, band-gap narrowing, ni, with three sets: PC3D v1.7, modern
  silicon, modern silicon with constant B_low and a fixed surface ni,eff) and the bulk extras are in the second panel of
  the Bulk tab. The surface models (free surface; metal contact, MIS, Schottky or carrier-selective layer) are in the panel
  at the bottom of the Surfaces tab. Hover over a label for a short explanation.
- Examples on the Start tab: PERC, TOPCon, SHJ, IBC-2D and IBC-3D. Each fills in the same inputs (dimension, columns, rows and
  region tables); there is one workflow for 2D and 3D devices. The SHJ values are illustrative and not taken from a reference.
  IBC-2D is the cell of example notebook 4 without the halos around the contacts; IBC-3D has square point-contact regions of
  the same area as the round contacts of notebook 4. In 3D the Geometry tab shows one 5 × 5 table per surface (column widths
  above, row lengths on the right) and the device panel shows the isometric views first, then the plans, with numbered
  regions; the periodic tiling works in 3D.
- picaflor-s tab: one surface region (texture, diffusion, charge, passivation, coating) and the three macros, with four examples
  (example emitter, TOPCon front, SHJ front, TOPCon rear with Fermi-Dirac statistics and incomplete ionisation).
  "Use in picaflor case" copies J01, J02, Gsh and the sheet resistance into the picaflor case.
- Drawings (v0.4): the 2D cross-section with metal on the layers, isometric views of the front and the rear (layers
  not to scale), arrows for transmission, haze and the internal reflectances in the Optics tab, and an isometric
  drawing of the picaflor-s solution domain.
- Explorers (v0.4): Results holds a field explorer at the maximum power point (potential gradients, carrier densities,
  generation, recombination, currents); the picaflor-s tab holds an explorer of the fields and of the profiles with depth
  at the apex, the valley or a chosen point. Both are computed on request.
- Version 0.8: the Results explorer offers the quasi-Fermi-level splitting Vt·ln(p·n/ni²) as a map, and reports the current through the
  hole and the electron contacts next to the terminal current (from the engine module `picaflor.contact_flux`, which is part of the
  repository engine; the GUI needs it for the explorer). The first panel of the picaflor-s explorer is the textured surface and the
  walls, each facet coloured by the calculated quantity (drag to rotate, double-click to reset, optional 2 × 2 periodic tiling).
  In the two-diode fit plot the right axis shows |J(0) − J| for the simulation and for the fit, each measured from its own
  current at V = 0.
- Version 0.18: the silicon physics of picaflor-s are part of the wafer definition. The Wafer panel of the picaflor-s tab ends with the block "Silicon physics": a Mobility line (text, not a choice: picaflor-s has one mobility model, PC3S's own PC1D silicon model, so there is nothing to choose yet; picaflor offers Klaassen 1992 in its Physics tab), then Carrier statistics (Boltzmann or Fermi-Dirac), Dopant ionisation (full or incomplete) and Band-gap narrowing (PC3S's own, or Schenk 1998 as in Gate F18 of the engine). The inputs that go with the choices (Nc and Nv with Fermi-Dirac statistics or incomplete ionisation; the dopant levels and degeneracy factors with incomplete ionisation) are shown only while they apply and keep their values while hidden. Schenk narrowing with Boltzmann statistics is allowed and runs, with the engine's own warning under the choice before the run and in the results after it; the help advises Fermi-Dirac statistics. A case file of version 0.16 or earlier has no `bgn` in its `statistics` part and opens with PC3S's narrowing, with results bit for bit as before. The results panel states the physics that the run used (read back from the device it built), and "Use in picaflor case" notes it, with J01, in the Source row of the surface table of the picaflor case (it is cleared when J01, J02, Gsh or the sheet resistance of that column is edited by hand, and it has no effect on a picaflor run). The explorer of picaflor-s gains the field "Band-gap narrowing" (Vp + Vn, meV) and its profiles. A new example, "TOPCon rear: Fermi-Dirac, incomplete ionisation and Schenk", is the TOPCon rear example with Schenk narrowing. The cost estimate has measured factors for Schenk. A mobility choice for picaflor-s follows when the engine has one.
- Version 0.19: the mobility model of picaflor-s is a choice of the wafer definition. The first item of the block "Silicon physics" in the Wafer panel is now the select "Mobility" (it was a fixed text line): PC1D, PC3S's own model from the doping, or Klaassen 1992 as in Gate K1 of the engine, in which the mobility of each carrier also follows the ionised dopants, the carrier densities and the temperature. The case file has `statistics.mobility` (default PC1D; a file of version 0.18 or earlier has none and opens as PC1D, with results bit for bit as before). The results panel and the Source row of the picaflor surface table name the mobility model that the run used. The explorer of picaflor-s gains the fields "Electron mobility" and "Hole mobility" (cm²/(V s)) and their profiles. The cost estimate has measured factors for Klaassen alone and for Klaassen together with Fermi-Dirac statistics, incomplete ionisation and Schenk narrowing. No new example is added: choose Klaassen on any example to compare.
- Version 0.20: the page shows the name of the case and no version. The top left reads "picaflor"; the name of the case follows in small grey type and can still be edited. A case is named after the file it came from, without ".txt" or ".json" (the case file keeps the name of the device file it is based on). A button "Save" on the right of the header saves the case as a file (.json) from every tab. The Save tab leads with "Case (.json)" and "Python script (.py)"; the PC3D device file (.txt) and the results (.csv) follow under "Other formats". The help texts of the mobility model and of the band-gap narrowing are shorter and describe the choices only; the other help texts and the notes of the interface carry no references to the development of the program. Results are unchanged.
- Version 0.21: the run-time estimates of picaflor-s for Fermi–Dirac statistics, incomplete ionisation, Schenk band-gap narrowing and Klaassen's mobility rest on new measurements at three box sizes per dimension. The estimates for these settings change: in 1D, Fermi–Dirac statistics with incomplete ionisation is estimated about 2.4 times slower than before (2.9 times the plain run instead of 1.2), Schenk narrowing with Fermi–Dirac statistics about a third longer (88 times the plain run instead of 66), and in 3D Schenk narrowing with Fermi–Dirac statistics about a third longer (102 instead of 76). The estimates of picaflor and of the plain picaflor-s run are unchanged. Results are unchanged.
- Version 0.22: two tabs at the right-hand end, Edge and Full cell, under "Whole cell" (described under Content). Both have
  a run-time estimate, Cancel, a Python script that repeats them with the public picaflor functions, and a CSV of their
  results; their settings are saved in the case file and do not change the results of the Run tab or mark them out of
  date. Results of the other tabs are unchanged.
- Version 0.23: the Full cell tab has no table of cuts; a case file that carries cuts opens with a note saying how many were
  left out, and the Edge tab is unchanged. Two tabs under "Measurements": Transients (PCD, TPV and TPC) and Luminescence
  (EL and PL maps), each with a run-time estimate, Cancel, a Python script and a CSV, and with settings that are saved in
  the case file and do not change the results of the Run tab. The Problem tab gains three cards: a lifetime from
  steady-state illumination, temperature coefficients, and the series resistance at the maximum power point. The default
  highest generation of the lifetime card is 10²⁰ cm⁻³ s⁻¹: at 10²¹ the open-circuit solve did not converge on the TOPCon
  and IBC 3D examples and took 80 s and 171 s before it was abandoned, against 1.4 to 3.3 s at 10²⁰. A generation that does
  not converge is left out with a warning. Results of the other tabs are unchanged.
- Version 3.0.1 (Gate G61): the package carries both built manuals. The Manual button of an installed
  interface shows the interface's guide and the engine manual at once and without a network: the engine manual without the
  pages' source text and the pages of highlighted code, the formulas drawn by a copy of MathJax 4 inside the package.
  `python gui\tools\build_manual_bundle.py` builds the two (`gui/manual/_bundle`) before the package is built; a package
  built without them says so under the Manual button. The three full-size logo masters are no longer in the package. The key of a
  stored run carries the version, so the same inputs are computed again under 3.0.1; runs stored by 3.0.0 are listed and
  open as before.
- Version 3.0.0 (Gate G60): the interface is part of the package `picaflor`, with the package's version; its own numbering
  ended at 0.49. One installation gives the engine, the add-on and the interface with the command `picaflor-ui`; there is no
  separate package of the interface. The package holds the presets and no manual: the Manual button of an installed
  interface opens a page that says where the manual is. Stored runs keep their keys and the results are unchanged.
- Version 0.49 (Gate G59): the logo of picaflor in the page and its manual. The header shows the mark of the logo (the
  hummingbird drinking from the sun) beside the name, and the browser tab shows its icon. Below 860 px the field with the
  name of the case is 40 px narrower, so that the header keeps its height. The user guide has the logo at the top of its side
  menu and the icon in its tab. Stored runs keep their keys and the results are unchanged.
- Version 0.48 (Gate G58): the Sweep tab, the fit and the optimiser take the inputs of the perovskite cell (each point the
  Perovskite tab's stabilised curve with its extras off; the maximum power in place of the efficiency). Stored runs keep their
  keys.
- Version 0.47 (Gate G57): the Perovskite tab takes a sheet of fixed charge at each interface of the stack (cm⁻², either
  sign). Off, results and keys are those of 0.46.
- Version 0.46 (Gate G56): the Perovskite tab takes interface recombination velocities set by the ions (the vacancies or the
  second species at the interface, by a power or a linear law, at the interface node or over a width or the Debye length, with
  optional bounds). Off, results and keys are those of 0.45.
- Version 0.45 (Gate G55): the last engine features without a place on the page: the Lambertian light-trapping reference
  (Problem tab), the photon bookkeeping of the luminescence with the photon recycling factor (Luminescence tab), the emission
  shares and the reflectance for diffuse light of the perovskite cell (Perovskite tab), the silicon's front reflectances and
  the luminescent coupling from the optics shown in the results, and a step of the tandem voltage in time (Tandem tab). The
  Full cell tab's note on where the edge table cuts the unit cell takes the engine's answer. Off, results and keys are those
  of 0.44.
- Version 0.44 (Gate G54): the inputs of the device file that the page did not show: the wavelength and powers of the
  monochromatic light, PC3D's optical filter, the extraterrestrial spectrum and a spectrum of one's own (Optics tab); PC3D's
  temperature and doping models and the damping of the defect rates (Bulk tab); the further physics options (the mid-gap
  recombination of the lifetimes, factors on the radiative coefficient and the band-gap narrowing, the parameters of Niewelt
  2022, J01 against injection, the image force of a Schottky contact, a second selective layer for the electron contacts, the
  lines and pad of the resistive metal); every option of the newer numerics (Problem tab); and, from the picaflor-s tab, J0 against
  voltage into a picaflor case. Off or at the file's values, results and keys are those of 0.43.
- Version 0.43 (Gate G53): the Perovskite tab has the losses of the cell at its maximum power point and open-circuit voltage
  (radiative, in each transport layer, the resistance of each layer, and the rest through defects), five measurements (a
  preconditioned curve with frozen ions, a voltage step, the photovoltage's rise or decay, a light pulse, the impedance with
  its Nyquist plot and capacitance), the options of the stack solver (grid, tolerances, the majority carriers of the transport
  layers, the start of each time step, the compiled assembly, the storage of the carriers in time) and the reduced model (the
  surface polarisation model) as a second model of the same inputs. Each is off by default; off, results and keys are those
  of 0.42.
- Version 0.42 (Gate G52): the Perovskite tab has the quantum efficiency of the cell (with the optical stack) and an external
  series resistance, with the stabilised curve and the scans at the terminals behind it; its second mobile ionic species (inputs
  since 11 Dec 2026) is in the run-time estimate, the guide and the CSV, which now also holds the densities. The Tandem tab
  describes a textured interface on planar stacks: a layer whose thickness varies over the cell, and a graded region between
  the top cell and the silicon. Each is off by default; off, results and keys are those of 0.41.
- Version 0.41 (Gate G51): a case with a layout of its own can be taken to another temperature (the Bulk tab's switch, the
  coefficient card, the temperature sweep): the solver now scales the saturation currents of a layout's regions with the laws
  it uses for the surface tables. The Edge tab's generation can be taken "From the optics of the case": all the carriers the
  light of the Optics tab generates in the unit cell at 1 sun, free-carrier absorption included, in place of a typed
  short-circuit current (typed stays the default; keys and tables of stored runs unchanged).
- Version 0.40 (Gate G50): the Tandem tab's new options with the perovskite top cell and its optical stack: regular or random
  pyramids with every ray path traced; the silicon's front reflectances worked out from the top stack; the luminescent coupling
  from the optics by reciprocity, with the collected share as an input; and the bottom cell solved below 0 V down to a chosen
  voltage, so that its reverse branch is its own. Each is off by default; off, results and keys are those of 0.39.
- Version 0.39 (Gate G49): reverse bias and the choice of spectrum. A card of the Problem tab, "Reverse bias" (off by default),
  solves the cell from a lowest contact voltage (−20 to −0.05 V) up to 0 V, in the dark or under the set illumination, and plots
  the current against the terminal voltage (the solver gives the reverse branch from the shunts and saturation currents since
  December 2026). The Optics tab's "Spectrum" puts the light of AM1.5G or AM1.5D (ASTM G173) into the spectrum table, on its own
  wavelengths or on bins of a chosen width; the efficiency is then referred to the whole power of that spectrum (1000 or
  900 W/m² per sun). With the table of the file, keys and results are those of 0.38.
- Version 0.38 (Gate G48): the temperature and free-carrier inputs in the Sweep tab, the fit and the optimiser. The sweep offers
  ni at 300 K, the coefficient of the lifetime law, the density of each metal impurity, the extra exponent and activation energy
  of J01, the densities of a surface region given as sheet densities, a factor on the densities of a depth profile and the
  densities of each line of the table by sheet resistance, each only when the case uses it; the fit and the optimiser offer the
  same and, with "Solve at another temperature" on, the temperature of the solve. With "Follow the solved carrier densities" on,
  sweeps, the temperature sweep, the fit and the optimiser follow them, and the current loss analysis is made: each voltage has
  its own optical bands and generation (version 0.37 left it out). The Perovskite tab shows the solver's warnings without the
  name of its module and with the link to the limitation (LP32 for absorption below the gap). With the solver of 11 Dec 2026 a
  tandem without a shunt has its short-circuit current (the note for none stays for an older solver).
- Version 0.37 (Gate G47): the interface after the eighth temperature run of the solver. Free-carrier absorption per region of a
  surface: under each region of the Optics tab a table lists the sheet resistances that the surface has, and densities typed on a
  line belong to the regions with that sheet resistance (`Physics.fca_front_by_sheet`, `fca_rear_by_sheet`); a line that no
  region matches is refused. Text-Z optics carry free-carrier absorption: the note gives the current the free carriers take
  (`TextZ.j_fca`); the solver's warning is shown for a given generation profile only, with the link to its limitation;
  following the solved densities is refused before the run with Text-Z or a profile. The defect table has interstitial chromium
  and the chromium–boron pair (two published sets) and a column for the thermal velocity of each line. The lists have Fell 2021
  photon recycling and the mobility of Mnatsakanov 2004. An edge table with photon recycling is made (the solver refused it
  before). The current loss analysis takes the band "Free-carrier absorption" from the solver's own balance, which books it since
  4 Dec 2026: with that solver, version 0.36 showed "other optical" too low by the whole absorption. This version takes in the
  Perovskite tab and the two top-cell models of the Tandem tab (next item).
- After version 0.36 (5 Dec 2026, Gates GP1 and GP2, made by the perovskite chat on Sebastian's instruction; record
  `gui/GATE_LOG_perovskite.md`; the version number is left to the next numbered release): a **Perovskite tab** in the "Whole
  cell" group and a choice of the top cell in the Tandem tab. The Perovskite tab solves a perovskite cell with mobile ions
  (`picaflor.pvk`: an electron transport layer, the perovskite with one mobile vacancy species, a hole transport layer, in one
  dimension): three published parameter sets as examples, every input of the three layers, interface recombination, contact
  barriers, Boltzmann or Fermi–Dirac statistics, light as a Beer–Lambert profile or as an optical stack of measured optical
  constants (transfer matrices), the stabilised curve, a forward and a reverse scan with the hysteresis index, band diagrams
  and densities, a Python script and a CSV file (`picaflor_ui/pvk_tab.py`, `static/perovskite.js`; job kind `pvk`). The Tandem
  tab's **Top cell** is the lumped circuit model (as before, the default, results and keys of stored runs unchanged) or the
  perovskite cell of the Perovskite tab (`picaflor.pvk.tandem`): the optical stack on silicon or a transmission table, planar
  or on pyramids, a resistance and a diode between the cells, luminescent coupling as an input, the stabilised curve and
  scans of the tandem voltage, and for the case its stored charge, a shunt and a breakdown voltage. The settings live in
  `case["perovskite"]` and `case["tandem"]` and do not change the results of the other tabs. Not in the interface: the
  perovskite module's transients, voltage steps, photovoltage decay and impedance, optical constants of one's own, the
  reduced model, and light that changes during a scan of the tandem. Three names of new engine options were added to
  `cases.CHOICE_NAMES` so that the page starts with the engine of 5 Dec 2026 (`mnatsakanov2004`, `fell2021_planar`,
  `fell2021_diffuse`; the rest of that work is the GUI chat's OM165). Tests `tests/test_gp1.py` (33), dry run
  `tests/dry_run_gp1.py` (15 planted errors), one command `python gui\tools\run_gp1.py`.
- Version 0.36: the Full cell tab at the temperature of the solve. With "Solve at another temperature" on, the unit-cell and
  edge tables are those of the cell at that temperature, and the metal lines' resistances are taken there with the temperature
  coefficient of resistance of silver, copper, aluminium, a typed value or none ("Metal of the lines"; the engine's
  `tmodels.fullcell_case_at_temperature`; sheet and contact resistances as typed). picaflor-s tab: the intrinsic density against
  temperature, Auger laws, the Altermatt 2006 ionisation with donor and acceptor, free-carrier absorption, and "Solve at
  another temperature" with the conversions of `PC3SDevice.with_temperature`. Run-time estimates of the temperature sweep,
  the coefficient card and the light I–V that follows the carrier densities, from `benchmarks/bench_g46_temperature.py`. The
  guide describes the new inputs.
- Version 0.35: free-carrier absorption (Optics tab): model, temperature law, a front and a rear surface region as sheet
  densities or a depth profile, the wafer's own carriers, and "Follow the solved carrier densities" for the light I–V (the
  engine's `tmodels.fca_coupled_solve`; about three times as long). The current loss analysis has the band "Free-carrier
  absorption". A picaflor-s result carries the free carriers of its region, and "Use for free-carrier absorption" copies them to
  a region of the case. The Edge tab says that the absorption reaches its table only through the short-circuit
  current typed there (the edge cell takes a uniform generation); the unit-cell table of the Full cell tab includes it.
- Version 0.34: every named option of the engine's `Physics` is on the page, its list read from the engine
  (`physics.CHOICES`): more radiative, Auger, mobility, narrowing and intrinsic-density models; the band gap, the densities
  of states, a value of ni fixed at 300 K, incomplete ionisation with the dopant species, Fermi–Dirac statistics, photon
  recycling, the lifetimes against temperature (Bulk tab); the law of J01 and J02 against temperature (Surfaces tab) and of
  the absorption (Optics tab). A table of metal impurities (Ti, Mo, Fe, FeB, Ni) adds defect levels by their density. What a
  choice needs is said by the solver's sentence before a run; a model used outside the temperature range of its source gives
  the solver's warning with the run.
- Version 0.33: the temperature of the solve. The temperature of the Geometry tab is that of the inputs; "Solve at another
  temperature" (Bulk tab) makes every task solve the cell at another one, always reached from the inputs as typed, with the
  surface saturation currents following the silicon models. "Temperature-dependent models" applies the engine's
  `Physics.temperature_set` with the wafer's dopant. The temperature coefficients and the Sweep tab's temperature use the same
  step: before, a case with a model of ni(T) kept its surface tables fixed and showed an open-circuit voltage that rose with
  temperature (+1.07 mV/K on the PERC example; now −2.09, and −2.08 with the temperature-dependent models). A layout case and a
  case with a typed ni and nothing that follows the temperature are refused for such a step, with the reason. The fit and the
  optimiser no longer offer the temperature.
- Version 0.32: the Edge and Full cell tabs follow the edge solver as it now stands. A 3D case takes an edge zone (its
  columns reach the 3D strip, along and across the fingers), a damaged strip, layouts and bulk defects; a 2D case takes bulk
  defects with the edge along the fingers. A refusal, a strip that does not converge and a warning that belongs to a numbered
  limitation of the manual show the link to it, as in the Run tab. The Edge tab says where the wall cuts the unit cell
  (through the middle of a finger or of a gap), and the Full cell tab says when the edge table's cut does not match the
  outline of its designs. A 3D case shows no Voltages input (its table has its own nodes). The run-time estimate of the 3D
  edge table is measured again on the current solver, with a factor for bulk defects.
- Version 0.31: the manual and the small items. The user guide builds with Sphinx with no warning (the tables of the controls are
  included in the tab pages and are no pages of their own); the hover helps and notes name no person, no date and no word of the
  development; the figure tool runs on Windows with the same command; the tests run with the engine of the repository on the
  path of every subprocess. A 3D case with the newer silicon models now gets its 3D edge table too (the 3D strip takes the
  physics of the case).
- Version 0.30: conveniences. A layout of your own on the Surfaces tab (rectangles and circles drawn on a plan of each face and
  edited in a table; 2D or 3D from the features); the picaflor-s tab copies the spectral transmission of its coating and surface into
  the picaflor case as well as J01, J02, Gsh and the sheet resistance; two stored runs side by side on the Results tab; a report of a
  run as one HTML file that opens without a network (Save tab); fit of up to four inputs to a measured light I–V or to lifetimes,
  and a search for the inputs that give the highest efficiency or maximum power (Sweep tab); recipes for an installed program
  (`gui/pyproject.toml`, `gui/packaging/`).
- Version 0.29: a Tandem tab in the "Whole cell" group: a two-terminal tandem of a top cell, given by its absorptance,
  reflectance and parasitic absorptance against wavelength and a two-diode law, over the cell of the case, solved under the light
  the top cell lets through; the tandem J(V) with the voltages of the two cells, the subcell currents and which one limits, the
  luminescent coupling, the top cell's optics, a Python script and a CSV file. The example top cell is illustrative.
- Version 0.28: the Sweep tab varies the inputs of the bulk extras, the optical model, the light shapes and the edge zone: a
  defect's saturation current, ideality factor and position; the diameter and position of a light spot or the width and
  position of a light line; the numbers of the Text-Z model; a factor on the lifetimes of the bulk lifetime table and on the
  generation of a profile; and every column of the edge zone. An input is offered when the case uses it, and a sweep of an
  input that would change nothing is refused with the reason. A sweep of an edge-zone input solves the whole cell at each point.
  Sweeps of the other inputs and the stored runs of the five examples are unchanged.
- Version 0.27: failures of the solver are shown as its own sentence (a strong bulk defect, an open-circuit solve that does not
  converge, a generation of the lifetime card with no steady state, a quantum efficiency that the optics cannot give), and a
  warning or message that belongs to a numbered limitation of the model links to that entry of the manual's Limits page. Text-Z
  can keep the wavelengths, and then the quantum efficiency runs with it; with a profile or without them the task ends with the
  sentence and the other tasks run. The lifetime card's highest generation is 10²¹ cm⁻³ s⁻¹ by default. The Problem tab shows three
  options that follow from the numerics choice, and the Results tab says what the Newton stage did at the points of each I–V. A
  short bulk lifetime table that needs a finer mesh shows the warning that names the resolution to use, and the run-time estimate
  counts the harmonics the solve takes. The stored runs of the five examples are unchanged.
- Version 0.26: the Edge and Full cell tabs use the physics and the surfaces of the case. The edge table is made with the
  silicon models of the case and with a 2D surface layout (the copy of the case with the original PC3D models is gone); what
  the edge solver cannot hold is refused with its own sentence, and the diode law is offered instead. An edge zone (the
  frame, margin or groove between the cut and the first unit cell) has its own front and rear columns in the Edge tab, and a
  frame line of the Full cell tab can be marked "in edge zone". A 3D case gets a 3D edge table (a strip of 3D unit cells,
  with its own voltages 0.025 V apart; the edge across the fingers is exact in 3D). The Edge tab also shows the diode fit on
  the 0.2 V window of the table where it fits best. The Full cell tab can add the shading, contact and edge losses as
  differences of runs, shows the warnings of the network in plain words, and notes when a chamfered or polygon outline with
  the edge on the x or y sides only gives results that differ from runs stored with it. The busbars of the H-pattern shade
  the cell through the network itself (no separate shading map). Results of the other tabs and the stored runs of the five
  examples are unchanged.
- Version 0.25: the Manual button (see "Manual" above): a user guide of the page built from the running page, with the engine documentation shown beside it and not copied. The results and the stored runs of the five examples are unchanged.
- Version 0.24: four settings of the engine that the interface did not have, each optional and off in a case that does not use it
  (a case file of an earlier version opens with all four off, and the results and the stored runs of the five examples are unchanged).
  Bulk tab, "Bulk extras": a table of the effective bulk lifetime against the excess carrier density (Δn in cm⁻³, τ in µs), either
  as the whole bulk recombination of the wafer (surfaces and contacts are not touched) or as extra recombination added to the
  models, with a chart of the table and of the interpolation between its points (a straight line in ln τ against ln Δn, constant
  beyond the ends). Bulk tab, "Bulk defects": point, line and plane defects, each with its position (a percentage of the width, the
  length and the thickness), saturation current and ideality factor, and for the line and the plane the axis they run along or
  face, and a drawing of the cell from above with the defects where the inputs put them. A point defect, and a line or plane
  that does not run across the whole cell length, need the 3D cell; the interface says so and where to switch. The values filled in
  by "Example values" are illustrative orders of magnitude, not taken from a reference; a defect with a very large saturation
  current pins the carrier density where it sits and the open-circuit solve may not converge (the run then says so in a sentence).
  Optics tab, "Optical model": the optics of PC3D (the default), Text-Z optics (external transmission as a number or a table of
  wavelength, path-length model Green, 4n², McIntosh, a table of Z or the extended Basore model, first-pass angle), or a
  generation profile typed as a table of depth and generation (and, for a profile across the width, the lateral positions),
  with a chart of the generation against depth, the generation current, and for Text-Z the share of the photons absorbed
  and Z against wavelength. These replace the generation of the front light; the rear light, monochromatic light and the quantum
  efficiency are not available with them (a quantum-efficiency task that is on is left out of the run, with a warning), and
  efficiencies use the power of the spectrum of the Optics tab. Optics tab, "Shape of the light": uniform, a Gaussian spot (or a
  buried point source) or a line (Gaussian or box, along the face, the side or the diagonal) on each face, with a map of the
  shape drawn to scale; the intensity of the Optics tab is the value at the peak. A spot and a line along the side or the diagonal
  need the 3D cell. The Python script and the PC3D device file carry all four settings. The run-time estimate has the measured
  cost of the settings (benchmarks/bench_g30_g34.py).
- Version 0.16: the fields explorer of the picaflor results names the options that remove the current-density maps. With the mobility not "PC3D" (Klaassen 1992) or the band-gap narrowing not "None" (Schenk 1998), the engine's transport coefficients vary with position and the currents cannot be formed from a constant diffusivity; the fields button then solves with the chosen physics, shows every other field, and states in a warning, beside the button before the solve and above the explorer after it, which of the options are active (label and name as in the Physics tab) and what to choose to get the current maps. The warning follows the case that was run, which is the case the button solves. The picaflor-s Solution domain drawing can be turned: drag to rotate (0.5° of azimuth per pixel across, 0.4° of elevation per pixel up and down, elevation 15° to 60°), double-click to return to the default view. The box of the drawing is fitted to its content, so it takes about 21 % less height than before and does not change size while it turns; the block has edge lines, the label a white halo, and the footnote is the line under the drawing. The engine is unchanged.
- Version 0.15: the two-diode fit of the light I–V is a panel of its own, "Two-diode fit of the light I–V (program fit)", that can be run again alone. The program fit is this program's fitter. By default it weights every point relative to its current (so the points near open circuit, where J01 and J02 act, count as much as those near short circuit), holds the second ideality factor n2 at 2, fits the series resistance (search from 0 to 5 Ω·cm², refined) and allows a shunt conductance (never negative); J01, J02, the photocurrent and the shunt conductance are never negative. The panel has the options: weights (relative or unit), n2 (a value from 1 to 3, or "Fit n2 freely" inside a range), Rs fitted or fixed at a value, shunt allowed or not, and the voltage window used. "Fit" fits the points of the result again with them at once (no simulation; the request is `POST /api/fit`, with the points, the temperature and the options); "Defaults" restores the defaults. The options stay while the case is run again and are applied to each new result. The panel shows the simulated points, the fit and |Jsc − J| on the right axis, the relative error of every point used, the parameters with their standard errors and units, the correlation of J01 and J02, the condition number and the errors, and sentences for noteworthy cases (n2 at the edge of its range, a parameter at zero, Rs at the edge of its search). The PC3D fit is the one of the original program, in the engine: n2 fixed at 2, every point weighted by its absolute error (so the points near short circuit and the maximum power point decide) and Rs found by steps of 0.02 Ω·cm² and a parabola. It is no longer drawn in the Results tab; its numbers are still in the result data. With n2 at 2 both fits solve the same model, so on the examples J01 agrees within about 10 % and J02 within a factor of two (the effect of the weights); with n2 free the program fit can reach a smaller error with parameters that no longer describe two diodes, because J01, J02 and n2 are strongly coupled. The engine is unchanged.
  Patch to 0.15 (12 Nov 2026): every warning of the solver in a result begins with the scan that raised it ("Pseudo I–V: OuterNewtonWarning: …"; "Preparing the device: …" for the set-up), and the current loss analysis carries a warning when the open-circuit solve leaves a terminal current of more than 2 × 10⁻⁴ of the generation current ("Light I–V: current loss analysis: …"; the examples PERC, TOPCon and IBC 3D are within it). The numbers of a run are unchanged.
- Version 0.14: measured data in the Results tab. "Export to CSV", directly under the tiles, saves all plotted data of the page (every series of every chart, including kept runs, the loss analyses at the voltage of the slider, the fit and the carrier map) as one table with the columns panel, series, x_label, x, y_label, y. "Import data" reads a table with one measured curve (comma, semicolon, tab or blank separated; a header, `#` lines and decimal commas are understood), asks for the plot (light I–V, dark I–V, pseudo I–V, Suns-Voc, EQE or IQE), the columns, the units (V or mV, nm or µm; mA/cm², A/cm², mA or A with the cell area; % or fraction) and the sign, and draws the data as markers in that plot (a light I–V also gets the power V·J on the right axis). The data stay in the page while the inputs are changed and the case is run again, so the simulation can be tuned towards them; "Remove" deletes them. A Residuals section appears just above the heading "Fields at the maximum power point": the residual (simulation minus data, with the simulated curve interpolated by a monotone cubic between its points), the relative residual, a table of statistics, and for a light I–V the figures of merit (Jsc, Voc, Pmax, fill factor, efficiency) of the data beside those of the simulation. The heading "Fields at the maximum power point" is larger. Nothing of the engine changed.
- Version 0.13: the loss analyses of the Results tab. The panel of the free-energy analysis is called Free Energy Loss Analysis (FELA), after Brendel, Dreissigacker, Harder and Altermatt (Appl. Phys. Lett. 93, 173503, 2008): generation and recombination rates are multiplied locally by the quasi-Fermi-level separation, so every bar is a power (current times quasi-Fermi-level separation). Its axis has a box for the lower limit (the default is the output share minus 3, rounded down, so 89 % for an output of 92.6 %) and a Default button, and the labels no longer leave the drawing. The new Current Loss Analysis (CLA) draws the light I–V at one sun as the lower edge of a stack of bands: from J_ideal (the photon current up to 1200 nm, about 46.5 mA/cm² for AM1.5G; the photons beyond are not booked) down through the optical losses to the generation current, and from there down through the recombination currents of each mechanism (bulk, front and rear surface, shunts, minority path of a contact) to the terminal current at every voltage from 0 to Voc. A slider chooses one of the solved voltages and a waterfall beneath it shows the same losses in mW/cm², each as its current times the terminal voltage (so the bars add up to the terminal power); a button jumps to the maximum power point, and a box adds the incident power and the photon energy that is not converted at the start. The losses are the engine's own current loss analysis (`picaflor.analysis`), taken after every solve of the light I–V; nothing of the engine or of any earlier result changed.
- Version 0.12: every Run button has an estimate of its run time beside it (the header, the Run tab, each task card, the sweep, the fields button, the picaflor-s Run and the picaflor-s explorer), made from the inputs without solving anything and updated a moment after each edit. It comes from a model measured on this program's own benchmarks (the scripts and their output are in `benchmarks/`, the constants and their provenance in `picaflor_ui/cost_model.json`, the fit in `tools/fit_cost.py` and the check against runs that were kept out of the fit in `tools/check_cost.py`). It is for one worker. On held-out runs 94 % of all estimates were within a factor of 2 of the measured time and the median of estimate/measured was 0.98; the picaflor estimates are within a factor of 2 in every held-out row, the picaflor-s ones less often (88 % of the Run rows and 74 % of the explorer rows), and the picaflor-s explorer under light and the Lateral mode are the least certain (up to a factor of 3), and a solve that converges with difficulty can take many times longer than estimated. After two or more runs on this computer the estimate is scaled by the ratio of the measured to the estimated times of the last five runs ("adjusted to this computer"). A case whose result is stored shows "stored, appears instantly". New cases and all examples now start with Modern silicon (all models on: radiative recombination Altermatt 2005, intrinsic density Niewelt 2022, mobility Klaassen 1992, band-gap narrowing Schenk 1998, ni of Couderc 2014); it solves about four times slower than the original PC3D v1.7 physics on a default PERC case (the Klaassen mobility is most of that). The Bulk tab names the set in use and the first button returns to PC3D v1.7. A case file keeps the physics it carries, and so does a PC3D device file that is opened from disk.
- Version 0.11: the Overall surface solve no longer makes the explorer's solves; the explorer in section 2 starts empty at the Box boundary of the inputs and one voltage (0.5 V), and the solve button always solves. The Recombination macro takes a number of dark solves (7 by default, evenly from 0.1 to 0.7 V) set by three small inputs in the group "Recombination macro" (3 to 15 points, voltages from 0.05 to 0.85 V); PC3S's own three points (0.3, 0.5, 0.7 V) are always solved too for the three-point comparison. The Solution domain drawing is smaller and sits above the results. The resolution help and the macro text say that the box is 1D for a planar surface, 2D for grooves and 3D for pyramids. In picaflor a new case has Light, Dark, Pseudo and Suns-Voc switched on with 30 points each.
- Version 0.10: the resolution (now worded as nodes in depth: N intervals, N + 1 nodes), the new stop goal and the new iteration limit sit in one row beside the Run button of the picaflor-s tab; they apply to the three macros and to the explorer and are saved in the case file. The box boundary is in a group "Recombination macro" with guidance (Bipolar when the box contains a junction, Floating when it does not) and a line that states whether the present inputs contain one. The picaflor-s tab has its own "Open case (.json)" button next to "Save case (.json)"; the Start tab's button refuses a picaflor-s file and says where it belongs. Engine warnings (a Newton solve that fell back to relaxation) and the macros that did not converge are shown in the results; opening a case or pressing an example marks the earlier results as belonging to the earlier case and clears the explorer.
- Version 0.9: the picaflor-s tab has two sections. Section 1 runs the three macros: Recombination (dark solves at 0.1, 0.3, 0.5 and 0.7 V and a weighted two-diode fit through the four points; the three-point fit of PC3S is shown for comparison), Sheet Rho and Spectral. The inputs are on the left; the six result boxes, the dark J(V) points with the fitted curve and the spectral plots are on the right, with the solution domain below them. Section 2 is the explorer. It offers the five contact modes (Bipolar, Floating, Open, FlatBand, Lateral) with a text for each, and after a Run it shows the dark solves of the Recombination macro without solving again; another mode, illumination or voltage list starts a new solve. A Run takes longer because of that preload (about 1.5 minutes more on the 40-point grids).
- Coating n,k tab (v0.4): n and k of the coating materials, editable parameters, CSV import (fitted to the five-parameter
  model of picaflor-s) and a template download.
- Edge tab: the edge current of a cut face (a recombination velocity S or saturation currents J01, J02 per area of the
  face, an optional damaged strip next to it), solved on a cross-section a few unit cells wide with the wall and with a
  mirror in its place, against voltage and illumination (the edge table, in A per cm of edge). It gives the diode fit of
  the dark edge current (J0 per length, ideality factor), the edge current at the unit cell's maximum-power voltage and a
  first estimate of the edge share of square cells. The tables are made with the physics, the surfaces (columns or a
  layout) and the bulk defects of the case, with series resistance 0. An edge zone (frame, margin or groove) can lie between
  the wall and the first unit cell. A 3D case gets a strip of 3D unit cells next to the wall, with its own voltages 0.025 V
  apart. The tab says where the wall cuts the unit cell. The generation of the cross-section is uniform, given as a
  short-circuit current density.
- Full cell tab: the whole cell as a network of patches, each drawing the current of the unit cell (a table of current
  density against voltage and illumination, made from the case with series resistance 0) and joined to the terminals by
  the metal of a design. Designs: H-pattern (fingers and busbars, busbars fed at both ends, at one end or along their whole
  length, straight or tapered fingers, optional rear grid), multi-wire (busbarless), interdigitated back contact, a
  conducting sheet with one finger, a conducting strip contacted at its edges, a conducting sheet collected on all four
  sides, and one collecting line; full or half cells, square or chamfered corners. The edge of the outline is none, a diode
  law (J0 per length) or the edge table of the Edge tab (both tables use the physics of the case; the tab says when the edge
  table's cut does not match the outline, which lies in the middle of a gap). The results are
  the light I–V, the power at the maximum power point by kind of metal with the edge, the voltage over the cell, the edge
  loss against the same cell with no edge and, on request, the efficiency against the size of a square cell. Under
  Advanced, the geometry itself (lines, sheets, pads) can be edited in tables. The tables of the unit cell and of the
  edge are kept in `runs/tables/`, so a change of the design solves only the network.
- `GATE_LOG.md` criteria, results and open items.

## Limits of this version

A case with a typed ni and the device file's temperature model off cannot be taken to another temperature, so it has no temperature coefficients, no temperature sweep and no "Solve at another temperature" (a case with a layout can, since 0.41). The temperature sweep takes the solver's own number of points for each light I–V. Free-carrier absorption has one region per face (not one per region of a layout or of the 3D grid), does not act with Text-Z optics or a generation profile, and follows the solved carrier densities in the light I–V only (by their mean over the wafer); the edge table sees it only through the spectrum table. The metal lines of the Full cell tab follow the temperature; contact and sheet resistances do not.

Progress is shown per task (the engine reports no progress inside a solve). The Transients tab accepts plain 2D cases only: the wafer is
treated as the same everywhere along its surface (the surfaces are the width-weighted average of the columns, or one
column), and a case with a layout, a 3D case or a contact model the transient solver does not have is refused with the
reason. The Luminescence maps neglect the lateral spreading of the emitted photons inside the wafer. The lifetime card
leaves out a generation at which no steady state is found, with the solver's sentence. The defect values offered are weaker than
the engine's own defaults for all three kinds: at the engine's line value (1e-8 A/cm) the light I–V runs but the dark I–V of the
examples ends with the solver's sentence, and dark points next to strong point and plane defects do not converge. The edge table is refused for what the edge solver cannot hold, in 2D and in 3D:
a carrier-selective layer, a Schottky contact with a minority path, the vertical resistance of a layer and a resistive
metal (limitations L39 and L40 of the manual). In a 3D case small round rear contacts (below about 55 µm radius in a 1 mm unit
cell) do not converge (L41). The 3D table is made on one mesh level: against the next level it differs by up to 1.9 % up to
0.6 V and 3.5 % at 0.65 V for a cell with rear point contacts, and by up to 1.1 % for an IBC cell (L42); bulk defects make it
longer (their edges add points to the mesh). In 2D an edge across the fingers is approximate (the surfaces are averaged over the columns; within
about 10 % on the PERC and TOPCon examples) and cannot have an edge zone or bulk defects; one edge table serves every side of
a whole cell. The Tandem tab's top cell is a lumped two-diode cell with optical tables (no drift-diffusion inside it) or the perovskite cell of the Perovskite tab (one-dimensional, with one current density through both cells: no current that spreads sideways between them); the bottom cell takes its light through the spectrum of the Optics tab only (Text-Z optics and a generation profile are refused), and a top cell that limits the current needs a shunt resistance for the short-circuit current to be found. A half or segmented cell is made by giving
the cell the smaller size. A layout of your own gives each feature one set of properties (no grading inside a feature). The fit takes up to four positive inputs and a light I–V or lifetimes; the optimiser maximises the efficiency or the maximum power of the light I–V only. picaflor has no coating model: a coating reaches the picaflor case only through the spectral transmission copied from the picaflor-s tab. Cases with a layout cannot be exported as PC3D
device files; use Save case or the Python script.

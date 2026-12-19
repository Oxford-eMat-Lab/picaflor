# Frequently asked questions

**Do I need Excel?**
No. picaflor runs PC3D's and PC3S's physics in Python. Excel is only needed if you want to open the same device in the
original PC3D, or read a PC3S workbook (picaflor reads the saved cells of the `.xlsm` file without Excel).

**Will I get exactly the same numbers as PC3D?**
Yes, bit for bit, with `Simulation(dev, numerics=Numerics.legacy())` and the v1.0 extensions off (the default)
({doc}`validation`). Remember that PC3D's `resolution` and `convergence` are not stored in its files; picaflor uses
`"Auto"` and 10⁻³, PC3D's defaults.

**Then why do the default results differ from PC3D's?**
PC3D stops iterating when the total recombination changes by less than its goal between two iterations. This leaves
its answer short of the solution of its own equations: by 1–2 % in the total recombination of a typical single solve and by
several per cent on fine 2D and 3D grids. By default picaflor runs PC3D's iteration and then solves the same equations to
round-off by Newton's method, so it returns the converged answer. For PC3D's PERC example, Voc and Jsc move by a few 10⁻⁵ and FF
and efficiency by 5·10⁻⁴; single operating points on fine grids can move by several per cent. See {doc}`user_guide/numerics` and example notebook 10.

**Scripts or notebooks?**
Either. `picaflor` is an ordinary Python package. The examples are notebooks because they mix explanation, code and
figures; your own studies can be plain scripts.

**Why does `pip install -e .` matter?**
It registers the package with your Python, so `import picaflor` works from any folder, and `-e` makes your edits to the
source take effect immediately ({doc}`installation`).

**Contact mode and Voc mode: the difference**
Contact mode fixes the voltage between the electron and hole contacts and computes the current. Voc mode disconnects
the minority-carrier contacts and finds the open-circuit voltage ({ref}`voc-mode`).

**Why is my 3D layout running in 2D?**
picaflor, like PC3D, only runs the 3D solver if something actually varies along y: different rows in a surface table, a
point or non-`Face` line of light, or a y-dependent defect ({ref}`dimension-rule`).

**Why are some I–V points missing?**
They did not converge and are skipped, as in PC3D. This usually happens at low bias in lightly doped wafers under
strong light ({doc}`user_guide/simulations`). With the default numerics a point is kept if either PC3D's iteration or
the Newton stage converges, and in an I–V a point the Newton stage cannot solve from PC3D's state is solved again
from a converged neighbouring voltage, so far fewer points go missing than in PC3D. A point that still fails comes with
an `OuterNewtonWarning` that says why, as far as picaflor can tell ({doc}`limits`).

**Why is `r.j_terminal` negative?**
The sign convention is positive for current delivered by an illuminated cell. In the dark at forward bias, current
flows into the cell and J is negative.

**My contact collects the wrong carrier.**
The carrier is set by the sign of the sheet resistance under the contact (negative: electrons, positive: holes; zero:
the wafer's majority carrier). Check the signs and the wafer doping sign ({doc}`user_guide/devices`).

**How do I model a cell larger than the unit cell (busbars, edges)?**
With the full-cell network of v1.0 ({doc}`modelling/network`): compute a unit-cell table with picaflor, then lay out
fingers, busbars, pads, edge recombination and illumination maps with `FullCell`, and a rear grid with `RearGrid`. Example notebook 5 shows it.

**Which v1.0 options does my device use?**
`dev.physics` shows them; `dev.physics.is_default` is True for PC3D's physics. `dev.front_layout`, `dev.rear_layout`
and `dev.user_generation` are None unless set ({doc}`reference/physics_parameters`).

**Can picaflor model TOPCon, heterojunction or IBC cells?**
Yes, within the conductive-boundary model; see {doc}`user_guide/architectures` for the set-up of each one, and
example notebooks 4 and 5.

**How do I get the quasi-Fermi levels or Ψ inside the bulk?**
The results hold Γ in the volume and Γ, Ψ on the surfaces. φp and φn at the surfaces follow from
{func}`picaflor.state.phi_p` and {func}`~picaflor.state.phi_n`. Ψ inside the bulk is not stored by the solver.

**Can I use a different spectrum or absorber?**
Yes: replace the rows of `spectrum` (λ, power per bin, α, filter). Keep wavelengths increasing; unused rows must be 0.
`dev.with_spectrum("AM1.5G", step=5)` puts the ASTM G173-03 spectrum in bins of 5 nm, and
{func}`picaflor.data.spectrum_table` makes a table from any spectral irradiance ({doc}`modelling/spectra`). A table that
lists only part of its light keeps the efficiency referred to the whole light through `incident_power`.

**Can I make plots look like the notebooks?**
Use `examples/example_helpers.py` ({doc}`user_guide/plotting`).

**How do I cite picaflor?**
Cite PC3D and PC3S and Basore's papers, as their author asks, and picaflor ({doc}`references`).

**Does picaflor simulate perovskite cells?**
Yes, with the separate module `picaflor.pvk`: a planar perovskite cell between two transport layers, in one dimension,
with mobile ion vacancies ({doc}`perovskite/index`). `import picaflor` does not load it; import `picaflor.pvk`.

**Which perovskite solver should I use?**
`PVKStack`, the default. The reduced surface polarisation model (`PVKSimulation`) is fast and transparent but fails
where a transport layer supplies many carriers, where the ions lag the voltage by more than about 0.3 V, and for flat
bands, undoped transport layers or Schottky contacts ({doc}`perovskite/user_guide/reduced_model`).

**What are the stabilised and the frozen J–V curves?**
The stabilised curve has the ions at rest at every voltage (a very slow scan); the frozen curve keeps the ions as they
were after a pre-bias (a very fast scan). A scan at a finite rate lies between them, and the difference between its
reverse and forward branches is the hysteresis ({doc}`perovskite/user_guide/simulations`).

**Why does the photovoltage without the carriers' storage start at 1 µs?**
Without the storage the carriers follow at once, and below about a microsecond an open-circuit time step has no
solution. With `PVKStack(carrier_storage=True)` the march starts at nanoseconds ({ref}`LP15 <limit-lp15>`).

**What is preconditioning?**
Holding the cell at a voltage, in the light or the dark, for a time before a measurement, so that the ions start from a
known state ({func}`picaflor.pvk.protocols.precondition`).

**What is a skin in the perovskite module?**
The minority carriers of a transport layer, described by a saturation current density J₀ at the interface, computed
from the state, rather than solved; the term is PC3D's ({doc}`perovskite/modelling/transport_layers`).


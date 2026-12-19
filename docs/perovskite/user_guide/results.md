# Results and plotting

Units on this page: cm for positions, eV for energies (relative to the Fermi level of the ETL contact), cm⁻³ for
densities, V, A/cm², s.

## States

A {class}`~picaflor.pvk.stack.StackState` holds `V`, `J`, the profiles on the stack's grid — `psi` (every node),
`vacancies`, `n`, `p` (the perovskite's nodes) and, with the layers' majority carriers solved, `etl_major` and
`htl_major` (each layer's nodes) — the vacancy `level` (at rest), the number of iterations `passes`, `converged` and the
`illumination`. With a second ionic species (`second_species`) it also holds `ions2`, that species' density on the
perovskite's nodes, and `level2`, its level at rest; without one `ions2` is None. Derived quantities:

| method | result |
|---|---|
| {meth}`~picaflor.pvk.stack.PVKStack.band_diagram` | the state as a band diagram (below) |
| {meth}`~picaflor.pvk.stack.PVKStack.identities` | Gauss's law over the stack, the vacancy number − 1, the contact potentials |
| {meth}`~picaflor.pvk.stack.PVKStack.skin_losses` | the current lost in each skin, J₀(np/n_i² − 1) (A/cm²) |
| {meth}`~picaflor.pvk.stack.PVKStack.majority_currents` | with the layers solved: the majority current into each metal |
| {meth}`~picaflor.pvk.stack.PVKStack.exchange_fluxes` | the scale of the round-off of those currents |
| {meth}`~picaflor.pvk.stack.PVKStack.layer_resistance`, {meth}`~picaflor.pvk.stack.PVKStack.terminal_voltage` | first-order resistance of flat layers ({ref}`LP10 <limit-lp10>`) |

```python
st = stack.rest(1.15)
print(f"J = {1e3 * st.J:.3f} mA/cm2; skin losses {', '.join(f'{1e3 * x:.3f}' for x in stack.skin_losses(st))} mA/cm2")
print("majority currents into the metals:", ", ".join(f"{1e3 * x:.3f}" for x in stack.majority_currents(st)), "mA/cm2")
```

```text
J = 9.219 mA/cm2; skin losses 0.033, 0.143 mA/cm2
majority currents into the metals: 9.219, 9.219 mA/cm2
```

## Scans and transients

A {class}`~picaflor.pvk.stack.StackScan` holds, per step, `V`, `J`, `J_carriers` (the carriers' part of the current), `t`,
the vacancy `number` and the Newton iterations `newton`; the `last` state (to continue with), the `start`, the `rate`,
`illumination` and `method`; `kept` the states that {meth}`~picaflor.pvk.stack.PVKStack.scan_figures` needs and `states`
all of them with `keep=True`. A {class}`~picaflor.pvk.stack.StackTransient` holds `t`, `V`, `J`, `J_carriers`, `number`,
`newton` at the output times, the counts `steps`, `rejected`, `solves`, the times `jumps` of the jumps the march
took (listed or found), the `last` state and, with `keep=True`, the `states` of every step. With a second ionic species
both carry `number2`, that species' mean density over its own (each species keeps its number to round-off).

## Band diagrams

{meth}`~picaflor.pvk.stack.PVKStack.band_diagram` returns a {class}`~picaflor.pvk.bands.BandDiagram`: positions `x` (cm, 0 at
the ETL interface, the interface nodes doubled, one for each side), the `layer` of each point (0 ETL, 1 perovskite,
2 HTL), the `potential`, the band edges `Ec`, `Ev` and quasi-Fermi levels `Efn`, `Efp` (eV, relative to the Fermi level
of the ETL contact, so the HTL contact's level lies at −V), and the densities `n`, `p`, `vacancies` (and `ions2` with a
second ionic species, NaN outside the perovskite):

```python
import matplotlib.pyplot as plt

bd = stack.band_diagram(stack.rest(1.0))
fig, ax = plt.subplots(figsize=(6, 4))
ax.plot(1e7 * bd.x, bd.Ec, color="tab:blue", label="E_c")
ax.plot(1e7 * bd.x, bd.Ev, color="tab:orange", label="E_v")
ax.plot(1e7 * bd.x, bd.Efn, "--", color="tab:blue", label="E_Fn")
ax.plot(1e7 * bd.x, bd.Efp, "--", color="tab:orange", label="E_Fp")
ax.set_xlabel("position (nm)")
ax.set_ylabel("energy (eV)")
ax.legend()
print(f"{len(bd.x)} points; E_Fp at the HTL metal {bd.Efp[-1]:.4f} eV")
```

```text
543 points; E_Fp at the HTL metal -1.0000 eV
```

## The standard figure

{func}`~picaflor.pvk.bands.standard_figure` draws, for a `PVKStack` (or a `PVKSimulation`), the band diagram and the
densities at equilibrium and at the stabilised maximum power point, the densities within twelve Debye lengths of each
interface, and the J–V curve (stabilised; with `rate`, the reverse and forward scans of `standard_result`), with
|J − J_sc| of every trace on a logarithmic right-hand axis. It returns the figure and the
{class}`~picaflor.pvk.bands.StandardResult`, whose `figures` hold J_sc, V_oc, P_max, FF, the maximum power point and, with
scans, the figures and hysteresis index of each branch. A result computed before can be passed as `result`; `overlay`
draws the results of another solver over the module's (the form of the dictionary is in the function's description).
The figure is on {doc}`../quickstart`.

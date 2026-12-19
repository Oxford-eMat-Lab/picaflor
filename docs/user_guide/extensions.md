# Using the extensions

This page covers the switch for each extension of picaflor 1.0 and of version 2.1, its inputs and the checks it needs. The
physics behind each one is in the modelling guide ({doc}`../modelling/extensions`). The analysis functions of version 2.1
have their own page ({doc}`analysis`). Example notebooks put them to work ({doc}`../tutorials/index`):

| notebook | extensions |
|---|---|
| 4, 5 | v1.0: layouts, modern silicon models, J0(V) from PC3S, MIS contacts, vertical contact resistance, luminescence, full cell |
| 11 | every version 2.1 extension once (a catalogue) |
| 12 | defect levels, boron–oxygen, lifetime tables; fixed charge; QSS lifetime; PCD, TPV, TPC |
| 13 | Schottky and TLS contacts, a TLS stack per polarity, vertical resistance under skins, unit-cell metal |
| 14 | Text-Z optics |
| 15 | two-terminal tandem |
| 5 (section 7) | rear grid in the full cell |
| 9 (section 5) | Fermi–Dirac statistics, incomplete ionisation and Schenk band-gap narrowing in picaflor-s |

Nothing changes unless you ask for it. A device read from a PC3D file has `physics = Physics()`, no layouts and no
user generation, and runs exactly as PC3D v1.7.

## Silicon models

```python
from picaflor.physics import Physics

dev = dataclasses.replace(dev, physics=Physics.modern())          # all five models
dev = dataclasses.replace(dev, physics=Physics(radiative="altermatt2005", intrinsic="niewelt2022"))   # some
```

| field | values |
|---|---|
| `radiative` | `"off"`, `"altermatt2005"`, `"blow_constant"` |
| `intrinsic` | `"pc3d"`, `"niewelt2022"` |
| `mobility` | `"pc3d"`, `"klaassen1992"` |
| `bgn` | `"none"`, `"schenk1998"` |
| `ni_model` | `"input"`, `"couderc2014"` |

- With `ni_model="couderc2014"`, the device's `ni` input is not used; n_i follows from the temperature.
- With `mobility="klaassen1992"`, `si_diffusivities` and the entered diffusivities are not used in the bulk: D_n and
  D_p follow from Klaassen's mobilities at the local carrier densities (and at Γ = 0 for the solver's splitting
  constant).
- Your τn and τp now describe SRH only. If your lifetime data included Auger or radiative recombination, as an
  effective lifetime does, do not count it twice.

### Defect levels, boron–oxygen and lifetime curves

```python
from picaflor.srh import level_from_sigma

lv1 = (0.30, 2e-3, 20e-3)                                  # E_t − E_i (eV), τ_n0 (s), τ_p0 (s)
lv2 = level_from_sigma(-0.25, 1e-14, 1e-15, 1e11)          # from σ_n, σ_p (cm²) and N_t (cm⁻³)
ph = Physics.modern(srh_levels=(lv1, lv2))                 # added to the device's own mid-gap SRH
ph = Physics.modern(srh_levels=(lv1,), srh_device=False)   # the levels replace it
ph = Physics.modern(bo_defect=(7e17, 3.0, 0.0))            # boron–oxygen: O_i (cm⁻³), m, deactivated fraction
ph = Physics.modern(bulk_tau_table=((1e13, 1.5e-3), (1e15, 1.2e-3), (1e16, 6e-4), (1e17, 1e-4)))   # Δn, τ_bulk
```

- `bulk_tau_kind="total"` (default) uses the table as the whole bulk recombination, intrinsic included;
  `"extrinsic"` adds it to the other models.
- The B–O defect needs a p-type wafer; [B_s] is its doping.
- Models and sources: {ref}`srh-levels`.

## Injection-dependent surfaces

```python
# J0 of the passivated rear as a function of the local splitting (factor relative to the region's J01)
ph = Physics(skin_j0_rear=((0.55, 3.0), (0.60, 2.0), (0.65, 1.2), (0.70, 0.8)), skin_j0_x="v")
# or of Δn at the surface (cm⁻³), F linear in ln Δn
ph = Physics(skin_j0_rear=((1e14, 1.5), (1e15, 1.2), (1e16, 1.0)), skin_j0_x="dn")
# surface SRH on the front (S_n0, S_p0 in cm/s), added to the J01 law
ph = Physics(skin_srh_front=(50.0, 5.0))
# the same under a fixed charge of −1.5e12 cm⁻² (an AlOx-like rear)
ph = Physics(skin_srh_rear=(1000.0, 100.0), skin_charge_rear=-1.5e12)
```

- By default the laws act on the nodes **without** a contact (`skin_j0_apply="passivated"`); use `"all"` to include
  contacted nodes.
- To use absolute J0 values, set the region's `jo1` (fA/cm²) to a reference J0_ref and give F = J0/J0_ref.
- From PC3S (the picaflor-s add-on): `picaflor_s.coupling.j0_table(pc3s_device, voltages=...)` returns `rows` (with
  `skin_j0_x="v"`) and `j0_ref` ({doc}`../modelling/skins`).

## MIS contacts and vertical resistance

```python
A_N, A_P = 112.0, 32.0                         # Richardson constants, A/(cm² K²), electrons and holes
ph = Physics(mis_rear=(0.45, 1.0, A_N, 0.0))   # φ_B (eV), P_t, A*, ρ_par (Ω·cm², 0 = none) at every rear contact
ph = Physics(contact_rv_front=1e-3)            # 1 mΩ·cm² in series under every front contact
```

- Use the Richardson constant of the carrier the contact collects: electrons for an n⁺ contact, holes for a p⁺ one.
- The element acts **at the contacts**. A passivating contact that collects over the whole surface (TOPCon, a
  heterojunction) is a full-area contact ({doc}`architectures`).
- A high barrier or a small P_t gives an S-shaped I–V. PC3D's I–V post-processing, an 8-point sweep with a quadratic
  maximum-power fit, may then report `voc` or `ff` as None. Sweep `sim.solve(V)` on a dense voltage grid to see the
  curve.
- Strongly non-linear contacts can need more than PC3D's 30 outer iterations with `Numerics.legacy()`:
  `Simulation(dev, max_iterations=100)`. The default Newton stage converges from PC3D's result in a few steps.
  Check `result.converged`.

## Vertical resistance under skins

```python
ph = Physics.modern(skin_rv_rear=5e-3)        # 5 mΩ·cm² between the bulk and the rear skin, at every skin node
```

- It acts wherever the skin conducts (non-zero sheet resistance), contacted or not: a tunnel oxide under poly-Si.
- `contact_rv_*` covers only the contacted area; both can be set on one face, not with `mis_*` or `ms_*`.
- In 1D it is the same as `contact_rv_*` (no lateral current).

## Resistive metal in the unit cell

```python
ph = Physics(metal_rear=0.5, metal_links_rear="y", metal_pad_rear="y0/y1")   # IBC fingers along y, busbars at y = 0 (holes), y = L
```

- R_sh in Ω/sq; a line of width w (cm) in the cell with r Ω/cm has R_sh = r·w.
- Lines run from the pad edge to the farthest contact of each row or column; `"xy"` is a sheet over the whole face.
- 2D: lines along x only. Not in 1D, not with MIS, MS or `skin_rv_*` on the same face
  ({ref}`unit-cell-metal`).

## Two-terminal tandem

```python
from picaflor.tandem import TopCell, Tandem

top = TopCell(absorptance=((300, 0.9), (700, 0.9), (740, 0.0)), reflectance=((300, 0.03), (1200, 0.03)),
              j02=1e-12, rs=0.5, rsh=1e4, eg=1.68, n_index=2.5, eta_ext=0.05)    # illustrative top cell
iv = Tandem(dev, top, coupling=True).light_iv()
print(iv.voc, iv.jsc, iv.ff, iv.efficiency)
```

- The bottom cell is `dev` under T_ext = 1 − R_ext − A_ext − A_gen (its filter column); `iv.curve` holds (V, J,
  V_top, V_bottom, J_lc).
- `coupling=False` or no `n_index`: no luminescent coupling ({ref}`tandem-model`).

## Text-Z optics

```python
from picaflor.textz import TextZ, textz_device

opt = TextZ(t_ext=0.95, model="green", n=3.5, theta1_deg=41.4)   # illustrative T_ext, n and pyramid angle
dev_tz = textz_device(dev, opt)                                  # the device with the Text-Z generation
print(opt.jg(dev))                                               # J_G, A/cm²
```

- Models `"4n2"`, `"green"` (need `n`), `"mcintosh"` (`z0`, `zinf`, `zp`), `"user"` (`z_table`), `"basore"`
  (`basore=dict(rf1=..., rfn=..., rb1=..., rbn=..., rear="diffuse", front="diffuse")`) ({ref}`textz-model`).
- `spectral=True` keeps the wavelength resolution of the optics: `opt.monochromatic(dev, lam, alpha, phi)` is the
  generation of one wavelength, and the quantum efficiency tasks use it ({doc}`eqe`). Off by default; it changes no light I–V.

## Transport-layer selective (TLS) contacts

```python
ph = Physics(tls_front=(0.92, 112.0, 32.0, 0.29, 0.0))   # φ_B,el, A*_el, A*_hol, Δ_el, Δ_hol (illustrative)
```

- Every contact of the face collects its carrier over its barrier; the other carrier crosses into the same metal and
  recombines ({ref}`tls-contacts`). Without offsets at majority-polarity contacts it is the MS contact.
- A stack per polarity on one face (an IBC rear):

```python
ph = Physics(tls_rear=(0.92, 112.0, 32.0, 0.3, 0.0),     # hole contacts: holes over 0.2 eV (illustrative)
             tls_n_rear=(0.2, 112.0, 32.0, 0.0, 0.3))    # electron contacts: electrons over 0.2 eV (illustrative)
```

## Schottky (MS) contacts

```python
ph = Physics(ms_rear=(0.25, A_N, A_P))                 # φ_B (eV) of the collected carriers, A*_maj, A*_min
ph = Physics(ms_rear=(0.62, A_N, 0.0),                 # no minority path
             ms_image_rear=(1e15, 0.35))               # image-force lowering: N (cm⁻³), ψ_bi (V)[, ε_r]
```

- φ_B is the barrier of the carriers the contact collects; the minority carriers see E_g − φ_B. On a contact of the
  wafer's majority polarity, a low φ_B therefore means a strong recombination path, and Voc becomes contact-limited.
- `ms = (φ_B, A*, 0)` is `mis = (φ_B, 1, A*, 0)`. One of the two per face.
- ψ_bi is the band bending at equilibrium: qψ_bi = φ_B − (E_c − E_F) at an electron contact, φ_B − (E_F − E_v) at a
  hole contact, with N the doping next to the contact.
- `solve_voc()` returns the Voc of the terminals (`voc_contacts`); with a minority path the kept contacts carry
  current, and picaflor takes their metal potential ({doc}`../modelling/contacts`).

## Surface layouts

```python
from picaflor.layout import Props, Rect, Circle, SurfaceLayout, check_device, serious

dev = dataclasses.replace(dev, front_layout=front, rear_layout=rear)
for w in check_device(dev):
    print(w)                                   # [SERIOUS] / [ADVISORY] ...
assert not serious(check_device(dev))
```

- Coordinates are in mm, with (0, 0) at the corner of the unit cell where the mirror planes meet.
- Later features override earlier ones.
- `Props` fields are in the units of PC3D's surface tables ({doc}`../modelling/layouts`).
- A layout replaces the surface's table everywhere: optics, solver, Auto resolution and the 2D/3D decision. It is
  **not** saved by `save_pc3d_file`; keep the script.
- A SERIOUS warning (a contact narrower than the node spacing) means: raise the resolution
  (`dataclasses.replace(dev, resolution=40)`).

## User-defined generation

```python
from picaflor.generation import UserGeneration, beer_lambert_profile

dev = dataclasses.replace(dev, user_generation=UserGeneration(z_um=z_um, g=g))   # G(z), cm⁻³ s⁻¹
```

The profile replaces the optics' generation in electrical solves. A profile has no wavelength, so a quantum efficiency of a
device that has one ends with a sentence ({doc}`eqe`; before version 3.0.0 it ignored the profile and used the device's own
optics). With
`conserve=True` (default) the node field keeps the profile's total generation ({doc}`../modelling/generation`).

## Luminescence

```python
from picaflor import luminescence as lum

lams = np.arange(900.0, 1251.0, 5.0)
pl = sim.solve_voc()                                         # PL at open circuit under the device's light
el = sim.solve(0.62, False, np.zeros_like(sim.gen), 0.0)     # EL: a dark solve at 0.62 V
sp = lum.spectrum(sim, el, lams)                             # sp.flux (area average), sp.image (per node)
img, total, _ = lum.image(sim, pl, lams, response=lambda lam: 1.0)
f_pr = lum.photon_recycling_factor(sim, pl, lams)            # needs a radiative model
```

See {doc}`../modelling/luminescence` for when reciprocity is exact.

## Full cell

```python
from picaflor.network import UnitCellTable, FullCell

sim0 = Simulation(dataclasses.replace(dev, series_r=0.0))     # the grid supplies the resistance
table = UnitCellTable.from_simulation(sim0, np.arange(0.0, 0.76, 0.025), suns=(0.0, 0.5, 1.0, 1.2))
cell = FullCell(lx=4.0, ly=4.03, n_fingers=31, nx=40, busbars_x=[1.0, 3.0], r_finger=0.8, r_busbar=0.02,
                table=table, j0_edge=5e-9)
print(cell.light_iv())                                       # Isc, Jsc, Voc, Vmp, Pmax, FF, Eff
```

- Busbar positions must lie on column boundaries (multiples of lx/nx).
- `illumination` and `shading` are (n_fingers, nx) maps.
- Check convergence by doubling `nx` ({doc}`../modelling/network`).
- The geometry-driven integrator with an edge table and a loss breakdown (`picaflor.fullcell`, `picaflor.edge`) is described
  in {doc}`edge_and_full_cell`.
- A rear grid: `FullCell(..., rear_grid=RearGrid(r_finger=0.4, busbars_x=[1.0, 3.0], r_busbar=0.02))`, with
  `from picaflor.network import RearGrid`; `r_finger` is per patch row (a rear with k fingers per front pitch: the
  single finger's Ω/cm divided by k).

## Small-signal transients

```python
from picaflor.solver1d import Device1D
from picaflor import transient
# dev: a Device1D (laterally uniform cell); G: the generation on its Mz + 1 nodes (or a number)
pcd = transient.pcd(dev, G, dt=2e-6, n_steps=400)        # a wafer: δΔn(t), δσ(t), pcd.tau_eff()
tpv = transient.tpv(dev, G, dt=2e-6, n_steps=400)        # open circuit: tpv.v (V)
tpc = transient.tpc(dev, G, dt=2e-8, n_steps=400)        # short circuit: tpc.j_p (A/cm²)
```

- The generation steps from G + δG to G at t = 0 (δG = 10⁻³ G unless given); the response is linear in δG.
- `transient.SmallSignal1D(dev, G, ...).rates()` lists the decay rates; choose Δt about 1 % of the slowest one's time
  constant. Model and limits: {ref}`transient-model`.

## Speed

- The default numerics ({doc}`numerics`) use the vectorised 2D and 3D solvers (PC3D's per-node arithmetic in the same
  order, bit-identical, typically 4× faster in 2D), the sparse surface step, and a Newton stage that solves the
  equations to round-off after PC3D's iteration. Every extension is included in the Newton stage.
- `Simulation(dev, max_iterations=N)` raises PC3D's 30-iteration cap; with the default numerics it is rarely needed,
  because Newton completes PC3D's iteration.

## Saving and sharing devices

`save_pc3d_file(dev, path, template)` writes `picaflor.Physics.*` and `picaflor.Generation.*` lines for the options that
differ from PC3D; `load_pc3d_file` reads them back. PC3D v1.7 opens the same file and ignores those lines, so it runs
the device with its own physics. Layouts are not saved.

# Comparing with Quokka3

[Quokka3](https://quokka3.com) (A. Fell) is the most widely used conductive-boundary ("skin") simulator for silicon
cells. picaflor 1.0 includes a bridge to it ({mod}`picaflor.quokka3`): it writes a picaflor device as a Quokka3 settings file,
reads Quokka3's results back, and supplies the physics settings under which the two codes solve the same problem. It
is how picaflor's extensions were benchmarked ({doc}`../validation`), and you can use it to check your own devices in a
second simulator.

## Syntax

Quokka3 settings files are Octave/MATLAB-style `key = value;` lines. The bridge writes three syntaxes:

| `syntax` | Quokka3 syntax | for | runs in the free core (3.1.2) |
|---|---|---|---|
| `"generic"` | generic (Domain.*, SkinFeature(i), ContactFeature(i), MetalFeature(i)) | any 2D or 3D PC3D device, every surface region a skin feature | no |
| `"unit-cell"` | 'front and rear contact unit cell' | 2D cells with line contacts at the mirror edges (PERC, TOPCon, PERT) | yes |
| `"ibc"` | simplified 'IBC', DomainType 'standard' | a 2D IBC symmetry element: one contact of each polarity at the cell edges, one gap | yes |

The free Quokka3 core accepts only the simplified syntaxes, and it ignores every `Material.*` setting: it always runs
its own default silicon models. A full Quokka3 licence runs the generic syntax and honours the material settings
written from the device.

## Writing a file

```python
from picaflor.generation import beer_lambert_profile
from picaflor.quokka3 import write_quokka3

dev = dataclasses.replace(dev, user_generation=beer_lambert_profile(dev))     # the same G(z) for both codes
s = write_quokka3(dev, "PERC_2D_q3.m", syntax="unit-cell", mesh="fine")
print(s.not_shared)       # PC3D inputs the file cannot carry
print(s.unverified)       # keys written from Quokka3's online reference, not yet seen in a file that ran
```

Tables (the generation profile, J0(V) tables, n_i(T)) are written as CSV files next to the settings file, with the
same stem; keep them together. `mesh` is Quokka3's `Bulk.Mesh.Quality` ("coarse" … "very-fine").

Content of the conversion:
- geometry and temperature;
- bulk doping and mid-gap SRH with τn and τp;
- skins: sheet resistance, conduction type and J0, including J0(V) tables from {doc}`../modelling/skins`;
- ohmic contacts with ρc on equipotential metal;
- the lumped series resistance;
- a defined generation profile.

Skin J0 values are referred to a constant n_i,eff (`Solver.Electrical.SkinJ0nieff`, 'user-const'), by default the
device's n_i.

## Matching the physics

For a like-for-like comparison, both codes must solve the same model:

1. **Generation.** Give both the same G(z). `beer_lambert_profile(dev)` builds a synthetic profile from the device's
   spectrum; any measured or ray-traced profile works as a {class}`~picaflor.generation.UserGeneration`.
2. **Silicon models.** For the free core, run picaflor with
   `Physics.quokka3_free(skin_nieff=...)`, which reproduces the free core's defaults ({doc}`../modelling/silicon_models`):
   ```python
   ph = Physics.quokka3_free(skin_nieff=dev.ni)
   ref = Simulation(dataclasses.replace(dev, physics=ph)).light_iv()
   ```
3. **Resolution.** Check both codes' mesh convergence: picaflor at 20, 40 and 80 harmonics, Quokka3 at its standard,
   fine and very-fine meshes.

## Reading results

```python
from picaflor.quokka3 import read_results, read_log

q = read_results("PERC_2D_q3_results.xlsx")    # .xlsx, .csv or .h5
print(q.voc, q.jsc, q.ff, q.eff)                 # V, A/cm², fraction, %
log = read_log("PERC_2D_q3_results.log")         # 4-digit values, or log.error if Quokka3 stopped
```

- The .xlsx reader needs no extra package.
- The .h5 reader uses `h5py` if it is installed (`pip install picaflor[quokka3]`), and otherwise a vendored pure-Python
  HDF5 reader. It also returns Quokka3's spatial maps in `q.fields`.
- `used_settings(path)` lists the settings Quokka3 actually used, from the .h5 file.

## Comparing

The Rule 4 levels used in picaflor's own benchmark are flag levels, not pass/fail limits: a difference above them is
investigated, not hidden. They are:
- Voc within 1 mV;
- Jsc within 0.2 % relative, with equal generation;
- FF within 0.3 % absolute;
- efficiency within 0.1 % absolute;
- Δn along named cuts within 3 % relative, where Δn exceeds 1 % of its maximum.

For mesh convergence, the same rule asks that going from 40 to 80 harmonics (or between the two finest Quokka3 meshes)
moves Voc by at most 0.25 mV and FF by at most 0.075 % absolute.

For parameter sweeps, compare the **changes** from the reference point, which cancels a constant offset between the
codes.

## Benchmark results

With matched physics and generation, Quokka3 3.1.2 (free core) and picaflor 1.0 agree on:

| case | Voc | Jsc | FF | η |
|---|---|---|---|---|
| PERC 2D unit cell, TOPCon 2D with a full-area rear passivating contact, and a 2D cut of PERC 3D (Q1–Q3; largest difference of the three) | within 0.2 mV | 0.012 % | 0.017 % abs | 0.008 % abs |
| PERC with a J0(V) rear table | +0.020 mV | −0.053 % | −0.003 % abs | −0.011 % abs |
| IBC symmetry element, 'IBC' syntax | −0.063 mV | +0.001 % | +0.022 % abs | +0.004 % abs |

Three parameter sweeps (bulk lifetime, front sheet resistance, rear J0) and a sweep of the J0(V) table's strength track
Quokka3's changes to about 1 % of each change. No Rule 4 flag was raised.

## Limits of the bridge

- The free core runs only the two simplified syntaxes, so 3D devices, layouts other than the IBC symmetry element,
  MIS contacts, luminescence and full cells cannot be compared with it. picaflor's extensions were validated against
  independent solvers there ({doc}`../validation`).
- PC3D inputs without a Quokka3 counterpart are listed in `not_shared`. Examples: PC3D's Lambertian optics (the file
  uses a defined generation instead), J02 and Gsh, and bulk defects.

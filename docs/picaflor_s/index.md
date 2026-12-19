# picaflor-s: the surface add-on

**picaflor-s** (`picaflor_s`) is the add-on of picaflor for the physics of the surface region. It is a Python implementation of
**PC3S** (P. A. Basore, v1.0, December 2020), the simulator of the near-surface region of a textured silicon wafer
({ref}`Basore 2021 <ref-basore2021>`). It solves one period of the texture — a planar slab, half a V-groove, or a
quarter of an upright or inverted pyramid — above a thin planar base, and computes the surface inputs of picaflor (or any cell
simulator):

- the **dopant profile** on the texture, by simulating the diffusion process on the textured surface;
- the **coupled Poisson and drift-diffusion equations** in 1D, 2D or 3D, so space charge, surface charge and band
  bending are resolved;
- the **optics** of up to three coating layers on the facets (TE and TM thin-film optics, two bounces) and the
  photogeneration inside the texture;
- PC3S's three output macros: **Recombination** (J01, J02, Gsh), **Sheet Rho** (ρsh) and **Spectral** (reflection,
  coating absorption, collection and spectral transmission).

picaflor-s 2.0 is a faithful port: with the same inputs and `Numerics.legacy()` it gives PC3S's results in Excel, to
round-off, on every texture, contact mode, doping type, diffusion shape and defect type ({doc}`validation`). By
default (since 19 Oct 2026) it solves the same discrete equations by Newton's method, to round-off, which removes the
iteration error PC3S's relaxation leaves at its default goal ({doc}`user_guide/numerics`). Version 2.1 adds the first opt-in
interface physics: Fermi–Dirac statistics, incomplete ionisation and Schenk (1998) band-gap narrowing for heavily doped
regions ({doc}`modelling/statistics`; example notebooks 7 (section 9), 8 (section 5) and 9 (section 5)). Klaassen's unified mobility is a further
opt-in ({doc}`modelling/materials`). Later versions add further models (modern silicon models, measured profiles, interface
traps, passivating contacts, richer optics).

## picaflor-s and picaflor

`picaflor_s` is installed with picaflor (`python -m pip install -e .` installs both packages) and is used on its own: picaflor
never needs it and `picaflor` imports nothing from `picaflor_s` (tests enforce this). Its results — J01, J02, ρsh, T(λ),
J0(V) — are inputs of a picaflor device: {mod}`picaflor_s.coupling` packages them in the form picaflor's device takes
({doc}`user_guide/coupling`, and picaflor's {doc}`../user_guide/pc3s`).

picaflor-s is the only PC3S in the package. picaflor 1.0.0 carried its own single-module copy (the former PC3S module of picaflor), which was removed on 13 November 2026;
picaflor-s's golden outputs equal that copy bit for bit.

```python
from picaflor_s import PC3S, PC3SDevice

dev = PC3SDevice.example()          # PC3S's saved example: n+ emitter on pyramids, SiO2/SiN
s = PC3S(dev)
rec = s.macro_recombination()       # J01 = 47.37 fA/cm², J02, Gsh
rho = s.macro_sheet_rho()           # 87.07 Ω/sq
spec = s.macro_spectral()           # T(λ) at 19 wavelengths
```

The tutorials are notebooks 06–09 in {doc}`../tutorials/index` (TOPCon front, SHJ front, TOPCon rear, and PC3S's own
example).

```{toctree}
:maxdepth: 2

quickstart
user_guide/index
modelling/index
reference/index
api/index
validation
limits
```

## Credits

picaflor-s is a Python implementation of PC3S, written by Paul A. Basore and distributed by him free of charge at
http://www.pc3d.info. Please cite PC3S and {ref}`Basore 2021 <ref-basore2021>` in any resulting
publication ({doc}`../references`).

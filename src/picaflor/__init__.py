"""picaflor: fast solar-cell device simulation in Python. It began as a port of Paul A. Basore's PC3D (v1.7) and PC3S
(v1.0), which it reproduces to numerical round-off with ``Numerics.legacy()``; the modern silicon physics, the Newton
numerics, the edge cell and full-cell integrator, the perovskite module, the tandem coupling, the temperature models and
the reverse-bias solver were developed for picaflor. Releases up to 2.3.0 were published as PyC3D. PC3S, the surface
simulator, is the add-on package picaflor_s (picaflor-s), installed with picaflor and not needed by it.

v0.1: PC3D in 1D/2D/3D with its optics, I-V and EQE macros (picaflor.simulate), and surface parameters written into a
device (picaflor.coupling; computed by picaflor_s.coupling).
v0.2: the rest of PC3D v1.7 - Dark/Pseudo I-V, Suns-Voc, the two-diode circuit model
(picaflor.circuit), Fast EQE, FELA and bulk defects (picaflor.defects), the temperature and doping models and the
optical filter (picaflor.device); PC3D device files can be written.
v1.0: opt-in extensions, all off by default so that PC3D v1.7 is reproduced bit for bit:
  - picaflor.physics       Physics options (silicon models, skin and contact laws), saved in the device file
  - picaflor.simodels      radiative (Altermatt/Trupke), Auger (Niewelt), mobility (Klaassen), BGN (Schenk), n_i (Couderc)
  - picaflor.skins         injection-dependent J0 tables, J0(dn) or J0(V), and surface SRH
  - picaflor.contacts      MIS (tunnel/thermionic) contacts and vertical resistance under contacts
  - picaflor.layout        arbitrary rectangles and circles per surface, with a ranked layout check
  - picaflor.generation    user-defined generation G(z) or G(x, z)
  - picaflor.luminescence  PL/EL spectra and images by reciprocity, photon-recycling factor
  - picaflor.network       full-cell grid network over unit-cell J(V) tables
  - picaflor.quokka3       Quokka3 settings writer and results reader
  - picaflor.solver2d_fast, picaflor.solver3d_fast   vectorised solvers, bit-identical (Simulation(fast=True))
v2.0: numerics: the default picaflor.numerics.Numerics() uses the vectorised solvers and
the sparse surface step; Numerics.legacy() reproduces PC3D v1.7 bit for bit (with the physics extensions off).
v2.1: further extensions, all opt-in: bulk SRH levels and tau(dn) tables (picaflor.srh), Schottky and
transport-layer selective contacts (picaflor.contacts), vertical skin resistance (picaflor.skinrv), fixed surface charge
(picaflor.skins), resistive metal in the unit cell (picaflor.metal), a rear grid (picaflor.network), the analysis package
(picaflor.analysis), a two-terminal tandem (picaflor.tandem), Text-Z optics (picaflor.textz) and small-signal transients
(picaflor.transient).
See README.md for usage, CHANGELOG.md for the release history and the manual (docs/) for the physics.
"""
__version__ = "3.0.1"

from . import data, materials, state, units  # noqa: F401

"""picaflor-s: the surface add-on of picaflor (formerly PyC3S, the add-on of PyC3D). A Python implementation of Paul A.
Basore's PC3S v1.0 (Dec 2020), the
near-surface ("skin") solver for textured silicon wafers, to be extended (opt-in) into a detailed skin solver. It is
installed with picaflor and used on its own: it imports nothing from picaflor, and picaflor imports nothing from it.
picaflor_s.coupling packages the results in the form picaflor's device takes (surface parameters, J0(V) tables).

Version 0.1 (faithful PC3S, no new physics):
  - picaflor_s.device     PC3SDevice (inputs of the Device, Dashboard and Optics sheets), SolveResult
  - picaflor_s.solver     PC3S: grid, texture, relaxation solver in five contact modes
  - picaflor_s.doping     diffusion into the texture, band-gap narrowing, defects
  - picaflor_s.optics     coating optics (TE/TM), photogeneration by two-bounce ray tracing
  - picaflor_s.macros     Recombination (J01, J02, Gsh), Sheet Rho, Spectral; two-diode fit
  - picaflor_s.materials  PC1D mobility, ni(T), VBA numeric helpers
  - picaflor_s.defaults   PC3S's default spectrum, named coating parameter sets
  - picaflor_s.devicefile PC3S device files, read and written
  - picaflor_s.fields     node fields for plots (current density, Gamma correction, electric field)
  - picaflor_s.xlsm       reader of PC3S workbooks (importer)
  - picaflor_s.pc3s       every name of picaflor 1.0.0's single-module PC3S port, in one namespace
  - picaflor_s.coupling   surface parameters and J0(V) tables in the form picaflor's device takes
Version 2.0 (numbered with picaflor 2.0): the default picaflor_s.numerics.Numerics() solves PC3S's equations
by Newton's method (falling back to the relaxation if Newton fails) and reuses identical solves; Numerics.legacy()
is PC3S's relaxation and reproduces PC3S in Excel bit for bit.
Version 2.1 (numbered with picaflor 2.1): Fermi-Dirac statistics and incomplete ionisation
(picaflor_s.statistics), opt-in; with them off PC3S is reproduced as before.
Version 2.3 (numbered with picaflor 2.3): Schenk's band-gap narrowing for Fermi-Dirac statistics (picaflor_s.schenk, ``PC3SDevice.bgn = "Schenk"``),
opt-in; the default is PC3S's own narrowing.
Version 2.3: Klaassen's unified mobility (picaflor_s.klaassen, ``PC3SDevice.mobility = "Klaassen"``), opt-in; the default
is PC3S's PC1D mobility.
"""
__version__ = "3.0.1"

from .device import PC3SDevice, SolveResult  # noqa: F401
from .solver import PC3S  # noqa: F401
from .macros import two_diode_fit  # noqa: F401

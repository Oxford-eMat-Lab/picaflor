"""Compatibility module: every name of picaflor 1.0.0's single-module PC3S port, from the picaflor-s modules.

PC3S v1.0 (Basore, Dec 2020) ported to Python: 3D drift-diffusion inside a textured surface region. The code was
split into modules without changing any statement; see :mod:`picaflor_s.solver`."""
from .constants import *  # noqa: F401,F403
from .constants import (BIPOLAR, COMBINED, ELECTRONS, EPS0, FLATBAND, FLOATING, GROOVES, HC, HOLES, INVERTED,  # noqa: F401
                        LATERAL, MODES, N_LOOPS, N_MAX_RES, N_PSI_LOOPS, NTYPE, OPEN, PI, PLANAR, PSI, PTYPE, PYRAMIDS,
                        Q, T_OFFSET, TEXTURES, VT300)
from .data import interpolate_columns  # noqa: F401
from .device import PC3SDevice, SolveResult  # noqa: F401
from .macros import two_diode_fit  # noqa: F401
from .materials import (excel_round, exp_power, si_electron_diffusivity, si_hole_diffusivity,  # noqa: F401
                        si_intrinsic, vba_round)
from .solver import PC3S  # noqa: F401

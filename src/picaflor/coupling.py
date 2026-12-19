"""Surface parameters written into a PC3D device: J01, J02, Gsh, sheet resistance and spectral transmission
of one surface region, e.g. computed by the picaflor-s add-on.

These are the inputs PC3D asks for on its Device and Recombination sheets for one surface region: J01 (fA/cm2), J02
(nA/cm2), Gsh (mS/cm2), sheet resistance (ohm/sq, signed in PC3D by layer type) and the spectral transmission (% at
the PC3D spectral-table wavelengths), all per unit projected (x-y) area. picaflor does not need picaflor-s: build
:class:`SurfaceParameters` from any source, or take them from picaflor-s: ``picaflor_s.coupling.surface_parameters(dev)``
(and a J0(V) table with ``picaflor_s.coupling.j0_table(dev)``).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .device import PC3DDevice, SurfaceSpec


@dataclass(frozen=True)
class SurfaceParameters:
    """The PC3D surface parameters of one surface region (per unit projected area). picaflor-s's
    ``picaflor_s.coupling.surface_parameters`` returns an object with the same fields, which :func:`apply_surface` and
    :func:`apply_spectral` take as it is."""
    jo1: float                    #: J01, fA/cm²
    jo2: float                    #: J02, nA/cm²
    gsh: float                    #: Gsh, mS/cm²
    sheet_rho: float              #: sheet resistance, Ω/sq, signed for PC3D (n-type layer < 0, p-type layer > 0)
    lambdas: tuple                #: wavelengths of the spectral transmission, nm
    transmission: tuple           #: spectral transmission into the wafer (reflection, coating absorption and collection losses included), %
    label: str = ""               #: free text


def apply_surface(dev: PC3DDevice, side: str, params: SurfaceParameters, columns, rows=None) -> PC3DDevice:
    """Write params into the J01/J02/Gsh/sheet-rho tables of `side` ('front' or 'rear') for the given 1-based
    columns and rows. Default rows: row 1 in a 2D layout (the only row PC3D reads there), all five in 3D."""
    spec: SurfaceSpec = getattr(dev, side)
    if rows is None:
        rows = [1, 2, 3, 4, 5] if dev.enable3d else [1]
    rr = [r - 1 for r in rows]
    cc = [c - 1 for c in columns]
    tables = {}
    for name, value in (("jo1", params.jo1), ("jo2", params.jo2), ("gsh", params.gsh), ("sheet_rho", params.sheet_rho)):
        t = np.array(getattr(spec, name), dtype=float)
        for r in rr:
            for c in cc:
                t[r, c] = value
        tables[name] = t
    return replace(dev, **{side: replace(spec, **tables)})


def apply_spectral(dev: PC3DDevice, side: str, params: SurfaceParameters) -> PC3DDevice:
    """Replace the front or rear column of PC3D's spectral transmission table (wavelength grids must match)."""
    tab = np.array(dev.spectral, dtype=float)
    lam = [float(v) for v in tab[:, 0] if v > 0]
    if len(lam) != len(params.lambdas) or any(a != b for a, b in zip(lam, params.lambdas)):
        raise ValueError(f"PC3S wavelengths {params.lambdas} differ from the PC3D spectral table {lam}")
    col = 1 if side == "front" else 2
    tab[:len(lam), col] = params.transmission
    return replace(dev, spectral=tab)


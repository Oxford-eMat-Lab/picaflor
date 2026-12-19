"""picaflor-s -> picaflor coupling: surface parameters computed by picaflor-s, in the form picaflor's device takes them.

PC3S outputs (Macros.MacroRecombination / MacroSheetRho / MacroSpectral) are exactly the inputs PC3D asks for on its
Device and Recombination sheets for one surface region: J01 (fA/cm²), J02 (nA/cm²), Gsh (mS/cm²), sheet resistance
(Ω/sq, signed in PC3D by layer type) and the spectral transmission (% at the PC3D spectral-table wavelengths). All PC3S
quantities are per unit projected (x-y) area, as PC3D's surface parameters are.

Like the rest of picaflor-s, this module imports nothing from picaflor. :class:`SurfaceParameters` has the fields of
``picaflor.coupling.SurfaceParameters``, which is all that ``picaflor.coupling.apply_surface`` and ``apply_spectral`` read,
so the result goes straight into a picaflor device; ``Physics.skin_j0_front/rear`` takes the rows of :func:`j0_table`.

Both functions moved here from picaflor 1.0.0's ``picaflor.coupling`` (where they are deprecated) without changing any
statement except the imports and the class they fill; the local test suite checks that they
return the recorded 1.0.0 values bit for bit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .constants import MODES, NTYPE, Q
from .device import PC3SDevice
from .solver import PC3S

__all__ = ["SurfaceParameters", "surface_parameters", "j0_table"]


@dataclass(frozen=True)
class SurfaceParameters:
    """The PC3D surface parameters of one surface region (per unit projected area): the fields of
    ``picaflor.coupling.SurfaceParameters``, so picaflor's ``apply_surface`` and ``apply_spectral`` take it as it is."""
    jo1: float                    #: J01, fA/cm²
    jo2: float                    #: J02, nA/cm²
    gsh: float                    #: Gsh, mS/cm²
    sheet_rho: float              #: sheet resistance, Ω/sq, signed for PC3D (n-type layer < 0, p-type layer > 0)
    lambdas: tuple                #: wavelengths of the spectral transmission, nm
    transmission: tuple           #: spectral transmission into the wafer (reflection, coating absorption and collection losses included), %
    label: str = ""               #: free text


def surface_parameters(dev: PC3SDevice, label: str = "", numerics=None) -> SurfaceParameters:
    """Run the three PC3S macros in the order of the dashboard buttons (Recombination, Sheet Rho, Spectral) and
    return picaflor's surface parameters of that region: J01, J02, Gsh, sheet resistance signed for PC3D (n-type layer
    negative) and the spectral transmission. ``numerics``: :class:`picaflor_s.numerics.Numerics` (default ``Numerics()``; ``Numerics.legacy()`` for PC3S's own)."""
    s = PC3S(dev, numerics)
    rec = s.macro_recombination()
    rho = s.macro_sheet_rho()
    spec = s.macro_spectral()
    sign = -1.0 if s.surface_type == NTYPE else 1.0
    return SurfaceParameters(jo1=float(rec["J01"]), jo2=float(rec["J02"]), gsh=float(rec["Gsh"]),
                             sheet_rho=float(sign * rho["sheet_rho"]),
                             lambdas=tuple(float(r["lam"]) for r in spec["rows"]),
                             transmission=tuple(float(r["transmission"]) for r in spec["rows"]), label=label)


def j0_table(dev: PC3SDevice, voltages=(0.3, 0.7, 0.5), j0_ref=None, numerics=None):
    """Injection-dependent J0 from PC3S: the Recombination macro's dark solve (its contact mode) at each voltage.

    Returns dict(v, j_rec (A/cm²), j0 (A/cm²) = j_rec / (exp(V/Vt) − 1), j0_ref, vt, rows) where rows are
    ((V, J0(V)/j0_ref), ...) sorted by V, for ``Physics.skin_j0_front/rear`` with ``skin_j0_x = "v"`` (the J01 of the
    selected nodes should then be j0_ref). j0_ref defaults to J0 at the highest voltage.
    ``numerics``: :class:`picaflor_s.numerics.Numerics` (default ``Numerics()``; ``Numerics.legacy()`` for PC3S's own)."""
    s = PC3S(dev, numerics)
    d = s.dev
    mode = d.contact_mode if d.contact_mode in ("Floating", "FlatBand") else "Bipolar"
    s.dev = replace(d, illumination="Dark", contact_mode=mode)
    s.reset()
    vs, jr = [], []
    for v in voltages:
        r = s.solve_nodes(MODES[mode], v)
        vs.append(float(v))
        jr.append(Q * r.total_recombination)
    j0 = [j / math.expm1(v / s.vt) for v, j in zip(vs, jr)]
    if j0_ref is None:
        j0_ref = j0[int(max(range(len(vs)), key=lambda k: vs[k]))]
    rows = tuple(sorted((v, j / j0_ref) for v, j in zip(vs, j0)))
    return dict(v=vs, j_rec=jr, j0=j0, j0_ref=j0_ref, vt=s.vt, rows=rows)

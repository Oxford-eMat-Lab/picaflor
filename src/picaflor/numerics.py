"""Numerical options of the picaflor solvers.

``Numerics()`` uses the default options: the vectorised solvers, the sparse surface step and, after PC3D's outer
iteration, Newton's method on PC3D's equations (``outer="newton"``). :meth:`Numerics.legacy` is PC3D v1.7's own
numerics: with it picaflor reproduces PC3D and the golden files bit for bit. The options:

========================  =========================================================================
option                    effect
========================  =========================================================================
``vectorised``            True: the vectorised solvers (same as ``Simulation(fast=True)``), bit-identical
``surface_solver``        "dense": PC3D's final surface Newton step (dense matrix, banded LU without
                          pivoting); "banded": the same elimination on band storage, bit-identical,
                          n·(4·ny + 7) numbers instead of n²; "sparse": the same matrix sparse, SciPy's
                          SuperLU with pivoting. It satisfies every surface system at least as well as
                          PC3D's unpivoted LU, which is itself inaccurate on some ill-conditioned matrices
``workers``               > 1: the independent solves of the I–V, Suns-Voc and Accurate EQE macros,
                          ``Simulation.solve_many`` and the network's unit-cell table run in that many
                          processes; results assembled in the serial order, bit-identical
``element_jacobian``      "fd": PC3D's finite-difference element Jacobian in every outer iteration
``outer``                 "newton" (default): after PC3D's iteration, PC3D's discrete equations solved
                          by Newton–Krylov to a residual ≤ 1e-8 (:mod:`picaflor.outer_newton`); if Newton
                          fails, PC3D's result is kept with an :class:`OuterNewtonWarning`. "pc3d": PC3D's
                          outer iteration only
``continuation``          True (default): a solve whose Newton stage fails is solved again from a
                          state that converges (:mod:`picaflor.continuation`): in a contact-mode voltage
                          sweep from the nearest converged point of the sweep, otherwise by raising the
                          generation from a fraction of it or the voltage from a lower one, and at
                          open circuit from other starts first; only with ``outer="newton"``
``table_reference``       True (default): with a bulk lifetime table (``Physics.bulk_tau_table``) the
                          reference diffusion length of the bulk solution and the starting estimate of
                          the open-circuit voltage use the table (:func:`picaflor.srh.table_reference_lifetime`);
                          False: the device lifetime, as PC3D. The converged equations are the same
``table_resolution``      True (default): with a bulk lifetime table, the "Auto" resolution also takes the
                          table's shortest diffusion length (up to 40 harmonics, PC3D's largest Auto value),
                          and a :class:`picaflor.robust.ResolutionWarning` names a higher resolution when the
                          depth step at the resolution used is longer than half that length
                          (:meth:`picaflor.device.PC3DDevice.table_diffusion_length`); False: PC3D's rule
``defect_unknowns``       True (default): the Newton stage keeps the state of every bulk-defect node as an
                          unknown, ln(p n / ni²) at the node, with its own equation (the defect's rate law
                          against Γ of the bulk series), as PC3D's iteration keeps it as a damped state
                          (near a strong defect Γ is a small remainder of the series, and the Newton stage
                          converges only this way); False: the states at their fixed point.
                          The converged equations are the same; acts with ``outer="newton"`` only
``reverse_bias``          True (default): in a contact-mode solve below 0 V the Newton stage's surface unknown
                          is w = ln(n_min/n_min,0) in place of ln Γ (:mod:`picaflor.reverse`), so that junctions
                          go into reverse bias (shunts and saturation currents then carry their reverse
                          current); False: ln Γ, with which a solve below 0 V ends at the short-circuit
                          state with a warning. Solves at 0 V and above and open-circuit solves do not use
                          it; acts with ``outer="newton"`` only
========================  =========================================================================

Defaults: ``vectorised=True``, ``surface_solver="sparse"``, ``workers=1``, ``outer="newton"``, ``continuation=True``,
``table_reference=True``, ``table_resolution=True``, ``defect_unknowns=True``, ``reverse_bias=True``.
``Numerics.legacy()``:
``vectorised=False``, ``surface_solver="dense"``, ``outer="pc3d"``, ``continuation=False``, ``table_reference=False``,
``table_resolution=False``, ``defect_unknowns=False`` (``reverse_bias`` has no effect there: no Newton stage).
Parallel workers stay opt-in
(``Numerics(workers=4)``). On Windows (and whenever processes are started with "spawn"), a script that uses
``workers > 1`` must guard its entry point with ``if __name__ == "__main__":``.
"""
from __future__ import annotations

from dataclasses import dataclass, fields


class OuterNewtonWarning(RuntimeWarning):
    """``Numerics(outer="newton")``: the Newton solve did not converge; PC3D's own result was kept.

    ``limit``: the identifier of the limitation on the manual's Limits page that explains the cause
    (:data:`picaflor.robust.LIMITS`), or None; the message then ends with :func:`picaflor.robust.limit_reference`."""

    limit = None

    def __init__(self, *args, limit=None):
        super().__init__(*args)
        if limit is not None:
            self.limit = limit

#: options and the values each accepts; an option with a single value keeps only its default
CHOICES = {
    "surface_solver": ("dense", "banded", "sparse"),
    "element_jacobian": ("fd",),
    "outer": ("pc3d", "newton"),
}


@dataclass(frozen=True)
class Numerics:
    """Numerical options for :class:`picaflor.simulate.Simulation` (``Simulation(dev, numerics=Numerics(...))``)."""
    vectorised: bool = True           #: vectorised solvers (bit-identical to the PC3D path)
    surface_solver: str = "sparse"    #: "sparse" (default) | "dense" (PC3D) | "banded"
    workers: int = 1                  #: processes for independent solves; 1 = serial
    element_jacobian: str = "fd"      #: "fd" (PC3D)
    outer: str = "newton"             #: "newton" (default): PC3D's iteration, then Newton | "pc3d": PC3D's only
    mp_context: str = ""              #: multiprocessing start method for workers > 1 ("" = the platform default)
    continuation: bool = True         #: a solve whose Newton stage fails is continued from a state that converges
                                      #: (acts with outer="newton" only; picaflor.continuation)
    table_reference: bool = True      #: a bulk lifetime table sets the reference diffusion length and the Voc start
    table_resolution: bool = True     #: a bulk lifetime table's diffusion length enters the Auto resolution
    defect_unknowns: bool = True      #: the Newton stage keeps the bulk-defect states as unknowns
    reverse_bias: bool = True         #: contact-mode solves below 0 V use the surface unknown that reaches reverse bias

    def check(self):
        """Raise ValueError for an unknown value; returns self."""
        for name, allowed in CHOICES.items():
            v = getattr(self, name)
            if v not in allowed:
                raise ValueError(f"Numerics.{name} = {v!r}: allowed {allowed}")
        if not isinstance(self.workers, int) or self.workers < 1:
            raise ValueError(f"Numerics.workers must be an integer >= 1, not {self.workers!r}")
        return self

    @property
    def is_default(self) -> bool:
        """True when every option has its default."""
        return self == Numerics()

    @classmethod
    def legacy(cls, workers=1):
        """PC3D v1.7's own numerics (the defaults before v2.0): PC3D's solvers and its dense surface step with the
        unpivoted banded LU. With it picaflor reproduces PC3D and the golden files bit for bit. ``workers`` is
        bit-identical and may be combined with it."""
        return cls(vectorised=False, surface_solver="dense", workers=workers, outer="pc3d", continuation=False,
                   table_reference=False, table_resolution=False, defect_unknowns=False).check()

    @classmethod
    def accelerated(cls, workers=1):
        """The defaults (kept as an alias): the vectorised solvers, the sparse surface step and the
        Newton solve of PC3D's equations, with ``workers`` processes for independent solves (default 1). Results
        differ from :meth:`legacy` by PC3D's own iteration error at the device's convergence goal (Newton solves the
        equations PC3D stops short of); ``Numerics(surface_solver="banded", outer="pc3d", continuation=False,
        table_reference=False, table_resolution=False, defect_unknowns=False)`` is bit-identical to :meth:`legacy`."""
        return cls(workers=workers).check()

    def as_dict(self):
        """The options as a plain dict (for records and ``tools/benchmark.py``)."""
        return {f.name: getattr(self, f.name) for f in fields(self)}

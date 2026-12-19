"""Numerical options of the picaflor-s solver.

``Numerics()`` uses the default options: the reuse of identical solves and PC3S's discrete equations solved by Newton's
method. :meth:`Numerics.legacy` is PC3S v1.0's relaxation exactly: with it picaflor-s reproduces PC3S in Excel and its
golden files bit for bit. The options:

=====================  ===========================================================================
option                 effect
=====================  ===========================================================================
``reuse_solves``       True: a solve whose inputs equal an earlier solve's (same grid, device, mode,
                       voltage and generation) returns that solve's state instead of solving again
                       (the Spectral macro's dark solve after the Recombination macro), bit-identical
``stop``               "recombination": PC3S's test on the change of the total recombination;
                       "residual": that test and, in addition, the estimated remaining error of the
                       quasi-Fermi potentials r/(1 − ρ) below ``convergence`` (r: the largest one-sweep
                       φ update over Vt, ρ: its contraction per outer iteration). More accurate at default
                       goals, at the cost of more relaxation sweeps
``doping``             "explicit": PC3S's explicit diffusion steps
``continuity_solver``  "jacobi": PC3S's pointwise relaxation of the quasi-Fermi potentials
``solver``             "relaxation": PC3S's Gauss–Jacobi outer iteration; "newton": PC3S's discrete
                       equations solved by Newton's method (:mod:`picaflor_s.newton`), to round-off in a few
                       steps, in every contact mode (also where the relaxation does not converge);
                       FlatBand results are PC3S's own. Faster in 1D/2D, slower on large 3D grids
=====================  ===========================================================================

Defaults: ``reuse_solves=True``, ``solver="newton"``. ``Numerics.legacy()``: ``reuse_solves=False``,
``solver="relaxation"``. If a Newton solve does not converge (or fails), picaflor-s solves it again by PC3S's relaxation
and issues a :class:`NewtonFallbackWarning`. Pass an options object as ``PC3S(dev, numerics=Numerics(...))``. picaflor-s
imports nothing from picaflor; this module mirrors ``picaflor.numerics`` in form only.
"""
from __future__ import annotations

from dataclasses import dataclass, fields

#: options and the values each accepts; an option with a single value keeps only its default
CHOICES = {
    "stop": ("recombination", "residual"),
    "doping": ("explicit",),
    "continuity_solver": ("jacobi",),
    "solver": ("relaxation", "newton"),
}


class NewtonFallbackWarning(RuntimeWarning):
    """A Newton solve (``solver="newton"``) did not converge or failed; the solve was repeated by PC3S's relaxation.
    Limitation LS14 of the picaflor-s Limits page (``limit``)."""

    limit = "LS14"


@dataclass(frozen=True)
class Numerics:
    """Numerical options for :class:`picaflor_s.PC3S`."""
    reuse_solves: bool = True             #: reuse identical solves
    stop: str = "recombination"           #: stop rule: "recombination" (PC3S) | "residual"
    doping: str = "explicit"              #: diffusion of the doping profile: "explicit" (PC3S)
    continuity_solver: str = "jacobi"     #: "jacobi" (PC3S)
    solver: str = "newton"                #: "newton" (default) | "relaxation" (PC3S)

    def check(self):
        """Raise ValueError for an unknown value; returns self."""
        for name, allowed in CHOICES.items():
            v = getattr(self, name)
            if v not in allowed:
                raise ValueError(f"Numerics.{name} = {v!r}: allowed {allowed}")
        return self

    @property
    def is_default(self) -> bool:
        """True when every option has its default."""
        return self == Numerics()

    @classmethod
    def legacy(cls):
        """PC3S v1.0's own numerics (the numerics before the Newton solver became the default): its relaxation, every solve done afresh. With it
        picaflor-s reproduces PC3S in Excel and its golden files bit for bit; ``Numerics(solver="relaxation")`` (with the
        bit-identical reuse of solves) gives the same results."""
        return cls(reuse_solves=False, solver="relaxation").check()

    @classmethod
    def accelerated(cls):
        """The defaults (kept as an alias): the reuse of identical solves (bit-identical) and the Newton solve
        (PC3S's equations to round-off; results differ from :meth:`legacy` by the relaxation's own iteration
        error). The residual stop only concerns the relaxation and so has no effect here."""
        return cls().check()

    def as_dict(self):
        """The options as a plain dict (for records and ``tools/benchmark.py``)."""
        return {f.name: getattr(self, f.name) for f in fields(self)}

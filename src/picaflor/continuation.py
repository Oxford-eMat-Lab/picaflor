"""Restarts and continuation: every way a solve that failed is solved again from a state that converges.

Each solve starts from PC3D's uniform initial state. Where PC3D's own iteration does not converge (strongly limiting MIS
contacts at intermediate bias, a recombination far from the starting estimate), its last state can be too far from the
solution for the Newton stage (:mod:`picaflor.outer_newton`). Started from a converged state close by, the Newton stage
converges. This module holds the three ways to reach such a state, and the rules that decide which one runs:

- **other starts** (open circuit only): the open-circuit voltage is the unknown, so the solve is started again from the
  flat-band estimate (which includes a lifetime table, :meth:`picaflor.solver2d.Solver2D.voc_estimate`) and from lower
  voltages (:data:`RETRY_STEPS`);
- **generation ramp** (:func:`ramp_generation`, both modes): the cell is solved at a fraction of the generation, which
  converges, and the state is carried to the full generation in doubling steps, each one Newton's method from the state
  before;
- **voltage continuation** (contact mode): Newton from the converged state at another contact voltage, the voltage
  stepped to its own (:func:`continue_voltage`); in a sweep from the nearest converged points of the sweep
  (:class:`Sweep`), in a single solve from the nearest lower voltage that converges (:func:`recover_contact`).

Rules (:meth:`picaflor.simulate.Simulation.solve`): only with ``Numerics(continuation=True, outer="newton")`` (the
defaults); a solve that converged is never touched. An open-circuit solve that did not converge, or ended at a state that
is not open circuit, tries the other starts, then the ramp (:func:`retry_open_circuit`), and ends with
:class:`picaflor.robust.OpenCircuitError` if there was no finite result at all. A contact-mode solve whose Newton stage
failed tries the ramp (with light), then voltage continuation from lower voltages; a recovered result records how
(``continued_from_generation`` or ``continued_from``). Inside a :class:`Sweep` the points are first solved without these,
the sweep's own neighbours act first, and a point the sweep cannot recover then gets :func:`recover_contact`. A point
whose Newton stage took no step while PC3D's clip of Γ ≤ 0 acts gets no :func:`recover_contact` (:func:`recoverable`):
no start can help there. With
``Numerics(continuation=False)``, ``outer="pc3d"`` or ``Numerics.legacy()`` nothing is restarted.

Warnings: the :class:`~picaflor.numerics.OuterNewtonWarning` of a failed Newton stage is held back and issued once only for a
result that stays unrecovered (also with ``workers > 1``, whose processes do not pass warnings back), so serial and
parallel runs behave alike. The warning names the limitation of the manual's Limits page that explains the failure (its
attribute ``limit``, from the record of the failed solve, :func:`picaflor.outer_newton.failure_cause`).
"""
from __future__ import annotations

import math
import warnings

import numpy as np

from .numerics import OuterNewtonWarning
from .robust import with_reference
from .units import Q

STEPS = (1, 4)            #: continuation step counts tried from each neighbour of a sweep
NEIGHBOURS = 2            #: neighbours tried per failed point (the nearest, then the nearest on the other side)
PASSES = 2                #: passes over the failures (a recovered point can serve as a neighbour in the second)

#: lower starts (V below the first estimate) tried after an open-circuit solve that did not converge, and the voltage
#: at or below which a start is not tried
RETRY_STEPS = (0.05, 0.10, 0.20, 0.30, 0.40)
RETRY_FLOOR = 0.05
#: generation ramp: decades below the full generation tried as the starting point, the step in the generation
#: (doubling, halved down to RAMP_MIN_FACTOR when a Newton step fails)
RAMP_FRACTIONS = (1, 2, 3)
RAMP_FACTOR = 2.0
RAMP_MIN_FACTOR = 1.25
#: voltage continuation of a single contact-mode solve: the lower voltages tried (V − d for d in LOWER_STEPS, then V/2),
#: none below LOWER_FLOOR, and the step counts from each
LOWER_STEPS = (0.05, 0.10, 0.20, 0.30)
LOWER_FLOOR = 0.02
SINGLE_STEPS = (1, 4, 16)

#: an open-circuit state leaves a terminal current below this share of the generation current q·G_tot
OC_CURRENT_FRACTION = 0.02
#: failures of the linear algebra on a state that is not finite (a restart treats them as a failed start)
SOLVER_FAILURES = (np.linalg.LinAlgError, RuntimeError, FloatingPointError, ZeroDivisionError)


def _failed(r):
    nw = getattr(r, "newton", None)
    return nw is not None and not nw.get("converged", False) and "skipped" not in nw


def recoverable(r):
    """False for a failed result that no restart can help: its Newton stage took no step from PC3D's state
    while PC3D's clip of Γ ≤ 0 acts. There the carrier densities fall below what the bulk series resolves, the residual
    cannot sense the unknowns at those nodes, and every start that the recovery tries meets the same equations."""
    nw = getattr(r, "newton", None) or {}
    return not (nw.get("steps", 1) == 0 and nw.get("clipped", 0) > 0 and not nw.get("raised", False))


def _ok(r):
    nw = getattr(r, "newton", None)
    return nw is not None and nw.get("converged", False)


def _limit(r):
    """The limitation of a failed result (its record's ``limit``; L35 for a record without one)."""
    return (getattr(r, "newton", None) or {}).get("limit") or "L35"


def _message(v, r):
    text = (f"picaflor: the Newton solve at {v:.6g} V did not converge, also when continued from the neighbouring "
            "voltages of the sweep; PC3D's own result is kept" + (r.newton.get("hint") or ""))
    return OuterNewtonWarning(with_reference(text, _limit(r)), limit=_limit(r))


def _single_message(v, r):
    text = (f"picaflor: the Newton solve at {v:.6g} V did not converge, also when continued from a lower generation or a "
            "lower voltage; PC3D's own result is kept" + ((r.newton or {}).get("hint") or ""))
    return OuterNewtonWarning(with_reference(text, _limit(r)), limit=_limit(r))


def active(sim):
    """True if restarts and continuation act for this simulation's numerics."""
    num = sim.numerics
    return bool(getattr(num, "continuation", False)) and num.outer == "newton"


# ---------------------------------------------------------------------------------------------- open circuit
def finite_open_circuit(res):
    v = getattr(res, "voc_contacts", None)
    return v is not None and math.isfinite(v) and math.isfinite(res.j_terminal)


def open_circuit_usable(res, g_tot):
    """True if the solve converged, is finite and is an open-circuit state (terminal current small against q·G_tot)."""
    return bool(res.converged) and finite_open_circuit(res) and (g_tot <= 0 or abs(res.j_terminal) <= OC_CURRENT_FRACTION * Q * g_tot)


def open_circuit_accepted(res, g_tot):
    """The test a restarted solve has to pass: usable, and the Newton stage (where it ran) converged too."""
    return open_circuit_usable(res, g_tot) and (res.newton is None or res.newton.get("converged", True))


def retry_open_circuit(sim, voltage, first, gen, g_tot, error=None):
    """Open-circuit solve again after a failure: from the estimate that includes a lifetime table, then from lower
    starts, then by raising the generation. Returns the first usable result; the first result if it was finite and
    none is usable; raises :class:`picaflor.robust.OpenCircuitError` if there was none or it was not finite."""
    from . import iv as ivmod
    from .robust import OpenCircuitError
    ph, sv = sim.physics, sim.solver
    starts = []
    if g_tot > 0:
        base = sv.voc_estimate(g_tot)                    # with Numerics.table_reference it includes a lifetime table
        if ph.bulk_tau_table and sv.tau_table is None:
            d = sv.dev
            base = ivmod.voc_estimate_table(g_tot, sv.surface_j01(), sv.eq, d.height, d.tau_n, d.tau_p, d.ca,
                                            ph.bulk_tau_table, ph.bulk_tau_kind)
        if ph.bulk_tau_table:
            starts.append(base)
        starts += [base - dv for dv in RETRY_STEPS]
    res = _try_starts(sim, starts, voltage, gen, g_tot)
    if res is not None:
        return res
    res = ramp_generation(sim, voltage, True, gen, g_tot)
    if res is not None:
        return res
    if first is None or not finite_open_circuit(first):
        raise OpenCircuitError("from the usual start and from lower starts"
                               + (", with the lifetime table of the case" if ph.bulk_tau_table else "")) from error
    return first


def solve_open_circuit(sim, voltage, gen, g_tot):
    """An open-circuit solve with its restarts (:meth:`picaflor.simulate.Simulation.solve`): the solve; if it raised or is
    not usable, :func:`retry_open_circuit`. The :class:`~picaflor.numerics.OuterNewtonWarning` of every attempt is held
    back, as :func:`solve_contact` does in contact mode: one (the first attempt's) is issued only when the result returned
    has a Newton stage that did not converge; a result recovered by a restart gives none. Warnings of other
    categories are issued as they came. No solve changes."""
    res = None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            try:
                res = sim._solve_once(voltage, True, gen, g_tot)
            except SOLVER_FAILURES as exc:              # a state the linear algebra cannot use: solved again below
                res = retry_open_circuit(sim, voltage, None, gen, g_tot, exc)
            else:
                if not open_circuit_usable(res, g_tot):
                    res = retry_open_circuit(sim, voltage, res, gen, g_tot)
        finally:
            held = list(caught)
    for w in held:
        if not issubclass(w.category, OuterNewtonWarning):
            warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
    if _failed(res):
        for w in held:
            if issubclass(w.category, OuterNewtonWarning):
                warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
                break
    return res


def _try_starts(sim, starts, voltage, gen, g_tot):
    for v in starts:
        if v <= RETRY_FLOOR or v == voltage:
            continue
        try:
            res = sim._solve_once(v, True, gen, g_tot)
        except SOLVER_FAILURES:
            continue
        if open_circuit_accepted(res, g_tot):
            return res
    return None


# ---------------------------------------------------------------------------------------------- generation ramp
def ramp_generation(sim, voltage, open_circuit, gen, g_tot, failed=None):
    """Solve by raising the generation: the cell is solved at a fraction of it (:data:`RAMP_FRACTIONS` decades below),
    which converges, and the state is carried to the full generation in doubling steps, each one Newton's method from
    the state before (the way a point of a sweep is continued from its neighbour). At open circuit the fractional solve
    starts at its own flat-band estimate and every state has to be an open-circuit state; in contact mode the contact
    voltage stays at ``voltage``. ``failed`` (contact mode) is the failed result, whose PC3D record is kept. Returns the
    result, or None."""
    from .outer_newton import STEP_TOL, newton_solve
    if g_tot <= 0 or sim.numerics.outer != "newton" or sim.max_iterations is not None:
        return None
    sv = sim.solver
    gen_arr = np.asarray(gen, float)
    for exponent in RAMP_FRACTIONS:
        frac = 10.0 ** -exponent
        start = sv.voc_estimate(g_tot * frac) if open_circuit else voltage
        try:
            low = sim._solve_once(start, open_circuit, gen_arr * frac, g_tot * frac)
        except SOLVER_FAILURES:
            continue
        if not (open_circuit_accepted(low, g_tot * frac) if open_circuit else _ok(low)):
            continue
        f, factor, ok = frac, RAMP_FACTOR, True
        while f < 1.0 and ok:
            nxt = min(f * factor, 1.0)
            st = {}
            if newton_solve(sv, sim._g(gen_arr * nxt), STEP_TOL, st):
                f = nxt
            elif factor > RAMP_MIN_FACTOR:
                factor = max(RAMP_MIN_FACTOR, factor ** 0.5)
                # the failed Newton step restored the state of f: try a smaller step from it
            else:
                ok = False
        if ok:
            record = {"converged": True, "steps": st.get("steps"), "gmres": st.get("gmres"),
                      "residual": st.get("residual"), "refreshes": st.get("refreshes"),
                      "continued_from_generation": frac * g_tot}
            if open_circuit:
                res = sv.finish(voltage, sim._g(gen_arr), g_tot, True, True, low.iterations, list(low.errors), record)
                if open_circuit_accepted(res, g_tot):
                    return res
            else:
                record["failed"] = None if failed is None else failed.newton
                it, errs = (low.iterations, list(low.errors)) if failed is None else (failed.iterations, list(failed.errors))
                return sv.finish(voltage, sim._g(gen_arr), g_tot, False, True, it, errs, record)
    return None


# ---------------------------------------------------------------------------------------------- voltage continuation
def continue_voltage(sim, v, v0, gen, g_tot, failed, steps, equilibrium=False):
    """Newton from the converged contact-mode state at ``v0`` to the contact voltage ``v``, in ``n`` equal steps for each
    ``n`` of ``steps`` in turn (the state at ``v0`` solved again before each); the result, or None. ``failed`` is the
    failed result at ``v`` (its PC3D iteration record is kept)."""
    from .outer_newton import STEP_TOL, newton_solve
    gen_full = sim.gen if gen is None else gen
    g_full = sim.g_tot if g_tot is None else g_tot
    g = sim._g(gen_full)
    for n in steps:
        r0 = sim.solve(v0, False, gen, g_tot, False)                  # the converged state at v0, without restarts
        if not (_ok(r0) or (equilibrium and "skipped" in (r0.newton or {}))):   # (the dark state at 0 V is exact)
            return None
        sv = sim.solver
        st, ok = {}, True
        for k in range(1, n + 1):
            sv.voltage = v if k == n else v0 + (v - v0) * k / n
            st = {}
            if not newton_solve(sv, g, STEP_TOL, st):
                ok = False
                break
        if not ok:
            continue
        record = {"converged": True, "steps": st.get("steps"), "gmres": st.get("gmres"),
                  "residual": st.get("residual"), "refreshes": st.get("refreshes"),
                  "continued_from": v0, "continuation_steps": n, "failed": failed.newton}
        return sv.finish(v, g, g_full, False, True, failed.iterations, list(failed.errors), record)
    return None


def lower_voltages(v):
    """The lower contact voltages a single solve at ``v`` is continued from, nearest first."""
    out = {x for x in [v - d for d in LOWER_STEPS] + [0.5 * v] if LOWER_FLOOR <= x < v}
    return sorted(out, reverse=True)


def recover_contact(sim, v, gen, g_tot, failed):
    """A contact-mode solve at ``v`` whose Newton stage failed (``failed``, the result): the generation ramp (with light),
    then voltage continuation from the first lower voltage that converges (:func:`lower_voltages`, steps
    :data:`SINGLE_STEPS`); below 0 V the continuation starts from the state at 0 V instead, in steps of at most 1 V and
    then 0.25 V (PC3D's own iteration is no start for a junction in reverse, :mod:`picaflor.reverse`). Returns the recovered result, or None. Warnings of the attempts are not passed on."""
    gen_full = sim.gen if gen is None else gen
    g_full = sim.g_tot if g_tot is None else g_tot
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", OuterNewtonWarning)
        try:
            r = ramp_generation(sim, v, False, gen_full, g_full, failed)
        except SOLVER_FAILURES:
            r = None
        if r is not None:
            return r
        if v < 0.0:                                      # gate TR2: reverse bias is reached from short circuit
            n = int(np.ceil(-v))
            try:
                r = continue_voltage(sim, v, 0.0, gen, g_tot, failed, (n, 4 * n), equilibrium=True)
            except SOLVER_FAILURES:
                r = None
            return r
        for v0 in lower_voltages(v):
            try:
                r0 = sim.solve(v0, False, gen, g_tot, False)
            except SOLVER_FAILURES:
                continue
            if not _ok(r0):
                continue
            try:
                r = continue_voltage(sim, v, v0, gen, g_tot, failed, SINGLE_STEPS)
            except SOLVER_FAILURES:
                r = None
            if r is not None:
                return r
    return None


def solve_contact(sim, voltage, gen, g_tot):
    """A single contact-mode solve with recovery (:meth:`picaflor.simulate.Simulation.solve`): the solve; if its Newton
    stage failed, :func:`recover_contact`; the held-back warning is issued only if that fails too. A solve that raised
    is recovered the same way and raises its own error again if it cannot be."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            res, error = sim._solve_once(voltage, False, gen, g_tot), None
        except SOLVER_FAILURES as exc:
            res, error = None, exc
    others = [w for w in caught if not issubclass(w.category, OuterNewtonWarning)]
    for w in others:
        warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
    if error is None and not _failed(res):
        for w in caught:
            if issubclass(w.category, OuterNewtonWarning):
                warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
        return res
    gen_a = sim.gen if gen is None else gen
    g_a = sim.g_tot if g_tot is None else g_tot
    if res is not None:
        rec = recover_contact(sim, voltage, gen, g_tot, res) if recoverable(res) else None
        if rec is not None:
            return rec
        warnings.warn(_single_message(voltage, res), stacklevel=3)
        return res
    stub = _Stub(sim)                                    # the solve raised: no PC3D record to keep
    rec = recover_contact(sim, voltage, gen_a, g_a, stub)
    if rec is not None:
        return rec
    raise error


class _Stub:
    """The record of a failed solve that raised (no PC3D iterations to keep)."""

    def __init__(self, sim):
        self.newton = {"converged": False, "raised": True}
        self.iterations = 0
        self.errors = []


class Sweep:
    """The contact-mode solves of one sweep at one generation (``gen``/``g_tot`` as :meth:`Simulation.solve` takes
    them; None = the device illumination)."""

    def __init__(self, sim, gen=None, g_tot=None):
        self.sim, self.gen, self.g_tot = sim, gen, g_tot
        self.active = active(sim)
        self.converged = {}                      #: voltage -> True for the points of this sweep that converged

    # ------------------------------------------------------------------ solving
    def _solve_all(self, vs):
        sim = self.sim
        pts = [(v, False, self.gen, self.g_tot, False) for v in vs]      # no restarts: the sweep's neighbours act first
        if sim.numerics.workers > 1:
            return sim.solve_many(pts)
        return [sim.solve(*p) for p in pts]

    def batch(self, voltages):
        """Solve the voltages (contact mode); the results in order."""
        vs = [float(v) for v in voltages]
        if not self.active:
            return self._solve_all(vs)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            res = self._solve_all(vs)
            for v, r in zip(vs, res):
                if _ok(r):
                    self.converged[v] = True
            res = self._repair(vs, res)
        for w in caught:                         # every other warning as it was
            if not issubclass(w.category, OuterNewtonWarning):
                warnings.warn_explicit(w.message, w.category, w.filename, w.lineno)
        for v, r in zip(vs, res):
            if _failed(r):
                warnings.warn(_message(v, r), stacklevel=3)
        return res

    def single(self, voltage):
        """One more point of the sweep (e.g. the light I–V's maximum-power solve)."""
        return self.batch([voltage])[0]

    # ------------------------------------------------------------------ continuation
    def _repair(self, vs, res):
        res = list(res)
        for _ in range(PASSES):
            todo = sorted((v, i) for i, (v, r) in enumerate(zip(vs, res)) if _failed(r))
            if not todo:
                break
            for v, i in todo:
                r = self._continue(v, res[i])
                if r is not None:
                    res[i] = r
                    self.converged[v] = True
        for i, (v, r) in enumerate(zip(vs, res)):          # what the neighbours could not recover: a single solve's way
            if _failed(r) and recoverable(r):
                rr = recover_contact(self.sim, v, self.gen, self.g_tot, r)
                if rr is not None:
                    res[i] = rr
                    self.converged[v] = True
        return res

    def _neighbours(self, v):
        below = sorted((x for x in self.converged if x < v), key=lambda x: v - x)
        above = sorted((x for x in self.converged if x > v), key=lambda x: x - v)
        cand = [x for x in (below[:1] + above[:1])]
        return sorted(cand, key=lambda x: abs(x - v))[:NEIGHBOURS]

    def _continue(self, v, failed):
        """The failed point's result by continuation, or None."""
        for v0 in self._neighbours(v):
            r = self.continue_from(v, failed, v0)
            if r is not None:
                return r
        return None

    def continue_from(self, v, failed, v0):
        """Newton from the converged state at ``v0`` to the voltage ``v`` (in 1, then 4 steps); the result, or None.
        ``failed`` is the failed result at ``v`` (its PC3D iteration record is kept)."""
        return continue_voltage(self.sim, v, v0, self.gen, self.g_tot, failed, STEPS)

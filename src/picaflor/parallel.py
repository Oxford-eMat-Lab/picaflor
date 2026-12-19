"""Independent operating points solved in worker processes.

Each solve of picaflor starts from PC3D's uniform initial state (no continuation between operating points), so the
solves of an I–V sweep, a Suns-Voc or an EQE scan are independent. :func:`solve_many` hands them to a
``concurrent.futures.ProcessPoolExecutor``: every worker receives a copy of the :class:`~picaflor.simulate.Simulation`
once (pickled at start-up), solves the points it is given with the same code, and the results are returned in the
order of the request. With ``workers=1`` the points are solved here, one after the other.

On Windows, and whenever the "spawn" start method is used, a script using ``workers > 1`` must protect its entry point:

    if __name__ == "__main__":
        main()
"""
from __future__ import annotations

import concurrent.futures as cf
import dataclasses
import multiprocessing as mp
import pickle

_SIM = None


def _init(blob):
    global _SIM
    _SIM = pickle.loads(blob)


def _solve(args):
    return _SIM.solve(*args)


def solve_many(sim, points, workers=1, mp_context=""):
    """Solve ``points`` = [(voltage, open_circuit, gen, g_tot), ...] (gen/g_tot None = the device illumination) and
    return the results in the same order."""
    points = list(points)
    if workers <= 1 or len(points) <= 1:
        return [sim.solve(*p) for p in points]
    serial = dataclasses.replace(sim.numerics, workers=1)
    saved = sim.numerics, getattr(sim.solver, "numerics", None)
    sim.numerics = sim.solver.numerics = serial          # the workers' copies solve serially
    try:
        blob = pickle.dumps(sim, protocol=pickle.HIGHEST_PROTOCOL)
    finally:
        sim.numerics, sim.solver.numerics = saved
    ctx = mp.get_context(mp_context) if mp_context else None
    with cf.ProcessPoolExecutor(max_workers=min(workers, len(points)), mp_context=ctx, initializer=_init,
                                initargs=(blob,)) as ex:
        return list(ex.map(_solve, points))

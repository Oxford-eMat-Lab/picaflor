"""Measurement protocols on the stack solver: preconditioning, voltage steps, general transients, open-circuit
photovoltage and small-signal impedance. Each time protocol is a thin layer on :meth:`picaflor.pvk.stack.PVKStack.transient`
(the adaptive second-order march of the scans).

By default the carriers are quasi-static (only the vacancies carry a time derivative, as in the scans), so a protocol
resolves the ionic time scales and the displacement current of the perovskite's field, not the charging of the carriers
or of the geometric capacitance through the transport layers (microseconds and less); a jump of the voltage or the light
moves the carriers at once. With ``PVKStack(carrier_storage=True)`` the carriers carry their time derivatives and those
times are resolved. There is no external circuit (no series resistance or load). Equations:
:doc:`/perovskite/modelling/time` and :doc:`/perovskite/modelling/impedance`."""
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import solve_banded

from .device import EPS_0, Q_E

__all__ = ["precondition", "voltage_step", "transient", "photovoltage", "impedance", "Impedance"]


def precondition(sim, V, duration, illumination=1.0, start=None, rtol=None):
    """The state after holding the voltage V for ``duration`` (s) under ``illumination`` from ``start`` (default the
    state at rest at 0 V in the dark)."""
    if start is None:
        start = sim.rest(0.0, illumination=0.0)
    tr = sim.transient(np.array([duration]), V, illumination=illumination, start=start, rtol=rtol)
    return tr.last


def voltage_step(sim, V0, V1, times, illumination=1.0, start=None, rtol=None, keep=False):
    """The current after the voltage is stepped from V0 to V1 at t = 0 (from ``start``, default the state at rest at V0
    under the same illumination): a :class:`picaflor.pvk.stack.StackTransient` at the output ``times`` (s)."""
    if start is None:
        start = sim.rest(V0, illumination=illumination)
    return sim.transient(np.asarray(times, float), V1, illumination=illumination, start=start, rtol=rtol, keep=keep)


def transient(sim, times, voltage, illumination=1.0, start=None, rtol=None, jumps=(), keep=False):
    """Any voltage and light as functions of time (numbers or callables of t), e.g. light pulses or square waves
    (``jumps``: the times of their discontinuities)."""
    return sim.transient(np.asarray(times, float), voltage, illumination=illumination, start=start, rtol=rtol,
                         jumps=jumps, keep=keep)


def photovoltage(sim, times, illumination, start=None, rtol=None, jumps=(), keep=False, floor=None):
    """The open-circuit voltage in time (the terminal current held at 0) for the light as a function of time, from
    ``start`` (default the state at rest at 0 V in the dark: the light switched on at t = 0 gives the rise of V_oc;
    a light that drops gives its decay; a short pulse on a bias light gives a transient photovoltage).
    With ``carrier_storage`` on the stack the carriers charge after a jump of the light and every output time is
    resolved. Without it a jump of the light moves the voltage at once to the open-circuit voltage of the
    frozen ions. ``floor`` (s): output times below it are dropped and the march takes no first step shorter; None (the
    default): none with storage, 1e-6 s without (the carriers without storage leave out the charging that times below
    about a microsecond carry: limitation LP15); 0: none."""
    if start is None:
        start = sim.rest(0.0, illumination=0.0)
    times = np.asarray(times, float)
    if floor is None:
        floor = 0.0 if getattr(sim, "carrier_storage", False) else 1e-6
    if floor > 0:
        times = times[times >= floor]
        h_first = floor
    else:
        h_first = float(times[0]) * 1e-2
    return sim.transient(times, start.V, illumination=illumination, start=start, rtol=rtol, open_circuit=True,
                         jumps=jumps, keep=keep, h_first=h_first)


@dataclass
class Impedance:
    f: np.ndarray                  # Hz
    Y: np.ndarray                  # complex admittance, A cm-2 V-1 (current into the device per volt)
    Z: np.ndarray                  # complex impedance, ohm cm2
    V: float = np.nan
    parts: dict = field(repr=False, default_factory=dict)   # the carriers', ions' and displacement parts of -Y


def impedance(sim, state, frequencies, _probe=None):
    """Small-signal admittance about a steady ``state`` (the ions at rest; light as in the state). The semi-discrete
    system M dx/dt = -F(x, V), linearised: (J_ss + i omega M) dx = -(dF/dV) dV, J_ss the steady Jacobian (from the
    Jacobian of an implicit Euler step, J_ss + M / dt), M the vacancy mass (vol a on the vacancy rows; with a second
    ionic species vol c on its rows too, and its charge flux in the ions' current); dF/dV by a central
    difference of the residual. The current: the carriers' balance and the vacancy flux along dx (central differences)
    plus i omega eps / b de, e = psi(0) - psi(b) of the perovskite, the same three parts as the scan's current.
    Y = -dJ/dV (the module's J is positive when the cell delivers power). With ``carrier_storage`` on the stack the mass
    carries the carriers' storage too and the carriers' current is the perovskite's average of q (F_p - F_n).

    The rows of one ionic species sum to zero in J_ss (its number is conserved), so J_ss alone is singular. One row of
    each species (its last node) is therefore replaced by the statement that the sum implies, sum_j vol_j a_j d(ln a_j)
    = 0: the same solution for any frequency above zero, and a regular system down to ``f = 0``, where the admittance
    is the slope of the stabilised curve. The full row is taken in with the band factorisation and the
    Sherman-Morrison-Woodbury formula."""
    if any(c is not None for c in getattr(sim, "_cpl", (None, None))):
        from .limits import with_reference
        raise NotImplementedError(with_reference(
            "picaflor.pvk.protocols.impedance: the small-signal system does not take interface velocities set by the ions "
            "(IonCoupling)", "LP34"))
    s = sim
    V = float(state.V)
    s.carriers.gscale = state.illumination
    solved = s.majority == "solved"
    lay = s._layout()
    maj = s._major_of(state) if solved else None
    if solved:
        s._maj = maj

    def probe(Vx):
        d = {}
        s._coupled(Vx, state.psi, state._ions, state.n, state.p, a_old=state._ions, dt=1.0, maj=maj, _probe=d)
        return d

    d0 = probe(V)
    band = d0["band"].astype(complex)
    vol = s.carriers.vol
    mass = vol * state.vacancies                      # d (vol a) / d ln a on the vacancy rows
    kb = lay.kb
    band[kb, lay.iv] -= mass                          # the steady Jacobian (implicit Euler step of dt = 1 removed)
    s2 = s.s2
    if s2 is not None:                                # the second ionic species: its mass on its rows
        mass2 = vol * state.ions2
        band[kb, lay.ic] -= mass2
    species = [(np.asarray(lay.iv), mass)] + ([(np.asarray(lay.ic), mass2)] if s2 is not None else [])
    cons = [(int(r[-1]), r, m / m[-1]) for r, m in species if m[-1] > 0.0]     # (row replaced, the species' rows, weights)
    hV = 1e-6
    dres = (probe(V + hV)["res"] - probe(V - hV)["res"]) / (2 * hV)
    x0 = s._pack(state)

    sto = getattr(s, "carrier_storage", False)
    smass = s._storage_mass(state) if sto else None    # the carriers' storage

    def parts(x, Vx):
        st = s._unpack(x, Vx, state)
        jc = s._flux_current(st.psi, st.n, st.p) if sto else s._balance_current(st)
        flux = s._vacancy_flux(st.psi, st.vacancies)
        if s2 is not None:
            flux = flux + s2.charge * s._ion2_flux(st.psi, st.ions2)
        return jc, Q_E * float(np.sum(flux * s.carriers.h)) / s.dev.absorber.thickness

    def directional(dx):
        """d(J_carriers, J_ion) along a real direction dx (central difference)."""
        m = float(np.max(np.abs(dx)))
        if m == 0.0:
            return np.zeros(2)
        e = (1e-4 if sto else 1e-6) / m          # the flux average cancels large fluxes: a longer difference step
        a, b = np.array(parts(x0 + e * dx, V)), np.array(parts(x0 - e * dx, V))
        return (a - b) / (2 * e)

    jV = (np.array(parts(x0, V + hV)) - np.array(parts(x0, V - hV))) / (2 * hV)      # explicit dependence on V
    b_, eps = s.dev.absorber.thickness, s.dev.absorber.eps_r * EPS_0
    i0, i1 = lay.ip[0], lay.ip[-1]
    f = np.atleast_1d(np.asarray(frequencies, float))
    Y = np.zeros(len(f), complex)
    pc, pi, pd = (np.zeros(len(f), complex) for _ in range(3))
    for k, fk in enumerate(f):
        w = 2 * np.pi * fk
        A = band.copy()
        A[kb, lay.iv] += 1j * w * mass
        if s2 is not None:
            A[kb, lay.ic] += 1j * w * mass2
        if sto:
            A[kb] += 1j * w * smass
        rhs = -dres.astype(complex)
        nx = A.shape[1]
        for kr, _, _ in cons:                              # the replaced rows: the unit row for the band solve
            j = np.arange(max(0, kr - kb), min(nx, kr + kb + 1))
            A[kb + kr - j, j] = 0.0
            A[kb, kr] = 1.0
            rhs[kr] = 0.0
        big = np.max(np.abs(A[lay.rgat, lay.cgat]) * lay.valid, axis=1)      # rows scaled by their largest entry
        big[big == 0.0] = 1.0
        cols = np.zeros((nx, 1 + len(cons)), complex)
        cols[:, 0] = rhs / big
        for c, (kr, _, _) in enumerate(cons):
            cols[kr, 1 + c] = 1.0 / big[kr]
        sol = solve_banded((kb, kb), A / big[lay.rows], cols)
        dx = sol[:, 0]
        if cons:                                           # row kr is sum_j m_j dx_j = 0: B + e_kr (m - e_kr)^T
            def wdot(c, v):
                kr, rows, m = cons[c]
                return np.sum(m * v[rows]) - v[kr]
            n_c = len(cons)
            small = np.eye(n_c, dtype=complex) + np.array([[wdot(a, sol[:, 1 + b]) for b in range(n_c)] for a in range(n_c)])
            dx = dx - sol[:, 1:] @ np.linalg.solve(small, np.array([wdot(a, dx) for a in range(n_c)]))
        if _probe is not None:                             # for the tests: the solution of every frequency
            _probe.setdefault("dx", []).append(dx.copy())
        dr, di = directional(dx.real), directional(dx.imag)
        dJc = dr[0] + 1j * di[0] + jV[0]
        dJi = dr[1] + 1j * di[1] + jV[1]
        de = dx[i0] - dx[i1]
        dJd = 1j * w * eps / b_ * de
        Y[k] = -(dJc + dJi + dJd)
        pc[k], pi[k], pd[k] = -dJc, -dJi, -dJd
    return Impedance(f=f, Y=Y, Z=1.0 / Y, V=V, parts={"carriers": pc, "ions": pi, "displacement": pd})

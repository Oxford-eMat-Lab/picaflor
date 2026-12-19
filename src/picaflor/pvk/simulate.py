"""Simulation of the one-dimensional perovskite cell with mobile ion vacancies (picaflor.pvk).

The ionic state is one number, the charge Q of the right-hand boundary layer of the perovskite. Three modes:

* stabilised: the bulk is field-free, Q follows the voltage (the limit of a very slow scan);
* frozen: Q is held (the limit of a very fast scan after a pre-bias);
* dynamic: dQ/dt = G_ion (Vbi - V - V1 - V2 - V3 - V4) along a voltage protocol.

At each state the electrons and holes are solved in the bulk (:mod:`picaflor.pvk.carriers`). The total current is the
carrier current plus the ionic current dQ/dt and the displacement current of the bulk."""
import warnings
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp

from .carriers import CarrierSolver
from .device import EPS_0, PVKDevice
from .layers import drops, dsum_drops_dQ, layer_profile, stabilised_charge
from .limits import limit_of

LAMBDA_NOTE = 0.05      # Debye length over thickness above which the validity warning is raised
DELTA_NOTE = 0.05       # carrier density over vacancy density in the bulk above which the warning is raised
INTERFACE_NOTE = 3e-3   # the same ratio at the interfaces (majority carrier of the transport layer) for the warning


class PVKValidityWarning(UserWarning):
    """The reduced (surface polarisation) model is used outside the range in which it was tested."""

    @property
    def limit(self):
        """The identifier of the limitation that the message names (``"LP22"``), or None."""
        return limit_of(self)


@dataclass
class PVKPoint:
    V: float
    J: float                 # total current density, A/cm2
    J_carriers: float        # from the balance q (generation - recombination)
    J_flux: float            # carrier current from the fluxes at the middle of the bulk (a check of J_carriers)
    J_ionic: float           # dQ/dt
    J_displacement: float
    Q: float                 # C/cm2
    drops: np.ndarray        # V1..V4, V
    field: float             # bulk field, V/cm
    generation: float        # cm-2 s-1
    recombination_bulk: float
    recombination_etl: float
    recombination_htl: float
    delta: float             # largest carrier density over the vacancy density in the middle half of the perovskite
    interface_ratio: float   # density supplied by a transport layer at its interface over the vacancy density
    z: np.ndarray = field(repr=False, default=None)
    n: np.ndarray = field(repr=False, default=None)
    p: np.ndarray = field(repr=False, default=None)


@dataclass
class PVKSweep:
    V: np.ndarray
    J: np.ndarray
    t: np.ndarray
    Q: np.ndarray
    points: list = field(repr=False, default_factory=list)

    def figures(self):
        """Jsc (A/cm2), Voc (V), maximum power (W/cm2) and fill factor of the sweep, by :func:`iv_figures`."""
        return iv_figures(self.V, self.J)


def _diode_root(v, j):
    """V of J = 0 on J = a - b exp(V / c) through three points (v ascending), or nan if no such curve exists."""
    r = (j[0] - j[1]) / (j[1] - j[2]) if j[1] != j[2] else np.nan
    if not np.isfinite(r) or r <= 0.0:
        return np.nan

    def g(y):                        # y = 1 / c; the ratio of differences of exp(y v) minus the measured one
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            return (np.exp(y * (v[0] - v[1])) - 1.0) / (1.0 - np.exp(y * (v[2] - v[1]))) - r
    lo, hi = 1e-3, 1e4               # 1 / c in 1/V: c from 0.1 mV to 1000 V
    glo, ghi = g(lo), g(hi)
    if not (np.isfinite(glo) and np.isfinite(ghi)) or glo * ghi > 0.0:
        return np.nan
    for _ in range(200):
        mid = np.sqrt(lo * hi)
        gm = g(mid)
        if glo * gm <= 0.0:
            hi = mid
        else:
            lo, glo = mid, gm
        if hi / lo - 1.0 < 1e-15:
            break
    y = np.sqrt(lo * hi)
    e = np.exp(y * (v - v[1]))
    b = (j[0] - j[1]) / (e[1] - e[0])
    a = j[1] + b * e[1]
    if not (b > 0.0 and a > 0.0) and not (b < 0.0 and a < 0.0):
        return np.nan
    return float(v[1] + np.log(a / b) / y)


def _voc_diode(V, J, k):
    """V_oc from the sign change between points k and k + 1 by the diode form J = a - b exp(V / c) through three points,
    the mean of the roots of the two triples that contain the bracket; nan if neither exists or a
    root leaves the bracket."""
    roots = []
    for i0 in (k - 1, k):
        if i0 < 0 or i0 + 2 >= len(V):
            continue
        r = _diode_root(V[i0:i0 + 3], J[i0:i0 + 3])
        if np.isfinite(r) and V[k] <= r <= V[k + 1]:
            roots.append(r)
    return float(np.mean(roots)) if roots else float("nan")


def iv_figures(V, J):
    """J_sc (straight line at V = 0), V_oc (the first sign change of J, by the diode form J = a - b exp(V / c) through the
    three points around it; straight line where that form does not exist), P_max (parabola through the three
    points around the largest V J) and the fill factor of a sampled curve."""
    V, J = np.asarray(V, float), np.asarray(J, float)
    o = np.argsort(V)
    V, J = V[o], J[o]
    jsc = float(np.interp(0.0, V, J)) if V[0] <= 0.0 <= V[-1] else float("nan")
    voc = float("nan")
    s = np.nonzero(np.diff(np.sign(J)) != 0)[0]
    if len(s):
        k = s[0]
        voc = float(V[k] - J[k] * (V[k + 1] - V[k]) / (J[k + 1] - J[k]))
        dio = _voc_diode(V, J, k)
        if np.isfinite(dio):
            voc = dio
    P = V * J
    k = int(np.argmax(P))
    pmax = float(P[k])
    if 0 < k < len(P) - 1:
        c = np.polyfit(V[k - 1:k + 2], P[k - 1:k + 2], 2)
        if c[0] < 0:
            pmax = float(np.polyval(c, -c[1] / (2 * c[0])))
    ff = pmax / (jsc * voc) if np.isfinite(jsc) and np.isfinite(voc) and jsc * voc > 0 else float("nan")
    return {"Jsc": jsc, "Voc": voc, "Pmax": pmax, "FF": ff}


class PVKSimulation:
    def __init__(self, device: PVKDevice, nodes=300, layers="resolved", warn=True):
        """layers: "resolved" (default), the carriers are solved through the boundary layers of the perovskite in the
        uniformly valid potential (bulk line plus the two layer profiles); "thin", the layers have no width and enter
        only through Boltzmann factors (the surface polarisation model as published)."""
        for rec in (device.recombination_etl, device.recombination_htl):
            if getattr(rec, "ion_coupling", None) is not None:
                from .limits import with_reference
                raise NotImplementedError(with_reference(
                    "picaflor.pvk: the reduced model (PVKSimulation) does not take interface velocities set by the ions "
                    "(IonCoupling); use PVKStack", "LP34"))
        if layers not in ("resolved", "thin"):
            raise ValueError("layers must be 'resolved' or 'thin'")
        self.dev = device
        self.layers = layers
        self.carriers = CarrierSolver(device, nodes=nodes)
        self.warn = warn
        self._warned = False
        self._warned_delta = False
        self._warned_interface = False
        self._guess = None
        self.illumination = 1.0     # factor on the device's generation profile (0: dark)
        self.check_validity()

    # ---- validity
    def check_validity(self, delta=None, interface=None):
        """Warn once for thick boundary layers and once for a large carrier density."""
        if not self.warn:
            return
        v = self.dev.validity()
        big = {k: x for k, x in v.items() if x > LAMBDA_NOTE}
        if big and not self._warned:
            self._warned = True
            what = ", ".join(f"{k} = {x:.3g}" for k, x in big.items())
            warnings.warn("picaflor.pvk: the reduced model assumes boundary layers much thinner than the layers; here the "
                          f"Debye length over the thickness is {what}. Results may be inaccurate. "
                          "See limitation LP22 on the Limits page of the perovskite part of the picaflor manual.", PVKValidityWarning,
                          stacklevel=3)
        if interface is not None and interface > INTERFACE_NOTE and not self._warned_interface:
            self._warned_interface = True
            warnings.warn("picaflor.pvk: the carriers that the transport layers supply at the interfaces reach "
                          f"{interface:.3g} of the vacancy density; their charge in the boundary layers is not in the "
                          "reduced model, which then underestimates the current (measured: about 10 % at a ratio of "
                          "0.006, a factor of 2 at 0.04). "
                          "See limitation LP24 on the Limits page of the perovskite part of the picaflor manual.", PVKValidityWarning, stacklevel=3)
        if delta is not None and delta > DELTA_NOTE and not self._warned_delta:
            self._warned_delta = True
            warnings.warn("picaflor.pvk: the reduced model assumes carrier densities far below the vacancy density; here "
                          f"the ratio reaches {delta:.3g} in the bulk of the perovskite, so the carriers change the "
                          "potential and the result is not reliable at this operating point. "
                          "See limitation LP23 on the Limits page of the perovskite part of the picaflor manual.", PVKValidityWarning,
                          stacklevel=3)

    # ---- one state
    def problem(self, V, Q):
        """The carrier problem at voltage V and ionic charge Q: drops, bulk field and the data of the carrier solve."""
        dev = self.dev
        vt, b = dev.Vt, dev.absorber.thickness
        d = drops(dev, Q)
        V1, V2, V3, V4 = d
        E = (dev.Vbi - V - float(np.sum(d))) / b
        z = self.carriers.z
        nsL = dev.n_edge * np.exp(-V1 / vt)
        psR = dev.p_edge * np.exp(-V4 / vt)
        if self.layers == "thin":
            prob = {"phi": -E * z, "phi0": np.zeros_like(z), "nL": nsL * np.exp(-V2 / vt), "pR": psR * np.exp(-V3 / vt),
                    "nsL": nsL, "psR": psR, "fL": np.exp(-V2 / vt), "fR": np.exp(-V3 / vt)}
        else:
            ld = dev.debye_length
            phi0 = vt * (layer_profile(z / ld, V2 / vt) + layer_profile((b - z) / ld, -V3 / vt))
            prob = {"phi": phi0 - E * z, "phi0": phi0, "nL": nsL, "pR": psR, "nsL": nsL, "psR": psR, "fL": 1.0, "fR": 1.0}
        return d, E, prob

    def point(self, V, Q, dVdt=0.0, dQdt=None, keep_profiles=True):
        """The state at voltage V and ionic charge Q. dQdt None: taken from the ionic equation (0 if the field is 0)."""
        dev = self.dev
        b = dev.absorber.thickness
        d, E, prob = self.problem(V, Q)
        if dQdt is None:
            dQdt = dev.ionic_conductance * E * b
        self.carriers.gscale = float(self.illumination)
        sol = self.carriers.solve(prob, guess=self._guess)
        self._guess = (sol.n, sol.p)
        dEdt = (-dVdt - dsum_drops_dQ(dev, Q) * dQdt) / b
        jd = dev.absorber.eps_r * EPS_0 * dEdt
        mid = (sol.z > 0.25 * b) & (sol.z < 0.75 * b)
        delta = float(max(sol.n[mid].max(), sol.p[mid].max()) / dev.absorber.vacancy_density)
        nu = float(max(prob["nsL"], prob["psR"]) / dev.absorber.vacancy_density)
        self.check_validity(delta, nu)
        return PVKPoint(V=float(V), J=sol.J + dQdt + jd, J_carriers=sol.J, J_flux=sol.J_flux, J_ionic=float(dQdt), J_displacement=float(jd),
                        Q=float(Q), drops=d, field=float(E), generation=sol.generation, recombination_bulk=sol.bulk,
                        recombination_etl=sol.left, recombination_htl=sol.right, delta=delta, interface_ratio=nu,
                        z=sol.z if keep_profiles else None, n=sol.n if keep_profiles else None,
                        p=sol.p if keep_profiles else None)

    # ---- modes
    def stabilised(self, V):
        return self.point(V, stabilised_charge(self.dev, V), dQdt=0.0)

    def equilibrium(self):
        """The cell in the dark at V = 0 with the ions at rest (no current anywhere)."""
        keep, self.illumination, self._guess = self.illumination, 0.0, None
        try:
            return self.stabilised(0.0)
        finally:
            self.illumination, self._guess = keep, None

    def maximum_power(self, v_low=0.0, v_high=None):
        """The stabilised maximum power point: the state at the voltage that maximises V J with the ions at rest."""
        from scipy.optimize import minimize_scalar
        v_high = self.dev.Vbi if v_high is None else v_high
        self._guess = None
        vs = np.linspace(v_low, v_high, 25)
        ps = []
        for v in vs:
            try:
                ps.append(v * self.stabilised(v).J)
            except Exception:
                break
        k = int(np.argmax(ps))
        lo, hi = vs[max(k - 1, 0)], vs[min(k + 1, len(ps) - 1)]
        self._guess = None
        r = minimize_scalar(lambda v: -v * self.stabilised(v).J, bounds=(lo, hi), method="bounded",
                            options={"xatol": 1e-5})
        return self.stabilised(float(r.x))

    def _sweep(self, pts, t=None):
        return PVKSweep(V=np.array([q.V for q in pts]), J=np.array([q.J for q in pts]),
                        t=np.zeros(len(pts)) if t is None else np.asarray(t, float),
                        Q=np.array([q.Q for q in pts]), points=pts)

    def stabilised_iv(self, voltages):
        self._guess = None
        return self._sweep([self.stabilised(V) for V in np.asarray(voltages, float)])

    def frozen_iv(self, voltages, prebias=None, Q=None):
        """J-V with the ionic charge held at its stabilised value for ``prebias`` (V), or at ``Q``."""
        if (prebias is None) == (Q is None):
            raise ValueError("give either prebias or Q")
        Q = stabilised_charge(self.dev, prebias) if Q is None else Q
        self._guess = None
        return self._sweep([self.point(V, Q, dQdt=0.0) for V in np.asarray(voltages, float)])

    def evolve(self, Q0, segments, rtol=1e-9):
        """Integrate the ionic equation over voltage segments [(V_start, V_end, duration), ...] from the charge Q0.
        Returns a function Q(t) and dQ/dt(t) on 0 <= t <= total duration, and the segment boundaries."""
        dev = self.dev
        g, vbi, qs = dev.ionic_conductance, dev.Vbi, dev.Qs
        sols, t0s, Q = [], [0.0], float(Q0)
        for (va, vb, dur) in segments:
            rate = (vb - va) / dur

            def rhs(t, y, va=va, rate=rate):
                return [g * (vbi - (va + rate * t) - float(np.sum(drops(dev, y[0] * qs)))) / qs]
            s = solve_ivp(rhs, (0.0, dur), [Q / qs], method="LSODA", rtol=rtol, atol=1e-12, dense_output=True)
            if not s.success:
                raise RuntimeError("picaflor.pvk: the ionic equation was not integrated: " + s.message)
            sols.append((s.sol, va, rate, dur))
            Q = float(s.y[0, -1]) * qs
            t0s.append(t0s[-1] + dur)
        t0s = np.array(t0s)

        def state(t, k=None):
            if k is None:
                k = int(min(np.searchsorted(t0s, t, side="right") - 1, len(sols) - 1))
            sol, va, rate, dur = sols[k]
            tl = min(max(t - t0s[k], 0.0), dur)
            V = va + rate * tl
            Qt = float(sol(tl)[0]) * qs
            dQ = g * (vbi - V - float(np.sum(drops(dev, Qt))))
            return V, Qt, dQ, rate
        return state, t0s

    def scan(self, v_start, v_end, rate, points=61, prebias=None, Q0=None, hold=0.0):
        """Linear scan from v_start to v_end at ``rate`` (V/s). The ionic charge starts at its stabilised value for
        ``prebias`` (default v_start), or at Q0; ``hold`` seconds at v_start come first."""
        dev = self.dev
        if Q0 is None:
            Q0 = stabilised_charge(dev, v_start if prebias is None else prebias)
        dur = abs(v_end - v_start) / rate
        segs = ([(v_start, v_start, hold)] if hold > 0 else []) + [(v_start, v_end, dur)]
        state, t0s = self.evolve(Q0, segs)
        ts = t0s[-2] + np.linspace(0.0, dur, points)
        self._guess = None
        pts = []
        for t in ts:
            V, Qt, dQ, r = state(t)
            pts.append(self.point(V, Qt, dVdt=r, dQdt=dQ))
        return self._sweep(pts, ts)

    def hysteresis(self, v_high, v_low, rate, points=61, hold=None, prebias=None):
        """Reverse scan v_high to v_low and forward scan back. The cell starts stabilised at ``prebias`` (default
        v_high) and is held for ``hold`` seconds at v_high first (None: no hold). Returns (reverse, forward)."""
        dev = self.dev
        Q0 = stabilised_charge(dev, v_high if prebias is None else prebias)
        dur = abs(v_high - v_low) / rate
        segs = ([(v_high, v_high, hold)] if hold else []) + [(v_high, v_low, dur), (v_low, v_high, dur)]
        state, t0s = self.evolve(Q0, segs)
        out = []
        for k in (len(segs) - 2, len(segs) - 1):
            ts = t0s[k] + np.linspace(0.0, dur, points)
            self._guess = None
            pts = []
            for t in ts:
                V, Qt, dQ, r = state(t, k)
                pts.append(self.point(V, Qt, dVdt=r, dQdt=dQ))
            out.append(self._sweep(pts, ts))
        return out[0], out[1]

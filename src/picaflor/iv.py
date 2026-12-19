"""PC3D's I–V sweeps (Light, Dark, Pseudo, Suns-Voc) and their post-processing (FindIsc, FindVoc, FindPmax),
ported literally from ScanMacros and Functions.

The I–V table mirrors Data!A4:C54: 51 rows of (V, J, P); for the light I–V row 1 (index 0) holds the max-power
point, row 2 (index 1) the V = 0 point, then the sweep. Empty cells are 0; `written` marks the rows whose voltage
cell PC3D has filled, which is what the two-diode fit reads (circuit.py).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .robust import V_LIMIT, usable_voc
from .units import Q

N_ROWS = 51

#: light I-V recovery: the open-circuit voltage sought in contact mode (step in V, growth per step, steps, refinements)
EXT_STEP, EXT_GROWTH, EXT_MAX_STEPS, EXT_REFINE = 0.025, 1.5, 24, 4
CHECK_FRACTION = 0.02                      # a returned Voc must leave a contact-mode current below this share of Isc


def parabolic_fit(x1, x2, x3, y1, y2, y3):
    """Return (ok, a, b, c) of y = a x² + b x + c through three points.  [VBA: Functions.ParabolicFit]"""
    den = (x1 ** 2 - x2 ** 2) * (x2 - x3) - (x2 ** 2 - x3 ** 2) * (x1 - x2)
    if den == 0:
        return False, 0.0, 0.0, 0.0
    a = ((x2 - x3) * (y1 - y2) - (x1 - x2) * (y2 - y3)) / den
    if x1 == x2:
        return False, a, 0.0, 0.0
    b = ((y1 - y2) - a * (x1 ** 2 - x2 ** 2)) / (x1 - x2)
    c = y1 - b * x1 - a * x1 ** 2
    return a != 0, a, b, c


def _clean(data):
    """'Remove empty rows' loop shared by the Find functions (rows with zero current are shifted out)."""
    d = [list(r) for r in data]
    n = len(d)
    for i in range(1, n):                       # VBA iRow = 2 .. UBound
        counter = 0
        while d[i][1] == 0 and counter < n:
            for j in range(i, n - 1):
                d[j] = list(d[j + 1])
            counter += 1
    return d


def find_isc(data):
    """Linear interpolation of J to V = 0 between the last V <= 0 row and the first V > 0 row.
    [VBA: Functions.FindIsc]"""
    n = len(data)
    row_minus, row_plus = n - 1, 1
    for i in range(1, n):
        if data[i][0] <= 0 and data[i][1] != 0:
            row_minus = i
    for i in range(n - 1, 0, -1):
        if data[i][0] > 0 and data[i][1] != 0:
            row_plus = i
    if not row_plus > row_minus:
        return False, 0.0
    vm, im = data[row_minus][0], data[row_minus][1]
    vp, ip = data[row_plus][0], data[row_plus][1]
    if vp - vm > 0:
        return True, (vp * im - vm * ip) / (vp - vm)
    return False, 0.0


def find_voc(data):
    """Parabolic interpolation of the J = 0 crossing around the row of smallest abs(J).  [VBA: Functions.FindVoc]"""
    d = _clean(data)
    n = len(d)
    first = 0
    for i in range(n - 1, -1, -1):
        if d[i][0] != 0 and d[i][1] != 0:
            first = i + 1                       # keep VBA 1-based row numbers below
    last = 0
    for i in range(n):
        if d[i][0] != 0 and d[i][1] != 0:
            last = i + 1
    n_points = last - first + 1
    row = lambda r: d[r - 1]
    if n_points < 2:
        return False, 0.0
    if n_points == 2:
        v1, v2, i1, i2 = row(first)[0], row(last)[0], row(first)[1], row(last)[1]
        if i2 - i1 < 0:
            voc = (v1 * i2 - v2 * i1) / (i2 - i1)
        else:
            return False, 0.0
        if abs(voc - (v2 + v1) / 2) > (v2 - v1):
            return False, 0.0
        return True, voc
    mid, i2 = 0, 0.0
    for r in range(first, last + 1):
        if row(r)[1] != 0:
            i2, mid = row(r)[1], r
            break
    for r in range(first + 1, last + 1):
        if abs(row(r)[1]) < i2 and row(r)[1] != 0:
            i2, mid = abs(row(r)[1]), r
    if mid == 0:
        return False, 0.0
    if mid == first:
        mid = first + 1
    if mid == last:
        mid = last - 1
    (v1, j1), (v2, j2), (v3, j3) = (row(mid - 1)[:2], row(mid)[:2], row(mid + 1)[:2])
    ok, a, b, c = parabolic_fit(v1, v2, v3, j1, j2, j3)
    if not ok:
        return False, 0.0
    disc = b ** 2 - 4 * a * c
    if disc < 0:
        return False, 0.0
    voc = (-b - math.sqrt(disc)) / (2 * a)
    if abs(voc - v2) > (v3 - v1):
        return False, 0.0
    return True, voc


def find_pmax(data):
    """Parabolic fit of P against conductance J/V around the highest-power row.
    Returns (found, Vmax, Imax, Pmax).  [VBA: Functions.FindPmax]"""
    d = _clean(data)
    n = len(d)
    first = 0
    for i in range(n - 1, 0, -1):               # VBA iRow = UBound .. 2
        if d[i][0] != 0 and d[i][1] != 0:
            first = i + 1
    last = 0
    for i in range(1, n):
        if d[i][0] != 0 and d[i][1] != 0:
            last = i + 1
    n_points = last - first + 1
    row = lambda r: d[r - 1]
    max_row, pmax, vmax, imax = 0, 0.0, 0.0, 0.0
    for r in range(first, last + 1) if first > 0 else []:
        if row(r)[2] > pmax:
            max_row, vmax, imax, pmax = r, row(r)[0], row(r)[1], row(r)[2]
    if max_row == 0 or n_points < 3:
        return False, vmax, imax, pmax
    if max_row == first:
        max_row = first + 1
    if max_row == last:
        max_row = last - 1
    (vm, im, pm), (vc, ic, pc), (vp, ip, pp) = row(max_row - 1), row(max_row), row(max_row + 1)
    if pm < pmax / 2 or pp < pmax / 2:
        return False, vmax, imax, pmax
    found = False
    ok, a, b, c = parabolic_fit(im / vm, ic / vc, ip / vp, pm, pc, pp)
    if ok:
        ratio = -b / (2 * a)
        ptrial = c - b ** 2 / (4 * a)
        if ratio > 0 and ptrial > pmax:
            pmax = ptrial
            vmax = math.sqrt(pmax / ratio)
            imax = pmax / vmax
            found = True
    if vmax < vm or vmax > vp:
        return False, vmax, imax, pmax
    return found, vmax, imax, pmax


def voc_estimate(g_tot, j01_sum, eq, height, tau_n, tau_p, ca):
    """Flat-band Voc estimate, 5 fixed-point passes.  [VBA: Functions.VocEstimate]"""
    from .state import function_gamma
    gamma, voc = 0.0, 0.0
    for _ in range(5):
        j0 = (j01_sum + Q * eq.ni ** 2 * height / ((eq.n0 + gamma) * tau_p + (eq.p0 + gamma) * tau_n)
              + Q * eq.ni ** 2 * height * ca * (eq.n0 + eq.p0 + 2 * gamma))
        voc = eq.vt * math.log(1 + Q * g_tot / j0)
        gamma = function_gamma(voc, 0.0, eq)
    return voc


def voc_estimate_table(g_tot, j01_sum, eq, height, tau_n, tau_p, ca, table, kind):
    """The flat-band estimate of :func:`voc_estimate` with a bulk lifetime table: its recombination term
    q·ni²·H/(τ(Γ)·(n0 + p0 + Γ)) replaces the SRH and Auger terms for ``kind == "total"`` and is added to them for
    ``"extrinsic"``. Used where the start of PC3D's estimate (which ignores the table) does not lead to a solution."""
    from .state import function_gamma
    from .srh import tau_from_table
    gamma, voc = 0.0, 0.0
    g_min = float(table[0][0])
    for _ in range(5):
        g = max(gamma, g_min)
        j_tab = Q * eq.ni ** 2 * height / (float(tau_from_table(table, g)) * (eq.n0 + eq.p0 + g))
        if kind == "total":
            j0 = j01_sum + j_tab
        else:
            j0 = (j01_sum + Q * eq.ni ** 2 * height / ((eq.n0 + gamma) * tau_p + (eq.p0 + gamma) * tau_n)
                  + Q * eq.ni ** 2 * height * ca * (eq.n0 + eq.p0 + 2 * gamma) + j_tab)
        voc = eq.vt * math.log(1 + Q * g_tot / j0)
        gamma = function_gamma(voc, 0.0, eq)
    return voc


@dataclass
class LightIV:
    """Result of an I–V sweep of any type (the name is historical). Mirrors PC3D's Data!A4:C54 and Dashboard cells.

    For a light I–V, ``table[0]`` is the refined maximum-power point, ``table[1]`` the V = 0 point and
    ``table[2:]`` the sweep; other types fill the rows described in their functions. Quantities a type does not
    produce are None.
    """
    table: list                      #: 51 rows of (V, J, P): terminal voltage (V), current density (A/cm²), power (W/cm²)
    isc: float | None                #: short-circuit current density Jsc, A/cm² (linear interpolation to V = 0)
    voc: float | None                #: open-circuit voltage from the table, V (parabolic interpolation of J = 0)
    pmax: float | None               #: maximum power density, W/cm²
    ff: float | None                 #: fill factor Pmax/(Voc·Jsc), fraction
    efficiency: float | None         #: Pmax / incident power, %
    illumination_power: float        #: incident power, W/cm²
    voc_mode: float                  #: Voc from the open-circuit solve that sets the sweep (or the starting estimate), V
    solutions: list = field(default_factory=list)   #: every solver result, in the order solved
    written: list = field(default_factory=lambda: [False] * N_ROWS)   #: rows whose voltage cell PC3D fills (read by the fit)
    kind: str = "Light IV"           #: "Light IV", "Dark IV", "Pseudo IV" or "SunsVoc"

    @property
    def fit_rows(self):
        """(V, J) of the rows the two-diode fit reads (those marked in ``written``)."""
        return [(r[0], r[1]) for r, w in zip(self.table, self.written) if w]


def _ok(sol):
    return getattr(sol, "converged", True)


def _serial(solve):
    return lambda points: [solve(*p) for p in points]


def _contact_point(solve, v):
    """One contact-mode solve for the recovery; (solution, usable). A solve that diverges counts as not usable."""
    from .robust import SolveError
    try:
        s = solve(v, False)
    except SolveError:
        return None, False
    return s, bool(_ok(s) and math.isfinite(s.j_terminal))


def extend_to_voc(solve, v_good, j_good, rs):
    """Contact-mode search for the open-circuit voltage above the top of a sweep that still delivers current.

    ``v_good``, ``j_good``: the highest solved contact voltage and its current (A/cm², > 0). The voltage is stepped up
    (EXT_STEP, growing by EXT_GROWTH) until the current changes sign; if a solve fails first, the gap to the failed
    voltage is bisected for a sign change; the bracket is then refined by false position. Returns
    (points, solutions), points = [(V terminal, J, P)] sorted by voltage, empty if no sign change was reached."""
    pts, sols = [], []
    lo_v, lo_j, hi = v_good, j_good, None
    fail_v, step = None, EXT_STEP
    for _ in range(EXT_MAX_STEPS):
        v = lo_v + step
        if v >= V_LIMIT:
            fail_v = v
            break
        s, ok = _contact_point(solve, v)
        if s is not None:
            sols.append(s)
        if not ok:
            fail_v = v
            break
        pts.append((v, s.j_terminal))
        if s.j_terminal <= 0:
            hi = (v, s.j_terminal)
            break
        lo_v, lo_j = v, s.j_terminal
        step *= EXT_GROWTH
    if hi is None and fail_v is not None:
        for _ in range(6):                                    # a sign change may sit below the failing voltage
            v = 0.5 * (lo_v + fail_v)
            s, ok = _contact_point(solve, v)
            if s is not None:
                sols.append(s)
            if not ok:
                fail_v = v
                continue
            pts.append((v, s.j_terminal))
            if s.j_terminal <= 0:
                hi = (v, s.j_terminal)
                break
            lo_v, lo_j = v, s.j_terminal
    if hi is None:
        return [], sols
    for _ in range(EXT_REFINE):
        v0, j0 = lo_v, lo_j
        v1, j1 = hi
        f = j0 / (j0 - j1)
        v = v0 + (v1 - v0) * min(max(f, 0.1), 0.9)
        s, ok = _contact_point(solve, v)
        if s is not None:
            sols.append(s)
        if not ok:
            break
        pts.append((v, s.j_terminal))
        if s.j_terminal <= 0:
            hi = (v, s.j_terminal)
        else:
            lo_v, lo_j = v, s.j_terminal
    pts.sort()
    return [(v - j * rs, j, j * (v - j * rs)) for v, j in pts], sols


def light_iv(solve, g_tot, voc_guess, n_increments, rs, illumination_power, solve_many=None, on_failure=None):
    """PC3D's MacroLightIV.  solve(V, open_circuit) -> Solution1D with j_terminal. ``solve_many(points)``, if given,
    solves a list of (V, open_circuit) at once and returns the results in order (the short-circuit
    solve and the sweep are independent of each other).

    Recovery (acts only where the scan would otherwise return no open-circuit voltage): an open-circuit solve whose
    voltage is not usable (not finite, not between 0 and :data:`picaflor.robust.V_LIMIT`) is replaced by the starting estimate
    as the top of the sweep; a sweep whose top point still delivers current is extended in contact mode until the
    current changes sign (:func:`extend_to_voc`). ``on_failure(reason)``, if given, is called when no open-circuit voltage
    is found even so; it may raise a sentence for the caller.
    [VBA: ScanMacros.MacroLightIV]"""
    solve_many = solve_many or _serial(solve)
    table = [[0.0, 0.0, 0.0] for _ in range(N_ROWS)]
    sols = []
    oc = solve(voc_guess, True)
    sols.append(oc)
    voc_mode = oc.voc_contacts
    if not usable_voc(voc_mode) and usable_voc(voc_guess):    # recovery: the open-circuit solve left the physical range
        voc_mode = voc_guess
    c = (1 - 3 / n_increments) / math.log(n_increments) if n_increments > 1 else 0.0

    def terminal(sol, v):
        j = sol.j_terminal
        vt = v - j * rs
        return [vt, j, j * vt]

    written = [False] * N_ROWS
    for i in range(1, n_increments + 2):          # dataIV(2..n+2, 1) are written before the sweep
        written[i] = True
    for i in range(1, n_increments + 1):
        table[i + 1][0] = voc_mode * (1 + c * math.log(i / n_increments))
    sweep = [voc_mode * (1 + c * math.log(i / n_increments)) for i in range(1, n_increments + 1)]
    res = solve_many([(0.0, False)] + [(v, False) for v in sweep])
    sc = res[0]
    sols.append(sc)
    if _ok(sc):
        table[1] = terminal(sc, 0.0)
    for i in range(1, n_increments + 1):
        v = sweep[i - 1]
        s = res[i]
        sols.append(s)
        if _ok(s):
            table[i + 1] = terminal(s, v)
    ok_voc, voc = find_voc(table)
    ok_isc, isc = find_isc(table)
    failed_rows = any(not _ok(s) for s in res[1:])

    def consistent(v):
        """A Voc read across sweep points that did not converge is checked by one contact solve at that voltage."""
        s, usable = _contact_point(solve, v)
        return usable and abs(s.j_terminal) <= CHECK_FRACTION * abs(isc)

    if ok_voc and ok_isc and failed_rows and not consistent(voc):
        ok_voc = False                                   # the crossing was interpolated across missing points
    if not ok_voc and ok_isc:                            # recovery: the sweep stops below the open-circuit voltage
        top = max((i for i in range(2, n_increments + 2) if written[i] and table[i][1] > 0), key=lambda i: table[i][0],
                  default=None)
        if top is not None:
            v_top = table[top][0] + table[top][1] * rs
            extra, more = extend_to_voc(solve, v_top, table[top][1], rs)
            sols.extend(more)
            for k, row in enumerate(extra):
                if n_increments + 2 + k >= N_ROWS:
                    break
                table[n_increments + 2 + k] = list(row)
                written[n_increments + 2 + k] = True
            ok_voc, voc = find_voc(table)
            if ok_voc and failed_rows and not consistent(voc):
                ok_voc = False
        if not ok_voc and on_failure is not None:
            on_failure("voltage at zero current")
    found, vmax, imax, pmax = find_pmax(table)
    ff = eff = None
    if found:
        v = vmax + imax * rs
        s = solve(v, False)
        sols.append(s)
        if _ok(s):
            table[0] = terminal(s, v)
            written[0] = True
        pmax = table[0][2]
        if ok_voc and ok_isc and voc > 0 and isc > 0:
            ff = pmax / (voc * isc)
        if illumination_power > 0:
            eff = 100 * pmax / illumination_power
    return LightIV(table=table, isc=isc if ok_isc else None, voc=voc if ok_voc else None,
                   pmax=pmax if found else None, ff=ff, efficiency=eff,
                   illumination_power=illumination_power, voc_mode=voc_mode, solutions=sols, written=written)


def dark_iv(solve, n_increments, max_voltage, rs, solve_many=None):
    """[VBA: ScanMacros.MacroDarkIV] solve(V) -> dark contact-mode solution. Rows i+2 hold (terminal V, abs(J)).
    ``solve_many([(V,), ...])``: the independent solves at once."""
    solve_many = solve_many or _serial(solve)
    table = [[0.0, 0.0, 0.0] for _ in range(N_ROWS)]
    written = [False] * N_ROWS
    c = (1 - 2 / n_increments) / math.log(n_increments) if n_increments > 1 else 0.0
    table[n_increments + 1][0] = max_voltage
    written[n_increments + 1] = True
    sols = []
    vs = [max_voltage * (1 + c * math.log(i / n_increments)) for i in range(1, n_increments + 1)]
    res = solve_many([(v,) for v in vs])
    for i in range(1, n_increments + 1):
        v = vs[i - 1]
        s = res[i - 1]
        sols.append(s)
        if _ok(s):
            j = s.j_terminal
            table[i + 1][0] = v - j * rs
            table[i + 1][1] = abs(j)
            written[i + 1] = True
    if not _ok(res[-1]):                                   # the preset last row has no current: it is not a point
        table[n_increments + 1][0] = 0.0
        written[n_increments + 1] = False
    return LightIV(table=table, isc=None, voc=None, pmax=None, ff=None, efficiency=None, illumination_power=0.0,
                   voc_mode=0.0, solutions=sols, written=written, kind="Dark IV")


def pseudo_iv(solve, gen, g_tot, voc_guess, n_increments, vt, illumination_power, solve_many=None):
    """[VBA: ScanMacros.MacroPseudoIV] solve(V, gen, g_tot) -> open-circuit solution with voc_contacts.
    Each point is a Voc-mode solve at a fraction of the generation; J = Jsc·(1 − suns). ``solve_many``: the
    independent sweep solves at once."""
    solve_many = solve_many or _serial(solve)
    table = [[0.0, 0.0, 0.0] for _ in range(N_ROWS)]
    written = [False] * N_ROWS
    jsc = Q * g_tot
    voc = voc_guess
    jo1 = jsc / (math.exp(voc / vt) - 1)
    n = n_increments
    table[1] = [0.0, Q * g_tot, 0.0]
    written[1] = True
    table[n + 1][0] = voc
    written[n + 1] = True
    sols = []
    g_now = g_tot
    pts = []
    for i in range(1, n + 1):
        suns = math.exp(-5 * math.sqrt(n) * ((n - i) / n) ** 2)
        pts.append((suns, suns * g_tot, vt * math.log(1 + jsc * suns / jo1)))
    res = solve_many([(v0, gen * su, gn) for su, gn, v0 in pts])
    for i in range(1, n + 1):
        suns, g_now, voc = pts[i - 1]
        s = res[i - 1]
        sols.append(s)
        if _ok(s):
            voc = s.voc_contacts
            table[i + 1] = [voc, jsc - jsc * suns, voc * (jsc - jsc * suns)]
            written[i + 1] = True
    ok_voc, v = find_voc(table)
    if ok_voc:
        voc = v
    ok_isc, isc = find_isc(table)
    found, vmax, imax, pmax = find_pmax(table)
    ff = eff = None
    if found:
        s = solve(vmax, gen * ((isc - imax) / isc), g_now)
        sols.append(s)
        if voc > 0 and isc > 0:
            ff = pmax / (voc * isc)
        if _ok(s):
            vmax = s.voc_contacts
            pmax = vmax * imax
            table[0] = [vmax, imax, pmax]
            written[0] = True
        if voc > 0 and isc > 0:
            ff = pmax / (voc * isc)
        if illumination_power > 0:
            eff = 100 * pmax / illumination_power
    return LightIV(table=table, isc=isc if ok_isc else None, voc=voc if ok_voc else None,
                   pmax=pmax if found else None, ff=ff, efficiency=eff, illumination_power=illumination_power,
                   voc_mode=voc_guess, solutions=sols, written=written, kind="Pseudo IV")


def suns_voc(solve, gen, g_tot, voc_guess, n_increments, vt, solve_many=None):
    """[VBA: ScanMacros.MacroSunsVoc] rows i+1 hold (Voc, Jsc·suns), suns = exp(−10 (n−i)/n). ``solve_many``: the
    independent solves at once."""
    solve_many = solve_many or _serial(solve)
    table = [[0.0, 0.0, 0.0] for _ in range(N_ROWS)]
    written = [False] * N_ROWS
    jsc = Q * g_tot
    voc = voc_guess
    jo1 = jsc / (math.exp(voc / vt) - 1)
    n = n_increments
    table[n][0] = voc
    written[n] = True
    sols = []
    pts = []
    for i in range(1, n + 1):
        suns = math.exp(-10 * (n - i) / n)
        pts.append((suns, vt * math.log(1 + jsc * suns / jo1)))
    res = solve_many([(v0, gen * su, su * g_tot) for su, v0 in pts])
    for i in range(1, n + 1):
        suns, voc = pts[i - 1]
        s = res[i - 1]
        sols.append(s)
        if _ok(s):
            table[i][0] = s.voc_contacts
            table[i][1] = jsc * suns
            written[i] = True
    return LightIV(table=table, isc=None, voc=None, pmax=None, ff=None, efficiency=None, illumination_power=0.0,
                   voc_mode=voc_guess, solutions=sols, written=written, kind="SunsVoc")

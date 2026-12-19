"""PC3D's two-diode circuit model fitted to the I–V table (Models sheet, "CIRCUIT MODEL").

Ports Calculations.TwoDiodeModel, Functions.TwoDiodeFit, Functions.TwoDiodePmax, Functions.TwoDiodeVoc and
FileHandling.UpdateCircuitModel. The fit reads the I–V table as PC3D re-reads Data!A4:C54: every row whose voltage
cell is not empty takes part, and an empty current cell counts as 0.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np

from .iv import parabolic_fit

#: UpdateCircuitModel: (bIncludeJL, bIncludeGsh, bIncludeRs) for each I–V type
IV_TYPES = {"Light IV": (True, True, True), "Dark IV": (False, True, True),
            "Pseudo IV": (True, True, False), "SunsVoc": (False, True, False)}


@dataclass
class CircuitModel:
    """The Models sheet cells B18:I20 (same units). None where PC3D writes an empty cell."""
    jl: float                 #: A/cm2   (B18)
    jo1: float                #: fA/cm2  (B19)
    jo2: float                #: nA/cm2  (B20)
    gsh: float                #: mS/cm2  (E18)
    rs: float                 #: ohm cm2 (E19)
    temperature: float        #: deg C   (E20)
    rms: Optional[float]      #: A/cm2   (I18), only with JL in the fit
    pmax: Optional[float]     #: W/cm2   (I19), only if JL > 0
    voc: Optional[float]      #: V       (I20), only if JL > 0


def two_diode_fit(rows, include_jl, include_gsh, rs, vt, state):
    """[VBA: Functions.TwoDiodeFit] rows: (V, J) with J = 0 for an empty current cell.
    state = [JL, Jo1, Jo2, Gsh] (A/cm2, S/cm2), updated in place as the ByRef arguments are.
    Returns the RMS error (0 if fewer than 5 points)."""
    x = [0.0] * 9
    y = [0.0] * 4
    n = 0
    for v, j in rows:
        ji = j if include_jl else -j
        vj = v + ji * rs
        n += 1
        if not include_jl and ji == 0.0:
            raise ValueError(f"The dark current at {v:.4g} V is zero, so the fit weighted by 1/J\u00b2 cannot use that row. "
                             "Remove the row or give it a current.")
        w = 1.0 if include_jl else 1 / ji ** 2
        e1 = math.exp(vj / vt) - 1
        e2 = math.exp(vj / (2 * vt)) - 1
        x[0] += w
        x[1] += w * e1
        x[2] += w * e2
        x[3] += w * vj
        x[4] += w * e1 ** 2
        x[5] += w * (e2 * e1)
        x[6] += w * vj * e1
        x[7] += w * vj * e2
        x[8] += w * vj ** 2
        y[0] += w * ji
        y[1] += w * ji * e1
        y[2] += w * ji * e2
        y[3] += w * ji * vj
    if n < 5:
        return 0.0
    if include_jl and include_gsh:
        m = [[-x[0], x[1], x[2], x[3]], [-x[1], x[4], x[5], x[6]], [-x[2], x[5], x[1], x[7]], [-x[3], x[6], x[7], x[8]]]
        f = np.linalg.inv(np.array(m)) @ np.array([-y[0], -y[1], -y[2], -y[3]])
        state[:] = [f[0], f[1], f[2], f[3]]
    elif include_jl:
        m = [[-x[0], x[1], x[2]], [-x[1], x[4], x[5]], [-x[2], x[5], x[1]]]
        f = np.linalg.inv(np.array(m)) @ np.array([-y[0], -y[1], -y[2]])
        state[:] = [f[0], f[1], f[2], 0.0]
    elif include_gsh:
        m = [[x[4], x[5], x[6]], [x[5], x[1], x[7]], [x[6], x[7], x[8]]]
        f = np.linalg.inv(np.array(m)) @ np.array([-y[1], -y[2], -y[3]])
        state[:] = [0.0, f[0], f[1], f[2]]
    else:
        m = [[x[4], x[5]], [x[5], x[1]]]
        f = np.linalg.inv(np.array(m)) @ np.array([-y[1], -y[2]])
        state[:] = [0.0, f[0], f[1], 0.0]
    jl, jo1, jo2, gsh = (float(v) for v in state)
    sse = 0.0
    for v, j in rows:
        ji = j if include_jl else -j
        vj = v + ji * rs
        w = 1.0 if include_jl else 1 / ji ** 2
        sse += w * (ji - (jl - jo1 * (math.exp(vj / vt) - 1) - jo2 * (math.exp(vj / (2 * vt)) - 1) - gsh * vj)) ** 2
    return math.sqrt(sse / x[0])


def two_diode_pmax(jl, jo1, jo2, gsh, rs, vt):
    """[VBA: Functions.TwoDiodePmax]"""
    if jl <= 0 or jo1 <= 0:
        return 0.0
    vj = 0.0
    vm = vmid = vp = 0.0
    pm = pmid = pp = 0.0
    limit = vt * math.log(jl / jo1)
    while True:
        vj = vj + 0.01
        rj = jl - (jo1 * (math.exp(vj / vt) - 1) + jo2 * (math.exp(vj / (2 * vt)) - 1) + gsh * vj)
        rv = vj - rj * rs
        vm, vmid, vp = vmid, vp, rv
        pm, pmid, pp = pmid, pp, rv * rj
        if vj > limit or (pm > 0 and pp < pmid):
            break
    if pm > 0 and pp < pmid:
        ok, a, b, c = parabolic_fit(pm / vm ** 2, pmid / vmid ** 2, pp / vp ** 2, pm, pmid, pp)
        if ok:
            return c - b ** 2 / (4 * a)
    return 0.0


def two_diode_voc(jl, jo1, jo2, gsh, vt):
    """[VBA: Functions.TwoDiodeVoc]"""
    if jl <= 0 or jo1 <= 0:
        return 0.0
    rv = 0.0
    vm = vmid = vp = 0.0
    jm = jmid = jp = 0.0
    limit = vt * math.log(jl / jo1)
    while True:
        rv = rv + 0.01
        rj = jl - (jo1 * (math.exp(rv / vt) - 1) + jo2 * (math.exp(rv / (2 * vt)) - 1) + gsh * rv)
        vm, vmid, vp = vmid, vp, rv
        jm, jmid, jp = jmid, jp, rj
        if rv > limit or jp < 0:
            break
    ok, a, b, c = parabolic_fit(vm, vmid, vp, jm, jmid, jp)
    if ok:
        return (-b - math.sqrt(b ** 2 - 4 * a * c)) / (2 * a)
    return 0.0


def two_diode_model(rows, include_jl, include_gsh, include_rs, vt, temperature_c=None):
    """[VBA: Calculations.TwoDiodeModel], including the recursive refit without Gsh when Gsh < 0.
    rows: (V, J) of every I–V row whose voltage cell is not empty (J = 0 for an empty current cell)."""
    from .units import VT300
    rows = [(float(v), 0.0 if j is None else float(j)) for v, j in rows]
    rm = rmid = rp = rs = 0.0
    em = emid = ep = 0.0
    state = [0.0, 0.0, 0.0, 0.0]
    while True:
        err = two_diode_fit(rows, include_jl, include_gsh, rs, vt, state)
        rm, rmid, rp = rmid, rp, rs
        em, emid, ep = emid, ep, err
        if (em > 0 and ep > emid) or not include_rs:
            break
        rs = rs + 0.02
        if not rs < 10:
            break
    if rs > 10:
        rs = 10.0
    if include_rs and rp > rmid > rm:
        ok, a, b, c = parabolic_fit(rm, rmid, rp, em, emid, ep)
        rs = -b / (2 * a) if ok else 0.0
        err = two_diode_fit(rows, include_jl, include_gsh, rs, vt, state)
    jl, jo1, jo2, gsh = (float(v) for v in state)
    t = (vt / VT300) * 300 - 273.15 if temperature_c is None else temperature_c
    out = CircuitModel(jl=jl, jo1=jo1 * 1e15, jo2=jo2 * 1e9, gsh=gsh * 1000.0, rs=rs, temperature=t,
                       rms=err if include_jl else None,
                       pmax=two_diode_pmax(jl, jo1, jo2, gsh, rs, vt) if jl > 0 else None,
                       voc=two_diode_voc(jl, jo1, jo2, gsh, vt) if jl > 0 else None)
    if gsh < 0:
        return two_diode_model(rows, include_jl, False, include_rs, vt, temperature_c)
    return out


def circuit_model(iv_type: str, rows, vt):
    """[VBA: FileHandling.UpdateCircuitModel]"""
    return two_diode_model(rows, *IV_TYPES[iv_type], vt)


def table_rows(table: Sequence, written: Sequence[bool]):
    """(V, J) rows of an I–V table for the fit: rows whose voltage cell PC3D has written."""
    return [(r[0], r[1]) for r, w in zip(table, written) if w]

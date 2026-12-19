"""Current loss analysis along the light I-V (Gate G13).

The engine's :func:`picaflor.analysis.current_losses` balances the *last* solve of a simulation. The light I-V makes many
solves, so a recorder around ``Simulation.solve`` takes the balance after each converged solve with the device
illumination, while the solver still holds that solve's state (the engine's own check ``result.r_tot == solver.r_tot``).
Points the recorder did not see (several workers, points repaired by Newton continuation) are solved once more,
serially, after the scan. Nothing of the engine is changed and the light I-V itself is untouched.
"""
from __future__ import annotations

import numpy as np

#: recombination terms of the stack, bottom to top (above the J-V curve): key, label
REC_TERMS = (("bulk", "Bulk recombination"), ("front_skin", "Front surface recombination"),
             ("front_shunt", "Front shunt"), ("rear_skin", "Rear surface recombination"),
             ("rear_shunt", "Rear shunt"), ("contact_minority", "Contact (minority path)"))
#: optical terms, bottom to top (above J_generation)
OPT_TERMS = (("escape_rear", "Escape through the rear"), ("R_ext_rear", "Reflection at the rear"),
             ("escape_front", "Escape through the front"), ("R_ext_front", "Reflection and shading at the front"),
             ("other_optical", "Truncations of the optics"))
#: photons of longer wavelength are booked apart as one loss (what is not absorbed of them: silicon hardly uses them;
#: the weak absorption there stays in the generation); Quokka3's "usable illumination" cut-off for silicon
CUTOFF_NM = 1200.0
#: the open-circuit solve leaves a terminal current; above this fraction of the generation current the result carries a
#: warning (Sebastian, 12 Nov 2026: 2e-4; Gate G15a)
OC_TOLERANCE = 2e-4


def open_circuit_check(points, j_generation, tol=None):
    """(ratio, sentence) of the open-circuit point of ``points``: the signed ratio J_terminal / J_generation and, only when its
    absolute value exceeds the tolerance, a sentence saying so (else None); (None, None) without an open-circuit point."""
    tol = OC_TOLERANCE if tol is None else tol
    oc = [p for p in points if p.get("open_circuit")]
    if not oc or not j_generation:
        return None, None
    ratio = float(oc[0]["j"]) / float(j_generation)
    if abs(ratio) > tol:
        return ratio, ("the open-circuit solve left a terminal current of %.2e of the generation current, more than the tolerance %.0e; "
                       "the loss analysis at that point is slightly out of balance" % (ratio, tol))
    return ratio, None


def _beyond_cutoff(sim, cutoff=CUTOFF_NM):
    """The engine's optical balance (as ``analysis._spectrum_balance`` sums it) of the spectrum rows with a wavelength
    above the cut-off only, in cm⁻² s⁻¹. The loop is that of the engine; the test sums both parts against the engine."""
    from picaflor.lambertian import MAX_PASSES, SMALL_DELTA
    import numpy as np
    d = sim.dev
    il = d.illumination
    keys = ("incident", "R_ext_front", "R_ext_rear", "escape_front", "escape_rear", "A", "in_flight", "dropped")
    tot = dict.fromkeys(keys, 0.0)
    sp = d.spectrum
    n_max = int(np.argmax(sp[:, 0]))
    fs, rs = il.front_suns, il.rear_suns
    for n in range(0, n_max + 1):
        lam, power, alpha, filt = sp[n]
        if not lam > cutoff:
            continue
        fp = 0.01 * filt * fs * power / 10000
        rp = rs * power / 10000
        o = sim.optics.calculate_rat(lam, alpha, fp, rp, sim.front_illum, sim.rear_illum)
        if not alpha * d.height * MAX_PASSES > SMALL_DELTA:
            o = dict(o, dropped=o["dropped"] + o["A"], A=0.0)
        for k in keys:
            tot[k] += o[k]
    return tot


def fca_parts(sim, cutoff=CUTOFF_NM):
    """(all wavelengths, wavelengths above the cut-off) of the photon flux absorbed by free carriers, cm⁻² s⁻¹: ``A_fca`` of
    the engine's optical balance summed over the spectrum rows as the engine sums its other terms; (0, 0) when the device
    has no free-carrier absorption."""
    import numpy as np
    d = sim.dev
    if d.physics.fca_model == "none":
        return 0.0, 0.0
    il = d.illumination
    sp = d.spectrum
    n_max = int(np.argmax(sp[:, 0]))
    fs, rs = il.front_suns, il.rear_suns
    tot = beyond = 0.0
    for n in range(0, n_max + 1):
        lam, power, alpha, filt = sp[n]
        o = sim.optics.calculate_rat(lam, alpha, 0.01 * filt * fs * power / 10000, rs * power / 10000, sim.front_illum, sim.rear_illum)
        a = float(o.get("A_fca", 0.0))
        tot += a
        if lam > cutoff:
            beyond += a
    return tot, beyond


class Recorder:
    """Context manager: ``with Recorder(sim) as rec:`` stores the recombination split of every solve made with the
    device illumination; ``rec.optical`` is the engine's optical balance (or None with ``rec.error`` set)."""

    def __init__(self, sim):
        self.sim = sim
        self.rows = {}               # id(result) -> (result, split)
        self.optical = None
        self.beyond = None
        self.fca = (0.0, 0.0)        # free-carrier absorption: (all wavelengths, above the cut-off), A/cm²
        self.error = None

    def __enter__(self):
        sim = self.sim
        self._base = type(sim).solve.__get__(sim)
        self._installed = False
        if getattr(sim.numerics, "workers", 1) <= 1:       # with several workers the simulation is pickled: no wrapper
            def solve(voltage, open_circuit=False, gen=None, g_tot=None, *rest, **kw):
                # the engine's solve may take more arguments (``recover``); they are passed on unchanged
                res = self._base(voltage, open_circuit, gen, g_tot, *rest, **kw)
                if gen is None and g_tot is None:
                    self._take(res)
                return res
            sim.solve = solve
            self._installed = True
        return self

    def __exit__(self, *exc):
        if self._installed:
            self.sim.__dict__.pop("solve", None)
        return False

    def solve_again(self, voltage, open_circuit):
        """One more solve with the device illumination, recorded (used for the points the wrapper did not see)."""
        res = self._base(voltage, open_circuit)
        self._take(res)
        return res

    def _take(self, res):
        sim = self.sim
        try:
            if not getattr(res, "converged", False) or getattr(res, "r_tot", None) != sim.solver.r_tot:
                return
            from picaflor import analysis
            if self.optical is None and self.error is None:
                try:
                    full = analysis.current_losses(sim, res)
                    self.optical = {k: float(v) for k, v in full.items()}
                    from picaflor.units import Q
                    self.beyond = {k: Q * float(v) for k, v in _beyond_cutoff(sim).items()}
                    self.fca = tuple(Q * v for v in fca_parts(sim))
                except ValueError as e:                  # user generation, monochromatic light, buried point source
                    self.error = str(e)
            split = analysis.recombination_split(sim)
            self.rows[id(res)] = (res, {k: float(v) for k, v in split.items()})
        except Exception:                                # noqa: BLE001 - the bookkeeping must never break a run
            return


def _term(split, key):
    return float(split.get(key, 0.0))


def follow_loss_data(sim, scan, dn_of, numerics):
    """The current loss analysis of a light I–V solved with the free carriers following the solved densities (Gate G48).
    Each point's generation was computed with its own mean excess density (``dn_of(solution)``); the analysis of that
    point is the engine's for the device with ``Physics.fca_dn`` fixed at that density, solved again at the same voltage.
    The points carry their own optical bands and generation; ``optical`` is that of the first point (short circuit)."""
    from dataclasses import replace
    from picaflor.simulate import Simulation
    rs = float(sim.dev.series_r)
    pts, missing, first, base_out = [], 0, None, None
    for sol in scan.solutions:
        if not getattr(sol, "converged", False):
            continue
        dn = dn_of(sol)
        if dn is None:
            missing += 1
            continue
        dev = replace(sim.dev, physics=replace(sim.dev.physics, fca_dn=float(dn)).check())
        s = Simulation(dev, numerics=numerics)
        with Recorder(s) as rec:
            res = rec.solve_again(float(sol.voltage), bool(sol.open_circuit))
        hit = rec.rows.get(id(res))
        if rec.error is not None:
            return {"error": rec.error}
        if hit is None or rec.optical is None:
            missing += 1
            continue
        one = current_loss_data(s, _Single(res), rec)
        if "error" in one:
            missing += 1
            continue
        row = dict(one["points"][0])
        row.update(one["optical"])
        row["j_generation"] = one["j_generation"]
        row["j_ideal"] = one["j_ideal"]                       # the free carriers' absorption beyond the cut-off follows dn too
        row["j_beyond_cutoff"] = one["j_beyond_cutoff"]
        row["dn"] = float(dn)
        row["j_followed"] = float(sol.j_terminal)
        pts.append(row)
        if first is None:
            first, base_out = row, one
    if base_out is None:
        return {"error": "No balanced point could be recorded."}
    pts.sort(key=lambda r: r["v"])
    out = dict(base_out)
    out["points"] = pts
    out["optical"] = {k: pts[0][k] for k in base_out["optical"]}
    out["j_generation"] = pts[0]["j_generation"]
    out["j_ideal"], out["j_beyond_cutoff"] = pts[0]["j_ideal"], pts[0]["j_beyond_cutoff"]
    out["follow"] = True
    out["unrecorded"] = missing
    oc = [p for p in pts if p.get("open_circuit")]
    ratio, sentence = open_circuit_check(pts, oc[0]["j_generation"] if oc else None)
    out["open_circuit_residual"] = ratio
    out.pop("warning", None)
    if sentence:
        out["warning"] = sentence
    return out


class _Single:
    """A scan of one solution, for :func:`current_loss_data`."""

    def __init__(self, res):
        self.solutions = [res]


def current_loss_data(sim, scan, rec):
    """The ``current_losses`` entry of a light I-V result (A/cm²), or ``{"error": sentence}``/None when the engine cannot
    balance the case. Solves once more the contact-mode and open-circuit points the recorder did not see."""
    if rec.error is not None:
        return {"error": rec.error}
    rs = float(sim.dev.series_r)
    pts, missing = [], 0
    for sol in scan.solutions:
        if not getattr(sol, "converged", False):
            continue
        hit = rec.rows.get(id(sol))
        if hit is None:
            try:
                again = rec.solve_again(float(sol.voltage), bool(sol.open_circuit))
            except Exception:                                                     # noqa: BLE001
                missing += 1
                continue
            hit = rec.rows.get(id(again))
            if hit is None or abs(float(again.j_terminal) - float(sol.j_terminal)) > 1e-9 * max(1e-12, abs(float(sol.j_terminal))) + 1e-12:
                missing += 1
                continue
            sol = again
        res, split = hit
        j = float(res.j_terminal)
        v = float(res.voc_contacts) if res.open_circuit else float(res.voltage) - j * rs
        row = {"v": v, "v_contact": float(res.voltage), "j": j, "open_circuit": bool(res.open_circuit)}
        for k, _ in REC_TERMS:
            row[k] = _term(split, k)
        pts.append(row)
    if rec.optical is None or not pts:
        return {"error": "No balanced point could be recorded."}
    o, b = rec.optical, rec.beyond
    fca_all, fca_beyond = rec.fca
    # free-carrier absorption: the engine books it itself since 4 Dec 2026 (key "fca", taken out of its "unbooked"); the
    # sum of this module is then used only for the part above the cut-off wavelength. An engine before that date left the
    # absorption in "unbooked", and it is taken out here
    if "fca" in o:
        fca_all, booked = float(o["fca"]), 0.0
    else:
        booked = fca_all
    other = (float(o.get("in_flight", 0.0)) - b["in_flight"]) + (float(o.get("dropped", 0.0)) - b["dropped"]) + float(o.get("unbooked", 0.0)) - booked
    optical = {"escape_rear": o["escape_rear"] - b["escape_rear"], "R_ext_rear": o["R_ext_rear"] - b["R_ext_rear"],
               "escape_front": o["escape_front"] - b["escape_front"], "R_ext_front": o["R_ext_front"] - b["R_ext_front"],
               "other_optical": other}
    pts.sort(key=lambda r: r["v"])
    b_lost = sum(b[k] for k in ("R_ext_front", "R_ext_rear", "escape_front", "escape_rear", "in_flight", "dropped")) + fca_beyond
    fca_on = sim.dev.physics.fca_model != "none"
    if fca_on:
        optical["fca"] = fca_all - fca_beyond
    out = {"j_ideal": float(o["J_ideal"]) - b_lost, "j_beyond_cutoff": b_lost, "cutoff_nm": CUTOFF_NM,
           "j_incident_total": float(o["J_ideal"]), "j_generation": float(o["J_generation"]), "optical": optical,
           "rec_terms": [k for k, _ in REC_TERMS], "opt_terms": [k for k, _ in OPT_TERMS] + (["fca"] if fca_on else []),
           "points": pts, "series_r": rs, "unrecorded": missing}
    ratio, sentence = open_circuit_check(pts, out["j_generation"])
    out["open_circuit_residual"] = ratio
    if sentence:
        out["warning"] = sentence
    return out

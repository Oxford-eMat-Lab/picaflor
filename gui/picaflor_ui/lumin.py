"""The Luminescence tab: electro- and photoluminescence of the cell of a case, as an image of the escaping photon flux
and its spectrum, from the engine's luminescence post-processing (``picaflor.luminescence``).

The steady solve is the engine's own: EL is the dark cell at a contact voltage, PL is the cell under the case's light, at open
circuit or at a contact voltage. The settings live in ``case["luminescence"]``; they do not change the results of the Run tab.
"""
from __future__ import annotations

import time

import numpy as np

from . import cases
from .cases import CaseError, build_device, fingerprint, numerics_of

RESULT_FORMAT = 1
MODES = ("el", "pl")
STATES = ("open", "voltage")
SIDES = ("front", "rear")

LUMIN_DEFAULTS = {
    "mode": "el",
    "voltage": 0.70,           # EL: contact voltage, V
    "state": "open",           # PL: "open" circuit, or held at a contact voltage
    "pl_voltage": 0.0,         # PL at a contact voltage, V
    "suns": 1.0,               # PL: the case's light times this factor
    "lam_min": 900.0,          # camera band, nm
    "lam_max": 1250.0,
    "lam_points": 12,
    "side": "front",           # the side the camera looks at
}


def luminescence_settings(case: dict) -> dict:
    raw = dict(LUMIN_DEFAULTS)
    raw.update(case.get("luminescence") or {})
    s = {}
    if raw["mode"] not in MODES:
        raise CaseError("The image must be electroluminescence or photoluminescence.")
    s["mode"] = raw["mode"]
    s["voltage"] = cases._num(raw["voltage"], "Voltage", lo=0.0, hi=1.5)
    if raw["state"] not in STATES:
        raise CaseError("The photoluminescence state must be open circuit or a contact voltage.")
    s["state"] = raw["state"]
    s["pl_voltage"] = cases._num(raw["pl_voltage"], "Voltage", lo=-1.0, hi=1.5)
    s["suns"] = cases._num(raw["suns"], "Light of the case (factor)", lo=0, hi=100, strict_lo=True)
    s["lam_min"] = cases._num(raw["lam_min"], "Shortest wavelength", lo=300, hi=1600)
    s["lam_max"] = cases._num(raw["lam_max"], "Longest wavelength", lo=300, hi=1600)
    if s["lam_max"] <= s["lam_min"]:
        raise CaseError("The longest wavelength of the band must be larger than the shortest.")
    s["lam_points"] = cases._num(raw["lam_points"], "Wavelengths in the band", lo=1, hi=60, integer=True)
    if raw["side"] not in SIDES:
        raise CaseError("The camera looks at the front or the rear.")
    s["side"] = raw["side"]
    b = raw.get("balance", False)                     # Gate G55: the engine's photon bookkeeping (in the settings only when on)
    if not isinstance(b, bool):
        raise CaseError("The photon bookkeeping is on or off.")
    if b:
        s["balance"] = True
    return s


def lumin_check(case: dict) -> dict:
    items = []
    try:
        s = luminescence_settings(case)
        dev = build_device(case)
        items.append({"ok": True, "text": "%s image of the case, from the %s, band %g to %g nm." % (
            "Electroluminescence" if s["mode"] == "el" else "Photoluminescence", "front" if s["side"] == "front" else "rear", s["lam_min"], s["lam_max"])})
        if s["mode"] == "pl" and not dev.fitted().spectrum.size:
            items.append({"ok": False, "text": "The case has no illumination spectrum."})
    except CaseError as e:
        return {"ok": False, "error": str(e), "items": [{"ok": False, "text": str(e)}]}
    return {"ok": all(i["ok"] for i in items), "items": items}


def spec() -> dict:
    return {"defaults": dict(LUMIN_DEFAULTS)}


def job_key(case: dict) -> str:
    import picaflor
    s = luminescence_settings(case)
    c = {k: v for k, v in cases.run_part(case).items() if k not in ("tasks", "name", "description")}
    return fingerprint({"c": c, "l": s, "v": picaflor.__version__, "f": RESULT_FORMAT}) + "-lum"


def prepare(case: dict) -> dict:
    chk = lumin_check(case)
    if not chk["ok"]:
        raise CaseError(" ".join(i["text"] for i in chk["items"] if not i["ok"]))
    return {"case": case}


def _wavelengths(s):
    return np.linspace(s["lam_min"], s["lam_max"], s["lam_points"])


def _contact(sim, v, gen, gt):
    """A contact-mode solve at ``v``: directly, and if that does not converge from a ladder of voltages up to ``v``, each started
    from its converged neighbour."""
    r = sim.solve(v, False, gen, gt)
    if r.converged:
        return r
    ladder = [v * k / 6 for k in range(1, 7)]
    last = None
    for r in sim.sweep(ladder, gen, gt):
        last = r
    return last if last is not None else r


def _solve(sim, s):
    """The converged solution of the state the image is made from."""
    if s["mode"] == "el":
        return _contact(sim, s["voltage"], np.zeros_like(sim.gen), 0.0), None
    gen, gt = sim.gen * s["suns"], sim.g_tot * s["suns"]
    if s["state"] == "open":
        return sim.solve(sim.solver.voc_estimate(gt), True, gen, gt), True
    return _contact(sim, s["pl_voltage"], gen, gt), False


def run_lumin(case: dict, emit=lambda *a, **k: None, run_dir=None) -> dict:
    import picaflor
    from picaflor import luminescence as L
    from picaflor.simulate import Simulation
    t0 = time.perf_counter()
    s = luminescence_settings(case)
    dev = build_device(case)
    emit("step", name="Preparing the device", state="running")
    t = time.perf_counter()
    sim = Simulation(dev, numerics=numerics_of(case))
    emit("step", name="Preparing the device", state="done", seconds=time.perf_counter() - t)
    emit("step", name="Solving the cell", state="running")
    t = time.perf_counter()
    res, oc = _solve(sim, s)
    if not res.converged:
        raise CaseError("The cell did not converge at this voltage or light. Try a lower voltage or less light.")
    emit("step", name="Solving the cell", state="done", seconds=time.perf_counter() - t)
    emit("step", name="Computing the emission", state="running")
    t = time.perf_counter()
    lams = _wavelengths(s)
    img, total, sp = L.image(sim, res, lams, side=s["side"])
    emit("step", name="Computing the emission", state="done", seconds=time.perf_counter() - t)
    img = np.asarray(img, float)
    out = {"picaflor_version": picaflor.__version__, "settings": s, "dimension": "3D" if sim.b3d else "2D",
           "x_mm": np.linspace(0, dev.width_mm, img.shape[0]).tolist(), "shape": list(img.shape),
           "image": [[None if not np.isfinite(v) else float(v) for v in row] for row in img.tolist()] if img.ndim == 2 else [None if not np.isfinite(v) else float(v) for v in img.tolist()], "total": float(total),
           "mean": float(np.mean(img)), "max": float(np.max(img)), "min": float(np.min(img)),
           "lam_nm": lams.tolist(), "spectrum": np.asarray(sp.flux, float).tolist(),
           "j_terminal": float(res.j_terminal), "voltage": float(res.voc_contacts if oc else res.voltage),
           "open_circuit": bool(oc), "p_type": bool(dev.p_type)}
    if sim.b3d:
        out["y_mm"] = np.linspace(0, dev.length_mm, img.shape[1]).tolist()
    if s.get("balance"):                              # Gate G55: luminescence.emission_balance and photon_recycling_factor
        emit("step", name="Photon bookkeeping", state="running")
        t = time.perf_counter()
        try:
            bal = L.emission_balance(sim, res, lams)
            f_pr = L.photon_recycling_factor(sim, res, lams)
        except ValueError as e:
            raise CaseError("The photon bookkeeping needs a radiative model of the silicon (Bulk tab, Radiative recombination): " + str(e)) from e
        out["balance"] = {k: float(v) for k, v in bal.items()}
        out["balance"]["recycling_factor"] = float(f_pr)
        emit("step", name="Photon bookkeeping", state="done", seconds=time.perf_counter() - t)
    out["seconds"] = time.perf_counter() - t0
    return out


def export_script(case: dict) -> str:
    s = luminescence_settings(case)
    L = cases.script_head(case)
    a = L.append
    L[0] = '"""%s of the case "%s" made in the picaflor interface (Luminescence tab)."""' % (
        "Electroluminescence" if s["mode"] == "el" else "Photoluminescence", str(case.get("name", "")).replace('"', "'"))
    a("")
    a("from picaflor import luminescence")
    a("")
    a("sim = Simulation(dev, numerics=numerics)")
    if s["mode"] == "el":
        a("res = sim.solve(%r, False, np.zeros_like(sim.gen), 0.0)" % s["voltage"])
    else:
        a("gen, gt = sim.gen * %r, sim.g_tot * %r" % (s["suns"], s["suns"]))
        if s["state"] == "open":
            a("res = sim.solve(sim.solver.voc_estimate(gt), True, gen, gt)")
        else:
            a("res = sim.solve(%r, False, gen, gt)" % s["pl_voltage"])
    a("lams = np.linspace(%r, %r, %d)" % (s["lam_min"], s["lam_max"], s["lam_points"]))
    a("img, total, sp = luminescence.image(sim, res, lams, side=%r)" % s["side"])
    a("print('total', repr(float(total)))")
    a("for l, f in zip(sp.lam, sp.flux):")
    a("    print('spectrum', repr(float(l)), repr(float(f)))")
    a("for i, v in enumerate(np.asarray(img).ravel()):")
    a("    print('image', i, repr(float(v)))")
    if s.get("balance"):                              # Gate G55
        a("bal = luminescence.emission_balance(sim, res, lams)")
        a("for k in ('R_rad', 'escaped_front', 'escaped_rear', 'reabsorbed', 'max_f_escape'):")
        a("    print('balance', k, repr(float(bal[k])))")
        a("print('recycling', repr(float(luminescence.photon_recycling_factor(sim, res, lams))))")
    return "\n".join(L) + "\n"

"""The Perovskite tab: a perovskite cell with mobile ion vacancies, solved by the engine's stack solver (``picaflor.pvk``).

Nothing here solves physics of its own. The cell is the engine's ``PVKStackDevice`` (an electron transport layer, the
perovskite and a hole transport layer), the calculation the engine's ``PVKStack.standard_result``: the state in the dark,
the stabilised current-voltage curve with the ions at rest at every voltage, its maximum power point and, with a scan rate,
a forward and a reverse scan with their figures of merit. The light is a Beer-Lambert profile or the engine's transfer
matrices with its tables of measured optical constants. The settings live in ``case["perovskite"]``; they do not change the
results of the other tabs (the Tandem tab can take this cell as its top cell).
"""
from __future__ import annotations

import copy
import math
import re
import time
import warnings

import numpy as np

from . import cases, pvk_more
from .cases import CaseError, fingerprint

RESULT_FORMAT = 1
KB_EV = 8.617333262e-5          # eV/K
Q_E = 1.602176634e-19

#: the three published parameter sets of the perovskite part of the manual (its page "Parameter sets": the parameter files
#: of ChargeTransport.jl; the first is IonMonger's default set). Lengths in nm, mobilities in cm²/(V s), densities
#: in cm⁻³, energies in eV, times in s. ``doping`` of the ETL: donors; of the HTL: acceptors. 0 for a lifetime: none.
PRESETS = {
    "tio2": {
        "label": "TiO2 / MAPbI3 / spiro-OMeTAD",
        "source": "IonMonger's default parameters (Courtier et al. 2019) as the parameter file of ChargeTransport.jl gives them",
        "temperature": 298.0,
        "etl": {"thickness": 100.0, "eps": 10.0, "ec": -4.0, "ev": -5.8, "nc": 5e19, "nv": 5e19, "doping": 1e18,
                "mu_major": 3.89, "mu_minor": 3.89, "radiative": 6.8e-11, "lifetime": 0.0},
        "absorber": {"thickness": 400.0, "eps": 24.1, "ec": -3.7, "ev": -5.4, "nc": 8.1e18, "nv": 5.8e18, "mu_n": 66.2, "mu_p": 66.2,
                     "vacancies": 1.6e19, "mu_vacancy": 3.93e-12, "ceiling": 1e21, "tau_n": 3e-9, "tau_p": 3e-7, "radiative": 3.6e-12},
        "htl": {"thickness": 200.0, "eps": 3.0, "ec": -3.4, "ev": -5.1, "nc": 5e19, "nv": 5e19, "doping": 1e18,
                "mu_major": 0.389, "mu_minor": 0.389, "radiative": 6.3e-11, "lifetime": 0.0},
        "etl_vn": 0.0, "etl_vp": 0.0, "htl_vn": 0.0, "htl_vp": 0.0, "etl_barrier": "", "htl_barrier": "",
        "light": "beer", "flux": 9.4e16, "alpha": 1.3e5, "through": "ETL", "scan_rate": 0.1,
        "optical": [["TiO2_Sarkar", 100.0], ["MAPbI3_Phillips", 400.0], ["spiro_OMeTAD_Shirayama", 200.0], ["ITO_Minenkov", 20.0]], "optical_absorber": 2},
    "pcbm": {
        "label": "PCBM / MAPbI3 / PEDOT:PSS",
        "source": "the parameter file Params_PSC_PCBM_MAPI_Pedot.jl of ChargeTransport.jl, without its interface recombination (the PCBM set of the manual)",
        "temperature": 300.0,
        "etl": {"thickness": 60.0, "eps": 3.0, "ec": -3.8, "ev": -6.2, "nc": 1e19, "nv": 1e19, "doping": 2.09e18,
                "mu_major": 1e-3, "mu_minor": 1e-3, "radiative": 6.8e-17, "lifetime": 0.0},
        "absorber": {"thickness": 300.0, "eps": 23.0, "ec": -3.8, "ev": -5.4, "nc": 1e19, "nv": 1e19, "mu_n": 20.0, "mu_p": 20.0,
                     "vacancies": 1e18, "mu_vacancy": 1e-10, "ceiling": 1e20, "tau_n": 1e-7, "tau_p": 1e-7, "radiative": 3.6e-18},
        "htl": {"thickness": 50.0, "eps": 4.0, "ec": -3.0, "ev": -5.1, "nc": 1e20, "nv": 1e20, "doping": 2.09e18,
                "mu_major": 0.1, "mu_minor": 0.1, "radiative": 6.3e-17, "lifetime": 0.0},
        "etl_vn": 0.0, "etl_vp": 0.0, "htl_vn": 0.0, "htl_vp": 0.0, "etl_barrier": "", "htl_barrier": "",
        "light": "beer", "flux": 8e16, "alpha": 1.3e5, "through": "ETL", "scan_rate": 0.04,
        "optical": [["TiO2_Sarkar", 60.0], ["MAPbI3_Phillips", 300.0], ["spiro_OMeTAD_Shirayama", 50.0], ["ITO_Minenkov", 20.0]], "optical_absorber": 2},
    "triple": {
        "label": "C60 / triple-cation perovskite / PTAA",
        "source": "the parameter file Params_PSC_C60_TripleCation_PTAA.jl of ChargeTransport.jl (its header cites Thiesbrummel et al. 2024)",
        "temperature": 300.0,
        "etl": {"thickness": 30.0, "eps": 5.0, "ec": -3.9, "ev": -5.9, "nc": 1e20, "nv": 1e20, "doping": 1e14,
                "mu_major": 1e-2, "mu_minor": 1e-2, "radiative": 0.0, "lifetime": 0.0},
        "absorber": {"thickness": 400.0, "eps": 22.0, "ec": -3.9, "ev": -5.53, "nc": 2.2e18, "nv": 2.2e18, "mu_n": 1.0, "mu_p": 1.0,
                     "vacancies": 6e16, "mu_vacancy": 1.9340863535916803e-08, "ceiling": 1e21, "tau_n": 2e-7, "tau_p": 2e-7, "radiative": 3e-11},
        "htl": {"thickness": 10.0, "eps": 3.5, "ec": -2.5, "ev": -5.5, "nc": 1e20, "nv": 1e20, "doping": 1e14,
                "mu_major": 1e-4, "mu_minor": 1e-4, "radiative": 0.0, "lifetime": 0.0},
        "etl_vn": 0.0, "etl_vp": 0.0, "htl_vn": 0.0, "htl_vp": 0.0, "etl_barrier": 0.05, "htl_barrier": 2.95,
        "light": "beer", "flux": 1.42e17, "alpha": 6.34e4, "through": "HTL", "scan_rate": 1.0,
        "optical": [["TiO2_Sarkar", 30.0], ["MAPbI3_Phillips", 400.0], ["spiro_OMeTAD_Shirayama", 10.0], ["ITO_Minenkov", 20.0]], "optical_absorber": 2},
}
#: settings that are the same in every preset
COMMON = {"statistics": "boltzmann", "glass": False, "scans": True, "step": 0.02, "v_max": "",
          # Gate G52: an external series resistance (Ω·cm²; 0: none) and the quantum efficiency (optical stack only)
          "series_r": 0.0, "eqe": False, "eqe_step": 20.0,
          # Gate G53: the stack solver's options, the losses, the measurements and the reduced model (each in the settings,
          # and so in the key, only when on or different from the engine's default)
          "model": "stack", "solver": copy.deepcopy(pvk_more.SOLVER_DEFAULTS), "losses": False,
          "measurements": copy.deepcopy(pvk_more.MEASURE_DEFAULTS), "reduced": copy.deepcopy(pvk_more.REDUCED_DEFAULTS)}
EQE_NEEDS_STACK = ("The quantum efficiency needs the optical stack as the light (the absorption at each wavelength comes from "
                   "its layers); a Beer–Lambert profile has no wavelength.")
OPTICAL_NOTE = ("The optical layers of the examples are illustrative: the tables the program has (TiO2, MAPbI3, spiro-OMeTAD) with the example's "
                "thicknesses and 20 nm of ITO behind them. PCBM, PEDOT:PSS, C60, PTAA and the triple-cation perovskite have no table, so for those "
                "examples the optical stack is a stand-in.")


def preset(name: str) -> dict:
    if name not in PRESETS:
        raise CaseError("No such example cell.")
    out = copy.deepcopy(PRESETS[name])
    out.pop("label"), out.pop("source")
    out.update(copy.deepcopy(COMMON), preset=name)
    return out


PVK_DEFAULTS = preset("tio2")
LAYER_FIELDS = (("thickness", "thickness", 0.5, 1e5), ("eps", "relative permittivity", 1.0, 1e4), ("ec", "conduction band edge", -10.0, 0.0),
                ("ev", "valence band edge", -12.0, 0.0), ("nc", "conduction band density of states", 1e14, 1e23),
                ("nv", "valence band density of states", 1e14, 1e23))
STATISTICS = ("boltzmann", "fermi-dirac")
ION2 = {"off": 0, "plus": 1, "minus": -1}      # the second mobile species of the perovskite: its charge number


def _num(v, label, lo=None, hi=None, strict_lo=False):
    return cases._num(v, label, lo=lo, hi=hi, strict_lo=strict_lo)


def _layer(raw, who, transport):
    if not isinstance(raw, dict):
        raise CaseError(f"{who}: the layer's inputs are missing.")
    s = {k: _num(raw.get(k), f"{who}, {label}", lo=lo, hi=hi) for k, label, lo, hi in LAYER_FIELDS}
    if s["ec"] <= s["ev"]:
        raise CaseError(f"{who}: the conduction band edge must lie above the valence band edge.")
    if transport:
        s["doping"] = _num(raw.get("doping"), f"{who}, doping", lo=0, hi=1e22)
        s["mu_major"] = _num(raw.get("mu_major"), f"{who}, majority-carrier mobility", lo=0, hi=1e5, strict_lo=True)
        s["mu_minor"] = _num(raw.get("mu_minor"), f"{who}, minority-carrier mobility", lo=0, hi=1e5, strict_lo=True)
        s["radiative"] = _num(raw.get("radiative"), f"{who}, radiative coefficient", lo=0, hi=1e-5)
        s["lifetime"] = _num(raw.get("lifetime"), f"{who}, minority-carrier lifetime", lo=0, hi=1e3)
    else:
        s["mu_n"] = _num(raw.get("mu_n"), f"{who}, electron mobility", lo=0, hi=1e5, strict_lo=True)
        s["mu_p"] = _num(raw.get("mu_p"), f"{who}, hole mobility", lo=0, hi=1e5, strict_lo=True)
        s["vacancies"] = _num(raw.get("vacancies"), f"{who}, vacancy density", lo=1e10, hi=1e23)
        s["mu_vacancy"] = _num(raw.get("mu_vacancy"), f"{who}, vacancy mobility", lo=0, hi=1.0, strict_lo=True)
        s["ceiling"] = _num(raw.get("ceiling"), f"{who}, largest vacancy density", lo=0, hi=1e24)
        if s["ceiling"] and s["ceiling"] <= s["vacancies"]:
            raise CaseError(f"{who}: the largest vacancy density must exceed the vacancy density (0: no ceiling).")
        s["tau_n"] = _num(raw.get("tau_n"), f"{who}, electron lifetime", lo=0, hi=1e3)
        s["tau_p"] = _num(raw.get("tau_p"), f"{who}, hole lifetime", lo=0, hi=1e3)
        s["radiative"] = _num(raw.get("radiative"), f"{who}, radiative coefficient", lo=0, hi=1e-5)
        ion2 = raw.get("ion2", "off")                # a second mobile species: in the settings only when it is on
        if ion2 not in ION2:
            raise CaseError(f"{who}: the second mobile species is none, positive or negative.")
        if ion2 != "off":
            d = {"charge": ION2[ion2], "density": _num(raw.get("ion2_density"), f"{who}, density of the second mobile species", lo=1e10, hi=1e23),
                 "mu": _num(raw.get("ion2_mu"), f"{who}, mobility of the second mobile species", lo=0, hi=1.0, strict_lo=True),
                 "ceiling": _num(raw.get("ion2_ceiling"), f"{who}, largest density of the second mobile species", lo=0, hi=1e24)}
            if d["ceiling"] and d["ceiling"] <= d["density"]:
                raise CaseError(f"{who}: the largest density of the second mobile species must exceed its density (0: no ceiling).")
            s["ion2"] = d
    return s


def material_names():
    from picaflor.pvk import materials
    return list(materials.MATERIALS)


def _optical(raw, absorber):
    names = material_names()
    if not isinstance(raw, list) or not 1 <= len(raw) <= 12:
        raise CaseError("Optical layers: give one to twelve lines, each a material and a thickness in nm.")
    out = []
    for k, r in enumerate(raw, 1):
        if not isinstance(r, (list, tuple)) or len(r) != 2 or r[0] not in names:
            raise CaseError(f"Optical layers, line {k}: choose a material of the list and give a thickness.")
        out.append((str(r[0]), _num(r[1], f"Optical layers, line {k}, thickness", lo=0.1, hi=1e7)))
    a = cases._num(absorber, "Optical layers, the line of the perovskite", lo=1, hi=len(out), integer=True)
    return tuple(out), a


def pvk_settings(case: dict) -> dict:
    """The Perovskite tab's settings of a case, checked, with the defaults for anything missing."""
    raw = copy.deepcopy(PVK_DEFAULTS)
    given = case.get("perovskite") or {}
    if not isinstance(given, dict):
        raise CaseError("The perovskite cell's inputs are not valid.")
    raw.update(given)
    s = {"temperature": _num(raw["temperature"], "Temperature", lo=150, hi=450),
         "etl": _layer(raw["etl"], "Electron transport layer", True),
         "absorber": _layer(raw["absorber"], "Perovskite", False),
         "htl": _layer(raw["htl"], "Hole transport layer", True)}
    for k, label in (("etl_vn", "Electron velocity at the ETL interface"), ("etl_vp", "Hole velocity at the ETL interface"),
                     ("htl_vn", "Electron velocity at the HTL interface"), ("htl_vp", "Hole velocity at the HTL interface")):
        s[k] = _num(raw[k], label, lo=0, hi=1e9)
    for side, who in (("etl", "ETL"), ("htl", "HTL")):
        if (s[side + "_vn"] > 0) != (s[side + "_vp"] > 0):
            raise CaseError(f"Recombination at the {who} interface needs both velocities (0 for both: none).")
        b = raw[side + "_barrier"]
        s[side + "_barrier"] = None if b in (None, "") else _num(b, f"Contact barrier at the {who}", lo=0, hi=6)
        q = raw.get(side + "_qf", "")              # Gate G57: a sheet of fixed charge (cm-2, signed); in the settings only when not 0
        if q not in (None, ""):
            q = _num(q, f"Fixed charge at the {who} interface", lo=-1e14, hi=1e14)
            if q != 0:
                s[side + "_qf"] = q
    if raw["statistics"] not in STATISTICS:
        raise CaseError("The carrier statistics are Boltzmann or Fermi-Dirac.")
    s["statistics"] = raw["statistics"]
    if raw["light"] not in ("beer", "tmm"):
        raise CaseError("The light is a Beer-Lambert profile or an optical stack.")
    s["light"] = raw["light"]
    if raw["through"] not in ("ETL", "HTL"):
        raise CaseError("The light enters through the ETL or through the HTL.")
    s["through"] = raw["through"]
    s["flux"] = _num(raw["flux"], "Photon flux", lo=0, hi=1e20) if s["light"] == "beer" else None
    s["alpha"] = _num(raw["alpha"], "Absorption coefficient", lo=1, hi=1e8) if s["light"] == "beer" else None
    s["optical"], s["optical_absorber"] = _optical(raw["optical"], raw["optical_absorber"])
    if s["light"] == "tmm" and abs(s["optical"][s["optical_absorber"] - 1][1] - s["absorber"]["thickness"]) > 1e-6 * s["absorber"]["thickness"]:
        raise CaseError("Optical layers: the perovskite's line must have the perovskite's thickness (%g nm)." % s["absorber"]["thickness"])
    if not isinstance(raw["glass"], bool) or not isinstance(raw["scans"], bool):
        raise CaseError("A switch of the perovskite cell is on or off.")
    s["glass"], s["scans"] = raw["glass"], raw["scans"]
    s["scan_rate"] = _num(raw["scan_rate"], "Scan rate", lo=1e-6, hi=1e6) if s["scans"] else None
    s["step"] = _num(raw["step"], "Voltage step of the stabilised curve", lo=0.002, hi=0.2)
    s["v_max"] = None if raw["v_max"] in (None, "") else _num(raw["v_max"], "Largest voltage", lo=0.1, hi=3.0)
    # Gate G52: each enters the settings (and so the key) only when it is on, so that keys of 0.40 stay
    rs = _num(raw.get("series_r", 0.0), "Series resistance", lo=0, hi=1000)
    if rs > 0:
        s["series_r"] = rs
    if not isinstance(raw.get("eqe", False), bool):
        raise CaseError("A switch of the perovskite cell is on or off.")
    if raw.get("eqe"):
        if s["light"] != "tmm":
            raise CaseError(EQE_NEEDS_STACK)
        s["eqe"] = {"step": _num(raw.get("eqe_step", 20.0), "Wavelength step of the quantum efficiency", lo=5, hi=100)}
    pvk_more.coupling_settings(raw, s)             # Gate G56 (before the reduced model's refusals)
    pvk_more.more_settings(raw, s)                 # Gate G53
    pvk_more.coupling_checks(s)                    # Gate G56
    return s


# ---------------------------------------------------------------- the engine's objects
def device_kwargs(s: dict) -> dict:
    """The arguments of the engine's layers and device of checked settings, in the engine's units (cm, cm²/s); the script
    prints exactly these."""
    vt = KB_EV * s["temperature"]
    nm = 1e-7

    def tl(d, sign):
        kw = dict(thickness=d["thickness"] * nm, eps_r=d["eps"], Ec=d["ec"], Ev=d["ev"], Nc=d["nc"], Nv=d["nv"], doping=sign * d["doping"],
                  minority_mobility=d["mu_minor"], majority_mobility=d["mu_major"], radiative=d["radiative"])
        if d["lifetime"] > 0:
            kw["lifetime"] = d["lifetime"]
        return kw
    a = s["absorber"]
    pv = dict(thickness=a["thickness"] * nm, eps_r=a["eps"], Ec=a["ec"], Ev=a["ev"], Nc=a["nc"], Nv=a["nv"], Dn=a["mu_n"] * vt, Dp=a["mu_p"] * vt,
              vacancy_density=a["vacancies"], vacancy_diffusivity=a["mu_vacancy"] * vt,
              tau_n=a["tau_n"] if a["tau_n"] > 0 else math.inf, tau_p=a["tau_p"] if a["tau_p"] > 0 else math.inf, radiative=a["radiative"])
    dev = dict(temperature=s["temperature"], vacancy_limit=a["ceiling"] if a["ceiling"] > 0 else None, statistics=s["statistics"],
               barrier_etl=s["etl_barrier"], barrier_htl=s["htl_barrier"])
    for side in ("etl", "htl"):                    # Gate G57: the engine's fixed_charge_etl, fixed_charge_htl
        if s.get(side + "_qf"):
            dev["fixed_charge_" + side] = s[side + "_qf"]
    rec = {side: (dict(v_n=s[side + "_vn"], v_p=s[side + "_vp"]) if s[side + "_vn"] > 0 else None) for side in ("etl", "htl")}
    for side in ("etl", "htl"):                    # Gate G56: the IonCoupling of the interface
        if s.get(side + "_ic") and rec[side] is not None:
            rec[side]["ion_coupling"] = dict(s[side + "_ic"])
    out = {"etl": tl(s["etl"], 1.0), "absorber": pv, "htl": tl(s["htl"], -1.0), "device": dev, "recombination": rec}
    i2 = a.get("ion2")
    if i2:                                         # the engine's MobileIon: charge, mean density, diffusivity, ceiling
        out["second_species"] = dict(charge=i2["charge"], density=i2["density"], diffusivity=i2["mu"] * vt,
                                     limit=i2["ceiling"] if i2["ceiling"] > 0 else None)
    return out


def optical_layers(s: dict):
    """The engine's optical layers of the settings' table, from the ETL side to the HTL side, and the glass (or None)."""
    from picaflor.pvk import OpticalLayer, materials
    lay = [OpticalLayer(d * 1e-7, materials.material(m), name=m) for m, d in s["optical"]]
    glass = OpticalLayer(0.1, materials.material("soda_lime_Rubin"), name="glass") if s["glass"] else None
    return lay, glass


def covered_range(s: dict, extra=()):
    """The wavelengths (nm) inside every optical table of the settings (and of ``extra`` material names)."""
    from picaflor.pvk import materials
    names = [m for m, _ in s["optical"]] + (["soda_lime_Rubin"] if s["glass"] else []) + list(extra)
    lo = max(float(materials.table(m)[0][0]) for m in names)
    hi = min(float(materials.table(m)[0][-1]) for m in names)
    if hi <= lo:
        raise CaseError("The optical tables of these layers share no wavelength.")
    return lo, hi


def generation(s: dict):
    """The generation profile of the cell on its own (in air) and, for an optical stack, the photon balance."""
    from picaflor.pvk import am15_photon_flux, beer_lambert, tmm_generation
    if s["light"] == "beer":
        return beer_lambert(s["flux"], s["alpha"], s["absorber"]["thickness"] * 1e-7, through=s["through"]), None
    lay, glass = optical_layers(s)
    lam, phi = am15_photon_flux()
    lo, hi = covered_range(s)
    keep = (lam >= lo) & (lam <= hi)
    lam, phi = lam[keep], phi[keep]
    try:
        G = tmm_generation(lay, s["optical_absorber"] - 1, lam, phi, through=s["through"], superstrate=glass)
    except ValueError as e:
        raise CaseError("The optical stack is not valid: " + str(e)) from e
    tm = G.matrix
    k = 1e3 * Q_E
    order = list(range(len(lay))) if s["through"] == "ETL" else list(range(len(lay)))[::-1]
    bal = {"range": [float(lam[0]), float(lam[-1])], "incident": k * float(phi.sum()), "reflected": k * float(phi @ tm.R),
           "transmitted": k * float(phi @ tm.T),
           "layers": [[lay[j].name, k * float(phi @ tm.absorption(row + 1, points=128))] for row, j in enumerate(order)]}
    if glass is not None:
        bal["glass"] = k * float(phi @ tm.A_superstrate)
    return G, bal


def eqe_wavelengths(s: dict):
    """The wavelengths (nm) of the quantum efficiency: multiples of its step inside every optical table of the layers."""
    lo, hi = covered_range(s)
    st = s["eqe"]["step"]
    return np.arange(math.ceil(lo / st) * st, hi + 1e-9, st)


def eqe_optics(s: dict):
    """The transfer matrices of the settings' optical stack at the wavelengths of the quantum efficiency, as the engine's
    ``tmm_generation`` gives them (the photon flux does not enter a quantum efficiency: one per wavelength)."""
    from picaflor.pvk import tmm_generation
    lay, glass = optical_layers(s)
    lam = eqe_wavelengths(s)
    try:
        return tmm_generation(lay, s["optical_absorber"] - 1, lam, np.ones_like(lam), through=s["through"], superstrate=glass)
    except ValueError as e:
        raise CaseError("The optical stack is not valid: " + str(e)) from e


def series_curves(st, s: dict, r):
    """The curves at the terminals behind the series resistance of the settings, from the engine: the states at rest at the
    stabilised curve's voltages taken as terminal voltages, and, with scans, a forward and a reverse scan of the terminal
    voltage over the same range and at the same rate. Figures of merit: the engine's ``iv_figures`` of each terminal curve."""
    from picaflor.pvk.simulate import iv_figures
    rs = s["series_r"]
    vt = [float(v) for v in r.stabilised.V]
    pts = st.stabilised_iv(vt, series_resistance=rs)
    j = [float(p.J) for p in pts]
    out = {"rs": rs, "stabilised": {"v": vt, "v_cell": [float(p.V) for p in pts], "j": j}, "figures": _figs(iv_figures(vt, j))}
    if r.forward is not None:
        vh = float(r.forward.V[-1])
        fw = st.scan(0.0, vh, r.rate, 100, series_resistance=rs)
        rv = st.scan(vh, 0.0, r.rate, 100, start=fw.last, series_resistance=rs)
        out["scans"] = {"rate": _f(r.rate), "v_high": vh}
        for name, sc in (("forward", fw), ("reverse", rv)):
            out["scans"][name] = {"v": _arr(sc.V_terminal), "v_cell": _arr(sc.V), "j": _arr(sc.J), "t": _arr(sc.t),
                                  "figures": _figs(iv_figures(sc.V_terminal, sc.J))}
    return out


def stack_device(s: dict, gen=None):
    """The engine's ``PVKStackDevice`` of checked settings (``gen``: a generation profile that replaces the settings' own)."""
    from picaflor.pvk import InterfaceRecombination, Perovskite, PVKStackDevice, StackLayer
    kw = device_kwargs(s)
    g = generation(s)[0] if gen is None else gen
    rec = {k: pvk_more.interface_law(v) for k, v in kw["recombination"].items()}
    extra = {}
    if "second_species" in kw:
        from picaflor.pvk import MobileIon
        extra["second_species"] = MobileIon(**kw["second_species"])
    try:
        return PVKStackDevice(StackLayer(**kw["etl"]), Perovskite(**kw["absorber"]), StackLayer(**kw["htl"]), generation=g,
                              recombination_etl=rec["etl"], recombination_htl=rec["htl"], **kw["device"], **extra)
    except (ValueError, TypeError) as e:
        raise CaseError("The perovskite cell is not valid: " + str(e)) from e


def stack(s: dict, gen=None):
    from picaflor.pvk import PVKStack
    try:
        with warnings.catch_warnings(record=True) as wl:
            warnings.simplefilter("always")
            st = PVKStack(stack_device(s, gen), **pvk_more.solver_kwargs(s))
    except ValueError as e:
        raise CaseError("The perovskite cell is not valid: " + str(e)) from e
    out = _Texts(plain_warning(w) for w in wl)
    out.limits = warning_limits(wl)
    return st, out


class _Texts(list):
    """The texts of the warnings of building a stack, with ``limits`` (text to limitation) for those that have one."""
    limits: dict = {}


_MODULE = re.compile(r"^picaflor(\.[A-Za-z_0-9]+)+:\s*")


def plain_warning(w) -> str:
    """The text of an engine warning for the page: without the module's name the engine puts at its start (for example
    "picaflor.pvk.optics: "), with a capital first letter (Gate G48)."""
    t = _MODULE.sub("", str(getattr(w, "message", w)))
    return t[:1].upper() + t[1:]


def warning_limits(wl) -> dict:
    """Text (as :func:`plain_warning` gives it) to the limitation of the manual it belongs to, for the warnings that have one."""
    from . import limits
    out = {}
    for w in wl:
        d = limits.describe(limits.limit_of(w))
        if d:
            out[plain_warning(w)] = d
    return out


def pvk_check(case: dict) -> dict:
    """What the Perovskite tab can do with this case: plain statements and whether it can run."""
    try:
        s = pvk_settings(case)
        device_kwargs(s)
        if s["light"] == "tmm":
            lo, hi = covered_range(s)
    except CaseError as e:
        return {"ok": False, "items": [{"ok": False, "text": str(e)}]}
    a = s["absorber"]
    if s.get("model") == "reduced":
        items = [{"ok": True, "text": "The reduced model (the surface polarisation model): one ionic state, the charge of the perovskite's boundary "
                                      "layers, with closed-form boundary layers and the carriers solved in the bulk; fast, valid for thin ionic "
                                      "layers, doped transport layers and ions that follow the voltage (it warns outside that range). The transport "
                                      "layers enter through their majority band and doping only."}]
    elif a.get("ion2"):
        items = [{"ok": True, "text": "Two ionic species move in the perovskite: the vacancies (positive) and a second species (%s), each keeping its "
                                      "own number; electrons, holes, both species and the potential are solved together through the three layers, "
                                      "in one dimension." % ("positive" if a["ion2"]["charge"] > 0 else "negative")}]
    else:
        items = [{"ok": True, "text": "One vacancy species moves in the perovskite; electrons, holes, vacancies and the potential are solved together "
                                      "through the three layers, in one dimension."}]
    vbi = (s["htl"]["ev"] - s["etl"]["ec"])
    items.append({"ok": True, "text": "Band gap of the perovskite %.3f eV; from the ETL's conduction band to the HTL's valence band %.3f eV." % (a["ec"] - a["ev"], -vbi)})
    if s["light"] == "tmm":
        items.append({"ok": True, "text": "The optical tables of these layers cover %g to %g nm; the AM1.5 light outside that range is left out." % (lo, hi)})
    return {"ok": True, "items": items}


def spec() -> dict:
    return {"defaults": PVK_DEFAULTS, "presets": [{"id": k, "label": v["label"], "source": v["source"]} for k, v in PRESETS.items()],
            "materials": [{"id": m, "description": _info(m)} for m in material_names()], "optical_note": OPTICAL_NOTE}


def _info(m):
    from picaflor.pvk import materials
    i = materials.info(m)
    lam = materials.table(m)[0]
    return "%s; %g to %g nm. The source of the table is on the manual's page of optical constants." % (i["description"], lam[0], lam[-1])


def job_key(case: dict) -> str:
    import picaflor
    return fingerprint({"p": pvk_settings(case), "v": picaflor.__version__, "f": RESULT_FORMAT}) + "-pvk"


def prepare(case: dict) -> dict:
    chk = pvk_check(case)
    if not chk["ok"]:
        raise CaseError(" ".join(i["text"] for i in chk["items"] if not i["ok"]))
    return {"case": case}


def _f(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def _arr(a):
    return [_f(v) for v in np.asarray(a, float).ravel()]


def _diagram(bd):
    d = {"x": [float(v) * 1e7 for v in bd.x], "layer": [int(v) for v in bd.layer], "ec": _arr(bd.Ec), "ev": _arr(bd.Ev),
         "efn": _arr(bd.Efn), "efp": _arr(bd.Efp), "n": _arr(bd.n), "p": _arr(bd.p), "vacancies": _arr(bd.vacancies), "v": _f(bd.V)}
    if getattr(bd, "ions2", None) is not None:       # the second mobile species, when the cell has one
        d["ions2"] = _arr(bd.ions2)
    return d


def _figs(d):
    return {k.lower(): _f(d.get(k)) for k in ("Jsc", "Voc", "Pmax", "FF", "Vmpp", "Jmpp", "HI")}


def run_pvk(case: dict, emit=lambda *a, **k: None, run_dir=None) -> dict:
    """The standard analysis of the perovskite cell, from the engine."""
    import picaflor
    from picaflor.pvk import PVKSolveError
    t0 = time.perf_counter()
    prepare(case)
    s = pvk_settings(case)
    G, balance = generation(s)
    if s.get("model") == "reduced":                       # Gate G53: the engine's reduced model
        return run_reduced(s, G, balance, emit, t0)
    st, caught = stack(s, G)
    wlim = dict(getattr(caught, "limits", {}))
    name = "Stabilised curve" + (" and scans at %g V/s" % s["scan_rate"] if s["scans"] else "")
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        emit("step", name=name, state="running")
        t1 = time.perf_counter()
        try:
            r = st.standard_result(step=s["step"], v_max=s["v_max"], rate=s["scan_rate"] if s["scans"] else None)
        except (PVKSolveError, ValueError, FloatingPointError) as e:
            raise CaseError("The perovskite cell could not be solved: " + str(e)) from e
        emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
        series = quantum = None
        try:
            if s.get("series_r"):                                # Gate G52
                emit("step", name="Curves behind the series resistance", state="running")
                t1 = time.perf_counter()
                series = series_curves(st, s, r)
                emit("step", name="Curves behind the series resistance", state="done", seconds=time.perf_counter() - t1)
            if s.get("eqe"):
                emit("step", name="Quantum efficiency", state="running")
                t1 = time.perf_counter()
                q = st.eqe(eqe_optics(s))
                quantum = {"lam": _arr(q.lam), "eqe": _arr(q.eqe), "absorptance": _arr(q.absorptance), "collection": _arr(q.collection),
                           "voltage": _f(q.voltage), "bias": _f(q.bias), "j_bias": _f(q.J_bias), "ions": q.ions, "step": s["eqe"]["step"]}
                emit("step", name="Quantum efficiency", state="done", seconds=time.perf_counter() - t1)
        except (PVKSolveError, ValueError, FloatingPointError) as e:
            raise CaseError("The perovskite cell could not be solved: " + str(e)) from e
        j_gen = Q_E * float(np.sum(st.carriers.vol * st.carriers.G))
        more = {}
        try:                                                  # Gate G55: the optics of the emission and of diffuse light
            if s.get("emission") or s.get("diffuse"):
                lay, glass = optical_layers(s)
                if s.get("emission"):
                    emit("step", name="Emission shares", state="running"); t1 = time.perf_counter()
                    more["emission"] = pvk_more.emission(s, lay, glass)
                    emit("step", name="Emission shares", state="done", seconds=time.perf_counter() - t1)
                if s.get("diffuse"):
                    emit("step", name="Diffuse reflectance", state="running"); t1 = time.perf_counter()
                    lo, hi = covered_range(s)
                    sd = s["diffuse"]["step"]
                    more["diffuse"] = pvk_more.diffuse(s, lay, np.arange(math.ceil(lo / sd) * sd, hi + 1e-9, sd))
                    emit("step", name="Diffuse reflectance", state="done", seconds=time.perf_counter() - t1)
        except ValueError as e:
            raise CaseError("The optics of the cell could not be found: " + str(e)) from e
        try:                                                  # Gate G53
            if s.get("losses"):
                emit("step", name="Losses", state="running")
                t1 = time.perf_counter()
                more["losses"] = pvk_more.losses(st, r, j_gen)
                emit("step", name="Losses", state="done", seconds=time.perf_counter() - t1)
            if s.get("measurements"):
                more["measurements"] = pvk_more.measure(st, s, r, emit)
        except (PVKSolveError, ValueError, FloatingPointError) as e:
            raise CaseError("The perovskite cell could not be solved: " + str(e)) from e
        caught += [plain_warning(w) for w in wl]
        wlim.update(warning_limits(wl))
    f = r.figures
    res = {"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "settings": s, "figures": _figs(f),
           "stabilised": {"v": _arr(r.stabilised.V), "j": _arr(r.stabilised.J)},
           "equilibrium": _diagram(r.equilibrium), "mpp": _diagram(r.mpp) if r.mpp is not None else None,
           "generation_current": j_gen, "balance": balance}
    res.update(more)
    if r.forward is not None:
        res["scans"] = {"rate": _f(r.rate), "forward": {"v": _arr(r.forward.V), "j": _arr(r.forward.J), "t": _arr(r.forward.t), "figures": _figs(f["forward"])},
                        "reverse": {"v": _arr(r.reverse.V), "j": _arr(r.reverse.J), "t": _arr(r.reverse.t), "figures": _figs(f["reverse"])},
                        "hi": _f(f["reverse"].get("HI"))}
    if series is not None:
        res["series"] = series
    if quantum is not None:
        res["eqe"] = quantum
    if res["figures"]["voc"] is None:
        caught.append("No open-circuit voltage was found below the largest voltage of the curve.")
    res["warnings"] = sorted(set(caught))
    res["warning_limits"] = {k: v for k, v in wlim.items() if k in res["warnings"]}
    res["seconds"] = time.perf_counter() - t0
    return res


def run_reduced(s: dict, G, balance, emit, t0) -> dict:
    """The standard analysis of the engine's reduced model (Gate G53)."""
    import picaflor
    kw = device_kwargs(s)
    name = "Reduced model: stabilised curve" + (" and scans at %g V/s" % s["scan_rate"] if s["scans"] else "")
    emit("step", name=name, state="running")
    t1 = time.perf_counter()
    sim, r, wl = pvk_more.reduced_result(s, kw, G)
    emit("step", name=name, state="done", seconds=time.perf_counter() - t1)
    caught, wlim = [plain_warning(w) for w in wl], warning_limits(wl)
    f = r.figures
    res = {"picaflor_version": picaflor.__version__, "format": RESULT_FORMAT, "settings": s, "figures": _figs(f), "model": "reduced",
           "stabilised": {"v": _arr(r.stabilised.V), "j": _arr(r.stabilised.J)},
           "equilibrium": _diagram(r.equilibrium), "mpp": _diagram(r.mpp) if r.mpp is not None else None,
           "generation_current": Q_E * float(np.sum(sim.carriers.vol * sim.carriers.G)), "balance": balance}
    if r.forward is not None:
        res["scans"] = {"rate": _f(r.rate), "forward": {"v": _arr(r.forward.V), "j": _arr(r.forward.J), "t": _arr(r.forward.t), "figures": _figs(f["forward"])},
                        "reverse": {"v": _arr(r.reverse.V), "j": _arr(r.reverse.J), "t": _arr(r.reverse.t), "figures": _figs(f["reverse"])},
                        "hi": _f(f["reverse"].get("HI"))}
    if res["figures"]["voc"] is None:
        caught.append("No open-circuit voltage was found below the largest voltage of the curve.")
    res["warnings"] = sorted(set(caught))
    res["warning_limits"] = {k: v for k, v in wlim.items() if k in res["warnings"]}
    res["seconds"] = time.perf_counter() - t0
    return res


def _call(name, kw):
    def lit(v):
        if isinstance(v, float) and math.isinf(v):
            return "math.inf"
        return repr(v)
    return name + "(" + ", ".join("%s=%s" % (k, lit(v)) for k, v in kw.items()) + ")"


def script_lines(s: dict, name="stack"):
    """The lines of a script that build the engine's stack of the settings (also used by the Tandem tab's script)."""
    kw = device_kwargs(s)
    L = ["import math", "from picaflor.pvk import (InterfaceRecombination, MobileIon, OpticalLayer, Perovskite, PVKStack, PVKStackDevice, StackLayer,"
         if "second_species" in kw else "from picaflor.pvk import (InterfaceRecombination, OpticalLayer, Perovskite, PVKStack, PVKStackDevice, StackLayer,",
         "                       am15_photon_flux, beer_lambert, materials, tmm_generation)", "",
         "etl = " + _call("StackLayer", kw["etl"]), "absorber = " + _call("Perovskite", kw["absorber"]), "htl = " + _call("StackLayer", kw["htl"])]
    if s["light"] == "beer":
        L.append("generation = beer_lambert(%r, %r, %r, through=%r)" % (s["flux"], s["alpha"], s["absorber"]["thickness"] * 1e-7, s["through"]))
    else:
        lo, hi = covered_range(s)
        L += ["layers = [" + ", ".join("OpticalLayer(%r, materials.material(%r), name=%r)" % (d * 1e-7, m, m) for m, d in s["optical"]) + "]",
              "glass = " + ("OpticalLayer(0.1, materials.material('soda_lime_Rubin'), name='glass')" if s["glass"] else "None"),
              "lam, phi = am15_photon_flux()", "keep = (lam >= %r) & (lam <= %r)        # inside every optical table" % (lo, hi),
              "generation = tmm_generation(layers, %d, lam[keep], phi[keep], through=%r, superstrate=glass)" % (s["optical_absorber"] - 1, s["through"])]
    rec = kw["recombination"]
    if any(v and v.get("ion_coupling") for v in rec.values()):          # Gate G56
        L.insert(3, "from picaflor.pvk import IonCoupling")
    L.append("device = PVKStackDevice(etl, absorber, htl, generation=generation, "
             + ", ".join("recombination_%s=%s" % (k, pvk_more.interface_law_text(v)) for k, v in rec.items())
             + ", " + ", ".join("%s=%r" % kv for kv in kw["device"].items())
             + (", second_species=" + _call("MobileIon", kw["second_species"]) if "second_species" in kw else "") + ")")
    sk = pvk_more.solver_kwargs(s)                 # Gate G53: the solver's options that differ from its defaults
    L.append("%s = PVKStack(device%s)" % (name, "".join(", %s=%r" % kv for kv in sk.items())))
    return L


def reduced_script_lines(s: dict) -> list:
    """The lines that build the engine's reduced model of the settings and its standard analysis (Gate G53)."""
    kw, rk, rd = device_kwargs(s), pvk_more.reduced_kwargs(s), s["reduced"]
    L = [ln for ln in script_lines(s) if not ln.startswith(("device = ", "stack = ", "etl = ", "htl = "))]
    L[0:3] = ["import math", "from picaflor.pvk import (InterfaceRecombination, OpticalLayer, Perovskite, PVKDevice, PVKSimulation, TransportLayer,",
              "                       am15_photon_flux, beer_lambert, materials, standard_analysis, tmm_generation)"]
    L.insert(4, "etl = " + _call("TransportLayer", rk["etl"]))
    L.insert(5, "htl = " + _call("TransportLayer", rk["htl"]))
    rec = kw["recombination"]
    L.append("device = PVKDevice(etl, absorber, htl, temperature=%r, generation=generation, " % s["temperature"]
             + ", ".join("recombination_%s=%s" % (k, _call("InterfaceRecombination", v) if v else "None") for k, v in rec.items()) + ")")
    L.append("sim = PVKSimulation(device)")
    L.append("r = standard_analysis(sim, rate=%r, step=%r, points=%r, scan_from=%r, v_max=%r)" % (
        s["scan_rate"] if s["scans"] else None, s["step"], rd["points"], rd["scan_from"], s["v_max"]))
    return L


def export_script(case: dict) -> str:
    """A Python script that makes the cell with the public picaflor functions and prints the job's numbers."""
    prepare(case)
    s = pvk_settings(case)
    L = ['"""Perovskite cell of the case "%s" made in the picaflor interface (Perovskite tab)."""' % str(case.get("name", "")).replace('"', "'")]
    if s.get("model") == "reduced":                         # Gate G53: the reduced model
        L += reduced_script_lines(s)
    else:
        L += script_lines(s)
        L.append("r = stack.standard_result(step=%r, v_max=%r, rate=%r)" % (s["step"], s["v_max"], s["scan_rate"] if s["scans"] else None))
    L += ["for k in ('Jsc', 'Voc', 'Pmax', 'FF', 'Vmpp', 'Jmpp'):", "    print('stabilised', k, repr(float(r.figures.get(k, math.nan))))",
          "for v, j in zip(r.stabilised.V, r.stabilised.J):", "    print('curve', repr(float(v)), repr(float(j)))"]
    if s["scans"]:
        L += ["for branch in ('forward', 'reverse'):", "    for k in ('Jsc', 'Voc', 'Pmax', 'FF', 'HI'):",
              "        print(branch, k, repr(float(r.figures[branch].get(k, math.nan))))",
              "    sc = getattr(r, branch)", "    for v, j in zip(sc.V, sc.J):", "        print(branch, 'curve', repr(float(v)), repr(float(j)))"]
    if s.get("series_r"):
        L += ["", "# the curves at the terminals behind the series resistance (ohm cm2)", "from picaflor.pvk.simulate import iv_figures",
              "rs = %r" % s["series_r"], "vt = [float(v) for v in r.stabilised.V]", "pts = stack.stabilised_iv(vt, series_resistance=rs)",
              "for v, p in zip(vt, pts):", "    print('series curve', repr(v), repr(float(p.V)), repr(float(p.J)))",
              "print('series figures', {k: float(x) for k, x in iv_figures(vt, [p.J for p in pts]).items() if k in ('Jsc', 'Voc', 'Pmax', 'FF')})"]
        if s["scans"]:
            L += ["vh = float(r.forward.V[-1])", "fw = stack.scan(0.0, vh, r.rate, 100, series_resistance=rs)",
                  "rv = stack.scan(vh, 0.0, r.rate, 100, start=fw.last, series_resistance=rs)",
                  "for name, sc in (('forward', fw), ('reverse', rv)):", "    for v, j in zip(sc.V_terminal, sc.J):",
                  "        print('series', name, repr(float(v)), repr(float(j)))"]
    if s.get("eqe"):
        lo, hi = covered_range(s)
        L += ["", "# the quantum efficiency: the optical stack at multiples of the step inside every optical table", "import numpy as np",
              "lam_q = np.arange(math.ceil(%r / %r) * %r, %r + 1e-9, %r)" % (lo, s["eqe"]["step"], s["eqe"]["step"], hi, s["eqe"]["step"]),
              "optics_q = tmm_generation(layers, %d, lam_q, np.ones_like(lam_q), through=%r, superstrate=glass)" % (s["optical_absorber"] - 1, s["through"]),
              "q = stack.eqe(optics_q)", "for w, e, a in zip(q.lam, q.eqe, q.absorptance):", "    print('eqe', repr(float(w)), repr(float(e)), repr(float(a)))"]
    L += pvk_more.script_lines(s)                           # Gate G53: the losses and the measurements
    return "\n".join(L) + "\n"

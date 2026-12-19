"""Cases: the JSON description of a device and of what to solve, and its translation to picaflor objects.

A case holds the full state of every field the interface shows, in PC3D's input units. Everything the interface does
not show (spectrum table, spectral transmission, models, defects, physics) comes from the base device file named in
``case["base"]``. ``build_device`` is the one place where a case becomes a ``PC3DDevice``; the exported script does the
same with the public API, and the tests compare the two bit for bit.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
from dataclasses import replace

import numpy as np

from picaflor.device import PC3DDevice, load_pc3d_file, to_pc3d_text
from picaflor.numerics import Numerics

from . import layouts as _layouts

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # the gui/ folder
PRESET_DIR = os.path.join(ROOT, "presets")
if not os.path.isdir(PRESET_DIR) and os.path.isdir(os.path.join(HERE, "_data", "presets")):
    PRESET_DIR = os.path.join(HERE, "_data", "presets")             # an installed program (Gate G40): the presets inside the package
#: where uploads and stored runs go: ``picaflor_ui_HOME`` when set (an installed program), else next to the package as before
HOME = os.environ.get("picaflor_ui_HOME") or ROOT
UPLOAD_DIR = os.path.join(HOME, "uploads")
RUN_DIR = os.path.join(HOME, "runs")

UNITS = ("%", "mm", "fit mm")
LIFETIME_UNITS = ("µs", "ms")
REGION_FIELDS = (("contact", "contact"), ("sheet_rho", "sheet_rho"), ("trans", "trans"), ("haze", "haze"),
                 ("spec_ref", "spec_ref"), ("diff_ref", "diff_ref"), ("jo1", "jo1"), ("jo2", "jo2"), ("gsh", "gsh"))
N_COL = 5
N_ROWS = 5


class CaseError(ValueError):
    """A problem with a case, worded for the person using the interface."""


# ---------------------------------------------------------------- base files
_SAFE = re.compile(r"^[A-Za-z0-9 _.\-()]+\.txt$")


def base_path(name: str) -> str:
    """Path of a base device file: ``presets/`` first, then ``uploads/``. Only plain file names are accepted."""
    if not isinstance(name, str) or not _SAFE.match(name) or ".." in name or name != os.path.basename(name):
        raise CaseError(f"The base device file name {name!r} is not allowed.")
    for d in (PRESET_DIR, UPLOAD_DIR):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    raise CaseError(f"The base device file {name!r} was not found.")


def list_bases():
    out = []
    for kind, d in (("preset", PRESET_DIR), ("upload", UPLOAD_DIR)):
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.lower().endswith(".txt") and _SAFE.match(f):
                    out.append({"name": f, "kind": kind})
    return out


def load_base(name: str) -> PC3DDevice:
    try:
        return load_pc3d_file(base_path(name))
    except CaseError:
        raise
    except Exception as e:          # a malformed file
        raise CaseError(f"The device file {name!r} could not be read: {e}") from e


# ---------------------------------------------------------------- physics options (Physics dataclass of the engine)
# kind: select (value from a list), float, tuple (n numbers, empty = off), rows (several tuples of n numbers)
_SEL = "select"
MAX_TAU_ROWS = 50
#: a name in plain words for every value of every named option of the engine's ``Physics`` (``picaflor.physics.CHOICES``);
#: the lists of the page are the engine's tuples, in the engine's order (Gate G44)
CHOICE_NAMES = {
    "radiative": {"off": "Off (PC3D)", "altermatt2005": "Altermatt 2005 (B_low × B_rel)",
                  "blow_constant": "Constant B_low (no injection dependence)"},
    "b_low": {"trupke2003_300K": "Trupke 2003, 4.73e-15 cm³/s at 300 K", "trupke2003_fit": "Trupke 2003, against temperature (77 to 300 K)",
              "nguyen2014": "Nguyen 2014, against temperature (90 to 363 K)"},
    "intrinsic": {"pc3d": "PC3D (one Auger coefficient Ca)", "niewelt2022": "Niewelt 2022 (injection and doping dependent)",
                  "black2026": "Black 2026 (117 to 463 K)", "sentaurus": "Sentaurus Device (polynomial in temperature)",
                  "richter2012": "Richter 2012 (300 K)", "kerr2002": "Kerr and Cuevas 2002 (300 K)",
                  "altermatt1997": "Altermatt 1997 (70 to 400 K)"},
    "mobility": {"pc3d": "PC3D (PC1D silicon model)", "klaassen1992": "Klaassen 1992 (doping and carrier density)",
                 "pc3d_variable_path": "PC3D values, solved as varying coefficients (a check: same result, slower)",
                 "klaassen1992_arsenic": "Klaassen 1992 with the arsenic parameters", "lattice": "Lattice scattering only (no doping)",
                 "masetti1983": "Masetti 1983 (doping)", "arora1982": "Arora 1982 (doping and temperature)",
                 "reggiani2002": "Reggiani 2002, Bologna (doping and temperature)",
                 "dorkel1981": "Dorkel and Leturcq 1981 (doping, carrier density, temperature)",
                 "mnatsakanov2004": "Mnatsakanov 2004 (doping and temperature, 50 to 1000 K)"},
    "bgn": {"none": "None", "schenk1998": "Schenk 1998 (doping and injection)", "bennett_wilson": "Bennett and Wilson (doping)",
            "slotboom": "Slotboom (doping)", "old_slotboom": "Slotboom, older parameters (doping)", "del_alamo": "del Alamo (doping)",
            "jain_roulston": "Jain and Roulston (doping)"},
    "ni_model": {"input": "Input value (Bulk tab)", "couderc2014": "Couderc 2014 (from temperature)",
                 "dos": "From the band gap and the densities of states", "sproul1991": "Sproul and Green 1991",
                 "misiakos1993": "Misiakos and Tsamakis 1993", "sproul1993": "Sproul and Green 1993", "trupke2003": "Trupke 2003"},
    "eg_model": {"passler2002": "Pässler 2002", "sentaurus": "Sentaurus Device (Eg0 − αT²/(T + β))", "green1990": "Green 1990"},
    "dos_model": {"none": "None", "sentaurus_formula1": "Sentaurus Device, masses that change with temperature",
                  "sentaurus_formula2": "Sentaurus Device, T^1.5", "green1990": "Green 1990"},
    "ionisation": {"complete": "Complete (every dopant atom ionised)", "fixed_level": "Dopant level with a doping shift",
                   "altermatt2006": "Altermatt 2006 (dopant band; P, As, B, Al)"},
    "dopant": {"": "Not given", "B": "Boron", "Al": "Aluminium", "In": "Indium", "P": "Phosphorus", "As": "Arsenic", "Sb": "Antimony"},
    "srh_tau_law": {"none": "None (lifetimes as typed)", "power": "Power law, (T/300)^c", "exp": "Exponential, exp(c·(T/300 − 1))",
                    "multiphonon": "Capture barrier (c in eV)"},
    "skin_tlaw": {"none": "None (J01 and J02 as typed)", "nieff": "Follow ni,eff (J01 ∝ ni,eff², J02 ∝ ni,eff)"},
    "optics_tlaw": {"none": "None (absorption as in the spectrum table)", "eg_shift": "Shifted with the band gap",
                    "green2022": "Green 2022 (measured temperature coefficients)"},
    "photon_recycling": {"none": "None", "niewelt2022_planar": "Niewelt 2022, planar wafer",
                         "niewelt2022_diffuse": "Niewelt 2022, textured wafer (diffuse light)",
                         "fell2021_planar": "Fell 2021, planar wafer (follows the carrier densities)",
                         "fell2021_diffuse": "Fell 2021, textured wafer (follows the carrier densities)"},
    "statistics": {"boltzmann": "Boltzmann", "fermi_dirac": "Fermi–Dirac"},
    "fca_model": {"none": "Off", "baker_finch2014": "Baker-Finch 2014 (heavily doped silicon, 300 K)",
                  "sturm_reaves1992": "Sturm and Reaves 1992 (∝ T·λ²)"},
    "fca_t_law": {"linear": "Proportional to T/300 (an assumption)", "none": "No change with temperature"},
}


def _choice(key, label, help_text):
    """A choice field of a ``Physics`` option: the engine's list (``physics.CHOICES``) with the page's names."""
    from picaflor.physics import CHOICES, Physics
    opts = list(CHOICES[key])
    return {"key": key, "kind": _SEL, "label": label, "options": opts, "names": [CHOICE_NAMES[key][o] for o in opts],
            "default": getattr(Physics(), key), "help": help_text}


def defect_library() -> list:
    """The defects of the engine's library (``picaflor.tmodels.DEFECTS``) with their parameters, for the table of the Bulk tab."""
    from picaflor import tmodels
    out = []
    for name, d in tmodels.DEFECTS.items():
        law = d["law"]
        text = "none given" if law is None else ("σ ∝ T^%g" % law[1] if law[0] == "power" else "σ ∝ exp(−%g eV/kT)" % law[1])
        out.append({"name": name, "edge": d["edge"], "depth_ev": d["depth"], "sigma_n": d["sigma_n"], "sigma_p": d["sigma_p"], "law": text,
                    "vth": float(d.get("vth", tmodels.V_TH_300))})        # the thermal velocity at 300 K its lifetimes are computed with
    return out


PHYSICS_GROUPS = [
    {"id": "silicon", "title": "Silicon models", "fields": [
        _choice("radiative", "Radiative recombination", "Band-to-band recombination rate B(np − ni,eff²). Off in the original PC3D."),
        _choice("b_low", "Radiative coefficient B_low", "Low-injection radiative coefficient. Used when radiative recombination is on. The two choices against temperature follow the device temperature inside the range given."),
        _choice("intrinsic", "Auger / intrinsic recombination", "Every choice but the first replaces the single Auger coefficient of the Bulk tab. Niewelt 2022, Richter 2012 and Kerr and Cuevas 2002 hold at 300 K; Black 2026, Altermatt 1997 and the Sentaurus polynomial follow the temperature."),
        _choice("mobility", "Mobility (diffusivity)", "Klaassen makes the mobility depend on doping and on the injected carrier density. The others depend on the doping only (and on the temperature where the name says so); Dorkel and Leturcq adds the scattering between carriers."),
        _choice("bgn", "Band-gap narrowing", "Narrowing raises the effective intrinsic density ni,eff in heavily doped silicon. Schenk 1998 also follows the injected carriers; the others depend on the doping only."),
        _choice("ni_model", "Intrinsic carrier density ni", "Every choice but the first calculates ni from the temperature and ignores the ni typed in the Bulk tab. From the band gap and the densities of states: ni = √(Nc·Nv)·exp(−Eg/2kT) of the two models chosen below."),
        {"key": "skin_nieff", "kind": "float", "label": "Surface reference ni,eff", "unit": "cm⁻³",
         "help": "0: surface J01, J02 and Gsh follow the local ni,eff. Above 0: referred to this constant. Use it when the J01 values entered were extracted with a fixed reference ni,eff (the usual way J01 is measured); the Modern set leaves it at 0 (local ni,eff, which includes the narrowing of the heavily doped layer), because the modern set of picaflor does, and the choice depends on how the J01 was measured."},
    ]},
    {"id": "bulk_extra", "title": "Bulk extras", "fields": [
        {"key": "bo_defect", "kind": "tuple", "n": 3, "label": "Boron–oxygen defect",
         "unit": "Oi cm⁻³, m, deactivated fraction",
         "help": "Boron–oxygen defect that degrades the lifetime of p-type Czochralski silicon under light (Altermatt 2011 form, as in picaflor). Three numbers, or empty for none. Oi: interstitial oxygen concentration in cm⁻³; Cz wafers are typically of the order of 1e17 to 1e18 cm⁻³, float-zone wafers far lower. m: multiplier on the lifetime of the defect; 1 uses the formula as it stands, a larger m means a weaker defect. Deactivated fraction f, from 0 to below 1: the share of the defects that is regenerated (passivated); 0 is the fully degraded state, values near 1 the regenerated state. Formula used: τn = 4.02024e45·[B]^−0.824·[Oi]^−1.748·m/(1−f) µs, τp = 10·τn, level 0.41 eV below Ec. The boron concentration [B] is taken from the Bulk tab doping. Valid for p-type only."},
        {"key": "srh_levels", "kind": "rows", "n": 3, "label": "Extra SRH levels",
         "unit": "Et−Ei eV, τn0 s, τp0 s",
         "help": "Additional bulk defect levels. One level per line: three numbers."},
        {"key": "bulk_tau_table", "kind": "rows", "n": 2, "label": "Bulk lifetime table", "unit": "Δn cm⁻³, τ µs",
         "scale": [1.0, 1e-6], "max_rows": MAX_TAU_ROWS,
         "help": "A measured or assumed effective bulk lifetime against the excess carrier density, one line per point: the excess density Δn in cm⁻³ and the lifetime τ in µs. Densities must increase from line to line. Between two points the lifetime follows a straight line in a plot of ln τ against ln Δn, and it is held constant beyond the first and the last point. Empty: the bulk recombination comes from the lifetimes, the Auger coefficient and the models above."},
        {"key": "bulk_tau_kind", "kind": _SEL, "label": "Bulk lifetime table is", "options": ["total", "extrinsic"],
         "names": ["The whole bulk recombination", "Extra recombination, added to the models"],
         "help": "The whole bulk recombination: the table replaces the Shockley-Read-Hall, Auger and radiative recombination of the wafer (surfaces and contacts are not touched). Extra recombination: the table's recombination is added to those. Only used when the table has lines."},
    ]},
]
PHYSICS_GROUPS.append({"id": "thermal", "title": "Band structure, ionisation and temperature laws", "fields": [
    _choice("eg_model", "Band gap Eg(T)", "The band gap of silicon against temperature. It enters ni when ni comes from the band gap and the densities of states, the dopant levels, and the shift of the absorption edge."),
    _choice("dos_model", "Densities of states Nc(T), Nv(T)", "Effective densities of states of the two bands. None: the models that need them (ni from the band gap, incomplete ionisation, the defect library, Fermi–Dirac statistics) cannot be used."),
    {"key": "ni_300", "kind": "float", "label": "ni fixed at 300 K", "unit": "cm⁻³", "default": 0.0,
     "help": "Above 0: the chosen model of ni(T) is moved, by one constant offset of the band gap, so that it gives this value at 300 K (for example 9.65e9); its change with temperature stays. 0: the model as published. Needs a model of ni (not the typed value)."},
    _choice("ionisation", "Dopant ionisation", "Complete: every dopant atom gives a carrier. The other two let part of the dopant stay neutral (most near 2e18 cm⁻³ and at low temperature); both need the densities of states and the dopant species."),
    _choice("dopant", "Dopant species of the wafer", "The element that dopes the wafer; it sets the dopant level of the ionisation models. The Altermatt 2006 model has phosphorus, arsenic, boron and aluminium."),
    _choice("statistics", "Carrier statistics", "Fermi–Dirac statistics in the wafer: the product pn and the diffusivity are corrected for degeneracy. At solar-cell doping the change is small (microvolts in Voc). Needs the densities of states."),
    _choice("photon_recycling", "Photon recycling", "Part of the light emitted by radiative recombination is absorbed again in the wafer: the radiative rate is multiplied by 1 minus that part, which depends on the wafer thickness and the injected carrier density. Used when radiative recombination is on."),
    _choice("srh_tau_law", "SRH lifetimes against temperature", "How the lifetimes of the Bulk tab change with temperature. With a law, the lifetimes typed are those at 300 K."),
    {"key": "srh_tau_coeff", "kind": "float", "label": "Coefficient c of the lifetime law", "unit": "", "default": 0.0,
     "help": "The number c of the law chosen above: an exponent for the power law and the exponential, a capture barrier in eV for the last choice."},
    {"key": "srh_defects", "kind": "defects", "label": "Metal impurities", "unit": "cm⁻³", "default": [],
     "help": "Defect levels of metal impurities added to the bulk recombination. Give the density of each impurity in cm⁻³; 0 or empty leaves it out. The level, the capture cross-sections at 300 K and their change with temperature are those of the table (Rein, Lifetime Spectroscopy, 2005). Needs the densities of states."},
]})
PHYSICS_GROUPS.append({"id": "surface_temperature", "title": "Surfaces against temperature", "fields": [
    _choice("skin_tlaw", "J01 and J02 against temperature", "Used when the case is solved at another temperature than that of its inputs, and for the temperature coefficients and the temperature sweep. Follow ni,eff: J01 is multiplied by the square of the ratio of ni,eff at the two temperatures and J02 by the ratio. None: the page still applies this law for such a step when ni follows the temperature, and says so."),
    {"key": "skin_gamma", "kind": "float", "label": "Extra exponent γ of J01", "unit": "", "default": 0.0,
     "help": "With the law above: J01 is also multiplied by (T/T0)^γ, and J02 by its square root. 0: none."},
    {"key": "skin_ea", "kind": "float", "label": "Extra activation energy of J01", "unit": "eV", "default": 0.0,
     "help": "With the law above: J01 is also multiplied by exp(−Ea/kT) relative to the temperature of the inputs, and J02 by its square root. 0: none."},
]})
PHYSICS_GROUPS.append({"id": "optics_temperature", "title": "Absorption against temperature", "fields": [
    _choice("optics_tlaw", "Absorption of silicon against temperature", "Used when the case is solved at another temperature than that of its inputs. Green 2022: the absorption column of the spectrum table is scaled with measured temperature coefficients. Shifted with the band gap: the column is moved in photon energy by the change of the band gap. None: the column stays."),
]})
# Gate G54 (v0.44): the engine's further physics options (the bulk, both faces, and each face)
NIEWELT_NAMES = ("ceeh", "cehh", "geeh_max", "gehh_max", "n_ref", "alpha")
PHYSICS_GROUPS.append({"id": "bulk_more", "title": "Further bulk options", "fields": [
    {"key": "srh_device", "kind": "bool", "label": "the lifetimes of the Bulk tab as mid-gap recombination", "default": True,
     "help": "On (the default): the electron and hole lifetimes of the Bulk tab give recombination through a mid-gap level, beside the "
             "metal impurities and further levels. Off: they are left out, so that only those impurities and levels recombine through defects."},
    {"key": "b_scale", "kind": "float", "label": "Factor on the radiative coefficient", "unit": "", "default": 1.0,
     "help": "Multiplies the radiative coefficient B of the chosen model (1: as published). For a study of its effect."},
    {"key": "bgn_scale", "kind": "float", "label": "Factor on the band-gap narrowing", "unit": "", "default": 1.0,
     "help": "Multiplies the band-gap narrowing of the chosen model (1: as published). For a study of its effect."},
    {"key": "niewelt_params", "kind": "named", "n": 6, "names": list(NIEWELT_NAMES), "label": "Parameters of Niewelt 2022",
     "unit": "Ceeh, Cehh cm⁶/s, geeh,max, gehh,max, Nref cm⁻³, α", "default": [],
     "help": "Six numbers that replace the parameters of the Auger model of Niewelt 2022 (published: 3.41e-31, 1.17e-31, 4.38, 4.88, 4e17, 2). "
             "Empty: the published values. Used when that model is chosen."},
]})
PHYSICS_GROUPS.append({"id": "surface_both", "title": "Both faces", "fields": [
    {"key": "skin_j0_x", "kind": _SEL, "label": "The surface J01 tables follow", "options": ["dn", "v"],
     "names": ["the excess carrier density at the surface", "the local voltage (splitting of the quasi-Fermi levels)"], "default": "dn",
     "help": "What the first column of the J01 tables of the two faces is: the excess carrier density Δn at the surface (cm⁻³; the factor "
             "is linear in ln Δn between the lines) or the local splitting of the quasi-Fermi levels (V; linear in V). Beyond the table's "
             "ends the factor stays at its first or last value."},
    {"key": "skin_j0_apply", "kind": _SEL, "label": "The J01 tables act on", "options": ["passivated", "all"],
     "names": ["the passivated area (no contact)", "the whole face"], "default": "passivated",
     "help": "Where the factor of the J01 tables multiplies the J01 of the face: only where there is no metal contact, or everywhere."},
    {"key": "skin_charge_eps_r", "kind": "float", "label": "Relative permittivity in the fixed-charge model", "unit": "", "default": 11.9,
     "help": "The permittivity of silicon that the fixed charge of the passivation enters through (Gauss's law); 11.9 for silicon."},
]})
G54_PHYSICS_KEYS = ("srh_device", "b_scale", "bgn_scale", "niewelt_params", "skin_j0_x", "skin_j0_apply", "skin_charge_eps_r",
                    "skin_j0_front", "skin_j0_rear", "ms_image_front", "ms_image_rear", "tls_n_front", "tls_n_rear",
                    "metal_links_front", "metal_links_rear", "metal_pad_front", "metal_pad_rear")
#: the options added in 0.34 (Gate G44) and 0.44 (Gate G54): a case with one of them at the engine's default has the key of a
#: case without it
NEW_PHYSICS_KEYS = ("eg_model", "dos_model", "ni_300", "ionisation", "dopant", "statistics", "photon_recycling", "srh_tau_law",
                    "srh_tau_coeff", "srh_defects", "skin_tlaw", "skin_gamma", "skin_ea", "optics_tlaw") + G54_PHYSICS_KEYS
#: the choice fields of the free-carrier absorption of the Optics tab (stored in ``case["fca"]``; Gate G45)
FCA_FIELDS = [
    _choice("fca_model", "Free-carrier absorption", "Light absorbed by the free carriers of the wafer and of the heavily doped surface regions; it generates no carriers. Off in the original PC3D. Baker-Finch 2014 is a fit for heavily doped silicon at 300 K; Sturm and Reaves 1992 grows with the temperature and the square of the wavelength."),
    _choice("fca_t_law", "Temperature law of Baker-Finch", "Baker-Finch's fit holds at 300 K. Proportional to T/300 multiplies it by the temperature ratio, which joins two studies and is an assumption."),
]
for _side, _Side in (("front", "Front"), ("rear", "Rear")):
    PHYSICS_GROUPS.append({"id": "surface_" + _side, "title": _Side + " surface models", "fields": [
        {"key": f"skin_srh_{_side}", "kind": "tuple", "n": 2, "label": "Surface SRH, mid-gap", "unit": "Sn0, Sp0 cm/s",
         "help": "Surface recombination velocities of the passivated surface. Two numbers, or empty for none."},
        {"key": f"skin_charge_{_side}", "kind": "float", "label": "Fixed charge Qf", "unit": "cm⁻²",
         "help": "Charge in the passivation layer (sign in units of q). Needs the surface SRH above."},
        {"key": f"mis_{_side}", "kind": "tuple", "n": 4, "label": "MIS contact", "unit": "φB eV, Pt, A* A/cm²K², ρpar Ω·cm²",
         "help": "Metal–insulator–semiconductor contact: barrier, tunnelling probability, Richardson constant, parallel resistance."},
        {"key": f"ms_{_side}", "kind": "tuple", "n": 3, "label": "Metal–semiconductor contact", "unit": "φB eV, A*maj, A*min A/cm²K²",
         "help": "Schottky contact. A*min = 0 switches the minority-carrier path off."},
        {"key": f"tls_{_side}", "kind": "tuple", "n": 5, "label": "Carrier-selective layer",
         "unit": "φB,el eV, A*el, A*hol A/cm²K², offsets el, hol eV",
         "help": "Selective contact layer (TLS): collects one carrier over a barrier; the other crosses a larger one."},
        {"key": f"contact_rv_{_side}", "kind": "float", "label": "Vertical resistance under contacts", "unit": "Ω·cm²",
         "help": "Resistance in series under every contact of this face."},
        {"key": f"skin_rv_{_side}", "kind": "float", "label": "Vertical resistance of the layer", "unit": "Ω·cm²",
         "help": "Resistance through the conducting surface layer, at every node (contacted or not)."},
        {"key": f"metal_{_side}", "kind": "float", "label": "Metal sheet resistance", "unit": "Ω/sq",
         "help": "Lateral resistance of the metal on the contacts of this face. 0: ideal metal."},
    ]})

for _side in ("front", "rear"):
    _g = [g for g in PHYSICS_GROUPS if g["id"] == "surface_" + _side][0]
    _g["fields"] += [
        {"key": f"skin_j0_{_side}", "kind": "rows", "n": 2, "label": "J01 against injection", "unit": "Δn cm⁻³ or V, factor", "default": [],
         "help": "A table of factors on the J01 of this face: one line per point, the excess density Δn at the surface (or the local voltage, "
                 "as chosen under Both faces) and the factor. Empty: J01 as entered."},
        {"key": f"ms_image_{_side}", "kind": "tuple", "n": 3, "n_ok": [2, 3], "label": "Image-force lowering of the Schottky barrier",
         "unit": "N cm⁻³, ψbi V[, εr]", "default": [],
         "help": "Lowers the barrier of the metal–semiconductor contact of this face by the image force: the doping under the contact, the "
                 "built-in potential and, optionally, the relative permittivity. Needs the metal–semiconductor contact. Empty: none."},
        {"key": f"tls_n_{_side}", "kind": "tuple", "n": 5, "label": "Carrier-selective layer of the electron contacts",
         "unit": "φB,el eV, A*el, A*hol A/cm²K², offsets el, hol eV", "default": [],
         "help": "A second carrier-selective layer for the electron contacts of this face (an interdigitated face); the layer above then acts "
                 "on its hole contacts only. Needs that layer. Empty: one layer for every contact."},
        {"key": f"metal_links_{_side}", "kind": _SEL, "label": "Metal lines run along", "options": ["x", "y", "xy"],
         "names": ["x (across the columns)", "y (along the rows)", "both (a metal sheet)"], "default": "x",
         "help": "How the resistive metal of this face carries current between its nodes: lines along x, lines along y, or a sheet."},
        {"key": f"metal_pad_{_side}", "kind": _SEL, "label": "Metal taken out at", "options": ["x0", "x1", "y0", "y1", "a/b"],
         "names": ["the edge x = 0", "the edge x = W", "the edge y = 0", "the edge y = L", "holes at x = 0, electrons at x = W"], "default": "x0",
         "help": "The edge of the unit cell where the resistive metal of this face reaches its busbar (its pad)."},
    ]

SURFACE_EXAMPLES = [
    {"id": "siox", "name": "SiOx", "srh": [20.0, 2.0], "charge": 2e11},
    {"id": "alox", "name": "AlOx", "srh": [200.0, 20.0], "charge": -5e12},
    {"id": "sinx", "name": "SiNx", "srh": [50.0, 5.0], "charge": 5e12},
]
# Provenance (not shown on the page): values proposed by Sebastian Bonilla on 8 Nov 2026 as illustrative examples; not from a paper.
SURFACE_EXAMPLES_SOURCE = ("Illustrative values of the usual order of magnitude for this passivation layer (Sn0, Sp0 in cm/s; Qf in cm⁻², "
                           "sign as typed); they are not taken from a paper.")

PHYSICS_PRESETS = [
    {"id": "pc3d", "name": "PC3D v1.7 (original)", "set": {"radiative": "off", "b_low": "trupke2003_300K", "intrinsic": "pc3d",
        "mobility": "pc3d", "bgn": "none", "ni_model": "input", "skin_nieff": 0.0}},
    {"id": "modern", "name": "Modern silicon (all models on)", "set": {"radiative": "altermatt2005", "intrinsic": "niewelt2022",
        "mobility": "klaassen1992", "bgn": "schenk1998", "ni_model": "couderc2014", "skin_nieff": 0.0}},
    {"id": "modern_fixed_ni", "name": "Modern silicon, constant B_low, fixed surface ni,eff", "set": {"radiative": "blow_constant", "intrinsic": "niewelt2022",
        "mobility": "klaassen1992", "bgn": "schenk1998", "ni_model": "couderc2014", "skin_nieff": "ni"}},
]


#: the physics a new case starts with (Gate G12): the most recent silicon models; "pc3d" is the original PC3D v1.7 set
DEFAULT_PHYSICS_PRESET = "modern"


def physics_preset(pid: str) -> dict:
    return [p for p in PHYSICS_PRESETS if p["id"] == pid][0]


def apply_physics_preset(case: dict, pid: str) -> dict:
    """Set the silicon models of a case to a preset (the other physics options are not changed)."""
    for k, v in physics_preset(pid)["set"].items():
        case["physics"][k] = float(case["device"]["ni"]) if v == "ni" else v
    return case


def _physics_defs():
    return [f for g in PHYSICS_GROUPS for f in g["fields"]]


#: the physics options that make the engine's transport coefficients depend on position, and their plain (constant) value;
#: with either one active the current-density maps of the fields explorer are not offered (Gate G16)
CURRENT_PLAIN = (("mobility", "pc3d"), ("bgn", "none"))


def currents_unavailable(ph) -> dict | None:
    """The options of a Physics object that remove the current maps, as data and as one sentence; None when there is none.
    Labels and names are those of the Physics tab (read from its definitions)."""
    defs = {f["key"]: f for f in _physics_defs()}
    active = []
    for key, plain in CURRENT_PLAIN:
        value = getattr(ph, key)
        if value != plain:
            f = defs[key]
            active.append({"key": key, "label": f["label"], "value": value, "name": f["names"][f["options"].index(value)],
                           "plain": f["names"][f["options"].index(plain)]})
    if not active:
        return None
    on = "; ".join(f"{a['label']}: {a['name']}" for a in active)
    back = "; ".join(f"{a['label']}: {a['plain']}" for a in active)
    msg = (f"Current-density maps are not available: {on}. With these options the transport coefficients of the solver change with "
           f"position, so the constant-diffusivity formula for the currents would be wrong. All other fields are shown. "
           f"For the current maps choose {back} in the Physics tab.")
    return {"options": active, "message": msg}


def _to_plain(v):
    if isinstance(v, tuple):
        return [_to_plain(x) for x in v]
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v


def _scaled_out(f, rows):
    """Engine values of a table in the units of the form: ``v / scale`` per column, cleaned of the rounding of the division."""
    sc = f.get("scale")
    if not sc:
        return rows
    return [[float("%.12g" % (v / s)) for v, s in zip(r, sc)] for r in rows]


def physics_to_case(ph) -> dict:
    out = {}
    for f in _physics_defs():
        if f["kind"] == "named":                      # Gate G54: ((name, value), ...) as the values in the order of the names
            d = dict(getattr(ph, f["key"]))
            out[f["key"]] = [float(d[n]) for n in f["names"]] if set(d) == set(f["names"]) else ([] if not d else [float(d.get(n, math.nan)) for n in f["names"]])
            continue
        v = _to_plain(getattr(ph, f["key"]))
        out[f["key"]] = _scaled_out(f, v) if f["kind"] == "rows" else v
    return out


def physics_defaults() -> dict:
    """The engine's default of every option added in 0.34, in the form the case holds."""
    from picaflor.physics import Physics
    d = Physics()
    return {k: _to_plain(getattr(d, k)) for k in NEW_PHYSICS_KEYS}


def physics_from_case(base_phys, pc) -> object:
    """Apply the shown physics options to the base device's Physics object, and check them."""
    if not isinstance(pc, dict):
        return base_phys
    kw = {}
    for f in _physics_defs():
        k = f["key"]
        if k not in pc:
            continue
        v, label = pc[k], f["label"]
        if f["kind"] == _SEL:
            if v not in f["options"]:
                raise CaseError(f"{label}: {v!r} is not one of the choices.")
            kw[k] = v
        elif f["kind"] == "float":
            kw[k] = _num(v, label)
        elif f["kind"] == "defects":
            if not isinstance(v, list):
                raise CaseError(f"{label} must be a list of impurities with their densities.")
            from picaflor import tmodels
            rows = []
            for r in v:
                if not isinstance(r, list) or len(r) != 2 or r[0] not in tmodels.DEFECTS:
                    raise CaseError(f"{label}: each line is an impurity of the table and its density in cm⁻³.")
                dens = _num(r[1], f"{label}, density of {r[0]}", lo=0)
                if dens > 0:
                    rows.append((r[0], dens))
            kw[k] = tuple(rows)
        elif f["kind"] == "bool":                     # Gate G54
            if not isinstance(v, bool):
                raise CaseError(f"{label} is on or off.")
            kw[k] = v
        elif f["kind"] == "named":                    # Gate G54: n numbers in the order of the names, or empty
            if not isinstance(v, list) or (v and len(v) != f["n"]):
                raise CaseError(f"{label} needs {f['n']} numbers ({f['unit']}), or leave it empty.")
            kw[k] = tuple((n, _num(x, label)) for n, x in zip(f["names"], v)) if v else ()
        elif f["kind"] == "tuple" and f.get("n_ok") and isinstance(v, list) and len(v) in f["n_ok"]:
            kw[k] = tuple(_num(x, label) for x in v)
        elif f["kind"] == "tuple":
            if not isinstance(v, list):
                raise CaseError(f"{label} must be a list of {f['n']} numbers, or empty.")
            if v:
                if len(v) != f["n"]:
                    raise CaseError(f"{label} needs {f['n']} numbers ({f['unit']}), or leave it empty.")
                kw[k] = tuple(_num(x, label) for x in v)
            else:
                kw[k] = ()
        elif f["kind"] == "rows":
            if not isinstance(v, list):
                raise CaseError(f"{label} must be a list of rows.")
            rows = []
            if f.get("max_rows") and len(v) > f["max_rows"]:
                raise CaseError(f"{label} has more than {f['max_rows']} lines.")
            sc = f.get("scale") or [1.0] * f["n"]
            for r in v:
                if not isinstance(r, list) or len(r) != f["n"]:
                    raise CaseError(f"{label}: each line needs {f['n']} numbers ({f['unit']}).")
                rows.append(tuple(_num(x, label) * s for x, s in zip(r, sc)))
            kw[k] = tuple(rows)
            if k == "bulk_tau_table" and rows:
                if any(r[0] <= 0 for r in rows):
                    raise CaseError(f"{label}: every excess density must be above 0.")
                if any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
                    raise CaseError(f"{label}: the excess densities must increase from line to line.")
                if any(r[1] <= 0 for r in rows):
                    raise CaseError(f"{label}: every lifetime must be above 0.")
    try:
        return replace(base_phys, **kw).check()
    except ValueError as e:
        raise CaseError(f"Physics options: {e}") from e


# ---------------------------------------------------------------- device <-> case
def _f(x):
    return float(x)


def _surface_to_case(s, dim3=False):
    cols = []
    for i in range(N_COL):
        c = {"width": _f(s.col_widths[i]), "unit": str(s.col_units[i])}
        for key, attr in REGION_FIELDS:
            c[key] = _f(np.asarray(getattr(s, attr))[0, i])
        cols.append(c)
    out = {"columns": cols}
    if dim3:
        out["rows"] = [{"length": _f(s.row_lengths[j]), "unit": str(s.row_units[j])} for j in range(N_ROWS)]
        out["grid"] = {key: [[_f(v) for v in row] for row in np.asarray(getattr(s, attr))[:N_ROWS, :N_COL]]
                       for key, attr in REGION_FIELDS}
    return out


#: the number of points of every I–V analysis in a new case (the device files carry their own count, which is not used)
TASK_POINTS = 30


def case_name(name: str) -> str:
    """A case name without a file ending: a name is not a file name, so ".txt" and ".json" are left off."""
    s = str(name or "").strip()
    while re.search(r"\.(txt|json)$", s, re.I):
        s = re.sub(r"\.(txt|json)$", "", s, flags=re.I).strip()
    return s


def _features():
    from . import features
    return features


def device_to_case(dev: PC3DDevice, base: str, name: str = "") -> dict:
    """The case that ``build_device`` turns back into ``dev`` (for the fields the interface shows)."""
    il = dev.illumination
    return {
        "version": 1,
        "dimension": "3D" if dev.enable3d else "2D",
        "name": case_name(name or base),
        "base": base,
        "description": dev.description,
        "device": {
            "width_mm": _f(dev.width_mm), "length_mm": _f(dev.length_mm), "height_um": _f(dev.height_um), "temperature_c": _f(dev.temperature_c),
            "series_r": _f(dev.series_r), "type": "p" if dev.doping >= 0 else "n", "doping_abs": abs(_f(dev.doping)),
            "si_diffusivities": bool(dev.si_diffusivities), "dn": _f(dev.dn_entered), "dp": _f(dev.dp_entered),
            "ni": _f(dev.ni), "tau_n": _f(dev.tau_n_entered), "tau_n_units": dev.tau_n_units,
            "tau_p": _f(dev.tau_p_entered), "tau_p_units": dev.tau_p_units, "ca": _f(dev.ca),
        },
        "front": _surface_to_case(dev.front, dev.enable3d),
        "rear": _surface_to_case(dev.rear, dev.enable3d),
        "illumination": {"spectrum_select": il.spectrum_select, "front_suns": _f(il.front_suns),
                         "rear_suns": _f(il.rear_suns), **light_extra_to_case(il)},
        "pc3d_models": _plain_models(dev),
        "physics": physics_to_case(dev.physics),
        "optics_model": _features().optics_model_to_case(dev),
        "light_shape": _features().light_shape_to_case(dev),
        "defects": _features().defects_to_case(dev),
        "numerics": {"resolution": dev.resolution if dev.resolution == "Auto" else int(dev.resolution),
                     "convergence": _f(dev.convergence), "legacy": False, "workers": 1},
        "tasks": {
            "light_iv": {"on": True, "n": TASK_POINTS},
            "dark_iv": {"on": True, "n": TASK_POINTS, "vmax": _f(dev.dark_iv_max)},
            "pseudo_iv": {"on": True, "n": TASK_POINTS},
            "suns_voc": {"on": True, "n": TASK_POINTS},
            "eqe": {"on": True, "method": "Fast", "side": dev.eqe_side, "bias": _f(dev.eqe_bias),
                    "min": _f(dev.eqe_min_lambda), "max": _f(dev.eqe_max_lambda), "steps": int(dev.eqe_steps)},
            "qss": {"on": False, "gmin": 1e16, "gmax": 1e21, "n": 8},
            "tempco": {"on": False, "delta": 1.0},
            "rs_mpp": {"on": False},
            "reverse": {"on": False, "vmin": -1.0, "n": 8, "light": False},
            "lambertian": {"on": False, "n": ""},
        },
    }


def new_case_from_base(base: str, name: str = "", modern: bool = True) -> dict:
    """A new case from a device file. It starts with the modern silicon models (``modern=False``: the file's own physics,
    which is what a PC3D file that is opened from disk keeps)."""
    c = device_to_case(load_base(base), base, name)
    return apply_physics_preset(c, DEFAULT_PHYSICS_PRESET) if modern else c


def _num(v, label, lo=None, hi=None, integer=False, strict_lo=False):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise CaseError(f"{label} must be a number.")
    if lo is not None and (v <= lo if strict_lo else v < lo):
        raise CaseError(f"{label} must be {'above' if strict_lo else 'at least'} {lo:g}.")
    if hi is not None and v > hi:
        raise CaseError(f"{label} must be at most {hi:g}.")
    if integer and int(v) != v:
        raise CaseError(f"{label} must be a whole number.")
    return int(v) if integer else float(v)


#: limits of the per-region inputs: key -> (label, lo, hi)
REGION_LIMITS = {"contact": ("contact resistivity", 0, None), "sheet_rho": ("sheet resistance", None, None),
                 "trans": ("transmission", 0, 100), "haze": ("haze", 0, 100), "spec_ref": ("specular reflectance", 0, 100),
                 "diff_ref": ("diffuse reflectance", 0, 100), "jo1": ("J01", 0, None), "jo2": ("J02", 0, None),
                 "gsh": ("Gsh", 0, None)}


def _surface_from_case(spec, side_case, label, dim3=False):
    cols = side_case.get("columns") if isinstance(side_case, dict) else None
    if not isinstance(cols, list) or len(cols) != N_COL:
        raise CaseError(f"The {label} surface needs {N_COL} columns.")
    widths, units = [], []
    arrays = {key: np.array(getattr(spec, attr), dtype=float, copy=True) for key, attr in REGION_FIELDS}
    for i, c in enumerate(cols):
        tag = f"{label} column {i + 1}"
        u = c.get("unit")
        if u not in UNITS:
            raise CaseError(f"{tag}: the unit {u!r} is not one of {', '.join(UNITS)}.")
        widths.append(_num(c.get("width"), f"{tag} width", lo=0))
        units.append(u)
        if dim3:
            continue                                  # in 3D the region tables below hold the properties
        for key, (lab, lo, hi) in REGION_LIMITS.items():
            arrays[key][0, i] = _num(c.get(key), f"{tag} {lab}", lo=lo, hi=hi)
    extra = {}
    if dim3:
        rows = side_case.get("rows")
        if not isinstance(rows, list) or len(rows) != N_ROWS:
            raise CaseError(f"The {label} surface needs {N_ROWS} rows in a 3D case.")
        lens, runits = [], []
        for j, r in enumerate(rows):
            tag = f"{label} row {j + 1}"
            u = r.get("unit")
            if u not in UNITS:
                raise CaseError(f"{tag}: the unit {u!r} is not one of {', '.join(UNITS)}.")
            lens.append(_num(r.get("length"), f"{tag} length", lo=0))
            runits.append(u)
        grid = side_case.get("grid")
        if not isinstance(grid, dict):
            raise CaseError(f"The {label} surface needs the region tables in a 3D case.")
        for key, (lab, lo, hi) in REGION_LIMITS.items():
            t = grid.get(key)
            if not isinstance(t, list) or len(t) != N_ROWS or any(not isinstance(r, list) or len(r) != N_COL for r in t):
                raise CaseError(f"{label} {lab}: the table must have {N_ROWS} rows of {N_COL} numbers.")
            for j in range(N_ROWS):
                for i in range(N_COL):
                    arrays[key][j, i] = _num(t[j][i], f"{label} {lab}, row {j + 1}, column {i + 1}", lo=lo, hi=hi)
        extra = {"row_lengths": lens, "row_units": runits}
    return replace(spec, col_widths=widths, col_units=units, **extra, **arrays)


# ---------------------------------------------------------------- example layouts (IBC 2D line contacts, IBC 3D point contacts)
#: values offered for the number of Fourier harmonics (Problem tab); "Auto" lets picaflor choose from the geometry
RESOLUTIONS = ["Auto", 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80]
EXAMPLES = [
    {"id": "ibc2d", "name": "IBC cell, line contacts (2D)",
     "text": "Interdigitated back contact, n-type wafer. Stripes of emitter, gap and BSF with halos and line contacts "
             "(example notebook 4). Illustrative values."},
    {"id": "ibc3d", "name": "IBC cell, point contacts (3D)",
     "text": "The same cell with circular point contacts on a square lattice: a 3D solve (example notebook 4, section 7). "
             "Illustrative values."},
]


def layouts_spec():
    return _layouts.LAYOUT_KINDS


def layout_params(kind, raw):
    """Validated parameters of an example layout; raises ``CaseError`` with a plain message."""
    if kind not in _layouts.LAYOUT_KINDS:
        raise CaseError(f"Unknown layout kind {kind!r}.")
    if not isinstance(raw, dict):
        raise CaseError("The layout parameters must be a JSON object.")
    out = {}
    for f in _layouts.LAYOUT_KINDS[kind]["fields"]:
        out[f["key"]] = _num(raw.get(f["key"], f["default"]), f["label"], lo=f["lo"], hi=f["hi"])
    W = out["pitch_mm"] / 2
    e_end = out["emitter_fraction"] * W
    gap = out["gap_um"] / 1000
    if e_end + gap >= W:
        raise CaseError("The emitter and the gap together fill the whole half-pitch; reduce the emitter fraction or the gap.")
    room = min(e_end, W - e_end - gap)
    if kind == "ibc2d":
        if out["contact_um"] / 2000 >= room:
            raise CaseError("A contact is wider than the emitter or the BSF it sits on; reduce its width.")
        if out["halo_um"] / 2000 >= W / 2:
            raise CaseError("The halos of the two contacts would meet; reduce the halo width.")
    elif out["radius_um"] / 1000 >= room:
        raise CaseError("The contact radius is larger than the emitter or the BSF it sits on; reduce the radius.")
    return out


#: the free layout: limits of the editor (the engine decides what it can solve)
MAX_FREE_FEATURES = 40
PROPS_LIMITS = {"contact": (0.0, 1e6, "contact resistivity (mΩ·cm²)"), "sheet_rho": (-1e6, 1e6, "sheet resistance (Ω/sq)"),
                "trans": (0.0, 100.0, "transmission (%)"), "haze": (0.0, 100.0, "haze (%)"), "spec_ref": (0.0, 100.0, "specular reflectance (%)"),
                "diff_ref": (0.0, 100.0, "diffuse reflectance (%)"), "jo1": (0.0, 1e9, "J01 (fA/cm²)"), "jo2": (0.0, 1e9, "J02 (nA/cm²)"),
                "gsh": (0.0, 1e9, "Gsh (mS/cm²)")}


def _free_props(raw, where):
    if not isinstance(raw, dict):
        raise CaseError(f"{where}: the properties must be a JSON object.")
    return {k: _num(raw.get(k, 0.0), f"{where}, {lab}", lo=lo, hi=hi) for k, (lo, hi, lab) in PROPS_LIMITS.items()}


def free_layout_spec(raw):
    """A checked free layout (Gate G40): sizes in mm, background and features of each face. Raises ``CaseError``."""
    if not isinstance(raw, dict):
        raise CaseError("The free layout must be a JSON object.")
    out = {"width_mm": _num(raw.get("width_mm"), "Layout width", lo=0.001, hi=1000.0, strict_lo=True),
           "length_mm": _num(raw.get("length_mm"), "Layout length", lo=0.001, hi=1000.0, strict_lo=True)}
    W, L = out["width_mm"], out["length_mm"]
    for side, nm in (("front", "Front"), ("rear", "Rear")):
        face = raw.get(side) or {}
        feats = face.get("features") or []
        if not isinstance(feats, list) or len(feats) > MAX_FREE_FEATURES:
            raise CaseError(f"{nm} layout: at most {MAX_FREE_FEATURES} features.")
        fo = []
        for i, f in enumerate(feats, 1):
            where = f"{nm} feature {i}"
            if not isinstance(f, dict) or f.get("shape") not in ("rect", "circle"):
                raise CaseError(f"{where}: a feature is a rectangle or a circle.")
            name = str(f.get("name", ""))[:40]
            if f["shape"] == "rect":
                g = {k: _num(f.get(k), f"{where}, {k}", lo=-1000.0, hi=1000.0) for k in ("x0", "x1", "y0", "y1")}
                if not (g["x1"] > g["x0"] and g["y1"] > g["y0"]):
                    raise CaseError(f"{where}: x1 must be above x0 and y1 above y0.")
                if g["x1"] <= 0 or g["x0"] >= W or g["y1"] <= 0 or g["y0"] >= L:
                    raise CaseError(f"{where}: the rectangle lies outside the cell (0 to {W:g} mm by 0 to {L:g} mm).")
            else:
                g = {k: _num(f.get(k), f"{where}, {k}", lo=-1000.0, hi=1000.0) for k in ("cx", "cy")}
                g["r"] = _num(f.get("r"), f"{where}, radius", lo=0.0, hi=1000.0, strict_lo=True)
            fo.append({"shape": f["shape"], "name": name, **g, "props": _free_props(f.get("props") or {}, where)})
        out[side] = {"background": _free_props(face.get("background") or {}, f"{nm} background"), "features": fo}
    return out


def layout_from_case(case):
    lay = case.get("layout")
    if lay is None:
        return None
    if not isinstance(lay, dict):
        raise CaseError("The layout must be a JSON object.")
    kind = lay.get("kind")
    if kind == "free":
        return kind, free_layout_spec(lay.get("free"))
    return kind, layout_params(kind, lay.get("params", {}))


def free_from_case(case):
    """The case with its layout as a free layout: an example layout's features carried over exactly, or, for a 2D case without
    a layout, its columns as rectangles (the engine's ``device_layouts``), a start for drawing."""
    import copy as _copy
    c = _copy.deepcopy(case)
    lay = layout_from_case(c)
    if lay is not None and lay[0] == "free":
        return c
    if lay is not None:
        dev = build_device(c)
        spec = _layouts.spec_of_layouts(dev.front_layout, dev.rear_layout, dev.width_mm, dev.length_mm)
    else:
        if c.get("dimension") == "3D":
            raise CaseError("A free layout starts from a 2D case or from one of the example layouts; choose 2D in the Geometry tab first.")
        dev = build_device(c)
        from picaflor.layout import device_layouts
        f, r = device_layouts(dev.fitted())                       # the columns of the case as rectangles
        spec = _layouts.spec_of_layouts(f, r, dev.width_mm, dev.length_mm)
    c["layout"] = {"kind": "free", "free": spec}
    return c


#: the examples of the Start tab: ordinary cases of the one workflow (dimension, columns, rows, region tables)
UI_EXAMPLES = [
    {"id": "perc", "name": "PERC", "text": "Illustrative 2D PERC cell (picaflor example 1): p-type, local rear contacts."},
    {"id": "topcon", "name": "TOPCon", "text": "Illustrative 2D TOPCon cell (picaflor example 2): n-type, fingers on both faces."},
    {"id": "shj", "name": "SHJ", "text": "Illustrative 2D silicon heterojunction cell: n-type, a-Si passivation on both faces. "
                                          "The numbers are illustrative, typical-order values chosen for this example; no reference is claimed."},
    {"id": "ibc-2d", "name": "IBC-2D", "text": "Interdigitated back contact cell, 2D: five rear columns (p contact, emitter, gap, BSF, n contact). "
                                              "Example notebook 4 without the halos around the contacts, which need seven stripes. Illustrative values."},
    {"id": "ibc-3d", "name": "IBC-3D", "text": "Interdigitated back contact cell with point contacts, 3D: 5 × 5 rear regions. "
                                              "Example notebook 4, section 7, with a square region of equal area in place of each round contact. Illustrative values."},
]
SHJ_DESCRIPTION = ("Illustrative 2D silicon heterojunction cell (derived from the TOPCon 2D example): n-type 150 µm, a-Si passivation "
                   "and TCO on both faces. The numbers (J01 3 fA/cm² on the free surface and 30 fA/cm² under the fingers, TCO sheet "
                   "resistance 80 Ω/sq, contact resistivity 3 mΩ·cm²) are illustrative, typical-order values chosen for this example, not taken from a reference.")


def _ibc_case(eid):
    base = "PERC 2D.txt"
    dev = replace(load_base(base), height_um=160.0, doping=-2e15, tau_n_entered=3.0, tau_n_units="ms",
                  tau_p_entered=3.0, tau_p_units="ms", series_r=0.0)
    ex = [e for e in UI_EXAMPLES if e["id"] == eid][0]
    if eid == "ibc-2d":
        prm = {**_layouts.default_params("ibc2d"), "halo_um": 0.0}
        dev = _layouts.ibc2d_table_device(dev, prm)
    else:
        prm = _layouts.default_params("ibc3d")
        dev = _layouts.ibc3d_table_device(dev, prm)
    c = apply_physics_preset(device_to_case(dev, base, ex["name"]), DEFAULT_PHYSICS_PRESET)
    c["description"] = ex["text"]
    return c


def _shj_case():
    c = new_case_from_base("TOPCon 2D.txt")
    c["name"] = "SHJ"
    for side, sheet in (("front", 80.0), ("rear", -80.0)):
        for col in c[side]["columns"]:
            col["sheet_rho"] = sheet
            if col["contact"] > 0:
                col["contact"], col["jo1"] = 3.0, 30.0
            else:
                col["jo1"] = 3.0
    c["description"] = SHJ_DESCRIPTION
    return c


def example_case(eid: str) -> dict:
    """A new case for an example of the Start tab, or for one of the older layout examples (``ibc2d``, ``ibc3d``)."""
    if eid in ("perc", "topcon"):
        return new_case_from_base("PERC 2D.txt" if eid == "perc" else "TOPCon 2D.txt")
    if eid == "shj":
        return _shj_case()
    if eid in ("ibc-2d", "ibc-3d"):
        return _ibc_case(eid)
    if eid not in [e["id"] for e in EXAMPLES]:
        raise CaseError(f"Unknown example {eid!r}.")
    base = "PERC 2D.txt"
    dev = replace(load_base(base), height_um=160.0, doping=-2e15, tau_n_entered=3.0, tau_n_units="ms",
                  tau_p_entered=3.0, tau_p_units="ms", series_r=0.0)
    ex = [e for e in EXAMPLES if e["id"] == eid][0]
    c = apply_physics_preset(device_to_case(dev, base, ex["name"]), DEFAULT_PHYSICS_PRESET)
    prm = _layouts.default_params(eid)
    c["layout"] = {"kind": eid, "params": prm}
    c["device"]["width_mm"] = prm["pitch_mm"] / 2
    c["description"] = ex["text"]
    return c


# ---------------------------------------------------------------- a spectral transmission copied from picaflor-s (Gate G40)
def spectral_of(case):
    """The checked ``case["spectral_transmission"]``: ``{side: {"lambdas", "transmission", "source"}}`` or ``{}``."""
    raw = case.get("spectral_transmission")
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict) or not set(raw) <= {"front", "rear"}:
        raise CaseError("The copied spectral transmission must be given for the front, the rear or both.")
    out = {}
    for side, d in raw.items():
        nm = side.capitalize()
        if not isinstance(d, dict) or not isinstance(d.get("lambdas"), list) or not isinstance(d.get("transmission"), list) \
                or len(d["lambdas"]) != len(d["transmission"]) or not d["lambdas"]:
            raise CaseError(f"{nm} spectral transmission: give the wavelengths and the transmissions, one for each.")
        lam = [_num(v, f"{nm} spectral transmission, wavelength", lo=1.0, hi=10000.0) for v in d["lambdas"]]
        tr = [_num(v, f"{nm} spectral transmission, transmission (%)", lo=0.0, hi=100.0) for v in d["transmission"]]
        out[side] = {"lambdas": lam, "transmission": tr, "source": str(d.get("source", ""))[:400]}
    return out


def apply_spectral_of(dev, case):
    """The device with the copied spectral transmission columns, through ``picaflor.coupling.apply_spectral``."""
    st = spectral_of(case)
    if not st:
        return dev
    from picaflor.coupling import SurfaceParameters, apply_spectral
    for side, d in st.items():
        sp = SurfaceParameters(jo1=0.0, jo2=0.0, gsh=0.0, sheet_rho=0.0, lambdas=tuple(d["lambdas"]), transmission=tuple(d["transmission"]))
        try:
            dev = apply_spectral(dev, side, sp)
        except ValueError as e:
            raise CaseError(f"The copied {side} spectral transmission does not fit the spectral table of the device file: {e}.") from e
    return dev


def layout_geometry(dev):
    """Both faces of a layout device for drawing: background and features in mm, with the kind of each region."""
    def kind(pr):
        return "contact" if pr.contact > 0 else ("p" if pr.sheet_rho > 0 else ("n" if pr.sheet_rho < 0 else "none"))

    def face(lay):
        out = {"background": kind(lay.background), "features": []}
        for ft in lay.features:
            if hasattr(ft, "r"):
                out["features"].append({"shape": "circle", "name": ft.name, "cx": ft.cx, "cy": ft.cy, "r": ft.r,
                                        "kind": kind(ft.props), "jo1": ft.props.jo1})
            else:
                out["features"].append({"shape": "rect", "name": ft.name, "x0": ft.x0, "x1": ft.x1, "y0": ft.y0,
                                        "y1": ft.y1, "kind": kind(ft.props), "jo1": ft.props.jo1})
        return out
    return {"front": face(dev.front_layout), "rear": face(dev.rear_layout), "width_mm": dev.width_mm,
            "length_mm": dev.length_mm}


#: the spectra the Optics tab offers (Gate G49): the table of the device file, or a spectrum of ASTM G173 through the engine
STANDARD_SPECTRA = {"table": "The table of the device file", "AM1.5G": "AM1.5G (ASTM G173, global tilt, 1000 W/m²)",
                    "AM1.5D": "AM1.5D (ASTM G173, direct and circumsolar, 900 W/m²)",
                    # Gate G54: the third spectrum of ASTM G173, and a spectrum of one's own
                    "extraterrestrial": "AM0 (ASTM G173, extraterrestrial, its integral)", "own": "A spectrum of one's own"}
MAX_OWN_LINES = 5000
OWN_RANGE = (280.0, 4000.0)


def own_spectrum_of(ti: dict):
    """(wavelengths nm, irradiance W/m²/nm, bin centres nm) of a spectrum of one's own (Gate G54), checked."""
    rows = (ti or {}).get("own_spectrum")
    if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_OWN_LINES:
        raise CaseError("A spectrum of one's own needs 2 to %d lines, each a wavelength in nm and a spectral irradiance in W/m² per nm." % MAX_OWN_LINES)
    lam, irr = [], []
    for k, r in enumerate(rows, 1):
        if not isinstance(r, (list, tuple)) or len(r) != 2:
            raise CaseError(f"Spectrum of one's own, line {k}: give a wavelength and an irradiance.")
        lam.append(_num(r[0], f"Spectrum of one's own, line {k}, wavelength", lo=0, strict_lo=True))
        irr.append(_num(r[1], f"Spectrum of one's own, line {k}, irradiance", lo=0))
    if any(b <= a for a, b in zip(lam, lam[1:])):
        raise CaseError("Spectrum of one's own: the wavelengths must increase from line to line.")
    step = _num((ti or {}).get("step", 0.0), "Bin width of the spectrum", lo=1, hi=100)
    lo, hi = max(lam[0], OWN_RANGE[0]), min(lam[-1], OWN_RANGE[1])
    from picaflor.spectra import grid
    try:
        centres = grid(step, lo, hi)
    except ValueError:
        raise CaseError("Spectrum of one's own: the bins of this width give fewer than three rows between %g and %g nm." % (lo, hi)) from None
    return np.array(lam), np.array(irr), centres


def standard_spectrum_of(ti: dict):
    """(name, step) of the chosen standard spectrum, or None for the table of the device file. ``step`` None keeps the
    table's wavelengths (each row takes the spectrum's power in its bin); a number is the width of the bins in nm."""
    std = (ti or {}).get("standard", "table")
    if std in (None, "table"):
        return None
    if std not in STANDARD_SPECTRA:
        raise CaseError("The spectrum is the table of the device file, AM1.5G, AM1.5D, AM0 or one's own.")
    if std == "own":
        own_spectrum_of(ti)
        return "own", float(ti["step"])
    step = _num((ti or {}).get("step", 0.0), "Bin width of the spectrum", lo=0, hi=100)
    if 0 < step < 1:
        raise CaseError("The bin width of the spectrum is 0 (the table's own wavelengths) or 1 to 100 nm.")
    return std, (None if step == 0 else step)


def _with_standard_spectrum(dev, ti):
    s = standard_spectrum_of(ti)
    if s is None:
        return dev
    try:
        if s[0] == "own":                              # Gate G54: the engine's table of a spectral irradiance
            from picaflor.data import spectrum_table
            lam, irr, centres = own_spectrum_of(ti)
            return dev.with_spectrum(spectrum_table(lam, irr, centres))
        return dev.with_spectrum(s[0], step=s[1])
    except (ValueError, TypeError) as e:
        raise CaseError(f"The spectrum could not be built: {e}") from e


# ---------------------------------------------------------------- Gate G54: the further inputs of the device file
#: the monochromatic light (Optics tab), as the case holds it: key -> (label, lo, hi)
LIGHT_EXTRA = {"mono_lambda": ("Wavelength of the monochromatic light", 250.0, 1500.0),
               "front_power": ("Monochromatic power on the front", 0.0, 10.0),
               "rear_power": ("Monochromatic power on the rear", 0.0, 10.0)}
#: PC3D's optical filter: key -> (label, lo, hi); ``filter_on`` is its switch
FILTER_EXTRA = {"filter_bandgap": ("Band gap of the filter", 0.5, 4.0), "filter_edge": ("Width of the filter's edge", 0.001, 2.0),
                "filter_subgap": ("Loss of the filter below its band gap", 0.0, 100.0)}
#: PC3D's temperature and doping models and the damping of the defect rates (Bulk tab), as the case holds them in
#: ``case["pc3d_models"]``: key -> (device field, shape, label)
PC3D_MODELS = {"temperature_model": ("enable_temperature_model", "switch", "PC3D's temperature model"),
               "temp_ni_model": ("temp_ni_model", (3, 2), "Intrinsic density against temperature (three points)"),
               "temp_optics_model": ("temp_optics_model", 2, "Band gap against temperature (Varshni β, γ)"),
               "temp_exponent": ("temp_exponent", 0, "Exponent of the lifetimes against temperature"),
               "temp_surface_model": ("temp_surface_model", 3, "Exponents of J01, J02 and Gsh on ni"),
               "doping_model": ("enable_doping_model", "switch", "PC3D's doping model"),
               "doping_bulk_model": ("doping_bulk_model", 2, "Lifetime against doping (onset, exponent)"),
               "doping_surface_model": ("doping_surface_model", 2, "J01 of undoped regions against doping (Nref, α)"),
               "defect_damping": ("defect_damping", 3, "Damping of the defect rates (point, line, plane)")}


def _plain_models(dev) -> dict:
    out = {}
    for k, (field, shape, _) in PC3D_MODELS.items():
        v = getattr(dev, field)
        out[k] = (v == "Enable") if shape == "switch" else (float(v) if shape == 0 else _to_plain(tuple(v)))
    return out


def light_extra_to_case(il) -> dict:
    return {"mono_lambda": _f(il.mono_lambda), "front_power": _f(il.front_power), "rear_power": _f(il.rear_power),
            "filter_on": il.optical_filter == "Enable", "filter_bandgap": _f(il.filter_bandgap), "filter_edge": _f(il.filter_edge),
            "filter_subgap": _f(il.filter_subgap)}


_BASE_EXTRA = {}


def base_extras(base):
    """The device file's values of the inputs of Gate G54, in the form of the case (cached by the file's time)."""
    try:
        p = base_path(base)
        key = (p, os.path.getmtime(p))
    except (CaseError, OSError, TypeError):
        return None
    if key not in _BASE_EXTRA:
        dev = load_base(base)
        _BASE_EXTRA[key] = {"illumination": light_extra_to_case(dev.illumination), "pc3d_models": _plain_models(dev), "doping": dev.doping}
    return _BASE_EXTRA[key]


def light_extra_of(ti: dict, il) -> dict:
    """The ``Illumination`` fields of the monochromatic light and of the filter that the case sets (missing or empty: the
    device file's), checked."""
    out = {}
    for k, (label, lo, hi) in LIGHT_EXTRA.items():
        v = (ti or {}).get(k)
        if v not in (None, ""):
            out[k] = _num(v, label, lo=lo, hi=hi, strict_lo=(k == "mono_lambda"))
    return out


def filter_of(ti: dict, il):
    """(enable, bandgap, edge, subgap) of PC3D's optical filter when the case sets it differently from the device file
    (or None)."""
    ti = ti or {}
    on = ti.get("filter_on")
    if on not in (None, "") and not isinstance(on, bool):
        raise CaseError("The optical filter is on or off.")
    vals = {}
    for k, (label, lo, hi) in FILTER_EXTRA.items():
        v = ti.get(k)
        vals[k] = getattr(il, k) if v in (None, "") else _num(v, label, lo=lo, hi=hi)
    enable = (il.optical_filter == "Enable") if on in (None, "") else on
    same = enable == (il.optical_filter == "Enable") and all(vals[k] == getattr(il, k) for k in FILTER_EXTRA)
    return None if same else (enable, vals["filter_bandgap"], vals["filter_edge"], vals["filter_subgap"])


def pc3d_models_of(case: dict, dev) -> dict:
    """The device fields of ``case["pc3d_models"]`` that differ from the device file's (``dev``), checked."""
    raw = case.get("pc3d_models")
    if raw in (None, {}):
        return {}
    if not isinstance(raw, dict):
        raise CaseError("PC3D's models of the device file are not valid.")
    out = {}
    for k, (field, shape, label) in PC3D_MODELS.items():
        if k not in raw or raw[k] in (None, "", []):          # empty: the device file's value
            continue
        v = raw[k]
        if shape == "switch":
            if not isinstance(v, bool):
                raise CaseError(f"{label} is on or off.")
            val = "Enable" if v else "Disable"
        elif shape == 0:
            val = _num(v, label)
        else:
            rows, cols = shape if isinstance(shape, tuple) else (shape, None)
            if not isinstance(v, list) or len(v) != rows:
                raise CaseError(f"{label}: give {rows} {'pairs' if cols else 'numbers'}.")
            if cols:
                if any(not isinstance(r, list) or len(r) != cols for r in v):
                    raise CaseError(f"{label}: each of the {rows} points is a temperature in K and an intrinsic density in cm⁻³.")
                val = tuple(tuple(_num(x, label, lo=0, strict_lo=True) for x in r) for r in v)
            else:
                val = tuple(_num(x, label) for x in v)
        if k == "defect_damping" and not all(0 < x <= 1 for x in val):
            raise CaseError(f"{label}: each number is above 0 and at most 1.")
        if k == "temp_ni_model" and any(b[0] <= a[0] for a, b in zip(val, val[1:])):
            raise CaseError(f"{label}: the temperatures must increase.")
        if val != getattr(dev, field):
            out[field] = val
    return out


def _with_pc3d_models(dev, case, file_doping):
    """PC3D's models of the case on the device; with PC3D's doping model on, the lifetimes and the J01 of undoped regions
    as entered are taken to be those at the device file's doping and follow ``with_doping`` to the doping entered."""
    kw = pc3d_models_of(case, dev)
    if kw:
        dev = replace(dev, **kw)
    if dev.enable_doping_model == "Enable" and dev.doping != file_doping:
        dev = replace(dev, doping=file_doping).with_doping(dev.doping)
    return dev


#: the options of the engine's ``Numerics`` the Problem tab offers with the newer numerics (Gate G54) and their defaults
NUMERICS_ADV = {"outer": ("newton", ("newton", "pc3d")), "surface_solver": ("sparse", ("sparse", "dense", "banded")),
                "mp_context": ("", ("", "spawn", "fork", "forkserver")), "vectorised": (True, None), "continuation": (True, None),
                "table_reference": (True, None), "table_resolution": (True, None), "defect_unknowns": (True, None),
                "reverse_bias": (True, None)}


def numerics_adv_of(n: dict) -> dict:
    out = {}
    for k, (dflt, opts) in NUMERICS_ADV.items():
        if k not in n:
            continue
        v = n[k]
        if opts is None:
            if not isinstance(v, bool):
                raise CaseError(f"The numerical option {k} is on or off.")
        elif v not in opts:
            raise CaseError(f"The numerical option {k} is one of: " + ", ".join(repr(o) for o in opts) + ".")
        if v != dflt:
            out[k] = v
    return out


def reference_device(case: dict) -> PC3DDevice:
    """The ``PC3DDevice`` of a case as entered, at the temperature of its inputs (the Bulk tab's "Temperature"). Raises
    ``CaseError`` with a plain message for unusable inputs. The device the tasks solve is :func:`build_device`."""
    if not isinstance(case, dict):
        raise CaseError("The case is not a JSON object.")
    dev = load_base(case.get("base"))
    if dev.enable3d or dev.front_layout is not None or dev.rear_layout is not None:
        raise CaseError("The base file is a 3D or layout device. Start from a plain 2D device file, or from one of the example layouts.")
    dim = case.get("dimension", "2D")
    if dim not in ("2D", "3D"):
        raise CaseError("The dimension must be 2D or 3D.")
    if dim == "3D" and layout_from_case(case) is not None:
        raise CaseError("A surface layout is not combined with the 3D pattern: choose 2D for the layout cases.")
    d = case.get("device") or {}
    ti = case.get("illumination") or {}
    num = case.get("numerics") or {}
    typ = d.get("type")
    if typ not in ("p", "n"):
        raise CaseError("The wafer type must be p or n.")
    dop = _num(d.get("doping_abs"), "Doping", lo=0, strict_lo=True)
    for key in ("tau_n_units", "tau_p_units"):
        if d.get(key) not in LIFETIME_UNITS:
            raise CaseError(f"The lifetime unit {d.get(key)!r} is not µs or ms.")
    res = num.get("resolution", "Auto")
    if res != "Auto":
        res = _num(res, "Resolution", integer=True, lo=4, hi=80)
    il = replace(dev.illumination,
                 spectrum_select=ti.get("spectrum_select", dev.illumination.spectrum_select),
                 front_suns=_num(ti.get("front_suns"), "Front illumination", lo=0),
                 rear_suns=_num(ti.get("rear_suns"), "Rear illumination", lo=0),
                 **light_extra_of(ti, dev.illumination))                        # Gate G54
    filt = filter_of(ti, dev.illumination)
    file_doping = dev.doping
    if il.spectrum_select not in ("Spectrum", "Mono", "Both", "None"):
        raise CaseError("The spectrum selection is not valid.")
    t = (case.get("tasks") or {})
    eq = t.get("eqe") or {}
    dev = replace(
        dev,
        width_mm=_num(d.get("width_mm"), "Width", lo=0, strict_lo=True),
        length_mm=_num(d.get("length_mm", dev.length_mm), "Cell length", lo=0, strict_lo=True),
        enable3d=(dim == "3D"),
        height_um=_num(d.get("height_um"), "Thickness", lo=0, strict_lo=True),
        temperature_c=_num(d.get("temperature_c"), "Temperature", lo=-100, hi=300),
        series_r=_num(d.get("series_r"), "Series resistance", lo=0),
        doping=dop if typ == "p" else -dop,
        si_diffusivities=bool(d.get("si_diffusivities")),
        dn_entered=_num(d.get("dn"), "Dn", lo=0), dp_entered=_num(d.get("dp"), "Dp", lo=0),
        ni=_num(d.get("ni"), "Intrinsic carrier density", lo=0, strict_lo=True),
        tau_n_entered=_num(d.get("tau_n"), "Electron lifetime", lo=0, strict_lo=True), tau_n_units=d["tau_n_units"],
        tau_p_entered=_num(d.get("tau_p"), "Hole lifetime", lo=0, strict_lo=True), tau_p_units=d["tau_p_units"],
        ca=_num(d.get("ca"), "Auger coefficient", lo=0),
        front=_surface_from_case(dev.front, case.get("front"), "Front", dim == "3D"),
        rear=_surface_from_case(dev.rear, case.get("rear"), "Rear", dim == "3D"),
        illumination=il,
        physics=physics_from_case(dev.physics, case.get("physics")),
        resolution=res,
        convergence=_num(num.get("convergence"), "Convergence goal", lo=1e-12, hi=0.5),
        dark_iv_max=_num((t.get("dark_iv") or {}).get("vmax", dev.dark_iv_max), "Dark I–V highest voltage", lo=0.05, hi=3),
        eqe_side=eq.get("side", dev.eqe_side), eqe_bias=_num(eq.get("bias", dev.eqe_bias), "EQE light bias", lo=0),
        eqe_min_lambda=_num(eq.get("min", dev.eqe_min_lambda), "EQE first wavelength", lo=250, hi=2000),
        eqe_max_lambda=_num(eq.get("max", dev.eqe_max_lambda), "EQE last wavelength", lo=250, hi=2000),
        eqe_steps=_num(eq.get("steps", dev.eqe_steps), "EQE steps", lo=2, hi=200, integer=True),
    )
    dev = _with_pc3d_models(dev, case, file_doping)                         # Gate G54
    dev = _with_standard_spectrum(dev, ti)
    if filt is not None or (dev.illumination.optical_filter == "Enable" and standard_spectrum_of(ti) is not None and standard_spectrum_of(ti)[1] is not None):
        f = filt or (True, dev.illumination.filter_bandgap, dev.illumination.filter_edge, dev.illumination.filter_subgap)
        dev = dev.with_optical_filter(*f)                                       # the filter column of the table in use
    dev = _with_temperature_models(dev, case)
    dev = _with_fca(dev, case)
    _check_bulk_models(dev)
    if dev.eqe_side not in ("Front", "Rear"):
        raise CaseError("The EQE side must be Front or Rear.")
    if dev.eqe_max_lambda <= dev.eqe_min_lambda:
        raise CaseError("The last EQE wavelength must be above the first.")
    ft = _features()
    dev = ft.apply_features(dev, case)
    _check_fca_optics(dev, case)
    if ft.optics_model_of(case) is not None:
        if il.spectrum_select != "Spectrum":
            raise CaseError("With Text-Z or a generation profile the light source of the Optics tab must be the spectrum.")
        if il.rear_suns > 0:
            raise CaseError("With Text-Z or a generation profile the light comes from the front only: set the rear illumination to 0.")
    dev = apply_spectral_of(dev, case)
    lay = layout_from_case(case)
    if lay is not None:
        kind, prm = lay
        try:
            dev = _layouts.apply_layout(dev, kind, prm)
            if kind == "ibc2d" and dev.fitted().requires_3d():
                raise CaseError("This layout case needs the 3D solver (non-uniform light or defects in the base file).")
        except CaseError:
            raise
        except Exception as e:
            raise CaseError(f"The layout could not be built: {e}") from e
        return _check_fca_faces(dev, case)
    try:
        if dim != "3D" and dev.requires_3d():
            why = ft.needs_3d_reasons(dev)
            raise CaseError("This case needs the 3D cell: " + ("; ".join(why) if why else "non-uniform light or defects")
                            + ". Choose 3D in the Geometry tab, or change these settings.")
    except CaseError:
        raise
    except Exception as e:
        raise CaseError(f"The device could not be checked: {e}") from e
    return _check_fca_faces(dev, case)


# ---------------------------------------------------------------- temperature (Gate G43)
#: the dopant species of each wafer type that the switch "temperature-dependent models" offers (those of the Altermatt 2006
#: ionisation model of the engine)
TEMPERATURE_DOPANTS = {"p": ("B", "Al"), "n": ("P", "As")}
DOPANT_NAMES = {"auto": "Automatic (boron in p-type, phosphorus in n-type)", "none": "None (every dopant atom ionised)",
                "B": "Boron", "Al": "Aluminium", "P": "Phosphorus", "As": "Arsenic"}
THERMAL_NOTE = ("For the step to another temperature the surface saturation currents follow the silicon models: J01 is scaled "
                "with ni,eff² and J02 with ni,eff (they are not held at the values typed).")
THERMAL_FIXED_NI = ("This case cannot be taken to another temperature: its intrinsic density is the typed value and the "
                    "temperature model of the device file is off, so only the thermal voltage would change and the "
                    "open-circuit voltage would rise as the cell warms. Switch on the temperature-dependent models in the "
                    "Bulk tab, or choose a model of the intrinsic density there.")


def default_temperature() -> dict:
    return {"on": False, "t_c": 25.0, "models": False, "dopant": "auto"}


def temperature_of(case: dict):
    """The checked ``case["temperature"]`` (``on``, ``t_c``, ``models``, ``dopant``), or None when neither the other
    temperature nor the temperature-dependent models are switched on (the case then solves as it did before 0.33)."""
    raw = case.get("temperature")
    if raw in (None, {}):
        return None
    if not isinstance(raw, dict):
        raise CaseError("The temperature settings are not readable.")
    on, models = bool(raw.get("on")), bool(raw.get("models"))
    if not on and not models:
        return None
    out = {"on": on, "models": models}
    if on:
        out["t_c"] = _num(raw.get("t_c"), "Temperature of the solve", lo=-100, hi=300)
    if models:
        dp = raw.get("dopant", "auto")
        if dp not in DOPANT_NAMES:
            raise CaseError(f"The dopant {dp!r} is not one of the choices.")
        out["dopant"] = dp
    return out


def temperature_set_fields(dopant: str = "") -> dict:
    """The fields that the engine's ``Physics.temperature_set(dopant=...)`` sets, with their values: read from the engine by
    comparing the set with the plain ``Physics()``."""
    from dataclasses import fields
    from picaflor.physics import Physics
    ts = Physics.temperature_set(dopant=dopant) if dopant else Physics.temperature_set()
    plain = Physics()
    return {f.name: getattr(ts, f.name) for f in fields(ts) if getattr(ts, f.name) != getattr(plain, f.name)}


def temperature_dopant(case: dict, t: dict) -> str:
    """The dopant species the switch hands to the engine ("" for none)."""
    typ = (case.get("device") or {}).get("type")
    dp = t.get("dopant", "auto")
    if dp == "none":
        return ""
    if dp == "auto":
        return TEMPERATURE_DOPANTS[typ][0]
    if dp not in TEMPERATURE_DOPANTS[typ]:
        raise CaseError(f"{DOPANT_NAMES[dp]} is not a dopant of {typ}-type silicon: choose "
                        + " or ".join(DOPANT_NAMES[x].lower() for x in TEMPERATURE_DOPANTS[typ]) + ", or Automatic.")
    return dp


def _with_temperature_models(dev, case):
    t = temperature_of(case)
    if not t or not t["models"]:
        return dev
    try:
        return replace(dev, physics=replace(dev.physics, **temperature_set_fields(temperature_dopant(case, t))).check())
    except ValueError as e:
        raise CaseError(f"Temperature-dependent models: {e}") from e


# ---------------------------------------------------------------- free-carrier absorption (Gate G45)
FCA_REGION_MODES = ("none", "sheet", "profile")
MAX_FCA_ROWS = 400


def default_fca() -> dict:
    reg = {"mode": "none", "ne": 0.0, "nh": 0.0, "profile": [], "source": ""}
    return {"model": "none", "t_law": "linear", "front": dict(reg), "rear": dict(reg), "bulk": True, "follow": False}


def _fca_region(raw, label):
    """One surface region as the engine takes it: () | (N_e, N_h) in cm⁻² | rows (z µm, n, p in cm⁻³)."""
    if raw in (None, {}):
        return ()
    if not isinstance(raw, dict) or raw.get("mode", "none") not in FCA_REGION_MODES:
        raise CaseError(f"{label}: choose no region, sheet densities or a depth profile.")
    mode = raw.get("mode", "none")
    if mode == "none":
        return ()
    if mode == "sheet":
        return (_num(raw.get("ne", 0.0), f"{label}, electrons", lo=0), _num(raw.get("nh", 0.0), f"{label}, holes", lo=0))
    rows = raw.get("profile")
    if not isinstance(rows, list) or len(rows) > MAX_FCA_ROWS:
        raise CaseError(f"{label}: the depth profile is a table of at most {MAX_FCA_ROWS} lines (depth in µm, electrons, holes in cm⁻³).")
    out = []
    for r in rows:
        if not isinstance(r, list) or len(r) != 3:
            raise CaseError(f"{label}: each line of the depth profile needs three numbers (depth in µm, electrons, holes in cm⁻³).")
        out.append(tuple(_num(x, label) for x in r))
    return tuple(out)


def _plain(v) -> str:
    return "%g" % float(v)


FCA_FOLLOW_OPTICS = ("Following the solved carrier densities belongs to PC3D's optics: with Text-Z optics or a generation profile "
                     "the light I–V cannot be solved that way. Untick it in the Optics tab, or use PC3D's optics.")


def _fca_by_sheet(raw, label):
    """The regions with their own sheet densities as the engine takes them: rows (sheet resistance of the region in Ω/sq,
    signed as in the surface table, N_e, N_h in cm⁻²)."""
    if raw in (None, [], ()):
        return ()
    if not isinstance(raw, list) or len(raw) > MAX_FCA_ROWS:
        raise CaseError(f"{label}: the regions with their own densities are a table (sheet resistance in Ω/sq, electrons, holes in cm⁻²).")
    out = []
    for r in raw:
        if not isinstance(r, list) or len(r) != 3:
            raise CaseError(f"{label}: each region with its own densities needs three numbers (sheet resistance in Ω/sq, electrons, holes in cm⁻²).")
        out.append(tuple(_num(x, label) for x in r))
    return tuple(out)


def face_sheets(dev, side: str) -> list:
    """The sheet resistances (Ω/sq, signed as in the surface table) of the regions of one face of the engine's device,
    zero left out, in rising order: the values a row of ``fca_<side>_by_sheet`` can name."""
    import numpy as np
    d = dev.fitted()
    lay = getattr(d, f"{side}_layout")
    if lay is not None:
        vals = [float(p.sheet_rho) for p in [lay.background] + [f.props for f in lay.features]]
    else:
        vals = [float(v) for v in np.asarray(getattr(d, side).sheet_rho, float).ravel()]
    return sorted({v for v in vals if v != 0.0})


def fca_of(case: dict):
    """The checked free-carrier absorption of a case as the fields of the engine's ``Physics`` (``fca_model``,
    ``fca_t_law``, ``fca_front``, ``fca_rear``, ``fca_bulk``) with ``follow``, or None when it is off."""
    raw = case.get("fca")
    if raw in (None, {}):
        return None
    if not isinstance(raw, dict):
        raise CaseError("The free-carrier absorption settings are not readable.")
    spec = {f["key"]: f for f in FCA_FIELDS}
    model = raw.get("model", "none")
    if model not in spec["fca_model"]["options"]:
        raise CaseError(f"Free-carrier absorption: {model!r} is not one of the choices.")
    if model == "none":
        return None
    t_law = raw.get("t_law", "linear")
    if t_law not in spec["fca_t_law"]["options"]:
        raise CaseError(f"Temperature law of the free-carrier absorption: {t_law!r} is not one of the choices.")
    return {"fca_model": model, "fca_t_law": t_law, "fca_front": _fca_region(raw.get("front"), "Front region"),
            "fca_rear": _fca_region(raw.get("rear"), "Rear region"), "fca_bulk": bool(raw.get("bulk", True)),
            "fca_front_by_sheet": _fca_by_sheet(raw.get("front_by_sheet"), "Front regions"),
            "fca_rear_by_sheet": _fca_by_sheet(raw.get("rear_by_sheet"), "Rear regions"),
            "follow": bool(raw.get("follow", False))}


def _with_fca(dev, case):
    f = fca_of(case)
    if f is None:
        return dev
    kw = {k: v for k, v in f.items() if k != "follow"}
    try:
        out = replace(dev, physics=replace(dev.physics, **kw).check())
    except ValueError as e:
        raise CaseError(f"Free-carrier absorption: {e}") from e
    return out


def _check_fca_faces(dev, case):
    """The engine ignores, without a word, a row by sheet resistance that matches no region of its face: refuse it here,
    once the surfaces (tables or layout) of the device are final."""
    f = fca_of(case)
    if f is None:
        return dev
    for side in ("front", "rear"):
        rows = f[f"fca_{side}_by_sheet"]
        if rows:
            have = face_sheets(dev, side)
            for r in rows:
                if float(r[0]) not in have:
                    raise CaseError("Free-carrier absorption: no region of the %s surface has a sheet resistance of %s Ω/sq, so its densities "
                                    "would act nowhere. The %s surface has %s." % (side, _plain(r[0]), side,
                                    ", ".join(_plain(v) + " Ω/sq" for v in have) if have else "no region with a sheet resistance"))
    return dev


def _check_fca_optics(dev, case):
    """Free-carrier absorption with an optical model that replaces PC3D's (Text-Z optics, a generation profile): what the
    engine refuses, as a sentence before the run."""
    if dev.user_generation is None:
        return
    f = fca_of(case)
    if f is None:
        return
    if f["follow"] and f["fca_bulk"]:
        raise CaseError(FCA_FOLLOW_OPTICS)
    # Text-Z's own refusal (regions per sheet resistance) is the engine's: it arrives when the Text-Z generation is built


def fca_follows(case: dict) -> bool:
    """Whether the light I–V follows the solved carrier densities (the bulk's absorption on, and the switch)."""
    f = fca_of(case)
    return bool(f and f["follow"] and f["fca_bulk"])


def _check_bulk_models(dev):
    """What the engine checks only when it builds the bulk model (a defect of the library or Fermi–Dirac statistics without
    densities of states, photon recycling and the wafer thickness): the engine's sentence, before a run."""
    if dev.physics.bulk_is_default:
        return
    import warnings as _w
    from picaflor.simodels import bulk_physics
    try:
        with _w.catch_warnings():
            _w.simplefilter("ignore")
            bulk_physics(dev, dev.physics)
    except ValueError as e:
        raise CaseError(f"Physics options: {e}") from e


def _thermal(dev):
    """(device, note) for a step to another temperature, or a CaseError with the sentence that says why there is none."""
    if dev.enable_temperature_model == "Enable":            # a layout's regions follow the same laws as the tables (Gate G51)
        return dev, None
    ph = dev.physics
    if ph.skin_tlaw != "none":
        return dev, None
    if ph.ni_model == "input":
        raise CaseError(THERMAL_FIXED_NI)
    return replace(dev, physics=replace(ph, skin_tlaw="nieff").check()), THERMAL_NOTE


def thermal_device(dev):
    """The device from which another temperature is reached with ``with_temperature``: the device itself when it has a
    temperature law for its surfaces (or PC3D's temperature model), otherwise the device with the surfaces following the
    intrinsic density of its silicon models. A ``CaseError`` with a plain sentence when no such step is meaningful."""
    return _thermal(dev)[0]


def thermal_note(dev):
    """The sentence that says what :func:`thermal_device` added, or None."""
    return _thermal(dev)[1]


def build_device(case: dict) -> PC3DDevice:
    """The ``PC3DDevice`` the tasks of the page solve: the case as entered (:func:`reference_device`), taken to the
    temperature of "Solve at another temperature" when that is on, always from the reference device."""
    dev = reference_device(case)
    t = temperature_of(case)
    if t and t["on"]:
        dev = thermal_device(dev).with_temperature(float(t["t_c"]))
    return dev


#: the options of the engine's ``Numerics`` that the Problem tab shows (on with the newer numerics, off with the legacy ones)
NUMERICS_SHOWN = ("table_reference", "table_resolution", "defect_unknowns")


def numerics_of(case: dict) -> Numerics:
    n = case.get("numerics") or {}
    if n.get("legacy"):
        return Numerics.legacy(workers=_num(n.get("workers", 1), "Workers", lo=1, hi=64, integer=True))
    return Numerics(workers=_num(n.get("workers", 1), "Workers", lo=1, hi=64, integer=True), **numerics_adv_of(n)).check()


# ---------------------------------------------------------------- tasks
TASK_ORDER = ("light_iv", "dark_iv", "pseudo_iv", "suns_voc", "eqe")


def tasks_of(case: dict):
    t = case.get("tasks") or {}
    out = []
    for k in TASK_ORDER:
        c = t.get(k) or {}
        if c.get("on"):
            if k == "eqe":
                if c.get("method") not in ("Fast", "Accurate"):
                    raise CaseError("The EQE method must be Fast or Accurate.")
            else:
                _num(c.get("n"), f"{k} points", lo=3, hi=48, integer=True)
                if k == "dark_iv":
                    _num(c.get("vmax"), "Dark I–V highest voltage", lo=0.05, hi=3)
            out.append((k, c))
    return out


#: settings of the other tabs of a case; they do not change the results of the Run, Sweep and fields jobs
OTHER_TABS = ("edge_cell", "full_cell", "transient", "luminescence", "tandem", "perovskite")
#: the analyses of the Problem tab that follow the I–V tasks (Gate G29); off by default
EXTRA_ORDER = ("qss", "tempco", "rs_mpp", "reverse", "lambertian")


def extras_of(case: dict):
    """The switched-on analyses of ``EXTRA_ORDER`` with their settings checked, in order."""
    t = case.get("tasks") or {}
    out = []
    for k in EXTRA_ORDER:
        c = t.get(k) or {}
        if not c.get("on"):
            continue
        if k == "qss":
            lo = _num(c.get("gmin", 1e16), "Lowest generation", lo=1e10, hi=1e24)
            hi = _num(c.get("gmax", 1e21), "Highest generation", lo=1e10, hi=1e24)
            if hi <= lo:
                raise CaseError("The highest generation must be above the lowest.")
            _num(c.get("n", 8), "Generations", lo=3, hi=20, integer=True)
        elif k == "tempco":
            _num(c.get("delta", 1.0), "Temperature step", lo=0.1, hi=10)
        elif k == "lambertian":                                    # Gate G55: the engine takes the index without a default
            if c.get("n") in (None, ""):
                raise CaseError("Lambertian light trapping: give the refractive index of silicon (for example about 3.5 near 1000 nm).")
            _num(c.get("n"), "Lambertian light trapping: refractive index", lo=2, hi=5)
        elif k == "reverse":                                       # Gate G49
            _num(c.get("vmin", -1.0), "Reverse bias: lowest voltage", lo=-20, hi=-0.05)
            _num(c.get("n", 8), "Reverse bias: points", lo=3, hi=48, integer=True)
            if not isinstance(c.get("light", False), bool):
                raise CaseError("Reverse bias: the light is on or off.")
        else:
            on = (t.get("light_iv") or {}).get("on") and (t.get("pseudo_iv") or {}).get("on")
            if not on:
                raise CaseError("The series resistance at the maximum power point is found from the Light I–V and the Pseudo I–V. Switch both on.")
        out.append((k, c))
    return out


def drop_inactive(out: dict) -> dict:
    """Remove from a case (in place) the settings added since 0.33 that are switched off, and reduce the others to their
    checked form, so that a case with them off has the key of a case without them."""
    if "temperature" in out:
        try:
            t = temperature_of(out)
        except CaseError:
            t = out["temperature"]
        if t is None:
            out.pop("temperature")
        else:
            out["temperature"] = t
    if "fca" in out:
        try:
            f = fca_of(out)
        except CaseError:
            f = out["fca"]
        if f is None:
            out.pop("fca")
        elif isinstance(f, dict) and "fca_model" in f:    # the same settings in the form of the page, without what is not used
            by = {side + "_by_sheet": [list(r) for r in f[f"fca_{side}_by_sheet"]] for side in ("front", "rear") if f[f"fca_{side}_by_sheet"]}
            def reg(v):
                if len(v) == 0:
                    return {"mode": "none"}
                if isinstance(v[0], tuple):
                    return {"mode": "profile", "profile": [list(r) for r in v]}
                return {"mode": "sheet", "ne": v[0], "nh": v[1]}
            out["fca"] = {"model": f["fca_model"], "t_law": f["fca_t_law"], "front": reg(f["fca_front"]), "rear": reg(f["fca_rear"]),
                          "bulk": f["fca_bulk"], "follow": f["follow"], **by}
    il = out.get("illumination")
    if isinstance(il, dict) and ("standard" in il or "step" in il):        # the table of the file: as before Gate G49
        if il.get("standard", "table") == "table":
            out["illumination"] = {k: v for k, v in il.items() if k not in ("standard", "step")}
    # Gate G54: the inputs of the device file at the file's values, and the numerical options at the engine's defaults, are
    # not part of the key
    be = base_extras(out.get("base")) if isinstance(out.get("base"), str) else None
    il = out.get("illumination")
    if isinstance(il, dict) and be is not None and any(k in il for k in be["illumination"]):
        out["illumination"] = {k: v for k, v in il.items() if not (k in be["illumination"] and (v in (None, "") or v == be["illumination"][k]))}
    pm = out.get("pc3d_models")
    if pm is not None:
        if isinstance(pm, dict) and be is not None:
            pm = {k: v for k, v in pm.items() if not (k in be["pc3d_models"] and v == be["pc3d_models"][k])}
        if pm:
            out["pc3d_models"] = pm
        else:
            out.pop("pc3d_models")
    nm = out.get("numerics")
    if isinstance(nm, dict) and any(k in nm for k in NUMERICS_ADV):
        out["numerics"] = {k: v for k, v in nm.items() if not (k in NUMERICS_ADV and (nm.get("legacy") or v == NUMERICS_ADV[k][0]))}
    ph = out.get("physics")
    if isinstance(ph, dict) and any(k in ph for k in NEW_PHYSICS_KEYS):   # an option at the engine's default is not part of the key
        dflt = physics_defaults()
        out["physics"] = {k: v for k, v in ph.items() if k not in dflt or v != dflt[k]}
    return out


def run_part(case: dict) -> dict:
    """The case as the Run, Sweep and fields jobs see it: without the settings of the Edge and Full cell tabs, which do not
    change their results (so that editing those tabs neither changes the key of a stored run nor marks it out of date)."""
    if not isinstance(case, dict):
        return case
    out = {k: v for k, v in case.items() if k not in OTHER_TABS}
    out = _features().run_view(out)
    drop_inactive(out)
    ph = out.get("physics")
    if isinstance(ph, dict) and not ph.get("bulk_tau_table"):          # no table: the table's choice has no effect
        out["physics"] = {k: v for k, v in ph.items() if k not in ("bulk_tau_table", "bulk_tau_kind")}
    t = out.get("tasks")
    if isinstance(t, dict) and any(k in t for k in EXTRA_ORDER):         # a task that is off is not part of the run
        out["tasks"] = {k: v for k, v in t.items() if k not in EXTRA_ORDER or (isinstance(v, dict) and v.get("on"))}
    return out


def fingerprint(case: dict, tasks_only=False) -> str:
    """A short hash of a case (and so of the run it describes)."""
    s = json.dumps(case, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(s.encode()).hexdigest()[:12]


# ---------------------------------------------------------------- derived readouts (cheap, live)
def preview(case: dict) -> dict:
    """Readouts and checks that cost nothing: fitted geometry, dimensionality, harmonics, derived bulk quantities."""
    dev = build_device(case)
    f = dev.fitted()
    vt = dev.vt
    eq = dev.eq
    n0, p0, ni = eq.n0, eq.p0, dev.ni
    dn, dp, tn, tp = dev.dn, dev.dp, dev.tau_n, dev.tau_p
    rho = vt / (1.602177e-19 * (p0 * dp + n0 * dn))
    dmin = 2 * dp * dn / (dp + dn + ((n0 - p0) / (p0 + n0)) * (dn - dp))
    lmin = math.sqrt(dmin * ((p0 + ni) * tn + (n0 + ni) * tp) / (p0 + n0))
    w_mm = dev.width_mm

    def mm(spec):
        out = []
        for v, u in zip(spec.col_widths, spec.col_units):
            out.append(v * w_mm / 100 if u == "%" else v)
        return out

    num = numerics_of(case)
    hx, hy, hz = f.harmonics(table=num.table_resolution)      # the harmonics the solve will take (a lifetime table counts)
    checks = []
    dim3 = bool(dev.enable3d)

    def rows_mm(spec):
        return [v * dev.length_mm / 100 if u == "%" else v for v, u in zip(spec.row_lengths, spec.row_units)]
    if dim3:
        for side, spec in (("Front", f.front), ("Rear", f.rear)):
            tot = sum(rows_mm(spec))
            if abs(tot - dev.length_mm) > 0.002 * dev.length_mm:
                checks.append({"level": "warning", "text": f"{side}: the row lengths add up to {tot:.4g} mm, not the cell length {dev.length_mm:.4g} mm."})
        if not f.requires_3d():
            checks.append({"level": "info", "text": "The 3D layout is selected but every row is equal, so picaflor solves this cell as 2D."})
    for side, spec in (("Front", f.front), ("Rear", f.rear)):
        tot = sum(mm(spec))
        if abs(tot - w_mm) > 0.002 * w_mm:
            checks.append({"level": "warning", "text": f"{side}: the column widths add up to {tot:.4g} mm, not the cell width {w_mm:.4g} mm."})
    if tn <= 0 or tp <= 0:
        checks.append({"level": "warning", "text": "A lifetime is zero or negative."})
    if lmin * 1e4 < 0.2 * dev.height_um:
        checks.append({"level": "info", "text": "The diffusion length is much shorter than the wafer: collection is limited by the bulk."})
    layout = None
    if dev.front_layout is not None:
        from picaflor.layout import check_device
        layout = layout_geometry(dev)
        groups = {}
        for w in check_device(dev):
            groups.setdefault((w.severity, w.kind), []).append(f"{w.face} {w.feature}")
        for (sev, kind), items in sorted(groups.items()):
            names = ", ".join(sorted(set(items)))
            if sev == "serious":
                checks.append({"level": "warning", "text": f"Layout check, serious: {kind} ({names}). Raise the resolution in the Problem tab or widen the feature."})
            else:
                checks.append({"level": "info", "text": f"Layout check, advisory: {kind} ({names}). The property change is shifted by up to half a node; compare two resolutions if it matters."})
    mob = dev.physics.mobility
    if dev.si_diffusivities:
        dtext = "calculated from the doping with the PC1D silicon mobility model (dark-equilibrium values, fixed in the solve)"
    else:
        dtext = "entered by you in the Bulk tab (fixed in the solve)"
    if mob == "klaassen1992":
        dtext = ("modelled with the Klaassen 1992 mobility: they depend on the doping and on the injected carrier density; "
                 "the values shown are the fixed dark-equilibrium ones (" + dtext.split(" (")[0] + ")")
    return {
        "layout": layout,
        "dimension": "3D" if f.requires_3d() else "2D",
        "harmonics": [int(hx), int(hy), int(hz)],
        "fitted": {"front": mm(f.front), "rear": mm(f.rear)},
        "fitted_rows": {"front": rows_mm(f.front), "rear": rows_mm(f.rear)} if dim3 else None,
        "derived": {"vt": vt, "resistivity_ohm_cm": rho, "dn": dn, "dp": dp, "lmin_um": lmin * 1e4,
                    "n0": n0, "p0": p0, "tau_n_s": tn, "tau_p_s": tp, "diffusivity_text": dtext,
                    "diffusivity_source": "klaassen" if mob == "klaassen1992" else ("silicon" if dev.si_diffusivities else "entered")},
        "spectrum": np.asarray(dev.spectrum)[: int(np.count_nonzero(np.asarray(dev.spectrum)[:, 0]))].tolist(),
        "spectral": np.asarray(dev.spectral).tolist(),
        "description": dev.description,
        "checks": checks,
        "numerics": {k: bool(getattr(num, k)) for k in NUMERICS_SHOWN},
        "temperature": temperature_preview(case, dev),
        "fca": fca_preview(case, dev, num),
    }


#: measured in the workspace (benchmarks/bench_g46_temperature.py): solves of a light I–V that follows the carrier densities,
#: relative to the plain light I–V
FCA_FOLLOW_FACTOR = 3.4


def fca_preview(case: dict, dev, num) -> dict:
    """What the Optics tab shows about the free-carrier absorption: whether it is on, the engine's warning when the optical
    model of the case does not see it, and what following the solved densities costs."""
    f = fca_of(case)
    out = {"on": f is not None, "warning": None, "follow": bool(f and f["follow"] and f["fca_bulk"]), "follow_factor": FCA_FOLLOW_FACTOR}
    if f is not None and _features().optics_model_of(case) is not None:
        import warnings as _w
        from picaflor.simulate import Simulation
        with _w.catch_warnings(record=True) as wl:
            _w.simplefilter("always")
            try:
                Simulation(dev, numerics=num)
            except Exception:                                # noqa: BLE001 - the run reports what stops it
                pass
        hits = [w for w in wl if "fca_model" in str(w.message)]
        out["warning"] = str(hits[0].message) if hits else None
        if hits:                                                     # the engine's number of the limitation, for the link
            from . import limits
            out["warning_limit"] = limits.describe(limits.limit_of(hits[0]))
    if f is not None:
        from picaflor import tmodels
        out["front_sheet"] = [float(v) for v in tmodels.fca_region_sheet(f["fca_front"])]
        out["rear_sheet"] = [float(v) for v in tmodels.fca_region_sheet(f["fca_rear"])]
        out["sheets"] = {side: face_sheets(dev, side) for side in ("front", "rear")}   # what a row by sheet resistance can name
        tz = getattr(dev.user_generation, "optics", None) if dev.user_generation is not None else None
        if tz is not None:                                           # Text-Z optics: the current the free carriers take
            out["textz_ma"] = 1000.0 * float(tz.j_fca(dev))
    return out


def temperature_preview(case: dict, dev) -> dict:
    """What the Bulk tab shows about the temperature: the temperature of the solve, the choices the switch overrides (with
    the names of the page), and the sentence on the surfaces or on why there is no step to another temperature."""
    t = temperature_of(case) or {}
    out = {"solve_c": float(dev.temperature_c), "inputs_c": float((case.get("device") or {}).get("temperature_c", dev.temperature_c)),
           "overrides": [], "note": None, "unavailable": None}
    if t.get("models"):
        dp = temperature_dopant(case, t)
        defs = {f["key"]: f for f in _physics_defs()}
        for k, v in temperature_set_fields(dp).items():
            f = defs.get(k)
            if f is None:
                continue
            name = f["names"][f["options"].index(v)] if f["kind"] == _SEL and v in f["options"] else ("%g" % v if isinstance(v, float) else str(v))
            out["overrides"].append({"key": k, "label": f["label"], "name": name})
        out["dopant"] = DOPANT_NAMES[dp] if dp else DOPANT_NAMES["none"]
    try:
        out["note"] = thermal_note(reference_device(case))
    except CaseError as e:
        out["unavailable"] = str(e)
    return out


# ---------------------------------------------------------------- exports
def export_pc3d_text(case: dict) -> str:
    dev = build_device(case)
    if case.get("layout") is not None:
        raise CaseError("A PC3D file cannot hold surface layouts. Use Save case or Export Python for this cell.")
    template = base_path(case["base"])
    with open(template, "rb") as fh:
        text = fh.read().decode("latin-1")
    return to_pc3d_text(dev, text)


def _lit(x):
    return repr(x)


def script_head(case: dict) -> list:
    """The lines of a script that build the device of a case (``dev``) and its numerics (``numerics``)."""
    dev = build_device(case)                         # validates the case
    d = case["device"]
    num = case["numerics"]
    L = []
    a = L.append
    a('"""Reproduces the case "%s" made in the picaflor interface."""' % case.get("name", "").replace('"', "'"))
    a("from dataclasses import replace")
    a("import numpy as np")
    a("from picaflor.device import load_pc3d_file")
    a("from picaflor.numerics import Numerics")
    a("from picaflor.physics import Physics")
    a("from picaflor.simulate import Simulation")
    a("")
    a("# The base device file supplies everything the interface does not show (spectrum, spectral transmission, models).")
    a("BASE = r%r" % os.path.abspath(base_path(case["base"])))
    a("dev = load_pc3d_file(BASE)")
    a("")
    a("def region(spec, columns):")
    a("    arrays = {k: np.array(getattr(spec, k), dtype=float, copy=True) for k in")
    a("              ('contact', 'sheet_rho', 'trans', 'haze', 'spec_ref', 'diff_ref', 'jo1', 'jo2', 'gsh')}")
    a("    for i, c in enumerate(columns):")
    a("        for k in arrays:")
    a("            arrays[k][0, i] = c[k]")
    a("    return replace(spec, col_widths=[c['width'] for c in columns], col_units=[c['unit'] for c in columns], **arrays)")
    a("")
    a("def region3d(spec, columns, rows, grid):")
    a("    arrays = {k: np.array(grid[k], dtype=float) for k in grid}")
    a("    return replace(spec, col_widths=[c['width'] for c in columns], col_units=[c['unit'] for c in columns],")
    a("                   row_lengths=[r['length'] for r in rows], row_units=[r['unit'] for r in rows], **arrays)")
    a("")
    for side in ("front", "rear"):
        a(f"{side}_columns = [")
        for c in case[side]["columns"]:
            a("    " + repr({k: c[k] for k in ("width", "unit", "contact", "sheet_rho", "trans", "haze", "spec_ref",
                                                "diff_ref", "jo1", "jo2", "gsh")}) + ",")
        a("]")
    dim3 = case.get("dimension", "2D") == "3D"
    if dim3:
        for side in ("front", "rear"):
            a(f"{side}_rows = " + repr(case[side]["rows"]))
            a(f"{side}_grid = " + repr(case[side]["grid"]))
        a("")
    lay = layout_from_case(case)
    il = case["illumination"]
    eq = case["tasks"]["eqe"]
    ph = {k: (tuple(map(tuple, v)) if v and isinstance(v[0], list) else tuple(v)) if isinstance(v, list) else v
          for k, v in case["physics"].items()}
    for f in _physics_defs():                        # Gate G54: named parameters as (name, value) pairs
        if f["kind"] == "named" and isinstance(ph.get(f["key"]), tuple):
            ph[f["key"]] = tuple(zip(f["names"], ph[f["key"]]))
    a("# Physics options shown in the interface (the rest of the physics comes from the base file).")
    a("PHYSICS = " + repr(ph))
    if ph.get("bulk_tau_table"):
        a("# The lifetime table is entered in µs; picaflor takes seconds.")
        a("PHYSICS['bulk_tau_table'] = tuple((dn, tau * 1e-6) for dn, tau in PHYSICS['bulk_tau_table'])")
    a("")
    a("dev = replace(")
    a("    dev,")
    for k, v in (("width_mm", d["width_mm"]), ("height_um", d["height_um"]), ("temperature_c", d["temperature_c"]),
                 ("series_r", d["series_r"]),
                 ("doping", d["doping_abs"] if d["type"] == "p" else -d["doping_abs"]),
                 ("si_diffusivities", bool(d["si_diffusivities"])), ("dn_entered", d["dn"]), ("dp_entered", d["dp"]),
                 ("ni", d["ni"]), ("tau_n_entered", d["tau_n"]), ("tau_n_units", d["tau_n_units"]),
                 ("tau_p_entered", d["tau_p"]), ("tau_p_units", d["tau_p_units"]), ("ca", d["ca"])):
        a(f"    {k}={_lit(v)},")
    a("    physics=replace(dev.physics, **PHYSICS).check(),")
    if dim3:
        a("    length_mm=%s, enable3d=True," % _lit(float(d.get("length_mm", dev.length_mm))))
        a("    front=region3d(dev.front, front_columns, front_rows, front_grid),")
        a("    rear=region3d(dev.rear, rear_columns, rear_rows, rear_grid),")
    else:
        a("    front=region(dev.front, front_columns),")
        a("    rear=region(dev.rear, rear_columns),")
    lx = light_extra_of(il, load_base(case["base"]).illumination)              # Gate G54: the monochromatic light
    a("    illumination=replace(dev.illumination, spectrum_select=%r, front_suns=%r, rear_suns=%r%s)," %
      (il["spectrum_select"], il["front_suns"], il["rear_suns"], "".join(", %s=%r" % kv for kv in lx.items())))
    a(f"    resolution={_lit(dev.resolution)}, convergence={_lit(dev.convergence)},")
    a(f"    dark_iv_max={_lit(float(case['tasks']['dark_iv']['vmax']))},")
    a(f"    eqe_side={_lit(eq['side'])}, eqe_bias={_lit(float(eq['bias']))}, eqe_min_lambda={_lit(float(eq['min']))},")
    a(f"    eqe_max_lambda={_lit(float(eq['max']))}, eqe_steps={_lit(int(eq['steps']))},")
    a(")")
    base_dev = load_base(case["base"])
    pm = pc3d_models_of(case, base_dev)                                         # Gate G54: PC3D's models of the device file
    if pm:
        a("dev = replace(dev, %s)   # PC3D's temperature and doping models and the defect damping of the Bulk tab"
          % ", ".join("%s=%r" % kv for kv in pm.items()))
    entered = float(d["doping_abs"] if d["type"] == "p" else -d["doping_abs"])
    if dev.enable_doping_model == "Enable" and float(base_dev.doping) != entered:
        a("dev = replace(dev, doping=%r).with_doping(%r)   # PC3D's doping model: lifetimes and J01 as entered are those at the file's doping"
          % (float(base_dev.doping), entered))
    sts = standard_spectrum_of(il)
    if sts is not None and sts[0] == "own":
        lam, irr, centres = own_spectrum_of(il)
        a("from picaflor.data import spectrum_table")
        a("from picaflor.spectra import grid")
        a("OWN = %r   # wavelength nm, spectral irradiance W/m2/nm" % [[float(x), float(y)] for x, y in zip(lam, irr)])
        a("dev = dev.with_spectrum(spectrum_table([r[0] for r in OWN], [r[1] for r in OWN], grid(%r, %r, %r)))"
          % (sts[1], max(float(lam[0]), OWN_RANGE[0]), min(float(lam[-1]), OWN_RANGE[1])))
    elif sts is not None:
        a("dev = dev.with_spectrum(%r, step=%r)   # the spectrum of the Optics tab; efficiency referred to its whole power" % sts)
    filt = filter_of(il, base_dev.illumination)
    if filt is not None or (base_dev.illumination.optical_filter == "Enable" and sts is not None and sts[1] is not None):
        f = filt or (True, base_dev.illumination.filter_bandgap, base_dev.illumination.filter_edge, base_dev.illumination.filter_subgap)
        a("dev = dev.with_optical_filter(%r, bandgap=%r, edge=%r, subgap=%r)   # PC3D's optical filter" % f)
    a("")
    L.extend(_features().script_lines(case))
    st = spectral_of(case)
    if st:
        a("# Spectral transmission copied from a picaflor-s run (" + "; ".join(f"{k}: {v['source']}" for k, v in st.items()).replace("\n", " ") + ").")
        a("from picaflor.coupling import SurfaceParameters, apply_spectral")
        for side, d in st.items():
            a("dev = apply_spectral(dev, %r, SurfaceParameters(jo1=0.0, jo2=0.0, gsh=0.0, sheet_rho=0.0, lambdas=%r, transmission=%r))"
              % (side, tuple(d["lambdas"]), tuple(d["transmission"])))
        a("")
    if lay is not None:
        a("# Surface layout of the example cell (the text of the interface's layouts module, which needs only picaflor).")
        a(open(_layouts.__file__, encoding="utf-8").read().rstrip())
        a("")
        a("dev = apply_layout(dev, %r, %r)" % lay)
        a("")
    L.extend(temperature_script_lines(case))
    a("numerics = Numerics.legacy(workers=%d)" % num.get("workers", 1) if num.get("legacy")
      else "numerics = Numerics(workers=%d%s)" % (num.get("workers", 1), "".join(", %s=%r" % kv for kv in numerics_adv_of(num).items())))
    return L


def temperature_script_lines(case: dict) -> list:
    """The lines of the script for the temperature settings (Gate G43): the temperature-dependent models, the device as
    entered (``reference``), the device from which other temperatures are reached (``thermal``, or None with the sentence
    that says why), and the device at the temperature of the solve (``dev``)."""
    t = temperature_of(case) or {}
    L = []
    a = L.append
    if t.get("models"):
        dp = temperature_dopant(case, t)
        a("# Temperature-dependent models (Bulk tab): the fields the engine's set changes, on top of the choices above.")
        a("from dataclasses import fields")
        a("ts, plain = Physics.temperature_set(%s), Physics()" % ("dopant=%r" % dp if dp else ""))
        a("dev = replace(dev, physics=replace(dev.physics, **{f.name: getattr(ts, f.name) for f in fields(ts)")
        a("                                                   if getattr(ts, f.name) != getattr(plain, f.name)}).check())")
        a("")
    f = fca_of(case)
    if f is not None:
        a("# Free-carrier absorption (Optics tab): the surface regions as sheet densities (cm-2) or depth profiles (µm, cm-3, cm-3).")
        by = "".join(", fca_%s_by_sheet=%r" % (s, f[f"fca_{s}_by_sheet"]) for s in ("front", "rear") if f[f"fca_{s}_by_sheet"])
        if by:
            a("# Regions with their own densities: rows (sheet resistance of the region in ohm/sq, electrons, holes in cm-2).")
        a("dev = replace(dev, physics=replace(dev.physics, fca_model=%r, fca_t_law=%r, fca_front=%r, fca_rear=%r, fca_bulk=%r%s).check())"
          % (f["fca_model"], f["fca_t_law"], f["fca_front"], f["fca_rear"], f["fca_bulk"], by))
        a("")
    a("reference = dev      # the device as entered, at the temperature of its inputs")
    ref = reference_device(case)
    try:
        note = thermal_note(ref)
        if note:
            a("# " + note)
            a("thermal = replace(reference, physics=replace(reference.physics, skin_tlaw='nieff').check())")
        else:
            a("thermal = reference")
    except CaseError as e:
        if t.get("on"):
            raise
        a("thermal = None       # " + str(e))
    if t.get("on"):
        a("dev = thermal.with_temperature(%s)      # the temperature of the solve, reached from the device as entered" % _lit(float(t["t_c"])))
    a("")
    return L


def export_script(case: dict) -> str:
    """A Python script that reproduces the case with the public API (and prints the headline numbers)."""
    L = script_head(case)
    a = L.append
    a("sim = Simulation(dev, numerics=numerics)")
    a("print('dimension', '3D' if sim.b3d else '2D', 'harmonics', sim.hx, sim.hy, sim.hz)")
    a("")
    types = {"light_iv": "Light IV", "dark_iv": "Dark IV", "pseudo_iv": "Pseudo IV", "suns_voc": "SunsVoc"}
    a("scans = {}")
    for k, c in tasks_of(case):
        n = c.get("n")
        if k == "light_iv" and fca_follows(case):
            a("# the light I-V with the free-carrier absorption of the wafer following the solved carrier densities")
            a("from picaflor import iv as ivmod, tmodels")
            a("scan = ivmod.light_iv(lambda v, oc: tmodels.fca_coupled_solve(sim, v, oc)[0], sim.g_tot, sim.solver.voc_estimate(sim.g_tot),")
            a(f"                      {n}, sim.dev.series_r, sim.illumination_power)")
        elif k in types:
            a(f"scan, circuit = sim.iv({types[k]!r}, n_increments={n})")
        if k in types:
            a(f"scans[{k!r}] = scan")
            a(f"print({k!r}, 'isc', repr(None if scan.isc is None else float(scan.isc)))")
            a(f"for name in ('voc', 'pmax', 'ff', 'efficiency'):")
            a(f"    value = getattr(scan, name)")
            a(f"    print({k!r}, name, repr(None if value is None else float(value)))")
            a("# voltage (V), current density (A/cm2), power density (W/cm2) of the rows written, in order of voltage")
            a("rows = sorted([[float(x) for x in row] for i, row in enumerate(scan.table) if i >= 1 and scan.written[i]])")
            a(f"for row in rows:")
            a(f"    print({k!r}, 'row', *[repr(x) for x in row])")
        elif k == "eqe":
            a("from picaflor.robust import EQEUnavailableError")
            a("try:")
            a("    res = sim.eqe_fast()" if c["method"] == "Fast" else "    res = sim.eqe_accurate()")
            a("    print('eqe total_current', repr(float(res.total_current)))")
            a("    for lam, e, i in zip(res.lam, res.eqe, res.iqe):")
            a("        print('eqe row', repr(float(lam)), repr(float(e)), repr(float(i)))")
            a("except EQEUnavailableError as e:          # optics with no wavelength to scan")
            a("    print('eqe not available:', e)")
    extras = extras_of(case)
    if extras:
        a("")
        a("from picaflor import analysis")
    for k, c in extras:
        if k == "qss":
            a("for g in %r:" % [float(x) for x in np.logspace(np.log10(float(c["gmin"])), np.log10(float(c["gmax"])), int(c["n"]))])
            a("    try:")
            a("        r = analysis.qss_lifetime(dev, [g], numerics=numerics)[0]")
            a("    except RuntimeError as e:          # QSSLifetimeError: no steady state at this generation")
            a("        print('qss left out:', e)")
            a("        continue")
            a("    print('qss', repr(float(r['G'])), repr(float(r['dn_av'])), repr(float(r['tau_eff'])))")
        elif k == "tempco":
            a("if thermal is None:")
            a("    print('tempco not available')")
            a("else:")
            a("    coef, (low, high) = analysis.temperature_coefficients(thermal, float(dev.temperature_c), %r, numerics=numerics)" % float(c.get("delta", 1.0)))
            a("    for name in ('voc', 'isc', 'ff', 'efficiency'):")
            a("        print('tempco', name, repr(float(coef[name])))")
        elif k == "lambertian":                                    # Gate G55
            a("lam = analysis.lambertian_reference(dev, %r, numerics=numerics)" % float(c["n"]))
            a("for name in ('J_gen', 'J_gen_lambertian', 'avoidable'):")
            a("    print('lambertian', name, repr(float(lam[name])))")
        elif k == "reverse":
            a("sim = Simulation(dev, numerics=numerics)")
            a("volts = [float(v) for v in np.linspace(%r, 0.0, %d)]" % (float(c["vmin"]), int(c["n"])))
            if not c.get("light"):
                a("rev = sim.sweep(volts, gen=np.zeros_like(sim.gen), g_tot=0.0)   # in the dark")
            elif fca_follows(case):
                a("from picaflor import tmodels")
                a("rev = [tmodels.fca_coupled_solve(sim, v)[0] for v in volts]   # following the solved carrier densities")
            else:
                a("rev = sim.sweep(volts)")
            a("for v, r in zip(volts, rev):")
            a("    print('reverse', repr(v), repr(float(r.j_terminal)))")
        else:
            a("j, rs = analysis.rs_curve(scans['light_iv'], scans['pseudo_iv'])")
            a("for jj, rr in zip(j, rs):")
            a("    print('rs', repr(float(jj)), repr(float(rr)))")
            a("print('rs_mpp', repr(float(analysis.rs_mpp(scans['light_iv'], scans['pseudo_iv']))))")
    return "\n".join(L) + "\n"

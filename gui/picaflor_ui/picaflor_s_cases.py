"""picaflor-s cases: one surface region (texture, diffusion, charge, passivation, coating) and its three macros.

A picaflor-s case is a JSON object ``{"version": 1, "name", "device": {...}, "coating": [...], "statistics": {...}}`` made of the shown fields only
(the resolution, stop goal and iteration limit are part of ``device``). ``build_pc3s_device`` is the one place where it becomes a
``PC3SDevice``; the tests compare ``run_pc3s`` with the direct picaflor-s calls bit for bit.
"""
from __future__ import annotations

import math
import time
import warnings
from dataclasses import replace

from .cases import CaseError, _num

# materials of the example notebooks that picaflor-s does not list itself (illustrative sets, notebook 8)
EXTRA_MATERIALS = {
    "a-Si:H (illustrative, notebook 8)": (4.3, 0.3, 1.7, 3.0, 0.0),
    "ITO (illustrative, notebook 8)": (1.95, -0.1, 3.8, 1.0, 0.0008),
}
NONE = "(none)"

_S, _F = "select", "float"


def _fields():
    tex = ["Planar", "Pyramids", "Inverted", "Grooves"]
    shape3 = ["Uniform", "Linear", "Log"]
    return [
        {"title": "Wafer", "fields": [
            {"key": "doping_type", "label": "Wafer type", "kind": _S, "options": ["p-type", "n-type"],
             "help": "Doping type of the wafer under the surface region."},
            {"key": "doping", "label": "Doping", "kind": _F, "unit": "cm⁻³", "lo": 1e12, "hi": 1e21,
             "help": "Net doping density of the wafer (a positive number)."},
            {"key": "tau_n_us", "label": "Electron lifetime", "kind": _F, "unit": "µs", "lo": 1e-3, "hi": 1e8,
             "help": "Bulk Shockley-Read-Hall lifetime of electrons in the box."},
            {"key": "tau_p_us", "label": "Hole lifetime", "kind": _F, "unit": "µs", "lo": 1e-3, "hi": 1e8,
             "help": "Bulk Shockley-Read-Hall lifetime of holes in the box."},
            {"key": "temperature_c", "label": "Temperature", "kind": _F, "unit": "°C", "lo": -50, "hi": 200,
             "help": "Temperature of the region. It sets the thermal voltage and ni."},
            {"key": "base_height_um", "label": "Box height below the texture", "kind": _F, "unit": "µm", "lo": 0.05, "hi": 50,
             "help": "Thickness of wafer simulated under the surface. A few diffusion depths is enough; the box ends in an ideal contact."},
        ]},
        {"title": "Texture", "fields": [
            {"key": "texture_type", "label": "Texture", "kind": _S, "options": tex,
             "help": "Surface shape: flat, upright pyramids, inverted pyramids or grooves."},
            {"key": "texture_angle_deg", "label": "Facet angle", "kind": _F, "unit": "°", "lo": 0, "hi": 89,
             "help": "Angle of the facets to the surface (54.7° for etched silicon). Ignored when the surface is planar."},
            {"key": "texture_depth_um", "label": "Texture height", "kind": _F, "unit": "µm", "lo": 0, "hi": 50,
             "help": "Height of the pyramids or depth of the grooves. 0 means planar."},
        ]},
        {"title": "Diffusion", "fields": [
            {"key": "diffusion_shape", "label": "Profile", "kind": _S, "options": ["none", "gaussian", "erfc"],
             "help": "Shape of the diffused or implanted dopant profile: none, Gaussian (limited source) or erfc (constant source)."},
            {"key": "diffusion_type", "label": "Dopant type", "kind": _S, "options": ["n-type", "p-type"],
             "help": "Type of the diffused layer. The opposite type to the wafer makes a junction."},
            {"key": "diffusion_peak", "label": "Peak doping", "kind": _F, "unit": "cm⁻³", "lo": 1e12, "hi": 1e22,
             "help": "Doping density at the surface of the profile."},
            {"key": "diffusion_depth_um", "label": "Depth", "kind": _F, "unit": "µm", "lo": 0.005, "hi": 20,
             "help": "Characteristic depth of the profile (diffusion length scale)."},
        ]},
        {"title": "Surface charge and passivation", "fields": [
            {"key": "charge_shape", "label": "Charge profile", "kind": _S, "options": shape3,
             "help": "How the fixed charge changes from the peak of the texture to its valley."},
            {"key": "charge_peak", "label": "Fixed charge at the peak", "kind": _F, "unit": "cm⁻²", "lo": -1e14, "hi": 1e14,
             "help": "Fixed charge density in the passivation layer. Positive for SiNx or SiOx, negative for AlOx."},
            {"key": "charge_valley", "label": "Fixed charge in the valley", "kind": _F, "unit": "cm⁻²", "lo": -1e14, "hi": 1e14,
             "help": "Fixed charge density at the bottom of the texture (equal to the peak value for a uniform charge)."},
            {"key": "s_shape", "label": "S profile", "kind": _S, "options": shape3,
             "help": "How the surface recombination velocity changes from the peak of the texture to its valley."},
            {"key": "s_peak", "label": "Surface velocity at the peak", "kind": _F, "unit": "cm/s", "lo": 0, "hi": 1e7,
             "help": "Surface recombination velocity at the interface with the wafer (the same for electrons and holes)."},
            {"key": "s_valley", "label": "Surface velocity in the valley", "kind": _F, "unit": "cm/s", "lo": 0, "hi": 1e7,
             "help": "Surface recombination velocity at the bottom of the texture."},
        ]},
        {"title": "Recombination macro", "fields": [
            {"key": "contact_mode", "label": "Box boundary", "kind": _S, "options": ["Bipolar", "Floating"],
             "help": "The contact condition of the dark solves of the Recombination macro. Bipolar: the carrier of the wafer's type is held at the bottom contact and the other carrier at the textured surface, so the voltage drops across the junction. Floating: both are held at the bottom contact and the surface has no contact, for a surface without a junction in the box such as an SHJ front. The Sheet Rho and Spectral macros use their own conditions. The explorer below has its own choice of mode."},
        ]},
    ]


FIELD_GROUPS = _fields()

#: names the form of a stored picaflor-s result; raise it when the result changes shape so that older stored runs are not loaded again
RESULT_FORMAT = 13            # 13: the physics record carries the mobility model (Gate G19); stored results of format 12 are not reused (12: physics record, Gate G18)

#: the numerical settings of the whole tab (three macros and the explorer); shown in the row beside the Run button
NUMERIC_DEFAULTS = {"convergence": 1e-4, "max_iterations": 500}
MAX_LABEL = "Max (101, 81, 61 nodes in 1D, 2D, 3D)"
NUMERICS_FIELDS = [
    {"key": "resolution", "label": "Resolution in depth", "kind": "res",
     "help": "Number of grid intervals along the depth z of the box, from 10 to 80, or Max; the grid has one node more (40 intervals: 41 nodes). The lateral grid follows from it and from the texture height. The box is 1D for a planar surface, 2D for grooves and 3D for pyramids and inverted pyramids, and the three macros run on that box. Max uses 100, 80 or 60 intervals for a 1D, 2D or 3D box. More nodes are slower and approach the continuum solution. It applies to the three macros and to the explorer."},
    {"key": "convergence", "label": "Stop goal", "kind": _F, "lo": 1e-12, "hi": 1e-1,
     "help": "A solve stops when no potential changes by more than this fraction of the thermal voltage kT/q in an iteration (1e-4 is PC3S's value; 1e-12 to 0.1 is accepted). A smaller goal costs more iterations and approaches round-off; it changes the results far less than the resolution does. It applies to the three macros and to the explorer."},
    {"key": "max_iterations", "label": "Iteration limit", "kind": "int", "lo": 1, "hi": 5000,
     "help": "The most iterations a solve may take (whole number from 1 to 5000; 500 is PC3S's value). The default solver needs 2 to 16. If the limit is reached the solver tries PC3S's relaxation, and a solve that still does not converge is reported with a warning. It applies to the three macros and to the explorer."},
]
#: the voltages of the Recombination macro's fit: a number of points spread evenly from one voltage to another
FIT_DEFAULTS = {"points": 7, "v_from": 0.1, "v_to": 0.7}
FIT_FIELDS = [
    {"key": "points", "label": "Fit points", "name": "Fit points", "kind": "int", "lo": 3, "hi": 15,
     "help": "The number of dark solves, spread evenly from the first to the last voltage, that the two-diode fit goes through (whole number from 3 to 15; 7 by default). More points average the fit over more of the curve but cost one dark solve each. PC3S's own macro uses three points (0.3, 0.5 and 0.7 V); those three are always solved too and shown as the three-point comparison."},
    {"key": "v_from", "label": "from", "name": "Fit: first voltage", "kind": _F, "lo": 0.05, "hi": 0.85, "unit": "V",
     "help": "The lowest voltage of the fit, from 0.05 to 0.85 V (0.1 V by default). It must be below the highest voltage."},
    {"key": "v_to", "label": "to", "name": "Fit: last voltage", "kind": _F, "lo": 0.05, "hi": 0.85, "unit": "V",
     "help": "The highest voltage of the fit, from 0.05 to 0.85 V (0.7 V by default)."},
]
FIT_SPEC = {f["key"]: f for f in FIT_FIELDS}

FIELD_SPEC = {f["key"]: f for g in FIELD_GROUPS for f in g["fields"]}
FIELD_SPEC.update({f["key"]: f for f in NUMERICS_FIELDS})

BOX_GUIDANCE = ("Use Bipolar when the box contains a junction, that is a diffused layer of the opposite type to the wafer. "
                "Use Floating when it does not: no diffusion, or a layer of the wafer's type, as in the SHJ front and TOPCon rear examples. "
                "The Sheet Rho and Spectral macros use their own conditions. The explorer in section 2 has its own mode and starts at this choice.")

SCHENK_REF = "Schenk, J. Appl. Phys. 84, 3684 (1998)"
BGN_HELP = ("Band-gap narrowing of the heavily doped silicon. PC3S: PC3S's own apparent narrowing, 0.014 V·ln(N/1.4e17) per band "
            "above 1.4e17 cm⁻³ (it is fitted to measurements that already include the degeneracy of the carriers). "
            "Schenk 1998 (" + SCHENK_REF + "): the exchange-correlation part and the ionic part of the narrowing, worked out at every node "
            "from the carrier densities and the dopant densities of that node; the shift is split equally between the two bands. "
            "With incomplete ionisation the ionic part uses the ionised dopant densities. The ionic part does not weaken under injection. "
            "Schenk's narrowing is derived for degenerate statistics: use it with Fermi-Dirac statistics. "
            "It makes the solves slower.")

KLAASSEN_REF = "Klaassen, Solid-State Electron. 35, 953 and 961 (1992)"
MOBILITY_HELP = ("Mobility (diffusivity) of electrons and holes in the silicon. PC1D: PC3S's own model, PC1D's mobility from the doping at each node "
                 "(and the temperature), fixed for the whole solve. Klaassen 1992 (" + KLAASSEN_REF + "): the unified model, in which the mobility "
                 "of each carrier follows from the ionised donor and acceptor densities, the carrier densities (electrons and holes: carrier-carrier "
                 "scattering and screening) and the temperature, so it changes with injection and with the statistics and ionisation choices; it is the same model "
                 "as the one in the Physics tab of picaflor's Bulk panel. It makes the solves slower.")

STATISTICS_GROUP = {"title": "Silicon physics", "fields": [
    {"key": "mobility", "label": "Mobility", "kind": _S, "options": ["PC1D", "Klaassen"], "default": "PC1D",
     "names": ["PC1D silicon model (PC3S)", "Klaassen 1992 (doping, carrier densities, temperature)"],
     "help": MOBILITY_HELP},
    {"key": "statistics", "label": "Carrier statistics", "kind": _S, "options": ["Boltzmann", "Fermi-Dirac"],
     "names": ["Boltzmann (PC3S)", "Fermi-Dirac"],
     "help": "Fermi-Dirac statistics matter in heavily doped regions (above about 1e19 cm⁻³). Needs Nc and Nv."},
    {"key": "ionization", "label": "Dopant ionisation", "kind": _S, "options": ["full", "incomplete", "altermatt2006"],
     "names": ["Full (PC3S)", "Incomplete (a level and a degeneracy per dopant)", "Altermatt 2006 (dopant band)"],
     "help": "Incomplete ionisation: part of the donors and acceptors stays neutral at high doping. The first form needs the dopant levels and degeneracy factors below; Altermatt 2006 needs the species of the donor and of the acceptor. Both need Nc and Nv."},
    {"key": "donor", "label": "Donor species", "kind": _S, "options": "DONORS", "default": "P", "applies": "altermatt",
     "names": {"P": "Phosphorus", "As": "Arsenic"}, "help": "The donor element, for the Altermatt 2006 ionisation."},
    {"key": "acceptor", "label": "Acceptor species", "kind": _S, "options": "ACCEPTORS", "default": "B", "applies": "altermatt",
     "names": {"B": "Boron", "Al": "Aluminium"}, "help": "The acceptor element, for the Altermatt 2006 ionisation."},
    {"key": "ni_model", "label": "Intrinsic density ni", "kind": _S, "options": "NI_MODELS", "default": "PC3S",
     "names": {"PC3S": "PC3S (a curve through ni at 25 °C)", "sproul1991": "Sproul and Green 1991", "misiakos1993": "Misiakos and Tsamakis 1993",
               "sproul1993": "Sproul and Green 1993", "trupke2003": "Trupke 2003"},
     "help": "How ni changes with temperature. Every published fit is moved to PC3S's ni at 25 °C, so the choice matters only away from 25 °C."},
    {"key": "auger_model", "label": "Auger recombination", "kind": _S, "options": "AUGER_MODELS", "default": "constant",
     "names": {"constant": "Constant coefficients (PC3S)", "niewelt2022": "Niewelt 2022 (300 K)", "black2026": "Black 2026 (117 to 463 K)",
               "altermatt1997": "Altermatt 1997 (70 to 400 K)", "sentaurus": "Sentaurus Device (polynomial in temperature)"},
     "help": "Every choice but the first calculates the Auger rate from the local carrier densities at the temperature of the region."},
    {"key": "fca_model", "label": "Free-carrier absorption", "kind": _S, "options": "FCA_MODELS", "default": "none",
     "names": {"none": "Off (PC3S)", "baker_finch2014": "Baker-Finch 2014 (heavily doped silicon, 300 K)", "sturm_reaves1992": "Sturm and Reaves 1992 (∝ T·λ²)"},
     "help": "Light absorbed by the free carriers of the region; it generates no carriers and lowers the collected light of the spectral result."},
    {"key": "fca_t_law", "label": "Temperature law of Baker-Finch", "kind": _S, "options": ["linear", "none"], "default": "linear", "applies": "fca",
     "names": ["Proportional to T/300 (an assumption)", "No change with temperature"],
     "help": "Baker-Finch's fit holds at 300 K; the first choice multiplies it by the temperature ratio."},
    {"key": "t_other", "label": "Solve at another temperature", "kind": _S, "options": ["off", "on"], "default": "off",
     "names": ["No (the temperature above)", "Yes"],
     "help": "Yes: the inputs are those at the temperature typed above, and the region is solved at the temperature below. ni, the mobility and Schenk narrowing follow by themselves; the choices below convert the inputs that hold at one temperature only."},
    {"key": "t_solve_c", "label": "Temperature of the solve", "kind": _F, "unit": "°C", "lo": -100, "hi": 300, "default": 25.0, "applies": "t_other",
     "help": "The temperature at which the region is solved."},
    {"key": "t_dos", "label": "Nc and Nv against temperature", "kind": _S, "options": ["none", "green1990", "t32"], "default": "none", "applies": "t_other",
     "names": ["As typed", "Green 1990", "T^1.5"], "help": "How Nc and Nv are taken to the temperature of the solve."},
    {"key": "t_srh_law", "label": "SRH lifetimes against temperature", "kind": _S, "options": ["none", "power", "exp", "multiphonon"], "default": "none", "applies": "t_other",
     "names": ["As typed", "Power law, (T/300)^c", "Exponential, exp(c·(T/300 − 1))", "Capture barrier (c in eV)"],
     "help": "How the two lifetimes are taken to the temperature of the solve."},
    {"key": "t_srh_coeff", "label": "Coefficient c of the lifetime law", "kind": _F, "unit": "", "lo": -50, "hi": 50, "default": 0.0, "applies": "t_other",
     "help": "The number c of the law above: an exponent, or a capture barrier in eV."},
    {"key": "t_optics", "label": "Absorption against temperature", "kind": _S, "options": ["none", "green2022"], "default": "none", "applies": "t_other",
     "names": ["As in the spectrum table", "Green 2022 (measured temperature coefficients)"],
     "help": "How the absorption of silicon is taken to the temperature of the solve."},
    {"key": "t_auger", "label": "Auger coefficient of holes against temperature", "kind": _S, "options": ["none", "altermatt1997"], "default": "none", "applies": "t_other",
     "names": ["As typed", "Altermatt 1997"],
     "help": "With constant Auger coefficients: scales the coefficient of holes with Altermatt's temperature law (the coefficient of electrons has none there)."},
    {"key": "bgn", "label": "Band-gap narrowing", "kind": _S, "options": ["PC3S", "Schenk"], "default": "PC3S",
     "names": ["PC3S (0.014 V·ln(N/1.4e17) per band)", "Schenk 1998 (Fermi-Dirac statistics)"],
     "help": BGN_HELP},
    {"key": "nc", "label": "Nc", "kind": _F, "unit": "cm⁻³", "lo": 0, "hi": 1e22, "applies": "fd_or_incomplete",
     "help": "Effective density of states of the conduction band. Silicon at 300 K: about 2.86e19. 0 with Boltzmann statistics and full ionisation."},
    {"key": "nv", "label": "Nv", "kind": _F, "unit": "cm⁻³", "lo": 0, "hi": 1e22, "applies": "fd_or_incomplete",
     "help": "Effective density of states of the valence band. Silicon at 300 K: about 3.1e19."},
    {"key": "ed", "label": "Donor level Ec − Ed", "kind": _F, "unit": "eV", "lo": 0, "hi": 1, "applies": "incomplete",
     "help": "Energy of the donor level below the conduction band (phosphorus: about 0.045 eV). Used with incomplete ionisation."},
    {"key": "ea", "label": "Acceptor level Ea − Ev", "kind": _F, "unit": "eV", "lo": 0, "hi": 1, "applies": "incomplete",
     "help": "Energy of the acceptor level above the valence band (boron: about 0.045 eV). Used with incomplete ionisation."},
    {"key": "gd", "label": "Donor degeneracy", "kind": _F, "unit": "", "lo": 0, "hi": 10, "applies": "incomplete",
     "help": "Degeneracy factor of the donor level (2 for phosphorus). Used with incomplete ionisation."},
    {"key": "ga", "label": "Acceptor degeneracy", "kind": _F, "unit": "", "lo": 0, "hi": 10, "applies": "incomplete",
     "help": "Degeneracy factor of the acceptor level (4 for boron). Used with incomplete ionisation."},
]}

def bgn_warning_text():
    """The engine's own sentence for Schenk narrowing with Boltzmann statistics: the warning ``check_bgn`` raises on a probe device."""
    from picaflor_s import PC3SDevice
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        try:
            PC3SDevice(bgn="Schenk", statistics="Boltzmann").check_bgn()
        except Exception:                                           # pragma: no cover - the engine refuses nothing here
            return ""
    for w in wl:
        if w.category.__name__ == "SchenkBoltzmannWarning":
            return str(w.message)
    return ""


def _engine_lists():
    """The lists of the options added in 0.36 are the engine's (``picaflor_s.temperature``); the names are the page's."""
    from picaflor_s import temperature as T
    for f in STATISTICS_GROUP["fields"]:
        if isinstance(f["options"] if f["kind"] == _S else None, str):
            opts = list(getattr(T, f["options"]))
            f["options"], f["names"] = opts, [f["names"][o] for o in opts]


_engine_lists()
STAT_SPEC = {f["key"]: f for f in STATISTICS_GROUP["fields"]}
#: the inputs added in 0.36 (Gate G46): at their default they are not part of a run's key
NEW_STAT_KEYS = ("donor", "acceptor", "ni_model", "auger_model", "fca_model", "fca_t_law", "t_other", "t_solve_c", "t_dos", "t_srh_law",
                 "t_srh_coeff", "t_optics", "t_auger")
T_KEYS = ("t_other", "t_solve_c", "t_dos", "t_srh_law", "t_srh_coeff", "t_optics", "t_auger")


def key_view(case):
    """The case as a run's key sees it: an input added in 0.36 that is at its default is left out, so that a case without
    the new inputs keeps the key it had."""
    st = case.get("statistics") if isinstance(case, dict) else None
    if not isinstance(st, dict) or not any(k in st for k in NEW_STAT_KEYS):
        return case
    out = dict(case)
    out["statistics"] = {k: v for k, v in st.items() if k not in NEW_STAT_KEYS or v != STAT_SPEC[k]["default"]}
    return out


def materials():
    from picaflor_s.defaults import COATINGS
    return [NONE] + list(COATINGS) + list(EXTRA_MATERIALS)


TYPICAL = {"nc300": 2.86e19, "nv300": 3.1e19, "ed": 0.045, "ea": 0.045, "gd": 2.0, "ga": 4.0, "exponent": 1.5,
           "t_ref_k": 300.0, "t_offset": 273.15,
           "text": "Typical silicon values: Nc and Nv at 300 K scaled with T^1.5; phosphorus donor level 0.045 eV (degeneracy 2); "
                   "boron acceptor level 0.045 eV (degeneracy 4)."}
RESOLUTIONS = [10, 20, 30, 40, 50, 60, 70, 80, "Max"]


def material_params():
    """name -> (n at 2 eV, dn/dE, Eg, k_band, k_FCA, note) of every named coating material."""
    from picaflor_s.defaults import COATINGS, SELLMEIER
    out = {}
    for name, p in COATINGS.items():
        note = SELLMEIER[name][1] if name in SELLMEIER else "picaflor-s workbook example (Optics!F4:G8)"
        out[name] = {"params": list(p), "note": note, "sellmeier": name in SELLMEIER}
    for name, p in EXTRA_MATERIALS.items():
        out[name] = {"params": list(p), "note": "Illustrative set of example notebook 8; replace with measured data.",
                     "sellmeier": False}
    return out


def spec():
    import copy
    stat = copy.deepcopy(STATISTICS_GROUP)
    return {"groups": FIELD_GROUPS, "statistics": stat, "bgn_warning": bgn_warning_text(),
            "materials": materials(),
            "typical": TYPICAL, "resolutions": RESOLUTIONS, "material_params": material_params(),
            "coating_help": "Up to three coating layers, the first next to the silicon. Thickness in nm; the materials are "
                            "picaflor-s's own parameter sets (n at 2 eV, its slope, an absorption edge) or illustrative sets from the notebooks.",
            "presets": PRESETS, "modes": MODE_INFO, "fit": FIT_FIELDS, "fit_defaults": FIT_DEFAULTS,
            "numerics": NUMERICS_FIELDS, "resolution_max_label": MAX_LABEL, "box_guidance": BOX_GUIDANCE}


# ---------------------------------------------------------------- the five contact modes of the explorer
MODE_INFO = [
    {"key": "Bipolar", "label": "Bipolar", "voltage": "V", "light": True,
     "text": "Both carriers are held at a contact: the carrier of the wafer's type at the bottom of the box and the other carrier at the textured surface, so the voltage V falls across the junction. This is the condition of the dark solves behind J01 and J02."},
    {"key": "Floating", "label": "Floating", "voltage": "V", "light": True,
     "text": "Both quasi-Fermi levels are held at the bottom contact and the textured surface has no contact. Use it for a surface without a junction in the box, such as the front of a heterojunction cell. The splitting at the bottom is V."},
    {"key": "Open", "label": "Open", "voltage": None, "light": True,
     "text": "No contact is applied and no voltage is entered. In the dark nothing drives the box and the result is the equilibrium state. Under one sun the splitting rises until recombination equals generation, which is the open-circuit state of the box; its splitting is reported."},
    {"key": "FlatBand", "label": "FlatBand", "voltage": "V", "light": True,
     "text": "The quasi-Fermi levels are held flat at +V/2 and −V/2 everywhere in the silicon and only the electrostatic potential is solved: the band bending that doping and surface charge produce at that splitting. Light changes only the generation map. PC3S uses this state as the reference of its collection efficiency. There is no transport current: the current maps are the Γ-corrected values and are not a transport current."},
    {"key": "Lateral", "label": "Lateral", "voltage": "mV", "light": False,
     "text": "A voltage in millivolts is applied between the two end faces of the box along the first lateral direction, and the current is carried along the diffused layer. The sheet resistance of the Sheet Rho macro is 0.001·V/I of this current. Dark only."},
]
MODE_KEYS = [m["key"] for m in MODE_INFO]


# ---------------------------------------------------------------- presets (from the example notebooks 6-9)
_MAT = dict(nc=2.86e19, nv=3.1e19, ed=0.045, ea=0.045, gd=2.0, ga=4.0)


def _case(name, text, dev, coating, stat=None, res=40):
    stat = None if stat is None else {"bgn": "PC3S", "mobility": "PC1D", **stat}
    d = dict(dev)
    d["resolution"] = res
    return {"version": 1, "name": name, "description": text, "device": d,
            "coating": [{"material": m, "nm": t} for m, t in coating] + [{"material": NONE, "nm": 0.0}] * (3 - len(coating)),
            "statistics": dict(stat or {"statistics": "Boltzmann", "ionization": "full", "bgn": "PC3S", "mobility": "PC1D", "nc": 0.0, "nv": 0.0, "ed": 0.0,
                                         "ea": 0.0, "gd": 0.0, "ga": 0.0})}


def _dev(**kw):
    base = {"doping_type": "p-type", "doping": 1e16, "tau_n_us": 10.0, "tau_p_us": 100.0, "temperature_c": 25.0,
            "base_height_um": 2.0, "texture_type": "Pyramids", "texture_angle_deg": 54.7, "texture_depth_um": 3.0,
            "diffusion_shape": "gaussian", "diffusion_type": "n-type", "diffusion_peak": 2e19, "diffusion_depth_um": 0.3,
            "charge_shape": "Uniform", "charge_peak": 1e12, "charge_valley": 1e12, "s_shape": "Uniform", "s_peak": 1000.0,
            "s_valley": 1000.0, "contact_mode": "Bipolar", "resolution": 40, **NUMERIC_DEFAULTS}
    base.update(kw)
    return base


PRESETS = [
    {"id": "emitter", "name": "PERC phosphorus emitter",
     "text": "Front of a PERC cell: p-type wafer of 1e16 cm⁻³, pyramids of 54.7° and 3 µm depth, phosphorus (n+) Gaussian diffusion of 2e19 cm⁻³ peak and 0.3 µm depth, SiO2 and SiN coating (example notebook 6). Illustrative values.",
     "case": _case("PERC phosphorus emitter", "PERC phosphorus emitter (example notebook 6). Illustrative.", _dev(),
                   (("SiO2 (PC3S example)", 5.0), ("SiN 2.1 (PC3S example)", 70.0)))},
    {"id": "topcon_front", "name": "TOPCon front: boron emitter",
     "text": "n-type wafer, boron Gaussian emitter on pyramids, AlOx/SiNx (notebook 7). Takes about 15 s.",
     "case": _case("TOPCon front", "TOPCon front: boron emitter on pyramids, AlOx/SiNx (notebook 7). Illustrative.",
                   _dev(doping_type="n-type", doping=5e15, tau_n_us=5000.0, tau_p_us=5000.0, base_height_um=2.0,
                        diffusion_type="p-type", diffusion_peak=1.5e19, diffusion_depth_um=0.5, charge_peak=-2e12,
                        charge_valley=-2e12, s_peak=3000.0, s_valley=3000.0),
                   (("Al2O3 (Malitson-Dodge 1972, o)", 5.0), ("SiN 2.1 (PC3S example)", 75.0)))},
    {"id": "shj_front", "name": "SHJ front: a-Si:H and ITO",
     "text": "Equivalent crystalline surface of a heterojunction cell: no diffusion, low S, positive charge, absorbing a-Si:H and ITO layers (notebook 8).",
     "case": _case("SHJ front", "SHJ front: equivalent c-Si surface under a-Si:H/ITO (notebook 8). Illustrative.",
                   _dev(doping_type="n-type", doping=5e15, tau_n_us=5000.0, tau_p_us=5000.0, diffusion_shape="none",
                        diffusion_type="n-type", charge_peak=5e11, charge_valley=5e11, s_peak=2.0, s_valley=2.0,
                        contact_mode="Floating"),
                   (("a-Si:H (illustrative, notebook 8)", 10.0), ("ITO (illustrative, notebook 8)", 75.0)), res=30)},
    {"id": "topcon_rear", "name": "TOPCon rear: n+ tail, with modern physics",
     "text": "Planar n+ in-diffusion under SiOx/poly-Si on an n-type wafer (notebook 9), with Fermi-Dirac statistics and incomplete ionisation switched on.",
     "case": _case("TOPCon rear", "TOPCon rear: n+ in-diffusion under SiOx/poly-Si (notebook 9), Fermi-Dirac statistics and incomplete ionisation. Illustrative.",
                   _dev(doping_type="n-type", doping=5e15, tau_n_us=5000.0, tau_p_us=5000.0, texture_type="Planar",
                        texture_angle_deg=54.7, texture_depth_um=0.0, base_height_um=1.0, diffusion_type="n-type",
                        diffusion_shape="erfc", diffusion_peak=1e20, diffusion_depth_um=0.05, charge_peak=0.0,
                        charge_valley=0.0, s_peak=100.0, s_valley=100.0, contact_mode="Floating"),
                   (), stat={"statistics": "Fermi-Dirac", "ionization": "incomplete", **_MAT}, res=60)},
]


def _schenk_variant(preset, pid, name, text):
    """A preset made in code from another one: the same case with ``bgn = "Schenk"`` and nothing else changed (no new values)."""
    import copy
    c = copy.deepcopy(preset["case"])
    c["statistics"]["bgn"] = "Schenk"
    c["name"] = name
    c["description"] = text
    return {"id": pid, "name": name, "text": text, "case": c}


PRESETS.append(_schenk_variant(
    PRESETS[3], "topcon_rear_schenk", "TOPCon rear: Fermi-Dirac, incomplete ionisation and Schenk",
    "The TOPCon rear example (notebook 9) with Schenk 1998 band-gap narrowing in place of PC3S's: Fermi-Dirac statistics, incomplete "
    "ionisation and Schenk. Illustrative."))


def new_case(pid):
    import copy
    for p in PRESETS:
        if p["id"] == pid:
            c = copy.deepcopy(p["case"])
            c["fit"] = dict(FIT_DEFAULTS)
            return c
    raise CaseError(f"Unknown picaflor-s preset {pid!r}.")


# ---------------------------------------------------------------- case -> device
def _custom_materials(case):
    """name -> five-number parameter set of the case's own coating materials."""
    from picaflor_s.defaults import COATINGS
    from . import nk
    raw = case.get("custom_materials") or {}
    if not isinstance(raw, dict) or len(raw) > 20:
        raise CaseError("The custom coating materials must be a list of at most 20 named parameter sets.")
    out = {}
    for name, p in raw.items():
        if not isinstance(name, str) or not (1 <= len(name.strip()) <= 60):
            raise CaseError("A custom coating material needs a name of 1 to 60 characters.")
        if name in COATINGS or name in EXTRA_MATERIALS or name == NONE:
            raise CaseError(f"The custom material name {name!r} is already used by a built-in material.")
        out[name] = nk.check_params(p, f"The custom material {name!r}")
    return out


def _bounded(v, f):
    """A number (a whole number for kind ``int``) inside the field's limits; the message names the field and the range."""
    name = f.get("name", f["label"])
    try:
        return _num(v, name, lo=f["lo"], hi=f["hi"], integer=f["kind"] == "int")
    except CaseError as e:
        what = "a whole number" if f["kind"] == "int" else "a number"
        raise CaseError(f"{name} must be {what} from {f['lo']:g} to {f['hi']:g}.") from e


def open_case(case):
    """A picaflor-s case read from a file: refused with a plain message when it is not one, otherwise returned with the settings
    that older files lack filled in. The case is validated with the same code that runs it."""
    import copy
    if not isinstance(case, dict):
        raise CaseError("This file does not hold a case: a JSON object is expected.")
    if "front" in case and "tasks" in case:
        raise CaseError("This is a picaflor case. Open it on the Start tab.")
    if not isinstance(case.get("device"), dict) or "coating" not in case:
        raise CaseError("This file is not a picaflor-s case: it has no device part and no coating part.")
    c = copy.deepcopy(case)
    for k, v in NUMERIC_DEFAULTS.items():
        c["device"].setdefault(k, v)
    if isinstance(c.get("statistics"), dict):
        c["statistics"].setdefault("bgn", "PC3S")          # a file of version 0.16 or earlier has no ``bgn``: PC3S's own narrowing
        c["statistics"].setdefault("mobility", "PC1D")     # a file of version 0.18 or earlier has no ``mobility``: PC3S's own mobility
    build_pc3s_device(c)
    p, a, b = fit_settings(c)                       # an older file without the fit part gets the defaults
    c["fit"] = {"points": p, "v_from": a, "v_to": b}
    return c


def _statistics_input_applies(kw, kind):
    """Whether an input of the silicon physics applies with the choices already read into ``kw``: Nc and Nv with Fermi-Dirac statistics
    or incomplete ionisation, the dopant levels and degeneracies with incomplete ionisation."""
    if kind == "incomplete":
        return kw["ionization"] == "incomplete"
    if kind == "altermatt":
        return kw["ionization"] == "altermatt2006"
    if kind == "fca":
        return kw.get("fca_model") == "baker_finch2014"
    if kind == "t_other":
        return kw.get("t_other") == "on"
    return kw["statistics"] == "Fermi-Dirac" or kw["ionization"] != "full"


def build_pc3s_device(case, quiet=False):
    """The ``PC3SDevice`` of a picaflor-s case; raises ``CaseError`` with a plain message. The engine's warning for Schenk narrowing with
    Boltzmann statistics (``SchenkBoltzmannWarning``) is raised here, so a run collects it; ``quiet`` suppresses it for callers that
    only need the device (job keys, size estimates)."""
    from picaflor_s import PC3SDevice
    from picaflor_s.defaults import coating_table
    if not isinstance(case, dict):
        raise CaseError("The picaflor-s case is not a JSON object.")
    d = case.get("device") or {}
    kw = {}
    for key, f in FIELD_SPEC.items():
        v = d.get(key, NUMERIC_DEFAULTS.get(key))          # a case saved before the stop goal and the iteration limit existed
        if f["kind"] == _S:
            if v not in f["options"]:
                raise CaseError(f"{f['label']}: {v!r} is not one of the choices.")
            kw[key] = v
        elif key in NUMERIC_DEFAULTS:
            kw[key] = _bounded(v, f)
        elif f["kind"] == _F:
            kw[key] = _num(v, f["label"], lo=f["lo"], hi=f["hi"])
        else:                                              # resolution
            if v == "Max":
                kw[key] = "Max"
            else:
                try:
                    kw[key] = _num(v, "Resolution in depth", lo=10, hi=80, integer=True)
                except CaseError as e:
                    raise CaseError("Resolution in depth must be a whole number from 10 to 80, or Max.") from e
    for k in ("doping", "tau_n_us", "tau_p_us"):
        if kw[k] <= 0:
            raise CaseError(f"{FIELD_SPEC[k]['label']} must be above zero.")
    st = case.get("statistics") or {}
    for key, f in STAT_SPEC.items():
        v = st.get(key, f["default"]) if "default" in f else st.get(key)       # a case file of 0.16 has no ``bgn``, one of 0.18 no ``mobility``: PC3S's own
        if f["kind"] == _S:
            if v not in f["options"]:
                raise CaseError(f"{f['label']}: {v!r} is not one of the choices.")
            kw[key] = v
        elif "applies" in f and not _statistics_input_applies(kw, f["applies"]):
            try:                                                   # a hidden input keeps whatever value it has; a bad one does not stop the run
                kw[key] = _num(v, f["label"], lo=f["lo"], hi=f["hi"])
            except CaseError:
                kw[key] = 0.0
        else:
            kw[key] = _num(v, f["label"], lo=f["lo"], hi=f["hi"])
    if (kw["statistics"] == "Fermi-Dirac" or kw["ionization"] != "full") and not (kw["nc"] > 0 and kw["nv"] > 0):
        raise CaseError("Fermi-Dirac statistics and incomplete ionisation need Nc and Nv above zero "
                        "(silicon at 300 K: 2.86e19 and 3.1e19 cm⁻³).")
    if kw["ionization"] == "incomplete" and not (kw["gd"] > 0 and kw["ga"] > 0):
        raise CaseError("Incomplete ionisation needs the donor and acceptor degeneracy factors above zero "
                        "(2 for phosphorus, 4 for boron) and the dopant levels.")
    customs = _custom_materials(case)
    layers = []
    rows = case.get("coating")
    if not isinstance(rows, list) or len(rows) != 3:
        raise CaseError("The coating needs three rows (use (none) for an unused layer).")
    from picaflor_s.defaults import COATINGS
    for i, r in enumerate(rows):
        m = (r or {}).get("material")
        t = _num((r or {}).get("nm"), f"Coating layer {i + 1} thickness", lo=0, hi=2000)
        if m == NONE or t == 0:
            continue
        if m in customs:
            layers.append((customs[m], t))
        elif m in COATINGS:
            layers.append((m, t))
        elif m in EXTRA_MATERIALS:
            layers.append((EXTRA_MATERIALS[m], t))
        else:
            raise CaseError(f"Coating layer {i + 1}: {m!r} is not a known material.")
    tk = {k: kw.pop(k) for k in T_KEYS}
    try:
        dev = PC3SDevice(description=str(case.get("description", ""))[:300], coating=coating_table(layers), **kw)
        if tk["t_other"] == "on":                           # the inputs hold at the temperature typed; the solve is at another
            dev = dev.with_temperature(tk["t_solve_c"], dos=None if tk["t_dos"] == "none" else tk["t_dos"],
                                       auger=None if tk["t_auger"] == "none" else tk["t_auger"],
                                       srh_law=None if tk["t_srh_law"] == "none" else tk["t_srh_law"], srh_coeff=tk["t_srh_coeff"],
                                       optics=None if tk["t_optics"] == "none" else tk["t_optics"])
        dev.check_statistics()
        dev.check_mobility()
        with warnings.catch_warnings():
            if quiet:
                warnings.simplefilter("ignore")
            dev.check_bgn()
    except ValueError as e:
        raise CaseError(str(e)) from e
    return dev


def physics_of(dev):
    """The silicon physics a ``PC3SDevice`` carries, read back from the device: statistics, ionisation, band-gap narrowing and the inputs
    that apply to them, with one line of text for the results panel."""
    fd = dev.statistics == "Fermi-Dirac"
    inc = dev.ionization == "incomplete"
    inputs = {}
    if fd or inc:
        inputs.update(nc=float(dev.nc), nv=float(dev.nv))
    if inc:
        inputs.update(ed=float(dev.ed), ea=float(dev.ea), gd=float(dev.gd), ga=float(dev.ga))
    names = {"Boltzmann": "Boltzmann statistics", "Fermi-Dirac": "Fermi-Dirac statistics"}
    line = "Physics: %s, %s ionisation, %s band-gap narrowing, %s mobility" % (
        names[dev.statistics], "incomplete" if inc else "full", "Schenk 1998" if dev.bgn == "Schenk" else "PC3S",
        "Klaassen 1992" if dev.mobility == "Klaassen" else "PC1D")
    if inputs:
        parts = ["Nc %.4g and Nv %.4g cm⁻³" % (inputs["nc"], inputs["nv"])]
        if inc:
            parts.append("Ed %.4g and Ea %.4g eV, gd %.4g and ga %.4g" % (inputs["ed"], inputs["ea"], inputs["gd"], inputs["ga"]))
        line += " (" + ", ".join(parts) + ")"
    elif dev.bgn == "PC3S" and dev.mobility == "PC1D":
        line += " (PC3S's own physics)"
    return {"statistics": dev.statistics, "ionization": dev.ionization, "bgn": dev.bgn, "mobility": dev.mobility, "inputs": inputs, "line": line + "."}


# ---------------------------------------------------------------- the Recombination macro with a chosen number of voltages
ENGINE_VOLTAGES = (0.3, 0.7, 0.5)     # PC3S's three voltages in PC3S's order: these solves give the three-point comparison


def fit_settings(case):
    """The fit of a case as ``(points, v_from, v_to)``, checked; a case without a ``fit`` part takes the defaults."""
    raw = case.get("fit") if isinstance(case, dict) else None
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise CaseError("The fit settings of the case must be a JSON object.")
    vals = {k: _bounded(raw.get(k, FIT_DEFAULTS[k]), f) for k, f in FIT_SPEC.items()}
    if not vals["v_from"] < vals["v_to"]:
        raise CaseError("Fit: the first voltage must be below the last voltage.")
    return int(vals["points"]), float(vals["v_from"]), float(vals["v_to"])


def j0_table_on(case) -> bool:
    """Whether the case asks for the injection-dependent J0 (``fit.j0_table``, Gate G54), checked."""
    v = ((case.get("fit") if isinstance(case, dict) else None) or {}).get("j0_table", False)
    if not isinstance(v, bool):
        raise CaseError("The J0 against voltage is on or off.")
    return v


def fit_voltages(points, v_from, v_to):
    """The fit voltages: ``points`` values evenly from ``v_from`` to ``v_to``, rounded to six decimals."""
    return [round(v_from + i * (v_to - v_from) / (points - 1), 6) for i in range(points)]


def fit_with_fallback(data, vt):
    """``two_diode_fit`` with the fall-back rules of PC3S's Recombination macro (a term is dropped when its fitted value is negative)."""
    from picaflor_s.macros import two_diode_fit
    ok, j1, j2, gsh = two_diode_fit(data, True, True, True, vt)
    if not ok:
        if gsh < 0:
            ok, j1, j2, gsh = two_diode_fit(data, False, True, True, vt)
        if j1 < 0:
            ok, j1, j2, gsh = two_diode_fit(data, True, True, False, vt)
        if j2 < 0:
            ok, j1, j2, gsh = two_diode_fit(data, True, False, True, vt)
    return ok, j1, j2, gsh


def recombination_macro(s, voltages=None):
    """The Recombination macro of PC3S with a chosen set of voltages (default: seven from 0.1 to 0.7 V): dark solves in the
    Bipolar (or Floating) mode of the box, then the weighted two-diode fit through all of them. The engine's own macro fits
    exactly three points (0.3, 0.5, 0.7 V); these are solved first, in the engine's order, and their fit is returned as
    ``fit3`` for comparison. ``iv`` and the fit hold the chosen voltages only."""
    from picaflor_s.constants import MODES, Q
    if voltages is None:
        voltages = fit_voltages(**{"points": FIT_DEFAULTS["points"], "v_from": FIT_DEFAULTS["v_from"], "v_to": FIT_DEFAULTS["v_to"]})
    d = s.dev
    mode = d.contact_mode if d.contact_mode in ("Floating", "FlatBand") else "Bipolar"
    s.dev = d = replace(d, illumination="Dark", contact_mode=mode)
    s.reset()
    js, solves = {}, {}
    for v in list(ENGINE_VOLTAGES) + [v for v in voltages if v not in ENGINE_VOLTAGES]:
        r = s.solve_nodes(MODES[mode], v)
        js[v] = Q * r.total_recombination
        solves[v] = r
    s.dev = replace(d, voltage=0.5)
    data = sorted((v, js[v]) for v in voltages)
    data3 = [(v, js[v]) for v in (0.3, 0.5, 0.7)]
    ok, j1, j2, gsh = fit_with_fallback(data, s.vt)
    ok3, k1, k2, kg = fit_with_fallback(data3, s.vt)
    return dict(J01=1e15 * j1, J02=1e9 * j2, Gsh=1000 * gsh, iv=data, solves=solves, mode=mode, vt=float(s.vt),
                converged=all(solves[v].converged for v in list(ENGINE_VOLTAGES) + list(voltages)),
                fit3=dict(J01=1e15 * k1, J02=1e9 * k2, Gsh=1000 * kg))


# ---------------------------------------------------------------- the macros
def _f(x):
    return None if x is None else float(x)


def free_carriers_of(dev):
    """The free carriers of the region for the free-carrier absorption of a wafer (Gate G45): the engine's
    ``PC3S.free_carriers()`` after a dark solve at 0 V of the same device. ``sheet``: electrons and holes above the wafer's
    background per projected area, cm⁻²; ``profile``: for a planar region, rows (depth in µm, electrons, holes in cm⁻³)."""
    from dataclasses import replace as _replace
    from picaflor_s import PC3S
    s = PC3S(_replace(dev, illumination="Dark", voltage=0.0))
    res = s.solve()
    fc = s.free_carriers()
    return {"sheet": [float(fc["sheet"][0]), float(fc["sheet"][1])],
            "profile": None if fc["profile"] is None else [[float(a), float(b), float(c)] for a, b, c in fc["profile"]],
            "converged": bool(getattr(res, "converged", True))}


def run_pc3s(case, emit=lambda *a, **k: None):
    """Run the three macros (Recombination, Sheet Rho, Spectral) and return the result as plain data. The warnings the engine
    raises (a Newton solve that fell back to relaxation, say) are listed in ``warnings``; the macros whose solves did not
    converge in ``not_converged``."""
    with warnings.catch_warnings(record=True) as wl:
        warnings.simplefilter("always")
        out = _run_pc3s(case, emit)
    out["warnings"] = sorted({f"{w.category.__name__}: {w.message}" for w in wl})
    return out


def _run_pc3s(case, emit):
    import picaflor_s
    from picaflor_s import PC3S
    from picaflor_s.coupling import NTYPE
    t0 = time.perf_counter()
    dev = build_pc3s_device(case)
    points, v_from, v_to = fit_settings(case)
    emit("step", name="Preparing the box", state="running")
    t = time.perf_counter()
    s = PC3S(dev)
    emit("step", name="Preparing the box", state="done", seconds=time.perf_counter() - t)
    out = {"picaflor_s_version": getattr(picaflor_s, "__version__", ""), "physics": physics_of(dev),
           "grid": {"ndim": int(s.ndim), "nx": int(s.nx), "ny": int(s.ny), "nz": int(s.nz),
                    "dz_nm": float(s.dz * 1e7), "box_um": float(s.H * 1e4)},
           "timings": {}}
    emit("step", name="Recombination macro", state="running")
    t = time.perf_counter()
    rec = recombination_macro(s, fit_voltages(points, v_from, v_to))
    vt = rec["vt"]
    fit = [rec["J01"] * 1e-15 * (math.exp(v / vt) - 1) + rec["J02"] * 1e-9 * (math.exp(v / (2 * vt)) - 1) + rec["Gsh"] * 1e-3 * v
           for v, _ in rec["iv"]]
    out["recombination"] = {"J01": _f(rec["J01"]), "J02": _f(rec["J02"]), "Gsh": _f(rec["Gsh"]), "mode": rec["mode"], "vt": vt,
                            "iv": [[float(v), float(j)] for v, j in rec["iv"]], "converged": bool(rec["converged"]),
                            "fit_j": fit, "fit_over_data": [f / j for f, (_, j) in zip(fit, rec["iv"])],
                            "fit3": {k: _f(x) for k, x in rec["fit3"].items()},
                            "fit": {"points": points, "v_from": v_from, "v_to": v_to}}
    out["timings"]["recombination"] = time.perf_counter() - t
    emit("step", name="Recombination macro", state="done", seconds=out["timings"]["recombination"])
    if j0_table_on(case):                                       # Gate G54: the engine's injection-dependent J0 for a picaflor case
        from picaflor_s.coupling import j0_table
        emit("step", name="J0 against voltage", state="running")
        t = time.perf_counter()
        jt = j0_table(dev, voltages=fit_voltages(points, v_from, v_to))
        out["j0_table"] = {"v": [float(x) for x in jt["v"]], "j_rec": [float(x) for x in jt["j_rec"]], "j0": [float(x) for x in jt["j0"]],
                           "j0_ref": float(jt["j0_ref"]), "vt": float(jt["vt"]), "rows": [[float(a), float(b)] for a, b in jt["rows"]]}
        out["timings"]["j0_table"] = time.perf_counter() - t
        emit("step", name="J0 against voltage", state="done", seconds=out["timings"]["j0_table"])
    if dev.diffusion_shape != "none":
        emit("step", name="Sheet resistance macro", state="running")
        t = time.perf_counter()
        try:
            rho = s.macro_sheet_rho()
            sign = -1.0 if s.surface_type == NTYPE else 1.0
            out["sheet_rho"] = {"value": _f(rho["sheet_rho"]), "pc3d_signed": _f(sign * rho["sheet_rho"]),
                                "converged": bool(rho["converged"])}
        except Exception as e:                                  # the macro refuses some layers (same type as the wafer)
            out["sheet_rho"] = {"value": None, "pc3d_signed": None, "converged": False, "note": f"{type(e).__name__}: {e}"}
        out["timings"]["sheet_rho"] = time.perf_counter() - t
        emit("step", name="Sheet resistance macro", state="done", seconds=out["timings"]["sheet_rho"])
    else:
        out["sheet_rho"] = {"value": None, "pc3d_signed": 0.0, "converged": True,
                            "note": "No diffused layer, so there is no sheet resistance (PC3D value 0)."}
    emit("step", name="Spectral macro", state="running")
    t = time.perf_counter()
    spec = s.macro_spectral()
    out["spectral"] = {"rows": [{k: _f(r.get(k)) for k in ("lam", "transmission", "reflected", "absorbed", "collected")}
                                for r in spec["rows"]], "converged": bool(spec["converged"])}
    out["timings"]["spectral"] = time.perf_counter() - t
    emit("step", name="Spectral macro", state="done", seconds=out["timings"]["spectral"])
    emit("step", name="Free carriers of the region", state="running")
    t = time.perf_counter()
    try:
        out["free_carriers"] = free_carriers_of(dev)
    except Exception as e:                                  # noqa: BLE001 - the three macros above are the result; this is an extra
        out["free_carriers"] = {"sheet": None, "profile": None, "converged": False, "note": f"{type(e).__name__}: {e}"}
    out["timings"]["free_carriers"] = time.perf_counter() - t
    emit("step", name="Free carriers of the region", state="done", seconds=out["timings"]["free_carriers"])
    out["not_converged"] = [name for name, ok in (("Recombination", out["recombination"]["converged"]),
                                                 ("Sheet Rho", out["sheet_rho"].get("converged", True) is not False or bool(out["sheet_rho"].get("note"))),
                                                 ("Spectral", out["spectral"]["converged"])) if not ok]
    out["numerics"] = {"resolution": dev.resolution, "convergence": dev.convergence, "max_iterations": dev.max_iterations}
    out["seconds"] = time.perf_counter() - t0
    return out

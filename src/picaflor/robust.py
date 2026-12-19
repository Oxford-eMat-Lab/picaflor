"""Failures of a solve that end with a sentence instead of a numerical error, and the register of the model's limitations.

All of these exceptions are subclasses of :class:`RuntimeError`, so code that catches ``RuntimeError`` keeps working. Each
message names what failed and what to change, and contains no module path or internal name.

- :class:`BulkDefectError`: a case with bulk defects for which no usable open-circuit voltage or dark curve was found;
- :class:`OpenCircuitError`: no open-circuit solve converged, from the usual start or from the restarts;
- :class:`QSSLifetimeError`: no steady state at one generation of a quasi-steady-state lifetime;
- :class:`EQEUnavailableError`: a quantum efficiency was asked for with optics that have no wavelength to scan.

:class:`ResolutionWarning`, :class:`StrongDefectWarning` and :class:`ModelRangeWarning` are warnings, not failures: the
depth step of the mesh is long against the diffusion length of a bulk lifetime table (:func:`resolution_note`), a point
or plane bulk defect is strong enough that dark solves next to it may keep an unconverged result
(:func:`strong_defect_note`), or a silicon model is used outside the temperature range of its source
(:func:`model_range_note`).

**Limitations.** The manual's Limits page numbers every known limitation of the model: L1, L2, … (:data:`LIMITS`). An
exception or warning that comes from one of them carries its number as the attribute ``limit`` and ends its message with
:func:`limit_reference`, for example "See limitation L9 on the Limits page of the picaflor manual." The entry is at the anchor
:func:`limit_anchor` of the page :data:`LIMITS_PAGE` (``limits.html#limit-l9``). A refusal of an invalid input is not a
limitation and has no number. :class:`picaflor.numerics.OuterNewtonWarning` carries the number of its cause.
"""
from __future__ import annotations

import math

#: The register of the manual's Limits page: identifier to title, in the order of the page. Identifiers never change and
#: are never reused; a limitation that is lifted keeps its entry there.
LIMITS = {
    "L1": "Crystalline silicon wafer cells near room temperature",
    "L2": "Quasi-neutral bulk",
    "L3": "Uniformly doped bulk",
    "L4": "Boltzmann statistics in the cell",
    "L5": "Uniform bulk recombination in steady state",
    "L6": "Lifetime table constant outside its rows",
    "L7": "Bulk defects lumped on the nodes",
    "L8": "Strong bulk defects",
    "L9": "Clip of Γ ≤ 0 next to strong bulk defects",
    "L10": "High injection against the doping",
    "L11": "Open-circuit solves without a usable state",
    "L12": "Quasi-steady-state points without a steady state",
    "L13": "Very short lifetime tables in quasi-steady-state and dark solves",
    "L14": "Long open-circuit solves of wafers without surface recombination",
    "L15": "Results on different platforms",
    "L16": "Surface recombination laws",
    "L17": "Contact laws at the contacts only",
    "L18": "One-dimensional open circuit behind a very high barrier",
    "L19": "Minority path of a Schottky contact on narrow contacts",
    "L20": "Lumped tunnel-layer stacks",
    "L21": "Resistive metal in the unit cell",
    "L22": "Surface layers without thickness",
    "L23": "Two-terminal tandem with a lumped top cell",
    "L24": "Rectangular unit cell with mirror symmetry",
    "L25": "Layouts of rectangles and circles",
    "L26": "Features narrower than the node spacing",
    "L27": "Ringing at sharp features",
    "L28": "Lifetime table short against the depth step",
    "L29": "Optics of thin sheets",
    "L30": "Parasitic absorption in the inputs",
    "L31": "Lambertian absorption formulas",
    "L32": "Luminescence by reciprocity",
    "L33": "PC3D's optical cut-off at 880 to 905 nm",
    "L34": "Loss analysis with the extensions",
    "L35": "Newton stage from a state far from the solution",
    "L36": "Clip of Γ ≤ 0 away from bulk defects",
    "L37": "Open circuit behind a strongly limiting contact",
    "L38": "Full-cell network",
    "L39": "Options the 2D edge cell refuses",
    "L40": "Options the 3D edge strip refuses",
    "L41": "Small rear points in the 3D edge strip",
    "L42": "Interpolation and mesh of the 3D edge table",
    "L43": "Mirror-reference error of the edge zone (withdrawn)",
    "L44": "Wall inputs",
    "L45": "Infinite edge at one mesh level",
    "L46": "One edge table for every side",
    "L47": "Split between the unit-cell table and the geometry",
    "L48": "Lattice resolution and one unit-cell table",
    "L49": "No cut object",
    "L50": "Feature losses as differences of runs",
    "L51": "Coverage of the full-cell checks",
    "L52": "Current loss analysis with the spectrum only",
    "L53": "Closure of the optical balance",
    "L54": "Lambertian reference on layout devices",
    "L55": "Temperature coefficients on layout devices",
    "L56": "Quantum efficiency needs a wavelength",
    "L57": "Accurate quantum efficiency and the front J01",
    "L58": "Series resistance up to the maximum-power current",
    "L59": "No HDF5 output and no probes",
    "L60": "Steady state and small-signal transients in 1D",
    "L61": "Non-positive hole lifetime",
    "L62": "Solves PC3D refuses",
    "L63": "Temperature ranges of the silicon models",
    "L64": "Fixed J0 tables with an intrinsic density that follows the temperature",
    "L65": "Rigid shift of the absorption edge",
    "L66": "Free-carrier cross-sections and their temperature law",
    "L67": "Surface regions of free-carrier absorption",
    "L68": "One excess density for the bulk's free-carrier absorption",
    "L69": "Free-carrier absorption in the spectrum table",
    "L70": "Mobility models against temperature",
    "L71": "Incomplete ionisation held at equilibrium",
    "L72": "Free-carrier absorption with a given generation profile",
    "L73": "Temperature options in the edge cells",
    "L74": "A full cell at another temperature",
    "L75": "Defect library",
    "L76": "Photon recycling",
    "L77": "Reverse bias with options that keep the old surface unknown",
    "L78": "No thermal generation below equilibrium with the newer bulk models",
    "L79": "No breakdown, tunnelling or avalanche",
    "L80": "Reverse bias outside the Newton stage of the Fourier solvers",
    "L81": "Incident power of a spectrum table",
    "L82": "Device files keep 60 rows of the spectrum table",
}

#: the page of the manual that holds the register (relative to the manual's root)
LIMITS_PAGE = "limits.html"


def limit_anchor(identifier):
    """The anchor of the register entry on :data:`LIMITS_PAGE`, e.g. ``"limit-l9"``. KeyError for an unknown identifier."""
    if identifier not in LIMITS:
        raise KeyError(f"no limitation {identifier!r} in the register")
    return "limit-" + identifier.lower()


def limit_reference(identifier):
    """The sentence that ends a message of a limitation: "See limitation L9 on the Limits page of the picaflor manual."
    KeyError for an unknown identifier."""
    limit_anchor(identifier)
    return f"See limitation {identifier} on the Limits page of the picaflor manual."


def with_reference(message, identifier):
    """``message`` ending with :func:`limit_reference` (added once; a message that ends with it already is unchanged)."""
    ref = limit_reference(identifier)
    message = str(message).rstrip()
    if message.endswith(ref):
        return message
    if message and not message.endswith((".", "!", "?")):
        message += "."
    return f"{message} {ref}" if message else ref


#: open-circuit voltages at or above this (V) are not those of a silicon cell: the open-circuit solve is not usable
V_LIMIT = 2.0


class SolveError(RuntimeError):
    """Base of the failures that end with a plain sentence. A subclass that comes from a limitation names it in
    ``limit`` (an identifier of :data:`LIMITS`), and its message ends with :func:`limit_reference`."""

    limit = None

    def __init__(self, message=""):
        super().__init__(with_reference(message, self.limit) if self.limit else message)


class OpenCircuitError(SolveError):
    """No open-circuit solve converged."""

    limit = "L11"

    def __init__(self, detail=""):
        super().__init__(
            "No solve at zero current converged" + (f" ({detail})" if detail else "") + ". The recombination is "
            "probably far smaller or larger than the starting estimate expects; check the lifetime table, the "
            "surface and contact recombination and the generation, or solve in contact mode.")


_KINDS = ("point", "line", "plane")
_UNITS = ("A", "A/cm", "A/cm²")


def defect_description(spec):
    """'line defect (saturation current 1e-08 A/cm)', joined with 'and' for several enabled defects."""
    parts = []
    for k in range(3):
        if spec.enabled[k]:
            parts.append(f"{_KINDS[k]} defect (saturation current {spec.io[k]:g} {_UNITS[k]})")
    return " and ".join(parts)


class BulkDefectError(SolveError):
    """A case with bulk defects whose solve gives no usable result."""

    limit = "L8"

    def __init__(self, spec, what):
        super().__init__(
            f"No usable {what} was found with the {defect_description(spec)}: a strong defect pins the carrier density "
            "where it sits and the solve does not converge. Use a smaller saturation current or switch the defect off.")
        self.spec = spec


class QSSLifetimeError(SolveError):
    """No steady state was found at one generation of a quasi-steady-state lifetime."""

    limit = "L12"

    def __init__(self, generation):
        super().__init__(
            f"No steady state was found at the generation {generation:.3g} cm\u207b\u00b3 s\u207b\u00b9: the solver did "
            "not converge from the usual start, from lower starts or from a ramp of the generation. Leave this generation "
            "out of the list, or check the recombination inputs of the case.")
        self.generation = generation


def usable_voc(v):
    """True if ``v`` can be the open-circuit voltage of a cell: finite and 0 < v < :data:`V_LIMIT`."""
    return v is not None and math.isfinite(v) and 0.0 < v < V_LIMIT


class EQEUnavailableError(RuntimeError):
    """A quantum efficiency was asked for with a generation that has no wavelength to scan."""

    limit = "L56"

    def __init__(self, message=""):
        super().__init__(with_reference(message, self.limit))


#: the sentences of :class:`EQEUnavailableError`, one per reason
EQE_TEXTZ_NOT_SPECTRAL = ("A quantum efficiency cannot be calculated with the Text-Z optics as they are set: the light is one depth "
                          "profile summed over the spectrum, so it cannot be scanned in wavelength. Switch the spectral option "
                          "of the Text-Z optics on.")
EQE_PROFILE = ("A quantum efficiency cannot be calculated with a generation profile: a generation profile has no wavelength, so no "
               "quantum efficiency can be defined for it. Remove the profile to use the optics of the device, or use Text-Z "
               "optics with the spectral option on.")
EQE_TEXTZ_REAR = ("A quantum efficiency with the Text-Z optics is defined for the front side only: Text-Z describes light "
                  "entering from the front, so set the illuminated side of the quantum efficiency to the front.")



#: saturation currents from which a point (A) or plane (A/cm²) bulk defect counts as strong (limitation L9), on the wafer of
#: :data:`STRONG_DEFECT_REFERENCE`; for another wafer they scale with its q·D·n0 of the minority carriers
STRONG_DEFECT_IO = {"point": 1e-11, "plane": 1e-10}
#: q·D·n0 (A/cm) of the minority carriers of the wafer on which :data:`STRONG_DEFECT_IO` was measured: p-type, doping
#: 1e16 cm⁻³, D = 28.74 cm²/s, n0 = n_i²/N = 7327 cm⁻³ (n_i = 8.56e9 cm⁻³), 180 µm thick
STRONG_DEFECT_REFERENCE = 1.6021773e-19 * 28.74351045567311 * 7327.36


class StrongDefectWarning(UserWarning):
    """A point or plane bulk defect is strong enough that dark solves next to it may keep an unconverged result."""

    limit = "L9"


def strong_defect_note(spec, q_d_n0):
    """The sentence of :class:`StrongDefectWarning`, or None. ``spec``: the :class:`picaflor.defects.DefectSpec` of the device;
    ``q_d_n0``: q·D·n0 of the wafer's minority carriers (A/cm). A point or plane defect is strong when its saturation
    current, scaled by :data:`STRONG_DEFECT_REFERENCE` / ``q_d_n0``, is at least its value in :data:`STRONG_DEFECT_IO` (to a
    relative 1e-9, so that the measured wafer at the value itself counts as strong whatever the rounding of n0)."""
    if spec is None or not q_d_n0 or q_d_n0 <= 0:
        return None
    strong = []
    for k, kind in ((0, "point"), (2, "plane")):
        if spec.enabled[k] and spec.io[k] * STRONG_DEFECT_REFERENCE / q_d_n0 >= STRONG_DEFECT_IO[kind] * (1 - 1e-9):
            strong.append(f"{kind} defect (saturation current {spec.io[k]:g} {_UNITS[k]})")
    if not strong:
        return None
    what = " and the ".join(strong)
    return with_reference(
        f"The {what} is strong against the bulk next to it: in dark solves at low forward bias the bulk Fourier series can "
        "give Γ ≤ 0 next to the defect, and such points may keep an unconverged result, each with its own warning. A weaker "
        "defect avoids this; light solves were not affected in the measured cases.", StrongDefectWarning.limit)


class ModelRangeWarning(UserWarning):
    """A silicon model is evaluated at a temperature outside the range its source states."""

    limit = "L63"


def model_range_note(what, model, t, rng):
    """The sentence of :class:`ModelRangeWarning`: ``what`` (the quantity), the option string ``model``, the temperature
    ``t`` (K) and the range ``rng`` = (low, high) in K of :data:`picaflor.tmodels.RANGES`."""
    return with_reference(f"The {what} model \"{model}\" is used at {t:.2f} K, outside the range {rng[0]:g} to {rng[1]:g} K "
                          "for which its source gives it; its value there is an extrapolation.", ModelRangeWarning.limit)


class ResolutionWarning(UserWarning):
    """The depth step of the mesh is longer than half the diffusion length of the bulk lifetime table."""

    limit = "L28"


def recommended_resolution(height, length):
    """The smallest resolution 20·2^k whose depth step ``height``/n is at most ``length``/2 (both in cm)."""
    n = 20
    while height / n > length / 2:
        n *= 2
    return n


def resolution_note(height, length, n_z, auto):
    """The sentence of :class:`ResolutionWarning`, or None when the depth step ``height``/``n_z`` is at most half the
    diffusion length ``length`` (cm) of the lifetime table. ``auto``: the resolution was chosen by "Auto"."""
    if length is None or height / n_z <= length / 2:
        return None
    n = recommended_resolution(height, length)
    how = "chosen by Auto, which goes no higher than 40" if auto else "as set"
    return (f"The bulk lifetime table gives a diffusion length of {length * 1e4:.3g} \u00b5m, but the depth step at "
            f"resolution {n_z} ({how}) is {height / n_z * 1e4:.3g} \u00b5m. With a depth step longer than half the "
            f"diffusion length the bulk recombination current comes out too large (about twice the true value at a step "
            f"of four diffusion lengths). Resolution {n} (depth step {height / n * 1e4:.3g} \u00b5m) is recommended; it "
            f"takes longer to solve. " + limit_reference(ResolutionWarning.limit))

"""The register of picaflor-s's limitations: the picaflor-s Limits page of the manual numbers them LS1, LS2, … (:data:`LIMITS`).

A warning that comes from one of them carries its number as the attribute ``limit`` and ends its message with
:func:`limit_reference`, for example "See limitation LS14 on the picaflor-s Limits page of the picaflor manual." The entry is at
the anchor :func:`limit_anchor` of the page :data:`LIMITS_PAGE` (``picaflor_s/limits.html#limit-ls14``). picaflor-s imports
nothing from picaflor; this module mirrors the register functions of ``picaflor.robust`` in form only.
"""
from __future__ import annotations

#: The register of the picaflor-s Limits page: identifier to title, in the order of the page. Identifiers never change and are
#: never reused; a limitation that is lifted keeps its entry there.
LIMITS = {
    "LS1": "Simple band-gap narrowing by default",
    "LS2": "Constant Auger coefficients",
    "LS3": "One SRH lifetime outside defects",
    "LS4": "Mid-gap surface recombination",
    "LS5": "No heterointerfaces, tunnelling or thermionic emission",
    "LS6": "No radiative recombination",
    "LS7": "Front optics with two facet bounces",
    "LS8": "Mobility without a field dependence",
    "LS9": "Fermi–Dirac statistics and incomplete ionisation",
    "LS10": "Schenk narrowing with Boltzmann statistics",
    "LS11": "Grid error",
    "LS12": "One period of an ideal texture",
    "LS13": "Convergence of PC3S's relaxation",
    "LS14": "Newton solve that falls back to the relaxation",
    "LS15": "Run time of fine 3D grids",
    "LS16": "One surface region at a time",
    "LS17": "Temperature dependence",
    "LS18": "Published fits of n_i pinned at 25 °C",
    "LS19": "Auger laws from the local densities",
    "LS20": "Dopant-band ionisation",
    "LS21": "Free-carrier absorption with the region's mean densities",
}

#: the page of the manual that holds the register (relative to the manual's root)
LIMITS_PAGE = "picaflor_s/limits.html"


def limit_anchor(identifier):
    """The anchor of the register entry on :data:`LIMITS_PAGE`, e.g. ``"limit-ls14"``. KeyError for an unknown
    identifier."""
    if identifier not in LIMITS:
        raise KeyError(f"no limitation {identifier!r} in the picaflor-s register")
    return "limit-" + identifier.lower()


def limit_reference(identifier):
    """The sentence that ends a message of a limitation: "See limitation LS14 on the picaflor-s Limits page of the picaflor
    manual." KeyError for an unknown identifier."""
    limit_anchor(identifier)
    return f"See limitation {identifier} on the picaflor-s Limits page of the picaflor manual."


def with_reference(message, identifier):
    """``message`` ending with :func:`limit_reference` (added once)."""
    ref = limit_reference(identifier)
    message = str(message).rstrip()
    if message.endswith(ref):
        return message
    if message and not message.endswith((".", "!", "?")):
        message += "."
    return f"{message} {ref}" if message else ref

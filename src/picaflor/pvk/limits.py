"""The register of the perovskite module's limitations: the Limits page of the perovskite part of the manual numbers them
LP1, LP2, … (:data:`LIMITS`).

A warning or an exception of :mod:`picaflor.pvk` that comes from one of them ends its message with :func:`limit_reference`,
for example "See limitation LP9 on the Limits page of the perovskite part of the picaflor manual.", and carries the
identifier as its attribute ``limit`` (``getattr(w, "limit", None)``; None for a message that names no limitation). The
entry is at the anchor :func:`limit_anchor` of the page :data:`LIMITS_PAGE` (``perovskite/limits.html#limit-lp9``).
"""
from __future__ import annotations

import re

__all__ = ["LIMITS", "LIMITS_PAGE", "limit_anchor", "limit_reference", "with_reference", "limit_of"]

#: The register of the perovskite Limits page: identifier to title, in the order of the page. Identifiers never change
#: and are never reused; a limitation that is lifted keeps its entry there.
LIMITS = {
    "LP1": "One dimension",
    "LP2": "Two mobile ionic species at most",
    "LP3": "Vacancy statistics",
    "LP4": "Boltzmann statistics for electrons and holes by default",
    "LP5": "One temperature",
    "LP6": "Bulk recombination",
    "LP7": "Heterointerfaces without transport barriers",
    "LP8": "Minority carriers of the transport layers as skins",
    "LP9": "Transport layers at their contacts' quasi-Fermi levels",
    "LP10": "Resistance of the transport layers to first order",
    "LP11": "External circuit: a series resistance or a load function",
    "LP12": "Generation in the perovskite only",
    "LP13": "Normal incidence and coherent layers",
    "LP14": "Optical constants of a few materials",
    "LP15": "Carriers without storage in fast transients",
    "LP16": "Small-signal impedance about a state at rest",
    "LP17": "Time-step and grid error",
    "LP18": "Open-circuit voltage of a sampled curve",
    "LP19": "Solves of the stack that do not converge",
    "LP20": "Vacancy energy and comparisons with other codes",
    "LP21": "Quantities the module does not compute",
    "LP22": "Reduced model: thin boundary layers",
    "LP23": "Reduced model: carriers far below the vacancy density",
    "LP24": "Reduced model: carriers supplied by the transport layers",
    "LP25": "Reduced model: ions that lag the voltage",
    "LP26": "Reduced model: flat bands, undoped transport layers and barriers",
    "LP27": "Reduced model: no recombination in the transport layers",
    "LP28": "Tandem: one current density through both cells",
    "LP29": "Tandem: the silicon cell as its steady curve",
    "LP30": "Tandem: optics of the top cell on silicon",
    "LP31": "Tandem: the computed luminescent coupling",
    "LP32": "Optical tables are taken as given: absorption below the gap",
    "LP33": "The second ionic species: what does not take it",
    "LP34": "Interface velocities set by the ions: what does not take them",
}

#: the page of the manual that holds the register (relative to the manual's root)
LIMITS_PAGE = "perovskite/limits.html"

_SENTENCE = re.compile(r"See limitation (LP\d+) on the Limits page of the perovskite part of the picaflor manual\.$")


def limit_anchor(identifier):
    """The anchor of the register entry on :data:`LIMITS_PAGE`, e.g. ``"limit-lp9"``. KeyError for an unknown
    identifier."""
    if identifier not in LIMITS:
        raise KeyError(f"no limitation {identifier!r} in the register of the perovskite module")
    return "limit-" + identifier.lower()


def limit_reference(identifier):
    """The sentence that ends a message of a limitation: "See limitation LP9 on the Limits page of the perovskite part
    of the picaflor manual." KeyError for an unknown identifier."""
    limit_anchor(identifier)
    return f"See limitation {identifier} on the Limits page of the perovskite part of the picaflor manual."


def with_reference(message, identifier):
    """``message`` ending with :func:`limit_reference` (added once)."""
    ref = limit_reference(identifier)
    message = str(message).rstrip()
    if message.endswith(ref):
        return message
    if message and not message.endswith((".", "!", "?")):
        message += "."
    return f"{message} {ref}" if message else ref


def limit_of(message):
    """The identifier named by the closing sentence of a message (a string, a warning or an exception), or None when
    the message names no limitation of the register."""
    m = _SENTENCE.search(str(message).rstrip())
    return m.group(1) if m and m.group(1) in LIMITS else None

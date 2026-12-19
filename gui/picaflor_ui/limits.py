"""The numbered limitations of the engine's manual (the Limits page), as the interface links to them.

The engine gives a warning or an exception the attribute ``limit`` (for example ``"L12"``) when it belongs to a numbered
limitation of the manual, and a table ``picaflor.robust.LIMITS`` of identifier to title. This module only reads them: it makes
up no number. Where an object has no ``limit``, nothing is shown.

The link is the page the interface serves under ``/manual/engine/``: ``limits.html#limit-l12`` for L12 and
``picaflor_s/limits.html#limit-ls3`` for LS3 (the anchor rule of the engine's manual: ``limit-`` and the identifier in lower case).
"""
from __future__ import annotations

import re

_ID = re.compile(r"^L(S|P)?([1-9][0-9]*)$")          # L: picaflor, LS: picaflor-s, LP: the perovskite module (Gate G48)


def limit_of(obj):
    """The limitation identifier of a warning, an exception or a warning record, or None."""
    for o in (obj, getattr(obj, "message", None)):          # a warnings.WarningMessage carries the warning as ``message``
        v = getattr(o, "limit", None) if o is not None else None
        if isinstance(v, str) and _ID.match(v.strip()):
            return v.strip()
    return None


def limit_url(ident: str) -> str:
    """The address of the entry of a limitation in the manual the interface serves."""
    m = _ID.match(ident)
    if not m:
        raise ValueError("not a limitation identifier: %r" % (ident,))
    page = {"S": "picaflor_s/limits.html", "P": "perovskite/limits.html"}.get(m.group(1), "limits.html")
    return "/manual/engine/%s#limit-%s" % (page, ident.lower())


def limit_title(ident: str):
    """The title of a limitation from the engine's table ``picaflor.robust.LIMITS``, or None when the table or the entry is
    not there."""
    try:
        if ident.startswith("LP"):
            from picaflor.pvk import limits as robust
        else:
            from picaflor import robust
    except ImportError:                     # noqa: the interface runs only with the engine; kept for safety
        return None
    table = getattr(robust, "LIMITS", None)
    if isinstance(table, dict):
        t = table.get(ident)
        return str(t) if t is not None else None
    return None


def describe(ident):
    """``{"id", "url", "title"}`` for the page, or None for no identifier."""
    if not ident:
        return None
    return {"id": ident, "url": limit_url(ident), "title": limit_title(ident)}

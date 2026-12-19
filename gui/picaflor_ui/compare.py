"""Two stored runs side by side (Gate G40): the inputs that differ, the tiles and their differences, and the curves to overlay.

Inputs are compared as the run saw them (``cases.run_part``: without the settings of the other tabs), flattened to paths such as
``front.columns.2.jo1``; a list of numbers counts as one value. Nothing is solved here."""
from __future__ import annotations

from . import cases

TILES = (("efficiency", "Efficiency (%)"), ("voc", "Open-circuit voltage (V)"), ("isc", "Short-circuit current (A/cm²)"),
         ("ff", "Fill factor"), ("pmax", "Maximum power (W/cm²)"))
CURVES = ("light_iv", "dark_iv", "pseudo_iv", "suns_voc")


def flatten(obj, prefix=""):
    """Path -> value of a JSON object; a list of scalars is one value, a list of objects is indexed."""
    out = {}
    if isinstance(obj, dict):
        for k in sorted(obj):
            out.update(flatten(obj[k], f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list) and any(isinstance(v, (dict, list)) for v in obj) and not all(isinstance(v, list) and all(not isinstance(x, (dict, list)) for x in v) for v in obj):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}.{i}"))
    else:
        out[prefix] = obj
    return out


def input_differences(case_a, case_b):
    """The paths whose values differ between the two cases as runs see them, with both values (None where one has no such input)."""
    fa, fb = flatten(cases.run_part(case_a)), flatten(cases.run_part(case_b))
    diff = []
    for p in sorted(set(fa) | set(fb)):
        if p in ("name", "description"):
            continue
        a, b = fa.get(p), fb.get(p)
        if a != b:
            diff.append({"path": p, "a": a, "b": b})
    return diff, len(set(fa) | set(fb))


def compare(manager, key_a, key_b):
    """The comparison of two stored runs of the Run tab."""
    if key_a == key_b:
        raise cases.CaseError("Choose two different runs.")
    ca, ra = manager.stored(key_a)
    cb, rb = manager.stored(key_b)
    if "-" in key_a or "-" in key_b:
        raise cases.CaseError("Only runs of the Run tab can be compared.")
    diff, n = input_differences(ca, cb)
    tiles = []
    la, lb = ra.get("light_iv") or {}, rb.get("light_iv") or {}
    for k, label in TILES:
        a, b = la.get(k), lb.get(k)
        tiles.append({"key": k, "label": label, "a": a, "b": b, "difference": None if a is None or b is None else b - a})
    curves = {k: {"a": (ra.get(k) or {}).get("points"), "b": (rb.get(k) or {}).get("points")} for k in CURVES
              if (ra.get(k) or {}).get("points") or (rb.get(k) or {}).get("points")}
    return {"a": {"key": key_a, "name": ca.get("name", ""), "time": manager.meta(key_a).get("time")}, "b": {"key": key_b, "name": cb.get("name", ""), "time": manager.meta(key_b).get("time")},
            "inputs": diff, "inputs_compared": n, "tiles": tiles, "curves": curves}

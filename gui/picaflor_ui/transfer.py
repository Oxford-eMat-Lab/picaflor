"""picaflor-s results into the picaflor case (Gate G40): J01, J02, Gsh and the sheet resistance of one surface region, and the spectral
transmission of one face. The interface imports both packages; neither package imports the other. The numbers pass through
``picaflor.coupling.SurfaceParameters``, the form picaflor's ``apply_surface`` and ``apply_spectral`` take, built from the result of the
picaflor-s tab (the fields of ``picaflor_s.coupling.surface_parameters``). A coating, the user's own n,k included, reaches a picaflor case only
through this transmission: picaflor has no coating model of its own."""
from __future__ import annotations

import copy

from .cases import CaseError


def coating_text(pcase: dict) -> str:
    """The coating of a picaflor-s case in words, with the user's own materials named and their parameters."""
    layers = [l for l in (pcase or {}).get("coating") or [] if l.get("material") not in (None, "", "(none)") and float(l.get("nm") or 0) > 0]
    own = (pcase or {}).get("custom_materials") or {}
    own = own if isinstance(own, dict) else {}
    parts = []
    for l in layers:
        t = "%s %g nm" % (l["material"], float(l["nm"]))
        if l["material"] in own:
            p = own[l["material"]]
            p = p.get("params", p) if isinstance(p, dict) else p
            t += " (own material, n,k parameters %s)" % (", ".join("%g" % float(x) for x in p) if isinstance(p, (list, tuple)) else p)
        parts.append(t)
    return "coating " + (", ".join(parts) if parts else "none")


def parameters(result: dict, label: str = ""):
    """``picaflor.coupling.SurfaceParameters`` of a picaflor-s tab result (J01 fA/cm², J02 nA/cm², Gsh mS/cm², sheet Ω/sq signed for
    PC3D, transmission % at the spectral-table wavelengths). A sheet resistance the picaflor-s tab could not compute is None."""
    from picaflor.coupling import SurfaceParameters
    try:
        rec, rows = result["recombination"], result["spectral"]["rows"]
        sheet = result["sheet_rho"].get("pc3d_signed")
        return SurfaceParameters(jo1=float(rec["J01"]), jo2=float(rec["J02"]), gsh=float(rec["Gsh"]),
                                 sheet_rho=None if sheet is None else float(sheet),
                                 lambdas=tuple(float(r["lam"]) for r in rows), transmission=tuple(float(r["transmission"]) for r in rows),
                                 label=label)
    except (KeyError, TypeError, ValueError) as e:
        raise CaseError("The picaflor-s result is not complete; run the picaflor-s tab again.") from e


def use(case: dict, result: dict, pcase: dict, target: dict, spectral: bool = False, values: bool = True, fca: bool = False,
        j0: bool = False) -> dict:
    """The picaflor case with the picaflor-s numbers written into ``target``: ``{"side", "column"}`` (0-based) for a case of columns,
    ``{"side", "feature"}`` (an index, or "background") for a free layout, ``{"param"}`` for an example layout (J01 only); and,
    with ``spectral``, the transmission of ``target["side"]`` (the face of the region). Returns ``{"case", "text"}``."""
    c = copy.deepcopy(case)
    src = ("picaflor-s run: " + coating_text(pcase) + "; " + ((result.get("physics") or {}).get("line") or "physics not recorded").replace("Physics: ", "").rstrip(".")
           + "; J01 %.3f fA/cm²." % float((result.get("recombination") or {}).get("J01") or 0.0))
    sp = parameters(result, src)
    side = target.get("side")
    lay = c.get("layout")
    said = []
    if values:
        if lay and lay.get("kind") == "free":
            if side not in ("front", "rear"):
                raise CaseError("Choose the face of the layout.")
            face = lay["free"][side]
            f = target.get("feature")
            if f == "background":
                pr, where = face["background"], f"the {side} background"
            else:
                try:
                    pr, where = face["features"][int(f)]["props"], f"{side} feature {int(f) + 1}"
                except (ValueError, TypeError, IndexError) as e:
                    raise CaseError("That feature of the layout does not exist.") from e
            pr.update(jo1=sp.jo1, jo2=sp.jo2, gsh=sp.gsh)
            if sp.sheet_rho is not None:
                pr["sheet_rho"] = sp.sheet_rho
            said.append(f"J01, J02, Gsh{'' if sp.sheet_rho is None else ' and the sheet resistance'} set in {where}")
        elif lay:
            k = target.get("param")
            if k not in (lay.get("params") or {}) or not str(k).startswith("jo1_"):
                raise CaseError("Choose a J01 of the example layout.")
            lay["params"][k] = sp.jo1
            said.append(f"{k} set to {sp.jo1:.4g} fA/cm² in the layout")
        else:
            if side not in ("front", "rear"):
                raise CaseError("Choose the front or the rear surface.")
            try:
                cl = c[side]["columns"][int(target.get("column"))]
            except (KeyError, ValueError, TypeError, IndexError) as e:
                raise CaseError("That column does not exist.") from e
            cl.update(jo1=sp.jo1, jo2=sp.jo2, gsh=sp.gsh, picaflor_s_source=src)
            if sp.sheet_rho is not None:
                cl["sheet_rho"] = sp.sheet_rho
            said.append(f"{side} column {int(target['column']) + 1}: J01 {sp.jo1:.4g}, J02 {sp.jo2:.4g}, Gsh {sp.gsh:.4g}"
                        + ("" if sp.sheet_rho is not None else "; the sheet resistance was not changed (not available)"))
    if j0:                                                  # Gate G54: J0 against voltage (picaflor_s.coupling.j0_table)
        jt = result.get("j0_table")
        if not jt or not jt.get("rows"):
            raise CaseError("This picaflor-s result has no J0 against voltage: tick it under the fit of the picaflor-s tab and run again.")
        if side not in ("front", "rear") or (lay and lay.get("kind") != "free"):
            raise CaseError("The J0 against voltage goes to the front or the rear face of a case of columns or of a free layout.")
        ph = c.setdefault("physics", {})
        other = "rear" if side == "front" else "front"
        if ph.get("skin_j0_x", "dn") == "dn" and ph.get(f"skin_j0_{other}"):
            raise CaseError(f"The {other} face has a J01 table against the excess density; both faces' tables follow one quantity, so "
                            "clear that table (Surfaces tab) before a table against voltage is used here.")
        ph[f"skin_j0_{side}"] = [list(r) for r in jt["rows"]]
        ph["skin_j0_x"] = "v"
        j0ref = 1e15 * float(jt["j0_ref"])
        if not (lay and lay.get("kind") == "free"):
            c[side]["columns"][int(target.get("column"))]["jo1"] = j0ref
            where = f"{side} column {int(target['column']) + 1}"
        else:
            f = target.get("feature")
            (c["layout"]["free"][side]["background"] if f == "background" else c["layout"]["free"][side]["features"][int(f)]["props"])["jo1"] = j0ref
            where = f"the {side} " + ("background" if f == "background" else f"feature {int(f) + 1}")
        said.append(f"J01 of {where} set to J0 at the highest voltage ({j0ref:.4g} fA/cm²) with its factor against the local voltage on "
                    f"the {side} face ({len(jt['rows'])} points); the factor acts on every passivated node of that face")
    if spectral:
        if side not in ("front", "rear"):
            raise CaseError("Choose the face whose spectral transmission is replaced.")
        st = c.setdefault("spectral_transmission", {})
        st[side] = {"lambdas": list(sp.lambdas), "transmission": list(sp.transmission), "source": src}
        said.append(f"the {side} spectral transmission replaced ({len(sp.lambdas)} wavelengths)")
    if fca:                                                 # the region's free carriers, for the free-carrier absorption (Gate G45)
        if side not in ("front", "rear"):
            raise CaseError("Choose the face whose heavily doped region this is.")
        fc = result.get("free_carriers") or {}
        if not fc.get("sheet"):
            raise CaseError("This picaflor-s result has no free carriers of the region (it was made by an earlier version, or the dark "
                            "solve did not end): run the picaflor-s tab again.")
        from .cases import default_fca
        f = c.get("fca") if isinstance(c.get("fca"), dict) else default_fca()
        f = dict(default_fca(), **f)
        if fc.get("profile"):
            reg = {"mode": "profile", "ne": float(fc["sheet"][0]), "nh": float(fc["sheet"][1]), "profile": [list(r) for r in fc["profile"]], "source": src}
            said.append(f"the {side} region of the free-carrier absorption set to the depth profile of the picaflor-s region ({len(fc['profile'])} depths)")
        else:
            reg = {"mode": "sheet", "ne": float(fc["sheet"][0]), "nh": float(fc["sheet"][1]), "profile": [], "source": src}
            said.append(f"the {side} region of the free-carrier absorption set to the sheet densities of the picaflor-s region "
                        f"({fc['sheet'][0]:.3g} electrons and {fc['sheet'][1]:.3g} holes per cm²)")
        f[side] = reg
        c["fca"] = f
        if f.get("model", "none") == "none":
            said.append("free-carrier absorption is still off: choose its model in the Optics tab")
    from .cases import build_device
    build_device(c)                                         # the engine refuses what does not fit, with its sentence
    text = "; ".join(said)
    return {"case": c, "text": text[:1].upper() + text[1:] + "."}

"""A static HTML report of one stored run (Gate G40): one self-contained file with the inputs, the results, figures drawn as
inline SVG and the warnings with their limitation numbers. No script and nothing fetched: it opens with no network. The engine
and interface versions are in a ``<meta>`` element and a comment, not in the visible text."""
from __future__ import annotations

import html
import math

from . import cases, limits
from .compare import flatten

INK = "#222"
COLOURS = ("#1f77b4", "#ff7f0e", "#2ca02c", "#d62728")
CURVE_TITLES = {"light_iv": "Light I–V", "dark_iv": "Dark I–V", "pseudo_iv": "Pseudo I–V", "suns_voc": "Suns-Voc"}
FIGURES = (("voc", "Open-circuit voltage (V)"), ("isc", "Short-circuit current (A/cm²)"), ("ff", "Fill factor"),
           ("efficiency", "Efficiency (%)"), ("pmax", "Maximum power (W/cm²)"))


def _e(x):
    return html.escape(str(x), quote=True)


def _num(v):
    """A number written so that it reads back exactly (``repr``), or a dash."""
    if v is None:
        return "–"
    if isinstance(v, float):
        return repr(v) if math.isfinite(v) else "–"
    return _e(v)


def _ticks(lo, hi, n=5):
    if hi <= lo:
        hi = lo + 1.0
    step = 10 ** math.floor(math.log10((hi - lo) / n))
    for m in (1, 2, 5, 10):
        if (hi - lo) / (step * m) <= n:
            step *= m
            break
    t0 = math.ceil(lo / step) * step
    out, t = [], t0
    while t <= hi + 1e-12 * abs(hi):
        out.append(t)
        t += step
    return out


def svg_line(series, xlabel, ylabel, ylog=False, width=560, height=300):
    """An inline SVG chart of ``series`` = [(name, xs, ys)], black frame with inward ticks, Arial."""
    pts = [(x, y) for _, xs, ys in series for x, y in zip(xs, ys) if x is not None and y is not None and math.isfinite(x) and math.isfinite(y) and (not ylog or y > 0)]
    if not pts:
        return ""
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    tf = (lambda y: math.log10(y)) if ylog else (lambda y: y)
    y0, y1 = min(tf(p[1]) for p in pts), max(tf(p[1]) for p in pts)
    if ylog:
        y0, y1 = math.floor(y0), math.ceil(y1)
    else:
        pad = 0.05 * (y1 - y0 or 1.0)
        y0, y1 = (min(y0, 0.0) if y0 >= 0 else y0 - pad), y1 + pad
    if x1 == x0:
        x1 = x0 + 1.0
    if y1 == y0:
        y1 = y0 + 1.0
    ml, mr, mt, mb = 76, 16, 14, 48
    iw, ih = width - ml - mr, height - mt - mb
    fx = lambda x: ml + (x - x0) / (x1 - x0) * iw
    fy = lambda y: mt + ih - (tf(y) - y0) / (y1 - y0) * ih
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="Arial, sans-serif" font-size="12">',
         f'<rect x="{ml}" y="{mt}" width="{iw}" height="{ih}" fill="none" stroke="{INK}"/>']
    for t in _ticks(x0, x1):
        X = fx(t)
        o.append(f'<line x1="{X:.1f}" y1="{mt + ih}" x2="{X:.1f}" y2="{mt + ih - 5}" stroke="{INK}"/><line x1="{X:.1f}" y1="{mt}" x2="{X:.1f}" y2="{mt + 5}" stroke="{INK}"/>'
                 f'<text x="{X:.1f}" y="{mt + ih + 16}" text-anchor="middle">{t:g}</text>')
    yt = [10 ** k for k in range(int(y0), int(y1) + 1)] if ylog else _ticks(y0, y1)
    for t in yt:
        Y = fy(t)
        o.append(f'<line x1="{ml}" y1="{Y:.1f}" x2="{ml + 5}" y2="{Y:.1f}" stroke="{INK}"/><line x1="{ml + iw}" y1="{Y:.1f}" x2="{ml + iw - 5}" y2="{Y:.1f}" stroke="{INK}"/>'
                 f'<text x="{ml - 6}" y="{Y + 4:.1f}" text-anchor="end">{t:g}</text>')
    for i, (name, xs, ys) in enumerate(series):
        d = " ".join(f"{fx(x):.2f},{fy(y):.2f}" for x, y in zip(xs, ys)
                     if x is not None and y is not None and math.isfinite(x) and math.isfinite(y) and (not ylog or y > 0))
        o.append(f'<polyline fill="none" stroke="{COLOURS[i % 4]}" stroke-width="1.6" points="{d}"/>')
        o.append(f'<text x="{ml + 10}" y="{mt + 16 + 15 * i}" fill="{COLOURS[i % 4]}">{_e(name)}</text>')
    o.append(f'<text x="{ml + iw / 2}" y="{height - 10}" text-anchor="middle">{_e(xlabel)}</text>')
    o.append(f'<text transform="translate(16,{mt + ih / 2}) rotate(-90)" text-anchor="middle">{_e(ylabel)}</text></svg>')
    return "".join(o)


def report_html(case: dict, result: dict, key: str = "", when: str = "") -> str:
    import picaflor
    from . import __version__ as gui_version
    name = case.get("name") or "case"
    out = ["<!DOCTYPE html>", '<html lang="en"><head><meta charset="utf-8">', f"<title>{_e(name)}: picaflor report</title>",
           f'<meta name="generator" content="picaflor interface {_e(gui_version)}; picaflor {_e(result.get("picaflor_version") or picaflor.__version__)}">',
           f"<!-- picaflor interface {_e(gui_version)}; picaflor {_e(result.get('picaflor_version') or picaflor.__version__)}; run {_e(key)} -->",
           "<style>body{font-family:Arial,sans-serif;margin:24px;color:#222;max-width:1100px}table{border-collapse:collapse;margin:8px 0 16px}"
           "td,th{border:1px solid #bbb;padding:3px 7px;font-size:13px;text-align:left}td.n{text-align:right;font-variant-numeric:tabular-nums}"
           "h2{margin-top:28px;border-bottom:1px solid #ccc}.warn{background:#fff4e5;border-left:4px solid #ff7f0e;padding:6px 10px;margin:6px 0}"
           ".tiles{display:flex;flex-wrap:wrap;gap:10px}.tile{border:1px solid #ccc;padding:8px 12px;min-width:150px}.tile .v{font-size:20px}</style></head><body>",
           f"<h1>{_e(name)}</h1>"]
    if case.get("description"):
        out.append(f"<p>{_e(case['description'])}</p>")
    out.append(f"<p>Stored run made on {_e(when)}; solve time {_num(result.get('seconds'))} s.</p>")
    li = result.get("light_iv")
    if li:
        out.append('<h2 id="results">Results</h2><div class="tiles">')
        for k, label in FIGURES:
            out.append(f'<div class="tile"><div>{_e(label)}</div><div class="v" data-key="light_iv.{k}">{_num(li.get(k))}</div></div>')
        out.append("</div>")
    for k, title in CURVE_TITLES.items():
        r = result.get(k)
        if not r:
            continue
        out.append(f'<h2 id="{k}">{_e(title)}</h2><table><tr>' + "".join(f"<th>{_e(lab)}</th>" for _, lab in FIGURES) + "</tr><tr>"
                   + "".join(f'<td class="n" data-key="{k}.{f}">{_num(r.get(f))}</td>' for f, _ in FIGURES) + "</tr></table>")
        pts = r.get("points") or []
        dark = k == "dark_iv"
        ys = [abs(p[1]) * 1000 if dark else p[1] * 1000 for p in pts]
        out.append(svg_line([(title, [p[0] for p in pts], ys)], "Voltage (V)", "Current density (mA/cm²)" if not dark else "|Current density| (mA/cm²)", ylog=dark))
        out.append("<details><summary>Points</summary><table><tr><th>Voltage (V)</th><th>Current density (A/cm²)</th><th>Power (W/cm²)</th></tr>"
                   + "".join(f'<tr><td class="n">{_num(p[0])}</td><td class="n">{_num(p[1])}</td><td class="n">{_num(p[2])}</td></tr>' for p in pts)
                   + "</table></details>")
    q = result.get("eqe")
    if q:
        out.append('<h2 id="eqe">Quantum efficiency</h2>')
        out.append(svg_line([("EQE", q["lam"], q["eqe"]), ("IQE", q["lam"], q.get("iqe") or [])], "Wavelength (nm)", "Quantum efficiency"))
        out.append("<table><tr><th>Wavelength (nm)</th><th>EQE</th><th>IQE</th></tr>" + "".join(
            f'<tr><td class="n">{_num(l)}</td><td class="n" data-key="eqe.eqe.{i}">{_num(e)}</td><td class="n">{_num((q.get("iqe") or [None] * len(q["lam"]))[i])}</td></tr>'
            for i, (l, e) in enumerate(zip(q["lam"], q["eqe"]))) + "</table>")
    qs = result.get("qss")
    if qs and qs.get("points"):
        out.append('<h2 id="qss">Lifetime from steady-state illumination</h2><table><tr><th>Generation (cm⁻³ s⁻¹)</th><th>Average excess density (cm⁻³)</th>'
                   "<th>Effective lifetime (s)</th><th>Open-circuit voltage (V)</th></tr>" + "".join(
                       f'<tr><td class="n">{_num(p["g"])}</td><td class="n">{_num(p["dn_av"])}</td><td class="n" data-key="qss.tau_eff.{i}">{_num(p["tau_eff"])}</td><td class="n">{_num(p["voc"])}</td></tr>'
                       for i, p in enumerate(qs["points"])) + "</table>")
    tc = result.get("tempco")
    if tc:
        out.append('<h2 id="tempco">Temperature coefficients</h2><table><tr><th>Quantity</th><th>Per K</th><th>Relative (%/K)</th></tr>' + "".join(
            f'<tr><td>{_e(k)}</td><td class="n" data-key="tempco.absolute.{k}">{_num(tc["absolute"].get(k))}</td><td class="n">{_num(tc["relative"].get(k))}</td></tr>'
            for k in ("voc", "isc", "ff", "efficiency")) + "</table>")
    rs = result.get("rs_mpp")
    if rs:
        out.append(f'<h2 id="rs">Series resistance</h2><p>At the maximum power point: <span data-key="rs_mpp.rs_mpp">{_num(rs.get("rs_mpp"))}</span> Ω·cm².</p>')
    w = result.get("warnings") or []
    if w:
        lim = result.get("warning_limits") or {}
        out.append('<h2 id="warnings">Warnings</h2>')
        for x in w:
            ident = lim.get(x)
            extra = ""
            if ident:
                t = limits.limit_title(ident)
                extra = f" <b>Limitation {_e(ident)}</b>" + (f": {_e(t)}" if t else "") + " (Limits page of the manual)."
            out.append(f'<div class="warn">{_e(x)}{extra}</div>')
    out.append('<h2 id="inputs">Inputs</h2><p>Every input of the case as the run used it (the settings of the Edge, Full cell, Tandem and measurement tabs are not part of a run).</p><table><tr><th>Input</th><th>Value</th></tr>')
    for p, v in flatten(cases.run_part(case)).items():
        out.append(f"<tr><td>{_e(p)}</td><td>{_e(v)}</td></tr>")
    out.append("</table></body></html>")
    return "\n".join(out) + "\n"


def report(manager, key):
    case, result = manager.stored(key)
    if "-" in key:
        raise cases.CaseError("A report is made for a run of the Run tab.")
    return report_html(case, result, key, manager.meta(key).get("time", ""))

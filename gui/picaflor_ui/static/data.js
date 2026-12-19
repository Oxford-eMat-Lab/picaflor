/* Measured data for the results (Gate G14): reading a table, converting its units, drawing it into a plot of the results and
   the residuals of the simulation against it. Everything is in the page; nothing is sent to the server. */
(function () {
  "use strict";
  const A = window.App;
  const $ = id => document.getElementById(id);
  const MARK = "#e377c2";                     // the imported markers (Tableau pink)
  const FLOOR = 0.05;                         // floor of the relative residual: 5 % of the largest |value|, the rule of the fit table

  // plots that can take data: key, label, unit of x, unit of y, kind (lin: relative residual with a floor; log: ratio; pct: percentage points)
  const TARGETS = {
    light_iv: { label: "Light I–V", xu: "V", yu: "mA/cm²", kind: "lin" },
    dark_iv: { label: "Dark I–V", xu: "V", yu: "mA/cm²", kind: "log" },
    pseudo_iv: { label: "Pseudo I–V", xu: "V", yu: "mA/cm²", kind: "lin" },
    suns_voc: { label: "Suns-Voc", xu: "V", yu: "mA/cm²", kind: "log" },
    eqe: { label: "EQE", xu: "nm", yu: "%", kind: "pct" },
    iqe: { label: "IQE", xu: "nm", yu: "%", kind: "pct" },
  };
  const ORDER = ["light_iv", "dark_iv", "pseudo_iv", "suns_voc", "eqe", "iqe"];
  const present = (res, key) => !!res && (key === "eqe" || key === "iqe" ? !!res.eqe : !!res[key]);
  const imports = A.imports = A.imports || {};

  // ------------------------------------------------------------------ reading a table
  const NUM = /^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/;
  const DECCOMMA = /^[-+]?\d+,\d+(?:[eE][-+]?\d+)?$/;
  function toNum(c, decComma) {
    if (c == null) return NaN;
    let s = String(c).trim();
    if (decComma && DECCOMMA.test(s)) s = s.replace(",", ".");
    return NUM.test(s) ? Number(s) : NaN;
  }
  function splitQuoted(line, sep) {
    const out = []; let cur = "", q = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') { q = !q; continue; }
      if (ch === sep && !q) { out.push(cur); cur = ""; continue; }
      cur += ch;
    }
    out.push(cur); return out;
  }
  function splitLine(line, sep) {
    const cells = sep === "ws" ? line.trim().replace(/"/g, "").split(/\s+/) : splitQuoted(line, sep);
    return cells.map(c => c.trim());
  }
  /* The body of a text table: {sep, header: [cells]|null, rows: [{line, cells}], ncols}. '#' lines and blank lines are ignored, a byte-order mark
     too; the first line with two numbers starts the body; the line before it, if any, is the header. */
  function parseTable(text) {
    text = String(text).replace(/^﻿/, "");
    const raw = text.split(/\r\n|\n|\r/).map((t, i) => ({ line: i + 1, t })).filter(o => o.t.trim() !== "" && !/^\s*#/.test(o.t));
    if (!raw.length) throw new Error("The file is empty.");
    const any = ch => raw.some(o => o.t.indexOf(ch) >= 0);
    const sep = any("\t") ? "\t" : any(";") ? ";" : any(",") ? "," : "ws";
    const dec = sep === "\t" || sep === ";";
    const cells = raw.map(o => ({ line: o.line, cells: splitLine(o.t, sep) }));
    const first = cells.findIndex(o => o.cells.length >= 2 && !isNaN(toNum(o.cells[0], dec)) && !isNaN(toNum(o.cells[1], dec)));
    if (first < 0) {
      if (cells.some(o => o.cells.some(c => !isNaN(toNum(c, dec))))) throw new Error("The file needs two numeric columns (x and y); only one was found.");
      throw new Error("No line with two numbers was found.");
    }
    const rows = cells.slice(first);
    if (rows.length < 3) throw new Error("Only " + rows.length + " numeric row" + (rows.length === 1 ? "" : "s") + " found; at least 3 are needed.");
    const header = first > 0 ? cells[first - 1].cells : null;
    return { sep, dec, header, rows, ncols: Math.max.apply(null, rows.map(r => r.cells.length)) };
  }
  function column(tbl, c) {
    return tbl.rows.map(r => {
      const v = toNum(r.cells[c], tbl.dec);
      if (isNaN(v)) throw new Error("Line " + r.line + ": column " + (c + 1) + " is not a number (\"" + (r.cells[c] == null ? "" : r.cells[c]) + "\").");
      return v;
    });
  }

  // ------------------------------------------------------------------ units
  const XUNITS = { V: v => v, mV: v => v / 1000, nm: v => v, "µm": v => v * 1000 };
  const YUNITS = {
    "mA/cm²": (v) => v, "A/cm²": (v) => v * 1000, mA: (v, a) => v / a, A: (v, a) => v * 1000 / a, "%": v => v, fraction: v => v * 100,
  };
  const needsArea = u => u === "mA" || u === "A";
  function convert(v, xu, yu, area, flip) {
    const x = XUNITS[xu](v[0]);
    let y = YUNITS[yu](v[1], area);
    if (flip) y = -y;
    return [x, y];
  }

  /* An import from a parsed table: {key, file, name, x, y (canonical: V or nm, mA/cm² or %), n, sorted}. Throws a sentence. */
  function makeImport(tbl, o) {
    if (!TARGETS[o.key]) throw new Error("Choose the plot for the data.");
    if (needsArea(o.yu) && !(o.area > 0)) throw new Error("A cell area above zero (cm²) is needed for a current in " + o.yu + ".");
    const xs = column(tbl, o.xcol), ys = column(tbl, o.ycol);
    let pts = xs.map((x, i) => convert([x, ys[i]], o.xu, o.yu, o.area, o.flip));
    const sorted = pts.every((p, i) => i === 0 || p[0] >= pts[i - 1][0]);
    if (!sorted) pts = pts.map((p, i) => ({ p, i })).sort((a, b) => a.p[0] - b.p[0] || a.i - b.i).map(o2 => o2.p);
    return { key: o.key, file: o.file, name: "Imported: " + o.file, x: pts.map(p => p[0]), y: pts.map(p => p[1]), n: pts.length, sorted, xu: o.xu, yu: o.yu, flip: !!o.flip, area: o.area };
  }

  // ------------------------------------------------------------------ interpolation (monotone cubic, the algorithm of scipy's PchipInterpolator)
  function edge(h0, h1, d0, d1) {
    let m = ((2 * h0 + h1) * d0 - h0 * d1) / (h0 + h1);
    if (Math.sign(m) !== Math.sign(d0)) m = 0;
    else if (Math.sign(d0) !== Math.sign(d1) && Math.abs(m) > 3 * Math.abs(d0)) m = 3 * d0;
    return m;
  }
  function pchip(xs, ys) {
    const n = xs.length, h = [], d = [], m = new Array(n);
    for (let i = 0; i < n - 1; i++) { h[i] = xs[i + 1] - xs[i]; d[i] = (ys[i + 1] - ys[i]) / h[i]; }
    if (n === 2) { m[0] = m[1] = d[0]; }
    else {
      for (let k = 1; k < n - 1; k++) {
        if (d[k - 1] === 0 || d[k] === 0 || Math.sign(d[k - 1]) !== Math.sign(d[k])) m[k] = 0;
        else { const w1 = 2 * h[k] + h[k - 1], w2 = h[k] + 2 * h[k - 1]; m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k]); }
      }
      m[0] = edge(h[0], h[1], d[0], d[1]); m[n - 1] = edge(h[n - 2], h[n - 3], d[n - 2], d[n - 3]);
    }
    return x => {
      let lo = 0, hi = n - 1;
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (xs[mid] <= x) lo = mid; else hi = mid; }
      const t = (x - xs[lo]) / h[lo], t2 = t * t, t3 = t2 * t;
      return (2 * t3 - 3 * t2 + 1) * ys[lo] + (t3 - 2 * t2 + t) * h[lo] * m[lo] + (-2 * t3 + 3 * t2) * ys[lo + 1] + (t3 - t2) * h[lo] * m[lo + 1];
    };
  }

  // ------------------------------------------------------------------ the simulated curve of a plot, in the units of the plot
  function simCurve(res, key) {
    let x, y;
    if (key === "eqe" || key === "iqe") { x = res.eqe.lam; y = key === "eqe" ? res.eqe.eqe : res.eqe.iqe; }
    else { const P = res[key].points; x = P.map(p => p[0]); y = P.map(p => p[1] * 1000); }
    const ox = [], oy = [];
    for (let i = 0; i < x.length; i++) if (i === 0 || x[i] > ox[ox.length - 1]) { ox.push(x[i]); oy.push(y[i]); }
    return { x: ox, y: oy };
  }

  /* Residuals of one import against the result: simulation − data at the x of the data. */
  function analyse(imp, res) {
    const T = TARGETS[imp.key], log = T.kind === "log";
    const sc = simCurve(res, imp.key);
    let sx = sc.x, sy = sc.y;
    if (log) { const keep = sy.map((v, i) => v > 0); sx = sx.filter((v, i) => keep[i]); sy = sy.filter((v, i) => keep[i]); }
    const out = { key: imp.key, label: T.label, kind: T.kind, used: [], nOut: 0, nNonpos: 0, n: imp.n };
    if (sx.length < 2) { out.none = true; return out; }
    const f = log ? (g => x => Math.exp(g(x)))(pchip(sx, sy.map(Math.log))) : pchip(sx, sy);
    const big = Math.max.apply(null, imp.y.map(Math.abs)), floor = FLOOR * big;
    imp.x.forEach((x, i) => {
      const yd = imp.y[i];
      if (x < sx[0] || x > sx[sx.length - 1]) { out.nOut++; return; }
      if (log && !(yd > 0)) { out.nNonpos++; return; }
      const s = f(x), r = s - yd;
      const rel = log ? s / yd - 1 : T.kind === "lin" ? r / Math.max(Math.abs(yd), floor) : null;
      out.used.push({ x, data: yd, sim: s, r, rel });
    });
    const U = out.used, n = U.length;
    if (n) {
      let imax = 0; U.forEach((u, i) => { if (Math.abs(u.r) > Math.abs(U[imax].r)) imax = i; });
      out.stats = { n, mean: U.reduce((a, u) => a + u.r, 0) / n, rms: Math.sqrt(U.reduce((a, u) => a + u.r * u.r, 0) / n), max: Math.abs(U[imax].r), maxAt: U[imax].x };
      if (U[0].rel != null) out.stats.rmsRel = Math.sqrt(U.reduce((a, u) => a + u.rel * u.rel, 0) / n) * 100;
    }
    if (imp.key === "light_iv") out.fom = figures(imp, res);
    return out;
  }

  /* Figures of merit of an imported light I–V (V, mA/cm²) beside those of the simulation. */
  function figures(imp, res) {
    const x = imp.x, y = imp.y, n = x.length;
    let jsc = null, voc = null, pmax = null;
    for (let i = 0; i < n - 1 && jsc === null; i++) if (x[i] <= 0 && x[i + 1] >= 0 && x[i + 1] > x[i]) jsc = y[i] + (0 - x[i]) * (y[i + 1] - y[i]) / (x[i + 1] - x[i]);
    for (let i = 0; i < n - 1 && voc === null; i++) if (y[i] > 0 && y[i + 1] <= 0) voc = x[i] + (0 - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]);
    for (let i = 0; i < n; i++) if (x[i] > 0 && y[i] > 0) { const p = x[i] * y[i]; if (pmax === null || p > pmax) pmax = p; }
    const li = res.light_iv, pin = li.illumination_power * 1000;
    const ff = (pmax != null && voc != null && jsc != null && voc * jsc > 0) ? 100 * pmax / (voc * jsc) : null;
    const eff = pmax != null ? 100 * pmax / pin : null;
    const sim = { jsc: li.isc * 1000, voc: li.voc, pmax: li.mpp ? li.mpp[2] * 1000 : null, ff: li.ff * 100, eff: li.efficiency };
    const dat = { jsc, voc, pmax, ff, eff };
    const rows = [["Jsc (mA/cm²)", "jsc"], ["Voc (V)", "voc"], ["Pmax (mW/cm²)", "pmax"], ["Fill factor (%)", "ff"], ["Efficiency (%)", "eff"]]
      .map(([l, k]) => ({ label: l, key: k, sim: sim[k], data: dat[k], diff: dat[k] == null || sim[k] == null ? null : sim[k] - dat[k], rel: dat[k] == null || sim[k] == null || dat[k] === 0 ? null : 100 * (sim[k] - dat[k]) / dat[k] }));
    return { rows, pin };
  }

  // ------------------------------------------------------------------ what the plots of the results add
  /* Series for a plot of the results: [{name, x, y, markers, line:false, color, axis}] (the light I–V also gets the power V·J on the right axis). */
  function extra(key) {
    const imp = imports[key]; if (!imp) return [];
    const s = [{ name: imp.name, x: imp.x, y: imp.y, markers: true, line: false, color: MARK }];
    if (key === "light_iv") s.push({ name: imp.name + ", P", x: imp.x, y: imp.x.map((v, i) => v * imp.y[i]), markers: true, line: false, color: MARK, axis: 2 });
    return s;
  }

  // ------------------------------------------------------------------ the residual panels
  const f4 = v => v == null || !isFinite(v) ? "–" : (Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-3 && v !== 0)) ? v.toExponential(3) : String(Number(v.toPrecision(5)));
  function table(host, head, rows) {
    const t = document.createElement("table"); t.className = "grid";
    if (head) { const tr = document.createElement("tr"); head.forEach(h => { const th = document.createElement("th"); th.textContent = h; tr.appendChild(th); }); t.appendChild(tr); }
    rows.forEach(r => { const tr = document.createElement("tr"); r.forEach((c, i) => { const td = document.createElement(i === 0 ? "th" : "td"); if (i === 0) td.className = "rowh"; else td.className = "n"; td.textContent = c; tr.appendChild(td); }); t.appendChild(tr); });
    host.appendChild(t); return t;
  }
  function renderResiduals(res) {
    const box = $("residual-box"); box.innerHTML = "";
    const keys = ORDER.filter(k => imports[k] && present(res, k));
    box.hidden = !keys.length;
    if (!keys.length) return;
    const h = document.createElement("h3"); h.className = "sect"; h.id = "residual-title"; h.textContent = "Residuals"; box.appendChild(h);
    const intro = document.createElement("div"); intro.className = "hint"; intro.id = "residual-note";
    intro.textContent = "Residual = simulation − imported data, at the x of the data. The simulated curve is interpolated between its own points with a monotone cubic (in ln J for the dark I–V and Suns-Voc, where the currents span decades), so the residual contains the small error of that interpolation; more points in the task make it smaller. " +
      "Relative residual: residual divided by the larger of |data| and 5 % of the largest |data| (light and pseudo I–V), or simulation/data − 1 (dark I–V and Suns-Voc). Data outside the simulated x range (and, on the logarithmic plots, currents of zero or below) are not used.";
    box.appendChild(intro);
    const g = document.createElement("div"); g.className = "grid2"; box.appendChild(g);
    keys.forEach(k => {
      const a = analyse(imports[k], res), T = TARGETS[k];
      const x = a.used.map(u => u.x);
      const xl = k === "eqe" || k === "iqe" ? "Wavelength (nm)" : (k === "suns_voc" ? "Open-circuit voltage (V)" : "Voltage (V)");
      const note = document.createElement("div"); note.className = "hint"; note.dataset.residual = k;
      if (a.none || !a.used.length) {
        const c = Results.panel(g, "Residuals: " + T.label); c.parentNode.classList.add("full");
        note.textContent = "No imported point of " + T.label + " lies inside the simulated range (" + a.nOut + " outside" + (a.nNonpos ? ", " + a.nNonpos + " with a current of zero or below" : "") + "): nothing to compare.";
        c.parentNode.appendChild(note); return;
      }
      const absLabel = T.kind === "pct" ? "Simulation − data (percentage points)" : "Simulation − data (mA/cm²)";
      const zero = [{ name: "", x: [x[0], x[x.length - 1]], y: [0, 0], color: "#7f7f7f", dash: true, width: 1.2 }];
      if (T.kind !== "log") {
        const c = Results.panel(g, "Residuals: " + T.label);
        Results.line(c, { series: [{ name: "Simulation − data", x, y: a.used.map(u => u.r), markers: true, line: false, color: MARK }].concat(zero), xlabel: xl, ylabel: absLabel, height: 260, legend: false });
      }
      if (T.kind !== "pct") {
        const c2 = Results.panel(g, "Relative residuals: " + T.label);
        Results.line(c2, { series: [{ name: T.kind === "log" ? "Simulation / data − 1" : "Relative residual", x, y: a.used.map(u => u.rel * 100), markers: true, line: false, color: MARK }].concat(zero),
          xlabel: xl, ylabel: T.kind === "log" ? "Simulation / data − 1 (%)" : "Relative residual (%)", height: 260, legend: false });
      }
      const p = document.createElement("div"); p.className = "panel full"; p.dataset.residualStats = k;
      p.innerHTML = "<header><span>Statistics: " + T.label + "</span></header>";
      const S = a.stats, unit = T.kind === "pct" ? " percentage points" : " mA/cm²";
      const rows = [["Points used", String(S.n)], ["Points outside the simulated range", String(a.nOut)]];
      if (T.kind === "log") rows.push(["Points with a current of zero or below (not used)", String(a.nNonpos)]);
      rows.push(["Mean residual", f4(S.mean) + unit], ["R.m.s. residual", f4(S.rms) + unit], ["Largest |residual|", f4(S.max) + unit + " at " + f4(S.maxAt)]);
      if (S.rmsRel != null) rows.push(["R.m.s. relative residual", f4(S.rmsRel) + " %"]);
      table(p, null, rows);
      if (a.fom) {
        const fh = document.createElement("div"); fh.className = "hint"; fh.textContent = "Figures of merit. Data: Jsc and Voc by linear interpolation between the two data points around V = 0 and around J = 0; Pmax is the largest V·J of the data points themselves (no interpolation, so a gap near the maximum power point lowers it); efficiency with the incident power of the simulation (" + f4(a.fom.pin) + " mW/cm²).";
        p.appendChild(fh);
        const t = table(p, ["", "Simulation", "Data", "Simulation − data", "Difference (%)"], a.fom.rows.map(r => [r.label, f4(r.sim), f4(r.data), f4(r.diff), r.rel == null ? "–" : f4(r.rel)]));
        t.id = "fom-table";
      }
      g.appendChild(p);
      if (imports[k] && !imports[k].sorted) { /* the form already said so when the data were added */ }
    });
    box.scrollWidth;
  }

  // ------------------------------------------------------------------ the form
  let tbl = null, fileName = "";
  const el = (tag, attrs, text) => { const e = document.createElement(tag); Object.entries(attrs || {}).forEach(([k, v]) => { if (k === "title") e.title = v; else e.setAttribute(k, v); }); if (text != null) e.textContent = text; return e; };
  function labelled(text, ctl, help) { const l = el("label", { class: "inline", title: help }); l.appendChild(document.createTextNode(text + " ")); l.appendChild(ctl); return l; }
  function option(sel, value, text) { const o = el("option", { value }, text); sel.appendChild(o); return o; }

  function build() {
    const box = $("import-box"); box.innerHTML = "";
    const row1 = el("div", { class: "row" });
    const file = el("input", { type: "file", id: "imp-file", accept: ".csv,.txt,.tsv,.dat", title: "A text table with one curve: x and y in two columns (comma, semicolon, tab or blank separated)." });
    row1.appendChild(labelled("Data file", file, "A text table with one curve: x and y in two columns (comma, semicolon, tab or blank separated; lines starting with # and a header line are ignored)."));
    box.appendChild(row1);
    const msg = el("div", { class: "hint", id: "imp-msg" }); box.appendChild(msg);
    const form = el("div", { class: "fields", id: "imp-form" }); form.hidden = true; box.appendChild(form);
    const target = el("select", { id: "imp-target", title: "The plot of the results that receives the data. Only plots that are in the current result are listed." });
    const xcol = el("select", { id: "imp-xcol", title: "Column of the file with the x values (voltage or wavelength)." });
    const ycol = el("select", { id: "imp-ycol", title: "Column of the file with the y values (current or efficiency)." });
    const xu = el("select", { id: "imp-xunit", title: "Unit of the x column." });
    const yu = el("select", { id: "imp-yunit", title: "Unit of the y column. A current in mA or A is divided by the cell area." });
    const area = el("input", { type: "number", id: "imp-area", step: "any", min: "0", title: "Cell area in cm², to turn a current in mA or A into a current density." });
    const flip = el("input", { type: "checkbox", id: "imp-flip", title: "Multiply the y values by −1. Measured light I–V curves are often recorded with negative currents." });
    const nameIn = el("input", { type: "text", id: "imp-name", title: "The name of the curve in the legend (after \"Imported: \")." });
    const add = el("button", { class: "btn primary", id: "imp-add", title: "Draw the data in the chosen plot and compute the residuals." }, "Add to the plot");
    const close = el("button", { class: "btn", id: "imp-close", title: "Close this form (the data already added stay)." }, "Close");
    form.appendChild(labelled("Plot", target, target.title));
    form.appendChild(labelled("x column", xcol, xcol.title)); form.appendChild(labelled("y column", ycol, ycol.title));
    form.appendChild(labelled("x unit", xu, xu.title)); form.appendChild(labelled("y unit", yu, yu.title));
    const areaL = labelled("Cell area (cm²)", area, area.title); areaL.id = "imp-area-l"; areaL.hidden = true; form.appendChild(areaL);
    const flipL = labelled("Flip the sign", flip, flip.title); form.appendChild(flipL);
    form.appendChild(labelled("Name", nameIn, nameIn.title));
    const prev = el("pre", { id: "imp-preview", class: "hint", title: "The first rows of the file as they were read." }); form.appendChild(prev);
    const btns = el("div", { class: "row" }); btns.appendChild(add); btns.appendChild(close); form.appendChild(btns);
    const list = el("div", { id: "imp-list" }); box.appendChild(list);

    const units = () => {
      const k = target.value, T = TARGETS[k] || TARGETS.light_iv;
      xu.innerHTML = ""; yu.innerHTML = "";
      (T.xu === "V" ? ["V", "mV"] : ["nm", "µm"]).forEach(u => option(xu, u, u));
      (T.yu === "%" ? ["%", "fraction"] : ["mA/cm²", "A/cm²", "mA", "A"]).forEach(u => option(yu, u, u));
      areaL.hidden = !needsArea(yu.value);
      note();
    };
    const note = () => {
      const k = target.value; let t = "";
      if (tbl && k === "light_iv" && yu.value !== "%") {
        try { const ys = column(tbl, parseInt(ycol.value, 10)); const neg = ys.filter(v => v < 0).length; if (neg > ys.length / 2 && !flip.dataset.touched) { flip.checked = true; } if (flip.checked && neg > ys.length / 2) t = "Most currents in the file are negative: the sign is flipped (untick the box if that is wrong)."; } catch (e) { /* reported when added */ }
      }
      msg.textContent = t;
    };
    target.addEventListener("change", units);
    yu.addEventListener("change", () => { areaL.hidden = !needsArea(yu.value); note(); });
    flip.addEventListener("change", () => { flip.dataset.touched = "1"; note(); });
    ycol.addEventListener("change", note);
    function refresh() {
      list.innerHTML = "";
      ORDER.filter(k => imports[k]).forEach(k => {
        const imp = imports[k], r = el("div", { class: "row", "data-import": k });
        r.appendChild(el("span", { class: "hint" }, TARGETS[k].label + ": " + imp.file + ", " + imp.n + " points" + (imp.sorted ? "" : " (sorted by x)") + (present(A.result, k) ? "" : "; this plot is not in the current result, so it is not drawn")));
        const rm = el("button", { class: "btn", id: "imp-remove-" + k, title: "Remove this imported curve, its residuals and its rows in the CSV file." }, "Remove");
        rm.addEventListener("click", () => { delete imports[k]; refresh(); A.emit("imports"); });
        r.appendChild(rm); list.appendChild(r);
      });
    }
    function setTargets() {
      const keep = target.value; target.innerHTML = "";
      ORDER.filter(k => present(A.result, k)).forEach(k => option(target, k, TARGETS[k].label));
      if (keep && [...target.options].some(o => o.value === keep)) target.value = keep;
      units();
    }
    file.addEventListener("change", async () => {
      const f = file.files[0]; if (!f) return;
      msg.textContent = ""; form.hidden = true; tbl = null;
      try { tbl = parseTable(await f.text()); } catch (e) { msg.textContent = e.message; return; }
      fileName = f.name;
      for (const s of [xcol, ycol]) { s.innerHTML = ""; for (let c = 0; c < tbl.ncols; c++) option(s, String(c), "column " + (c + 1) + (tbl.header && tbl.header[c] ? " (" + tbl.header[c] + ")" : "")); }
      xcol.value = "0"; ycol.value = "1"; delete flip.dataset.touched; flip.checked = false;
      nameIn.value = fileName;
      prev.textContent = tbl.rows.slice(0, 4).map(r => r.cells.join("   ")).join("\n") + (tbl.rows.length > 4 ? "\n… " + tbl.rows.length + " numeric rows" : "");
      setTargets();
      form.hidden = false; note();
    });
    add.addEventListener("click", () => {
      try {
        const imp = makeImport(tbl, { key: target.value, file: nameIn.value || fileName, xcol: parseInt(xcol.value, 10), ycol: parseInt(ycol.value, 10), xu: xu.value, yu: yu.value,
          area: parseFloat(area.value), flip: flip.checked });
        imports[imp.key] = imp; imp.name = "Imported: " + (nameIn.value || fileName);
        msg.textContent = imp.n + " points added to " + TARGETS[imp.key].label + (imp.sorted ? "" : "; the rows were not in order of x and have been sorted") + ".";
        refresh(); A.emit("imports");
      } catch (e) { msg.textContent = e.message; }
    });
    close.addEventListener("click", () => { box.hidden = true; });
    A.on("result", () => { if (!form.hidden) setTargets(); refresh(); });
    refresh();
  }

  document.addEventListener("DOMContentLoaded", () => {
    build();
    $("btn-import").addEventListener("click", () => { const b = $("import-box"); b.hidden = !b.hidden; });
  });

  window.Data = { parseTable, column, makeImport, pchip, analyse, figures, extra, renderResiduals, TARGETS, ORDER, imports, present };
})();

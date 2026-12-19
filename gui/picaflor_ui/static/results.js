/* Results, comparison, sweep and export tabs. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const fmt = Charts.fmt;
  const pinned = [];            // runs kept for overlay: {label, res}

  function panel(host, title, withPNG) {
    const p = document.createElement("div"); p.className = "panel";
    const h = document.createElement("header"); const t = document.createElement("span"); t.textContent = title; h.appendChild(t);
    const c = document.createElement("div"); c.className = "chart";
    if (withPNG !== false) {
      const b = document.createElement("button"); b.className = "btn"; b.textContent = "PNG"; b.title = "Save this figure as an image";
      b.addEventListener("click", () => Charts.toPNG(c, A.safeName() + "_" + title.replace(/[^A-Za-z0-9]+/g, "_"))); h.appendChild(b);
    }
    p.appendChild(h); p.appendChild(c); host.appendChild(p); return c;
  }
  // ------------------------------------------------------------------ registry of the plotted data (Gate G14): the CSV file is written from it
  A.plots = {};
  const titleOf = c => c.closest(".panel").querySelector("header span").textContent;
  function register(title, list, append) { A.plots[title] = append && A.plots[title] ? A.plots[title].concat(list) : list; }
  function lineChart(c, o) {
    register(titleOf(c), (o.series || []).filter(s => s.x && s.x.length && s.name !== undefined && s.name !== "").map(s => ({ name: s.name, xl: o.xlabel || "", x: s.x, yl: (s.axis === 2 ? o.y2label : o.ylabel) || "", y: s.y })), o.regAppend);
    return Charts.line(c, o);
  }
  function csvCell(v) { const t = String(v); return /[",\r\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t; }
  function plotsCSV() {
    const L = ["panel,series,x_label,x,y_label,y"];
    Object.keys(A.plots).forEach(title => A.plots[title].forEach(s => s.x.forEach((x, i) => {
      const y = s.y[i];
      L.push([title, s.name, s.xl, x, s.yl, y == null ? "" : y].map(csvCell).join(","));
    })));
    return "\uFEFF" + L.join("\r\n") + "\r\n";
  }

  function tile(host, label, value, detail) {
    const d = document.createElement("div"); d.className = "tile";
    d.innerHTML = "<div class='l'></div><div class='v'></div><div class='d'></div>";
    d.children[0].textContent = label; d.children[1].textContent = value; d.children[2].textContent = detail || "";
    host.appendChild(d);
  }
  const mA = x => x * 1000;
  const f3 = (x, n) => (x == null ? "–" : Number(x).toFixed(n));

  function curves(res, key) {
    const out = [];
    const cur = res[key];
    if (cur) out.push({ name: A.case.name, res: cur });
    pinned.forEach(p => { if (p.res[key]) out.push({ name: p.label, res: p.res[key] }); });
    return out;
  }

  // Two-diode fit chart data. The right axis shows |Jsc − J| so that points beyond Jsc do not disappear on the log axis.
  // J at V = 0 of a curve (linear interpolation between the two points around 0)
  function jAtZero(v, j) {
    for (let i = 0; i < v.length; i++) if (v[i] >= 0) { if (v[i] === 0 || i === 0) return j[i]; const t = -v[i - 1] / (v[i] - v[i - 1]); return j[i - 1] + t * (j[i] - j[i - 1]); }
    return j[0];
  }
  function fitSeries(li, which) {
    const isc = li.isc, fc = (which !== "engine" && li.fit_gui) ? li.fit_gui.curve : li.fit_curve, P = li.points, B = "#1f77b4", R = "#d62728";
    const jf0 = jAtZero(fc.v, fc.j);                 // each curve is measured from its own current at V = 0
    return [
      { name: "J, simulation", x: P.map(p => p[0]), y: P.map(p => mA(p[1])), color: B, markers: true, line: false },
      { name: "J, fit", x: fc.v, y: fc.j.map(mA), color: B },
      { name: "|Jsc − J|, simulation", x: P.map(p => p[0]), y: P.map(p => Math.abs(mA(isc - p[1]))), color: R, markers: true, line: false, axis: 2 },
      { name: "|Jsc − J|, fit", x: fc.v, y: fc.j.map(j => Math.abs(mA(jf0 - j))), color: R, dash: true, axis: 2 },
    ];
  }


  // ------------------------------------------------------------------ Free Energy Loss Analysis (FELA)
  function axisControl(c, id, label, unit, title) {
    const ctl = document.createElement("div"); ctl.className = "axis-ctl";
    const lb = document.createElement("label"); lb.textContent = label + " ";
    const inp = document.createElement("input"); inp.type = "number"; inp.id = id; inp.step = "any"; inp.title = title;
    lb.appendChild(inp); lb.appendChild(document.createTextNode(" " + unit + " "));
    const bt = document.createElement("button"); bt.className = "btn"; bt.id = id + "-default"; bt.textContent = "Default";
    bt.title = "Return the lower limit of the axis to its default value";
    const msg = document.createElement("span"); msg.className = "hint"; msg.id = id + "-msg";
    ctl.appendChild(lb); ctl.appendChild(bt); ctl.appendChild(msg);
    c.parentNode.insertBefore(ctl, c);
    return { inp, bt, msg };
  }

  function renderFela(g, li) {
    const f = li.fela, gen = f.generation, pin = li.illumination_power;       // W/cm²
    const mw = v => (v * 1000).toFixed(v * 1000 < 0.1 ? 3 : 2) + " mW/cm²";
    const items = [{ label: "Generation", value: gen, kind: "total", sub: mw(gen) }];
    [["Recombination, front", "recombination_front"], ["Recombination, bulk", "recombination_bulk"], ["Recombination, rear", "recombination_rear"],
     ["Transport, front", "transport_front"], ["Transport, bulk", "transport_bulk"], ["Transport, rear", "transport_rear"],
     ["Resistance, front", "resistance_front"], ["Resistance, rear", "resistance_rear"], ["Series resistance", "resistance_series"]]
      .forEach(([l, k]) => { if (f[k] != null) items.push({ label: l, value: f[k], kind: "loss", sub: mw(f[k]) }); });
    const out = gen - f.total, outPct = 100 * out / gen;
    items.push({ label: "Output", value: out, kind: "result", sub: mw(out) });
    const defMin = Math.max(0, Math.floor(outPct - 3));                         // default lower limit of the axis, per cent
    const c = panel(g, "Free Energy Loss Analysis (FELA)"); c.parentNode.classList.add("full");
    const ax = axisControl(c, "fela-min", "Axis from", "% of the generation to 100 %", "Lower limit of the axis in per cent of the free-energy generation (0 to 99). The default is the output share minus 3, rounded down.");
    const draw = () => {
      const lo = A.felaMin != null ? A.felaMin : defMin;
      ax.inp.value = String(lo);
      register(titleOf(c), [{ name: "Power (mW/cm²)", xl: "Term", x: items.map(it => it.label), yl: "Power (mW/cm²)", y: items.map(it => it.value * 1000) },
        { name: "Share of the free-energy generation (%)", xl: "Term", x: items.map(it => it.label), yl: "Share of the free-energy generation (%)", y: items.map(it => 100 * it.value / gen) }]);
      Charts.waterfall(c, items, { height: 420, ymin: lo, ylabel: "share of the free-energy generation (%)" });
    };
    const apply = () => {
      const v = parseFloat(ax.inp.value);
      if (!isFinite(v) || v < 0 || v >= 100) { ax.msg.textContent = "The lower limit must be a number from 0 to 99 (per cent of the generation)."; ax.inp.value = String(A.felaMin != null ? A.felaMin : defMin); return; }
      ax.msg.textContent = ""; A.felaMin = v; draw();
    };
    ax.inp.addEventListener("change", apply);
    ax.inp.addEventListener("keydown", e => { if (e.key === "Enter") apply(); });
    ax.bt.addEventListener("click", () => { A.felaMin = null; ax.msg.textContent = ""; draw(); });
    draw();
    const note = document.createElement("div"); note.className = "hint"; note.id = "fela-note";
    const ft = li.fela_terminal, pterm = ft ? ft.p_terminal : (li.mpp ? li.mpp[2] : null);
    let t = "Free Energy Loss Analysis (FELA) of the maximum power point, after Brendel, Dreissigacker, Harder and Altermatt (Appl. Phys. Lett. 93, 173503, 2008). " +
      "The generation and the recombination rates are multiplied locally by the quasi-Fermi-level separation and integrated over the cell, so every bar is a power: " +
      "current times quasi-Fermi-level separation. The generation bar is the free-energy generation (" + mw(gen) + "); the transport terms are the free-energy transport losses (resistive and diffusive). " +
      "The shares are of that generation, not of the incident power (" + mw(pin) + ") and not of Jsc·V. The axis runs from " + (A.felaMin != null ? A.felaMin : defMin) + " % to 100 %; bars are cut at the lower limit (change it in the box above the chart).";
    if (pterm != null) {
      const dev = Math.abs(out - pterm) / pterm;
      t += " Output of the analysis " + mw(out) + " against the terminal power V·J " + mw(pterm) + " (difference " + (100 * dev).toFixed(2) + " %" + (dev <= 0.005 ? ", closes" : ", does not close within 0.5 %") + "). " +
        "As a share of the incident power: output " + (100 * out / pin).toFixed(2) + " %, total loss " + (100 * f.total / pin).toFixed(2) + " %.";
    }
    note.textContent = t;
    c.parentNode.appendChild(note);
  }

  // ------------------------------------------------------------------ Current Loss Analysis and the power waterfall (Gate G13)
  const CLA_COLORS = { R_ext_front: "#7f7f7f", escape_front: "#aec7e8", escape_rear: "#c7c7c7", R_ext_rear: "#bcbd22", other_optical: "#c5b0d5", fca: "#17becf",
    bulk: "#d62728", front_skin: "#ff7f0e", front_shunt: "#ffbb78", rear_skin: "#9467bd", rear_shunt: "#c49c94", contact_minority: "#8c564b" };
  const CLA_LABELS = { R_ext_front: "Reflection and shading at the front", escape_front: "Escape through the front", escape_rear: "Escape through the rear",
    R_ext_rear: "Reflection at the rear", other_optical: "Truncations of the optics", fca: "Free-carrier absorption", bulk: "Bulk recombination", front_skin: "Front surface recombination",
    front_shunt: "Front shunt", rear_skin: "Rear surface recombination", rear_shunt: "Rear shunt", contact_minority: "Contact (minority path)" };
  // physical order of the waterfall: optical from the front, then recombination
  const WF_ORDER = ["R_ext_front", "escape_front", "R_ext_rear", "escape_rear", "fca", "other_optical", "bulk", "front_skin", "front_shunt", "rear_skin", "rear_shunt", "contact_minority"];

  function claPoints(cl) {
    // the points from the first up to the open-circuit point: beyond Voc the terminal current is negative
    const pts = cl.points.filter(p => p.open_circuit || p.j >= 0);
    const oc = pts.filter(p => p.open_circuit)[0];
    const voc = oc ? oc.v : Math.max.apply(null, pts.map(p => p.v));
    const kept = pts.filter(p => p.v <= voc + 1e-12 && p.v >= -0.02);
    return kept;
  }

  function claStack(cl, kept) {
    // bands above the curve: recombination (bottom to top), then the optical terms, as absolute currents in mA/cm²
    const x = kept.map(p => p.v), base = kept.map(p => mA(p.j));
    const bands = []; let cum = base.slice();
    const add = key => {
      const vals = kept.map(p => mA(key in cl.optical && !(key in kept[0]) ? cl.optical[key] : p[key] || 0));
      if (Math.max.apply(null, vals) <= 1e-9) return;
      const lo = cum.slice(), hi = cum.map((c, i) => c + vals[i]);
      bands.push({ key, label: CLA_LABELS[key], color: CLA_COLORS[key], lo, hi, vals }); cum = hi;
    };
    cl.rec_terms.forEach(add);
    cl.opt_terms.forEach(add);
    return { x, base, bands };
  }

  function renderCla(g, li) {
    const cl = li.current_losses;
    if (cl.error) {
      const c0 = panel(g, "Current Loss Analysis (CLA)");
      const n0 = document.createElement("div"); n0.className = "hint"; n0.id = "cla-note";
      n0.textContent = "The current loss analysis is not available for this case: " + cl.error;
      c0.parentNode.appendChild(n0); return;
    }
    const kept = claPoints(cl), st = claStack(cl, kept), N = kept.length;
    if (A.cla == null || A.cla.res !== li) {
      const mpv = li.mpp ? li.mpp[0] : null;
      let idx = N - 1;
      if (mpv != null) { let d = Infinity; kept.forEach((p, i) => { const dd = Math.abs(p.v - mpv); if (dd < d) { d = dd; idx = i; } }); }
      A.cla = { res: li, idx, incident: false, min: null };
    }
    const S = A.cla, jtop = mA(cl.j_ideal);
    const c = panel(g, "Current Loss Analysis (CLA) of the light I–V"); c.parentNode.classList.add("full");
    const row = document.createElement("div"); row.className = "axis-ctl";
    const sl = document.createElement("input"); sl.type = "range"; sl.id = "cla-slider"; sl.min = 0; sl.max = N - 1; sl.step = 1; sl.value = S.idx;
    sl.title = "Choose a terminal voltage (one of the voltages that were solved); the cursor in the chart and the power waterfall below follow it.";
    const lab = document.createElement("span"); lab.id = "cla-slider-label"; lab.className = "hint";
    const mppb = document.createElement("button"); mppb.className = "btn"; mppb.id = "cla-mpp"; mppb.textContent = "Maximum power point";
    mppb.title = "Move the slider to the solved voltage that is nearest to the maximum power point";
    row.appendChild(document.createTextNode("Voltage ")); row.appendChild(sl); row.appendChild(lab); row.appendChild(mppb);
    c.parentNode.appendChild(row);
    const note = document.createElement("div"); note.className = "hint"; note.id = "cla-note";
    note.textContent = "Current loss analysis, as in Quokka3's CLA: the current density of the light I–V at one sun (black line) is the generation current minus the recombination currents of the bands above it; the generation current is the usable photon current J_ideal = " +
      mA(cl.j_ideal).toFixed(2) + " mA/cm² (photons up to " + cl.cutoff_nm + " nm; the " + mA(cl.j_beyond_cutoff).toFixed(2) + " mA/cm² beyond are not booked) minus the optical losses. " +
      (cl.follow ? "The free carriers follow the solved densities: each voltage has its own generation, so the optical bands (free-carrier absorption most) change with the voltage; " :
        "The optical bands are the same at every voltage, ") + "the recombination bands grow towards the open-circuit voltage. The voltage is the terminal voltage (contact voltage minus J·Rs).";
    c.parentNode.appendChild(note);

    const p2 = panel(g, "Power waterfall at the chosen voltage (current × terminal voltage)"); p2.parentNode.classList.add("full");
    const ax = axisControl(p2, "wf-min", "Axis from", "mW/cm²", "Lower limit of the axis in mW/cm² (0 up to the first bar). The default is 80 % of the output power, rounded down.");
    const inc = document.createElement("label"); inc.className = "inline"; inc.title = "Add the incident power and the photon energy that is not converted to the first bars";
    const cb = document.createElement("input"); cb.type = "checkbox"; cb.id = "wf-incident"; cb.checked = !!S.incident;
    inc.appendChild(cb); inc.appendChild(document.createTextNode(" Start from the incident power"));
    ax.msg.parentNode.insertBefore(inc, ax.msg);
    const note2 = document.createElement("div"); note2.className = "hint"; note2.id = "wf-note";
    p2.parentNode.appendChild(note2);

    const fmtMA = v => v.toFixed(v >= 10 ? 2 : 3) + " mA/cm²";
    const drawStack = () => {
      const p = kept[S.idx];
      const leg = [];
      st.bands.slice().reverse().forEach(b => leg.push({ label: b.label, color: b.color, value: fmtMA(b.vals[S.idx]) }));
      leg.push({ label: "Terminal current J", color: "#2ca02c", opacity: 0.28, value: fmtMA(mA(p.j)) });
      register(titleOf(c), st.bands.map(b => ({ name: b.label, xl: "Terminal voltage (V)", x: st.x, yl: "Current density (mA/cm²)", y: b.vals }))
        .concat([{ name: "Terminal current J", xl: "Terminal voltage (V)", x: st.x, yl: "Current density (mA/cm²)", y: st.base }]));
      Charts.stack(c, { x: st.x, base: st.base, bands: st.bands, top: jtop, cursor: p.v, xlim: [0, st.x[st.x.length - 1]], xlabel: "Terminal voltage (V)", ylabel: "Current density (mA/cm²)", legend: leg, height: 360 });
      lab.textContent = " V = " + p.v.toFixed(4) + " V, J = " + mA(p.j).toFixed(3) + " mA/cm², P = " + (p.v * mA(p.j)).toFixed(3) + " mW/cm²";
    };
    const wfItems = () => {
      const p = kept[S.idx], V = p.v, mw = j => j * V * 1000;           // mW/cm²: current (A/cm²) × V (V) × 1000
      const items = [];
      const pin = li.illumination_power;
      const jid = p.j_ideal != null ? p.j_ideal : cl.j_ideal, jbc = p.j_beyond_cutoff != null ? p.j_beyond_cutoff : cl.j_beyond_cutoff;   // per point when following (G48)
      if (S.incident) {
        items.push({ label: "Incident power", value: pin * 1000, kind: "total" });
        items.push({ label: "Photon energy not converted", value: pin * 1000 - mw(cl.j_incident_total), kind: "loss" });
        items.push({ label: "Photons beyond " + cl.cutoff_nm + " nm", value: mw(jbc), kind: "loss" });
      } else items.push({ label: "Ideal photocurrent × V", value: mw(jid), kind: "total" });
      WF_ORDER.forEach(k => {
        const b = st.bands.filter(x => x.key === k)[0]; if (!b) return;
        items.push({ label: CLA_LABELS[k], value: mw(b.vals[S.idx] / 1000), kind: "loss" });
      });
      items.push({ label: "Terminal power J·V", value: mw(p.j), kind: "result" });
      items.forEach(it => { it.sub = it.value.toFixed(it.value >= 10 ? 2 : 3) + " mW/cm²"; });
      return items;
    };
    const drawWf = () => {
      const items = wfItems(), out = items[items.length - 1].value, first = items[0].value;
      const def = Math.max(0, Math.floor(0.8 * out));
      const lo = S.min != null ? S.min : def;
      ax.inp.value = String(lo);
      register(titleOf(p2), [{ name: "Power at V = " + kept[S.idx].v + " V", xl: "Term", x: items.map(it => it.label), yl: "Power density (mW/cm²)", y: items.map(it => it.value) }]);
      Charts.waterfall(p2, items, { height: 420, abs: true, ymin: lo, ymax: first, ylabel: "power density (mW/cm²)" });
      note2.textContent = "Every bar is a current of the analysis above multiplied by the terminal voltage " + kept[S.idx].v.toFixed(4) + " V (not by the quasi-Fermi-level separation of the FELA), so the bars add up to the terminal power " +
        out.toFixed(3) + " mW/cm². The incident power is " + (li.illumination_power * 1000).toFixed(1) + " mW/cm²; the axis starts at " + lo + " mW/cm² (box above the chart).";
    };
    const redraw = () => { drawStack(); drawWf(); };
    sl.addEventListener("input", () => { S.idx = parseInt(sl.value, 10); redraw(); });
    mppb.addEventListener("click", () => {
      const mpv = li.mpp ? li.mpp[0] : kept[S.idx].v; let best = 0, d = Infinity;
      kept.forEach((p, i) => { const dd = Math.abs(p.v - mpv); if (dd < d) { d = dd; best = i; } });
      S.idx = best; sl.value = best; redraw();
    });
    cb.addEventListener("change", () => { S.incident = cb.checked; drawWf(); });
    const apply = () => {
      const v = parseFloat(ax.inp.value), first = wfItems()[0].value;
      if (!isFinite(v) || v < 0 || v >= first) { ax.msg.textContent = "The lower limit must be a number from 0 up to the first bar (" + first.toFixed(1) + " mW/cm²)."; drawWf(); return; }
      ax.msg.textContent = ""; S.min = v; drawWf();
    };
    ax.inp.addEventListener("change", apply);
    ax.inp.addEventListener("keydown", e => { if (e.key === "Enter") apply(); });
    ax.bt.addEventListener("click", () => { S.min = null; ax.msg.textContent = ""; drawWf(); });
    redraw();
  }

  // what the solver did, in plain words: the Newton stage on the points of each scan, and the options of the numerics
  function runDetails(res) {
    const tl = $("tiles"); let d = $("run-details");
    if (!d) { d = document.createElement("div"); d.id = "run-details"; d.className = "hint"; const db = $("data-bar") || tl; db.parentNode.insertBefore(d, db.nextSibling); }   // under the button row, which stays right under the tiles
    const parts = [], names = { light_iv: "Light I–V", dark_iv: "Dark I–V", pseudo_iv: "Pseudo I–V", suns_voc: "Suns-Voc" };
    Object.keys(names).forEach(k => {
      const nw = res[k] && res[k].newton; if (!nw || !nw.records) return;
      let t = names[k] + ": the Newton stage converged at " + nw.converged + " of " + nw.points + " points";
      if (nw.not_run) t += "; at " + nw.not_run + (nw.not_run === 1 ? " point it was" : " points it was") + " not started, because the first iteration had not met its own stopping rule (such points are solved again from a neighbouring converged point)";
      if (nw.clipped) t += "; at " + nw.clipped + (nw.clipped === 1 ? " point" : " points") + " the excess carrier density was held at zero where the series gave a negative value";
      parts.push(t + ".");
    });
    const nm = res.numerics;
    if (nm && "defect_unknowns" in nm) parts.push("Numerics: " + (nm.outer === "pc3d" ? "PC3D's original solver" : "with the Newton stage") + "; lifetime table in the reference diffusion length " +
      (nm.table_reference ? "on" : "off") + ", in the Auto resolution " + (nm.table_resolution ? "on" : "off") + "; defect carrier densities solved with the rest " + (nm.defect_unknowns ? "on" : "off") + ".");
    const ff = res.light_iv && res.light_iv.fca_follow;
    if (ff) parts.push("Light I–V: the free-carrier absorption of the wafer followed the solved carrier densities; " + ff.solves + " points, " + Math.min.apply(null, ff.passes) + " to " + Math.max.apply(null, ff.passes) +
      " solves each; mean excess density from " + Charts.fmt(ff.dn_min) + " to " + Charts.fmt(ff.dn_max) + " cm⁻³.");
    if (res.tempco && res.tempco.unavailable) parts.push("Temperature coefficients: " + res.tempco.unavailable);
    if (res.tempco && res.tempco.note) parts.push("Temperature coefficients: " + res.tempco.note);
    d.textContent = parts.join(" ");
    d.dataset.help = "How the solver reached these results. A point where the Newton stage did not converge keeps the result of the first iteration, with a warning.";
  }
  function render() {
    const res = A.result;
    $("results-empty").hidden = !!res; $("results-body").hidden = !res;
    A.plots = {};
    if (!res) return;
    const li = res.light_iv, tl = $("tiles"); tl.innerHTML = "";
    if (li) {
      tile(tl, "Efficiency (%)", f3(li.efficiency, 2), "at " + f3(li.illumination_power * 1000, 0) + " mW/cm²");
      tile(tl, "Voc (V)", f3(li.voc, 4), li.voc_mode != null ? "open-circuit solve " + f3(li.voc_mode, 4) + " V" : "");
      tile(tl, "Jsc (mA/cm²)", f3(mA(li.isc), 3));
      tile(tl, "Fill factor (%)", f3(li.ff * 100, 2));
      if (li.mpp) tile(tl, "Maximum power (mW/cm²)", f3(mA(li.mpp[2]) , 3), "at " + f3(li.mpp[0], 4) + " V, " + f3(mA(li.mpp[1]), 3) + " mA/cm²");
      if (!li.converged) tile(tl, "Convergence", "not reached", "see the Run tab");
    }
    if (res.tempco && res.tempco.unavailable) tile(tl, "Temperature coefficients", "not available", "see the note under the tiles");
    else if (res.tempco) {
      const t = res.tempco, rel = k => (t.relative[k] == null ? "" : f3(t.relative[k], 4) + " %/K relative");
      const at = " (" + (t.temperature_c - t.delta) + " to " + (t.temperature_c + t.delta) + " °C)";
      tile(tl, "Voc coefficient (mV/K)", f3(1000 * t.absolute.voc, 4), rel("voc") + at);
      tile(tl, "Jsc coefficient (mA/cm² per K)", f3(1000 * t.absolute.isc, 4), rel("isc"));
      tile(tl, "Fill factor coefficient (% per K)", f3(100 * t.absolute.ff, 4), rel("ff"));
      tile(tl, "Efficiency coefficient (% per K)", f3(t.absolute.efficiency, 4), rel("efficiency"));
    }
    if (res.rs_mpp && res.rs_mpp.rs_mpp != null) tile(tl, "Rs at maximum power (Ω·cm²)", f3(res.rs_mpp.rs_mpp, 4));
    if (res.eqe) tile(tl, "Jsc from EQE (mA/cm²)", f3(mA(res.eqe.total_current), 3), res.eqe.method.toLowerCase() + " method");
    tile(tl, "Run time (s)", f3(res.seconds, 1), (res.info.dimension) + ", harmonics " + res.info.harmonics.join("/"));
    runDetails(res);

    const bar = $("compare-bar"); bar.innerHTML = "";
    const pin = document.createElement("button"); pin.className = "btn"; pin.textContent = "Keep this run for comparison";
    pin.addEventListener("click", () => { pinned.push({ label: A.case.name + " #" + (pinned.length + 1), res: A.result }); render(); });
    bar.appendChild(pin);
    if (pinned.length) {
      const cl = document.createElement("button"); cl.className = "btn"; cl.textContent = "Clear " + pinned.length + " kept run" + (pinned.length > 1 ? "s" : "");
      cl.addEventListener("click", () => { pinned.length = 0; render(); }); bar.appendChild(cl);
    }

    const g = $("result-grid"); g.innerHTML = "";
    const ivs = (key, title, extra) => {
      const cs = curves(res, key); if (!cs.length) return;
      const c = panel(g, title);
      lineChart(c, { series: cs.map(k => ({ name: k.name, x: k.res.points.map(p => p[0]), y: k.res.points.map(p => mA(p[1])), markers: true })).concat(Data.extra(key)), xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", xtight: true, ypad: false, height: 300, ...extra });
    };
    if (res.light_iv) {
      // current density (left axis, solid) and power density (right axis, dashed) share one voltage axis
      const cs = curves(res, "light_iv"), c = panel(g, "Light I–V and power density");
      const ser = [];
      cs.forEach((k, i) => {
        ser.push({ name: k.name + ", J", x: k.res.points.map(p => p[0]), y: k.res.points.map(p => mA(p[1])), markers: true });
        ser.push({ name: k.name + ", P", x: k.res.points.map(p => p[0]), y: k.res.points.map(p => mA(p[2])), markers: false, dash: true, axis: 2, color: Charts.SERIES[(i + 1) % Charts.SERIES.length] });
      });
      lineChart(c, { series: ser.concat(Data.extra("light_iv")), xlabel: "Voltage (V)", ylabel: "Current density J (mA/cm²)", y2label: "Power density P (mW/cm²)", y2lin: true, xtight: true, ypad: false, height: 300, legend: true, legendPos: "bl" });
    }
    if (res.eqe) {
      const c = panel(g, "Quantum efficiency");
      const ser = [];
      curves(res, "eqe").forEach((k, i) => {
        ser.push({ name: k.name + " EQE", x: k.res.lam, y: k.res.eqe, markers: true });
        ser.push({ name: k.name + " IQE", x: k.res.lam, y: k.res.iqe, dash: true });
      });
      lineChart(c, { series: ser.concat(Data.extra("eqe"), Data.extra("iqe")), xlabel: "Wavelength (nm)", ylabel: "Efficiency (%)", ylim: [0, 105], xtight: true, height: 300, legendPos: "bl" });
      if (res.eqe.warning) { const n = document.createElement("div"); n.className = "note warn"; n.textContent = res.eqe.warning; c.parentNode.appendChild(n); }
    }
    if (res.dark_iv) {
      const cs = curves(res, "dark_iv"), c = panel(g, "Dark I–V");
      lineChart(c, { series: cs.map(k => ({ name: k.name, x: k.res.points.filter(p => p[1] > 0).map(p => p[0]), y: k.res.points.filter(p => p[1] > 0).map(p => mA(p[1])), markers: true })).concat(Data.extra("dark_iv")), xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", ylog: true, xtight: true, height: 300 });
    }
    ivs("pseudo_iv", "Pseudo I–V");
    if (res.suns_voc) {
      const cs = curves(res, "suns_voc"), c = panel(g, "Suns-Voc");
      lineChart(c, { series: cs.map(k => ({ name: k.name, x: k.res.points.map(p => p[0]), y: k.res.points.map(p => mA(p[1])), markers: true })).concat(Data.extra("suns_voc")), xlabel: "Open-circuit voltage (V)", ylabel: "Equivalent current density (mA/cm²)", ylog: true, xtight: true, height: 300 });
    }
    if (li && li.fela) renderFela(g, li);
    if (li && li.current_losses) renderCla(g, li);
    if (li && li.map) {
      const m = li.map, c = panel(g, "Excess carrier density at the maximum power point" + (m.plane ? ", " + m.plane : ""));
      register(titleOf(c), m.z_um.map((z, j) => ({ name: "z = " + z + " µm", xl: "x (mm)", x: m.x_mm, yl: "Excess carrier density (cm⁻³)", y: m.values.map(col => col[j]) })));
      const wrap = c; Charts.heatmap(wrap, { values: m.values, x: m.x_mm, z: m.z_um, log: true, xlabel: "x (mm)", zlabel: "depth z (µm), front at the top" });
      const note = document.createElement("div"); note.className = "hint"; note.textContent = "Colour scale: cm⁻³, logarithmic. Drawn to scale in x and stretched in depth where the wafer is thin compared with the width.";
      c.parentNode.appendChild(note);
    }
    if (li && li.fit_gui) FitPanel.render(g, li);
    if (res.qss) {
      const q = res.qss, c = panel(g, "Lifetime from steady-state illumination");
      lineChart(c, { series: [{ name: "effective lifetime", x: q.points.map(p => p.dn_av), y: q.points.map(p => p.tau_eff * 1e6), markers: true }], xlabel: "Average excess carrier density (cm⁻³)", ylabel: "Effective lifetime (µs)", xlog: true, ylog: true, height: 300 });
      const n = document.createElement("div"); n.className = "hint"; n.id = "qss-note";
      n.textContent = q.points.length + " generations from " + fmt(q.gmin) + " to " + fmt(q.gmax) + " cm⁻³ s⁻¹ at open circuit" + (q.skipped.length ? "; " + q.skipped.length + " left out because the solver did not converge" : "") + ".";
      c.parentNode.appendChild(n);
    }
    if (res.lambertian) {                                           // Gate G55
      const L = res.lambertian, n = document.createElement("div"); n.className = "note info"; n.id = "lambertian-note";
      n.textContent = "Lambertian light trapping (refractive index " + L.n + "): photogeneration of this cell " + mA(L.j_gen).toFixed(3) + " mA/cm², with ideal light trapping " + mA(L.j_gen_lambertian).toFixed(3) + " mA/cm²; the loss better light trapping could avoid is " + mA(L.avoidable).toFixed(3) + " mA/cm².";
      g.appendChild(n);
    }
    if (res.reverse) {                                              // Gate G49
      const r = res.reverse, c = panel(g, "Reverse bias" + (r.light ? " under the set illumination" : " in the dark"));
      lineChart(c, { series: [{ name: "J", x: r.points.map(p => p.v), y: r.points.map(p => mA(p.j)), markers: true }], xlabel: "Terminal voltage (V)", ylabel: "Current density (mA/cm²)", height: 300 });
      const n = document.createElement("div"); n.className = "hint"; n.id = "reverse-note";
      // the dark point at 0 V is equilibrium (J = 0); the solver's convergence test is relative and does not pass on it
      const bad = r.points.filter(p => !p.converged && !(!r.light && p.v_contact === 0 && Math.abs(p.j) < 1e-15)).length;
      n.textContent = r.points.length + " contact voltages from " + r.vmin + " V to 0 V; the current is positive in the direction the cell generates, the voltage is the terminal voltage (contact voltage minus J·Rs)." + (bad ? " " + bad + " points did not converge." : "");
      c.parentNode.appendChild(n);
    }
    if (res.rs_mpp) {
      const r = res.rs_mpp, c = panel(g, "Series resistance");
      const ser = [{ name: "Rs(J)", x: r.j.map(mA), y: r.rs, markers: false }];
      if (r.rs_mpp != null) ser.push({ name: "maximum power point", x: [mA(r.j_mpp)], y: [r.rs_mpp], markers: true });
      lineChart(c, { series: ser, xlabel: "Current density (mA/cm²)", ylabel: "Series resistance (Ω·cm²)", height: 300, legend: true, legendPos: "tl" });
      const n = document.createElement("div"); n.className = "hint"; n.id = "rs-mpp-note";
      n.textContent = r.rs_mpp == null ? "The maximum power point lies outside the range of the pseudo I–V." : "At the maximum power point (" + f3(r.v_mpp, 4) + " V, " + f3(mA(r.j_mpp), 3) + " mA/cm²) the series resistance is " + f3(r.rs_mpp, 4) + " Ω·cm².";
      c.parentNode.appendChild(n);
    }
    const tm = res.timings || {};
    const p = document.createElement("div"); p.className = "panel";
    p.innerHTML = "<header><span>Run times</span></header>";
    const t = document.createElement("table"); t.className = "grid";
    Object.keys(tm).forEach(k => { const tr = document.createElement("tr"); tr.innerHTML = "<th class='rowh'></th><td class='n'></td>"; tr.children[0].textContent = k; tr.children[1].textContent = tm[k].toFixed(2) + " s"; t.appendChild(tr); });
    p.appendChild(t); g.appendChild(p);
    Data.renderResiduals(res);
    renderHistory();
    renderExplorer();
  }

  // ------------------------------------------------------------------ picaflor explorer (fields at the maximum power point)
  const fieldsCache = {};
  function renderExplorer() {
    const box = $("explorer-box"), res = A.result; box.innerHTML = "";
    if (!res || !res.light_iv || res.light_iv.mpp_contact_voltage == null) { box.innerHTML = "<p class='hint'>The explorer needs a light I–V run that found the maximum power point.</p>"; return; }
    const key = A.resultKey, v = res.light_iv.mpp_contact_voltage;
    const msg = document.createElement("p"); msg.className = "hint";
    msg.textContent = "Excess carrier density, carrier densities, generation, recombination, electric field and current densities, shown as slices through the device and as profiles against depth. The fields are solved again at the maximum power point (" + f3(v, 4) + " V).";
    box.appendChild(msg);
    const holder = document.createElement("div"); holder.className = "ex-holder";
    if (fieldsCache[key]) return mountFields(holder, fieldsCache[key], box);
    const row = document.createElement("div"); row.className = "row";
    const b = document.createElement("button"); b.className = "btn primary"; b.id = "ex-compute"; b.textContent = "Compute the fields"; b.dataset.help = "Solve the case once more at the maximum power point and keep every field.";
    const st = document.createElement("span"); st.className = "hint"; st.id = "ex-status";
    const cs = document.createElement("span"); cs.className = "hint cost-line"; cs.id = "ex-cost"; cs.dataset.voltage = v;
    row.appendChild(b); row.appendChild(cs); row.appendChild(st); box.appendChild(row);
    const cu = res.info && res.info.currents_unavailable;       // the options of the run's case that remove the current maps (Gate G16)
    if (cu) { const h = document.createElement("div"); h.className = "note warn"; h.id = "ex-currents-hint"; h.textContent = cu.message; box.appendChild(h); }
    box.appendChild(holder);
    b.addEventListener("click", async () => {
      b.disabled = true; st.textContent = "Solving…";
      try {
        const job = (await A.api("POST", "/api/fields", { case: A.resultCase, opts: { voltage: v } })).json();
        const s = await A.pollJob(job, { progress: s => { st.textContent = "Solving… " + s.elapsed.toFixed(1) + " s"; }, error: m => { st.textContent = m; } });
        if (!s) { b.disabled = false; return; }
        if (s.state !== "done") { st.textContent = s.state === "error" ? (typeof s.error === "string" ? s.error : JSON.stringify(s.error)) : "Stopped."; b.disabled = false; return; }
        fieldsCache[key] = s.result; row.remove(); const hh = $("ex-currents-hint"); if (hh) hh.remove(); mountFields(holder, s.result, box);
      } catch (e) { st.textContent = e.message; b.disabled = false; }
    });
  }
  function mountFields(holder, r, box) {
    if (!holder.parentNode) box.appendChild(holder);
    const is3 = r.dimension === "3D", cache = {};
    const grid = { dims: is3 ? 3 : 2, x: r.x_mm, y: is3 ? r.y_mm : null, z: r.z_um, xunit: "mm", zunit: "µm", zfac: 1 / 1000 };
    const shape = r.shape;
    const info = document.createElement("div"); info.className = "hint";
    let t = "Solved at " + f3(r.voltage, 4) + " V on a " + shape.join(" × ") + " grid in " + r.seconds.toFixed(1) + " s.";
    if (r.notes) t += " " + r.notes.join(" ");
    if (r.current_check) {
      const c = r.current_check, m = c.mean_jz.map(x => x * c.sign * 1000), lo = Math.min(...m), hi = Math.max(...m);
      t += " Mean vertical current over each plane: " + f3(lo, 2) + " to " + f3(hi, 2) + " mA/cm² (terminal " + f3(r.j_terminal * 1000, 2) + " mA/cm²).";
    }
    if (r.contact_currents) t += " " + r.contact_currents.text;
    info.textContent = t; info.id = "explorer-info"; holder.appendChild(info);
    if (r.currents_unavailable) { const w = document.createElement("div"); w.className = "note warn"; w.id = "ex-currents-warning"; w.textContent = r.currents_unavailable.message; holder.appendChild(w); }
    const mount = document.createElement("div"); holder.appendChild(mount);
    Explore.mount(mount, { grid, fields: Explore.picaflorFields(r), name: A.safeName() + "_fields", start: { key: "gamma" },
      get: k => cache[k] || (cache[k] = Explore.decode(r.fields[k].data)) });
  }

  // ------------------------------------------------------------------ two runs side by side
  const CMP = new Set();
  function cmpState() { $("cmp-go").disabled = CMP.size !== 2; $("cmp-msg").textContent = CMP.size > 2 ? "Tick only two runs." : ""; }
  const show = v => (v == null ? "–" : Array.isArray(v) ? JSON.stringify(v) : typeof v === "number" ? Charts.fmt(v) : String(v));
  async function compareRuns() {
    const [a, b] = [...CMP];
    let r;
    try { r = (await A.api("GET", "/api/compare/" + a + "/" + b)).json(); if (r.error) throw new Error(r.error); }
    catch (e) { $("cmp-msg").textContent = e.message; return; }
    $("compare").hidden = false;
    $("cmp-head").textContent = "A: " + r.a.name + " (" + (r.a.time || "") + ");  B: " + r.b.name + " (" + (r.b.time || "") + "). "
      + r.inputs.length + " of " + r.inputs_compared + " inputs differ.";
    const tt = document.createElement("table"); tt.className = "grid"; tt.id = "cmp-tile-table";
    tt.innerHTML = "<tr><th>Quantity</th><th>A</th><th>B</th><th>B − A</th></tr>";
    r.tiles.forEach(x => { const tr = document.createElement("tr"); tr.dataset.key = x.key;
      [x.label, show(x.a), show(x.b), show(x.difference)].forEach((v, i) => { const td = document.createElement("td"); td.className = i ? "n" : ""; td.textContent = v; tr.appendChild(td); });
      tt.appendChild(tr); });
    $("cmp-tiles").innerHTML = ""; $("cmp-tiles").appendChild(tt);
    const it = document.createElement("table"); it.className = "grid"; it.id = "cmp-input-table";
    it.innerHTML = "<tr><th>Input</th><th>A</th><th>B</th></tr>";
    r.inputs.forEach(x => { const tr = document.createElement("tr"); tr.className = "changed"; tr.dataset.path = x.path;
      [x.path, show(x.a), show(x.b)].forEach(v => { const td = document.createElement("td"); td.textContent = v; tr.appendChild(td); }); it.appendChild(tr); });
    if (!r.inputs.length) it.innerHTML += "<tr><td colspan='3'>No input differs.</td></tr>";
    $("cmp-inputs").innerHTML = ""; $("cmp-inputs").appendChild(it);
    const g = $("cmp-grid"); g.innerHTML = "";
    const S = Charts.SERIES, TITLE = { light_iv: "Light I–V", dark_iv: "Dark I–V", pseudo_iv: "Pseudo I–V", suns_voc: "Suns-Voc" };
    Object.entries(r.curves).forEach(([k, c]) => {
      const p = document.createElement("div"); p.className = "panel"; p.innerHTML = "<header><span></span></header>"; p.querySelector("span").textContent = TITLE[k] + ", A and B";
      const ch = document.createElement("div"); ch.className = "chart"; p.appendChild(ch); g.appendChild(p);
      const dark = k === "dark_iv", ser = [];
      [["A", c.a, S[0]], ["B", c.b, S[1]]].forEach(([nm, pts, col]) => { if (pts) ser.push({ name: nm, x: pts.map(q => q[0]), y: pts.map(q => dark ? Math.abs(q[1]) * 1000 : q[1] * 1000), color: col, markers: false, dash: nm === "B" }); });
      Charts.line(ch, { series: ser, xlabel: "Voltage (V)", ylabel: (dark ? "|Current density|" : "Current density") + " (mA/cm²)", ylog: dark, height: 300, legend: true, legendPos: "bl" });
    });
  }

  async function renderHistory() {
    const host = $("history");
    try {
      const h = (await A.api("GET", "/api/runs")).json().runs.filter(r => r.kind === "run");
      host.innerHTML = "";
      const t = document.createElement("table"); t.className = "grid";
      t.innerHTML = "<tr><th></th><th>When</th><th>Case</th><th>Voc (V)</th><th>Jsc (mA/cm²)</th><th>FF (%)</th><th>Eff (%)</th><th>Time (s)</th></tr>";
      h.slice(0, 20).forEach(r => {
        const tr = document.createElement("tr"); tr.className = "runrow";
        const tc = document.createElement("td"); const cb = document.createElement("input"); cb.type = "checkbox"; cb.className = "cmp-pick"; cb.value = r.key;
        cb.checked = CMP.has(r.key); cb.title = "Tick two runs to compare them";
        cb.addEventListener("click", ev => { ev.stopPropagation(); if (cb.checked) CMP.add(r.key); else CMP.delete(r.key); cmpState(); });
        tc.appendChild(cb); tr.appendChild(tc);
        const vals = [r.time, r.name, f3(r.voc, 4), r.isc == null ? "–" : f3(mA(r.isc), 3), r.ff == null ? "–" : f3(r.ff * 100, 2), f3(r.efficiency, 2), f3(r.seconds, 1)];
        vals.forEach((v, i) => { const td = document.createElement("td"); td.className = i > 1 ? "n" : ""; td.textContent = v; tr.appendChild(td); });
        if (r.key === A.resultKey) tr.style.fontWeight = "600";
        tr.addEventListener("click", () => A.openRun(r.key)); t.appendChild(tr);
      });
      host.appendChild(t);
    } catch (e) { host.textContent = ""; }
  }

  function resultsCSV() {
    const res = A.result; if (!res) return "";
    const L = ["# " + A.case.name + "; picaflor " + res.picaflor_version];
    ["light_iv", "dark_iv", "pseudo_iv", "suns_voc"].forEach(k => {
      if (!res[k]) return;
      L.push("", "# " + res[k].kind, "voltage_V,current_density_A_per_cm2,power_density_W_per_cm2");
      res[k].points.forEach(p => L.push(p.join(",")));
    });
    if (res.eqe) { L.push("", "# Quantum efficiency", "wavelength_nm,EQE,IQE"); res.eqe.lam.forEach((l, i) => L.push([l, res.eqe.eqe[i], res.eqe.iqe[i]].join(","))); }
    if (res.qss) { L.push("", "# Lifetime from steady-state illumination", "generation_cm-3_s-1,average_excess_density_cm-3,effective_lifetime_s,open_circuit_voltage_V"); res.qss.points.forEach(p => L.push([p.g, p.dn_av, p.tau_eff, p.voc].join(","))); }
    if (res.tempco) { L.push("", "# Temperature coefficients (per K)", "quantity,absolute,relative_percent"); ["voc", "isc", "ff", "efficiency"].forEach(k => L.push([k, res.tempco.absolute[k], res.tempco.relative[k]].join(","))); }
    if (res.lambertian) L.push("", "# Lambertian light trapping, refractive index " + res.lambertian.n, "J_gen_A_per_cm2,J_gen_lambertian_A_per_cm2,avoidable_A_per_cm2", [res.lambertian.j_gen, res.lambertian.j_gen_lambertian, res.lambertian.avoidable].join(","));
    if (res.reverse) { L.push("", "# Reverse bias" + (res.reverse.light ? " (light)" : " (dark)"), "contact_voltage_V,terminal_voltage_V,current_density_A_per_cm2"); res.reverse.points.forEach(p => L.push([p.v_contact, p.v, p.j].join(","))); }
    if (res.rs_mpp) { L.push("", "# Series resistance", "current_density_A_per_cm2,series_resistance_ohm_cm2"); res.rs_mpp.j.forEach((j, i) => L.push([j, res.rs_mpp.rs[i]].join(","))); L.push("rs_at_maximum_power_ohm_cm2," + res.rs_mpp.rs_mpp); }
    return L.join("\n") + "\n";
  }

  // ------------------------------------------------------------------ sweep
  const SWEEP = [
    ["device.tau_n", "Electron lifetime τn (unit as set in Bulk)"], ["device.tau_p", "Hole lifetime τp (unit as set in Bulk)"],
    ["device.height_um", "Wafer thickness (µm)"], ["device.width_mm", "Cell width (mm)"], ["device.doping_abs", "Doping (cm⁻³)"],
    ["device.series_r", "Series resistance (Ω·cm²)"], ["device.temperature_c", "Temperature of the solve (°C)"],
    ["front.columns.0.contact", "Front column 1 contact resistivity (mΩ·cm²)"], ["front.columns.0.jo1", "Front column 1 J01 (fA/cm²)"],
    ["front.columns.1.jo1", "Front column 2 J01 (fA/cm²)"], ["front.columns.1.sheet_rho", "Front column 2 sheet resistance (Ω/sq)"],
    ["rear.columns.0.contact", "Rear column 1 contact resistivity (mΩ·cm²)"], ["rear.columns.0.jo1", "Rear column 1 J01 (fA/cm²)"],
    ["rear.columns.1.jo1", "Rear column 2 J01 (fA/cm²)"], ["illumination.front_suns", "Front illumination (suns)"],
  ];
  const LAYOUT_SWEEP = {
    pitch_mm: "Pitch (mm)", emitter_fraction: "Emitter fraction", gap_um: "Gap (µm)", contact_um: "Contact width (µm)",
    halo_um: "Halo width (µm)", radius_um: "Contact radius (µm)", jo1_front: "J01 front (fA/cm²)", jo1_emitter: "J01 emitter (fA/cm²)",
    jo1_bsf: "J01 BSF (fA/cm²)", jo1_gap: "J01 gap (fA/cm²)", jo1_contact: "J01 under contacts (fA/cm²)", jo1_halo: "J01 halo (fA/cm²)",
  };
  // the inputs of the bulk extras, the optical model, the light shapes and the edge zone, offered when the case uses them
  const DEFECT_NAMES = { point: "Point defect", line: "Line defect", plane: "Plane defect" };
  const DEFECT_UNITS = { point: "A", line: "A/cm", plane: "A/cm²" };
  function featureSweeps(c) {
    const out = [];
    const df = c.defects || {};
    ["point", "line", "plane"].forEach(k => {
      const d = df[k]; if (!d || !d.on) return;
      const n = DEFECT_NAMES[k];
      out.push(["defects." + k + ".io", n + ": saturation current (" + DEFECT_UNITS[k] + ")"], ["defects." + k + ".n", n + ": ideality factor"],
        ["defects." + k + ".x", n + ": position along x (% of the width)"], ["defects." + k + ".y", n + ": position along y (% of the length)"],
        ["defects." + k + ".z", n + ": position in depth (% of the thickness)"]);
    });
    const ls = c.light_shape || {};
    ["front", "rear"].forEach(side => {
      const sh = ls[side]; if (!sh || sh.shape === "Uniform") return;
      const F = side === "front" ? "Front" : "Rear";
      if (sh.shape === "Point") out.push(["light_shape." + side + ".point_diameter", F + " light spot: diameter (mm)"], ["light_shape." + side + ".point_x", F + " light spot: position along x (%)"],
        ["light_shape." + side + ".point_y", F + " light spot: position along y (%)"], ["light_shape." + side + ".point_z", F + " light spot: depth (%)"]);
      else out.push(["light_shape." + side + ".line_width", F + " light line: width (mm)"], ["light_shape." + side + ".line_peak", F + " light line: position (%)"]);
    });
    const om = c.optics_model || {};
    if (om.mode === "textz") {
      const t = om.textz || {};
      if (!(t.t_ext_table || []).length) out.push(["optics_model.textz.t_ext", "Text-Z: external transmission"]);
      if ((t.model === "green" || t.model === "4n2") && !(t.n_table || []).length) out.push(["optics_model.textz.n", "Text-Z: refractive index n"]);
      if (t.model === "mcintosh") out.push(["optics_model.textz.z0", "Text-Z: Z at weak absorption (Z0)"], ["optics_model.textz.zinf", "Text-Z: Z at strong absorption (Z∞)"], ["optics_model.textz.zp", "Text-Z: transition (Zp)"]);
      if (t.model === "basore") ["rf1", "rfn", "rb1", "rbn"].forEach(k => out.push(["optics_model.textz.basore." + k, "Text-Z: " + { rf1: "front reflectance, first pass", rfn: "front reflectance, later passes", rb1: "rear reflectance, first pass", rbn: "rear reflectance, later passes" }[k]]));
      out.push(["optics_model.textz.theta1_deg", "Text-Z: angle of the first pass (°)"]);
    }
    if (om.mode === "profile") out.push(["scale.profile_g", "Generation profile: factor on the generation"]);
    if (((c.physics || {}).bulk_tau_table || []).length) out.push(["scale.bulk_tau", "Bulk lifetime table: factor on the lifetimes"]);
    // temperature models and free-carrier absorption, when the case uses them (Gate G48)
    const ph = c.physics || {}, tOn = !!(c.temperature && c.temperature.on);
    if (ph.ni_model && ph.ni_model !== "input") out.push(["physics.ni_300", "ni fixed at 300 K (cm⁻³)"]);
    if (ph.srh_tau_law && ph.srh_tau_law !== "none") out.push(["physics.srh_tau_coeff", "Coefficient c of the lifetime law"]);
    if (tOn) out.push(["physics.skin_gamma", "Extra exponent γ of J01"], ["physics.skin_ea", "Extra activation energy of J01 (eV)"]);
    (ph.srh_defects || []).forEach((r, i) => out.push(["physics.srh_defects." + i + ".1", "Metal impurity " + r[0] + ": density (cm⁻³)"]));
    const fc = c.fca || {};
    if (fc.model && fc.model !== "none") [["front", "Front"], ["rear", "Rear"]].forEach(([side, S]) => {
      const r = fc[side] || {};
      if (r.mode === "sheet") out.push(["fca." + side + ".ne", "Free carriers, " + side + " region: electrons (cm⁻²)"], ["fca." + side + ".nh", "Free carriers, " + side + " region: holes (cm⁻²)"]);
      if (r.mode === "profile" && (r.profile || []).length) out.push(["scale.fca_" + side, "Free carriers, " + side + " region: factor on the profile's densities"]);
      (fc[side + "_by_sheet"] || []).forEach((row, i) => {
        const pre = "fca." + side + "_by_sheet." + i + ".", lab = "Free carriers, " + side + " regions of " + row[0] + " Ω/sq: ";
        out.push([pre + "1", lab + "electrons (cm⁻²)"], [pre + "2", lab + "holes (cm⁻²)"]);
      });
    });
    const z = (c.edge_cell || {}).zone;
    if (z && z.on && (c.full_cell || {}).edge_law === "table") {
      [["front", "front"], ["rear", "rear"]].forEach(([side, nm]) => (z[side] || []).forEach((col, i) => {
        const pre = "edge_cell.zone." + side + "." + i + ".", lab = "Edge zone, " + nm + " column " + (i + 1) + ": ";
        out.push([pre + "width", lab + "width (" + col.unit + ")"], [pre + "j01", lab + "J01 (fA/cm²)"], [pre + "sheet", lab + "sheet resistance (Ω/sq)"],
          [pre + "contact", lab + "contact resistivity (mΩ·cm²)"], [pre + "j02", lab + "J02 (nA/cm²)"], [pre + "gsh", lab + "Gsh (mS/cm²)"]);
        if (side === "front") out.push([pre + "transmission", lab + "transmission"]);
      }));
      if (z.tau_us != null && z.tau_us !== "") out.push(["edge_cell.zone.tau_us", "Edge zone: lifetime (µs)"]);
    }
    return out;
  }
  // the Perovskite tab's inputs, when the case has a perovskite cell (Gate G58; the server's list: pvk_sweep.PATH)
  const PVK_LAYER = [["thickness", "thickness (nm)"], ["eps", "relative permittivity"], ["ec", "conduction band edge (eV)"], ["ev", "valence band edge (eV)"],
                     ["nc", "conduction band density of states (cm⁻³)"], ["nv", "valence band density of states (cm⁻³)"]];
  function pvkSweeps(c) {
    const p = c.perovskite; if (!p || typeof p !== "object") return [];
    const P = "Perovskite: ", out = [["perovskite.temperature", P + "temperature (K)"], ["perovskite.series_r", P + "series resistance (Ω·cm²)"]];
    if (p.light === "beer") out.push(["perovskite.flux", P + "photon flux (cm⁻² s⁻¹)"], ["perovskite.alpha", P + "absorption coefficient (cm⁻¹)"]);
    PVK_LAYER.concat([["mu_n", "electron mobility (cm²/V s)"], ["mu_p", "hole mobility (cm²/V s)"], ["vacancies", "vacancy density (cm⁻³)"], ["mu_vacancy", "vacancy mobility (cm²/V s)"],
      ["ceiling", "largest vacancy density (cm⁻³)"], ["tau_n", "electron lifetime (s)"], ["tau_p", "hole lifetime (s)"], ["radiative", "radiative coefficient (cm³/s)"]])
      .forEach(([k, l]) => out.push(["perovskite.absorber." + k, P + "perovskite layer, " + l]));
    if (p.absorber && p.absorber.ion2 && p.absorber.ion2 !== "off")
      [["ion2_density", "second species' density (cm⁻³)"], ["ion2_mu", "second species' mobility (cm²/V s)"], ["ion2_ceiling", "second species' largest density (cm⁻³)"]]
        .forEach(([k, l]) => out.push(["perovskite.absorber." + k, P + "perovskite layer, " + l]));
    [["etl", "ETL"], ["htl", "HTL"]].forEach(([sd, who]) => {
      PVK_LAYER.concat([["doping", "doping (cm⁻³)"], ["mu_major", "majority-carrier mobility (cm²/V s)"], ["mu_minor", "minority-carrier mobility (cm²/V s)"],
        ["radiative", "radiative coefficient (cm³/s)"], ["lifetime", "lifetime (s)"]]).forEach(([k, l]) => out.push(["perovskite." + sd + "." + k, P + who + ", " + l]));
      out.push(["perovskite." + sd + "_vn", P + who + " interface, electron velocity (cm/s)"], ["perovskite." + sd + "_vp", P + who + " interface, hole velocity (cm/s)"]);
      if (p[sd + "_barrier"] !== "" && p[sd + "_barrier"] != null) out.push(["perovskite." + sd + "_barrier", P + who + " contact barrier (eV)"]);
      out.push(["perovskite." + sd + "_qf", P + who + " interface, fixed charge (cm⁻²)"]);
      if (p[sd + "_ic"]) {
        out.push(p[sd + "_ic_form"] === "linear" ? ["perovskite." + sd + "_ic_beta", P + who + " interface, slope β of the ions' law"] : ["perovskite." + sd + "_ic_gamma", P + who + " interface, exponent γ of the ions' law"]);
        ["v_min", "v_max"].forEach(b => { if (p[sd + "_ic_" + b] !== "" && p[sd + "_ic_" + b] != null) out.push(["perovskite." + sd + "_ic_" + b, P + who + " interface, " + (b === "v_min" ? "lowest" : "highest") + " velocity (cm/s)"]); });
      }
    });
    return out;
  }
  function sweepList() {
    const c = A.case;
    if (c) return sweepListSi(c).concat(pvkSweeps(c));
    return SWEEP;
  }
  function sweepListSi(c) {
    if (c && c.layout && c.layout.params) {
      const own = Object.keys(c.layout.params).map(k => ["layout.params." + k, LAYOUT_SWEEP[k] || k]);
      return own.concat(SWEEP.filter(s => /^device\.(tau|height|doping|series)/.test(s[0]) || s[0].startsWith("illumination"))).concat(c ? featureSweeps(c) : []);
    }
    return SWEEP.concat(featureSweeps(c));
  }
  const sweepValue = p => (p.startsWith("scale.") ? 1 : (/^physics\.(ni_300|srh_tau_coeff|skin_gamma|skin_ea)$/.test(p) ? +(A.getp(p) || 0) : +A.getp(p)));
  A.sweepList = sweepList;
  let sw = { job: null, points: [], param: null };

  function swInit() {
    const f = $("sweep-form"); f.innerHTML = "";
    const sel = document.createElement("select"); sel.id = "sw-param";
    sweepList().forEach(([p, l]) => { const o = document.createElement("option"); o.value = p; o.textContent = l; sel.appendChild(o); });
    A.field(f, "Input to vary", sel, "", "The input changed from point to point. Inputs of the bulk extras, the optical model, the light shapes and the edge zone appear when the case uses them; a table is varied through one factor. For an input of the edge zone every point is a run of the Full cell tab, and the plots show the whole cell. For an input of the perovskite cell (\"Perovskite: …\") every point is the Perovskite tab's stabilised curve, and the first plot shows the maximum power.");
    const mk = (id, label, val) => { const i = document.createElement("input"); i.type = "text"; i.id = id; i.value = val; A.field(f, label, i); return i; };
    mk("sw-from", "From", ""); mk("sw-to", "To", ""); mk("sw-n", "Points", "7");
    const sc = document.createElement("select"); sc.id = "sw-scale"; ["Linear", "Logarithmic"].forEach(x => { const o = document.createElement("option"); o.textContent = x; sc.appendChild(o); });
    A.field(f, "Spacing", sc);
    const fill = () => { const v = +A.getp(sel.value); if (isFinite(v) && v !== 0) { $("sw-from").value = fmt(v / 2).replace(/[^\d.eE+-]/g, "") || String(v / 2); $("sw-to").value = String(v * 2); sc.value = "Logarithmic"; } };
    sel.addEventListener("change", () => { fillRange(); });
    function fillRange() { const v = sweepValue(sel.value); if (!isFinite(v)) return; const lo = v === 0 ? 0 : v / 3, hi = v === 0 ? 1 : v * 3; $("sw-from").value = String(+lo.toPrecision(3)); $("sw-to").value = String(+hi.toPrecision(3)); sc.value = v > 0 && hi / lo >= 10 ? "Logarithmic" : "Linear"; }
    fillRange(); A.on("reset", fillRange);
    const refresh = () => { const cur = sel.value; sel.innerHTML = ""; sweepList().forEach(([p, l]) => { const o = document.createElement("option"); o.value = p; o.textContent = l; sel.appendChild(o); }); if (sweepList().some(s => s[0] === cur)) sel.value = cur; else fillRange(); };
    A.on("case", () => { refresh(); fillRange(); });
    A.on("tab", n => { if (n === "sweep") refresh(); });               // a feature switched on in another tab adds its inputs
  }
  function swValues() {
    const a = parseFloat($("sw-from").value.replace(",", ".")), b = parseFloat($("sw-to").value.replace(",", ".")), n = parseInt($("sw-n").value, 10);
    if (!isFinite(a) || !isFinite(b) || !(n >= 2 && n <= 40)) throw new Error("Give a start and an end value, and between 2 and 40 points.");
    const log = $("sw-scale").value === "Logarithmic";
    if (log && (a <= 0 || b <= 0)) throw new Error("A logarithmic range needs positive values.");
    const out = []; for (let i = 0; i < n; i++) { const t = i / (n - 1); out.push(log ? a * Math.pow(b / a, t) : a + (b - a) * t); }
    return out;
  }
  function swDraw() {
    const g = $("sw-plots"); g.innerHTML = "";
    if (!sw.points.length) return;
    const label = (sweepList().find(s => s[0] === sw.param) || SWEEP.find(s => s[0] === sw.param) || [0, sw.param])[1] + (sw.points[0] && sw.points[0].whole_cell ? " (whole cell)" : "");
    const xs = sw.points.map(p => p.x), log = xs.every(v => v > 0) && xs[xs.length - 1] / xs[0] > 20;
    const first = sw.points[0] && sw.points[0].perovskite ? ["pmax", "Maximum power (mW/cm²)", 1000] : ["efficiency", "Efficiency (%)", 1];   // Gate G58: the perovskite cell has no efficiency
    [first, ["voc", "Voc (V)", 1], ["isc", "Jsc (mA/cm²)", 1000], ["ff", "Fill factor (%)", 100]].forEach(([k, yl, s]) => {
      const c = panel(g, yl.replace(/ \(.*/, ""));
      Charts.line(c, { series: [{ name: yl, x: xs, y: sw.points.map(p => p[k] == null ? null : p[k] * s), markers: true }], xlabel: label, ylabel: yl, xlog: log, xtight: true, height: 270, legend: false });
    });
  }
  A.sweepRequest = function () { return { param: $("sw-param").value, values: swValues() }; };
  async function swRun() {
    let vals; $("sw-status").textContent = "";
    try { vals = swValues(); } catch (e) { $("sw-status").textContent = e.message; return; }
    if (A.job) return;
    sw.param = $("sw-param").value; sw.points = [];
    let job;
    try { job = (await A.api("POST", "/api/sweep", { case: A.case, param: sw.param, values: vals })).json(); } catch (e) { $("sw-status").textContent = e.message; return; }
    A.job = job; sw.job = job; $("sw-run").hidden = true; $("sw-cancel").hidden = false; $("btn-run").disabled = true;
    const s = await A.pollJob(job, { progress: s => { sw.points = s.points || []; $("sw-status").textContent = "Running… " + sw.points.length + " of " + vals.length + " points, " + s.elapsed.toFixed(1) + " s"; swDraw(); }, error: m => { $("sw-status").textContent = m; } });
    A.job = null; sw.job = null; $("sw-run").hidden = false; $("sw-cancel").hidden = true; $("btn-run").disabled = false;
    if (!s) return;
    if (s.state === "error") { $("sw-status").textContent = typeof s.error === "object" && s.error ? s.error.message : s.error; return; }
    if (s.state === "cancelled") { $("sw-status").textContent = "Cancelled after " + sw.points.length + " points."; $("sw-csv").disabled = !sw.points.length; return; }
    sw.points = s.result.points; $("sw-status").textContent = "Done in " + s.elapsed.toFixed(1) + " s."; $("sw-csv").disabled = false; swDraw(); A.loadHistory();
  }

  // ------------------------------------------------------------------ export
  async function exportText(url, name, type, preview) {
    try {
      const r = await A.api("POST", url, { case: A.case });
      if (preview) $("script-preview").textContent = r.text;
      A.download(name, r.text, type);
    } catch (e) { alert(e.message); }
  }

  A.on("ready", () => {
    swInit();
    $("sw-run").addEventListener("click", swRun);
    $("sw-cancel").addEventListener("click", async () => { if (sw.job) { try { await A.api("POST", `/api/jobs/${sw.job.id}/cancel`, {}); } catch (e) { /* done */ } } });
    $("sw-csv").addEventListener("click", () => {
      const L = [sw.param + ",voc_V,jsc_A_per_cm2,ff,efficiency_percent,converged"];
      sw.points.forEach(p => L.push([p.x, p.voc, p.isc, p.ff, p.efficiency, p.converged].join(",")));
      A.download(A.safeName() + "_sweep.csv", L.join("\n") + "\n", "text/csv");
    });
    const saveCase = () => A.download(A.safeName() + ".json", JSON.stringify(A.case, null, 1), "application/json");
    $("ex-case").addEventListener("click", saveCase);
    $("btn-save").addEventListener("click", saveCase);
    $("ex-python").addEventListener("click", () => exportText("/api/export/python", A.safeName() + ".py", "text/x-python", true));
    $("ex-pc3d").addEventListener("click", () => exportText("/api/export/pc3d", A.safeName() + "_pc3d.txt", "text/plain", false));
    $("btn-csv").addEventListener("click", () => { if (!A.result) return; A.download(A.safeName() + "_plots.csv", plotsCSV(), "text/csv;charset=utf-8"); });
    $("cmp-go").addEventListener("click", compareRuns);
    $("ex-report").addEventListener("click", async () => {
      if (!A.result || !A.resultKey) { alert("There are no results yet."); return; }
      try { const r = await A.api("GET", "/api/report/" + A.resultKey); A.download(A.safeName() + "_report.html", r.text, "text/html"); }
      catch (e) { alert(e.message); }
    });
    $("ex-csv").addEventListener("click", () => { if (!A.result) { alert("There are no results yet."); return; } A.download(A.safeName() + "_results.csv", resultsCSV(), "text/csv"); });
  });
  A.on("result", render);
  A.on("imports", () => { if (A.result) render(); });
  window.Results = { fitSeries, panel, tile, line: lineChart, plotsCSV, resultsCSV, jAtZero, mA };
  A.on("reset", () => { A.result = null; render(); });
  A.on("theme", () => { if (A.result) render(); });
  A.on("resize", () => { if (A.result && $("tab-results").classList.contains("active")) render(); swDraw(); });
  A.on("tab", n => { if (n === "results") render(); if (n === "sweep") swDraw(); });
})();

/* Hand-built SVG charts in the figure style of the project: Arial, black frame on all four sides, inward ticks on
   every side, Tableau colours, gist_earth for maps. No library, works offline. */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const SERIES = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"];
  const EARTH = ["#000000", "#0b1575", "#153978", "#20597b", "#2b737e", "#348576", "#3b8e62", "#43974f", "#5ea04b",
                 "#7fa853", "#99af58", "#b4b65d", "#bdab62", "#c8a779", "#dab7a0", "#ecd3ce", "#fdfbfb"];

  function el(tag, attrs, text) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function ink() { return getComputedStyle(document.body).getPropertyValue("--chart-ink").trim() || "#000"; }
  function bg() { return getComputedStyle(document.body).getPropertyValue("--chart-bg").trim() || "#fff"; }

  function fmt(v) {
    if (v === 0) return "0";
    const a = Math.abs(v);
    if (a >= 1e5 || a < 1e-3) {
      const [m, e] = v.toExponential(2).split("e");
      const mm = String(parseFloat(m));
      return (mm === "1" ? "" : mm + "×") + "10" + sup(parseInt(e, 10));
    }
    return String(parseFloat(v.toPrecision(4)));
  }
  function sup(n) {
    const map = { "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹" };
    return String(n).split("").map(c => map[c] || c).join("");
  }

  function niceStep(range, n) {
    const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
  }
  function linTicks(lo, hi, n) {
    if (!(hi > lo)) { hi = lo + 1; }
    const s = niceStep(hi - lo, n || 6);
    const a = Math.ceil(lo / s - 1e-9) * s, major = [], minor = [];
    for (let v = a; v <= hi + s * 1e-9; v += s) major.push(Math.abs(v) < s * 1e-9 ? 0 : v);
    const sm = s / (String(s / Math.pow(10, Math.floor(Math.log10(s))))[0] === "2" ? 4 : 5);
    for (let v = Math.ceil(lo / sm - 1e-9) * sm; v <= hi + sm * 1e-9; v += sm) minor.push(v);
    return { major, minor };
  }
  function logTicks(lo, hi) {
    const major = [], minor = [];
    for (let d = Math.floor(Math.log10(lo)); d <= Math.ceil(Math.log10(hi)); d++) {
      const v = Math.pow(10, d);
      if (v >= lo * 0.999 && v <= hi * 1.001) major.push(v);
      for (let k = 2; k < 10; k++) { const m = k * v; if (m >= lo && m <= hi) minor.push(m); }
    }
    return { major, minor };
  }

  function extent(series, key, log) {
    let lo = Infinity, hi = -Infinity;
    series.forEach(s => (s[key] || []).forEach(v => {
      if (v === null || !isFinite(v) || (log && v <= 0)) return;
      if (v < lo) lo = v; if (v > hi) hi = v;
    }));
    if (!isFinite(lo)) { lo = log ? 1 : 0; hi = log ? 10 : 1; }
    if (lo === hi) { if (log) { lo /= 2; hi *= 2; } else { lo -= 0.5; hi += 0.5; } }
    return [lo, hi];
  }

  /* opts: series[{name,x,y,color,dash,markers,width}], xlabel, ylabel, xlog, ylog, xlim, ylim, height, title,
     vlines[{x,label}], legend (default true) */
  function lineImpl(host, opts) {
    host.innerHTML = "";
    const W = Math.max(320, host.clientWidth || 520), H = opts.height || 300;
    const hasY2 = (opts.series || []).some(s => s.axis === 2 && s.x && s.x.length);
    const m = { l: 74, r: hasY2 ? 92 : 16, t: opts.title ? 28 : 14, b: 52 };
    let iw = W - m.l - m.r; const ih = H - m.t - m.b;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: "img", "font-family": "Arial, Liberation Sans, sans-serif" });
    const K = ink();
    svg.appendChild(el("rect", { x: 0, y: 0, width: W, height: H, fill: bg() }));
    const series = (opts.series || []).filter(s => s.x && s.x.length);
    const s1 = series.filter(s => s.axis !== 2), s2 = series.filter(s => s.axis === 2);
    let [x0, x1] = opts.xlim || extent(series, "x", opts.xlog);
    let [y0, y1] = opts.ylim || extent(s1, "y", opts.ylog);
    let [b0, b1] = opts.y2lim || extent(s2, "y", !opts.y2lin);
    if (hasY2 && opts.y2lin) { if (!opts.y2lim) { b0 = Math.min(0, b0); b1 = b1 + (b1 - b0) * 0.05; } }
    else if (hasY2) { b0 = Math.pow(10, Math.floor(Math.log10(b0))); b1 = Math.pow(10, Math.ceil(Math.log10(b1))); }
    if (!opts.ylim) {
      if (opts.ylog) { y0 = Math.pow(10, Math.floor(Math.log10(y0))); y1 = Math.pow(10, Math.ceil(Math.log10(y1))); }
      else { const pad = (y1 - y0) * 0.05; if (y0 !== 0 || opts.ypad) y0 -= (y0 < 0 || opts.ypad) ? pad : 0; y1 += pad; }
    }
    if (!opts.xlim && !opts.xlog) { const pad = (x1 - x0) * 0.02; if (!opts.xtight) { x0 -= x0 < 0 ? pad : 0; } x1 += pad * (opts.xtight ? 0 : 1); }
    if (opts.xlog) { x0 = Math.pow(10, Math.floor(Math.log10(x0))); x1 = Math.pow(10, Math.ceil(Math.log10(x1))); }
    { const tk = opts.ylog ? logTicks(y0, y1) : linTicks(y0, y1, Math.max(3, Math.round(ih / 50))); const L = Math.max(...tk.major.map(v => fmt(v).length)); m.l = Math.max(74, 30 + 7 * L);
      if (hasY2) { const t2e = opts.y2lin ? linTicks(b0, b1, Math.max(3, Math.round(ih / 50))) : logTicks(b0, b1); const L2 = Math.max(...t2e.major.map(v => fmt(v).length)); m.r = 8 + 7 * L2 + 30; m.y2x = 8 + 7 * L2 + 16; }
      iw = W - m.l - m.r; }
    const fx = v => m.l + (opts.xlog ? (Math.log10(v) - Math.log10(x0)) / (Math.log10(x1) - Math.log10(x0)) : (v - x0) / (x1 - x0)) * iw;
    const fy = v => m.t + ih - (opts.ylog ? (Math.log10(v) - Math.log10(y0)) / (Math.log10(y1) - Math.log10(y0)) : (v - y0) / (y1 - y0)) * ih;
    const fy2 = opts.y2lin ? (v => m.t + ih - (v - b0) / (b1 - b0) * ih) : (v => m.t + ih - (Math.log10(v) - Math.log10(b0)) / (Math.log10(b1) - Math.log10(b0)) * ih);
    const tx = opts.xlog ? logTicks(x0, x1) : linTicks(x0, x1, Math.max(3, Math.round(iw / 90)));
    const ty = opts.ylog ? logTicks(y0, y1) : linTicks(y0, y1, Math.max(3, Math.round(ih / 50)));
    // the axes as drawn, for reading the markers back (tests) and nothing else
    Object.entries({ "data-x0": x0, "data-x1": x1, "data-px0": m.l, "data-px1": m.l + iw, "data-xlog": opts.xlog ? 1 : 0, "data-y0": y0, "data-y1": y1,
      "data-py0": m.t + ih, "data-py1": m.t, "data-ylog": opts.ylog ? 1 : 0, "data-b0": hasY2 ? b0 : "", "data-b1": hasY2 ? b1 : "", "data-y2lin": opts.y2lin ? 1 : 0 })
      .forEach(([k, v]) => svg.setAttribute(k, v));
    const g = el("g", { stroke: K, "stroke-width": 1, fill: "none" });
    g.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih }));
    const tick = (x1_, y1_, x2_, y2_) => g.appendChild(el("line", { x1: x1_, y1: y1_, x2: x2_, y2: y2_ }));
    tx.major.forEach(v => { const x = fx(v); if (x < m.l - 0.5 || x > m.l + iw + 0.5) return; tick(x, m.t + ih, x, m.t + ih - 6); tick(x, m.t, x, m.t + 6); });
    tx.minor.forEach(v => { const x = fx(v); if (x < m.l || x > m.l + iw) return; tick(x, m.t + ih, x, m.t + ih - 3); tick(x, m.t, x, m.t + 3); });
    ty.major.forEach(v => { const y = fy(v); if (y < m.t - 0.5 || y > m.t + ih + 0.5) return; tick(m.l, y, m.l + 6, y); if (!hasY2) tick(m.l + iw, y, m.l + iw - 6, y); });
    ty.minor.forEach(v => { const y = fy(v); if (y < m.t || y > m.t + ih) return; tick(m.l, y, m.l + 3, y); if (!hasY2) tick(m.l + iw, y, m.l + iw - 3, y); });
    let t2 = null;
    if (hasY2) {
      t2 = opts.y2lin ? linTicks(b0, b1, Math.max(3, Math.round(ih / 50))) : logTicks(b0, b1);
      t2.major.forEach(v => { const y = fy2(v); tick(m.l + iw, y, m.l + iw - 6, y); });
      t2.minor.forEach(v => { const y = fy2(v); if (y >= m.t && y <= m.t + ih) tick(m.l + iw, y, m.l + iw - 3, y); });
    }
    svg.appendChild(g);
    tx.major.forEach(v => { const x = fx(v); if (x >= m.l - 1 && x <= m.l + iw + 1) svg.appendChild(el("text", { x, y: m.t + ih + 18, "text-anchor": "middle", "font-size": 12, fill: K }, fmt(v))); });
    ty.major.forEach(v => { const y = fy(v); if (y >= m.t - 1 && y <= m.t + ih + 1) svg.appendChild(el("text", { x: m.l - 8, y: y + 4, "text-anchor": "end", "font-size": 12, fill: K }, fmt(v))); });
    if (hasY2) {
      t2.major.forEach(v => { const y = fy2(v); if (y >= m.t - 1 && y <= m.t + ih + 1) svg.appendChild(el("text", { x: m.l + iw + 8, y: y + 4, "font-size": 12, fill: K }, fmt(v))); });
      if (opts.y2label) svg.appendChild(el("text", { "data-axis": "y2label", transform: `translate(${m.l + iw + m.y2x} ${m.t + ih / 2}) rotate(90)`, "text-anchor": "middle", "font-size": 14, fill: K }, opts.y2label));
    }
    if (opts.xlabel) svg.appendChild(el("text", { x: m.l + iw / 2, y: H - 10, "text-anchor": "middle", "font-size": 14, fill: K }, opts.xlabel));
    if (opts.ylabel) svg.appendChild(el("text", { transform: `translate(16 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 14, fill: K }, opts.ylabel));
    if (opts.title) svg.appendChild(el("text", { x: m.l, y: 18, "font-size": 14, "font-weight": "bold", fill: K }, opts.title));
    const clip = "clip" + Math.random().toString(36).slice(2, 8);
    const cp = el("clipPath", { id: clip }); cp.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih })); svg.appendChild(cp);
    const plot = el("g", { "clip-path": `url(#${clip})` }); svg.appendChild(plot);
    (opts.vlines || []).forEach(v => {
      const x = fx(v.x); plot.appendChild(el("line", { x1: x, y1: m.t, x2: x, y2: m.t + ih, stroke: "#7f7f7f", "stroke-dasharray": "4 3" }));
      if (v.label) plot.appendChild(el("text", { x: x + 4, y: m.t + 14, "font-size": 11, fill: "#7f7f7f" }, v.label));
    });
    const pts = [];
    series.forEach((s, i) => {
      const col = s.color || SERIES[i % SERIES.length];
      let d = "", pen = false;
      s.x.forEach((xv, k) => {
        const yv = s.y[k];
        if (yv === null || yv === undefined || !isFinite(yv) || !isFinite(xv) || ((opts.ylog || (s.axis === 2 && !opts.y2lin)) && yv <= 0) || (opts.xlog && xv <= 0)) { pen = false; return; }
        const px = fx(xv), py = (s.axis === 2 ? fy2 : fy)(yv);
        d += (pen ? "L" : "M") + px.toFixed(1) + " " + py.toFixed(1);
        pen = true; pts.push({ px, py, s: s.name, x: xv, y: yv, col });
      });
      if (s.line !== false) plot.appendChild(el("path", { d, fill: "none", stroke: col, "stroke-width": s.width || 1.8, "stroke-dasharray": s.dash ? "6 4" : "none" }));
      if (s.markers) pts.filter(p => p.s === s.name && p.col === col).forEach(p => plot.appendChild(el("circle", { cx: p.px, cy: p.py, r: 3.6, fill: col, stroke: K, "stroke-width": 0.6, "data-series": p.s || "", "data-axis": s.axis === 2 ? 2 : 1, "data-x": p.x, "data-y": p.y })));
    });
    if (opts.legend !== false && series.some(s => s.name) && series.length > 1) {
      const named = series.filter(s => s.name), bl = opts.legendPos === "bl", bottom = bl || opts.legendPos === "br";
      let ly = bottom ? m.t + ih - 8 - 16 * (named.length - 1) : m.t + 8;
      series.forEach((s, i) => {
        if (!s.name) return;
        const col = s.color || SERIES[i % SERIES.length];
        const x = bl ? m.l + 36 : m.l + iw - 8;
        svg.appendChild(el("line", { x1: bl ? m.l + 8 : x - 22, y1: ly, x2: bl ? m.l + 30 : x, y2: ly, stroke: col, "stroke-width": 2, "stroke-dasharray": s.dash ? "6 4" : "none" }));
        if (s.markers) svg.appendChild(el("circle", { cx: bl ? m.l + 19 : x - 11, cy: ly, r: 3.6, fill: col, stroke: K, "stroke-width": 0.6 }));
        svg.appendChild(el("text", { x: bl ? x : x - 28, y: ly + 4, "text-anchor": bl ? "start" : "end", "font-size": 12, fill: K }, s.name));
        ly += 16;
      });
    }
    // hover read-out
    const hit = el("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "transparent" });
    const dot = el("circle", { r: 5, fill: "none", stroke: K, "stroke-width": 1.5, visibility: "hidden" });
    svg.appendChild(hit); svg.appendChild(dot);
    hit.addEventListener("mousemove", ev => {
      const r = svg.getBoundingClientRect(), sx = W / r.width;
      const mx = (ev.clientX - r.left) * sx, my = (ev.clientY - r.top) * sx;
      let best = null, bd = 1e9;
      pts.forEach(p => { const d = (p.px - mx) ** 2 + (p.py - my) ** 2; if (d < bd) { bd = d; best = p; } });
      const tip = document.getElementById("tip");
      if (best && bd < 40 * 40) {
        dot.setAttribute("cx", best.px); dot.setAttribute("cy", best.py); dot.setAttribute("visibility", "visible");
        tip.textContent = (best.s ? best.s + ": " : "") + fmt(best.x) + ", " + fmt(best.y);
        tip.hidden = false; tip.style.left = ev.clientX + 12 + "px"; tip.style.top = ev.clientY + 12 + "px";
      } else { dot.setAttribute("visibility", "hidden"); tip.hidden = true; }
    });
    hit.addEventListener("mouseleave", () => { dot.setAttribute("visibility", "hidden"); document.getElementById("tip").hidden = true; });
    host.appendChild(svg);
    host.__svg = svg;
    return svg;
  }

  /* Waterfall: items [{label, value, kind: "total"|"loss"|"result", sub}]. Default: values shown as % of the first bar, axis
     ymin..100. opts.abs: values in their own unit (opts.unit), axis ymin..ymax (ymax defaults to the first bar).
     The left margin and the bottom margin follow the longest label (rotated by 35 degrees, anchored at the bar), so that
     no label leaves the drawing. Every bar carries data-item and data-value. */
  function waterfallImpl(host, items, opts) {
    host.innerHTML = "";
    opts = opts || {};
    const W = Math.max(360, host.clientWidth || 520), H = opts.height || 320;
    const labs = items.map(it => it.label + (it.sub ? " (" + it.sub + ")" : ""));
    const lw = Math.max.apply(null, labs.map(t => t.length)) * 6.6;          // Arial 12 px: about 6.6 px a character
    const COS = Math.cos(35 * Math.PI / 180), SIN = Math.sin(35 * Math.PI / 180);
    const top = opts.ymin != null ? 30 : 14;
    const mb = Math.ceil(lw * SIN + 12 * COS + 30);
    let ml = 70;
    for (let k = 0; k < 3; k++) {                                              // the bar width depends on the margin
      const bw0 = (W - ml - 14) / items.length;
      ml = Math.max(70, Math.ceil(lw * COS - bw0 * 0.5 + 12));
    }
    const m = { l: ml, r: 14, t: top, b: Math.max(opts.ymin != null ? 150 : 96, mb) };
    const iw = W - m.l - m.r, ih = H - m.t - m.b, K = ink();
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, "font-family": "Arial, Liberation Sans, sans-serif" });
    svg.appendChild(el("rect", { x: 0, y: 0, width: W, height: H, fill: bg() }));
    const total = items[0].value || 1;
    const abs = !!opts.abs;
    const ymin = opts.ymin != null ? opts.ymin : 0;
    const ymax = abs ? (opts.ymax != null ? opts.ymax : total) : 100;
    const t = linTicks(ymin, ymax, 5);
    const fy = v => m.t + ih - ((Math.max(ymin, Math.min(ymax, v)) - ymin) / (ymax - ymin)) * ih;
    svg.setAttribute("data-ymin", ymin); svg.setAttribute("data-ymax", ymax);
    const g = el("g", { stroke: K, fill: "none" });
    g.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih }));
    t.major.forEach(v => { svg.appendChild(el("text", { x: m.l - 8, y: fy(v) + 4, "text-anchor": "end", "font-size": 12, fill: K }, fmt(v))); g.appendChild(el("line", { x1: m.l, y1: fy(v), x2: m.l + 6, y2: fy(v) })); g.appendChild(el("line", { x1: m.l + iw, y1: fy(v), x2: m.l + iw - 6, y2: fy(v) })); });
    svg.appendChild(g);
    svg.appendChild(el("text", { transform: `translate(16 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 14, fill: K }, opts.ylabel || "share of generation (%)"));
    const bw = iw / items.length;
    let run = 0;
    items.forEach((it, i) => {
      const val = abs ? it.value : 100 * it.value / total;
      let tp, bt, col;
      const base = abs ? total : 100;
      if (it.kind === "loss") { tp = base - run; bt = base - run - val; run += val; col = "#d62728"; }
      else { tp = val; bt = 0; col = it.kind === "result" ? "#2ca02c" : "#1f77b4"; }
      const x = m.l + i * bw + bw * 0.15;
      const r = el("rect", { x, y: fy(tp), width: bw * 0.7, height: Math.max(0.5, fy(bt) - fy(tp)), fill: col, stroke: K, "stroke-width": 0.8, "data-item": it.label, "data-value": it.value });
      svg.appendChild(r);
      const txt = abs ? (val >= 10 ? val.toFixed(1) : val >= 0.1 ? val.toFixed(2) : val.toFixed(3)) : (val >= 10 ? val.toFixed(1) : val.toFixed(2)) + "%";
      svg.appendChild(el("text", { "data-bar": it.label, x: x + bw * 0.35, y: fy(tp) - 4, "text-anchor": "middle", "font-size": 11, fill: K }, txt));
      svg.appendChild(el("text", { transform: `translate(${x + bw * 0.35} ${m.t + ih + 12}) rotate(-35)`, "text-anchor": "end", "font-size": 12, fill: K }, labs[i]));
    });
    host.appendChild(svg); host.__svg = svg; return svg;
  }

  /* Stacked bands above a curve (current loss analysis). o = {x: [V], base: [J], bands: [{key, label, color, lo: [], hi: []}]
     (lo/hi are absolute values at every x), top: value of the upper edge, cursor: x or null, xlabel, ylabel, height,
     legend: [{label, color, value}]}. Each band is a polygon with data-term, data-x, data-lo and data-hi (the values drawn); the
     svg carries the pixel positions of the axes (data-x0, data-x1, data-px0, data-px1, data-y0, data-y1, data-py0, data-py1) so
     that the drawing can be read back. */
  function stackImpl(host, o) {
    host.innerHTML = "";
    const W = Math.max(380, host.clientWidth || 520), K = ink();
    const leg = o.legend || [];
    const cols = W < 560 ? 1 : 2, rows = Math.ceil(leg.length / cols);
    const m = { l: 70, r: 14, t: 14, b: 54 + rows * 18 };
    const H = (o.height || 340) + rows * 18, iw = W - m.l - m.r, ih = H - m.t - m.b;
    const x0 = o.xlim ? o.xlim[0] : Math.min.apply(null, o.x), x1 = o.xlim ? o.xlim[1] : Math.max.apply(null, o.x);
    const y0 = 0, y1 = o.top * 1.0;
    const fx = v => m.l + (v - x0) / (x1 - x0 || 1) * iw, fy = v => m.t + ih - (v - y0) / (y1 - y0 || 1) * ih;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, "font-family": "Arial, Liberation Sans, sans-serif",
      "data-x0": x0, "data-x1": x1, "data-px0": m.l, "data-px1": m.l + iw, "data-y0": y0, "data-y1": y1, "data-py0": m.t + ih, "data-py1": m.t });
    svg.appendChild(el("rect", { x: 0, y: 0, width: W, height: H, fill: bg() }));
    const cid = "stackclip" + Math.random().toString(36).slice(2, 8);
    const cp = el("clipPath", { id: cid }); cp.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih })); svg.appendChild(cp);
    const gg = el("g", { "clip-path": `url(#${cid})` });
    const n = o.x.length;
    const poly = (lo, hi, col, term, op) => {
      const up = [], dn = [];
      for (let i = 0; i < n; i++) up.push(fx(o.x[i]).toFixed(2) + "," + fy(hi[i]).toFixed(2));
      for (let i = n - 1; i >= 0; i--) dn.push(fx(o.x[i]).toFixed(2) + "," + fy(lo[i]).toFixed(2));
      return el("polygon", { points: up.concat(dn).join(" "), fill: col, "fill-opacity": op == null ? 1 : op, stroke: "none", "data-term": term,
        "data-x": JSON.stringify(o.x), "data-lo": JSON.stringify(lo), "data-hi": JSON.stringify(hi) });
    };
    gg.appendChild(poly(o.x.map(() => 0), o.base, "#2ca02c", "terminal", 0.28));
    o.bands.forEach(b => gg.appendChild(poly(b.lo, b.hi, b.color, b.key)));
    const line = o.x.map((v, i) => fx(v).toFixed(2) + "," + fy(o.base[i]).toFixed(2)).join(" ");
    gg.appendChild(el("polyline", { points: line, fill: "none", stroke: K, "stroke-width": 2, "data-term": "curve" }));
    svg.appendChild(gg);
    const g = el("g", { stroke: K, fill: "none" });
    g.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih }));
    const tx = linTicks(x0, x1, 7), ty = linTicks(y0, y1, 6);
    tx.major.forEach(v => { g.appendChild(el("line", { x1: fx(v), y1: m.t + ih, x2: fx(v), y2: m.t + ih - 6 })); g.appendChild(el("line", { x1: fx(v), y1: m.t, x2: fx(v), y2: m.t + 6 })); svg.appendChild(el("text", { x: fx(v), y: m.t + ih + 18, "text-anchor": "middle", "font-size": 12, fill: K }, fmt(v))); });
    ty.major.forEach(v => { g.appendChild(el("line", { x1: m.l, y1: fy(v), x2: m.l + 6, y2: fy(v) })); g.appendChild(el("line", { x1: m.l + iw, y1: fy(v), x2: m.l + iw - 6, y2: fy(v) })); svg.appendChild(el("text", { x: m.l - 8, y: fy(v) + 4, "text-anchor": "end", "font-size": 12, fill: K }, fmt(v))); });
    svg.appendChild(g);
    svg.appendChild(el("text", { x: m.l + iw / 2, y: m.t + ih + 40, "text-anchor": "middle", "font-size": 14, fill: K }, o.xlabel || ""));
    svg.appendChild(el("text", { transform: `translate(16 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 14, fill: K }, o.ylabel || ""));
    if (o.cursor != null) {                       // the short-circuit point lies at V = -J Rs, a little left of the axis: the line sits on the left edge
      const cx = fx(Math.min(x1, Math.max(x0, o.cursor)));
      svg.appendChild(el("line", { x1: cx, x2: cx, y1: m.t, y2: m.t + ih, stroke: K, "stroke-width": 1.5, "stroke-dasharray": "5 3", "data-cursor": o.cursor }));
    }
    leg.forEach((L, i) => {
      const c = i % cols, r = Math.floor(i / cols), x = m.l + c * (iw / cols), y = m.t + ih + 54 + r * 18;
      svg.appendChild(el("rect", { x, y: y - 10, width: 12, height: 12, fill: L.color, "fill-opacity": L.opacity == null ? 1 : L.opacity, stroke: K, "stroke-width": 0.6 }));
      svg.appendChild(el("text", { x: x + 18, y, "font-size": 12, fill: K, "data-legend": L.label }, L.label + (L.value != null ? "  " + L.value : "")));
    });
    host.appendChild(svg); host.__svg = svg; return svg;
  }

  function earth(t) {
    t = Math.min(1, Math.max(0, t));
    const p = t * (EARTH.length - 1), i = Math.min(EARTH.length - 2, Math.floor(p)), f = p - i;
    const a = EARTH[i], b = EARTH[i + 1];
    const c = k => Math.round(parseInt(a.substr(1 + 2 * k, 2), 16) * (1 - f) + parseInt(b.substr(1 + 2 * k, 2), 16) * f);
    return [c(0), c(1), c(2)];
  }

  /* Map of values[ix][iz] over x (mm) and depth z (um): front at the top. Drawn to scale in x and z. */
  function heatmapImpl(host, o) {
    host.innerHTML = "";
    const nx = o.values.length, nz = o.values[0].length;
    const W = Math.max(380, host.clientWidth || 520), K = ink();
    const m = { l: 74, r: 78, t: 14, b: 50 };
    const iw = W - m.l - m.r;
    const xr = o.x[o.x.length - 1] - o.x[0], zr = o.z[o.z.length - 1] - o.z[0];
    const zmm = zr * (o.zscale == null ? 1 / 1000 : o.zscale);
    const ih = Math.min(260, Math.max(90, iw * zmm / xr));
    const H = m.t + ih + m.b;
    let lo = Infinity, hi = -Infinity;
    o.values.forEach(r => r.forEach(v => { if (isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } }));
    if (!isFinite(lo)) { lo = 0; hi = 1; }
    if (o.clim) { lo = o.clim[0]; hi = o.clim[1]; }
    const L = o.log && lo > 0;
    const norm = v => L ? (Math.log10(v) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo) || 1) : (v - lo) / (hi - lo || 1);
    const cv = document.createElement("canvas"); cv.width = nx; cv.height = nz;
    const ctx = cv.getContext("2d"), img = ctx.createImageData(nx, nz);
    for (let ix = 0; ix < nx; ix++) for (let iz = 0; iz < nz; iz++) {
      const vv = o.values[ix][iz], [r, g, b] = isFinite(vv) ? earth(Math.max(0, Math.min(1, norm(vv)))) : [235, 235, 235], k = 4 * (iz * nx + ix);
      img.data[k] = r; img.data[k + 1] = g; img.data[k + 2] = b; img.data[k + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, "font-family": "Arial, Liberation Sans, sans-serif", "data-lo": lo, "data-hi": hi, "data-log": L ? 1 : 0, "data-nx": nx, "data-nz": nz });   // the scale as drawn, for reading the colours back
    svg.appendChild(el("rect", { x: 0, y: 0, width: W, height: H, fill: bg() }));
    const im = el("image", { x: m.l, y: m.t, width: iw, height: ih, preserveAspectRatio: "none", href: cv.toDataURL() });
    im.setAttribute("style", "image-rendering:auto");
    svg.appendChild(im);
    const g = el("g", { stroke: K, fill: "none" });
    g.appendChild(el("rect", { x: m.l, y: m.t, width: iw, height: ih }));
    const tx = linTicks(o.x[0], o.x[o.x.length - 1], Math.max(3, Math.round(iw / 90)));
    const tz = linTicks(o.z[0], o.z[o.z.length - 1], 3);
    const fx = v => m.l + (v - o.x[0]) / xr * iw, fz = v => m.t + (v - o.z[0]) / zr * ih;
    tx.major.forEach(v => { const x = fx(v); g.appendChild(el("line", { x1: x, y1: m.t + ih, x2: x, y2: m.t + ih - 6 })); g.appendChild(el("line", { x1: x, y1: m.t, x2: x, y2: m.t + 6 })); svg.appendChild(el("text", { x, y: m.t + ih + 18, "text-anchor": "middle", "font-size": 12, fill: K }, fmt(v))); });
    tz.major.forEach(v => { const y = fz(v); g.appendChild(el("line", { x1: m.l, y1: y, x2: m.l + 6, y2: y })); g.appendChild(el("line", { x1: m.l + iw, y1: y, x2: m.l + iw - 6, y2: y })); svg.appendChild(el("text", { x: m.l - 8, y: y + 4, "text-anchor": "end", "font-size": 12, fill: K }, fmt(v))); });
    svg.appendChild(g);
    if (o.marks) {
      if (o.marks.x != null) svg.appendChild(el("line", { x1: fx(o.marks.x), x2: fx(o.marks.x), y1: m.t, y2: m.t + ih, stroke: "#d62728", "stroke-dasharray": "4 3" }));
      if (o.marks.z != null) svg.appendChild(el("line", { y1: fz(o.marks.z), y2: fz(o.marks.z), x1: m.l, x2: m.l + iw, stroke: "#d62728", "stroke-dasharray": "4 3" }));
    }
    svg.appendChild(el("text", { x: m.l + iw / 2, y: H - 10, "text-anchor": "middle", "font-size": 14, fill: K }, o.xlabel || "x (mm)"));
    svg.appendChild(el("text", { transform: `translate(16 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 14, fill: K }, o.zlabel || "depth z (µm)"));
    // colour bar
    const cx = m.l + iw + 14, cw = 14, grad = el("linearGradient", { id: "cb" + Math.random().toString(36).slice(2, 7), x1: 0, y1: 1, x2: 0, y2: 0 });
    for (let i = 0; i <= 16; i++) { const [r, gg, b] = earth(i / 16); grad.appendChild(el("stop", { offset: (i / 16 * 100) + "%", "stop-color": `rgb(${r},${gg},${b})` })); }
    const defs = el("defs"); defs.appendChild(grad); svg.appendChild(defs);
    svg.appendChild(el("rect", { x: cx, y: m.t, width: cw, height: ih, fill: `url(#${grad.getAttribute("id")})`, stroke: K }));
    svg.appendChild(el("text", { x: cx + cw + 4, y: m.t + 10, "font-size": 11, fill: K }, fmt(hi)));
    svg.appendChild(el("text", { x: cx + cw + 4, y: m.t + ih, "font-size": 11, fill: K }, fmt(lo)));
    if (o.clabel) svg.appendChild(el("text", { x: cx + cw + 4, y: m.t + ih / 2, "font-size": 11, fill: K }, o.clabel));
    host.appendChild(svg); host.__svg = svg; return svg;
  }

  /* Redraw a chart when the width of its container changes (first layout, window resize). */
  function track(fn) {
    return function (host, ...args) {
      host.__fn = fn; host.__args = args; host.__w = host.clientWidth;
      if (!host.__ro && window.ResizeObserver) {
        host.__ro = new ResizeObserver(() => {
          const w = host.clientWidth;
          if (w > 0 && Math.abs(w - host.__w) > 2) { host.__w = w; host.__fn(host, ...host.__args); }
        });
        host.__ro.observe(host);
      }
      return fn(host, ...args);
    };
  }
  const line = track(lineImpl), waterfall = track(waterfallImpl), heatmap = track(heatmapImpl), stack = track(stackImpl);

  function toPNG(host, name) {
    const svg = host.__svg; if (!svg) return;
    const s = new XMLSerializer().serializeToString(svg);
    const img = new Image(), w = +svg.getAttribute("width"), h = +svg.getAttribute("height");
    img.onload = () => {
      const c = document.createElement("canvas"); c.width = w * 2; c.height = h * 2;
      const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height);
      c.toBlob(b => { const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = name + ".png"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); });
    };
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(s);
  }

  window.Charts = { line, waterfall, stack, heatmap, toPNG, fmt, SERIES, el, ink, earth };
})();

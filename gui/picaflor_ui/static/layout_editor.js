/* The free layout editor of the Surfaces tab: rectangles and circles on each face of the cell, drawn on a plan (drag) and
   edited in a table. The layout lives in App.case.layout = {kind: "free", free: {...}}; picaflor decides what it can solve. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const LE = window.LayoutEditor = { face: "rear", shape: "rect", kind: "contact", limited: false };
  const PROPS = [["contact", "ρc", "mΩ·cm²"], ["sheet_rho", "sheet", "Ω/sq"], ["trans", "T", "%"], ["haze", "haze", "%"], ["spec_ref", "Rs", "%"],
                 ["diff_ref", "Rd", "%"], ["jo1", "J01", "fA/cm²"], ["jo2", "J02", "nA/cm²"], ["gsh", "Gsh", "mS/cm²"]];
  const PROP_HELP = "ρc: contact resistivity (0: no metal). Sheet: sheet resistance, below zero for an n-type layer. T: transmission of the front. "
    + "Haze, Rs and Rd: haze and the specular and diffuse internal reflectances. J01, J02 and Gsh: recombination and shunt of the region.";
  const KINDS = { contact: { label: "Contact (metal)", props: { contact: 1, jo1: 400 } }, p: { label: "p-type layer", props: { sheet_rho: 100, jo1: 20 } },
                  n: { label: "n-type layer", props: { sheet_rho: -60, jo1: 20 } }, none: { label: "Undiffused", props: { sheet_rho: 0, jo1: 5 } } };
  const KCOL = { contact: "#7f7f7f", p: "#ff7f0e", n: "#1f77b4", none: "#e6e6e6" };
  const kindOf = pr => (pr.contact > 0 ? "contact" : pr.sheet_rho > 0 ? "p" : pr.sheet_rho < 0 ? "n" : "none");
  const spec = () => A.case.layout.free;
  const done = () => { A.changed(); LE.build($("layout-panel")); };

  function newProps(face) {
    const bg = spec()[face].background, out = {};
    PROPS.forEach(([k]) => { out[k] = bg[k]; });
    out.contact = 0;
    return Object.assign(out, KINDS[LE.kind].props);
  }
  function sel(options, labels, value, on, help) {
    const s = document.createElement("select");
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = o; op.textContent = labels[i]; s.appendChild(op); });
    s.value = value; s.addEventListener("change", () => on(s.value)); if (help) s.dataset.help = help; return s;
  }

  // ------------------------------------------------------------------ the plan: drag to add a feature
  function plan(host) {
    const sp = spec(), face = sp[LE.face], W = +sp.width_mm, L = +sp.length_mm;
    const d3 = LE.limited || face.features.some(f => f.shape === "circle" || f.y0 > 0 || f.y1 < L);
    const width = 460, mx = 12, iw = width - 2 * mx, sx = iw / W, ih = d3 ? Math.min(360, L * sx) : 60, sy = d3 ? ih / L : 1, top = 10, H = top + ih + 24;
    const ink = A.css("--chart-ink");
    const svg = E("svg", { viewBox: `0 0 ${width} ${H}`, id: "le-plan", "font-family": "Arial, sans-serif", style: "cursor:crosshair;touch-action:none" });
    svg.appendChild(E("rect", { x: mx, y: top, width: iw, height: ih, fill: KCOL[kindOf(face.background)], stroke: ink }));
    const toX = x => mx + x * sx, toY = y => top + ih - y * sy;
    face.features.forEach((f, i) => {
      if (f.shape === "circle") svg.appendChild(E("circle", { cx: toX(f.cx), cy: d3 ? toY(f.cy) : top + ih / 2, r: f.r * sx, fill: KCOL[kindOf(f.props)], stroke: ink, "stroke-width": 0.5, "data-i": i }));
      else {
        const y0 = d3 ? toY(Math.min(f.y1, L)) : top, hh = d3 ? (Math.min(f.y1, L) - Math.max(f.y0, 0)) * sy : ih;
        svg.appendChild(E("rect", { x: toX(Math.max(f.x0, 0)), y: y0, width: Math.max(0.8, (Math.min(f.x1, W) - Math.max(f.x0, 0)) * sx), height: hh,
                                    fill: KCOL[kindOf(f.props)], stroke: ink, "stroke-width": 0.4, "data-i": i }));
      }
    });
    svg.appendChild(E("text", { x: mx + iw / 2, y: top + ih + 16, "text-anchor": "middle", "font-size": 11, fill: ink },
      "x: 0 to " + Charts.fmt(W) + " mm" + (d3 ? ", y: 0 to " + Charts.fmt(L) + " mm" : "") + " (" + (LE.face === "front" ? "front, from above" : "rear, from the rear") + ")"));
    const ghost = E("rect", { fill: "none", stroke: "#d62728", "stroke-dasharray": "3 2", visibility: "hidden" });
    const gc = E("circle", { fill: "none", stroke: "#d62728", "stroke-dasharray": "3 2", visibility: "hidden" });
    svg.appendChild(ghost); svg.appendChild(gc);
    const at = ev => { const r = svg.getBoundingClientRect(), k = width / r.width;
      const px = (ev.clientX - r.left) * k, py = (ev.clientY - r.top) * k;
      return { x: Math.min(W, Math.max(0, (px - mx) / sx)), y: d3 ? Math.min(L, Math.max(0, (top + ih - py) / sy)) : L / 2, px, py }; };
    let a = null;
    svg.addEventListener("pointerdown", ev => { a = at(ev); svg.setPointerCapture(ev.pointerId); });
    svg.addEventListener("pointermove", ev => {
      if (!a) return; const b = at(ev);
      if (LE.shape === "circle") { gc.setAttribute("cx", toX(a.x)); gc.setAttribute("cy", d3 ? toY(a.y) : top + ih / 2); gc.setAttribute("r", Math.hypot((b.x - a.x) * sx, (b.y - a.y) * (d3 ? sy : 0))); gc.setAttribute("visibility", "visible"); }
      else { ghost.setAttribute("x", toX(Math.min(a.x, b.x))); ghost.setAttribute("width", Math.abs(b.x - a.x) * sx);
             ghost.setAttribute("y", d3 ? toY(Math.max(a.y, b.y)) : top); ghost.setAttribute("height", d3 ? Math.abs(b.y - a.y) * sy : ih); ghost.setAttribute("visibility", "visible"); }
    });
    svg.addEventListener("pointerup", ev => {
      if (!a) return; const b = at(ev), s0 = a; a = null;
      const rnd = v => parseFloat(v.toPrecision(4));
      if (LE.shape === "circle") {
        const r = Math.hypot(b.x - s0.x, d3 ? b.y - s0.y : 0); if (r * sx < 2) return;
        face.features.push({ shape: "circle", name: KINDS[LE.kind].label.toLowerCase(), cx: rnd(s0.x), cy: rnd(d3 ? s0.y : 0), r: rnd(r), props: newProps(LE.face) });
      } else {
        if (Math.abs(b.x - s0.x) * sx < 2) return;
        const f = { shape: "rect", name: KINDS[LE.kind].label.toLowerCase(), x0: rnd(Math.min(s0.x, b.x)), x1: rnd(Math.max(s0.x, b.x)), y0: 0, y1: L, props: newProps(LE.face) };
        if (d3) { f.y0 = rnd(Math.min(s0.y, b.y)); f.y1 = rnd(Math.max(s0.y, b.y)); if (f.y1 - f.y0 <= 0) return; }
        face.features.push(f);
      }
      done();
    });
    host.appendChild(svg);
  }

  // ------------------------------------------------------------------ the table
  function table(host) {
    const sp = spec(), face = sp[LE.face], base = "layout.free." + LE.face;
    const t = document.createElement("table"); t.className = "grid"; t.id = "le-table";
    const head = ["Feature", "Shape", "x0 or cx (mm)", "x1 or cy (mm)", "y0 or r (mm)", "y1 (mm)"].concat(PROPS.map(p => p[1] + " (" + p[2] + ")"), [""]);
    const hr = document.createElement("tr"); head.forEach(h => { const th = document.createElement("th"); th.textContent = h; hr.appendChild(th); }); t.appendChild(hr);
    const row = (label, path, geo, onDel) => {
      const tr = document.createElement("tr");
      const td0 = document.createElement("td"); td0.textContent = label; tr.appendChild(td0);
      geo.forEach(g => { const td = document.createElement("td"); if (g === null) td.textContent = ""; else if (typeof g === "string" && !g.includes(".")) td.textContent = g; else td.appendChild(A.numInput(g)); tr.appendChild(td); });
      PROPS.forEach(([k]) => { const td = document.createElement("td"); td.appendChild(A.numInput(path + (path.endsWith("background") ? "" : ".props") + "." + k)); tr.appendChild(td); });
      const td = document.createElement("td");
      if (onDel) { const b = document.createElement("button"); b.className = "btn"; b.textContent = "Remove"; b.title = "Remove this feature"; b.addEventListener("click", onDel); td.appendChild(b); }
      tr.appendChild(td); t.appendChild(tr);
    };
    row("Background", base + ".background", ["", null, null, null, null], null);
    face.features.forEach((f, i) => {
      const p = base + ".features." + i;
      const geo = f.shape === "circle" ? ["circle", p + ".cx", p + ".cy", p + ".r", null] : ["rectangle", p + ".x0", p + ".x1", p + ".y0", p + ".y1"];
      row((i + 1) + (f.name ? " " + f.name : ""), p, geo, () => { face.features.splice(i, 1); done(); });
    });
    const w = document.createElement("div"); w.className = "tablewrap"; w.appendChild(t); host.appendChild(w);
    t.addEventListener("input", () => { clearTimeout(LE.timer); LE.timer = setTimeout(() => { const h = $("le-plan-host"); if (h) { h.innerHTML = ""; plan(h); } }, 300); });
  }

  LE.build = function (host) {
    host.innerHTML = "";
    const sp = spec();
    const h = document.createElement("h3"); h.textContent = "Your own layout"; host.appendChild(h);
    const p = document.createElement("p"); p.className = "hint";
    p.textContent = "Each face is a background with rectangles and circles on it; a later feature covers an earlier one. A point on the boundary of a "
      + "rectangle belongs to the lower region. Drag on the plan to add a feature of the kind chosen, then edit its numbers in the table. A layout whose "
      + "features all run the whole length is solved as a 2D cell; a circle or a shorter rectangle makes it a 3D cell. The checks under the preview say "
      + "whether a feature is narrower than the solution grid.";
    host.appendChild(p);
    const f = document.createElement("div"); f.className = "fields"; host.appendChild(f);
    A.field(f, "Cell width", A.numInput("layout.free.width_mm"), "mm", "Width of the simulated cell along x; its side faces are mirror planes.");
    A.field(f, "Cell length", A.numInput("layout.free.length_mm"), "mm", "Length along y: a 2D cell's rectangles span it; in a 3D cell it is the other side of the box.");
    A.field(f, "Face", sel(["front", "rear"], ["Front", "Rear"], LE.face, v => { LE.face = v; LE.build(host); }, "The face drawn and listed below."), "", "The face drawn and listed below.");
    A.field(f, "Shape to draw", sel(["rect", "circle"], ["Rectangle", "Circle"], LE.shape, v => { LE.shape = v; }, "Drag across a rectangle, or from the centre of a circle outwards."), "", "Drag across a rectangle, or from the centre of a circle outwards.");
    A.field(f, "Kind of the new feature", sel(Object.keys(KINDS), Object.values(KINDS).map(k => k.label), LE.kind, v => { LE.kind = v; }, "The starting properties of a new feature; edit them in the table."), "",
      "The starting properties of a new feature (illustrative values); edit them in the table.");
    const lim = document.createElement("label"); lim.className = "check"; const cb = document.createElement("input"); cb.type = "checkbox"; cb.id = "le-limited"; cb.checked = LE.limited;
    cb.addEventListener("change", () => { LE.limited = cb.checked; LE.build(host); });
    lim.appendChild(cb); lim.appendChild(document.createTextNode(" draw rectangles of limited length (a 3D cell)")); f.appendChild(lim);
    const ph = document.createElement("div"); ph.id = "le-plan-host"; host.appendChild(ph); plan(ph);
    table(host);
    const n = document.createElement("p"); n.className = "hint"; n.textContent = PROP_HELP; host.appendChild(n);
    const r = document.createElement("div"); r.className = "row";
    const rm = document.createElement("button"); rm.className = "btn"; rm.id = "le-remove"; rm.textContent = "Back to the columns";
    rm.title = "Remove the layout; the surfaces are the columns of the case again";
    rm.addEventListener("click", async () => { const c = JSON.parse(JSON.stringify(A.case)); delete c.layout; await A.loadCase(c, "surfaces"); A.changed(); });
    r.appendChild(rm); host.appendChild(r);
  };

  A.on("ready", () => {
    const b = $("btn-free-layout"); if (!b) return;
    b.addEventListener("click", async () => {
      try { const r = await A.postJSON("/api/layout/free", { case: A.case }); await A.loadCase(r.case, "surfaces"); A.changed(); A.status("The surfaces are now a layout of your own."); }
      catch (e) { alert(e.message); }
    });
  });
})();

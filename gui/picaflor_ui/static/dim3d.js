/* picaflor: 2D and 3D definition. Dimension selector, rows, the 5 x 5 region grids of Surfaces and Optics, the plan drawings,
   and the model panels (silicon models in Bulk, surface models in Surfaces) that replace the former Physics tab. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const E = Charts.el;
  const SIDES = ["front", "rear"];
  const SURF = [["contact", "Contact resistivity", "mΩ·cm²"], ["sheet_rho", "Sheet resistance", "Ω/sq"], ["jo1", "J01", "fA/cm²"], ["jo2", "J02", "nA/cm²"], ["gsh", "Gsh", "mS/cm²"]];
  const OPT = [["trans", "Transmission", "%"], ["haze", "Haze", "%"], ["spec_ref", "Internal specular reflectance", "%"], ["diff_ref", "Internal diffuse reflectance", "%"]];
  const KEYS = SURF.concat(OPT).map(a => a[0]);
  const REGION_HELP = {
    contact: "Contact resistivity of the metal on this region. 0 means no metal here.",
    sheet_rho: "Sheet resistance of the doped surface layer in this region. Positive: p-type layer. Negative: n-type layer. 0: none.",
    jo1: "Saturation current density of the ideality-1 recombination in this region (surface layer and passivation).",
    jo2: "Saturation current density of the ideality-2 recombination in this region.",
    gsh: "Shunt conductance through the surface layer in this region.",
    trans: "Share of the light that enters the wafer through this region. The spectral table multiplies it.",
    haze: "Share of the entering light that is diffuse (Lambertian) rather than specular.",
    spec_ref: "Reflectance of this region for specular light arriving from inside the wafer.",
    diff_ref: "Reflectance of this region for diffuse light arriving from inside the wafer.",
  };
  const is3 = () => !!App.case && App.case.dimension === "3D" && !App.case.layout;
  App.sel = { surf: { front: [0, 0], rear: [0, 0] }, opt: { front: [0, 0], rear: [0, 0] } };
  const ucfirst = s => s[0].toUpperCase() + s.slice(1);

  // ---------------------------------------------------------------- switching between 2D and 3D
  // 2D -> 3D: every row gets the properties of the columns; 3D -> 2D: the columns take the properties of row 1.
  function to3D() {
    const c = App.case;
    if (!(+c.device.length_mm > 0)) c.device.length_mm = +c.device.width_mm || 1;
    SIDES.forEach(s => {
      const cols = c[s].columns;
      c[s].rows = Array.from({ length: 5 }, () => ({ length: 20, unit: "%" }));
      c[s].grid = {};
      KEYS.forEach(k => { c[s].grid[k] = Array.from({ length: 5 }, () => cols.map(o => o[k])); });
    });
  }
  function to2D() {
    const c = App.case;
    SIDES.forEach(s => {
      const g = c[s].grid;
      if (g) c[s].columns.forEach((o, i) => KEYS.forEach(k => { if (g[k]) o[k] = g[k][0][i]; }));
      delete c[s].rows; delete c[s].grid;
    });
  }
  App.to3D = to3D; App.to2D = to2D;

  // ---------------------------------------------------------------- geometry
  // One table per surface: the 5 x 5 regions in the body (numbered "row,column"), the column widths in the rows above and
  // the row lengths in the columns on the right.
  function geomTable3D(host, side) {
    host.innerHTML = "";
    const t = document.createElement("table"); t.className = "grid geom3d"; t.dataset.side = side;
    const th = (txt, help, cls) => { const e = document.createElement("th"); if (cls) e.className = cls; e.textContent = txt; if (help) e.dataset.help = help; return e; };
    const hd = document.createElement("tr"); hd.appendChild(th("", ""));
    for (let i = 0; i < 5; i++) hd.appendChild(th("Col " + (i + 1), "Strip " + (i + 1) + " along x. Columns are laid side by side from x = 0 to W."));
    hd.appendChild(th("Length", "Length of the row along y.")); hd.appendChild(th("Unit", "% of the cell length, mm, or 'fit': the row shares the length left over."));
    hd.appendChild(th("Fitted (mm)", "Length of the row in mm after the fit rows share what is left.")); t.appendChild(hd);
    [["width", "Width", "Width of the column along x."], ["unit", "Unit", "% of the cell width, mm, or 'fit': the column shares the width left over."],
     ["fit", "Fitted width (mm)", "Width of the column in mm after the fit columns share what is left."]].forEach(([key, label, help]) => {
      const tr = document.createElement("tr"); tr.appendChild(th(label, help, "rowh"));
      for (let i = 0; i < 5; i++) {
        const td = document.createElement("td"), p = `${side}.columns.${i}.${key}`;
        if (key === "unit") td.appendChild(App.selectInput(p, ["%", "mm", "fit mm"], ["%", "mm", "fit (share the rest)"]));
        else if (key === "fit") { td.className = "n"; td.dataset.fit = side + i; td.textContent = "–"; }
        else td.appendChild(App.numInput(p));
        tr.appendChild(td);
      }
      t.appendChild(tr);
    });
    for (let r = 0; r < 5; r++) {
      const tr = document.createElement("tr"); tr.appendChild(th("Row " + (r + 1), "Strip " + (r + 1) + " along y. Rows are laid one after the other from y = 0 to the cell length.", "rowh"));
      for (let i = 0; i < 5; i++) { const td = document.createElement("td"); td.className = "regcell"; td.dataset.r = r; td.dataset.c = i; td.textContent = (r + 1) + "," + (i + 1);
        td.dataset.help = "Region at row " + (r + 1) + ", column " + (i + 1) + ". Its size is the width of the column times the length of the row; its properties are set in Surfaces and Optics."; tr.appendChild(td); }
      [["length", ""], ["unit", ""], ["fit", ""]].forEach(([key]) => {
        const td = document.createElement("td"), p = `${side}.rows.${r}.${key}`;
        if (key === "unit") td.appendChild(App.selectInput(p, ["%", "mm", "fit mm"], ["%", "mm", "fit (share the rest)"]));
        else if (key === "fit") { td.className = "n"; td.dataset.fitrow = side + r; td.textContent = "–"; }
        else td.appendChild(App.numInput(p));
        tr.appendChild(td);
      });
      t.appendChild(tr);
    }
    const wrap = document.createElement("div"); wrap.className = "tablewrap"; wrap.appendChild(t); host.appendChild(wrap);
  }

  function buildGeometry() {
    const c = App.case, L = !!c.layout, d3 = is3();
    const host = $("dim-select"); host.innerHTML = "";
    const w = App.field(host, "Dimension", App.selectInput("dimension", ["2D", "3D"], ["2D (five columns)", "3D (five columns and five rows)"]), "",
      "2D: the cell varies along x only. 3D: it varies along x and y, in a grid of 5 columns by 5 rows.");
    w.querySelector("select").disabled = L;
    $("dim-text").textContent = L
      ? "This case has a surface layout (Surfaces tab); the layout decides whether the cell is 2D or 3D, so the choice is not offered here."
      : d3 ? "3D: five columns across the width W (along x) and five rows along the cell length L (along y). Each of the 25 regions of a surface has its own contact, sheet resistance, J01, J02, Gsh and optical values. When all five rows are equal the program solves the cell as 2D, which is faster and gives the same result."
        : "2D: five columns across the width W. Each column has one set of values on the front and one on the rear, constant along y.";
    const g = $("geom-fields"), old = $("len-field"); if (old) old.remove();
    if (d3) {
      const f = App.field(g, "Cell length L", App.numInput("device.length_mm"), "mm", "Length of the cell along y (one period between two mirror planes). Only used in 3D.");
      f.id = "len-field";
    }
    $("geom-rows").hidden = !d3; $("geom-columns").hidden = L || d3;
    if (d3) { $("front-columns").innerHTML = ""; $("rear-columns").innerHTML = ""; geomTable3D($("front-rows"), "front"); geomTable3D($("rear-rows"), "rear"); }
    else {
      $("front-rows").innerHTML = ""; $("rear-rows").innerHTML = "";
      if (!$("front-columns").firstChild) { App.columnTable($("front-columns"), "front", "geom"); App.columnTable($("rear-columns"), "rear", "geom"); }
    }
  }

  // ---------------------------------------------------------------- 5 x 5 region grids
  const fmt = v => (typeof v === "number" ? Charts.fmt(v) : String(v));
  function summary(kind, g, r, c) {
    const v = k => g[k][r][c];
    if (kind === "surf") return [(+v("sheet_rho") < 0 ? "n-layer" : +v("sheet_rho") > 0 ? "p-layer" : "no layer") + (+v("contact") > 0 ? ", metal" : ""), "J01 " + fmt(v("jo1"))];
    return ["T " + fmt(v("trans")) + " %", "haze " + fmt(v("haze")) + " %"];
  }
  function regionClass(g, r, c) { const rho = +g.sheet_rho[r][c], m = +g.contact[r][c] > 0; return "reg " + (rho < 0 ? "n" : rho > 0 ? "p" : "o") + (m ? " m" : ""); }
  function span(arr, i) { let a = 0; for (let k = 0; k < i; k++) a += arr[k]; return [a, a + arr[i]]; }

  function select(kind, side, r, c) {
    App.sel[kind][side] = [r, c];
    const host = $(side + (kind === "surf" ? "-grid" : "-ogrid")); if (host) gridEditor(host, side, kind);
    if (App.preview) App.drawXsec();
  }

  function gridEditor(host, side, kind) {
    host.innerHTML = "";
    const c = App.case, g = c[side].grid, p = App.preview, keys = kind === "surf" ? SURF : OPT;
    const [sr, sc] = App.sel[kind][side];
    const fw = p && p.fitted ? p.fitted[side] : null, fr = p && p.fitted_rows ? p.fitted_rows[side] : null;
    const t = document.createElement("table"); t.className = "grid regions"; t.dataset.side = side; t.dataset.kind = kind;
    const hd = document.createElement("tr"); const corner = document.createElement("th"); corner.textContent = "y ↓   x →"; hd.appendChild(corner);
    for (let i = 0; i < 5; i++) { const th = document.createElement("th"); th.textContent = "Col " + (i + 1) + (fw ? " (" + fmt(fw[i]) + " mm)" : ""); hd.appendChild(th); }
    t.appendChild(hd);
    for (let r = 0; r < 5; r++) {
      const tr = document.createElement("tr"), th = document.createElement("th"); th.className = "rowh";
      th.textContent = "Row " + (r + 1) + (fr ? " (" + fmt(fr[r]) + " mm)" : ""); tr.appendChild(th);
      for (let i = 0; i < 5; i++) {
        const td = document.createElement("td"), b = document.createElement("button");
        b.type = "button"; b.className = regionClass(g, r, i) + (r === sr && i === sc ? " sel" : "");
        b.dataset.r = r; b.dataset.c = i; b.dataset.side = side; b.dataset.kind = kind;
        b.dataset.help = "Region at row " + (r + 1) + ", column " + (i + 1) + ". Click to edit.";
        const s = summary(kind, g, r, i); b.innerHTML = "<span></span><span></span>"; b.children[0].textContent = s[0]; b.children[1].textContent = s[1];
        b.addEventListener("click", () => select(kind, side, r, i));
        td.appendChild(b); tr.appendChild(td);
      }
      t.appendChild(tr);
    }
    const wrap = document.createElement("div"); wrap.className = "tablewrap"; wrap.appendChild(t); host.appendChild(wrap);
    const note = document.createElement("p"); note.className = "hint";
    note.textContent = kind === "surf"
      ? "Each button shows the layer type (p, n or none), whether there is metal, and J01. Orange: p-type layer. Blue: n-type layer. Grey: no layer. A dark edge marks metal."
      : "Each button shows the transmission and the haze of the region. Colours follow the layer type, as in Surfaces.";
    host.appendChild(note);
    const ed = document.createElement("div"); ed.className = "regionedit"; ed.dataset.side = side; ed.dataset.kind = kind;
    const h = document.createElement("h4");
    const xs = fw ? span(fw, sc) : null, ys = fr ? span(fr, sr) : null;
    h.textContent = ucfirst(side) + " region: row " + (sr + 1) + ", column " + (sc + 1) + (xs && ys ? " (x " + fmt(xs[0]) + " to " + fmt(xs[1]) + " mm, y " + fmt(ys[0]) + " to " + fmt(ys[1]) + " mm)" : "");
    ed.appendChild(h);
    const fields = document.createElement("div"); fields.className = "fields"; ed.appendChild(fields);
    keys.forEach(([k, label, unit]) => App.field(fields, label, App.numInput(`${side}.grid.${k}.${sr}.${sc}`), unit, REGION_HELP[k]));
    fields.addEventListener("input", () => {
      host.querySelectorAll("button.reg").forEach(b => { b.className = regionClass(g, +b.dataset.r, +b.dataset.c) + (+b.dataset.r === sr && +b.dataset.c === sc ? " sel" : ""); const s = summary(kind, g, +b.dataset.r, +b.dataset.c); b.children[0].textContent = s[0]; b.children[1].textContent = s[1]; });
    });
    const bar = document.createElement("div"); bar.className = "btnrow"; ed.appendChild(bar);
    const copy = (label, help, where) => {
      const b = document.createElement("button"); b.type = "button"; b.className = "btn"; b.textContent = label; b.dataset.help = help; b.dataset.copy = where;
      b.addEventListener("click", () => {
        keys.forEach(([k]) => { const v = g[k][sr][sc]; for (let r = 0; r < 5; r++) for (let i = 0; i < 5; i++) { if (where === "row" && r !== sr) continue; if (where === "col" && i !== sc) continue; g[k][r][i] = v; } });
        select(kind, side, sr, sc); App.changed(); App.status("Copied the values of row " + (sr + 1) + ", column " + (sc + 1) + (where === "all" ? " to all regions." : where === "row" ? " to its row." : " to its column."));
      });
      bar.appendChild(b);
    };
    copy("Copy to this row", "Writes these values to the five regions of this row (same y, all columns).", "row");
    copy("Copy to this column", "Writes these values to the five regions of this column (same x, all rows).", "col");
    copy("Copy to all 25", "Writes these values to every region of this surface.", "all");
    host.appendChild(ed);
  }

  function buildGrids() {
    const d3 = is3(), L = !!App.case.layout;
    $("surf-tables").hidden = L || d3; $("surf-3d").hidden = !d3;
    $("optics-columns").hidden = L || d3; $("optics-3d").hidden = !d3;
    if (d3) SIDES.forEach(s => { gridEditor($(s + "-grid"), s, "surf"); gridEditor($(s + "-ogrid"), s, "opt"); });
  }

  // ---------------------------------------------------------------- drawings of a 3D cell (isometric and plan view)
  function layerColour(g, r, c) { const rho = +g.sheet_rho[r][c]; return rho < 0 ? "#1f77b4" : rho > 0 ? "#ff7f0e" : "#e6e6e6"; }
  const layerKind = (g, r, c) => { const rho = +g.sheet_rho[r][c]; return rho < 0 ? "n" : rho > 0 ? "p" : "none"; };
  const tilesOn = () => !!$("tile") && $("tile").checked;
  // The regions of one surface, mirrored n x n times (periodic tiling). Each region: its rectangle (mm), the column and row it comes from.
  function regionsOf(side, nx, ny) {
    const p = App.preview, fw = p.fitted[side], fr = p.fitted_rows[side];
    const W = fw.reduce((a, b) => a + b, 0), L = fr.reduce((a, b) => a + b, 0), out = [];
    for (let ix = 0; ix < nx; ix++) for (let iy = 0; iy < ny; iy++) {
      let y = 0;
      for (let vr = 0; vr < 5; vr++) {
        const r = iy % 2 ? 4 - vr : vr; let x = 0;
        for (let vc = 0; vc < 5; vc++) {
          const c = ix % 2 ? 4 - vc : vc;
          out.push({ x0: ix * W + x, x1: ix * W + x + fw[c], y0: iy * L + y, y1: iy * L + y + fr[r], r, c, base: ix === 0 && iy === 0 });
          x += fw[c];
        }
        y += fr[r];
      }
    }
    return { regions: out, W, L };
  }
  // Isometric drawings of the 3D cell: from above (front) and from below (rear), with the region borders and numbers.
  App.drawIso3d = function (fHost, rHost) {
    const p = App.preview, c = App.case, n = tilesOn() ? 2 : 1;
    [["front", false, "Front (light side), seen from above", fHost], ["rear", true, "Rear, seen from below", rHost]].forEach(([side, flip, title, host]) => {
      const g = c[side].grid, { regions, W, L } = regionsOf(side, n, n), features = [], labels = [];
      regions.forEach(R => {
        const w = R.x1 - R.x0, h = R.y1 - R.y0;
        features.push({ shape: "rect", x0: R.x0, x1: R.x1, y0: R.y0, y1: R.y1, kind: layerKind(g, R.r, R.c), stroke: "#222", sw: 0.8 });
        if (+g.contact[R.r][R.c] > 0) features.push({ shape: "rect", x0: R.x0 + 0.15 * w, x1: R.x1 - 0.15 * w, y0: R.y0 + 0.15 * h, y1: R.y1 - 0.15 * h, kind: "contact", stroke: "#222", sw: 0.5 });
        labels.push({ x: (R.x0 + R.x1) / 2, y: (R.y0 + R.y1) / 2, t: (R.r + 1) + "," + (R.c + 1) });
      });
      const Wt = W * n, Lt = L * n;
      Iso.cell(host, { periods: 1, width: Wt, depth: Math.min(Lt, 1.4 * Wt), layout: { bg: "none", features, labels, width: Wt, length: Lt }, flip }, title);
    });
  };

  App.draw3d = function () {
    const p = App.preview, c = App.case, host = $("xsec"); host.innerHTML = "";
    const optOn = $("tab-optics").classList.contains("active"), kind = optOn ? "opt" : "surf";
    $("optics-detail").innerHTML = "";
    if (!p || !p.fitted_rows) { const n = document.createElement("p"); n.className = "hint"; n.textContent = "Drawing the 3D cell…"; host.appendChild(n); return; }
    const ink = App.css("--chart-ink"), nt = tilesOn() ? 2 : 1;
    SIDES.forEach(side => {
      const g = c[side].grid, { regions, W, L } = regionsOf(side, nt, nt);
      if (!(W > 0) || !(L > 0)) return;
      const Wt = W * nt, Lt = L * nt;
      const width = 420, mx = 34, top = 26, iw = width - mx - 12, sx = iw / Wt, ih = Math.max(60, Math.min(300, Lt * sx)), sy = ih / Lt;
      const svg = E("svg", { viewBox: `0 0 ${width} ${top + ih + 36}`, "font-family": "Arial, sans-serif", class: "plan3d", "data-side": side });
      svg.appendChild(E("text", { x: mx, y: 12, "font-size": 11, fill: ink }, (side === "front" ? "Front (light side)" : "Rear") + ", plan view: x across, y down"));
      const [sr, sc] = App.sel[kind][side];
      regions.forEach(R => {
        const w = (R.x1 - R.x0) * sx, h = (R.y1 - R.y0) * sy, x = mx + R.x0 * sx, y = top + R.y0 * sy;
        const rect = E("rect", { x, y, width: Math.max(0.8, w), height: Math.max(0.8, h), fill: layerColour(g, R.r, R.c), stroke: ink, "stroke-width": 0.6, class: "region-rect", "data-r": R.r, "data-c": R.c, "data-side": side });
        rect.style.cursor = "pointer";
        rect.addEventListener("click", () => select(kind, side, R.r, R.c));
        svg.appendChild(rect);
        if (+g.contact[R.r][R.c] > 0) svg.appendChild(E("rect", { x: x + 0.15 * w, y: y + 0.15 * h, width: 0.7 * w, height: 0.7 * h, fill: "#7f7f7f", stroke: ink, "stroke-width": 0.4, "pointer-events": "none", class: "metal-region" }));
        svg.appendChild(E("text", { x: x + w / 2, y: y + h / 2 + 3, "text-anchor": "middle", "font-size": 8, fill: "#000", stroke: "#fff", "stroke-width": 2, "paint-order": "stroke", class: "region-label", "pointer-events": "none" }, (R.r + 1) + "," + (R.c + 1)));
      });
      const fw = p.fitted[side], fr = p.fitted_rows[side], [x0, x1] = span(fw, sc), [y0, y1] = span(fr, sr);
      svg.appendChild(E("rect", { x: mx + x0 * sx - 1, y: top + y0 * sy - 1, width: (x1 - x0) * sx + 2, height: (y1 - y0) * sy + 2, fill: "none", stroke: "#d62728", "stroke-width": 1.6, "stroke-dasharray": "4 2", class: "selected-region", "pointer-events": "none" }));
      svg.appendChild(E("text", { x: mx + iw / 2, y: top + ih + 14, "text-anchor": "middle", "font-size": 11, fill: ink }, "x: " + fmt(Wt) + " mm, y: " + fmt(Lt) + " mm" + (nt > 1 ? " (2 × 2 periods, mirrored)" : "") + "; thickness " + fmt(+c.device.height_um) + " µm (not to scale)"));
      host.appendChild(svg);
    });
    const lg = document.createElement("div"); lg.className = "hint";
    lg.innerHTML = "<span style='color:#7f7f7f'>■</span> metal &nbsp;<span style='color:#ff7f0e'>■</span> p-type layer &nbsp;<span style='color:#1f77b4'>■</span> n-type layer &nbsp;<span style='color:#c8c8c8'>■</span> no layer. Numbers: row, column of the region. Click a region to edit it.";
    host.appendChild(lg);
    if (optOn) {
      const reg = (side) => { const [r, i] = App.sel.opt[side], o = {}; OPT.forEach(([k]) => { o[k] = c[side].grid[k][r][i]; }); return o; };
      const view = { illumination: c.illumination, front: { columns: [reg("front")] }, rear: { columns: [reg("rear")] } };
      const lab = {}; SIDES.forEach(s => { lab[s] = "row " + (App.sel.opt[s][0] + 1) + ", column " + (App.sel.opt[s][1] + 1); });
      App.opticsDetail($("optics-detail"), view, 0, 0, lab);
    }
  };

  // ---------------------------------------------------------------- model panels (the former Physics tab)
  const FREE = s => [`skin_srh_${s}`, `skin_charge_${s}`, `skin_j0_${s}`];
  const LAYER = s => [`skin_rv_${s}`];
  const CONTACT = s => [`mis_${s}`, `ms_${s}`, `ms_image_${s}`, `tls_${s}`, `tls_n_${s}`, `contact_rv_${s}`, `metal_${s}`, `metal_links_${s}`, `metal_pad_${s}`];

  function physField(host, f) {
    const path = "physics." + f.key; let inp;
    if (f.kind === "bool") { const w = App.checkbox(path, f.label); w.dataset.help = f.help; host.appendChild(w); return; }    // Gate G54
    if (f.kind === "select") inp = App.selectInput(path, f.options, f.names);
    else if (f.kind === "float") inp = App.numInput(path);
    else if (f.kind === "tuple" || f.kind === "named") inp = App.listInput(path, f);
    else inp = App.rowsInput(path, f);
    const help = f.help + (f.kind === "tuple" || f.kind === "rows" || f.kind === "named" ? " Units: " + f.unit + "." : "");
    App.field(host, f.label, inp, f.kind === "float" ? f.unit : "", help);
  }
  function subtitle(host, text, grey) {
    const h = document.createElement("h4"); h.textContent = text; host.appendChild(h);
    if (grey) { const p = document.createElement("p"); p.className = "hint"; p.textContent = grey; host.appendChild(p); }
  }
  function fieldsOf(host, groups, keys) {
    const grid = document.createElement("div"); grid.className = "fields"; host.appendChild(grid);
    keys.forEach(k => { for (const g of groups) { const f = g.fields.find(x => x.key === k); if (f) physField(grid, f); } });
  }
  function buildPhysics() {
    const spec = App.info.physics, byId = id => spec.groups.find(g => g.id === id);
    // ---- Bulk: silicon models and bulk extras
    const bh = $("bulk-physics"); bh.innerHTML = "";
    const h = document.createElement("h3"); h.textContent = "Silicon models and bulk extras"; bh.appendChild(h);
    const t = document.createElement("p"); t.className = "hint";
    t.textContent = "Models beyond the original PC3D. A new case starts with Modern silicon (all models on), the most recent and most complete set; it is about four times slower to solve than the original PC3D physics. Pick a set below, or choose each model. These models act on the wafer and on the heavily doped layers.";
    bh.appendChild(t);
    const act = document.createElement("p"); act.id = "physics-active"; act.className = "hint"; bh.appendChild(act);
    const pr = document.createElement("div"); pr.id = "physics-presets"; pr.className = "btnrow"; bh.appendChild(pr);
    spec.presets.forEach(p => {
      const b = document.createElement("button"); b.className = "btn"; b.textContent = p.name;
      b.dataset.help = "Sets the six silicon models below" + (p.id === "modern_fixed_ni" ? ", and the surface reference ni,eff to the ni of the Bulk tab" : "") + ". Other options are not changed.";
      b.addEventListener("click", () => {
        Object.keys(p.set).forEach(k => { App.case.physics[k] = p.set[k] === "ni" ? +App.case.device.ni : p.set[k]; });
        buildPhysics(); App.changed(); App.status("Silicon models set: " + p.name);
      });
      pr.appendChild(b);
    });
    const pf = document.createElement("div"); pf.id = "physics-fields"; bh.appendChild(pf);
    const showActive = () => {
      const ph = App.case.physics, hit = spec.presets.find(p => Object.keys(p.set).every(k => (p.set[k] === "ni" ? Math.abs(+ph[k] - +App.case.device.ni) <= 1e-9 * Math.abs(+App.case.device.ni) : ph[k] === p.set[k])));
      act.textContent = "Silicon models in use: " + (hit ? hit.name + "." : "a custom choice.");
    };
    showActive(); if (!App.physicsActive) { App.physicsActive = true; App.on("changed", () => { const a = $("physics-active"); if (a && App.physicsShow) App.physicsShow(); }); }
    App.physicsShow = showActive;
    const sil = byId("silicon"), ext = byId("bulk_extra");
    subtitle(pf, "Silicon models", "Recombination, mobility, band-gap narrowing and intrinsic density of the wafer.");
    fieldsOf(pf, [sil], sil.fields.map(f => f.key));
    subtitle(pf, "Bulk extras", "Extra bulk recombination on top of the lifetimes above: the boron–oxygen defect and further SRH levels.");
    fieldsOf(pf, [ext], ext.fields.map(f => f.key));
    const more = byId("bulk_more");                                    // Gate G54
    if (more) { subtitle(pf, "Further bulk options", "The mid-gap recombination of the lifetimes above, factors on two models for a study of their effect, and the parameters of the Auger model of Niewelt 2022."); fieldsOf(pf, [more], more.fields.map(f => f.key)); }
    const off = App.case.physics.radiative === "off", bl = pf.querySelector("[data-path='physics.b_low']");
    if (bl) { bl.disabled = off; bl.parentNode.parentNode.style.opacity = off ? .45 : 1; }
    // ---- Surfaces: models per face
    const sh = $("surf-models"); sh.innerHTML = "";
    const h2 = document.createElement("h3"); h2.textContent = "Additional surface models"; sh.appendChild(h2);
    const t2 = document.createElement("p"); t2.className = "hint";
    t2.textContent = "Optional models for each face, added to the values above. All are off by default. They act on the area of the face they name below, in all columns (2D) or all regions (3D); they are not set region by region.";
    sh.appendChild(t2);
    SIDES.forEach(side => {
      const box = document.createElement("div"); box.className = "subpanel"; box.id = "physics-surface-" + side; sh.appendChild(box);
      const hh = document.createElement("h3"); hh.textContent = ucfirst(side) + " surface"; hh.className = "physics-group"; box.appendChild(hh);
      const groups = [byId("surface_" + side)];
      subtitle(box, "Free surface (area without metal)",
        "Applied to every part of the " + side + " face that has no metal contact: the passivated area. Surface recombination velocity and fixed charge of the passivation layer. The buttons fill in example values for common layers.");
      const bar = document.createElement("div"); bar.className = "btnrow"; box.appendChild(bar);
      (spec.surface_examples || []).forEach(ex => {
        const b = document.createElement("button"); b.className = "btn"; b.textContent = "Ex: " + ex.name; b.dataset.example = ex.id + "-" + side;
        b.dataset.help = "Sets the surface SRH to Sn0 = " + ex.srh[0] + ", Sp0 = " + ex.srh[1] + " cm/s and the fixed charge to " + ex.charge + " cm⁻² on the " + side + " face. " + spec.surface_examples_source;
        b.addEventListener("click", () => {
          App.case.physics["skin_srh_" + side] = ex.srh.slice(); App.case.physics["skin_charge_" + side] = ex.charge;
          buildPhysics(); App.changed(); App.status("Example " + ex.name + " set on the " + side + " face.");
        });
        bar.appendChild(b);
      });
      fieldsOf(box, groups, FREE(side));
      subtitle(box, "Doped layer (the whole face)",
        "Applied at every node of the " + side + " face that has a conducting doped layer, with or without metal on top.");
      fieldsOf(box, groups, LAYER(side));
      subtitle(box, "Metal contact, MIS, Schottky or carrier-selective layer (area with metal)",
        "Applied only where there is metal on the " + side + " face: the columns (2D) or regions (3D) whose contact resistivity above is larger than 0. The metal sheet resistance is the lateral resistance of the metal fingers or sheet.");
      fieldsOf(box, groups, CONTACT(side));
    });
    const both = byId("surface_both");                                 // Gate G54: options of the two faces together
    if (both) {
      const box = document.createElement("div"); box.className = "subpanel"; box.id = "physics-surface-both"; sh.appendChild(box);
      const hh = document.createElement("h3"); hh.textContent = "Both faces"; hh.className = "physics-group"; box.appendChild(hh);
      subtitle(box, "", "What the J01 tables of the two faces follow and where they act, and the permittivity of the fixed-charge model.");
      fieldsOf(box, [both], both.fields.map(f => f.key));
    }
  }
  App.on("select", p => {
    if (p === "physics.radiative") { const s = document.querySelector("[data-path='physics.b_low']"); if (s) { const off = App.case.physics.radiative === "off"; s.disabled = off; s.parentNode.parentNode.style.opacity = off ? .45 : 1; } }
    if (p === "dimension") {
      if (App.case.dimension === "3D") to3D(); else to2D();
      App.build3d(); App.changed(); App.status("The cell is now " + App.case.dimension + ".");
    }
  });
  App.on("tab", name => { $("opt-sel").hidden = name !== "optics" || is3(); });

  App.build3d = function () {
    buildGeometry(); buildGrids(); buildPhysics();
    $("opt-sel").hidden = !$("tab-optics").classList.contains("active") || is3();
  };
})();

/* The Edge and Full cell tabs: the edge table of the cut face and the whole cell as a network of unit cells and metal.
   The settings live in App.case.edge_cell and App.case.full_cell; they do not change the results of the Run tab. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const W = window.WholeCell = { edge: { job: null, result: null, request: null }, cell: { job: null, result: null, request: null }, designSeq: 0 };
  const clone = o => JSON.parse(JSON.stringify(o));
  const spec = () => A.info.wholecell;
  const f = (x, n) => (x == null || !isFinite(x) ? "–" : Number(x).toFixed(n));
  const sci = x => (x == null || !isFinite(x) ? "–" : Number(x).toExponential(3));
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");

  // ------------------------------------------------------------------ the settings of a case
  function ensure() {
    const c = A.case; if (!c || !A.info) return;
    const sp = spec();
    c.edge_cell = Object.assign(clone(sp.edge_defaults), c.edge_cell || {});
    const fc = Object.assign(clone(sp.fullcell_defaults), c.full_cell || {});
    fc.table = Object.assign(clone(sp.table_defaults), fc.table || {});
    if (!sp.designs.some(d => d.id === fc.design)) fc.design = sp.designs[0].id;
    fc.params = Object.assign(defaults(fc.design), fc.params || {});
    if (!Array.isArray(fc.sizes)) fc.sizes = [];
    W.cutsDropped = 0;
    if (fc.geometry && "cuts" in fc.geometry) { W.cutsDropped = Array.isArray(fc.geometry.cuts) ? fc.geometry.cuts.length : 0; delete fc.geometry.cuts; }
    if (typeof fc.feature_losses !== "boolean") fc.feature_losses = false;
    c.full_cell = fc;
    W.sidesNote = sidesChanged(fc);
  }
  // a chamfered or polygon outline whose edge law is on the x or the y sides only: such an outline gets its share of the
  // perimeter, where runs stored before counted the whole perimeter, so its results differ from them
  function sidesChanged(fc) {
    const o = fc.geometry && fc.geometry.outline;
    return !!o && (+o.chamfer > 0 || (Array.isArray(o.polygon) && o.polygon.length > 0)) && fc.edge_law !== "none" && (fc.edge_sides === "x" || fc.edge_sides === "y");
  }
  function defaults(id) { const d = spec().designs.find(x => x.id === id); const o = {}; d.fields.forEach(x => { o[x.key] = x.default; }); return o; }
  function saved() { A.saveDraft(); markStale(); if (window.Cost) Cost.schedule(); }

  // ------------------------------------------------------------------ inputs bound to an object
  function num(obj, key, opts) {
    opts = opts || {};
    const inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false; inp.setAttribute("inputmode", "decimal");
    const v = obj[key];
    inp.value = v == null ? "" : (typeof v === "number" ? A.plain(v) : String(v));
    inp.addEventListener("input", () => {
      const s = inp.value.trim();
      if (opts.nullable && s === "") { inp.classList.remove("bad"); obj[key] = null; (opts.on || saved)(); return; }
      const n = A.parse(s);
      inp.classList.toggle("bad", isNaN(n));
      obj[key] = isNaN(n) ? inp.value : (opts.integer ? Math.round(n) : n);
      (opts.on || saved)();
    });
    return inp;
  }
  function sel(obj, key, options, labels, on) {
    const s = document.createElement("select");
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = String(o); op.textContent = labels ? labels[i] : String(o); s.appendChild(op); });
    s.value = String(obj[key]);
    s.addEventListener("change", () => { const raw = s.value; obj[key] = typeof options[0] === "number" ? +raw : raw; (on || saved)(); });
    return s;
  }
  function list(obj, key, on) {
    const inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false;
    inp.value = (obj[key] || []).map(A.plain).join(", ");
    inp.addEventListener("input", () => {
      const s = inp.value.trim();
      const nums = s === "" ? [] : s.split(/[,;\s]+/).map(A.parse);
      const bad = nums.some(isNaN); inp.classList.toggle("bad", bad);
      obj[key] = bad ? s : nums; (on || saved)();
    });
    return inp;
  }
  function check(obj, key, label, on) {
    const w = document.createElement("label"); w.className = "check";
    const c = document.createElement("input"); c.type = "checkbox"; c.checked = !!obj[key];
    c.addEventListener("change", () => { obj[key] = c.checked; (on || saved)(); });
    w.appendChild(c); w.appendChild(document.createTextNode(" " + label)); return w;
  }
  const field = (host, label, input, unit, help) => A.field(host, label, input, unit, help);

  // ------------------------------------------------------------------ jobs
  function requestOf(kind) {                        // what a result depends on: the case without its name
    const c = clone(A.case); delete c.name; delete c.description; delete c.tandem; delete c.transient; delete c.luminescence;
    if (kind === "edge") { delete c.full_cell; c.table = clone(A.case.full_cell.table); }
    else if (c.full_cell.edge_law !== "table") delete c.edge_cell;
    return JSON.stringify(c);
  }
  function markStale() {
    ["edge", "cell"].forEach(k => {
      const st = W[k], id = k === "edge" ? "e" : "f";
      const stale = !!st.result && st.request !== requestOf(k === "edge" ? "edge" : "fullcell");
      $(id + "-stale").hidden = !stale;
      $(id + "-results").classList.toggle("stale", stale);
    });
  }
  function steps(host, s) {
    host.innerHTML = "";
    (s.steps || []).forEach(x => {
      const li = document.createElement("li"); li.className = x.state === "done" ? "done" : "run";
      li.textContent = (x.state === "done" ? "✓ " : "… ") + x.name + (x.seconds != null ? " (" + x.seconds.toFixed(2) + " s)" : "");
      host.appendChild(li);
    });
  }
  function error(host, msg) {
    host.innerHTML = "";
    const n = document.createElement("div"); n.className = "note err";
    n.textContent = typeof msg === "object" && msg ? (msg.message || JSON.stringify(msg)) : msg; host.appendChild(n);
    if (msg && typeof msg === "object" && msg.limit) n.insertAdjacentHTML("beforeend", A.limitLink(msg.limit));
  }
  async function runJob(kind) {
    const k = kind === "edge" ? "edge" : "cell", id = kind === "edge" ? "e" : "f", st = W[k];
    if (st.job) return;
    $(id + "-error").innerHTML = ""; $(id + "-steps").innerHTML = "";
    if (kind === "fullcell" && !A.case.full_cell.geometry) { error($(id + "-error"), "The design has no geometry yet: check the design inputs."); return; }
    const req = requestOf(kind);
    let job;
    try { job = await A.postJSON(kind === "edge" ? "/api/edge/run" : "/api/fullcell/run", { case: A.case, force: $(id + "-force").checked }); }
    catch (e) { error($(id + "-error"), e); return; }
    st.job = job; busy(id, true);
    $(id + "-status").textContent = "Running…";
    const s = await A.pollJob(job, { progress: s => { steps($(id + "-steps"), s); $(id + "-status").textContent = (s.state === "running" ? "Running… " : "") + s.elapsed.toFixed(1) + " s"; },
                                     error: m => error($(id + "-error"), m) });
    st.job = null; busy(id, false);
    if (!s) return;
    if (s.state === "cancelled") { $(id + "-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { error($(id + "-error"), s.error); $(id + "-status").textContent = "Stopped."; return; }
    $(id + "-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    st.result = s.result; st.request = req; st.key = s.key;
    if (kind === "edge") drawEdgeResult(); else drawCellResult();
    markStale();
    A.status("Done.");
  }
  function busy(id, b) { $(id + "-run").hidden = b; $(id + "-cancel").hidden = !b; }
  async function cancel(k) { const st = W[k]; if (st.job) { try { await A.postJSON(`/api/jobs/${st.job.id}/cancel`, {}); } catch (e) { /* finished */ } } }
  async function script(kind) {
    try {
      const r = await A.api("POST", kind === "edge" ? "/api/export/edge" : "/api/export/fullcell", { case: A.case });
      A.download(A.safeName() + (kind === "edge" ? "_edge" : "_full_cell") + ".py", r.text, "text/x-python");
    } catch (e) { error($(kind === "edge" ? "e-error" : "f-error"), e); }
  }

  // ------------------------------------------------------------------ Edge tab
  async function edgeCheck() {
    const host = $("e-check"); if (!host || !A.case) return;
    let r;
    try { r = await A.postJSON("/api/edge/check", { case: A.case }); }
    catch (e) { host.innerHTML = ""; error(host, e.message); return; }
    host.innerHTML = "";
    r.items.forEach(x => { const n = document.createElement("div"); n.className = "note " + (x.ok ? "info" : "warn"); n.textContent = x.text; if (x.limit) n.insertAdjacentHTML("beforeend", A.limitLink(x.limit)); host.appendChild(n); });
    $("e-run").disabled = !r.ok; $("e-script").disabled = !r.ok;
    W.edgeOk = r.ok; W.cutNote = r.cut_note || null;
    const was = W.edgeDim; W.edgeDim = r.dimension || "2D";
    if (was !== W.edgeDim) { advEdge(); tableForm(); sketch(); }
    cellEdgeNote();
  }
  function buildEdge() {
    const e = A.case.edge_cell;
    const host = $("e-form"); host.innerHTML = "";
    const wallFields = () => {
      host.innerHTML = "";
      field(host, "Wall described by", sel(e, "wall", ["srh", "j0"], ["Recombination velocity S", "Saturation currents J01, J02"], () => { wallFields(); saved(); }), "",
        "How the cut face recombines: a surface recombination velocity at mid-gap, or saturation current densities per area of the face.");
      if (e.wall === "srh") field(host, "Recombination velocity S", num(e, "s"), "cm/s", "Surface recombination velocity of the cut face (both carriers, mid-gap level).");
      else {
        field(host, "J01 of the wall", num(e, "j01"), "A/cm²", "Saturation current density of the ideality-1 recombination per area of the cut face.");
        field(host, "J02 of the wall", num(e, "j02"), "A/cm²", "Saturation current density of the ideality-2 recombination per area of the cut face.");
      }
      field(host, "Damaged strip width", num(e, "damage_um"), "µm", "Width of a strip next to the wall, through the whole wafer, with a lower lifetime (laser or saw damage). 0: none.");
      field(host, "Damaged strip lifetime", num(e, "damage_tau_us"), "µs", "Lifetime of both carriers in the damaged strip.");
      field(host, "Edge orientation", sel(e, "orientation", ["parallel", "perpendicular"], ["Along the fingers", "Across the fingers"], () => { saved(); sketch(); edgeCheck(); }), "",
        "Along the fingers: the cross-section passes through the columns of the unit cell, as solved. Across the fingers: in a 2D case the surfaces are replaced by their averages over the columns, so the edge current is approximate (within about 10 % on the PERC and TOPCon examples), and an edge zone or bulk defects cannot be used; in a 3D case the strip is the unit cell turned by a quarter turn, which is exact.");
      field(host, "Wall position in the unit cell", sel(e, "wall_side", ["start", "end"], ["At the first column (x = 0)", "At the last column (x = W)"], () => { saved(); sketch(); }), "",
        "Where the cut falls within the period: at the side of the first column of the Geometry tab, or at the side of the last column. When the finger is in the first front column (as in the examples), the first side cuts through the middle of the finger and the last side through the middle of the gap. The Full cell tab's designs put the outline in the middle of a gap, half a finger pitch from the first finger.");
    };
    wallFields();
    tableForm();
    advEdge(); buildZone();
    sketch(); edgeCheck();
  }
  function tableForm() {
    const e = A.case.edge_cell, t = $("e-table-form"); if (!t) return; t.innerHTML = "";
    const gs = document.createElement("select"); gs.id = "e-gen-source";
    [["typed", "Typed, as a short-circuit current"], ["optics", "From the optics of the case"]].forEach(([v, l]) => { const o = document.createElement("option"); o.value = v; o.textContent = l; gs.appendChild(o); });
    gs.value = e.gen_source || "typed";
    gs.addEventListener("change", () => { e.gen_source = gs.value; buildEdge(); saved(); });
    field(t, "Generation", gs, "", "The edge cross-section is solved with a uniform generation through the wafer. Typed: given as the short-circuit current density it would give if every carrier were collected. From the optics of the case: all the carriers that the light of the Optics tab generates in the unit cell at 1 sun (its spectrum, optical model and free-carrier absorption included), spread evenly through the wafer.");
    const jw = field(t, "Generation (as a short-circuit current)", num(e, "jsc_ma"), "mA/cm²", "The edge cross-section is solved with a uniform generation through the wafer, given as the short-circuit current density it would give if every carrier were collected.");
    if ((e.gen_source || "typed") === "optics") jw.style.display = "none";
    const b = document.createElement("button"); b.className = "btn"; b.textContent = "Take from the last run"; b.id = "e-jsc-run";
    b.title = "Use the short-circuit current density of the light I–V of the Run tab";
    b.addEventListener("click", ev => { ev.preventDefault(); const li = (A.result || {}).light_iv; if (!li || li.isc == null) { A.status("No light I–V result yet."); return; } e.jsc_ma = +(li.isc * 1000).toFixed(3); buildEdge(); saved(); });
    jw.querySelector(".inp").appendChild(b);
    field(t, "Highest voltage", num(e, "vmax"), "V", "The table runs from 0 V to this voltage; above it the edge current is extrapolated. It should reach the open-circuit voltage.");
    if (W.edgeDim === "3D") {
      const p = document.createElement("p"); p.className = "hint"; p.id = "e-nodes-3d";
      p.textContent = "The 3D edge table has its own voltages, 0.025 V apart from 0 V to the highest voltage; between them the edge current is interpolated.";
      t.appendChild(p);
    } else field(t, "Voltages", num(e, "points", { integer: true }), "", "Number of voltages, evenly spaced from 0 V.");
    field(t, "Illumination levels", list(e, "suns"), "suns", "Levels at which the table is solved, rising, for example 0, 1. Between them the edge current is interpolated linearly.");
  }
  function advEdge() {
    const e = A.case.edge_cell, a = $("e-adv-form"); if (!a) return; a.innerHTML = "";
    field(a, "Unit cells in the strip", num(e, "periods", { integer: true, on: () => { saved(); sketch(); } }), "", "Unit cells laid side by side between the wall and the closing mirror. The strip must be wider than a few diffusion lengths.");
    if (W.edgeDim === "3D")
      field(a, "Mesh level of the 3D strip", sel(e, "level_3d", [0, 1, 2], ["0 (coarse)", "1", "2 (fine)"]), "", "Each level halves the mesh spacing in all three directions; a table at level 1 takes about fifty times as long as at level 0. Against level 1, level 0 differs by up to 1.9 % up to 0.6 V and 3.5 % at 0.65 V for a cell with rear point contacts, and by up to 1.1 % for an IBC cell with point contacts.");
    else
      field(a, "Mesh level", sel(e, "level", [0, 1, 2, 3], ["0 (coarse)", "1", "2", "3 (fine)"]), "", "Each level halves the mesh spacing; the run time grows about fourfold per level.");
  }
  // the edge zone: a list of columns for the front and the rear, from the wall inwards
  const ZCOLS = [["width", "Width"], ["unit", "Unit", ["mm", "%"]], ["contact", "Contact (mΩ·cm²)"], ["sheet", "Sheet (Ω/sq)"], ["j01", "J01 (fA/cm²)"],
    ["j02", "J02 (nA/cm²)"], ["gsh", "Gsh (mS/cm²)"], ["transmission", "Transmission"]];
  const ZHELP = { width: "Width of the column, in mm or in % of the unit-cell width.", unit: "mm, or % of the unit-cell width.",
    contact: "Contact resistivity of a contact in this column; 0: no contact.", sheet: "Sheet resistance of the diffused layer: above 0 a p-type layer, below 0 an n-type layer, 0 none.",
    j01: "Saturation current density of the ideality-1 recombination of the surface.", j02: "Saturation current density of the ideality-2 recombination of the surface.",
    gsh: "Shunt conductance of the surface.", transmission: "Fraction of the light that reaches the column (a frame of metal shades it); front columns only, 1 on the rear." };
  function zoneTotal(cols, wmm) { return (cols || []).reduce((t, c) => t + (c.unit === "%" ? (+c.width || 0) * wmm / 100 : (+c.width || 0)), 0); }
  function unitWidthMm() { const p = A.preview; return (p && p.fitted && p.fitted.front) ? p.fitted.front.reduce((a, b) => a + b, 0) : +A.case.device.width_mm || 1; }
  function buildZone() {
    const host = $("e-zone"); if (!host) return; host.innerHTML = "";
    const e = A.case.edge_cell;
    const on = !!(e.zone && e.zone.on);
    const box = document.createElement("label"); box.className = "check";
    const cb = document.createElement("input"); cb.type = "checkbox"; cb.id = "e-zone-on"; cb.checked = on;
    cb.addEventListener("change", () => { if (cb.checked) { e.zone = Object.assign(clone(spec().zone_default), e.zone || {}, { on: true }); } else if (e.zone) e.zone.on = false; buildZone(); saved(); sketch(); edgeCheck(); });
    box.appendChild(cb); box.appendChild(document.createTextNode(" An edge zone lies between the wall and the first unit cell")); host.appendChild(box);
    if (!on) return;
    const z = e.zone;
    const f = document.createElement("div"); f.className = "fields"; host.appendChild(f);
    field(f, "Lifetime in the zone", num(z, "tau_us", { nullable: true, on: () => { saved(); } }), "µs", "Bulk lifetime of both carriers in the zone (a damaged or differently processed strip). Empty: the lifetime of the wafer.");
    ["front", "rear"].forEach(side => {
      const h = document.createElement("h4"); h.textContent = (side === "front" ? "Front" : "Rear") + " columns, from the wall inwards"; host.appendChild(h);
      const t = document.createElement("table"); t.className = "grid"; t.dataset.zone = side;
      const hr = document.createElement("tr"); ZCOLS.forEach(c => { const th = document.createElement("th"); th.textContent = c[1]; th.title = ZHELP[c[0]]; hr.appendChild(th); }); hr.appendChild(document.createElement("th")); t.appendChild(hr);
      z[side].forEach((col, i) => {
        const tr = document.createElement("tr");
        ZCOLS.forEach(c => {
          const td = document.createElement("td");
          const inp = Array.isArray(c[2]) ? sel(col, c[0], c[2], null, () => { saved(); sketch(); zoneSum(); }) : num(col, c[0], { on: () => { saved(); sketch(); zoneSum(); } });
          if (side === "rear" && c[0] === "transmission") { inp.disabled = true; col.transmission = 1; }
          inp.title = ZHELP[c[0]]; td.appendChild(inp); tr.appendChild(td);
        });
        const td = document.createElement("td"); const b = document.createElement("button"); b.className = "btn"; b.textContent = "Remove";
        b.disabled = z[side].length <= 1;
        b.addEventListener("click", ev => { ev.preventDefault(); z[side].splice(i, 1); buildZone(); saved(); sketch(); edgeCheck(); }); td.appendChild(b); tr.appendChild(td);
        t.appendChild(tr);
      });
      host.appendChild(t);
      const add = document.createElement("button"); add.className = "btn"; add.textContent = "Add a column"; add.dataset.zoneAdd = side;
      add.addEventListener("click", ev => { ev.preventDefault(); z[side].push(clone(spec().zone_column_default)); buildZone(); saved(); sketch(); edgeCheck(); });
      host.appendChild(add);
    });
    const sum = document.createElement("p"); sum.className = "hint"; sum.id = "e-zone-sum"; host.appendChild(sum);
    zoneSum();
  }
  function zoneSum() {
    const z = A.case.edge_cell.zone, n = $("e-zone-sum"); if (!z || !n) return;
    const w = unitWidthMm(), a = zoneTotal(z.front, w), b = zoneTotal(z.rear, w);
    n.textContent = "Zone width: front " + A.plain(+a.toFixed(4)) + " mm, rear " + A.plain(+b.toFixed(4)) + " mm" +
      (Math.abs(a - b) > 1e-9 * Math.max(a, b, 1e-12) ? " — both must give the same zone width." : ".");
    n.classList.toggle("warn", Math.abs(a - b) > 1e-9 * Math.max(a, b, 1e-12));
  }
  function sketch() {
    const host = $("e-sketch"); if (!host || !A.case) return;
    host.innerHTML = "";
    const e = A.case.edge_cell, p = A.preview, c = A.case;
    const n = Math.max(1, Math.min(16, +e.periods || 1));
    const Wd = 420, H = 150, mx = 30, top = 30, th = 70, iw = Wd - mx - 16, ink = A.css("--chart-ink");
    const svg = E("svg", { viewBox: `0 0 ${Wd} ${H}`, "font-family": "Arial, sans-serif" });
    svg.appendChild(E("rect", { x: mx, y: top, width: iw, height: th, fill: "#c9d3dc", stroke: ink }));
    // the edge zone, between the wall and the first unit cell, drawn to scale against the periods (at least 8 % of the strip)
    const z = (e.zone && e.zone.on) ? e.zone : null, wmm = unitWidthMm();
    const zw = z ? Math.max(zoneTotal(z.front, wmm), zoneTotal(z.rear, wmm)) : 0;
    const zpx = z && zw > 0 ? Math.min(0.6 * iw, Math.max(0.08 * iw, iw * zw / (zw + n * wmm))) : 0;
    const x0 = mx + zpx, pw = (iw - zpx) / n;
    if (zpx) {
      svg.appendChild(E("rect", { x: mx, y: top, width: zpx, height: th, fill: z.tau_us ? "#e8c9a0" : "#d6dde3", stroke: ink, "stroke-width": 0.6, "data-kind": "zone" }));
      [["front", top, true], ["rear", top + th, false]].forEach(([side, y, up]) => {
        const tot = zoneTotal(z[side], wmm) || 1; let x = mx;
        z[side].forEach(col => {
          const w = (col.unit === "%" ? (+col.width || 0) * wmm / 100 : (+col.width || 0)) / tot * zpx;
          const fill = +col.contact > 0 ? "#7f7f7f" : (side === "front" && +col.transmission < 1 ? "#404040" : "#9ecae1");
          svg.appendChild(E("rect", { x, y: up ? y - 6 : y, width: Math.max(1, w), height: 6, fill, stroke: ink, "stroke-width": 0.4, "data-kind": "zone-" + side }));
          x += w;
        });
      });
      svg.appendChild(E("line", { x1: x0, y1: top, x2: x0, y2: top + th, stroke: ink, "stroke-width": 0.8 }));
      svg.appendChild(E("text", { x: mx + zpx / 2, y: top + th / 2 + 4, "font-size": 10, fill: ink, "text-anchor": "middle" }, "zone"));
    }
    const widths = s => (p && p.fitted && p.fitted[s]) ? p.fitted[s] : [1, 1, 1, 1, 1];
    const draw = (side, y, up) => {
      const ws = widths(side), tot = ws.reduce((a, b) => a + b, 0) || 1, cols = (c[side] || {}).columns || [];
      for (let k = 0; k < n; k++) {
        const flip = (k % 2 === 1) !== (e.wall_side === "end");
        let x = x0 + k * pw;
        const order = ws.map((w, i) => i); if (flip) order.reverse();
        order.forEach(i => {
          const w = ws[i] / tot * pw, col = cols[i] || {};
          if ((e.orientation === "parallel" || W.edgeDim === "3D") && +col.contact > 0) svg.appendChild(E("rect", { x, y: up ? y - 6 : y, width: Math.max(1, w), height: 6, fill: "#7f7f7f", stroke: ink, "stroke-width": 0.4 }));
          x += w;
        });
        if (k) svg.appendChild(E("line", { x1: x0 + k * pw, y1: top, x2: x0 + k * pw, y2: top + th, stroke: ink, "stroke-dasharray": "3 3", "stroke-width": 0.6 }));
      }
      if (e.orientation !== "parallel" && W.edgeDim !== "3D") svg.appendChild(E("rect", { x: x0, y: up ? y - 4 : y, width: iw - zpx, height: 4, fill: "#b0b0b0", stroke: "none" }));
    };
    draw("front", top, true); draw("rear", top + th, false);
    const dmg = +e.damage_um > 0 ? Math.min(iw, Math.max(3, (+e.damage_um * 1e-3) / (((p && p.fitted) ? p.fitted.front.reduce((a, b) => a + b, 0) : c.device.width_mm) * n) * iw)) : 0;
    if (dmg) svg.appendChild(E("rect", { x: mx, y: top, width: dmg, height: th, fill: "#d62728", "fill-opacity": 0.25, stroke: "none", "data-kind": "damage" }));
    svg.appendChild(E("line", { x1: mx, y1: top - 8, x2: mx, y2: top + th + 8, stroke: "#d62728", "stroke-width": 3, "data-kind": "wall" }));
    svg.appendChild(E("text", { x: mx - 4, y: top - 12, "font-size": 11, fill: ink, "text-anchor": "start" }, "wall"));
    svg.appendChild(E("text", { x: mx + iw, y: top - 12, "font-size": 11, fill: ink, "text-anchor": "end" }, "mirror"));
    svg.appendChild(E("text", { x: mx + iw / 2, y: top + th + 26, "font-size": 11, fill: ink, "text-anchor": "middle" },
      (zpx ? "zone and " : "") + n + (W.edgeDim === "3D" ? " 3D unit cell" : " unit cell") + (n === 1 ? "" : "s") +
      (e.orientation === "parallel" ? ", cut along the fingers" : (W.edgeDim === "3D" ? ", cut across the fingers" : ", cut across the fingers (averaged surfaces)"))));
    host.appendChild(svg);
  }
  function panel(host, title) {
    const p = document.createElement("div"); p.className = "panel";
    const h = document.createElement("header"); const t = document.createElement("span"); t.textContent = title; h.appendChild(t);
    const c = document.createElement("div"); c.className = "chart";
    const b = document.createElement("button"); b.className = "btn"; b.textContent = "PNG"; b.title = "Save this figure as an image";
    b.addEventListener("click", () => Charts.toPNG(c, A.safeName() + "_" + title.replace(/[^A-Za-z0-9]+/g, "_"))); h.appendChild(b);
    p.appendChild(h); p.appendChild(c); host.appendChild(p); return c;
  }
  function tile(host, label, value, detail) {
    const d = document.createElement("div"); d.className = "tile";
    d.innerHTML = "<div class='l'></div><div class='v'></div><div class='d'></div>";
    d.children[0].textContent = label; d.children[1].textContent = value; d.children[2].textContent = detail || "";
    host.appendChild(d);
  }
  // the Full cell tab's note when the Edge tab's cut does not match the outline of the designs (from the Edge tab's check)
  function cellEdgeNote() {
    const n = $("f-cut-note"); if (!n) return;
    const fc = (A.case || {}).full_cell || {};
    const on = fc.edge_law === "table" && !!W.cutNote;
    n.hidden = !on; n.textContent = on ? W.cutNote : "";
  }
  function warnings(host, w, lims) {
    host.innerHTML = "";
    if (w && w.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings</b><br>" + w.map(x => A.withLimit(x, (lims || {})[x])).join("<br>"); host.appendChild(n); }
  }
  function drawEdgeResult() {
    const r = W.edge.result; if (!r) return;
    $("e-empty").hidden = true; $("e-results").hidden = false; $("e-csv").disabled = false;
    const tl = $("e-tiles"); tl.innerHTML = "";
    if (r.fit && !r.fit.error) {
      tile(tl, "Edge J0 (A/cm)", sci(r.fit.j0e), "fitted to the dark edge current, " + r.fit.v_lo + "–" + f(r.fit.v_hi, 2) + " V");
      tile(tl, "Edge ideality factor", f(r.fit.n_e, 3), "largest deviation of the fit " + f(100 * r.fit.residual, 1) + " %");
    }
    const fw = r.fit_window;
    if (fw && !fw.error) {
      tile(tl, "Edge J0, best window (A/cm)", sci(fw.j0e), "the " + A.plain(fw.width) + " V window where the diode law fits best: " + f(fw.v_lo, 3) + "–" + f(fw.v_hi, 3) + " V");
      tile(tl, "Ideality factor, best window", f(fw.n_e, 3), "largest deviation of the fit " + f(100 * fw.residual, 2) + " %");
    }
    if (r.unit) {
      tile(tl, "Edge current at the maximum-power voltage", f(r.ie_at_vmp * 1e6, 3), "µA per cm of edge, at " + f(r.unit.vmp, 4) + " V and 1 sun");
      tile(tl, "Unit cell", f(r.unit.voc, 4) + " V", "open-circuit voltage; " + f(r.unit.jsc * 1000, 2) + " mA/cm² at short circuit (series resistance 0)");
    }
    const ws = (r.warnings || []).slice();
    if (r.fit && r.fit.error) ws.push(r.fit.error);
    if (r.fit_window && r.fit_window.error) ws.push(r.fit_window.error);
    if (r.unit_error) ws.push(r.unit_error);
    warnings($("e-warnings"), ws, r.warning_limits);
    const g = $("e-grid"); g.innerHTML = "";
    const t = r.table, S = Charts.SERIES;
    const dark = t.suns.indexOf(0);
    if (dark >= 0) {
      const xs = [], ys = [];
      t.v.forEach((v, i) => { if (v > 0 && t.i_e[dark][i] < 0) { xs.push(v); ys.push(-t.i_e[dark][i]); } });
      const series = [{ name: "dark, solved", x: xs, y: ys, markers: true, line: false, color: S[0] }];
      if (r.fit && !r.fit.error) {
        const fx = [], fy = []; for (let k = 0; k <= 40; k++) { const v = xs[0] + (xs[xs.length - 1] - xs[0]) * k / 40; fx.push(v); fy.push(r.fit.j0e * Math.expm1(v / (r.fit.n_e * 0.025693 * (A.case.device.temperature_c + 273.15) / 298.15))); }
        series.push({ name: "diode fit", x: fx, y: fy, color: S[1], dash: "5 3" });
      }
      if (fw && !fw.error) {
        const vt = 0.025693 * (A.case.device.temperature_c + 273.15) / 298.15, fx = [], fy = [];
        for (let k = 0; k <= 40; k++) { const v = fw.v_lo + (fw.v_hi - fw.v_lo) * k / 40; fx.push(v); fy.push(fw.j0e * Math.expm1(v / (fw.n_e * vt))); }
        series.push({ name: "diode fit, best window", x: fx, y: fy, color: S[2] });
      }
      Charts.line(panel(g, "Dark edge current"), { series, xlabel: "Voltage (V)", ylabel: "|Iₑ| (A per cm of edge)", ylog: true, height: 300 });
    }
    const series = t.suns.map((s, k) => ({ name: A.plain(s) + (s === 1 ? " sun" : " suns"), x: t.v, y: t.i_e[k].map(v => v * 1e6), color: S[k % S.length], markers: true }));
    Charts.line(panel(g, "Edge current"), { series, xlabel: "Voltage (V)", ylabel: "Iₑ (µA per cm of edge)", height: 300, ypad: true,
      vlines: r.unit ? [{ x: r.unit.vmp, label: "unit cell Vmp" }] : [] });
    if (r.share) {
      Charts.line(panel(g, "Edge share of a square cell (first estimate)"), { series: [{ name: "edge power ÷ unit-cell power at Vmp", x: r.share.map(x => x.side_cm), y: r.share.map(x => x.percent), markers: true, color: S[2] }],
        xlabel: "Side of a square cell (cm)", ylabel: "Edge loss (% of the power)", height: 300 });
      const n = document.createElement("p"); n.className = "hint";
      n.textContent = "First estimate: the edge current at the unit cell's maximum-power voltage times the perimeter, against the power of the area, with no metal grid and no change of the operating point. The Full cell tab solves it with the grid.";
      g.appendChild(n);
    }
  }
  function edgeCSV() {
    const t = (W.edge.result || {}).table; if (!t) return;
    const rows = ["illumination (suns),voltage (V),edge current (A/cm)"];
    t.suns.forEach((s, k) => t.v.forEach((v, i) => rows.push([s, v, t.i_e[k][i]].join(","))));
    A.download(A.safeName() + "_edge_table.csv", rows.join("\n") + "\n", "text/csv");
  }

  // ------------------------------------------------------------------ Full cell tab
  function design() { return spec().designs.find(d => d.id === A.case.full_cell.design); }
  function buildCell() {
    const fc = A.case.full_cell, sp = spec();
    const dr = $("f-design-row"); dr.innerHTML = "";
    const groups = [["cell", "Whole cells"], ["tco", "Conducting sheets and single lines"]];
    const s = document.createElement("select"); s.id = "f-design";
    groups.forEach(([g, label]) => {
      const og = document.createElement("optgroup"); og.label = label;
      sp.designs.filter(d => d.group === g).forEach(d => { const o = document.createElement("option"); o.value = d.id; o.textContent = d.name; og.appendChild(o); });
      s.appendChild(og);
    });
    s.value = fc.design;
    s.addEventListener("change", () => { fc.design = s.value; fc.params = defaults(fc.design); fc.edited = false; fc.sizes = []; W.cutsDropped = 0; W.sidesNote = false; buildCell(); saved(); remakeGeometry(); });
    field(dr, "Design", s, "", "The layout of the metal and of the conducting layers. Each design builds the geometry the network is made of.");
    $("f-desc").textContent = design().text;
    $("f-edited").hidden = !fc.edited;
    const cn = $("f-cuts-note"), nc = W.cutsDropped || 0; cn.hidden = !nc;
    cn.textContent = nc ? (nc === 1 ? "This case had 1 cut in its cell geometry." : "This case had " + nc + " cuts in its cell geometry.") +
      " Cuts are no longer part of the geometry and were left out. A half or a segmented cell is made by giving the cell the smaller size." : "";
    const sn = $("f-sides-note"); sn.hidden = !W.sidesNote;
    sn.textContent = W.sidesNote ? "This case has a chamfered or polygon outline with the edge on the x or the y sides only. Such an outline now gets its own share of the perimeter, where earlier runs counted the whole perimeter, so its results differ from runs stored with it." : "";
    const host = $("f-form"); host.innerHTML = "";
    const adv = $("f-adv-form"); adv.innerHTML = "";
    design().fields.forEach(x => {
      const target = x.advanced ? adv : host;
      let inp;
      if (x.when && !Object.entries(x.when).every(([k, v]) => fc.params[k] === v)) return;
      const rebuild = design().fields.some(y => y.when && x.key in y.when);
      if (x.kind === "select") inp = sel(fc.params, x.key, x.options, x.labels, () => { saved(); if (rebuild) buildCell(); remakeGeometry(); });
      else inp = num(fc.params, x.key, { integer: x.kind === "int", on: () => { saved(); remakeGeometry(); } });
      const w = field(target, x.label, inp, x.unit, x.help); w.dataset.key = x.key;
      if (fc.edited) { inp.disabled = true; w.style.opacity = 0.55; }
    });
    const ed = $("f-edge"); ed.innerHTML = "";
    const edgeFields = () => {
      ed.innerHTML = "";
      field(ed, "Edge", sel(fc, "edge_law", ["none", "diode", "table"], ["None (mirror planes all round)", "Diode law (J0 per length)", "The edge table of the Edge tab"],
        () => { edgeFields(); saved(); }), "", "How the outline of the cell recombines: not at all, by a diode law with a saturation current per length of edge, or by the edge table of the Edge tab.");
      if (fc.edge_law === "diode") {
        field(ed, "Edge J0", num(fc, "edge_j0"), "A/cm", "Saturation current per length of edge.");
        field(ed, "Edge ideality factor", num(fc, "edge_n"), "", "Ideality factor of the edge diode.");
      }
      if (fc.edge_law !== "none") field(ed, "Edges", sel(fc, "edge_sides", ["all", "x", "y"], ["All sides", "The fingers' ends only (left and right)", "Along the fingers only (bottom and top)"]), "",
        "Which faces of the outline carry the edge law.");
      field(ed, "Illumination", num(fc, "illumination"), "suns", "Light on the whole cell, as a multiple of the illumination of the Optics tab.");
      const flc = check(fc, "feature_losses", "Also the shading, contact and edge losses (three more runs of the network)", () => { saved(); });
      flc.dataset.help = "Each loss is the difference between this cell and the same cell without that feature: no shading of the metal, contacts with no resistance, no edge recombination. Each needs one more run of the network.";
      ed.appendChild(flc);
      const note = $("f-edge-note");
      note.textContent = fc.edge_law === "table"
        ? "Both tables are made with the physics of the case, and one edge table serves every side of the outline, in the orientation chosen in the Edge tab. A frame line that the edge zone of the Edge tab describes is marked \"in edge zone\" in the geometry tables: it keeps its resistance and adds no shading of its own."
        : "The unit-cell table is made with the physics of the case.";
      if (fc.edge_law === "table" && W.edgeOk === false) note.textContent += " This case has no edge table (see the Edge tab).";
      cellEdgeNote();
      if (fc.edge_law === "table") edgeCheck();
    };
    edgeFields();
    const tf = $("f-table-form"); tf.innerHTML = "";
    field(tf, "Highest voltage", num(fc.table, "vmax"), "V", "The unit-cell table runs from 0 V to this voltage; it must lie above the open-circuit voltage.");
    field(tf, "Voltages", num(fc.table, "points", { integer: true }), "", "Number of voltages, evenly spaced from 0 V. Between them the current is interpolated (monotone cubic).");
    field(tf, "Illumination levels", list(fc.table, "suns"), "suns", "Levels at which the unit cell is solved, rising; they must cover the illumination of every patch (shaded patches are below 1 sun).");
    const sf = $("f-size-form"); sf.innerHTML = "";
    field(sf, "Square cell sides", list(fc, "sizes"), "cm", "Up to 12 side lengths: the design is built again as a square cell of each side and solved with the same tables. Empty: no study. Whole-cell designs only.");
    remakeTables(); drawTop(); summary();
    if (!fc.geometry) remakeGeometry();
  }
  async function remakeGeometry() {
    const fc = A.case.full_cell; if (fc.edited) return;
    const seq = ++W.designSeq;
    try {
      const r = await A.postJSON("/api/fullcell/design", { design: fc.design, params: fc.params, case: A.case });
      if (seq !== W.designSeq) return;
      if (r.error) throw new Error(r.error);
      fc.geometry = r.geometry; W.pitch = r.pitch_cm; $("f-design-error").innerHTML = "";
      A.saveDraft(); markStale(); if (window.Cost) Cost.schedule();
      remakeTables(); drawTop(); summary(r.summary);
    } catch (e) {
      if (seq !== W.designSeq) return;
      error($("f-design-error"), e.message);
    }
  }
  W.remakeGeometry = remakeGeometry;
  function summary(sm) {
    const g = A.case.full_cell.geometry, host = $("f-summary"); if (!host) return;
    if (!g) { host.textContent = ""; return; }
    const fam = {}; (g.lines || []).forEach(l => { fam[l.family] = (fam[l.family] || 0) + 1; });
    host.textContent = "Cell " + A.plain(g.outline.lx) + " × " + A.plain(g.outline.ly) + " cm; lattice " + g.ny + " rows × " + g.nx + " columns; " +
      Object.entries(fam).map(([k, v]) => v + " " + k + (v === 1 ? "" : "s")).join(", ") +
      (g.sheets.length ? "; " + g.sheets.length + " conducting sheet" + (g.sheets.length === 1 ? "" : "s") : "") +
      (g.pads.length ? "; " + g.pads.length + " pad" + (g.pads.length === 1 ? "" : "s") : "") +
      (W.pitch ? ". Finger pitch " + A.plain(+(W.pitch * 10).toFixed(4)) + " mm (twice the unit-cell width)." : ".");
  }
  // top view of the geometry: outline, sheets, lines, pads; y upwards
  function drawTop() {
    const host = $("f-draw"); if (!host) return;
    host.innerHTML = "";
    const g = A.case.full_cell.geometry; if (!g) return;
    const o = g.outline, Wd = 420, m = 26, iw = Wd - 2 * m;
    const sc = iw / Math.max(o.lx, o.ly), H = o.ly * sc + 2 * m + 14, ink = A.css("--chart-ink");
    const X = x => m + x * sc, Y = y => m + (o.ly - y) * sc;
    const svg = E("svg", { viewBox: `0 0 ${Wd} ${H}`, "font-family": "Arial, sans-serif", id: "f-top" });
    const verts = o.polygon && o.polygon.length ? o.polygon : (o.chamfer > 0 ? [[o.chamfer, 0], [o.lx - o.chamfer, 0], [o.lx, o.chamfer], [o.lx, o.ly - o.chamfer], [o.lx - o.chamfer, o.ly], [o.chamfer, o.ly], [0, o.ly - o.chamfer], [0, o.chamfer]]
      : [[0, 0], [o.lx, 0], [o.lx, o.ly], [0, o.ly]]);
    svg.appendChild(E("polygon", { points: verts.map(p => X(p[0]).toFixed(2) + "," + Y(p[1]).toFixed(2)).join(" "), fill: "#c9d3dc", stroke: ink, "data-kind": "outline" }));
    (g.sheets || []).forEach(s => svg.appendChild(E("rect", { x: X(s.x0), y: Y(s.y1), width: (s.x1 - s.x0) * sc, height: (s.y1 - s.y0) * sc, fill: "#2ca02c", "fill-opacity": 0.18, stroke: "#2ca02c", "stroke-width": 0.6, "data-kind": "sheet" })));
    const col = l => l.grid === "rear_p" ? "#ff7f0e" : l.grid === "rear_n" ? "#1f77b4" : l.grid === "rear" ? "#8c564b" : "#4d4d4d";
    (g.lines || []).forEach(l => {
      const w = l.w0 ? Math.max(0.6, l.w0 * sc) : (/bus|wire/.test(l.family) ? 2 : 0.8);
      svg.appendChild(E("line", { x1: X(l.x0), y1: Y(l.y0), x2: X(l.x1), y2: Y(l.y1), stroke: col(l), "stroke-width": Math.min(w, 6), "stroke-dasharray": l.grid === "rear" ? "4 2" : "none",
        "data-kind": "line", "data-family": l.family }));
      if (l.feed && l.feed !== "none") {
        const ends = l.feed === "start" ? [[l.x0, l.y0]] : l.feed === "end" ? [[l.x1, l.y1]] : l.feed === "both" ? [[l.x0, l.y0], [l.x1, l.y1]] : [];
        ends.forEach(p => svg.appendChild(E("rect", { x: X(p[0]) - 3, y: Y(p[1]) - 3, width: 6, height: 6, fill: "#d62728", "data-kind": "feed" })));
      }
    });
    (g.pads || []).forEach(p => svg.appendChild(E("circle", { cx: X(p.x), cy: Y(p.y), r: 3.5, fill: p.terminal === "plus" ? "#d62728" : "#1f77b4", "data-kind": "pad" })));
    svg.appendChild(E("text", { x: m + iw / 2, y: H - 6, "text-anchor": "middle", "font-size": 11, fill: ink }, "x: " + A.plain(o.lx) + " cm, y: " + A.plain(o.ly) + " cm"));
    host.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "hint";
    lg.innerHTML = "<span style='color:#4d4d4d'>■</span> front metal &nbsp;<span style='color:#8c564b'>■</span> rear metal &nbsp;<span style='color:#ff7f0e'>■</span> p &nbsp;<span style='color:#1f77b4'>■</span> n &nbsp;" +
      "<span style='color:#2ca02c'>■</span> conducting sheet &nbsp;<span style='color:#d62728'>■</span> connection to the terminal";
    host.appendChild(lg);
  }
  // editable tables of the geometry (Advanced)
  const LINE_COLS = [["family", "Name", "text"], ["x0", "x0 (cm)"], ["y0", "y0 (cm)"], ["x1", "x1 (cm)"], ["y1", "y1 (cm)"], ["w0", "width start (cm)"], ["w1", "width end (cm)", "null"],
    ["height", "height (cm)"], ["area", "area (cm²)", "null"], ["rho", "ρ (Ω·cm)"], ["c", "shape c"], ["r_lin", "r_lin (Ω/cm)", "null"],
    ["contact", "contact", ["table", "tlm", "rho_c", "none"]], ["rho_c", "ρc (Ω·cm²)"], ["one_sided", "one-sided", "bool"], ["grid", "grid", ["front", "rear", "rear_p", "rear_n"]],
    ["feed", "feed", ["none", "start", "end", "both", "all"]], ["r_feed", "feed R (Ω)", "null"], ["shade_width", "shading width (cm)", "null"], ["on_boundary", "on boundary", "bool"],
    ["in_edge_zone", "in edge zone", "bool"]];
  const SHEET_COLS = [["x0", "x0 (cm)"], ["y0", "y0 (cm)"], ["x1", "x1 (cm)"], ["y1", "y1 (cm)"], ["r_sheet", "R (Ω/sq)"], ["grid", "grid", ["front", "rear"]], ["directions", "directions", ["xy", "x", "y"]], ["feed", "fed sides", "list"]];
  const PAD_COLS = [["x", "x (cm)"], ["y", "y (cm)"], ["grid", "grid", ["front", "rear", "rear_p", "rear_n"]], ["terminal", "terminal", ["plus", "minus"]]];
  const NEW = { lines: { family: "line", x0: 0, y0: 0, x1: 1, y1: 0, w0: 0, w1: null, height: 0, area: null, rho: 0, c: 1, r_lin: 0.1, contact: "table", rho_c: 0, one_sided: false, grid: "front", feed: "none", r_feed: null, shade_width: 0, on_boundary: false, in_edge_zone: false },
    sheets: { x0: 0, y0: 0, x1: 1, y1: 1, r_sheet: 50, grid: "front", directions: "xy", feed: [] }, pads: { x: 0, y: 0, grid: "front", terminal: "plus" } };
  function edited() {
    const fc = A.case.full_cell;
    if (!fc.edited) { fc.edited = true; fc.sizes = []; buildCell(); }
    saved(); drawTop(); summary();
    clearTimeout(W.checkTimer);
    W.checkTimer = setTimeout(async () => {
      try { const r = await A.postJSON("/api/fullcell/check", { geometry: fc.geometry }); if (r.error) throw new Error(r.error); $("f-design-error").innerHTML = ""; }
      catch (e) { error($("f-design-error"), e.message); }
    }, 300);
  }
  function cellInput(obj, key, kind) {
    if (Array.isArray(kind)) return sel(obj, key, kind, null, edited);
    if (kind === "bool") { const c = document.createElement("input"); c.type = "checkbox"; c.checked = !!obj[key]; c.addEventListener("change", () => { obj[key] = c.checked; edited(); }); return c; }
    if (kind === "text") { const t = document.createElement("input"); t.type = "text"; t.value = obj[key]; t.addEventListener("input", () => { obj[key] = t.value; edited(); }); return t; }
    if (kind === "list") {
      const t = document.createElement("input"); t.type = "text"; t.value = (obj[key] || []).join(", "); t.placeholder = "left, right, bottom, top";
      t.addEventListener("input", () => { obj[key] = t.value.split(/[,;\s]+/).map(x => x.trim()).filter(Boolean); edited(); }); return t;
    }
    return num(obj, key, { nullable: kind === "null", on: edited });
  }
  function table(host, title, arr, cols, kind) {
    const h = document.createElement("h4"); h.textContent = title + " (" + arr.length + ")"; host.appendChild(h);
    const wrap = document.createElement("div"); wrap.className = "tablewrap"; wrap.style.maxHeight = "260px"; wrap.style.overflow = "auto";
    const t = document.createElement("table"); t.className = "grid"; t.dataset.table = kind;
    const hr = document.createElement("tr"); cols.forEach(c => { const th = document.createElement("th"); th.textContent = c[1]; hr.appendChild(th); }); hr.appendChild(document.createElement("th")); t.appendChild(hr);
    arr.forEach((row, i) => {
      const tr = document.createElement("tr");
      cols.forEach(c => { const td = document.createElement("td"); td.appendChild(cellInput(row, c[0], c[2])); tr.appendChild(td); });
      const td = document.createElement("td"); const b = document.createElement("button"); b.className = "btn"; b.textContent = "Remove";
      b.addEventListener("click", () => { arr.splice(i, 1); remakeTables(); edited(); }); td.appendChild(b); tr.appendChild(td);
      t.appendChild(tr);
    });
    wrap.appendChild(t); host.appendChild(wrap);
    const add = document.createElement("button"); add.className = "btn"; add.textContent = "Add"; add.dataset.add = kind;
    add.addEventListener("click", () => { arr.push(clone(NEW[kind])); remakeTables(); edited(); });
    host.appendChild(add);
  }
  function remakeTables() {
    const host = $("f-tables"); if (!host) return;
    host.innerHTML = "";
    const g = A.case.full_cell.geometry; if (!g) return;
    const top = document.createElement("div"); top.className = "fields";
    field(top, "Width lx", num(g.outline, "lx", { on: edited }), "cm");
    field(top, "Length ly", num(g.outline, "ly", { on: edited }), "cm");
    field(top, "Corner chamfer", num(g.outline, "chamfer", { on: edited }), "cm");
    field(top, "Lattice columns", num(g, "nx", { integer: true, on: () => { g.x_edges = null; edited(); } }), "");
    field(top, "Lattice rows", num(g, "ny", { integer: true, on: () => { g.y_edges = null; edited(); } }), "");
    host.appendChild(top);
    const notes = [];
    if (g.outline.polygon) notes.push("The outline is a polygon of " + g.outline.polygon.length + " corners.");
    if (g.x_edges || g.y_edges) notes.push("The lattice is not uniform (set by the design); changing the number of columns or rows makes it uniform.");
    if (Array.isArray(g.maps.illumination) || Array.isArray(g.maps.extra_shading)) notes.push("The illumination and shading of each patch come from the design" +
      (Array.isArray(g.maps.extra_shading) ? " (the busbars' shading)" : "") + "; they are kept as long as the lattice is unchanged.");
    if (notes.length) { const p = document.createElement("p"); p.className = "hint"; p.textContent = notes.join(" "); host.appendChild(p); }
    table(host, "Lines", g.lines, LINE_COLS, "lines");
    table(host, "Conducting sheets", g.sheets, SHEET_COLS, "sheets");
    table(host, "Pads", g.pads, PAD_COLS, "pads");
  }
  function topMap(host, mp) {
    const nx = mp.x.length - 1, ny = mp.y.length - 1, x0 = mp.x[0], x1 = mp.x[nx], y0 = mp.y[0], y1 = mp.y[ny];
    const Wd = Math.max(380, host.clientWidth || 480), m = { l: 60, r: 82, t: 12, b: 46 }, iw = Wd - m.l - m.r;
    const ih = Math.min(420, iw * (y1 - y0) / (x1 - x0)), H = m.t + ih + m.b, ink = Charts.ink();
    let lo = Infinity, hi = -Infinity;
    mp.values.forEach(r => r.forEach(v => { if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }));
    if (!isFinite(lo)) { lo = 0; hi = 1; }
    const cv = document.createElement("canvas"), px = 2;
    cv.width = Math.max(1, Math.round(iw * px)); cv.height = Math.max(1, Math.round(ih * px));
    const ctx = cv.getContext("2d");
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const v = mp.values[j][i];
      const [r, gg, b] = v == null ? [235, 235, 235] : Charts.earth((v - lo) / (hi - lo || 1));
      ctx.fillStyle = `rgb(${r},${gg},${b})`;
      const xa = (mp.x[i] - x0) / (x1 - x0) * cv.width, xb = (mp.x[i + 1] - x0) / (x1 - x0) * cv.width;
      const ya = (1 - (mp.y[j + 1] - y0) / (y1 - y0)) * cv.height, yb = (1 - (mp.y[j] - y0) / (y1 - y0)) * cv.height;
      ctx.fillRect(Math.floor(xa), Math.floor(ya), Math.ceil(xb - xa) + 1, Math.ceil(yb - ya) + 1);
    }
    const svg = E("svg", { viewBox: `0 0 ${Wd} ${H}`, width: Wd, height: H, "font-family": "Arial, Liberation Sans, sans-serif", "data-lo": lo, "data-hi": hi });
    svg.appendChild(E("rect", { x: 0, y: 0, width: Wd, height: H, fill: A.css("--chart-bg") || "#fff" }));
    svg.appendChild(E("image", { x: m.l, y: m.t, width: iw, height: ih, preserveAspectRatio: "none", href: cv.toDataURL() }));
    svg.appendChild(E("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "none", stroke: ink }));
    [[x0, m.l, "start"], [x1, m.l + iw, "end"]].forEach(([v, x, a]) => svg.appendChild(E("text", { x, y: m.t + ih + 16, "font-size": 12, fill: ink, "text-anchor": a }, A.plain(+v.toFixed(3)))));
    [[y0, m.t + ih], [y1, m.t + 10]].forEach(([v, y]) => svg.appendChild(E("text", { x: m.l - 6, y, "font-size": 12, fill: ink, "text-anchor": "end" }, A.plain(+v.toFixed(3)))));
    svg.appendChild(E("text", { x: m.l + iw / 2, y: H - 8, "text-anchor": "middle", "font-size": 14, fill: ink }, "x (cm)"));
    svg.appendChild(E("text", { transform: `translate(16 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 14, fill: ink }, "y (cm)"));
    const cx = m.l + iw + 12, gid = "fcb" + Math.random().toString(36).slice(2, 7), grad = E("linearGradient", { id: gid, x1: 0, y1: 1, x2: 0, y2: 0 });
    for (let k = 0; k <= 16; k++) { const [r, gg, b] = Charts.earth(k / 16); grad.appendChild(E("stop", { offset: (k / 16 * 100) + "%", "stop-color": `rgb(${r},${gg},${b})` })); }
    const defs = E("defs"); defs.appendChild(grad); svg.appendChild(defs);
    svg.appendChild(E("rect", { x: cx, y: m.t, width: 14, height: ih, fill: `url(#${gid})`, stroke: ink }));
    svg.appendChild(E("text", { x: cx + 18, y: m.t + 10, "font-size": 11, fill: ink }, (hi * 1000).toFixed(2) + " mV"));
    svg.appendChild(E("text", { x: cx + 18, y: m.t + ih, "font-size": 11, fill: ink }, (lo * 1000).toFixed(2) + " mV"));
    host.innerHTML = ""; host.appendChild(svg); host.__svg = svg;
  }
  function drawCellResult() {
    const r = W.cell.result; if (!r) return;
    $("f-empty").hidden = true; $("f-results").hidden = false; $("f-csv").disabled = false;
    const iv = r.iv, tl = $("f-tiles"); tl.innerHTML = "";
    tile(tl, "Efficiency (%)", f(iv.Eff, 2), "at " + f(r.p_in * 1000, 1) + " mW/cm² on " + f(r.area_cm2, 2) + " cm²");
    tile(tl, "Maximum power (W)", f(iv.Pmax, 4), "at " + f(iv.Vmp, 4) + " V");
    tile(tl, "Voc (V)", f(iv.Voc, 4));
    tile(tl, "Isc (A)", f(iv.Isc, 4), f(r.jsc_ma, 2) + " mA/cm²");
    tile(tl, "Fill factor (%)", f(100 * iv.FF, 2));
    if (r.edge_loss) tile(tl, "Edge loss (%)", f(r.edge_loss.percent, 3), "of the maximum power, against the same cell with no edge");
    const fl = r.feature_losses;
    if (fl) {
      tile(tl, "Shading loss (mW)", f(1000 * fl.shading, 3), "maximum power without the shading of the lines, less the power of this cell");
      tile(tl, "Contact loss (mW)", f(1000 * fl.contact, 3), "the same without the contact resistance of the lines (contacts inside the unit-cell table are not in it)");
      tile(tl, "Edge loss (mW)", f(1000 * fl.edge, 3), "the same without the edge");
    }
    warnings($("f-warnings"), r.warnings, r.warning_limits);
    const g = $("f-grid"); g.innerHTML = "";
    const S = Charts.SERIES;
    const ivs = [{ name: "this cell", x: r.curve.v, y: r.curve.i, color: S[0] }, { name: "maximum power point", x: [iv.Vmp], y: [iv.Pmax / iv.Vmp], markers: true, line: false, color: S[3] }];
    Charts.line(panel(g, "Light I–V of the cell"), { series: ivs, xlabel: "Voltage (V)", ylabel: "Current (A)", height: 300 });
    const lo = r.losses, mw = x => 1000 * x;
    const items = [{ label: "Junctions", value: mw(lo.cells), kind: "total" }];
    Object.entries(lo.links).sort((a, b) => b[1] - a[1]).forEach(([k, v]) => items.push({ label: k, value: mw(v), kind: "loss" }));
    if (lo.edge) items.push({ label: "edge", value: -mw(lo.edge), kind: "loss" });
    items.push({ label: "Terminal", value: mw(lo.terminal), kind: "result" });
    Charts.waterfall(panel(g, "Power at the maximum power point"), items, { abs: true, ylabel: "Power (mW)", height: 320 });
    topMap(panel(g, "Voltage of the cell at the maximum power point"), r.map);
    if (r.size_study && r.size_study.length) {
      const ss = r.size_study, series = [{ name: "efficiency", x: ss.map(x => x.side_cm), y: ss.map(x => x.Eff), markers: true, color: S[0] }];
      if (ss[0].edge_loss_percent != null) series.push({ name: "edge loss (% of power)", x: ss.map(x => x.side_cm), y: ss.map(x => x.edge_loss_percent), markers: true, color: S[1], axis: 2 });
      Charts.line(panel(g, "Cell size"), { series, xlabel: "Side of the square cell (cm)", ylabel: "Efficiency (%)", height: 300, y2lin: true, y2label: "Edge loss (%)" });
    }
    // the losses as a table, with the closure
    const host = $("f-loss-table"); host.innerHTML = "";
    const t = document.createElement("table"); t.className = "grid"; t.id = "f-losses";
    t.innerHTML = "<tr><th>Power at the maximum power point</th><th>mW</th><th>% of the junctions' power</th></tr>";
    const add = (k, v) => { const tr = document.createElement("tr"); [k, f(mw(v), 4), f(100 * v / lo.cells, 3)].forEach((x, i) => { const td = document.createElement("td"); td.textContent = x; if (i) td.className = "n"; tr.appendChild(td); }); t.appendChild(tr); };
    add("Delivered by the junctions of the patches", lo.cells);
    Object.entries(lo.links).forEach(([k, v]) => add("Lost in " + k, v));
    if (lo.edge) add("Lost at the edge", -lo.edge);
    add("At the terminals", lo.terminal);
    host.appendChild(t);
    if (fl) {
      const t2 = document.createElement("table"); t2.className = "grid"; t2.id = "f-feature-losses";
      t2.innerHTML = "<tr><th>Power lost to (difference of runs)</th><th>mW</th><th>% of the maximum power</th></tr>";
      [["the shading of the lines", fl.shading], ["the contact resistance of the lines", fl.contact], ["the edge", fl.edge]].forEach(([k, v]) => {
        const tr = document.createElement("tr"); [k, f(1000 * v, 4), f(100 * v / fl.pmax, 3)].forEach((x, i) => { const td = document.createElement("td"); td.textContent = x; if (i) td.className = "n"; tr.appendChild(td); }); t2.appendChild(tr); });
      host.appendChild(t2);
    }
    const n = document.createElement("p"); n.className = "hint";
    n.textContent = "Lattice " + r.lattice.ny + " × " + r.lattice.nx + ", " + r.lattice.nodes + " nodes" + (r.lattice.edge_elements ? ", " + f(r.lattice.edge_length_cm, 2) + " cm of edge" : "") +
      ". The terminal power equals the junctions' power less the losses to " + sci(lo.closure * 1000) + " mW. " +
      "Tables made with the physics of the case.";
    host.appendChild(n);
  }
  function cellCSV() {
    const r = W.cell.result; if (!r) return;
    const rows = ["panel,series,x,y"];
    r.curve.v.forEach((v, i) => rows.push(["light I-V", "current (A)", v, r.curve.i[i]].join(",")));
    Object.entries(r.losses).forEach(([k, v]) => { if (typeof v === "number") rows.push(["losses (W)", k, "", v].join(",")); });
    Object.entries(r.losses.links).forEach(([k, v]) => rows.push(["losses (W)", "link " + k, "", v].join(",")));
    (r.size_study || []).forEach(s => Object.entries(s).forEach(([k, v]) => { if (k !== "side_cm") rows.push(["size study", k, s.side_cm, v].join(",")); }));
    A.download(A.safeName() + "_full_cell.csv", rows.join("\n") + "\n", "text/csv");
  }

  // ------------------------------------------------------------------ wiring
  function rebuild() {
    if (!A.case || !A.info) return;
    ensure(); buildEdge(); buildCell(); markStale();
  }
  function reset() {
    W.edge.result = W.cell.result = null;
    ["e", "f"].forEach(id => { $(id + "-results").hidden = true; $(id + "-empty").hidden = false; $(id + "-csv").disabled = true; $(id + "-steps").innerHTML = ""; $(id + "-error").innerHTML = ""; });
  }
  A.on("ready", () => {
    $("e-run").addEventListener("click", () => runJob("edge")); $("f-run").addEventListener("click", () => runJob("fullcell"));
    $("e-cancel").addEventListener("click", () => cancel("edge")); $("f-cancel").addEventListener("click", () => cancel("cell"));
    $("e-script").addEventListener("click", () => script("edge")); $("f-script").addEventListener("click", () => script("fullcell"));
    $("e-csv").addEventListener("click", edgeCSV); $("f-csv").addEventListener("click", cellCSV);
    rebuild();
  });
  A.on("case", () => { reset(); rebuild(); });
  A.on("reset", () => { reset(); });
  let devTimer = null;
  A.on("changed", () => {                           // an input of the other tabs: the device the tables are made from
    clearTimeout(devTimer);
    devTimer = setTimeout(() => { if (!A.case.full_cell) return; markStale(); edgeCheck(); sketch(); if (!A.case.full_cell.edited) remakeGeometry(); }, 400);
  });
  A.on("tab", name => { if (name === "edge") { sketch(); edgeCheck(); } if (name === "fullcell") { drawTop(); if (W.cell.result) drawCellResult(); } if (name === "edge" && W.edge.result) drawEdgeResult(); });
  A.on("theme", () => { sketch(); drawTop(); if (W.edge.result) drawEdgeResult(); if (W.cell.result) drawCellResult(); });
})();

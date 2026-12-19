/* picaflor-s tab: one surface region, the three macros, and the hand-over of J01, J02, Gsh and sheet resistance to picaflor. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const P = window.picaflor_s = { case: null, result: null, resultCase: null, job: null, presetId: null, domainView: () => Iso.viewOf(document.getElementById("s-iso")) };

  function num(s) { return A.parse(s); }
  // value N is N grid intervals along depth, so N + 1 nodes
  function resLabel(o) { return o === "Max" ? A.info.picaflor_s.resolution_max_label : o + " (" + (+o + 1) + " nodes)"; }
  function outOfRange(f, n) { return f.lo != null && f.hi != null && (n < f.lo || n > f.hi || (f.kind === "int" && Math.round(n) !== n)); }
  function field(host, f, get, set) {
    const w = document.createElement("label"); w.className = "field"; w.dataset.help = f.help;
    const l = document.createElement("span"); l.className = "lab"; l.textContent = f.label; w.appendChild(l);
    const row = document.createElement("div"); row.className = "inp";
    let inp;
    if (f.kind === "select" || f.kind === "res") {
      inp = document.createElement("select");
      let opts = f.options, names = f.names;
      if (f.kind === "res") {
        opts = (A.info.picaflor_s.resolutions || [10, 20, 30, 40, 50, 60, 70, 80, "Max"]).map(String);
        const cur = String(get()); if (!opts.includes(cur)) opts = opts.concat([cur]);
        names = opts.map(resLabel);
      }
      opts.forEach((o, i) => { const op = document.createElement("option"); op.value = o; op.textContent = names ? names[i] : o; inp.appendChild(op); });
      inp.value = String(get());
      inp.addEventListener("change", () => { set(f.kind === "res" && inp.value !== "Max" ? +inp.value : inp.value); edited(); });
    } else {
      inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false;
      const v = get(); inp.value = typeof v === "number" ? A.plain(v) : String(v);
      inp.addEventListener("input", () => {
        const t = inp.value.trim();
        const n = num(t); inp.classList.toggle("bad", isNaN(n) || outOfRange(f, n));
        set(isNaN(n) ? t : n); edited();
      });
    }
    inp.dataset.pkey = f.key; row.appendChild(inp);
    if (f.unit) { const u = document.createElement("span"); u.className = "unit"; u.textContent = f.unit; row.appendChild(u); }
    w.appendChild(row); host.appendChild(w);
  }
  function group(host, g, sect) {
    const h = document.createElement("h3"); h.textContent = g.title; h.className = "physics-group"; host.appendChild(h);
    const grid = document.createElement("div"); grid.className = "fields"; host.appendChild(grid);
    g.fields.forEach(f => field(grid, f, () => P.case[sect][f.key], v => { P.case[sect][f.key] = v; }));
  }
  function matList() { return A.info.picaflor_s.materials.concat(Object.keys(P.case.custom_materials || {})); }
  P.materials = () => A.info.picaflor_s.materials.concat(Object.keys(P.case.custom_materials || {}));
  P.useMaterial = (name, params) => {
    P.case.custom_materials = P.case.custom_materials || {}; P.case.custom_materials[name] = params;
    buildForm(); edited(); A.showTab("picaflor_s");
    $("s-status").textContent = "Added the material " + name + " to the coating lists. Choose it in a layer.";
  };
  function buildForm() {
    const host = $("s-form"); host.innerHTML = "";
    const spec = A.info.picaflor_s;
    spec.groups.slice(0, 4).forEach((g, i) => { group(host, g, "device"); if (i === 0) buildPhysics(host); });     // the silicon physics belong to the wafer
    const h = document.createElement("h3"); h.textContent = "Coating"; h.className = "physics-group"; host.appendChild(h);
    const hint = document.createElement("p"); hint.className = "hint"; hint.textContent = spec.coating_help; host.appendChild(hint);
    const grid = document.createElement("div"); grid.className = "fields"; host.appendChild(grid);
    P.case.coating.forEach((row, i) => {
      field(grid, { key: "mat" + i, label: "Layer " + (i + 1) + (i === 0 ? " (next to the silicon)" : ""), kind: "select", options: matList(),
                    help: "Material of coating layer " + (i + 1) + ". (none) leaves the layer out." }, () => row.material, v => { row.material = v; });
      field(grid, { key: "nm" + i, label: "Layer " + (i + 1) + " thickness", kind: "float", unit: "nm", help: "Thickness of coating layer " + (i + 1) + "." },
            () => row.nm, v => { row.nm = v; });
    });
    group(host, spec.groups[4], "device");
    const guide = document.createElement("p"); guide.className = "hint"; guide.id = "s-box-guide"; guide.textContent = spec.box_guidance; host.appendChild(guide);
    const junc = document.createElement("p"); junc.className = "hint"; junc.id = "s-box-junction"; host.appendChild(junc);
    buildFit(host);
    wireStatistics(); applyTypical(false); syncPhysics(); drawDomain(); buildNumerics(); junctionLine();
  }
  // ---------------------------------------------------------------- the silicon physics of the wafer (Gates F10 and F18)
  // The mobility model (Gate G19: PC1D or Klaassen), the three choices of the statistics and the inputs that apply to them; an input is
  // shown only while its switch is on and keeps its value while it is hidden.
  function buildPhysics(host) {
    const spec = A.info.picaflor_s;
    const dflt = { bgn: "PC3S", mobility: "PC1D" };
    spec.statistics.fields.forEach(f => { if (f.default !== undefined) dflt[f.key] = f.default; });   // the inputs a case of an earlier version lacks: PC3S's own
    P.case.statistics = Object.assign(dflt, P.case.statistics || {});
    const h = document.createElement("h4"); h.textContent = spec.statistics.title; h.className = "physics-sub"; h.id = "s-physics-head"; host.appendChild(h);
    const grid = document.createElement("div"); grid.className = "fields"; grid.id = "s-physics-fields"; host.appendChild(grid);
    spec.statistics.fields.forEach(f => {
      field(grid, f, () => P.case.statistics[f.key], v => { P.case.statistics[f.key] = v; });
      if (f.applies) grid.lastChild.dataset.applies = f.applies;
    });
    const warn = document.createElement("div"); warn.id = "s-bgn-warning"; warn.className = "note warn"; warn.hidden = true; host.appendChild(warn);
    const note = document.createElement("p"); note.className = "hint";
    note.textContent = "The silicon physics act inside the box: Fermi-Dirac statistics, incomplete ionisation and Schenk narrowing change the carrier densities in heavily doped layers, and so J01 and the sheet resistance. Typical silicon values at 300 K: Nc 2.86e19, Nv 3.1e19 cm⁻³, donor and acceptor levels 0.045 eV, degeneracies 2 (donor) and 4 (acceptor).";
    host.appendChild(note);
    const an = document.createElement("div"); an.id = "s-auto-note"; an.className = "note info"; an.hidden = true;
    host.appendChild(an);
  }
  function physicsApplies(kind) {
    const st = P.case.statistics, inc = st.ionization === "incomplete", fd = st.statistics === "Fermi-Dirac";
    if (kind === "altermatt") return st.ionization === "altermatt2006";
    if (kind === "fca") return st.fca_model === "baker_finch2014";
    if (kind === "t_other") return st.t_other === "on";
    return kind === "incomplete" ? inc : (fd || st.ionization !== "full");
  }
  function syncPhysics() {
    if (!P.case || !P.case.statistics) return;
    document.querySelectorAll("#s-form [data-applies]").forEach(w => { w.hidden = !physicsApplies(w.dataset.applies); });
    const warn = $("s-bgn-warning"); if (!warn) return;
    const on = P.case.statistics.bgn === "Schenk" && P.case.statistics.statistics !== "Fermi-Dirac";
    warn.hidden = !on;
    warn.textContent = on ? A.info.picaflor_s.bgn_warning + (/[.!]$/.test(A.info.picaflor_s.bgn_warning) ? " " : ". ") + "Choose Fermi-Dirac statistics with Schenk narrowing; the run is not blocked." : "";
  }
  // the voltages of the Recombination macro's fit: a number of points evenly from one voltage to another
  const fitVoltages = f => { const out = []; for (let i = 0; i < f.points; i++) out.push(+(f.v_from + i * (f.v_to - f.v_from) / (f.points - 1)).toFixed(6)); return out; };
  function fitLine() {
    const e = $("s-fit-line"); if (!e || !P.case) return;
    const f = P.case.fit, ok = Number.isInteger(+f.points) && +f.points >= 3 && +f.points <= 15 && +f.v_from < +f.v_to;
    e.textContent = ok ? "The Recombination macro solves the box in the dark at " + fitVoltages({ points: +f.points, v_from: +f.v_from, v_to: +f.v_to }).map(x => Charts.fmt(x)).join(", ") +
      " V and fits the two-diode curve through the " + f.points + " currents. The three voltages of PC3S's own macro (0.3, 0.5, 0.7 V) are always solved as well, for the three-point comparison." : "";
  }
  function buildFit(host) {
    P.case.fit = Object.assign({}, A.info.picaflor_s.fit_defaults, P.case.fit || {});
    const grid = document.createElement("div"); grid.className = "fields fit-row"; grid.id = "s-fit"; host.appendChild(grid);
    A.info.picaflor_s.fit.forEach(f => field(grid, f, () => P.case.fit[f.key], v => { P.case.fit[f.key] = v; }));
    const line = document.createElement("p"); line.className = "hint"; line.id = "s-fit-line"; host.appendChild(line); fitLine();
    // Gate G54: the injection-dependent J0 of the box, for a table of the picaflor case
    const jw = document.createElement("label"); jw.className = "check"; jw.id = "s-j0-table";
    jw.dataset.help = "Also solves the box in the dark at the fit's voltages and gives J0 = J/(exp(V/Vt) − 1) at each, as a factor on the J0 of the highest voltage: a table of J01 against the local voltage that the picaflor case can take (Use in picaflor case, with the box ticked).";
    const jc = document.createElement("input"); jc.type = "checkbox"; jc.checked = P.case.fit.j0_table === true;
    jc.addEventListener("change", () => { if (jc.checked) P.case.fit.j0_table = true; else delete P.case.fit.j0_table; edited(); });
    jw.appendChild(jc); jw.appendChild(document.createTextNode(" also J0 against voltage, for the picaflor case")); host.appendChild(jw);
  }
  // the resolution, stop goal and iteration limit: one setting for the three macros and the explorer, in the row of the Run button
  function buildNumerics() {
    const host = $("s-numerics"); host.innerHTML = "";
    A.info.picaflor_s.numerics.forEach(f => field(host, f, () => P.case.device[f.key], v => { P.case.device[f.key] = v; }));
  }
  // a fact about the present inputs, next to the guidance on the box boundary
  function junctionLine() {
    const e = $("s-box-junction"); if (!e || !P.case) return;
    const d = P.case.device, junction = d.diffusion_shape !== "none" && d.diffusion_type !== d.doping_type;
    e.textContent = junction
      ? "The inputs contain a diffused layer of the opposite type to the wafer (" + d.diffusion_type + " on " + d.doping_type + "): Bipolar is the usual choice."
      : "The inputs contain no diffused layer of the opposite type to the wafer: Floating is the usual choice.";
  }

  // ---------------------------------------------------------------- modern physics: typical values
  const STAT_KEYS = ["nc", "nv", "ed", "ea", "gd", "ga"];
  function typicalValues() {
    const t = A.info.picaflor_s.typical, T = (+P.case.device.temperature_c || 0) + t.t_offset, sc = Math.pow(T / t.t_ref_k, t.exponent);
    return { nc: t.nc300 * sc, nv: t.nv300 * sc, ed: t.ed, ea: t.ea, gd: t.gd, ga: t.ga, T };
  }
  function applyTypical(force) {
    const st = P.case.statistics, note = $("s-auto-note"); if (!note) return;
    if (!(st.statistics === "Fermi-Dirac" || st.ionization === "incomplete")) { note.hidden = true; return; }
    P.touched = P.touched || {};
    const v = typicalValues();
    STAT_KEYS.forEach(k => {
      if (force) P.touched[k] = false;
      const empty = !(+st[k] > 0);
      if (force || empty || !P.touched[k]) {
        st[k] = +Number(v[k]).toPrecision(7);
        const inp = document.querySelector(`[data-pkey="${k}"]`);
        if (inp) { inp.value = (Math.abs(st[k]) >= 1e5 ? st[k].toExponential() : String(st[k])).replace("e+", "e"); inp.classList.remove("bad"); inp.classList.add("auto-filled"); }
      }
    });
    note.hidden = false; note.innerHTML = "";
    const t = document.createElement("span");
    t.textContent = "Filled with typical silicon values at " + Charts.fmt(v.T - A.info.picaflor_s.typical.t_offset) + " °C: Nc " + Charts.fmt(st.nc) + " and Nv " + Charts.fmt(st.nv) + " cm⁻³ (T^1.5 scaling from 300 K), donor and acceptor levels " + st.ed + " and " + st.ea + " eV, degeneracies " + st.gd + " and " + st.ga + ". Edit any value to override it. ";
    const b = document.createElement("button"); b.className = "btn"; b.id = "s-restore"; b.textContent = "Restore typical values"; b.dataset.help = "Put the typical silicon values back in all six fields.";
    b.addEventListener("click", () => { applyTypical(true); edited(); });
    note.appendChild(t); note.appendChild(b);
  }
  function wireStatistics() {
    P.touched = {};
    STAT_KEYS.forEach(k => { const inp = document.querySelector(`[data-pkey="${k}"]`); if (inp) inp.addEventListener("input", () => { P.touched[k] = num(inp.value.trim()) > 0; inp.classList.remove("auto-filled"); }); });
    ["statistics", "ionization"].forEach(k => { const sel = document.querySelector(`[data-pkey="${k}"]`); if (sel) sel.addEventListener("change", () => applyTypical(false)); });
    const tc = document.querySelector('[data-pkey="temperature_c"]'); if (tc) tc.addEventListener("input", () => applyTypical(false));
  }

  // ---------------------------------------------------------------- the solution domain
  function drawDomain() {
    const host = $("s-iso"); if (!host || !P.case || typeof Iso === "undefined") return;
    const d = P.case.device;
    try {
      P.domain = Iso.pyramid(host, { texture: d.texture_type, depth_um: +d.texture_depth_um, angle_deg: +d.texture_angle_deg, base_um: +d.base_height_um,
        layers: P.case.coating, diffusion: d.diffusion_shape !== "none", diffusion_type: d.diffusion_type });
    } catch (e) { host.textContent = "The drawing needs valid numbers: " + e.message; }
  }
  // the explorer's mode starts at the Box boundary of the case and follows it when it changes
  function followBox() {
    const c = P.exCtl, b = P.case && P.case.device.contact_mode; if (!c || !b) return;
    P.lastBox = b; c.mode.value = b; c.sync();
  }
  function edited() {
    drawDomain(); junctionLine(); fitLine(); syncPhysics();
    if (P.case.device.contact_mode !== P.lastBox) followBox();
    $("s-status").textContent = P.result ? "Inputs edited; the results below belong to the earlier inputs." : "";
    $("s-results").classList.toggle("stale", !!P.result);
    P.previewKey = null;
  }
  // a new case (an example or a file) replaces the inputs: the results and the explorer's macro solves belong to the earlier case
  function newCase() {
    $("s-results").classList.toggle("stale", !!P.result);
    P.previewKey = null;
    if (P.exCtl) { exHint(P.exCtl.out); P.exCtl.st.textContent = ""; followBox(); }
    $("s-error").innerHTML = "";
  }

  async function loadPreset(id) {
    try {
      P.case = (await A.api("GET", "/api/picaflor_s/preset/" + encodeURIComponent(id))).json(); P.presetId = id;
      buildForm(); newCase(); const p = A.info.picaflor_s.presets.find(x => x.id === id);
      $("s-desc").textContent = p ? p.text : ""; $("s-status").textContent = "Loaded the example " + (p ? p.name : id) + ".";
      document.querySelectorAll("#s-presets button").forEach(b => b.classList.toggle("active", b.dataset.preset === id));
    } catch (e) { $("s-status").textContent = e.message; }
  }
  function buildPresets() {
    const host = $("s-presets"); host.innerHTML = "";
    A.info.picaflor_s.presets.forEach(p => {
      const b = document.createElement("button"); b.className = "btn"; b.textContent = p.name; b.dataset.preset = p.id; b.dataset.help = p.text;
      b.addEventListener("click", () => loadPreset(p.id)); host.appendChild(b);
    });
  }

  async function openCase(ev) {
    const f = ev.target.files[0]; ev.target.value = ""; if (!f) return;
    try {
      let c;
      try { c = JSON.parse(await f.text()); } catch (e) { throw new Error("This file is not JSON, so it is not a saved case."); }
      const d = (await A.api("POST", "/api/picaflor_s/open", { case: c })).json();
      if (!d.case.name) d.case.name = f.name.replace(/\.json$/i, "");
      P.case = d.case; P.presetId = null;
      buildForm(); newCase();
      $("s-desc").textContent = P.case.description || "";
      document.querySelectorAll("#s-presets button").forEach(b => b.classList.remove("active"));
      $("s-status").textContent = "Opened the case " + f.name + ".";
    } catch (e) { showError(e.message); $("s-status").textContent = "The file was not opened; the inputs are unchanged."; }
  }

  // ---------------------------------------------------------------- running
  function showError(m) {
    const n = document.createElement("div"); n.className = "note err"; n.textContent = typeof m === "object" && m ? (m.message || JSON.stringify(m)) : m;
    $("s-error").innerHTML = ""; $("s-error").appendChild(n); $("s-status").textContent = "Stopped.";
  }
  async function run() {
    if (P.job) return;
    $("s-error").innerHTML = "";
    let job;
    try { job = (await A.api("POST", "/api/picaflor_s/run", { case: P.case, force: $("s-force").checked })).json(); } catch (e) { showError(e.message); return; }
    P.job = job; $("s-run").hidden = true; $("s-cancel").hidden = false;
    const s = await A.pollJob(job, { progress: s => { const cur = s.steps.filter(x => x.state === "running").map(x => x.name).join(", "); $("s-status").textContent = "Running" + (cur ? ": " + cur : "") + "… " + s.elapsed.toFixed(1) + " s"; }, error: showError });
    P.job = null; $("s-run").hidden = false; $("s-cancel").hidden = true;
    if (!s) return;
    if (s.state === "cancelled") { $("s-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { showError(s.error); return; }
    P.result = s.result; P.resultCase = JSON.parse(JSON.stringify(P.case));
    $("s-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    render();
  }

  // ---------------------------------------------------------------- results
  function tile(host, label, value, detail) {
    const d = document.createElement("div"); d.className = "tile";
    d.innerHTML = "<div class='l'></div><div class='v'></div><div class='d'></div>";
    d.children[0].textContent = label; d.children[1].textContent = value; d.children[2].textContent = detail || "";
    host.appendChild(d);
  }
  const f3 = (x, n) => (x == null ? "–" : Number(x).toFixed(n));
  // the dark points and the fitted curve J01(e^{V/Vt} - 1) + J02(e^{V/2Vt} - 1) + Gsh V (units: fA, nA, mS per cm²)
  P.darkSeries = rec => {
    const vt = rec.vt, J = v => rec.J01 * 1e-15 * (Math.exp(v / vt) - 1) + rec.J02 * 1e-9 * (Math.exp(v / (2 * vt)) - 1) + rec.Gsh * 1e-3 * v;
    const lo = Math.max(0.02, rec.iv[0][0] - 0.05), hi = rec.iv[rec.iv.length - 1][0] + 0.05;
    const vs = []; for (let v = lo; v < hi + 1e-9; v += 0.01) vs.push(+v.toFixed(4));
    return [{ name: "dark solves of the box", x: rec.iv.map(p => p[0]), y: rec.iv.map(p => p[1]), color: "#1f77b4", markers: true, line: false },
            { name: "two-diode fit", x: vs, y: vs.map(J), color: "#d62728", dash: true }];
  };
  function render() {
    const r = P.result; $("s-results").hidden = !r; $("s-results-empty").hidden = !!r; if (!r) return;
    $("s-results").classList.remove("stale");
    const tl = $("s-tiles"); tl.innerHTML = "";
    const rec = r.recombination, rho = r.sheet_rho;
    tile(tl, "J01 (fA/cm²)", f3(rec.J01, 3), "ideality 1");
    tile(tl, "J02 (nA/cm²)", f3(rec.J02, 4), "ideality 2");
    tile(tl, "Gsh (mS/cm²)", Charts.fmt(rec.Gsh), "shunt conductance");
    tile(tl, "Sheet resistance (Ω/sq)", rho.value == null ? "–" : f3(rho.value, 1), rho.note ? "not available" : "lateral conduction in the layer");
    tile(tl, "Grid", r.grid.ndim + "D, " + r.grid.nx + "×" + r.grid.ny + "×" + r.grid.nz, "dz " + f3(r.grid.dz_nm, 1) + " nm, box " + f3(r.grid.box_um, 2) + " µm");
    const nc = r.not_converged || [];
    tile(tl, "Run time (s)", f3(r.seconds, 1), nc.length ? "did not converge: " + nc.join(", ") : "solves converged: yes");
    let pl = $("s-physics-line");
    if (!pl) { pl = document.createElement("p"); pl.id = "s-physics-line"; pl.className = "hint"; tl.after(pl); }
    pl.textContent = r.physics ? r.physics.line : "";
    // hand-over
    const use = $("s-use"); use.innerHTML = "";
    const lab = document.createElement("span"); lab.className = "hint"; lab.textContent = "Use these values in the picaflor case:"; use.appendChild(lab);
    const sel = document.createElement("select"); sel.id = "s-target"; sel.dataset.help = "Where in the picaflor case the values go.";
    const col = document.createElement("select"); col.id = "s-col"; col.dataset.help = "Column of the picaflor surface table that receives the values.";
    const fill = () => {
      sel.innerHTML = ""; col.innerHTML = "";
      const L = A.case && A.case.layout;
      if (L && L.kind !== "free") {
        const spec = A.info.layouts[L.kind];
        spec.fields.filter(f => /^jo1_/.test(f.key)).forEach(f => { const o = document.createElement("option"); o.value = f.key; o.textContent = f.label + " (J01 only)"; sel.appendChild(o); });
        col.hidden = true;
      } else {
        ["front", "rear"].forEach(s => { const o = document.createElement("option"); o.value = s; o.textContent = s === "front" ? "Front surface" : "Rear surface"; sel.appendChild(o); });
        col.hidden = false;
        const side = () => sel.value || "front";
        const cols = () => {
          col.innerHTML = "";
          if (L && L.kind === "free") {
            const o0 = document.createElement("option"); o0.value = "background"; o0.textContent = "background"; col.appendChild(o0);
            (L.free[side()].features || []).forEach((f, i) => { const o = document.createElement("option"); o.value = String(i); o.textContent = "feature " + (i + 1) + (f.name ? " (" + f.name + ")" : ""); col.appendChild(o); });
          } else for (let i = 1; i <= 5; i++) { const o = document.createElement("option"); o.value = String(i - 1); o.textContent = "column " + i; col.appendChild(o); }
        };
        cols(); sel.onchange = cols;
      }
    };
    fill();
    const btn = document.createElement("button"); btn.className = "btn"; btn.id = "s-use-btn"; btn.textContent = "Use in picaflor case";
    btn.dataset.help = "Copies J01, J02, Gsh and the sheet resistance (PC3D sign: negative for an n-type layer) into the chosen place; with the box ticked, the spectral transmission of the chosen face too.";
    const spw = document.createElement("label"); spw.className = "check"; spw.dataset.help = "The transmission of this coating and surface replaces the chosen face's column of the spectral table of the picaflor case. A coating reaches the picaflor case only through this transmission.";
    const spc = document.createElement("input"); spc.type = "checkbox"; spc.id = "s-use-spectral"; spw.appendChild(spc); spw.appendChild(document.createTextNode(" and the spectral transmission"));
    const msg = document.createElement("span"); msg.id = "s-use-msg"; msg.className = "hint";
    btn.addEventListener("click", async () => {
      const c = A.case, rr = P.result; if (!c || !rr) return;
      const L = c.layout, target = (L && L.kind !== "free") ? { param: sel.value } : (L ? { side: sel.value, feature: col.value } : { side: sel.value, column: +col.value });
      try {
        const j0 = !!($("s-use-j0") && $("s-use-j0").checked);
        const r = await A.postJSON("/api/picaflor_s/use", { case: c, result: rr, picaflor_s_case: P.case, target, spectral: spc.checked, j0 });
        await A.loadCase(r.case); A.changed();
        const m2 = $("s-use-msg"); if (m2) m2.textContent = r.text;
      } catch (e) { const m2 = $("s-use-msg"); if (m2) m2.textContent = e.message; }
    });
    const jw = document.createElement("label"); jw.className = "check"; jw.dataset.help = "J01 of the chosen place set to J0 at the highest voltage, with the table of its factor against the local voltage on that face (the factor acts on every passivated node of the face). Needs J0 against voltage in the result.";
    const jc = document.createElement("input"); jc.type = "checkbox"; jc.id = "s-use-j0"; jc.disabled = !r.j0_table; jw.appendChild(jc); jw.appendChild(document.createTextNode(" and J0 against voltage"));
    use.appendChild(sel); use.appendChild(col); use.appendChild(btn); use.appendChild(spw); use.appendChild(jw);
    // the free carriers of the region, for the free-carrier absorption of the picaflor case (Optics tab)
    const fb = document.createElement("button"); fb.className = "btn"; fb.id = "s-use-fca"; fb.textContent = "Use for free-carrier absorption";
    const fc = r.free_carriers || {};
    fb.disabled = !fc.sheet || !!(A.case && A.case.layout && A.case.layout.kind !== "free");
    fb.dataset.help = fc.sheet ? "Copies the free carriers of this region (" + Charts.fmt(fc.sheet[0]) + " electrons and " + Charts.fmt(fc.sheet[1]) + " holes per cm² above the wafer's own" + (fc.profile ? ", as a depth profile of " + fc.profile.length + " depths" : "; a textured region gives the sheet densities only") + ") to the front or the rear region of the free-carrier absorption of the picaflor case, whichever face is chosen on the left."
      : "This result has no free carriers of the region: run the picaflor-s tab again.";
    fb.addEventListener("click", async () => {
      const c = A.case, rr = P.result; if (!c || !rr) return;
      const side = ["front", "rear"].includes(sel.value) ? sel.value : null;
      try {
        if (!side) throw new Error("Choose the front or the rear on the left.");
        const r2 = await A.postJSON("/api/picaflor_s/use", { case: c, result: rr, picaflor_s_case: P.case, target: { side }, values: false, fca: true });
        await A.loadCase(r2.case); A.changed();
        const m2 = $("s-use-msg"); if (m2) m2.textContent = r2.text;
      } catch (e) { const m2 = $("s-use-msg"); if (m2) m2.textContent = e.message; }
    });
    use.appendChild(fb); use.appendChild(msg);

    const wn = $("s-warnings"); wn.innerHTML = "";
    (r.warnings || []).forEach(w => { const n = document.createElement("div"); n.className = "note warn"; n.textContent = w; wn.appendChild(n); });
    const g = $("s-grid"); g.innerHTML = "";
    const pj = document.createElement("div"); pj.className = "panel";
    pj.innerHTML = "<header><span>Dark current and two-diode fit</span></header>"; const cj = document.createElement("div"); cj.className = "chart"; cj.id = "s-jv"; pj.appendChild(cj); g.appendChild(pj);
    Charts.line(cj, { series: P.darkSeries(rec), xlabel: "Voltage (V)", ylabel: "Dark current density (A/cm²)", ylog: true, xtight: true, height: 300, legendPos: "br" });
    const rows = r.spectral.rows;
    const p = document.createElement("div"); p.className = "panel";
    p.innerHTML = "<header><span>Spectral transmission and collection</span></header>"; const c = document.createElement("div"); c.className = "chart"; p.appendChild(c); g.appendChild(p);
    const lam = rows.map(x => x.lam);
    Charts.line(c, { series: [
      { name: "transmitted into the wafer and collected", x: lam, y: rows.map(x => x.transmission), markers: true },
      { name: "reflected", x: lam, y: rows.map(x => x.reflected * 100), markers: true },
      { name: "absorbed in the coating", x: lam, y: rows.map(x => x.absorbed * 100), markers: true },
    ], xlabel: "Wavelength (nm)", ylabel: "Share of the incident light (%)", xtight: true, ylim: [0, 130], height: 300 });
    const p2 = document.createElement("div"); p2.className = "panel";
    p2.innerHTML = "<header><span>Collection inside the box</span></header>"; const c2 = document.createElement("div"); c2.className = "chart"; p2.appendChild(c2); g.appendChild(p2);
    Charts.line(c2, { series: [{ name: "carriers collected / generated in the box", x: lam, y: rows.map(x => x.collected * 100), markers: true }],
                      xlabel: "Wavelength (nm)", ylabel: "Collected share (%)", xtight: true, ylim: [0, 105], height: 300, legend: false });
    const t = $("s-tables"); t.innerHTML = "";
    const tab = document.createElement("table"); tab.className = "grid"; tab.id = "s-jv-table";
    tab.innerHTML = "<tr><th>Voltage (V)</th><th>Dark current density (A/cm²)</th><th>Fit (A/cm²)</th><th>Fit / data</th></tr>";
    rec.iv.forEach(([v, j], i) => { const tr = document.createElement("tr"); [v, j, rec.fit_j[i], rec.fit_over_data[i]].forEach(x => { const td = document.createElement("td"); td.className = "n"; td.textContent = Charts.fmt(x); tr.appendChild(td); }); tab.appendChild(tr); });
    const h = document.createElement("h3"); h.textContent = "Dark J(V) points and the two-diode fit"; t.appendChild(h); t.appendChild(tab);
    const f3v = rec.fit3, nt = document.createElement("p"); nt.className = "hint"; nt.id = "s-fit-note";
    const worst = Math.max(...rec.fit_over_data.map(x => Math.abs(x - 1)));
    nt.textContent = "Weighted (1/J²) fit through the " + rec.iv.length + " points from " + Charts.fmt(rec.iv[0][0]) + " to " + Charts.fmt(rec.iv[rec.iv.length - 1][0]) + " V; the largest deviation of the fit from a point is " + (100 * worst).toFixed(0) + " %. PC3S itself fits exactly three points (0.3, 0.5, 0.7 V) and gives J01 " + f3(f3v.J01, 3) + " fA/cm², J02 " + f3(f3v.J02, 4) + " nA/cm², Gsh " + Charts.fmt(f3v.Gsh) + " mS/cm² for this case.";
    t.appendChild(nt);
    if (rho.note) { const n = document.createElement("div"); n.className = "note info"; n.textContent = "Sheet resistance: " + rho.note; t.appendChild(n); }
  }


  // ---------------------------------------------------------------- explorer
  const EX_GROUP = k => /^(psi|phip|phin|split)$/.test(k) ? "Potentials" : /^(p|n)$/.test(k) ? "Carrier densities" : /^(R|G)$/.test(k) ? "Generation and recombination" : k === "dEg" ? "Band structure" : /^mu[np]$/.test(k) ? "Mobility" : /^jp/.test(k) ? "Hole current" : /^jn/.test(k) ? "Electron current" : /^e/.test(k) ? "Electric field" : "Total current";
  const EX_HELP = {
    psi: "Electrostatic potential relative to the equilibrium value at the box's reference point.",
    phip: "Quasi-Fermi potential of holes: the voltage-like measure of how far the hole population is from equilibrium.",
    phin: "Quasi-Fermi potential of electrons.", split: "Difference of the two quasi-Fermi potentials, the local voltage across the junction (first voltage only).",
    R: "Recombination rate per unit volume, including the surface-adjacent nodes.", G: "Generation rate of the one-sun illumination (first voltage only).",
    jz: "Vertical (z) current density from holes plus electrons; positive towards the rear of the box.",
    dEg: "Band-gap narrowing at each node, Vp + Vn in meV, in the solved state: the static narrowing of PC3S's model plus the defect part, or with Schenk narrowing the full shift that goes with the carrier densities of the node.",
    mun: "Electron mobility at each node in cm²/(V s), in the solved state: PC1D's model from the doping, or with the Klaassen choice Klaassen's model, which also follows the carrier densities of the node.",
    mup: "Hole mobility at each node in cm²/(V s), in the solved state, as the electron mobility.",
  };
  P.explorer = null;
  const EX_V = "0.5";                    // one solve by default: each voltage costs a full solve of the box
  const vunit = r => r.voltage_unit === "mV" ? " mV" : " V";
  const vlabel = (r, x) => r.mode === "Open" ? "open circuit" : Charts.fmt(x) + vunit(r);
  function buildExplorer() {
    const host = $("s-explorer"); host.innerHTML = "";
    const modes = A.info.picaflor_s.modes;
    const mk = (tag, id, attrs) => { const e = document.createElement(tag); e.id = id; Object.assign(e, attrs || {}); return e; };
    const lab = (t, w, id) => { const l = document.createElement("label"); const s = document.createElement("span"); s.textContent = t + " "; if (id) s.id = id; l.appendChild(s); l.appendChild(w); return l; };
    const row = document.createElement("div"); row.className = "row";
    const mode = mk("select", "s-ex-mode"); modes.forEach(m => { const o = document.createElement("option"); o.value = m.key; o.textContent = m.label; mode.appendChild(o); });
    mode.dataset.help = "Contact condition of the solve. The text below describes the chosen mode.";
    const v = mk("input", "s-ex-v", { type: "text", value: EX_V, size: 18 }); v.dataset.help = "Up to six voltages at the contact, separated by commas. Volts, or millivolts in Lateral mode; none in Open mode.";
    const light = mk("select", "s-ex-light"); [["dark", "Dark"], ["sun", "One sun"]].forEach(([k, t]) => { const o = document.createElement("option"); o.value = k; o.textContent = t; light.appendChild(o); });
    const run = mk("button", "s-ex-run", { className: "btn primary", textContent: "Solve at these settings" });
    const cancel = mk("button", "s-ex-cancel", { className: "btn", textContent: "Cancel", hidden: true });
    const st = mk("span", "s-ex-status", { className: "hint" });
    const cst = mk("span", "s-ex-cost", { className: "hint cost-line" });
    row.appendChild(lab("Mode", mode)); row.appendChild(lab("Voltages (V)", v, "s-ex-vlab")); row.appendChild(lab("Illumination", light)); row.appendChild(run); row.appendChild(cst);
    light.dataset.help = "Dark, or one sun on the front of the box. Not available in Lateral mode."; run.dataset.help = "Solve the box at each voltage and keep every field."; cancel.dataset.help = "Stop the running solve."; row.appendChild(cancel); row.appendChild(st);
    host.appendChild(row);
    const modeText = mk("p", "s-ex-modetext", { className: "hint mode-text" });
    host.appendChild(modeText);
    const cost = document.createElement("p"); cost.className = "hint";
    cost.textContent = "Each voltage is a full solve of the box with all currents evaluated, which takes tens of seconds on the 40-point grids and less on coarser ones. The solves run on this computer, one process per request.";
    host.appendChild(cost);
    const out = mk("div", "s-ex-out"); host.appendChild(out); exHint(out);
    const info = () => modes.find(m => m.key === mode.value);
    const sync = () => {
      const m = info(); modeText.textContent = m.text;
      $("s-ex-vlab").textContent = (m.voltage === "mV" ? "Voltage (mV)" : "Voltages (V)") + " ";
      v.disabled = m.voltage === null;
      if (m.voltage === null) { v.value = ""; v.placeholder = "none"; }
      else { if (v.value === "") v.value = EX_V; v.placeholder = ""; }
      light.disabled = !m.light; if (!m.light) light.value = "dark";
    };
    const exOpts = () => {
      const m = info();
      const volts = m.voltage === null ? [0] : v.value.split(/[,;\s]+/).filter(Boolean).map(num);
      if (!volts.length || volts.some(x => isNaN(x))) return null;
      return { mode: mode.value, voltages: volts, light: m.light && light.value === "sun" };
    };
    P.exOpts = exOpts;
    P.exCtl = { mode, v, light, st, out, run, sync };
    mode.addEventListener("change", sync); sync();
    run.addEventListener("click", async () => {
      if (P.exJob) return;
      const opts = exOpts();
      if (!opts) { st.textContent = "Give the voltages as numbers separated by commas."; return; }
      st.textContent = "Starting…"; run.hidden = true; cancel.hidden = false;
      let job;
      try { job = (await A.api("POST", "/api/picaflor_s/explore", { case: P.case, opts })).json(); }
      catch (e) { st.textContent = e.message; run.hidden = false; cancel.hidden = true; return; }
      P.exJob = job;
      const s = await A.pollJob(job, { progress: s => { const cur = s.steps.filter(x => x.state === "running").map(x => x.name).join(", "); st.textContent = "Running" + (cur ? ": " + cur : "") + "… " + s.elapsed.toFixed(0) + " s"; } });
      P.exJob = null; run.hidden = false; cancel.hidden = true;
      if (!s) return;
      if (s.state === "cancelled") { st.textContent = "Cancelled."; return; }
      if (s.state === "error") { st.textContent = typeof s.error === "string" ? s.error : JSON.stringify(s.error); return; }
      st.textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
      mountExplorer(s.result, out);
    });
    cancel.addEventListener("click", async () => { if (P.exJob) { try { await A.api("POST", `/api/jobs/${P.exJob.id}/cancel`, {}); } catch (e) { /* done */ } } });
  }
  // before the first solve: one line saying what to do
  function exHint(out) {
    out.innerHTML = ""; const p = document.createElement("p"); p.className = "hint"; p.id = "s-ex-empty";
    p.textContent = "No fields yet. Choose the mode, the voltage and the illumination, then press \"Solve at these settings\". The Overall surface solve above does not make these solves.";
    out.appendChild(p);
  }

  function mountExplorer(r, out) {
    P.explorerResult = r;
    out.innerHTML = ""; P.explorer = r;
    const [nx, ny, nz] = r.shape, nv = r.voltages.length;
    const cache = {};
    const arr = (key, vi) => { const f = r.fields[key], i = f.per_voltage ? vi : 0; cache[key] = cache[key] || {}; return cache[key][i] || (cache[key][i] = Explore.decode(f.data[i])); };
    const fields = Object.keys(r.fields).map(k => ({ key: k, label: r.fields[k].label + (r.fields[k].per_voltage ? "" : " (first voltage)"), unit: r.fields[k].unit, group: EX_GROUP(k), help: EX_HELP[k] || "" }));
    const info = document.createElement("div"); info.className = "hint"; info.id = "s-ex-info";
    const b0 = r.bottom_check[0];
    let extra = "";
    if (r.mode === "Open") extra = " Splitting of the quasi-Fermi levels in the box: " + Charts.fmt(b0.split_max) + " V" + (r.light ? " (open-circuit voltage of the box)." : " (equilibrium).");
    if (r.mode === "Lateral" && b0.lateral_current > 0) extra = " Sheet resistance 0.001·V/I: " + Charts.fmt(0.001 * b0.V / b0.lateral_current) + " Ω/sq.";
    info.textContent = (r.light ? "One sun" : "Dark") + ", " + r.mode + " mode, " + r.voltages.map(x => vlabel(r, x)).join(", ") + "; grid " + r.shape.join(" × ") + "; " + r.seconds.toFixed(1) + " s. " +
      "Fields in grey are outside the silicon. The vertical current at the bottom plane: " + r.bottom_check.map(b => (r.mode === "Open" ? "" : vlabel(r, b.V) + ": ") + (b.jbottom * 1000).toFixed(2) + " mA/cm²").join("; ") + "." + extra;
    out.appendChild(info);
    const unconv = r.bottom_check.filter(b => !b.converged).map(b => vlabel(r, b.V));
    const wl = r.warnings || [];
    if (unconv.length) { const n = document.createElement("div"); n.className = "note warn"; n.id = "s-ex-unconverged"; n.textContent = "The solve did not converge at " + unconv.join(", ") + ". Raise the iteration limit or the stop goal, or lower the resolution."; out.appendChild(n); }
    wl.forEach(w => { const n = document.createElement("div"); n.className = "note warn s-ex-warning"; n.textContent = w; out.appendChild(n); });
    const locRow = document.createElement("div"); locRow.className = "row"; locRow.id = "s-ex-loc";
    const locLab = document.createElement("span"); locLab.className = "hint"; locLab.textContent = "Position of the profile:"; locRow.appendChild(locLab);
    const mountDiv = document.createElement("div"); mountDiv.id = "s-ex-mount";
    const [ai, aj] = r.columns.apex;
    let api = null;
    [["apex", "Apex of the texture"], ["valley", "Trough"], ["mid", "Half-way"]].forEach(([k, t]) => {
      const b = document.createElement("button"); b.className = "btn"; b.textContent = t; b.dataset.loc = k;
      b.addEventListener("click", () => { api.state.ix = r.columns[k][0]; api.state.iy = r.columns[k][1]; api.state.iz = Math.min(nz - 1, r.ks[r.columns[k][0]][r.columns[k][1]] + 2); api.redraw(); });
      locRow.appendChild(b);
    });
    const nearest = (arr, v) => { let b = 0; arr.forEach((a, i) => { if (Math.abs(a - v) < Math.abs(arr[b] - v)) b = i; }); return b; };
    const tx = document.createElement("input"), ty = document.createElement("input");
    [tx, ty].forEach(t => { t.type = "text"; t.size = 6; t.spellcheck = false; });
    tx.id = "s-ex-x"; ty.id = "s-ex-y";
    const go = document.createElement("button"); go.className = "btn"; go.id = "s-ex-go"; go.textContent = "Go to x, y";
    locRow.dataset.help = "Apex, trough and half-way are found from the texture map. Typed x and y (µm) go to the nearest grid column.";
    const lx = document.createElement("label"); lx.appendChild(document.createTextNode("x (µm) ")); lx.appendChild(tx);
    const ly = document.createElement("label"); ly.appendChild(document.createTextNode("y (µm) ")); ly.appendChild(ty);
    locRow.appendChild(lx); locRow.appendChild(ly); locRow.appendChild(go);
    go.addEventListener("click", () => {
      const xv = num(tx.value), yv = num(ty.value); if (isNaN(xv) || isNaN(yv)) return;
      api.state.ix = nearest(r.x_um, xv); api.state.iy = nearest(r.y_um, yv); api.redraw();
    });
    out.appendChild(locRow); out.appendChild(mountDiv);
    const profPanel = document.createElement("div"); profPanel.className = "panel"; profPanel.innerHTML = "<header><span>Profile against depth for every voltage</span></header>";
    const profChart = document.createElement("div"); profChart.className = "chart"; profPanel.appendChild(profChart);
    const jvPanel = document.createElement("div"); jvPanel.className = "panel"; jvPanel.innerHTML = "<header><span>Current density against voltage at the chosen depth</span></header>";
    const jvChart = document.createElement("div"); jvChart.className = "chart"; jvPanel.appendChild(jvChart);
    const jvNote = document.createElement("div"); jvNote.className = "hint"; jvPanel.appendChild(jvNote);
    const grid = document.createElement("div"); grid.className = "ex-views"; grid.appendChild(profPanel); grid.appendChild(jvPanel); out.appendChild(grid);
    const exp = document.createElement("div"); exp.className = "row";
    const csv = document.createElement("button"); csv.className = "btn"; csv.id = "s-ex-csv"; csv.textContent = "Profiles at apex, trough and half-way (.csv)";
    csv.addEventListener("click", () => {
      const keys = ["psi", "phip", "phin", "p", "n", "R", "jp_z", "jn_z", "jz", "dEg", "mun", "mup"], L = ["location,voltage_V,z_um," + keys.join(",")];
      ["apex", "valley", "mid"].forEach(loc => r.voltages.forEach((V, vi) => r.z_um.forEach((z, k) => {
        const row = keys.map(q => { const x = r.profiles[loc][q][vi][k]; return x == null ? "" : x; }); L.push([loc, V, z].concat(row).join(","));
      })));
      A.download((P.case.name || "picaflor_s").replace(/[^A-Za-z0-9_.\-]+/g, "_") + "_profiles.csv", L.join("\r\n") + "\r\n", "text/csv");
    });
    exp.appendChild(csv); out.appendChild(exp);
    const grd = { dims: 3, x: r.x_um, y: r.y_um, z: r.z_um, xunit: "µm", zunit: "µm", zfac: 1 };
    const sel = (st) => {
      const key = st.key, f = r.fields[key];
      // profile for every voltage at (ix, iy)
      const series = [];
      for (let vi = 0; vi < (f.per_voltage ? nv : 1); vi++) {
        const a = arr(key, vi), xs = [], ys = [];
        for (let k = 0; k < nz; k++) { const val = a[(st.ix * ny + st.iy) * nz + k]; if (val === val) { xs.push(r.z_um[k]); ys.push(val); } }
        series.push({ name: vlabel(r, r.voltages[vi]), x: xs, y: ys, markers: false });
      }
      const lg = series.every(q => q.y.every(y => y > 0)) && f.kind === "pos" && ((mountDiv.__explore && mountDiv.__explore.current()) || {}).log;
      Charts.line(profChart, { series, xlabel: "depth z (µm)", ylabel: r.fields[key].label + " (" + r.fields[key].unit + ")", ylog: lg, height: 280, legend: true, xtight: true });
      // J(V) at depth iz
      const jx = [], jy = [];
      for (let vi = 0; vi < nv; vi++) { const val = arr("jz", vi)[(st.ix * ny + st.iy) * nz + st.iz]; if (val === val) { jx.push(r.voltages[vi]); jy.push(val * 1000); } }
      Charts.line(jvChart, { series: [{ name: "Jz", x: jx, y: jy, markers: true }], xlabel: "Voltage (" + (r.voltage_unit || "V") + ")", ylabel: "Vertical current density Jz (mA/cm²)", height: 280, legend: false, xtight: true });
      jvNote.textContent = jx.length ? "At x = " + Charts.fmt(r.x_um[st.ix]) + ", y = " + Charts.fmt(r.y_um[st.iy]) + ", depth " + Charts.fmt(r.z_um[st.iz]) + " µm." : "The chosen depth is outside the silicon at this position; move the depth slider down.";
    };
    api = Explore.mount(mountDiv, { grid: grd, surface: r.ks, fields, variants: r.voltages.map(x => vlabel(r, x)), variantLabel: "Voltage", name: (P.case.name || "picaflor_s") + "_explorer",
      start: { key: "p", ix: r.columns.apex[0], iy: r.columns.apex[1], iz: Math.min(nz - 1, r.ks[ai][aj] + 2) },
      get: (k, vi) => arr(k, vi), onchange: sel });
  }

  A.on("ready", () => {
    buildPresets(); buildExplorer();
    loadPreset("topcon_front").then(() => { P.ready = true; });
    $("s-run").addEventListener("click", run);
    $("s-cancel").addEventListener("click", async () => { if (P.job) { try { await A.api("POST", `/api/jobs/${P.job.id}/cancel`, {}); } catch (e) { /* done */ } } });
    $("s-file").addEventListener("change", openCase);
    $("s-save").addEventListener("click", () => A.download((P.case.name || "picaflor_s").replace(/[^A-Za-z0-9_.\-]+/g, "_") + "_picaflor_s.json", JSON.stringify(P.case, null, 1), "application/json"));
    A.on("case", () => { if (P.result) render(); });
  });
})();

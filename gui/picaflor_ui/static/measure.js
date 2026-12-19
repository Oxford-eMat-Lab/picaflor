/* The Transients and Luminescence tabs. The settings live in App.case.transient and App.case.luminescence; they do not change
   the results of the Run tab. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const clone = o => JSON.parse(JSON.stringify(o));
  const f = (x, n) => (x == null || !isFinite(x) ? "–" : Number(x).toFixed(n));
  const sci = x => (x == null || !isFinite(x) ? "–" : Number(x).toExponential(3));
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");

  // one state per tab: id prefix, case key, job route, result
  const M = window.Measure = {
    transient: { id: "t", key: "transient", api: "transient", job: null, result: null, request: null, ok: false },
    lumin: { id: "l", key: "luminescence", api: "lumin", job: null, result: null, request: null, ok: false },
  };
  const spec = m => (m === M.transient ? A.info.transients : A.info.lumin);

  function ensure() {
    if (!A.case || !A.info) return;
    Object.values(M).forEach(m => { A.case[m.key] = Object.assign(clone(spec(m).defaults), A.case[m.key] || {}); });
  }
  function saved() { A.saveDraft(); markStale(); if (window.Cost) Cost.schedule(); check(M.transient); check(M.lumin); }

  // ------------------------------------------------------------------ inputs bound to an object
  function num(obj, key, opts) {
    opts = opts || {};
    const inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false; inp.setAttribute("inputmode", "decimal");
    inp.value = obj[key] == null ? "" : (typeof obj[key] === "number" ? A.plain(obj[key]) : String(obj[key]));
    inp.addEventListener("input", () => {
      const n = A.parse(inp.value.trim());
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
    s.addEventListener("change", () => { obj[key] = s.value; (on || saved)(); });
    return s;
  }
  const field = (host, label, input, unit, help) => A.field(host, label, input, unit, help);

  // ------------------------------------------------------------------ jobs
  function requestOf(m) {                           // what a result depends on: the case without its name and the other tabs
    const c = clone(A.case);
    ["name", "description", "tasks", "edge_cell", "full_cell", "tandem", m === M.transient ? "luminescence" : "transient"].forEach(k => { delete c[k]; });
    return JSON.stringify(c);
  }
  function markStale() {
    Object.values(M).forEach(m => {
      const stale = !!m.result && m.request !== requestOf(m);
      $(m.id + "-stale").hidden = !stale;
      $(m.id + "-results").classList.toggle("stale", stale);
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
  }
  function busy(m, b) { $(m.id + "-run").hidden = b; $(m.id + "-cancel").hidden = !b; }
  async function runJob(m) {
    if (m.job) return;
    const id = m.id;
    $(id + "-error").innerHTML = ""; $(id + "-steps").innerHTML = "";
    const req = requestOf(m);
    let job;
    try { job = await A.postJSON("/api/" + m.api + "/run", { case: A.case, force: $(id + "-force").checked }); }
    catch (e) { error($(id + "-error"), e.message); return; }
    m.job = job; busy(m, true);
    $(id + "-status").textContent = "Running…";
    const s = await A.pollJob(job, { progress: s => { steps($(id + "-steps"), s); $(id + "-status").textContent = (s.state === "running" ? "Running… " : "") + s.elapsed.toFixed(1) + " s"; },
                                     error: msg => error($(id + "-error"), msg) });
    m.job = null; busy(m, false);
    if (!s) return;
    if (s.state === "cancelled") { $(id + "-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { error($(id + "-error"), s.error); $(id + "-status").textContent = "Stopped."; return; }
    $(id + "-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    m.result = s.result; m.request = req; m.jobKey = s.key;
    draw(m); markStale(); A.status("Done.");
  }
  async function cancel(m) { if (m.job) { try { await A.postJSON(`/api/jobs/${m.job.id}/cancel`, {}); } catch (e) { /* finished */ } } }
  async function script(m) {
    try {
      const r = await A.api("POST", "/api/export/" + m.api, { case: A.case });
      A.download(A.safeName() + (m === M.transient ? "_transients" : "_luminescence") + ".py", r.text, "text/x-python");
    } catch (e) { error($(m.id + "-error"), e.message); }
  }
  async function check(m) {
    const host = $(m.id + "-check"); if (!host || !A.case) return;
    let r;
    try { r = await A.postJSON("/api/" + m.api + "/check", { case: A.case }); }
    catch (e) { host.innerHTML = ""; error(host, e.message); return; }
    host.innerHTML = "";
    r.items.forEach(x => { const n = document.createElement("div"); n.className = "note " + (x.ok ? "info" : "warn"); n.textContent = x.text; host.appendChild(n); });
    $(m.id + "-run").disabled = !r.ok; $(m.id + "-script").disabled = !r.ok;
    m.ok = r.ok;
  }

  // ------------------------------------------------------------------ forms
  function buildTransient() {
    const t = A.case.transient, host = $("t-form"); host.innerHTML = "";
    const again = () => { buildTransient(); saved(); };
    field(host, "Measurement", sel(t, "kind", A.info.transients.kinds.map(k => k.id), A.info.transients.kinds.map(k => k.name), again), "",
      "Photoconductance decay: the wafer without contacts. Transient photovoltage: the open-circuit cell. Transient photocurrent: the cell held at a contact voltage.");
    const kd = A.info.transients.kinds.find(k => k.id === t.kind); $("t-sketch-text").textContent = kd ? kd.text : "";
    field(host, "Steady light", sel(t, "steady", ["none", "case", "uniform"], ["None (dark)", "The light of the case", "Uniform generation"], again), "",
      "The light that stays on while the small step is made. A transient photovoltage needs one.");
    if (t.steady === "case") field(host, "Light of the case (factor)", num(t, "suns"), "×", "The optical generation of the case, averaged along the surface, times this factor.");
    if (t.steady === "uniform") field(host, "Generation", num(t, "g_uniform"), "cm⁻³ s⁻¹", "Uniform generation through the thickness of the wafer.");
    if (t.steady === "none") field(host, "Size of the step", num(t, "step_dark"), "cm⁻³ s⁻¹", "Uniform generation that is switched off at time zero.");
    else field(host, "Size of the step", num(t, "step_percent"), "% of the steady generation", "The share of the steady generation that is switched off at time zero. Keep it small: the response is linear in it.");
    const cols = ["average", "1", "2", "3", "4", "5"], lab = ["Average of the columns", "Column 1", "Column 2", "Column 3", "Column 4", "Column 5"];
    field(host, "Front surface", sel(t, "front", cols, lab), "", "The surface recombination and shunts of the front, from the columns of the Surfaces tab, weighted by their widths, or one column alone.");
    field(host, "Rear surface", sel(t, "rear", cols, lab), "", "The same for the rear.");
    if (t.kind !== "pcd") field(host, "Contact resistivity", num(t, "contact_rho"), "mΩ·cm²", "Resistivity of the full-area contacts of the wafer. 0 is an ideal contact.");
    if (t.kind === "tpc") field(host, "Contact voltage", num(t, "voltage"), "V", "The voltage the cell is held at while the current decays. 0 is short circuit.");
    const a = $("t-adv-form"); a.innerHTML = "";
    field(a, "Time span", sel(t, "span", ["auto", "manual"], ["Several decay times", "Given"], () => { buildTransient(); saved(); }), "", "The span of the curves: a number of the slowest decay time of the wafer, or a time you give.");
    if (t.span === "auto") field(a, "Decay times", num(t, "decay_times"), "", "The span in units of the slowest decay time.");
    else field(a, "End time", num(t, "t_end_us"), "µs", "The last time of the curves.");
    field(a, "Time steps", num(t, "steps", { integer: true }), "", "Number of equal time steps (20 to 4000).");
    sketchT(); check(M.transient);
  }
  function buildLumin() {
    const l = A.case.luminescence, host = $("l-form"); host.innerHTML = "";
    const again = () => { buildLumin(); saved(); };
    field(host, "Image", sel(l, "mode", ["el", "pl"], ["Electroluminescence (dark, at a voltage)", "Photoluminescence (under the light of the case)"], again), "",
      "Electroluminescence: the dark cell held at a voltage emits. Photoluminescence: the cell under the light of the case emits.");
    if (l.mode === "el") field(host, "Voltage", num(l, "voltage"), "V", "Contact voltage of the dark cell.");
    else {
      field(host, "State", sel(l, "state", ["open", "voltage"], ["Open circuit", "Held at a voltage"], again), "", "Whether the cell is left open or held at a contact voltage while the light shines.");
      if (l.state === "voltage") field(host, "Voltage", num(l, "pl_voltage"), "V", "Contact voltage; 0 is short circuit.");
      field(host, "Light of the case (factor)", num(l, "suns"), "×", "The illumination of the case times this factor.");
    }
    field(host, "Camera looks at", sel(l, "side", ["front", "rear"], ["The front", "The rear"]), "", "The side the emitted photons are counted on.");
    field(host, "Shortest wavelength", num(l, "lam_min"), "nm", "Lower end of the band the camera sees (a flat response over the band).");
    field(host, "Longest wavelength", num(l, "lam_max"), "nm", "Upper end of the band.");
    const a = $("l-adv-form"); a.innerHTML = "";
    field(a, "Wavelengths in the band", num(l, "lam_points", { integer: true }), "", "How many wavelengths the band is sampled at (1 to 60).");
    const bw = document.createElement("label"); bw.className = "check"; bw.id = "l-balance";       // Gate G55
    bw.dataset.help = "Where the photons of radiative recombination go: out through the front, out through the rear, or absorbed again in the wafer, over the band's wavelengths, and the share absorbed again (the photon recycling factor). Needs a radiative model of the silicon (Bulk tab).";
    const bc = document.createElement("input"); bc.type = "checkbox"; bc.checked = l.balance === true;
    bc.addEventListener("change", () => { if (bc.checked) l.balance = true; else delete l.balance; saved(); });
    bw.appendChild(bc); bw.appendChild(document.createTextNode(" photon bookkeeping")); a.appendChild(bw);
    $("l-sketch").innerHTML = ""; check(M.lumin);
  }
  function sketchT() {
    const host = $("t-sketch"); if (!host || !A.case) return;
    host.innerHTML = "";
    const t = A.case.transient, ink = A.css("--chart-ink"), Wd = 300, H = 130;
    const svg = E("svg", { viewBox: `0 0 ${Wd} ${H}`, "font-family": "Arial, sans-serif" });
    svg.appendChild(E("rect", { x: 40, y: 40, width: 220, height: 50, fill: "#c9d3dc", stroke: ink }));
    if (t.kind !== "pcd") {
      svg.appendChild(E("rect", { x: 40, y: 34, width: 220, height: 6, fill: "#7f7f7f", stroke: ink, "stroke-width": 0.4 }));
      svg.appendChild(E("rect", { x: 40, y: 90, width: 220, height: 6, fill: "#7f7f7f", stroke: ink, "stroke-width": 0.4 }));
    }
    svg.appendChild(E("text", { x: 150, y: 120, "font-size": 11, fill: ink, "text-anchor": "middle" }, t.kind === "pcd" ? "wafer, no contacts" : "wafer between full-area contacts"));
    if (t.steady !== "none") for (let i = 0; i < 5; i++) svg.appendChild(E("path", { d: `M ${70 + i * 40} 8 L ${70 + i * 40} 28`, stroke: "#ff7f0e", "stroke-width": 1.5, "marker-end": "none" }));
    svg.appendChild(E("text", { x: 150, y: 20, "font-size": 11, fill: ink, "text-anchor": "middle", dy: -12 }, t.steady === "none" ? "dark" : "steady light + step"));
    host.appendChild(svg);
  }

  // ------------------------------------------------------------------ results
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
  const S = () => Charts.SERIES;
  function draw(m) {
    const r = m.result; if (!r) return;
    $(m.id + "-empty").hidden = true; $(m.id + "-results").hidden = false; $(m.id + "-csv").disabled = false;
    if (m === M.transient) drawTransient(r); else drawLumin(r);
  }
  Object.defineProperty(M, "draw", { value: draw });                   // not listed among the tabs when they are looped over
  function drawTransient(r) {
    const tl = $("t-tiles"); tl.innerHTML = "";
    const k = r.settings.kind, us = r.t.map(v => v * 1e6);
    const norm = a => { const a0 = a[0] || 1; return a.map(v => (v == null ? null : v / a0)); };
    tile(tl, "Slowest decay time (µs)", f(1e6 / r.rates[0], 3), "of the wafer, from its slowest mode");
    const te = r.tau_eff; const i0 = Math.max(1, Math.floor(te.length / 20));
    tile(tl, "Effective lifetime at the start (µs)", f(te[i0] * 1e6, 3), "from the decay at the start of the step");
    tile(tl, "Size of the step (cm⁻³ s⁻¹)", sci(r.dg_av), "generation switched off at time zero");
    tile(tl, "Steady excess carrier density (cm⁻³)", sci(r.steady.dn_av), r.settings.steady === "none" ? "dark" : "under the steady light");
    if (k === "tpv") tile(tl, "Open-circuit voltage (V)", f(r.steady.start_voltage, 4), "of the wafer with its contacts");
    if (k === "tpc") tile(tl, "Steady current (mA/cm²)", f(r.steady.j_terminal * 1000, 4), "at " + f(r.steady.voltage, 3) + " V");
    tile(tl, "Wafer", r.wafer.type + "-type, " + f(r.wafer.height_um, 0) + " µm", sci(r.wafer.doping) + " cm⁻³");
    const g = $("t-grid"); g.innerHTML = "";
    const c1 = panel(g, "Decay");
    const ser = [{ name: "excess carrier density", x: us, y: norm(r.dn_av), markers: false }];
    if (k === "pcd") ser.push({ name: "photoconductance", x: us, y: norm(r.sigma), dash: true, color: S()[1] });
    Charts.line(c1, { series: ser, xlabel: "Time (µs)", ylabel: "Relative to the start", ylog: true, xtight: true, height: 300, legend: true, legendPos: "bl" });
    const c2 = panel(g, "Effective lifetime");
    Charts.line(c2, { series: [{ name: "effective lifetime", x: us, y: te.map(v => (v == null ? null : v * 1e6)), markers: false }], xlabel: "Time (µs)", ylabel: "Effective lifetime (µs)", xtight: true, height: 300 });
    if (k === "tpv") {
      const c3 = panel(g, "Voltage");
      Charts.line(c3, { series: [{ name: "voltage change", x: us, y: r.v.map(v => (v == null ? null : v * 1000)), markers: false }], xlabel: "Time (µs)", ylabel: "Voltage change (mV)", xtight: true, height: 300 });
    }
    if (k === "tpc") {
      const c3 = panel(g, "Current");
      Charts.line(c3, { series: [{ name: "current change", x: us, y: r.j.map(v => (v == null ? null : v * 1000)), markers: false }], xlabel: "Time (µs)", ylabel: "Current density change (mA/cm²)", xtight: true, height: 300 });
    }
    warn($("t-warnings"), []);
  }
  function warn(host, w) {
    host.innerHTML = "";
    if (w && w.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings</b><br>" + w.map(esc).join("<br>"); host.appendChild(n); }
  }
  function drawLumin(r) {
    const tl = $("l-tiles"); tl.innerHTML = "";
    tile(tl, "Photon flux (cm⁻² s⁻¹)", sci(r.total), "mean over the surface, in the band");
    tile(tl, "Brightest to faintest", r.min > 0 ? f(r.max / r.min, 2) : "–", "ratio over the map");
    tile(tl, r.open_circuit ? "Open-circuit voltage (V)" : "Voltage (V)", f(r.voltage, 4));
    tile(tl, "Terminal current (mA/cm²)", f(r.j_terminal * 1000, 4));
    const g = $("l-grid"); g.innerHTML = "";
    const title = r.settings.mode === "el" ? "Electroluminescence" : "Photoluminescence";
    const c = panel(g, title + " map");
    if (r.dimension === "3D") {
      Charts.heatmap(c, { values: r.image, x: r.x_mm, z: r.y_mm, zscale: 1, xlabel: "x (mm)", zlabel: "y (mm)", clabel: "Photon flux (cm⁻² s⁻¹)" });
    } else {
      Charts.line(c, { series: [{ name: "photon flux", x: r.x_mm, y: r.image, markers: false }], xlabel: "x (mm)", ylabel: "Photon flux (cm⁻² s⁻¹)", xtight: true, height: 300 });
    }
    const c2 = panel(g, "Spectrum");
    Charts.line(c2, { series: [{ name: "photon flux", x: r.lam_nm, y: r.spectrum, markers: true }], xlabel: "Wavelength (nm)", ylabel: "Photon flux per wavelength (cm⁻² s⁻¹ nm⁻¹)", xtight: true, height: 300 });
    if (r.balance) {                                                  // Gate G55
      const b = r.balance;
      tile(tl, "Radiative recombination (cm⁻² s⁻¹)", sci(b.R_rad), "per area, over the thickness");
      tile(tl, "Out through the front", f(100 * b.escaped_front / b.R_rad, 3) + " %", "of the radiative recombination");
      tile(tl, "Out through the rear", f(100 * b.escaped_rear / b.R_rad, 3) + " %", "of the radiative recombination");
      tile(tl, "Photon recycling factor", f(b.recycling_factor, 4), "share absorbed again in the wafer");
    }
    warn($("l-warnings"), []);
  }
  function csv(m) {
    const r = m.result; if (!r) return;
    const L = [];
    if (m === M.transient) {
      L.push("time_s,average_excess_density_cm-3,photoconductance_S,effective_lifetime_s,voltage_change_V,current_change_A_per_cm2");
      r.t.forEach((t, i) => L.push([t, r.dn_av[i], r.sigma[i], r.tau_eff[i], r.v[i], r.j[i]].map(v => (v == null ? "" : v)).join(",")));
    } else {
      L.push("# image: x_mm" + (r.dimension === "3D" ? ",y_mm" : "") + ",photon_flux_cm-2_s-1");
      if (r.dimension === "3D") r.image.forEach((col, i) => col.forEach((q, j) => L.push([r.x_mm[i], r.y_mm[j], q].join(","))));
      else r.image.forEach((q, i) => L.push([r.x_mm[i], q].join(",")));
      L.push("", "# spectrum", "wavelength_nm,photon_flux_cm-2_s-1_nm-1");
      r.lam_nm.forEach((l, i) => L.push([l, r.spectrum[i]].join(",")));
      if (r.balance) L.push("", "# photon bookkeeping (cm-2 s-1)", "R_rad,escaped_front,escaped_rear,reabsorbed,recycling_factor",
                            [r.balance.R_rad, r.balance.escaped_front, r.balance.escaped_rear, r.balance.reabsorbed, r.balance.recycling_factor].join(","));
    }
    A.download(A.safeName() + (m === M.transient ? "_transients.csv" : "_luminescence.csv"), L.join("\n") + "\n", "text/csv");
  }

  // ------------------------------------------------------------------ wiring
  function reset() {
    Object.values(M).forEach(m => {
      m.result = null;
      $(m.id + "-results").hidden = true; $(m.id + "-empty").hidden = false; $(m.id + "-csv").disabled = true; $(m.id + "-steps").innerHTML = ""; $(m.id + "-error").innerHTML = "";
    });
  }
  function rebuild() { if (!A.case || !A.info) return; ensure(); buildTransient(); buildLumin(); markStale(); }
  A.on("ready", () => {
    Object.values(M).forEach(m => {
      $(m.id + "-run").addEventListener("click", () => runJob(m));
      $(m.id + "-cancel").addEventListener("click", () => cancel(m));
      $(m.id + "-script").addEventListener("click", () => script(m));
      $(m.id + "-csv").addEventListener("click", () => csv(m));
    });
    rebuild();
  });
  A.on("case", () => { reset(); rebuild(); });
  A.on("reset", () => { reset(); });
  let devTimer = null;
  A.on("changed", () => { clearTimeout(devTimer); devTimer = setTimeout(() => { if (!A.case || !A.case.transient) return; markStale(); check(M.transient); check(M.lumin); }, 400); });
  A.on("tab", name => { if (name === "transients") { check(M.transient); sketchT(); if (M.transient.result) draw(M.transient); } if (name === "luminescence") { check(M.lumin); if (M.lumin.result) draw(M.lumin); } });
  A.on("theme", () => { sketchT(); if (M.transient.result) draw(M.transient); if (M.lumin.result) draw(M.lumin); });
})();

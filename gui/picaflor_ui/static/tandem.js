/* The Tandem tab: a top cell over the cell of the case, in series. The top cell is a lumped circuit model (optical tables and
   a two-diode law) or the perovskite cell of the Perovskite tab (with its mobile ions). The settings live in App.case.tandem;
   they do not change the results of the other tabs. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const clone = o => JSON.parse(JSON.stringify(o));
  const f = (x, n) => (x == null || !isFinite(x) ? "–" : Number(x).toFixed(n));
  const sci = x => (x == null || !isFinite(x) ? "–" : Number(x).toExponential(3));
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const T = window.Tandem = { job: null, result: null, request: null, ok: false };

  const spec = () => A.info.tandem;
  function ensure() { if (A.case && A.info) A.case.tandem = Object.assign(clone(spec().defaults), A.case.tandem || {}); }
  function saved() { A.saveDraft(); markStale(); if (window.Cost) Cost.schedule(); check(); }

  // ------------------------------------------------------------------ inputs bound to App.case.tandem
  function num(key) {
    const t = A.case.tandem, inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false; inp.setAttribute("inputmode", "decimal");
    inp.dataset.key = key;
    inp.value = t[key] == null ? "" : (typeof t[key] === "number" ? A.plain(t[key]) : String(t[key]));
    inp.addEventListener("input", () => { const n = A.parse(inp.value.trim()); inp.classList.toggle("bad", isNaN(n)); t[key] = isNaN(n) ? inp.value : n; saved(); });
    return inp;
  }
  function sel(key, options, labels, on) {
    const t = A.case.tandem, s = document.createElement("select"); s.dataset.key = key;
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = String(o); op.textContent = labels[i]; s.appendChild(op); });
    s.value = String(t[key]);
    s.addEventListener("change", () => { t[key] = s.value; (on || saved)(); });
    return s;
  }
  function rows(key) {
    const t = A.case.tandem, ta = document.createElement("textarea"); ta.spellcheck = false; ta.rows = 3; ta.dataset.key = key;
    ta.placeholder = "wavelength (nm), fraction";
    ta.value = Array.isArray(t[key]) ? t[key].map(r => r.map(A.plain).join(", ")).join("\n") : String(t[key] || "");
    ta.addEventListener("input", () => {
      const lines = ta.value.split("\n").map(x => x.trim()).filter(Boolean);
      const rr = lines.map(l => l.split(/[,;\s]+/).map(A.parse));
      const bad = rr.some(r => r.length !== 2 || r.some(isNaN));
      ta.classList.toggle("bad", bad); t[key] = bad ? ta.value : rr; saved(); sketch();
    });
    return ta;
  }
  function check1(key, label) {
    const t = A.case.tandem, w = document.createElement("label"); w.className = "check";
    const c = document.createElement("input"); c.type = "checkbox"; c.dataset.key = key; c.checked = !!t[key];
    c.addEventListener("change", () => { t[key] = c.checked; saved(); });
    w.appendChild(c); w.appendChild(document.createTextNode(" " + label)); return w;
  }
  const field = (host, label, input, unit, help) => A.field(host, label, input, unit, help);

  const pvk = () => A.case.tandem.top_model === "perovskite";
  function modelBox() {
    const t = A.case.tandem, host = $("td-model"); host.innerHTML = "";
    field(host, "Top cell", sel("top_model", ["lumped", "perovskite"], ["Lumped circuit model (optical tables and two diodes)", "Perovskite cell of the Perovskite tab"], () => { reset(); build(); saved(); }), "",
      "The lumped circuit model describes the top cell by the light it absorbs and a two-diode law that you give. The perovskite cell is the one of the Perovskite tab, solved with its mobile ions, so the tandem also has scans and hysteresis.");
    $("td-intro-lumped").hidden = pvk(); $("td-intro-pvk").hidden = !pvk();
    $("td-example").hidden = pvk(); $("td-example-note").hidden = pvk();
    $("td-form-title").textContent = pvk() ? "Tandem with the perovskite cell" : "Top cell";
    $("td-side-lumped").hidden = pvk(); $("td-side-pvk").hidden = !pvk();
    return t;
  }
  function buildPvk() {
    const t = A.case.tandem, host = $("td-form"); host.innerHTML = "";
    const again = () => { build(); saved(); };
    field(host, "Optics", sel("pvk_optics", ["stack", "table"], ["Optical stack on silicon (the Perovskite tab's optical layers)", "Transmission table"], again), "",
      "Optical stack: the optical layers of the Perovskite tab on silicon, with reflection and interference; the generation in the perovskite and the light that enters the case both come from it. Transmission table: the Perovskite tab's own light for the top cell, and a table of the fraction that reaches the case.");
    if (t.pvk_optics === "table") field(host, "Transmission to the case", rows("pvk_transmission"), "nm, 0–1", "The fraction of the light of the Optics tab that reaches the case, against wavelength; linear in between, zero outside the table. The example values are illustrative.");
    else {
      field(host, "Surface under the top cell", sel("texture", ["planar", "pyramids", "regular", "random"], ["Planar", "Upright pyramids (conformal layers)", "Regular pyramids, every ray path traced", "Random pyramids, every ray path traced (illustrative model)"], again), "",
        "Upright pyramids: the light meets a facet at 54.7° and its reflection the next facet at 15.8°; rays that take other paths are not counted. Traced: every path of the rays over the facets is followed, on a lattice of equal pyramids or on a model of a random texture (pyramids of random height and place; the model's numbers are illustrative). The top cell covers the facets, whose area is √3 times the cell area.");
      const fi = document.createElement("div"); fi.appendChild(check1("front_internal", "the silicon's front reflectances from the top stack")); host.appendChild(fi);
      fi.title = "The silicon's front internal reflectances (for light inside the silicon that meets its front) worked out from the optical stack above it, in place of those of the device file in the regions under the top cell. Not with the glass of the Perovskite tab.";
      if ((t.texture || "planar") === "planar") {                    // Gate G52: a textured interface on planar stacks
        ["thickness_var", "graded"].forEach(k => { if (t[k] == null) t[k] = false; });
        if (t.tv_layer == null) t.tv_layer = 1; if (t.tv_width == null) t.tv_width = 10; if (t.tv_members == null) t.tv_members = 5;
        if (t.graded_height == null) t.graded_height = 100; if (t.graded_profile == null) t.graded_profile = "linear";
        const tv = document.createElement("div"); tv.appendChild(check1("thickness_var", "a layer's thickness varies over the cell")); host.appendChild(tv);
        tv.title = "For a top cell on a rough or textured surface whose layers vary in thickness over lengths far above the wavelength: reflection, transmission, absorption and generation are the mean over planar stacks with each thickness.";
        tv.querySelector("input").addEventListener("change", again);
        if (t.thickness_var) {
          field(host, "Layer whose thickness varies", num("tv_layer"), "", "The line of the Perovskite tab's optical layers, counted from 1.");
          field(host, "Spread of the thickness", num("tv_width"), "%", "The thicknesses run evenly from the layer's thickness less this share to the thickness plus this share.");
          field(host, "Number of thicknesses", num("tv_members"), "", "3 to 15 planar stacks, each with the same weight.");
        }
        const gr = document.createElement("div"); gr.appendChild(check1("graded", "a graded region between the top cell and the silicon")); host.appendChild(gr);
        gr.title = "For a texture whose features are small against the wavelength: between the last layer of the top cell and the silicon the material changes gradually from one to the other (an effective medium in 40 sublayers), which lowers the reflection at that interface. The last layer's material fills the graded region and absorbs over its share of the height.";
        gr.querySelector("input").addEventListener("change", again);
        if (t.graded) {
          field(host, "Height of the graded region", num("graded_height"), "nm", "The depth over which the last layer's material gives way to silicon (1 to 5000 nm).");
          field(host, "Share of silicon over the depth", sel("graded_profile", ["linear", "pyramids"], ["Rising evenly", "As upright pyramids (with the square of the depth)"]), "", "How the volume share of silicon rises from the top cell's last layer (0) to the silicon (1).");
        }
      }
    }
    field(host, "Resistance between the cells", num("ic_r"), "Ω·cm²", "A series resistance between the top cell and the case (the recombination contact). 0: none.");
    const j0 = num("ic_j0"); j0.addEventListener("change", again);
    field(host, "Diode between the cells: J0", j0, "A/cm²", "Saturation current of a diode between the cells that conducts in the direction of the photocurrent. 0: no diode.");
    if (+t.ic_j0 > 0) field(host, "Diode between the cells: ideality", num("ic_n"), "", "Ideality factor of that diode.");
    if (t.pvk_optics === "stack") field(host, "Luminescent coupling", sel("eta_mode", ["given", "optics"], ["A number", "From the optics"], again), "",
      "From the optics: the share of the top cell's radiative recombination at each depth that enters the silicon, by reciprocity from the optical stack, times the share the silicon collects. A number: typed below.");
    if (t.pvk_optics === "stack" && t.eta_mode === "optics") field(host, "Collected share in the silicon", num("collection"), "0–1", "The share of the photons entering the silicon that it collects as current (1 is an idealisation).");
    else field(host, "Luminescent coupling", num("eta"), "0–1", "The share of the top cell's radiative recombination that the case collects as current. 0: none.");
    const sw = document.createElement("div"); sw.appendChild(check1("pvk_scans", "a forward and a reverse scan")); host.appendChild(sw);
    sw.querySelector("input").addEventListener("change", again);
    if (t.pvk_scans) field(host, "Scan rate", num("pvk_rate"), "V/s", "Rate of the two scans of the tandem voltage, from the stabilised state at 0 V to just above the open-circuit voltage and back.");
    if (t.tstep == null) t.tstep = false;                                                // Gate G55
    [["tstep_v0", 0.0], ["tstep_v1", 1.7], ["tstep_tmin", 1e-6], ["tstep_tmax", 100.0], ["tstep_n", 41]].forEach(([k, v]) => { if (t[k] == null) t[k] = v; });
    const tsw = document.createElement("div"); tsw.appendChild(check1("tstep", "a step of the tandem voltage in time")); host.appendChild(tsw);
    tsw.title = "The tandem is held at the first voltage until its ions are at rest, then the voltage jumps to the second at t = 0 and the current is followed in time while the perovskite's ions move. The example values are illustrative.";
    tsw.querySelector("input").addEventListener("change", again);
    if (t.tstep) {
      field(host, "Step from", num("tstep_v0"), "V", "The tandem voltage of the stabilised start.");
      field(host, "Step to", num("tstep_v1"), "V", "The tandem voltage after t = 0.");
      field(host, "First time", num("tstep_tmin"), "s", "The first output time after the step.");
      field(host, "Last time", num("tstep_tmax"), "s", "The last output time; long enough for the ions to settle (100 s for the published sets).");
      field(host, "Times", num("tstep_n"), "", "Number of output times, evenly spaced on a logarithmic scale (3 to 201).");
    }
    const a = $("td-adv-form"); a.innerHTML = "";
    const sc = document.createElement("div"); sc.appendChild(check1("stored_charge", "the case's stored charge in scans")); a.appendChild(sc);
    field(a, "Shunt across the case", num("bottom_shunt"), "Ω·cm²", "A shunt resistance across the bottom cell; it matters when the bottom cell limits the current and is pushed into reverse. 0: none.");
    field(a, "Breakdown voltage of the case", num("bottom_breakdown"), "V", "Reverse voltage at which the bottom cell's junction breaks down (Miller's multiplication factor). 0: none.");
    field(a, "Miller's exponent", num("bottom_m"), "", "Exponent m of the multiplication factor 1 / (1 − (|V| / breakdown voltage)^m). A measured property of the junction; needed with a breakdown voltage.");
    field(a, "Voltage step of the case's curve", num("bottom_step"), "V", "Step between the voltages at which the case is solved under the top cell.");
    field(a, "Lowest voltage of the case's curve", num("bottom_reverse"), "V", "0: the case's curve starts at 0 V and goes on below it as a straight line. −20 to −0.05 V: the case is solved down to this voltage in steps of 0.05 V, so its own shunts and saturation currents give its reverse branch.");
    field(a, "Recorded points of a scan", num("pvk_points"), "", "Number of recorded points of each scan (11 to 801). The time steps are chosen by the solver.");
    sketch(); check();
  }
  function build() {
    const t = modelBox();
    if (pvk()) return buildPvk();
    const host = $("td-form"); host.innerHTML = "";
    const again = () => { build(); saved(); };
    field(host, "Absorptance", rows("absorptance"), "nm, 0–1", "The fraction of the light that the top cell absorbs in its junction, against wavelength; one line per point, linear in between, zero outside the table. Each absorbed photon gives one electron.");
    field(host, "Reflectance", rows("reflectance"), "nm, 0–1", "The fraction reflected at the front of the top cell. Empty: none.");
    field(host, "Parasitic absorptance", rows("parasitic"), "nm, 0–1", "The fraction lost in the top cell's other layers (contacts, transport layers). Empty: none. The light that reaches the case is 1 − reflectance − absorptance − parasitic.");
    field(host, "Short-circuit current", sel("jsc_mode", ["spectrum", "given"], ["From the absorptance and the spectrum", "Given"], again), "",
      "From the spectrum of the Optics tab and the absorptance table, or a value you give.");
    if (t.jsc_mode === "given") field(host, "Top cell Jsc", num("jsc"), "A/cm²", "The top cell's short-circuit current density.");
    field(host, "J01", sel("j01_mode", ["radiative", "given"], ["From the band gap and the radiative efficiency", "Given"], again), "",
      "The saturation current of the ideal diode: the radiative limit from the band gap divided by the external radiative efficiency, or a value you give.");
    if (t.j01_mode === "given") field(host, "J01", num("j01"), "A/cm²", "Saturation current density of the diode with the ideality factor below.");
    else {
      field(host, "Band gap", num("eg"), "eV", "Band gap of the top cell absorber.");
      field(host, "External radiative efficiency", num("eta_ext"), "0–1", "The share of the recombination that leaves the cell as light; J01 is its radiative value divided by this.");
    }
    field(host, "Refractive index", num("n_index"), "", "Refractive index of the top cell absorber; it sets the share of the emitted light that goes down into the case.");
    field(host, "J02", num("j02"), "A/cm²", "Saturation current density of the second diode (ideality factor 2). 0: none.");
    field(host, "Series resistance", num("rs"), "Ω·cm²", "Series resistance of the top cell alone.");
    field(host, "Shunt resistance", num("rsh"), "Ω·cm²", "Shunt resistance of the top cell. 0: no shunt.");
    const lc = document.createElement("div"); lc.appendChild(check1("coupling", "luminescent coupling: light emitted by the top cell reaches the case"));
    host.appendChild(lc);
    const a = $("td-adv-form"); a.innerHTML = "";
    field(a, "Ideality factor", num("n1"), "", "Ideality factor of the first diode.");
    field(a, "Radiative J01 from", sel("j01_rad", ["absorptance", "sq"], ["The absorptance table", "A step at the band gap"]), "",
      "The radiative limit uses the absorptance table, or an absorptance of 1 above the band gap and 0 below it.");
    field(a, "Points of the curve", num("points"), "", "Number of points of the drawn tandem curve (10 to 400). The figures (Voc, Jsc, FF) are found exactly, not from these points.");
    sketch(); check();
  }
  function example() {
    A.case.tandem = Object.assign(clone(spec().defaults), { top_model: A.case.tandem.top_model }); build(); saved();
    A.status("The illustrative top cell is in the form.");
  }

  // ------------------------------------------------------------------ sketch
  function sketch() {
    const host = $("td-sketch"); if (!host || !A.case) return;
    host.innerHTML = "";
    const ink = A.css("--chart-ink"), W = 300, H = 150;
    const svg = E("svg", { viewBox: `0 0 ${W} ${H}`, "font-family": "Arial, sans-serif" });
    for (let i = 0; i < 5; i++) svg.appendChild(E("path", { d: `M ${60 + i * 45} 4 L ${60 + i * 45} 24`, stroke: "#ff7f0e", "stroke-width": 1.5 }));
    svg.appendChild(E("rect", { x: 40, y: 30, width: 220, height: 30, fill: "#d9b26f", stroke: ink }));
    svg.appendChild(E("text", { x: 150, y: 50, "font-size": 11, fill: ink, "text-anchor": "middle" }, pvk() ? "perovskite cell (ETL, perovskite, HTL)" : "top cell (absorbs the short wavelengths)"));
    svg.appendChild(E("rect", { x: 40, y: 66, width: 220, height: 50, fill: "#c9d3dc", stroke: ink }));
    svg.appendChild(E("text", { x: 150, y: 95, "font-size": 11, fill: ink, "text-anchor": "middle" }, "bottom cell: the case"));
    svg.appendChild(E("text", { x: 150, y: 138, "font-size": 11, fill: ink, "text-anchor": "middle" }, "in series: the same current through both"));
    host.appendChild(svg);
  }

  // ------------------------------------------------------------------ jobs
  function requestOf() {
    const c = clone(A.case);
    ["name", "description", "tasks", "edge_cell", "full_cell", "transient", "luminescence"].forEach(k => { delete c[k]; });
    if (!pvk()) delete c.perovskite;                       // the lumped top cell does not use the Perovskite tab
    return JSON.stringify(c);
  }
  function markStale() {
    const stale = !!T.result && T.request !== requestOf();
    $("td-stale").hidden = !stale; $("td-results").classList.toggle("stale", stale);
  }
  function steps(s) {
    const host = $("td-steps"); host.innerHTML = "";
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
  function busy(b) { $("td-run").hidden = b; $("td-cancel").hidden = !b; }
  async function run() {
    if (T.job) return;
    $("td-error").innerHTML = ""; $("td-steps").innerHTML = "";
    const req = requestOf();
    let job;
    try { job = await A.postJSON("/api/tandem/run", { case: A.case, force: $("td-force").checked }); }
    catch (e) { error($("td-error"), e.message); return; }
    T.job = job; busy(true); $("td-status").textContent = "Running…";
    const s = await A.pollJob(job, { progress: s => { steps(s); $("td-status").textContent = (s.state === "running" ? "Running… " : "") + s.elapsed.toFixed(1) + " s"; },
                                     error: msg => error($("td-error"), msg) });
    T.job = null; busy(false);
    if (!s) return;
    if (s.state === "cancelled") { $("td-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { error($("td-error"), s.error); $("td-status").textContent = "Stopped."; return; }
    $("td-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    T.result = s.result; T.request = req; T.jobKey = s.key;
    draw(); markStale(); A.status("Done.");
  }
  async function cancel() { if (T.job) { try { await A.postJSON(`/api/jobs/${T.job.id}/cancel`, {}); } catch (e) { /* finished */ } } }
  async function script() {
    try { const r = await A.api("POST", "/api/export/tandem", { case: A.case }); A.download(A.safeName() + "_tandem.py", r.text, "text/x-python"); }
    catch (e) { error($("td-error"), e.message); }
  }
  async function check() {
    const host = $("td-check"); if (!host || !A.case || !A.case.tandem) return;
    let r;
    try { r = await A.postJSON("/api/tandem/check", { case: A.case }); }
    catch (e) { host.innerHTML = ""; error(host, e.message); return; }
    host.innerHTML = "";
    r.items.forEach(x => { const n = document.createElement("div"); n.className = "note " + (x.ok ? "info" : "warn"); n.textContent = x.text; host.appendChild(n); });
    $("td-run").disabled = !r.ok; $("td-script").disabled = !r.ok; T.ok = r.ok;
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
  function drawPvk(r) {
    const t = r.tandem, tl = $("td-tiles"); tl.innerHTML = "";
    tile(tl, "Efficiency (%)", f(t.efficiency, 2), "stabilised, of the tandem");
    tile(tl, "Open-circuit voltage (V)", f(t.voc, 4), "top " + f(r.top.voc, 4) + " V + bottom " + f(r.bottom.voc, 4) + " V");
    tile(tl, "Short-circuit current (mA/cm²)", f(t.jsc * 1000, 3), "top " + f(r.top.jsc * 1000, 3) + ", bottom " + f(r.bottom.jsc * 1000, 3));
    tile(tl, "Fill factor (%)", f(t.ff * 100, 2));
    tile(tl, "Maximum power (mW/cm²)", f(t.pmax * 1000, 3), "at " + f(t.vmpp, 4) + " V: top " + f(r.top.v_mpp, 4) + ", bottom " + f(r.bottom.v_mpp, 4));
    if (r.settings && r.settings.eta_mode === "optics" && r.top.eta != null) tile(tl, "Luminescent coupling η", f(r.top.eta, 4), "from the optics, collected share " + r.settings.collection);
    if (r.scans) tile(tl, "Hysteresis index", f(r.scans.hi, 4), "at " + A.plain(r.scans.rate) + " V/s; forward " + f(r.scans.forward.figures.pmax * 1000, 3) + ", reverse " + f(r.scans.reverse.figures.pmax * 1000, 3) + " mW/cm²");
    if (r.top.area_factor > 1) tile(tl, "Junction area per cell area", f(r.top.area_factor, 3), "of the top cell on the pyramids");
    if (r.front_internal) tile(tl, "Silicon front reflectances", f(r.front_internal.spec * 100, 2) + " % / " + f(r.front_internal.diff * 100, 2) + " %", "specular / diffuse, from the top stack");   // Gate G55
    if (r.coupling) tile(tl, "Emission leaving the front (%)", f(r.coupling.front * 100, 2), "depth mean, from the optics");
    const mt = $("td-match");
    mt.textContent = "The " + r.limiting + " cell has the smaller short-circuit current and limits the tandem (difference " + f(Math.abs(r.mismatch) * 1000, 3)
      + " mA/cm²). At short circuit the other cell sits at a forward voltage and the limiting cell at a reverse voltage that cancels it."
      + (r.optics.balance ? " Photon balance (mA/cm²): " + Object.keys(r.optics.balance).map(k => (k === "transmitted" ? "into the silicon" : k.replace(/_/g, " ")) + " " + f(r.optics.balance[k], 2)).join(", ") + "." : "");
    const g = $("td-grid"); g.innerHTML = "";
    const S = Charts.SERIES, c1 = panel(g, "Tandem light I–V (stabilised)");
    const j = r.curve.j.map(v => v * 1000);
    Charts.line(c1, { series: [{ name: "tandem", x: r.curve.v, y: j, markers: false },
                               { name: "perovskite cell", x: r.curve.v_top, y: j, markers: false, dash: true, color: S[1] },
                               { name: "bottom cell", x: r.curve.v_bottom, y: j, markers: false, dash: true, color: S[2] }],
                      xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl", ylim: [0, Math.max(...j) * 1.08] });
    if (r.scans) {
      const c2 = panel(g, "Scans of the tandem voltage"), fw = r.scans.forward, rv = r.scans.reverse;
      Charts.line(c2, { series: [{ name: "stabilised", x: r.curve.v, y: j, markers: false },
                                 { name: "forward scan", x: fw.v, y: fw.j.map(v => v * 1000), markers: false, dash: true, color: S[1] },
                                 { name: "reverse scan", x: rv.v, y: rv.j.map(v => v * 1000), markers: false, dash: true, color: S[2] }],
                        xlabel: "Tandem voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl", ylim: [0, Math.max(...j) * 1.08] });
      const c3 = panel(g, "Cell voltages during the scans");
      Charts.line(c3, { series: [{ name: "perovskite cell, forward", x: fw.v, y: fw.v_top, markers: false, color: S[1] }, { name: "perovskite cell, reverse", x: rv.v, y: rv.v_top, markers: false, dash: true, color: S[1] },
                                 { name: "bottom cell, forward", x: fw.v, y: fw.v_bottom, markers: false, color: S[2] }, { name: "bottom cell, reverse", x: rv.v, y: rv.v_bottom, markers: false, dash: true, color: S[2] }],
                        xlabel: "Tandem voltage (V)", ylabel: "Cell voltage (V)", height: 320, legend: true, legendPos: "br" });
    }
    if (r.tstep) {                                                     // Gate G55
      const q = r.tstep, c6 = panel(g, "Voltage step of the tandem from " + q.v0 + " V to " + q.v1 + " V");
      const k = q.t.map((x, i) => i).filter(i => q.t[i] > 0);
      Charts.line(c6, { series: [{ name: "current", x: k.map(i => q.t[i]), y: k.map(i => q.j[i] * 1000), markers: true }], xlog: true, xlabel: "Time after the step (s)", ylabel: "Current density (mA/cm²)", height: 300 });
    }
    if (r.front_internal) {
      const q = r.front_internal, c7 = panel(g, "Silicon front reflectances under the top cell");
      Charts.line(c7, { series: [{ name: "specular", x: q.lam, y: q.specular.map(v => v * 100), markers: false }, { name: "diffuse", x: q.lam, y: q.diffuse.map(v => v * 100), markers: false, dash: true, color: S[1] }],
                        xlabel: "Wavelength (nm)", ylabel: "Internal reflectance (%)", height: 300, legend: true, legendPos: "bl", ylim: [0, 100] });
    }
    if (r.coupling) {
      const q = r.coupling, c8 = panel(g, "Luminescent coupling from the optics");
      Charts.line(c8, { series: [{ name: "collected in the silicon", x: q.z_nm, y: q.into_silicon.map(v => v * 100), markers: false }], xlabel: "Position in the perovskite from the side of the light (nm)", ylabel: "Share of the emission (%)", height: 300 });
    }
    const c4 = panel(g, "Top cell optics"), o = r.optics;
    const cut = y => { const X = [], Y = []; o.lam.forEach((v, i) => { if (v >= 300 && v <= 1200) { X.push(v); Y.push(y[i]); } }); return { x: X, y: Y }; };
    const ser = [Object.assign({ name: "transmission into the case", markers: false, color: S[1] }, cut(o.transmission))];
    if (o.absorptance) ser.unshift(Object.assign({ name: "absorbed in the perovskite", markers: false }, cut(o.absorptance)));
    if (o.reflectance) ser.push(Object.assign({ name: "reflected", markers: false, color: S[3] }, cut(o.reflectance)));
    Charts.line(c4, { series: ser, xlabel: "Wavelength (nm)", ylabel: "Fraction", ylim: [0, 1.02], xtight: true, height: 320, legend: true, legendPos: "tl" });
    if (r.curve.j_lc.some(v => v > 0)) {
      const c5 = panel(g, "Luminescent coupling");
      Charts.line(c5, { series: [{ name: "current given to the case", x: r.curve.v, y: r.curve.j_lc.map(v => v * 1000), markers: false }],
                        xlabel: "Tandem voltage (V)", ylabel: "Current density (mA/cm²)", height: 320 });
    }
    const w = $("td-warnings"); w.innerHTML = "";
    if (r.warnings && r.warnings.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings</b><br>" + r.warnings.map(esc).join("<br>"); w.appendChild(n); }
  }
  function draw() {
    const r = T.result; if (!r) return;
    $("td-empty").hidden = true; $("td-results").hidden = false; $("td-csv").disabled = false;
    if (r.settings.top_model === "perovskite") return drawPvk(r);
    const t = r.tandem, tl = $("td-tiles"); tl.innerHTML = "";
    tile(tl, "Efficiency (%)", f(t.efficiency, 2), "of the tandem");
    tile(tl, "Open-circuit voltage (V)", f(t.voc, 4), "top " + f(r.top.voc, 4) + " V + bottom " + f(r.bottom.voc, 4) + " V");
    tile(tl, "Short-circuit current (mA/cm²)", f(t.jsc * 1000, 3), "top " + f(r.top.jsc * 1000, 3) + ", bottom " + f(r.bottom.jsc * 1000, 3));
    tile(tl, "Fill factor (%)", f(t.ff * 100, 2));
    tile(tl, "Maximum power (mW/cm²)", f(t.pmax * 1000, 3));
    tile(tl, "Top cell J01 (A/cm²)", sci(r.top.j01), "radiative part " + sci(r.top.j01_rad));
    if (r.settings.coupling) tile(tl, "Luminescent coupling", f(r.top.eta_lc * 100, 1) + " %", "of the top cell's radiative recombination reaches the case");
    const mt = $("td-match");
    if (r.limiting) mt.textContent = "The " + (r.limiting === "top" ? "top" : "bottom") + " cell has the smaller short-circuit current and limits the tandem (difference "
      + f(Math.abs(r.mismatch) * 1000, 3) + " mA/cm²). At short circuit the other cell sits at a forward voltage and the limiting cell at a reverse voltage that cancels it.";
    else mt.textContent = "";
    const g = $("td-grid"); g.innerHTML = "";
    const c1 = panel(g, "Tandem light I–V");
    const j = r.curve.j.map(v => v * 1000);
    const S = Charts.SERIES;
    Charts.line(c1, { series: [{ name: "tandem", x: r.curve.v, y: j, markers: false },
                               { name: "top cell", x: r.curve.v_top, y: j, markers: false, dash: true, color: S[1] },
                               { name: "bottom cell", x: r.curve.v_bottom, y: j, markers: false, dash: true, color: S[2] }],
                      xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl", ylim: [0, Math.max(...j) * 1.05] });
    const c2 = panel(g, "Top cell optics");
    Charts.line(c2, { series: [{ name: "absorptance", x: r.optics.lam, y: r.optics.absorptance, markers: false },
                               { name: "transmission to the case", x: r.optics.lam, y: r.optics.transmission, markers: false, color: S[1] }],
                      xlabel: "Wavelength (nm)", ylabel: "Fraction", ylim: [0, 1.02], xtight: true, height: 320, legend: true, legendPos: "tl" });
    if (r.settings.coupling && r.curve.j_lc.some(v => v > 0)) {
      const c3 = panel(g, "Luminescent coupling");
      Charts.line(c3, { series: [{ name: "current given to the case", x: r.curve.v, y: r.curve.j_lc.map(v => v * 1000), markers: false }],
                        xlabel: "Tandem voltage (V)", ylabel: "Current density (mA/cm²)", height: 320 });
    }
    const w = $("td-warnings"); w.innerHTML = "";
    if (r.warnings && r.warnings.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings</b><br>" + r.warnings.map(esc).join("<br>"); w.appendChild(n); }
  }
  function csv() {
    const r = T.result; if (!r) return;
    const L = ["tandem_voltage_V,current_density_A_per_cm2,top_voltage_V,bottom_voltage_V,coupling_current_A_per_cm2"];
    r.curve.v.forEach((v, i) => L.push([v, r.curve.j[i], r.curve.v_top[i], r.curve.v_bottom[i], r.curve.j_lc[i]].join(",")));
    if (r.scans) ["forward", "reverse"].forEach(k => {
      const q = r.scans[k];
      L.push("", "# " + k + " scan at " + r.scans.rate + " V/s", "time_s,tandem_voltage_V,current_density_A_per_cm2,top_voltage_V,bottom_voltage_V,coupling_current_A_per_cm2");
      q.v.forEach((v, i) => L.push([q.t[i], v, q.j[i], q.v_top[i], q.v_bottom[i], q.j_lc[i]].join(",")));
    });
    if (r.tstep) {                                                     // Gate G55
      L.push("", "# voltage step of the tandem from " + r.tstep.v0 + " V to " + r.tstep.v1 + " V", "time_s,current_density_A_per_cm2,top_voltage_V,bottom_voltage_V");
      r.tstep.t.forEach((x, i) => L.push([x, r.tstep.j[i], r.tstep.v_top[i], r.tstep.v_bottom[i]].join(",")));
    }
    if (r.front_internal) {
      L.push("", "# silicon front internal reflectances, specular " + r.front_internal.spec + ", diffuse " + r.front_internal.diff, "wavelength_nm,specular,diffuse");
      r.front_internal.lam.forEach((w, i) => L.push([w, r.front_internal.specular[i], r.front_internal.diffuse[i]].join(",")));
    }
    if (r.coupling) {
      L.push("", "# luminescent coupling, eta " + r.coupling.eta + ", leaving the front " + r.coupling.front, "position_nm,collected_share_in_silicon");
      r.coupling.z_nm.forEach((z, i) => L.push([z, r.coupling.into_silicon[i]].join(",")));
    }
    L.push("", "# bottom cell under the top cell", "voltage_V,current_density_A_per_cm2");
    r.bottom.v.forEach((v, i) => L.push([v, r.bottom.j[i]].join(",")));
    A.download(A.safeName() + "_tandem.csv", L.join("\n") + "\n", "text/csv");
  }

  // ------------------------------------------------------------------ wiring
  function reset() { T.result = null; $("td-results").hidden = true; $("td-empty").hidden = false; $("td-csv").disabled = true; $("td-steps").innerHTML = ""; $("td-error").innerHTML = ""; }
  function rebuild() { if (!A.case || !A.info) return; ensure(); build(); markStale(); }
  A.on("ready", () => {
    $("td-run").addEventListener("click", run); $("td-cancel").addEventListener("click", cancel);
    $("td-script").addEventListener("click", script); $("td-csv").addEventListener("click", csv);
    $("td-example").addEventListener("click", example);
    rebuild();
  });
  A.on("case", () => { reset(); rebuild(); });
  A.on("reset", reset);
  let timer = null;
  A.on("changed", () => { clearTimeout(timer); timer = setTimeout(() => { if (!A.case || !A.case.tandem) return; markStale(); check(); }, 400); });
  A.on("tab", name => { if (name === "tandem") { check(); markStale(); sketch(); if (T.result) draw(); } });
  A.on("perovskite", () => { if (A.case && A.case.tandem && pvk()) markStale(); });
  A.on("theme", () => { sketch(); if (T.result) draw(); });
})();

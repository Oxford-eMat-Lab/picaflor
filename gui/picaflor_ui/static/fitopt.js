/* Fit and optimise (Sweep tab): chosen inputs fitted to measured data, or the best values of chosen inputs for the efficiency or
   the maximum power. The settings stay on the page (not in the case); the values found can be put into the case. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const F = window.FitOpt = { mode: "optimise", rows: [], kind: "light_iv", target: "efficiency", max: 25, data: "", job: null, result: null };
  const fmt = v => (v == null || !isFinite(v) ? "–" : Charts.fmt(v));

  // the Sweep tab's inputs less the factors, the edge zone and its temperature sweep; with "Solve at another temperature" on, the
  // temperature of the solve itself (Gate G48)
  function list() {
    const out = (A.sweepList ? A.sweepList() : []).filter(s => !s[0].startsWith("scale.") && !s[0].startsWith("edge_cell.") && s[0] !== "device.temperature_c");
    if (A.case && A.case.temperature && A.case.temperature.on) out.push(["temperature.t_c", "Temperature of the solve (°C)"]);
    return out;
  }
  function sel(options, labels, value, on, help) {
    const s = document.createElement("select");
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = o; op.textContent = labels[i]; s.appendChild(op); });
    s.value = value; s.addEventListener("change", () => on(s.value)); if (help) s.dataset.help = help; return s;
  }
  function txt(value, on, help) {
    const i = document.createElement("input"); i.type = "text"; i.spellcheck = false; i.value = value == null ? "" : String(value);
    i.addEventListener("input", () => on(i.value)); if (help) i.title = help; return i;
  }
  const changed = () => { if (window.Cost) Cost.schedule(); };

  function defaultRow(p) {
    const v = +A.getp(p);
    return { param: p, lo: isFinite(v) && v > 0 ? v / 3 : 0, hi: isFinite(v) && v > 0 ? v * 3 : 1 };
  }
  function build() {
    if (!A.case || !A.info) return;
    const f = $("fo-form"); f.innerHTML = "";
    A.field(f, "Task", sel(["optimise", "fit"], ["Find the best values", "Fit inputs to measured data"], F.mode, v => { F.mode = v; F.max = v === "fit" ? 40 : 25; build(); changed(); }), "",
      "Find the best values: the efficiency or maximum power of the light I–V is maximised over the inputs within their bounds. Fit: the inputs are changed until the case reproduces the data.");
    if (F.mode === "optimise") A.field(f, "Maximise", sel(["efficiency", "pmax"], ["Efficiency", "Maximum power"], F.target, v => { F.target = v; changed(); }), "", "The figure of the light I–V that is maximised.");
    A.field(f, "Most evaluations", txt(F.max, v => { F.max = parseInt(v, 10); changed(); }, "The search stops after this many solves of the case (3 to 200)."), "",
      "The search stops after this many solves of the case (3 to 200). The estimate counts all of them.");
    const L = list();
    if (!F.rows.length && L.length) F.rows = [defaultRow(L[0][0])];
    F.rows = F.rows.filter(r => L.some(s => s[0] === r.param));
    const h = $("fo-inputs"); h.innerHTML = "";
    const t = document.createElement("table"); t.className = "grid"; t.id = "fo-input-table";
    t.innerHTML = "<tr><th>Input</th><th>Now</th><th>Lowest</th><th>Highest</th><th></th></tr>";
    F.rows.forEach((r, i) => {
      const tr = document.createElement("tr");
      const td0 = document.createElement("td"); td0.appendChild(sel(L.map(s => s[0]), L.map(s => s[1]), r.param, v => { F.rows[i] = defaultRow(v); build(); changed(); })); tr.appendChild(td0);
      const td1 = document.createElement("td"); td1.className = "n"; td1.textContent = fmt(+A.getp(r.param)); tr.appendChild(td1);
      [["lo", "lowest"], ["hi", "highest"]].forEach(([k, w]) => { const td = document.createElement("td"); td.appendChild(txt(r[k], v => { r[k] = A.parse(v); changed(); }, "The " + w + " value the search may try.")); tr.appendChild(td); });
      const td = document.createElement("td"); const b = document.createElement("button"); b.className = "btn"; b.textContent = "Remove";
      b.addEventListener("click", () => { F.rows.splice(i, 1); build(); changed(); }); td.appendChild(b); tr.appendChild(td);
      t.appendChild(tr);
    });
    h.appendChild(t);
    if (F.rows.length < 4) { const b = document.createElement("button"); b.className = "btn"; b.id = "fo-add"; b.textContent = "Add an input";
      b.addEventListener("click", () => { const used = new Set(F.rows.map(r => r.param)); const nx = L.find(s => !used.has(s[0])); if (nx) F.rows.push(defaultRow(nx[0])); build(); changed(); }); h.appendChild(b); }
    const d = $("fo-data-box"); d.innerHTML = "";
    if (F.mode === "fit") {
      const g = document.createElement("div"); g.className = "fields"; d.appendChild(g);
      A.field(g, "Data", sel(["light_iv", "qss"], ["Light I–V: voltage (V), current density (A/cm²)", "Lifetimes: generation (cm⁻³ s⁻¹), effective lifetime (s)"], F.kind, v => { F.kind = v; changed(); }), "",
        "Light I–V: the current density is positive when the cell generates; leave out a point at exactly zero current. Lifetimes: as the lifetime card of the Problem tab gives them.");
      const ta = document.createElement("textarea"); ta.id = "fo-data"; ta.rows = 6; ta.spellcheck = false; ta.placeholder = "one line per point: two numbers";
      ta.value = F.data; ta.addEventListener("input", () => { F.data = ta.value; changed(); });
      A.field(g, "Points", ta, "", "Paste two columns; commas, tabs or spaces separate the numbers. From 4 to 200 lines.");
    }
  }
  F.opts = function () {
    if (!F.rows.length) return null;
    const o = { mode: F.mode, params: F.rows.map(r => r.param), bounds: F.rows.map(r => [r.lo, r.hi]), max_evals: F.max };
    if (F.mode === "fit") o.data = { kind: F.kind, rows: F.data.split("\n").map(l => l.trim()).filter(Boolean).map(l => l.split(/[,;\s]+/).slice(0, 2).map(A.parse)) };
    else o.target = F.target;
    return o;
  };

  function steps(s) {
    const host = $("fo-steps"); host.innerHTML = "";
    const n = (s.steps || []).length; if (n) { const li = document.createElement("li"); li.className = "run"; li.textContent = n + " evaluation" + (n === 1 ? "" : "s") + " done"; host.appendChild(li); }
  }
  async function run() {
    if (F.job) return;
    $("fo-error").innerHTML = ""; $("fo-status").textContent = "";
    let job;
    try { job = await A.postJSON("/api/optimise/run", { case: A.case, opts: F.opts(), force: true }); }
    catch (e) { const n = document.createElement("div"); n.className = "note err"; n.textContent = e.message; $("fo-error").appendChild(n); return; }
    F.job = job; $("fo-run").hidden = true; $("fo-cancel").hidden = false; $("fo-status").textContent = "Running…";
    const s = await A.pollJob(job, { progress: s => { steps(s); $("fo-status").textContent = "Running… " + s.elapsed.toFixed(1) + " s"; },
                                     error: msg => { const n = document.createElement("div"); n.className = "note err"; n.textContent = msg; $("fo-error").appendChild(n); } });
    F.job = null; $("fo-run").hidden = false; $("fo-cancel").hidden = true;
    if (!s) return;
    if (s.state === "cancelled") { $("fo-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { $("fo-status").textContent = "Stopped."; const n = document.createElement("div"); n.className = "note err"; n.textContent = s.error.message || s.error; $("fo-error").appendChild(n); return; }
    F.result = s.result; $("fo-status").textContent = "Finished in " + s.elapsed.toFixed(1) + " s, " + s.result.evaluations + " evaluations.";
    draw();
  }
  function draw() {
    const r = F.result; if (!r) return;
    $("fo-results").hidden = false;
    const L = Object.fromEntries(list());
    const t = document.createElement("table"); t.className = "grid"; t.id = "fo-result-table";
    const fit = r.mode === "fit";
    t.innerHTML = "<tr><th>Input</th><th>Start</th><th>Found</th>" + (fit ? "<th>Standard error (%)</th>" : "") + "<th>Lowest</th><th>Highest</th></tr>";
    r.params.forEach((p, i) => { const tr = document.createElement("tr"); tr.dataset.param = p;
      [L[p] || p, fmt(r.x0[i]), fmt(r.x[i])].concat(fit ? [fmt((r.relative_standard_error || [])[i] == null ? null : r.relative_standard_error[i] * 100)] : [], [fmt(r.bounds[i][0]), fmt(r.bounds[i][1])]).forEach((v, k) => { const td = document.createElement("td"); td.className = k ? "n" : ""; td.textContent = v; tr.appendChild(td); });
      t.appendChild(tr); });
    $("fo-table").innerHTML = ""; $("fo-table").appendChild(t);
    const note = document.createElement("p"); note.className = "hint";
    note.textContent = r.mode === "fit" ? "Root-mean-square relative difference between the case and the data: " + fmt(r.rms_relative * 100) + " %."
      : "Best " + (r.target === "efficiency" ? "efficiency: " + fmt(r.value) + " %" : "maximum power: " + fmt(r.value * 1000) + " mW/cm²") + ".";
    $("fo-table").appendChild(note);
    const g = $("fo-grid"); g.innerHTML = "";
    const p = document.createElement("div"); p.className = "panel"; p.innerHTML = "<header><span></span></header>"; const ch = document.createElement("div"); ch.className = "chart"; p.appendChild(ch); g.appendChild(p);
    if (r.mode === "fit") {
      p.querySelector("span").textContent = "Data and the fitted case";
      const iv = r.data.kind === "light_iv", x = r.data.rows.map(q => q[0]);
      Charts.line(ch, { series: [{ name: "data", x, y: r.data.rows.map(q => iv ? q[1] * 1000 : q[1] * 1e6), markers: true, width: 0 },
                                 { name: "fitted case", x, y: r.model.map(v => iv ? v * 1000 : v * 1e6), markers: false, color: Charts.SERIES[1] }],
                        xlabel: iv ? "Voltage (V)" : "Generation (cm⁻³ s⁻¹)", ylabel: iv ? "Current density (mA/cm²)" : "Effective lifetime (µs)", xlog: !iv, height: 300, legend: true });
    } else {
      p.querySelector("span").textContent = "The search";
      const ys = r.history.map(h => h.value == null ? null : (r.target === "efficiency" ? h.value : h.value * 1000));
      Charts.line(ch, { series: [{ name: r.target === "efficiency" ? "efficiency" : "maximum power", x: ys.map((_, i) => i + 1), y: ys, markers: true }],
                        xlabel: "Evaluation", ylabel: r.target === "efficiency" ? "Efficiency (%)" : "Maximum power (mW/cm²)", height: 300 });
    }
  }
  function use() {
    const r = F.result; if (!r) return;
    r.params.forEach((p, i) => A.setp(p, r.x[i]));
    A.loadCase(A.case).then(() => { A.changed(); $("fo-msg").textContent = "The values found are now in the case."; });
  }

  A.on("ready", () => {
    $("fo-run").addEventListener("click", run);
    $("fo-cancel").addEventListener("click", async () => { if (F.job) { try { await A.postJSON(`/api/jobs/${F.job.id}/cancel`, {}); } catch (e) { /* finished */ } } });
    $("fo-use").addEventListener("click", use);
    build();
  });
  A.on("case", build);
  A.on("tab", name => { if (name === "sweep") build(); });
})();

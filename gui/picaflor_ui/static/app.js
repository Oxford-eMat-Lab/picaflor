/* picaflor: state, forms, device drawing, running jobs. Results are drawn in results.js. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const E = Charts.el;

  const App = window.App = {
    case: null, preview: null, info: null, result: null, resultKey: null, resultCase: null, job: null,
    stale: false, listeners: {}, previewTimer: null, previewSeq: 0,
    on(ev, f) { (this.listeners[ev] = this.listeners[ev] || []).push(f); },
    emit(ev, d) { (this.listeners[ev] || []).forEach(f => f(d)); },
  };

  // ------------------------------------------------------------------ API
  async function api(method, url, body, raw) {
    const opt = { method, headers: {} };
    if (body !== undefined) {
      if (raw) { opt.body = body; opt.headers["X-File-Name"] = raw; }
      else { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
    }
    let r;
    try { r = await fetch(url, opt); }
    catch (e) { throw new Error("The Python server did not answer. Is the window that started the program still open?"); }
    const text = await r.text();
    if (!r.ok) {
      let msg = text, lim = null;
      try { const j = JSON.parse(text); msg = j.error || text; lim = j.limit || null; } catch (e) { /* plain text */ }
      const err = new Error(msg);
      if (lim) err.limit = lim;                      // the numbered limitation of the model that the refusal names
      throw err;
    }
    return { text, json() { return JSON.parse(text); } };
  }
  App.api = api;
  const getJSON = async (u) => (await api("GET", u)).json();
  const postJSON = async (u, b) => (await api("POST", u, b)).json();
  function status(t) { $("status-text").textContent = t; }
  App.status = status;
  function download(name, text, type) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: type || "text/plain" }));
    a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 3000);
  }
  App.download = download;
  // A case name is not a file name: ".txt" and ".json" are left off a name, and the files are named after the case.
  function stemName(s) { s = String(s || "").trim(); while (/\.(txt|json)$/i.test(s)) s = s.replace(/\.(txt|json)$/i, "").trim(); return s; }
  function safeName() { return (stemName(App.case.name).replace(/\.(txt|json)(?=\.|$)/gi, "").replace(/[\\\/:*?"<>|]+/g, "_").trim()) || "case"; }
  App.stemName = stemName;
  App.safeName = safeName;

  // ------------------------------------------------------------------ paths
  function getp(path) { return path.split(".").reduce((o, k) => (Array.isArray(o) ? o[+k] : o[k]), App.case); }
  function setp(path, v) {
    const parts = path.split("."); let o = App.case;
    for (let i = 0; i < parts.length - 1; i++) o = Array.isArray(o) ? o[+parts[i]] : o[parts[i]];
    const k = parts[parts.length - 1];
    if (Array.isArray(o)) o[+k] = v; else o[k] = v;
  }
  App.getp = getp;

  function changed() {
    App.stale = !!App.result;
    $("stale-badge").hidden = !App.stale;
    $("stale-note").hidden = !App.stale;
    try { localStorage.setItem("picaflor-ui-draft", JSON.stringify(App.case)); } catch (e) { /* storage may be unavailable */ }
    clearTimeout(App.previewTimer);
    App.previewTimer = setTimeout(refreshPreview, 250);
    drawCost();
    App.emit("changed");
  }
  App.changed = changed;


  // ------------------------------------------------------------------ hover help
  const HELP = {
    "device.width_mm": "Width of one period of the cell along x. The two edges are mirror planes.",
    "device.height_um": "Wafer thickness along z, from the front surface to the rear surface.",
    "device.temperature_c": "The temperature at which the inputs are given, and of the solve unless the Bulk tab sets another. It sets the thermal voltage kT/q.",
    "device.series_r": "External series resistance outside the simulated cell. The terminal voltage is V − J·Rs.",
    "device.type": "Doping type of the wafer: p-type (boron) or n-type (phosphorus).",
    "device.doping_abs": "Net doping density of the wafer (absolute value).",
    "device.si_diffusivities": "Take the diffusivities from the silicon mobility model at this doping, instead of the two values below.",
    "device.dn": "Electron diffusion coefficient, used when the silicon model is off.",
    "device.dp": "Hole diffusion coefficient, used when the silicon model is off.",
    "device.ni": "Intrinsic carrier density of silicon at the cell temperature.",
    "device.tau_n": "Shockley-Read-Hall lifetime of electrons in the bulk (mid-gap level).",
    "device.tau_n_units": "Unit of the electron lifetime.",
    "device.tau_p": "Shockley-Read-Hall lifetime of holes in the bulk (mid-gap level).",
    "device.tau_p_units": "Unit of the hole lifetime.",
    "device.ca": "Auger recombination coefficient, one value for both carriers.",
    "columns.width": "Width of this column along x.",
    "columns.unit": "% of the cell width, mm, or 'fit': the column shares the width left over.",
    "columns.fit": "Width of this column in mm after the fit columns share what is left.",
    "columns.contact": "Contact resistivity of the metal under this column. 0 means no metal here.",
    "columns.sheet_rho": "Sheet resistance of the doped surface layer. Positive: p-type layer. Negative: n-type layer. 0: none.",
    "columns.jo1": "Saturation current density of the ideality-1 recombination (surface layer and passivation).",
    "columns.jo2": "Saturation current density of the ideality-2 recombination (space-charge region).",
    "columns.gsh": "Shunt conductance through the surface layer.",
    "columns.trans": "Share of the light that enters the wafer through this column. The spectral table multiplies it.",
    "columns.haze": "Share of the entering light that is diffuse (Lambertian) rather than specular.",
    "columns.spec_ref": "Reflectance of this surface for specular light arriving from inside the wafer.",
    "columns.diff_ref": "Reflectance of this surface for diffuse light arriving from inside the wafer.",
    "rows.length": "Length of this row along y.",
    "rows.unit": "% of the cell length, mm, or 'fit': the row shares the length left over.",
    "dimension": "2D: the cell varies along x only (five columns). 3D: it varies along x and y (five columns by five rows).",
    "device.length_mm": "Length of the cell along y (one period between two mirror planes). Only used in 3D.",
    "illumination.spectrum_select": "Light source: the spectrum table of the base file, a single wavelength, both, or none.",
    "illumination.front_suns": "Front illumination, as a multiple of the spectrum table (1 = one sun).",
    "illumination.rear_suns": "Rear illumination, as a multiple of the spectrum table (bifacial operation).",
    "numerics.resolution": "Fourier harmonics per axis. Auto chooses from the geometry; more is slower and more exact.",
    "numerics.convergence": "The solver stops when the relative change falls below this value.",
    "numerics.workers": "Parallel processes, used by the accurate quantum-efficiency method.",
    "numerics.legacy": "Reproduces the original PC3D solver exactly. Off adds a Newton stage that solves the equations to a tighter residual.",
    "tasks.n": "Number of voltage steps (or illumination levels for Suns-Voc).",
    "tasks.dark_iv.vmax": "Highest contact voltage of the dark I–V.",
    "tasks.reverse.light": "On: the reverse branch under the illumination of the Optics tab. Off: in the dark.",
    "tasks.eqe.method": "Fast: one solve using reciprocity. Accurate: a small-signal solve at each wavelength.",
    "tasks.eqe.side": "Side of the cell that the probe light enters.",
    "tasks.eqe.bias": "Light bias during the accurate quantum-efficiency measurement, in suns.",
    "tasks.eqe.min": "First wavelength of the quantum efficiency.",
    "tasks.eqe.max": "Last wavelength of the quantum efficiency.",
    "tasks.eqe.steps": "Number of wavelength steps (one more point than steps).",
    "tasks.qss.gmin": "Lowest uniform generation of the lifetime measurement, in carriers per cm³ and second.",
    "tasks.qss.gmax": "Highest uniform generation. A generation at which the solver finds no steady state is left out, and the warning says which.",
    "tasks.qss.n": "Number of generations, evenly spaced in the logarithm between the lowest and the highest (3 to 20).",
    "tasks.tempco.delta": "The cell is solved at the temperature of the Bulk tab minus and plus this step; the coefficient is the difference over twice the step.",
  };
  function helpFor(path) {
    if (!path) return "";
    if (HELP[path]) return HELP[path];
    const m = /^(?:front|rear)\.columns\.\d\.(\w+)$/.exec(path);
    if (m) return HELP["columns." + m[1]] || "";
    const rw = /^(?:front|rear)\.rows\.\d\.(\w+)$/.exec(path);
    if (rw) return HELP["rows." + rw[1]] || "";
    const gr = /^(?:front|rear)\.grid\.(\w+)\.\d\.\d$/.exec(path);
    if (gr) return HELP["columns." + gr[1]] || "";
    const lp = /^layout\.params\.(\w+)$/.exec(path);
    if (lp && App.case && App.case.layout && App.case.layout.kind !== "free") { const f = ((App.info.layouts[App.case.layout.kind] || {}).fields || []).find(x => x.key === lp[1]); return f ? f.help : ""; }
    const t = /^tasks\.(\w+)\.(\w+)$/.exec(path);
    if (t) return HELP[path] || HELP["tasks." + t[2]] || "";
    return "";
  }
  App.helpFor = helpFor;
  document.addEventListener("mouseover", ev => {
    const e = ev.target.closest && ev.target.closest("[data-help]");
    const tip = $("tip");
    if (!e || !e.dataset.help) return;
    tip.textContent = e.dataset.help; tip.hidden = false;
    tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 320) + "px"; tip.style.top = ev.clientY + 16 + "px";
  });
  document.addEventListener("mousemove", ev => {
    const tip = $("tip");
    if (tip.hidden || !(ev.target.closest && ev.target.closest("[data-help]"))) return;
    tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 320) + "px"; tip.style.top = ev.clientY + 16 + "px";
  });
  document.addEventListener("mouseout", ev => {
    const e = ev.target.closest && ev.target.closest("[data-help]");
    if (e && !(ev.relatedTarget && e.contains(ev.relatedTarget))) $("tip").hidden = true;
  });

  // ------------------------------------------------------------------ form builders
  function parse(s) {
    const t = String(s).trim().replace(",", ".");
    if (t === "" || !/^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$/.test(t)) return NaN;
    return parseFloat(t);
  }
  function numInput(path, opts) {
    opts = opts || {};
    const inp = document.createElement("input");
    inp.type = "text"; inp.spellcheck = false; inp.dataset.path = path; inp.setAttribute("inputmode", "decimal");
    const v = getp(path);
    inp.value = typeof v === "number" ? Charts.fmt(v).replace(/[⁻⁰¹²³⁴⁵⁶⁷⁸⁹×]/g, c => c) : String(v);
    inp.value = typeof v === "number" ? plain(v) : String(v);
    inp.addEventListener("input", () => {
      const n = parse(inp.value);
      inp.classList.toggle("bad", isNaN(n));
      setp(path, isNaN(n) ? inp.value : (opts.integer ? Math.round(n) : n));
      changed();
    });
    return inp;
  }
  function plain(v) { return v === 0 ? "0" : (Math.abs(v) >= 1e6 || Math.abs(v) < 1e-3) ? v.toExponential(3).replace(/\.?0+e/, "e").replace("e+", "e") : String(parseFloat(v.toPrecision(7))); }
  function selectInput(path, options, labels) {
    const s = document.createElement("select"); s.dataset.path = path;
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = o; op.textContent = labels ? labels[i] : o; s.appendChild(op); });
    s.value = String(getp(path));
    s.addEventListener("change", () => {
      const raw = s.value; setp(path, typeof getp(path) === "number" && !isNaN(+raw) ? +raw : raw); changed(); App.emit("select", path);
    });
    return s;
  }
  function field(host, label, input, unit, title) {
    const w = document.createElement("label"); w.className = "field";
    const h = title || helpFor(input.dataset && input.dataset.path);
    if (h) w.dataset.help = h;
    const l = document.createElement("span"); l.className = "lab"; l.textContent = label; w.appendChild(l);
    const row = document.createElement("div"); row.className = "inp"; row.appendChild(input);
    if (unit) { const u = document.createElement("span"); u.className = "unit"; u.textContent = unit; row.appendChild(u); }
    w.appendChild(row); host.appendChild(w); return w;
  }
  // the options of the solver that follow from the choice above (read from the engine for this case; none is stored)
  const NUM_LINES = { table_reference: "A bulk lifetime table sets the reference diffusion length and the starting open-circuit voltage",
    table_resolution: "Auto resolution also takes the diffusion length of a bulk lifetime table",
    defect_unknowns: "The Newton stage solves the carrier density at bulk defects with the rest" };
  function numericsLines() {
    const host = $("numerics-options"); if (!host) return;
    const nm = (App.preview || {}).numerics; if (!nm) { host.textContent = ""; return; }
    host.innerHTML = "";
    Object.keys(NUM_LINES).forEach(k => {
      const d = document.createElement("div"); d.dataset.option = k;
      d.textContent = (nm[k] ? "On: " : "Off: ") + NUM_LINES[k] + ".";
      d.dataset.help = "Follows from the legacy choice and the options above: on with the newer numerics unless switched off there, off with PC3D's original solver.";
      host.appendChild(d);
    });
  }
  App.numericsLines = numericsLines;
  function checkbox(path, label) {
    const w = document.createElement("label"); w.className = "check";
    const c = document.createElement("input"); c.type = "checkbox"; c.dataset.path = path; c.checked = !!getp(path);
    c.addEventListener("change", () => { setp(path, c.checked); changed(); App.emit("select", path); });
    w.appendChild(c); w.appendChild(document.createTextNode(" " + label));
    const h = helpFor(path); if (h) w.dataset.help = h; return w;
  }

  const COLS = [
    ["contact", "Contact ρc", "mΩ·cm²"], ["sheet_rho", "Sheet ρ", "Ω/sq"], ["jo1", "J01", "fA/cm²"], ["jo2", "J02", "nA/cm²"], ["gsh", "Gsh", "mS/cm²"],
  ];
  const OPT_COLS = [["trans", "Transmission", "%"], ["haze", "Haze", "%"], ["spec_ref", "Internal specular refl.", "%"], ["diff_ref", "Internal diffuse refl.", "%"]];

  function columnTable(host, side, kind) {
    host.innerHTML = "";
    const t = document.createElement("table"); t.className = "grid";
    const hd = document.createElement("tr"); hd.appendChild(document.createElement("th"));
    for (let i = 0; i < 5; i++) { const th = document.createElement("th"); th.textContent = "Col " + (i + 1); th.dataset.help = "Strip " + (i + 1) + " along x. Columns are laid side by side from x = 0 to W."; hd.appendChild(th); }
    t.appendChild(hd);
    const rows = kind === "geom" ? [["width", "Width", ""], ["unit", "Unit", ""], ["fit", "Fitted width", "mm"]]
      : kind === "surf" ? COLS : OPT_COLS;
    rows.forEach(([key, label, unit]) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th"); th.className = "rowh"; th.textContent = label + (unit ? " (" + unit + ")" : ""); tr.appendChild(th);
      const hh = HELP["columns." + key]; if (hh) th.dataset.help = hh;
      for (let i = 0; i < 5; i++) {
        const td = document.createElement("td");
        const p = `${side}.columns.${i}.${key}`;
        if (key === "unit") td.appendChild(selectInput(p, ["%", "mm", "fit mm"], ["%", "mm", "fit (share the rest)"]));
        else if (key === "fit") { td.className = "n"; td.dataset.fit = side + i; td.textContent = "–"; }
        else {
          const ni = numInput(p); td.appendChild(ni);
          // a value typed in by hand no longer comes from the picaflor-s run that was noted for the column
          if (kind === "surf" && ["sheet_rho", "jo1", "jo2", "gsh"].includes(key)) {
            ni.addEventListener("input", () => { const cl = App.case[side].columns[i]; if (cl.picaflor_s_source) { delete cl.picaflor_s_source; sourceBadge(side, i); } });
          }
        }
        tr.appendChild(td);
      }
      t.appendChild(tr);
    });
    if (kind === "surf") {                                  // where J01, J02, Gsh and the sheet resistance of each column came from, when a picaflor-s run supplied them
      const tr = document.createElement("tr"); tr.className = "src-row";
      const th = document.createElement("th"); th.className = "rowh"; th.textContent = "Source"; th.dataset.help = "Set when the values of the column came from a picaflor-s run through 'Use in picaflor case': the physics options of that run and its J01. Editing J01, J02, Gsh or the sheet resistance of the column by hand clears it."; tr.appendChild(th);
      for (let i = 0; i < 5; i++) { const td = document.createElement("td"); const b = document.createElement("span"); b.className = "src-badge"; b.id = "src-" + side + "-" + i; td.appendChild(b); tr.appendChild(td); }
      t.appendChild(tr);
    }
    host.appendChild(t);
    if (kind === "surf") for (let i = 0; i < 5; i++) sourceBadge(side, i);
  }
  function sourceBadge(side, i) {
    const b = $("src-" + side + "-" + i); if (!b || !App.case || !App.case[side]) return;
    const s = (App.case[side].columns[i] || {}).picaflor_s_source || "";
    b.textContent = s; if (s) b.dataset.help = s; else delete b.dataset.help;
  }
  App.sourceBadge = sourceBadge;

  function buildForms() {
    const g = $("geom-fields"); g.innerHTML = "";
    field(g, "Cell width W", numInput("device.width_mm"), "mm", "Width of one period (x from 0 to W)");
    field(g, "Wafer thickness", numInput("device.height_um"), "µm");
    field(g, "Temperature", numInput("device.temperature_c"), "°C");
    field(g, "Series resistance", numInput("device.series_r"), "Ω·cm²", "Lumped resistance added outside the cell (busbars, interconnection)");
    columnTable($("front-columns"), "front", "geom"); columnTable($("rear-columns"), "rear", "geom");

    const b = $("bulk-fields"); b.innerHTML = "";
    field(b, "Wafer type", selectInput("device.type", ["p", "n"], ["p-type", "n-type"]));
    field(b, "Doping", numInput("device.doping_abs"), "cm⁻³", "Absolute value; the sign follows the wafer type");
    field(b, "Electron lifetime τn", numInput("device.tau_n"));
    field(b, "τn unit", selectInput("device.tau_n_units", ["µs", "ms"]));
    field(b, "Hole lifetime τp", numInput("device.tau_p"));
    field(b, "τp unit", selectInput("device.tau_p_units", ["µs", "ms"]));
    field(b, "Auger coefficient Ca", numInput("device.ca"), "cm⁶/s");
    field(b, "Intrinsic density ni", numInput("device.ni"), "cm⁻³");
    const cb = checkbox("device.si_diffusivities", "Use silicon diffusivities (from doping)"); b.appendChild(cb);
    const dn = field(b, "Electron diffusivity Dn", numInput("device.dn"), "cm²/s", "Used when the silicon model is off");
    const dp = field(b, "Hole diffusivity Dp", numInput("device.dp"), "cm²/s");
    const dis = () => { const off = !!App.case.device.si_diffusivities; [dn, dp].forEach(w => { w.style.opacity = off ? .45 : 1; w.querySelector("input").disabled = off; }); };
    dis(); App.on("select", p => { if (p === "device.si_diffusivities") dis(); });

    columnTable($("front-surf"), "front", "surf"); columnTable($("rear-surf"), "rear", "surf");

    const o = $("optics-fields"); o.innerHTML = "";
    field(o, "Light source", selectInput("illumination.spectrum_select", ["Spectrum", "Mono", "Both", "None"], ["Spectrum (from file)", "Monochromatic", "Both", "None (dark)"]));
    field(o, "Front illumination", numInput("illumination.front_suns"), "suns");
    field(o, "Rear illumination", numInput("illumination.rear_suns"), "suns");
    field(o, "Spectrum", selectInput("illumination.standard", ["table", "AM1.5G", "AM1.5D", "extraterrestrial", "own"], ["The table of the device file", "AM1.5G (ASTM G173, 1000 W/m²)", "AM1.5D (ASTM G173, 900 W/m²)", "AM0 (ASTM G173, extraterrestrial)", "A spectrum of one's own"]),
          "", "The light of the spectrum table: the device file's own, a spectrum of ASTM G173, or one of your own (its wavelengths and spectral irradiance, below). With a spectrum other than the file's the efficiency is referred to the whole power of that spectrum (1000 W/m² per sun for AM1.5G, 900 for AM1.5D, its integral for AM0 and for one's own), not to the sum of the table's rows.");
    const stw = field(o, "Bin width", numInput("illumination.step"), "nm", "0: the table keeps its wavelengths and absorption coefficients and each row takes the chosen spectrum's power in its bin. 1 to 100 nm: a new table of bins of that width from 300 to 1200 nm, with silicon's absorption.");
    const stShow = () => { stw.style.display = (App.case.illumination.standard || "table") === "table" ? "none" : ""; };
    stShow(); App.on("select", p => { if (p === "illumination.standard") stShow(); });
    columnTable($("front-optics"), "front", "opt"); columnTable($("rear-optics"), "rear", "opt");

    buildTasks(); buildNumerics(); buildLayout(); buildSpectralNote(); if (App.build3d) App.build3d();
    $("case-name").value = App.case.name || "";
  }

  // ------------------------------------------------------------------ a spectral transmission copied from the picaflor-s tab
  function buildSpectralNote() {
    const host = $("optics-spectral-note"); if (!host) return;
    host.innerHTML = "";
    const st = App.case.spectral_transmission || {};
    Object.keys(st).forEach(side => {
      const n = document.createElement("div"); n.className = "note info"; n.dataset.side = side;
      n.textContent = "The " + side + " column of the spectral transmission table comes from the picaflor-s tab (" + st[side].source + "). ";
      const b = document.createElement("button"); b.className = "btn"; b.textContent = "Use the device file's again";
      b.title = "Remove the copied transmission of this face";
      b.addEventListener("click", () => { delete App.case.spectral_transmission[side]; if (!Object.keys(App.case.spectral_transmission).length) delete App.case.spectral_transmission; buildSpectralNote(); changed(); });
      n.appendChild(b); host.appendChild(n);
    });
  }

  // ------------------------------------------------------------------ example layouts (IBC 2D and 3D)
  function syncWidth() {
    const L = App.case.layout, inp = document.querySelector("[data-path='device.width_mm']");
    if (!inp) return;
    inp.disabled = !!L;
    inp.parentNode.parentNode.style.opacity = L ? .55 : 1;
    if (L && L.kind === "free") {
      const w = +L.free.width_mm;
      if (isFinite(w) && w > 0) { App.case.device.width_mm = w; inp.value = plain(w); }
      inp.parentNode.parentNode.dataset.help = "In a layout case the cell width is set with the layout (Surfaces tab).";
    } else if (L) {
      const w = +L.params.pitch_mm / 2;
      if (isFinite(w) && w > 0) { App.case.device.width_mm = w; inp.value = plain(w); }
      inp.parentNode.parentNode.dataset.help = "In a layout case the cell width is half the pitch (set in the Surfaces tab).";
    }
  }
  function buildLayout() {
    const L = App.case.layout, host = $("layout-panel");
    host.hidden = !L; $("surf-tables").hidden = !!L; $("geom-columns").hidden = !!L;
    $("optics-columns").hidden = !!L; $("optics-layout-note").hidden = !L;
    host.innerHTML = "";
    if ($("free-layout-row")) $("free-layout-row").hidden = !!L && L.kind === "free";
    if (!L) { syncWidth(); return; }
    if (L.kind === "free") { if (window.LayoutEditor) LayoutEditor.build(host); syncWidth(); return; }
    const sp = App.info.layouts[L.kind];
    const h = document.createElement("h3"); h.textContent = sp.title; host.appendChild(h);
    const p = document.createElement("p"); p.className = "hint"; p.textContent = sp.text; host.appendChild(p);
    const grid = document.createElement("div"); grid.className = "fields"; host.appendChild(grid);
    sp.fields.forEach(f => field(grid, f.label, numInput("layout.params." + f.key), f.unit, f.help));
    grid.addEventListener("input", syncWidth);
    const n = document.createElement("p"); n.className = "hint";
    n.textContent = "The cell width in Geometry is half the pitch. The 5 × 5 surface tables of the base file are not used: the layout replaces them. Wafer, bulk and optical spectrum are set in the other tabs.";
    host.appendChild(n);
    syncWidth();
  }

  // ------------------------------------------------------------------ problem
  const TASKS = [
    ["light_iv", "Light I–V", "Terminal current against voltage under the set illumination. Gives Voc, Jsc, FF, efficiency and the loss analysis at the maximum power point.", 1.0],
    ["dark_iv", "Dark I–V", "Current against voltage with no light, up to the maximum voltage.", 0.8],
    ["pseudo_iv", "Pseudo I–V", "Light I–V with the series resistance removed (from Suns-Voc style open-circuit points).", 1.0],
    ["suns_voc", "Suns-Voc", "Open-circuit voltage at a range of illumination levels.", 1.0],
    ["eqe", "Quantum efficiency", "External and internal quantum efficiency against wavelength.", 0.5],
    ["qss", "Lifetime from steady-state illumination", "The effective lifetime a quasi-steady-state photoconductance measurement would give: the open-circuit cell under uniform generation, lifetime = average excess carrier density / generation, against excess carrier density.", 1.0],
    ["tempco", "Temperature coefficients", "How Voc, Jsc, fill factor and efficiency change with temperature, from the cell solved a little below and a little above its temperature.", 1.0],
    ["reverse", "Reverse bias", "Current against voltage below 0 V, from the lowest voltage up to 0 V, in the dark or under the set illumination: the reverse branch of the cell from its shunts and saturation currents.", 0.8],
    ["rs_mpp", "Series resistance at the maximum power point", "The voltage between the pseudo I–V and the light I–V at each current, divided by the current. Needs the Light I–V and the Pseudo I–V switched on.", 0.0],
    ["lambertian", "Lambertian light trapping", "The photogeneration of the cell against that of the same cell with ideal light trapping (Lambertian: both faces fully diffusing, the rear fully reflecting, the front reflecting back all light outside the escape cone); the difference is the loss that better light trapping could avoid.", 0.0],
  ];
  const EXTRA_DEFAULTS = { qss: { on: false, gmin: 1e16, gmax: 1e21, n: 8 }, tempco: { on: false, delta: 1.0 }, rs_mpp: { on: false }, reverse: { on: false, vmin: -1.0, n: 8, light: false }, lambertian: { on: false, n: "" } };
  function buildTasks() {
    const host = $("tasks"); host.innerHTML = "";
    TASKS.forEach(([k, name, desc]) => {
      const t = App.case.tasks[k];
      const d = document.createElement("div"); d.className = "task" + (t.on ? " on" : "");
      const h = document.createElement("header");
      h.appendChild(checkbox(`tasks.${k}.on`, name));
      const cost = document.createElement("span"); cost.className = "cost"; cost.id = "cost-" + k; h.appendChild(cost);
      d.appendChild(h);
      const p = document.createElement("div"); p.className = "desc"; p.textContent = desc; d.appendChild(p);
      h.dataset.help = desc;
      const f = document.createElement("div"); f.className = "fields";
      if (k === "eqe") {
        field(f, "Method", selectInput("tasks.eqe.method", ["Fast", "Accurate"], ["Fast (one solve at the bias point)", "Accurate (small-signal solve per wavelength)"]));
        field(f, "Illuminated side", selectInput("tasks.eqe.side", ["Front", "Rear"]));
        field(f, "Bias", numInput("tasks.eqe.bias"), "V");
        field(f, "Wavelength from", numInput("tasks.eqe.min"), "nm");
        field(f, "to", numInput("tasks.eqe.max"), "nm");
        field(f, "Steps", numInput("tasks.eqe.steps", { integer: true }));
      } else if (k === "qss") {
        field(f, "Lowest generation", numInput("tasks.qss.gmin"), "cm⁻³ s⁻¹");
        field(f, "Highest generation", numInput("tasks.qss.gmax"), "cm⁻³ s⁻¹");
        field(f, "Generations", numInput("tasks.qss.n", { integer: true }));
      } else if (k === "tempco") {
        field(f, "Temperature step", numInput("tasks.tempco.delta"), "K");
      } else if (k === "reverse") {
        field(f, "Lowest voltage", numInput("tasks.reverse.vmin"), "V", "Contact voltage of the first point, between −20 and −0.05 V; the points run evenly from it to 0 V");
        field(f, "Points", numInput("tasks.reverse.n", { integer: true }), "", "Number of voltages, 3 to 48");
        f.appendChild(checkbox("tasks.reverse.light", "Under the set illumination (off: in the dark)"));
      } else if (k === "lambertian") {                                    // Gate G55
        field(f, "Refractive index of silicon", numInput("tasks.lambertian.n"), "", "The index the ideal light trapping is computed with, 2 to 5 (one value for every wavelength); silicon's is about 3.5 near 1000 nm.");
      } else if (k === "rs_mpp") {
        const nt = document.createElement("div"); nt.className = "note info"; nt.id = "rs-note";
        nt.textContent = "Switch on the Light I–V and the Pseudo I–V as well; this card only reads their curves.";
        f.appendChild(nt);
        const upd = () => { nt.hidden = !!(App.case.tasks.light_iv.on && App.case.tasks.pseudo_iv.on); };
        App.on("select", p => { if (/^tasks\.(light_iv|pseudo_iv)\.on$/.test(p)) upd(); }); upd();
      } else {
        field(f, "Increments", numInput(`tasks.${k}.n`, { integer: true }), "", "Number of voltage (or intensity) steps");
        if (k === "dark_iv") field(f, "Maximum voltage", numInput("tasks.dark_iv.vmax"), "V");
      }
      d.appendChild(f); host.appendChild(d);
    });
    App.on("select", p => { const m = /^tasks\.(\w+)\.on$/.exec(p); if (m) { const c = $("tasks").children[TASKS.findIndex(t => t[0] === m[1])]; c.classList.toggle("on", App.case.tasks[m[1]].on); } });
  }
  function buildNumerics() {
    const n = $("numerics-fields"); n.innerHTML = "";
    const res = document.createElement("select"); res.id = "num-resolution"; res.dataset.help = "Number of Fourier harmonics per axis. Auto chooses from the geometry; more is slower and more exact.";
    const list = (App.info && App.info.resolutions) || ["Auto", 8, 10, 12, 16, 20, 24, 32, 40, 48, 64, 80];
    const cur = App.case.numerics.resolution;
    const opts = list.slice(); if (!opts.some(v => String(v) === String(cur))) opts.push(cur);
    opts.forEach(v => { const o = document.createElement("option"); o.value = String(v); o.textContent = v === "Auto" ? "Auto (chosen from the geometry)" : String(v) + " harmonics"; res.appendChild(o); });
    res.value = String(cur);
    res.addEventListener("change", () => { App.case.numerics.resolution = res.value === "Auto" ? "Auto" : +res.value; changed(); });
    const hint = document.createElement("span"); hint.id = "num-res-hint"; hint.className = "hint"; res.after && 0;
    const wrap = document.createElement("span"); wrap.appendChild(res); wrap.appendChild(hint);
    field(n, "Resolution", wrap, "", "Number of Fourier harmonics per axis. Auto lets picaflor choose from the geometry");
    field(n, "Convergence tolerance", numInput("numerics.convergence"));
    field(n, "Workers", numInput("numerics.workers", { integer: true }), "", "Parallel processes for the accurate quantum-efficiency method");
    n.appendChild(checkbox("numerics.legacy", "Legacy numerics (PC3D's original solver; reproduces the Excel program bit for bit)"));
    const nl = document.createElement("div"); nl.id = "numerics-options"; nl.className = "hint"; n.appendChild(nl);
    numericsLines();
  }


  // ------------------------------------------------------------------ physics options
  function listInput(path, f) {
    const inp = document.createElement("input"); inp.type = "text"; inp.dataset.path = path; inp.spellcheck = false;
    inp.placeholder = f.unit || ""; const v = getp(path);
    inp.value = Array.isArray(v) ? v.map(plain).join(", ") : String(v);
    inp.addEventListener("input", () => {
      const s = inp.value.trim();
      if (s === "") { inp.classList.remove("bad"); setp(path, []); changed(); return; }
      const nums = s.split(/[,;\s]+/).map(parse);
      const bad = nums.some(isNaN);
      inp.classList.toggle("bad", bad); setp(path, bad ? s : nums); changed();
    });
    return inp;
  }
  function rowsInput(path, f) {
    const ta = document.createElement("textarea"); ta.dataset.path = path; ta.spellcheck = false; ta.rows = 2; ta.placeholder = f.unit || "";
    const v = getp(path);
    ta.value = Array.isArray(v) ? v.map(r => r.map(plain).join(", ")).join("\n") : String(v);
    ta.addEventListener("input", () => {
      const lines = ta.value.split("\n").map(x => x.trim()).filter(Boolean);
      const rows = lines.map(l => l.split(/[,;\s]+/).map(parse));
      const bad = rows.some(r => r.some(isNaN));
      ta.classList.toggle("bad", bad); setp(path, bad ? ta.value : rows); changed();
    });
    return ta;
  }
  // ------------------------------------------------------------------ cost estimate (rough, from measured TOPCon 2D timings)
  function drawCost() {
    const c = App.case; if (!c) return;
    let total = 0;
    TASKS.slice(0, 5).forEach(([k, , , w]) => {
      const t = c.tasks[k]; const n = k === "eqe" ? (c.tasks.eqe.method === "Fast" ? 1 : c.tasks.eqe.steps) : t.n;
      const s = k === "eqe" ? (c.tasks.eqe.method === "Fast" ? 0.2 : 0.15 * n) : 0.12 * (+n || 8) * w + 0.2;
      const e = $("cost-" + k); if (e) e.textContent = t.on ? "≈ " + (s < 1 ? "<1 s" : Math.round(s) + " s") : "";
      if (t.on) total += s;
    });
    $("cost").textContent = total ? "Rough run time for the tasks switched on: " + (total < 1 ? "under a second" : "about " + Math.round(total) + " s") + " on a typical laptop (2D). Measured times appear after a run." : "No task is switched on.";
  }

  // ------------------------------------------------------------------ preview and device drawing
  async function refreshPreview() {
    const seq = ++App.previewSeq;
    try {
      const p = await postJSON("/api/preview", { case: App.case });
      if (seq !== App.previewSeq) return;
      App.preview = p; drawPreview(); status("Ready.");
    } catch (e) {
      if (seq !== App.previewSeq) return;
      App.preview = null; $("checks").innerHTML = "";
      const n = document.createElement("div"); n.className = "note err"; n.textContent = e.message; $("checks").appendChild(n);
      $("dim-badge").textContent = "–"; $("btn-run").disabled = $("btn-run2").disabled = true;
      return;
    }
    $("btn-run").disabled = $("btn-run2").disabled = !!App.job;
  }
  function row(dl, k, v) { const a = document.createElement("dt"), b = document.createElement("dd"); a.textContent = k; b.textContent = v; dl.appendChild(a); dl.appendChild(b); }
  function drawPreview() {
    const p = App.preview, c = App.case;
    $("dim-badge").textContent = p.dimension;
    const r = $("readouts"); r.innerHTML = "";
    row(r, "Dimension", p.dimension + " (harmonics " + p.harmonics.join(", ") + ")");
    const rh = $("num-res-hint"); if (rh) rh.textContent = App.case.numerics.resolution === "Auto" ? " Auto gives " + p.harmonics.join(", ") + " here" : "";
    numericsLines();
    row(r, "Resistivity", Charts.fmt(p.derived.resistivity_ohm_cm) + " Ω·cm");
    row(r, "Diffusion length", Charts.fmt(p.derived.lmin_um) + " µm");
    row(r, "Thermal voltage", (p.derived.vt * 1000).toFixed(3) + " mV");
    row(r, "n0, p0", Charts.fmt(p.derived.n0) + ", " + Charts.fmt(p.derived.p0) + " cm⁻³");
    row(r, "Diffusivities", "Dn " + p.derived.dn.toFixed(2) + ", Dp " + p.derived.dp.toFixed(2) + " cm²/s");
    row(r, "Diffusivity source", p.derived.diffusivity_text || "");
    const ck = $("checks"); ck.innerHTML = "";
    p.checks.forEach(x => { const n = document.createElement("div"); n.className = "note " + (x.level === "warning" ? "warn" : "info"); n.textContent = x.text; ck.appendChild(n); });
    ["front", "rear"].forEach(s => p.fitted[s].forEach((w, i) => { const td = document.querySelector(`[data-fit="${s}${i}"]`); if (td) td.textContent = Charts.fmt(w); }));
    ["front", "rear"].forEach(s => ((p.fitted_rows || {})[s] || []).forEach((w, i) => { const td = document.querySelector(`[data-fitrow="${s}${i}"]`); if (td) td.textContent = Charts.fmt(w); }));
    drawXsec(); drawIso(); drawSpectra();
    App.emit("preview");
  }

  // Isometric views of the cell from the front and from the rear (layers and metal not to scale)
  function drawIso() {
    const p = App.preview, c = App.case; if (!p || typeof Iso === "undefined") return;
    const f = $("iso-front"), r = $("iso-rear"); if (!f || !r) return;
    const grid3 = c.dimension === "3D" && !p.layout;      // the 25-region surfaces are drawn as plans in the device panel
    $("device-panel").classList.toggle("d3", grid3);
    if (grid3) { $("iso-title").hidden = f.hidden = r.hidden = false; $("iso-title").textContent = "Cell in three dimensions"; App.drawIso3d(f, r); return; }
    $("iso-title").hidden = f.hidden = r.hidden = false;
    const mk = (side, flip, title, host) => {
      if (p.layout) {
        const Ly = p.layout, is3 = p.dimension === "3D", L = is3 ? Ly.length_mm : Ly.width_mm * 0.4;
        const lay = { bg: Ly[side].background, features: Ly[side].features || [], width: Ly.width_mm, length: L };
        Iso.cell(host, { periods: $("tile").checked ? 4 : 2, width: Ly.width_mm, depth: Math.min(L, Ly.width_mm * 1.2), layout: lay, flip }, title);
        return;
      }
      const cols = c[side].columns.map((o, i) => ({ w: p.fitted[side][i], layer: +o.sheet_rho < 0 ? "n" : "p", metal: +o.contact > 0 }));
      const W = cols.reduce((a, b) => a + b.w, 0);
      Iso.cell(host, { periods: $("tile").checked ? 4 : 2, width: W, depth: W * 0.45, columns: cols, flip }, title);
    };
    mk("front", false, "Front (light side), seen from above", f);
    mk("rear", true, "Rear, seen from below", r);
  }

  const KCOL = { contact: "#7f7f7f", p: "#ff7f0e", n: "#1f77b4", none: "#e6e6e6" };
  function drawLayoutPlan() {
    const p = App.preview, host = $("xsec"); host.innerHTML = "";
    const Ly = p.layout, W = Ly.width_mm, is3 = p.dimension === "3D", Lm = is3 ? Ly.length_mm : 0;
    const tileOn = $("tile").checked, nx = tileOn ? 2 : 1, ny = is3 && tileOn ? 2 : 1;
    const width = 420, mx = 10, iw = width - 2 * mx, sx = iw / (W * nx);
    const ih = is3 ? Math.min(400, Lm * ny * sx) : 46, top = 24, H = top + ih + 40;
    const col = css("--chart-ink");
    const svg = E("svg", { viewBox: `0 0 ${width} ${H}`, "font-family": "Arial, sans-serif" });
    const cp = E("clipPath", { id: "lpclip" }); cp.appendChild(E("rect", { x: mx, y: top, width: iw, height: ih })); svg.appendChild(cp);
    svg.appendChild(E("text", { x: mx, y: 14, "font-size": 11, fill: col }, "Rear, seen from the rear" + (is3 ? " (plan view)" : "")));
    svg.appendChild(E("rect", { x: mx, y: top, width: iw, height: ih, fill: KCOL[Ly.rear.background], stroke: "none" }));
    const g = E("g", { "clip-path": "url(#lpclip)" });
    const mapx = (ix, x) => ix * W + (ix % 2 ? W - x : x), mapy = (iy, y) => iy * Lm + (iy % 2 ? Lm - y : y);
    for (let ix = 0; ix < nx; ix++) for (let iy = 0; iy < ny; iy++) Ly.rear.features.forEach(f => {
      if (f.shape === "circle") {
        g.appendChild(E("circle", { cx: mx + mapx(ix, f.cx) * sx, cy: top + ih - mapy(iy, f.cy) * sx, r: f.r * sx, fill: KCOL[f.kind], stroke: col, "stroke-width": 0.4 }));
      } else {
        const xa = mapx(ix, f.x0), xb = mapx(ix, f.x1);
        let y0 = 0, hh = ih;
        if (is3) { const ya = mapy(iy, Math.max(f.y0, 0)), yb = mapy(iy, f.y1); y0 = top + ih - Math.max(ya, yb) * sx; hh = Math.abs(ya - yb) * sx; } else { y0 = top; }
        g.appendChild(E("rect", { x: mx + Math.min(xa, xb) * sx, y: y0, width: Math.max(0.6, Math.abs(xb - xa) * sx), height: hh, fill: KCOL[f.kind], stroke: col, "stroke-width": 0.3 }));
      }
    });
    svg.appendChild(g);
    svg.appendChild(E("rect", { x: mx, y: top, width: iw, height: ih, fill: "none", stroke: col }));
    for (let i = 1; i < nx; i++) svg.appendChild(E("line", { x1: mx + i * W * sx, y1: top, x2: mx + i * W * sx, y2: top + ih, stroke: col, "stroke-dasharray": "3 3", "stroke-width": 0.6 }));
    for (let i = 1; i < ny; i++) svg.appendChild(E("line", { x1: mx, y1: top + i * Lm * sx, x2: mx + iw, y2: top + i * Lm * sx, stroke: col, "stroke-dasharray": "3 3", "stroke-width": 0.6 }));
    svg.appendChild(E("text", { x: mx + iw / 2, y: top + ih + 14, "text-anchor": "middle", "font-size": 11, fill: col }, "x: " + Charts.fmt(W * nx) + " mm" + (is3 ? ", y: " + Charts.fmt(Lm * ny) + " mm" : "")));
    svg.appendChild(E("text", { x: mx + iw / 2, y: top + ih + 28, "text-anchor": "middle", "font-size": 11, fill: col }, "Front: uniform " + (Ly.front.background === "none" ? "surface" : Ly.front.background + "-type layer") + "; wafer " + Charts.fmt(+App.case.device.height_um) + " µm thick"));
    host.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "hint"; lg.innerHTML = "<span style='color:#7f7f7f'>■</span> contact &nbsp;<span style='color:#ff7f0e'>■</span> p-type &nbsp;<span style='color:#1f77b4'>■</span> n-type &nbsp;<span style='color:#c8c8c8'>■</span> undiffused" + (tileOn ? "<br>dashed lines: mirror planes" : "");
    host.appendChild(lg);
  }

  function drawXsec() {
    const p = App.preview, c = App.case; if (!p) return;
    if (!$("tab-optics").classList.contains("active") || p.layout) $("optics-detail").innerHTML = "";
    if (p.layout) return drawLayoutPlan();
    if (c.dimension === "3D" && App.draw3d) return App.draw3d();
    const host = $("xsec"); host.innerHTML = "";
    const W = p.fitted.front.reduce((a, b) => a + b, 0) || c.device.width_mm, tile = $("tile").checked;
    const reps = tile ? 3 : 1, width = 420, mx = 10, iw = width - 2 * mx;
    const optOn = $("tab-optics").classList.contains("active");
    const th = 70, pad = 24, H = 2 * pad + th + 26;
    const svg = E("svg", { viewBox: `0 0 ${width} ${H}`, "font-family": "Arial, sans-serif" });
    const sx = iw / (W * reps);
    const col = css("--chart-ink");
    svg.appendChild(E("rect", { x: mx, y: pad, width: iw, height: th, fill: "#c9d3dc", stroke: col }));
    function strips(spec, side, y, up) {
      let x = 0;
      for (let rp = 0; rp < reps; rp++) {
        const mirror = tile && rp % 2 === 1;
        const widths = mirror ? p.fitted[side].slice().reverse() : p.fitted[side];
        const cols = mirror ? spec.columns.slice().reverse() : spec.columns;
        widths.forEach((w, i) => {
          const metal = +cols[i].contact > 0, ww = Math.max(0.8, w * sx);
          // the doped layer lies inside the wafer edge; the metal sits on top of that layer, outside the wafer
          svg.appendChild(E("rect", { x: mx + x * sx, y: up ? y : y - 7, width: ww, height: 7, fill: +cols[i].sheet_rho < 0 ? "#1f77b4" : "#ff7f0e", stroke: col, "stroke-width": 0.5, "data-kind": +cols[i].sheet_rho < 0 ? "n" : "p", class: "layer-strip" }));
          if (metal) svg.appendChild(E("rect", { x: mx + x * sx, y: up ? y - 6 : y, width: ww, height: 6, fill: "#7f7f7f", stroke: col, "stroke-width": 0.5, "data-kind": "contact", class: "metal-strip" }));
          const num = mirror ? widths.length - i : i + 1;
          svg.appendChild(E("text", { x: mx + (x + w / 2) * sx, y: up ? y + 17 : y - 10, "text-anchor": "middle", "font-size": 9, fill: col, class: "colnum", "data-side": side, "data-n": num }, String(num)));
          x += w;
        });
      }
    }
    strips(c.front, "front", pad, true); strips(c.rear, "rear", pad + th, false);
    if (optOn) opticsHighlight(svg, p, { mx, sx, pad, th });
    svg.appendChild(E("text", { x: mx, y: 12, "font-size": 11, fill: col }, "Front (light)"));
    svg.appendChild(E("text", { x: mx, y: H - 4, "font-size": 11, fill: col }, "Rear"));
    const dim = E("g"); const y = pad + th + 20;
    dim.appendChild(E("line", { x1: mx, y1: y, x2: mx + iw, y2: y, stroke: col })); dim.appendChild(E("line", { x1: mx, y1: y - 3, x2: mx, y2: y + 3, stroke: col })); dim.appendChild(E("line", { x1: mx + iw, y1: y - 3, x2: mx + iw, y2: y + 3, stroke: col }));
    dim.appendChild(E("text", { x: mx + iw / 2, y: y - 4, "text-anchor": "middle", "font-size": 11, fill: col }, (tile ? reps + " periods, " : "W = ") + Charts.fmt(W * reps) + " mm; thickness " + Charts.fmt(+c.device.height_um) + " µm (not to scale)"));
    svg.appendChild(dim);
    host.appendChild(svg);
    const lg = document.createElement("div"); lg.className = "hint"; lg.innerHTML = "<span style='color:#7f7f7f'>■</span> metal, on top of the layer &nbsp;<span style='color:#ff7f0e'>■</span> p-type layer &nbsp;<span style='color:#1f77b4'>■</span> n-type layer";
    host.appendChild(lg);
  }
  // Optics: the selected column is outlined on the 2D drawing and its four numbers are drawn as arrows in a detail below it.
  // Arrow thickness follows the share of the light.
  App.optCol = null; App.optColR = null;
  function opticsHighlight(svg, p, g) {
    const best = w => w.indexOf(Math.max(...w));
    if (App.optCol == null) { App.optCol = best(p.fitted.front); $("opt-col").value = String(App.optCol); }
    if (App.optColR == null) { App.optColR = best(p.fitted.rear); $("opt-col-rear").value = String(App.optColR); }
    const box = (widths, i, y, h) => {
      let x0 = 0; for (let k = 0; k < i; k++) x0 += widths[k];
      svg.appendChild(E("rect", { x: g.mx + x0 * g.sx - 1, y, width: Math.max(3, widths[i] * g.sx + 2), height: h, fill: "none", stroke: "#d62728", "stroke-width": 1.4, "stroke-dasharray": "4 2", class: "optcol" }));
    };
    box(p.fitted.front, Math.min(App.optCol, 4), g.pad - 9, g.th / 2 + 9);
    box(p.fitted.rear, Math.min(App.optColR, 4), g.pad + g.th / 2, g.th / 2 + 9);
    opticsDetail($("optics-detail"), App.case, Math.min(App.optCol, 4), Math.min(App.optColR, 4));
  }
  function opticsDetail(host, c, iF, iR, lab) {
    host.innerHTML = ""; if (!host || $("optics-key").hidden) return;
    const W = 420, GH = 215, H = 2 * GH + 14, ink = css("--chart-ink"), bg = css("--chart-bg") || "#fff";
    const svg = E("svg", { viewBox: `0 0 ${W} ${H}`, "font-family": "Arial, sans-serif", id: "optics-svg" });
    const defs = E("defs"); svg.appendChild(defs);
    const marks = {};
    const head = col => { if (!marks[col]) { const id = "ah" + col.slice(1); const m = E("marker", { id, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 9, markerHeight: 9, markerUnits: "userSpaceOnUse", orient: "auto" }); m.appendChild(E("path", { d: "M0,1 L9,5 L0,9 z", fill: col })); defs.appendChild(m); marks[col] = id; } return marks[col]; };
    const pct = v => (100 * v).toFixed(0) + "%";
    const side = (name, gy) => {
      const i = name === "front" ? iF : iR, o = c[name].columns[i], T = (+o.trans || 0) / 100, Hh = (+o.haze || 0) / 100, Rs = (+o.spec_ref || 0) / 100, Rd = (+o.diff_ref || 0) / 100;
      const suns = +c.illumination[name + "_suns"] || 0, dim = suns > 0 ? 1 : 0.3, up = name === "front";
      const s = up ? 1 : -1, y0 = gy + (up ? 100 : 116);          // y of the surface; the wafer lies on the side s
      const O = a => y0 - s * a, I = a => y0 + s * a;              // a: distance outside / inside the wafer
      const arrow = (kind, xa, ya, xb, yb, frac, col) => svg.appendChild(E("line", { x1: xa, y1: ya, x2: xb, y2: yb, stroke: col, "stroke-width": (1.4 + 5 * Math.max(0, Math.min(1, frac))).toFixed(2), "marker-end": `url(#${head(col)})`, class: "optarrow", "data-side": name, "data-kind": kind, "data-frac": frac.toFixed(4) }));
      const text = (x, y, t, anchor) => svg.appendChild(E("text", { x, y, "font-size": 11, fill: ink, stroke: bg, "stroke-width": 3, "paint-order": "stroke", "text-anchor": anchor || "middle" }, t));
      svg.appendChild(E("rect", { x: 20, y: up ? y0 : y0 - 92, width: W - 40, height: 92, fill: "#c9d3dc", stroke: ink }));
      text(W - 24, gy + (up ? 14 : 14), (up ? "Front surface" : "Rear surface") + ", " + (lab ? lab[name] : "column " + (i + 1)) + (suns > 0 ? ": " + Charts.fmt(suns) + (suns === 1 ? " sun" : " suns") : ": no light on this side"), "end");
      // light from outside, hitting the surface at x = 110
      const X = 110;
      arrow("incident", 40, O(86), X, O(4), dim, "#ff7f0e"); text(34, O(90) + (up ? 0 : 10), "light", "start");
      arrow("reflected", X, O(4), 180, O(86), (1 - T) * dim, "#7f7f7f"); text(186, O(70) + (up ? 0 : 6), "reflected " + pct(1 - T), "start");
      [-46, -23, 23, 46].forEach(dx => arrow("haze", X, I(3), X + dx, I(42), T * Hh * dim * 0.4, "#2ca02c"));
      arrow("direct", X, I(3), X, I(46), T * (1 - Hh) * dim, "#1f77b4");
      text(X - 8, I(70) + (up ? 0 : 0), "direct " + pct(T * (1 - Hh)), "end");
      text(X + 8, I(70), "haze " + pct(T * Hh), "start");
      svg.appendChild(E("text", { x: 26, y: I(87), "font-size": 11, "font-weight": "bold", fill: ink, stroke: bg, "stroke-width": 3, "paint-order": "stroke", "text-anchor": "start", class: "trans-label", "data-side": name },
        "Transmission T = direct + haze = " + pct(T * (1 - Hh)) + " + " + pct(T * Hh) + " = " + pct(T)));
      // light arriving from inside the wafer, hitting the surface at x = 300
      const Q = 300;
      arrow("inside", Q, I(78), Q, I(4), 0.3, "#9467bd");
      arrow("specular", Q, I(3), Q + 58, I(46), Rs, "#d62728");
      [-48, -26, -4].forEach(dx => arrow("diffuse", Q - 6, I(3), Q - 6 + dx, I(42), Rd * 0.4, "#8c564b"));
      text(Q + 50, I(64), "specular " + pct(Rs), "middle");
      text(Q - 32, I(64), "diffuse " + pct(Rd), "middle");
    };
    side("front", 0); side("rear", GH + 14);
    host.appendChild(svg);
  }
  function css(v) { return getComputedStyle(document.body).getPropertyValue(v).trim() || "#000"; }

  function drawSpectra() {
    const p = App.preview; if (!p || !$("tab-optics").classList.contains("active")) return;
    const sp = p.spectrum || [];
    $("optics-source").textContent = "The illumination spectrum and the spectral transmission table are read from the base file of this case: " + (App.case.base || "?") +
      ". The base file is the example or the uploaded file the case was started from (Start tab); the tables are not editable here. The transmission table is a multiplier (in %) of the column transmission above, per wavelength.";
    // Reference line: the supplied AM1.5G spectrum (W/m²/nm). Markers: the table used by the solver, power per bin divided by the bin width.
    const lam = sp.map(r => r[0]);
    const edges = lam.map((v, i) => { const lo = i ? (lam[i - 1] + v) / 2 : v - (lam[1] - v) / 2, hi = i < lam.length - 1 ? (v + lam[i + 1]) / 2 : v + (v - lam[i - 1]) / 2; return hi - lo; });
    const bins = { name: "Solver table (power per bin ÷ bin width)", x: lam, y: sp.map((r, i) => r[1] / edges[i]), markers: true, line: false };
    const draw = ref => {
      const series = ref ? [{ name: "AM1.5G reference", x: ref.lambda_nm, y: ref.irradiance_w_m2_nm }, bins] : [bins];
      Charts.line($("chart-spectrum"), { series, xlabel: "Wavelength (nm)", ylabel: "Spectral irradiance (W/m²/nm)", height: 220, xtight: true, title: "Illumination spectrum" });
      $("optics-ref").textContent = ref ? "Line: reference AM1.5G spectrum (" + ref.provenance.points + " points from " + ref.provenance.range_nm[0] + " to " + ref.provenance.range_nm[1] + " nm, photons per cm², s and nm; integral " + ref.provenance.integral_w_m2_trapezoid.toFixed(1) + " W/m²). Markers: the table of the base file as the solver uses it (sums to " + sp.reduce((a, r) => a + r[1], 0).toFixed(1) + " W/m²)." : "";
    };
    if (App.am15g) draw(App.am15g);
    else { draw(null); fetch("/data/am15g.json").then(r => r.ok ? r.json() : null).then(j => { if (j) { App.am15g = j; draw(j); } }).catch(() => {}); }
    const st = p.spectral || [];
    if (st.length && st[0].length > 1) {
      const names = ["Front spectral transmission", "Rear spectral transmission"];
      const series = [];
      for (let j = 1; j < st[0].length; j++) series.push({ name: names[j - 1] || "col " + j, x: st.map(r => r[0]), y: st.map(r => r[j]), markers: true });
      Charts.line($("chart-spectral"), { series, xlabel: "Wavelength (nm)", ylabel: "Spectral transmission (%)", height: 220, xtight: true, title: "Spectral transmission of the base file (%)" });
    }
  }

  // ------------------------------------------------------------------ tabs and cases
  const DEFINE = ["geometry", "bulk", "surfaces", "optics", "problem"];
  function showTab(name) {
    document.querySelectorAll("#tabs button").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
    const inDef = DEFINE.includes(name);
    $("define").hidden = !inDef;
    document.querySelectorAll("main > section.tab").forEach(s => s.classList.toggle("active", s.id === "tab-" + name));
    DEFINE.forEach(n => $("tab-" + n).classList.toggle("active", n === name));
    if (name === "optics") drawSpectra();
    $("opt-sel").hidden = $("optics-key").hidden = name !== "optics";
    if (App.preview) drawXsec();
    $("btn-save").title = name === "picaflor_s" ? "Save the picaflor case of the header as a file (.json); the picaflor-s case is saved with the button of this tab" : "Save the case as a file (.json)";
    App.emit("tab", name);
  }
  App.showTab = showTab;

  async function loadCase(c, tab) {
    if (!c.physics) {                       // a case saved before the Physics tab existed: take the base file's physics
      try { c.physics = (await getJSON("/api/basephysics/" + encodeURIComponent(c.base))).physics; } catch (e) { /* the preview reports a missing base */ }
    }
    if (!c.dimension) c.dimension = "2D";
    c.tasks = c.tasks || {};
    Object.keys(EXTRA_DEFAULTS).forEach(k => { c.tasks[k] = Object.assign({}, EXTRA_DEFAULTS[k], c.tasks[k] || {}); });
    if (c.illumination) c.illumination = Object.assign({ standard: "table", step: 0 }, c.illumination);   // Gate G49
    c.name = stemName(c.name || c.base);              // a case saved before 0.20 may carry the ".txt" of its device file
    if (App.fillDefaults) App.fillDefaults(c);      // the optical model, light shape, defects and lifetime table of a case saved before they existed
    App.case = c; App.preview = null; App.optCol = null; App.optColR = null;
    buildForms(); drawCost();
    App.emit("case");
    refreshPreview();
    $("stale-badge").hidden = true;
    if (tab) showTab(tab);
    changedNoStale();
  }
  function changedNoStale() { try { localStorage.setItem("picaflor-ui-draft", JSON.stringify(App.case)); } catch (e) { /* ignore */ } }
  App.loadCase = loadCase;

  async function startFromBase(name) {
    try { await loadCase(await getJSON("/api/case/" + encodeURIComponent(name)), "geometry"); App.result = null; App.emit("reset"); status("Loaded " + name); }
    catch (e) { status(e.message); alert(e.message); }
  }

  async function startFromExample(id) {
    try { await loadCase(await getJSON("/api/example/" + encodeURIComponent(id)), "geometry"); App.result = null; App.emit("reset"); status("Loaded the example " + id); }
    catch (e) { status(e.message); alert(e.message); }
  }
  function buildStart() {
    const host = $("preset-cards"); host.innerHTML = "";
    (App.info.examples || []).forEach(x => {
      const d = document.createElement("div"); d.className = "card"; d.dataset.example = x.id;
      d.innerHTML = "<h4></h4><p></p>"; d.querySelector("h4").textContent = x.name; d.querySelector("p").textContent = x.text;
      d.addEventListener("click", () => startFromExample(x.id)); host.appendChild(d);
    });
    const up = $("opened-cards"); up.innerHTML = "";
    App.info.bases.filter(b => b.kind === "upload").forEach(b => {
      const d = document.createElement("div"); d.className = "card"; d.dataset.base = b.name;
      d.innerHTML = "<h4></h4><p>From your own file</p>"; d.querySelector("h4").textContent = b.name.replace(/\.txt$/, "") + " (opened earlier)";
      d.addEventListener("click", () => startFromBase(b.name)); up.appendChild(d);
    });
  }
  async function loadHistory() {
    try {
      const h = (await getJSON("/api/runs")).runs.filter(r => r.kind === "run").slice(0, 6);
      const host = $("start-history"); host.innerHTML = "";
      if (!h.length) { host.textContent = "None yet."; return; }
      const t = document.createElement("table"); t.className = "grid";
      t.innerHTML = "<tr><th>When</th><th>Case</th><th>Voc (V)</th><th>Isc (A/cm²)</th><th>FF</th><th>Eff (%)</th></tr>";
      h.forEach(r => {
        const tr = document.createElement("tr"); tr.className = "runrow";
        [r.time, r.name, r.voc, r.isc, r.ff, r.efficiency].forEach((v, i) => { const td = document.createElement("td"); td.className = i > 1 ? "n" : ""; td.textContent = i > 1 ? (v == null ? "–" : Charts.fmt(v)) : v; tr.appendChild(td); });
        tr.addEventListener("click", () => App.openRun(r.key)); t.appendChild(tr);
      });
      host.appendChild(t);
    } catch (e) { /* history is optional */ }
  }
  App.loadHistory = loadHistory;

  App.openRun = async function (key) {
    try {
      const d = await getJSON("/api/runs/" + key);
      await loadCase(d.case); App.setResult(d.result, key, d.case, false); showTab("results"); status("Opened a stored run.");
    } catch (e) { alert(e.message); }
  };

  // ------------------------------------------------------------------ running
  function setBusy(b) {
    $("btn-run").hidden = $("btn-run2").hidden = b; $("btn-cancel").hidden = $("btn-cancel2").hidden = !b;
  }
  function renderSteps(job) {
    const ol = $("run-steps"); ol.innerHTML = "";
    job.steps.forEach(s => {
      const li = document.createElement("li"); li.className = s.state === "done" ? "done" : "run";
      li.textContent = (s.state === "done" ? "✓ " : "… ") + s.name + (s.seconds != null ? " (" + s.seconds.toFixed(2) + " s)" : "");
      ol.appendChild(li);
    });
  }
  App.pollJob = function (job, hooks) {
    return new Promise(resolve => {
      const tick = async () => {
        let s;
        try { s = await getJSON("/api/jobs/" + job.id); }
        catch (e) { hooks.error(e.message); return resolve(null); }
        hooks.progress(s);
        if (s.state === "running") return setTimeout(tick, 250);
        resolve(s);
      };
      tick();
    });
  };

  async function run() {
    if (App.job) return;
    $("run-error").innerHTML = ""; $("run-warnings").innerHTML = ""; $("run-steps").innerHTML = "";
    showTab("run");
    let job;
    try { job = await postJSON("/api/run", { case: App.case, force: $("force").checked }); }
    catch (e) { showError(e.message); return; }
    App.job = job; setBusy(true);
    $("run-status").textContent = "Running…"; status("Running…");
    const s = await App.pollJob(job, { progress: s => { renderSteps(s); $("run-status").textContent = (s.state === "running" ? "Running… " : "") + s.elapsed.toFixed(1) + " s"; }, error: showError });
    App.job = null; setBusy(false); $("btn-run").disabled = $("btn-run2").disabled = !App.preview;
    if (!s) return;
    if (s.state === "cancelled") { $("run-status").textContent = "Cancelled."; status("Cancelled."); return; }
    if (s.state === "error") { showError(s.error); return; }
    $("run-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    const w = s.result.warnings || [];
    if (w.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings from the solver</b><br>" + w.map(x => withLimit(x, (s.result.warning_limits || {})[x])).join("<br>"); $("run-warnings").appendChild(n); }
    App.setResult(s.result, s.key, JSON.parse(JSON.stringify(App.case)), true);
    status("Done."); loadHistory();
    if (!w.length) showTab("results");
  }
  // a sentence of the solver with the link to its numbered limitation in the manual, when the solver names one
  function limitLink(lim) {
    if (!lim) return "";
    const id = typeof lim === "string" ? lim : lim.id;
    if (!/^LS?[1-9][0-9]*$/.test(id || "")) return "";
    const url = typeof lim === "object" && lim.url ? lim.url : "/manual/engine/" + (id.startsWith("LS") ? "picaflor_s/" : "") + "limits.html#limit-" + id.toLowerCase();
    const title = typeof lim === "object" && lim.title ? ": " + lim.title : "";
    return " <a class='limit-link' target='_blank' rel='noopener' href='" + url + "' data-help='This case meets a limitation of the model; the manual describes it, says why it happens and what to do.'>Limitation " + id + title.replace(/</g, "&lt;") + "</a>";
  }
  function withLimit(text, lim) { return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;") + limitLink(lim); }
  App.withLimit = withLimit; App.limitLink = limitLink;
  function showError(msg) {
    const n = document.createElement("div"); n.className = "note err"; n.textContent = typeof msg === "object" && msg ? (msg.message || JSON.stringify(msg)) : msg;
    if (msg && typeof msg === "object" && msg.limit) n.insertAdjacentHTML("beforeend", limitLink(msg.limit));
    $("run-error").innerHTML = ""; $("run-error").appendChild(n); $("run-status").textContent = "Stopped."; status("Stopped.");
  }
  App.showError = showError;
  async function cancel() { if (App.job) { try { await postJSON(`/api/jobs/${App.job.id}/cancel`, {}); } catch (e) { /* already finished */ } } }

  App.setResult = function (res, key, caseUsed, fresh) {
    App.result = res; App.resultKey = key; App.resultCase = caseUsed;
    App.stale = !fresh && JSON.stringify(caseUsed) !== JSON.stringify(App.case);
    $("stale-badge").hidden = !App.stale; $("stale-note").hidden = !App.stale;
    App.emit("result", res);
  };

  // ------------------------------------------------------------------ files
  function readFile(f) { return new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(new Error("The file could not be read.")); r.readAsArrayBuffer(f); }); }
  async function openDevice(ev) {
    const f = ev.target.files[0]; ev.target.value = ""; if (!f) return;
    try {
      const buf = await readFile(f);
      const d = await api("POST", "/api/import", buf, f.name);
      const j = d.json(); await loadCase(j.case, "geometry"); App.result = null; App.emit("reset");
      status("Opened " + f.name); const info = await getJSON("/api/info"); App.info = info; buildStart();
    } catch (e) { alert(e.message); }
  }
  async function openCase(ev) {
    const f = ev.target.files[0]; ev.target.value = ""; if (!f) return;
    try {
      const c = JSON.parse(new TextDecoder().decode(await readFile(f)));
      if (c && c.device && c.coating && !c.front && !c.tasks) throw new Error("This is a picaflor-s case. Open it in the picaflor-s tab with its own Open case button.");
      if (!c || !c.device || !c.front || !c.tasks) throw new Error("This file is not a case saved by this program.");
      c.name = stemName(f.name) || c.name;            // a case opened from a file is named after the file
      await loadCase(c, "geometry"); App.result = null; App.emit("reset"); status("Opened case " + f.name);
    } catch (e) { alert(e.message); }
  }

  // ------------------------------------------------------------------ start-up
  function theme(dark) {
    document.body.classList.toggle("dark", dark); $("btn-theme").textContent = dark ? "Light" : "Dark"; $("btn-theme").setAttribute("aria-pressed", String(dark));
    try { localStorage.setItem("picaflor-ui-theme", dark ? "dark" : "light"); } catch (e) { /* ignore */ }
    App.emit("theme"); drawXsec(); drawSpectra();
  }

  async function init() {
    document.querySelectorAll("#tabs button").forEach(b => b.addEventListener("click", () => showTab(b.dataset.tab)));
    $("btn-run").addEventListener("click", run); $("btn-run2").addEventListener("click", run);
    $("btn-cancel").addEventListener("click", cancel); $("btn-cancel2").addEventListener("click", cancel);
    $("btn-theme").addEventListener("click", () => theme(!document.body.classList.contains("dark")));
    $("tile").addEventListener("change", () => { drawXsec(); drawIso(); });
    $("opt-col").addEventListener("change", () => { App.optCol = +$("opt-col").value; drawXsec(); });
    $("opt-col-rear").addEventListener("change", () => { App.optColR = +$("opt-col-rear").value; drawXsec(); });
    $("file-pc3d").addEventListener("change", openDevice); $("file-case").addEventListener("change", openCase);
    $("case-name").addEventListener("input", () => { if (App.case) { App.case.name = $("case-name").value; changedNoStale(); } });
    window.addEventListener("resize", () => { drawXsec(); drawSpectra(); App.emit("resize"); });
    try { if (localStorage.getItem("picaflor-ui-theme") === "dark") theme(true); } catch (e) { /* ignore */ }
    try {
      App.info = await getJSON("/api/info");
      $("status-text").textContent = "picaflor " + App.info.picaflor_version + ", Python " + App.info.python + ".";
    } catch (e) { $("status-text").textContent = e.message; return; }
    let draft = null;
    try { draft = JSON.parse(localStorage.getItem("picaflor-ui-draft") || "null"); } catch (e) { draft = null; }
    const first = App.info.bases.find(b => b.name === "TOPCon 2D.txt") || App.info.bases[0];
    if (draft && draft.device && draft.tasks && App.info.bases.some(b => b.name === draft.base)) await loadCase(draft);
    else await loadCase(await getJSON("/api/case/" + encodeURIComponent(first.name)));
    showTab("start");
    buildStart(); loadHistory();      // the cards appear when the default case is loaded, so a click cannot be overwritten
    App.ready = true;
  }
  App.opticsDetail = opticsDetail; App.setp = setp; App.status = status; App.css = css; App.changed = changed; App.listInput = listInput; App.rowsInput = rowsInput;
  App.columnTable = columnTable; App.drawXsec = drawXsec; App.drawIso = drawIso; App.postJSON = postJSON; App.getJSON = getJSON; App.checkbox = checkbox;
  App.saveDraft = changedNoStale;
  App.run = run; App.parse = parse; App.plain = plain; App.numInput = numInput; App.field = field; App.selectInput = selectInput;
  window.addEventListener("DOMContentLoaded", () => init().then(() => App.emit("ready")));
})();

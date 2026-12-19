/* picaflor interface: the temperature of the solve, the temperature-dependent models, the further silicon models with the
   library of metal impurities, and free-carrier absorption (Bulk, Surfaces, Optics, Edge and Full cell tabs).
   The lists and the help texts come from the server's description of the fields. */
(function () {
  "use strict";
  const A = window.App, $ = id => document.getElementById(id);
  const clone = o => JSON.parse(JSON.stringify(o));
  function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  const spec = () => A.info.physics;
  const group = id => spec().groups.find(g => g.id === id);

  // ------------------------------------------------------------------ a case from before these settings existed
  const earlier = A.fillDefaults;
  A.fillDefaults = function (c) {
    c = earlier ? earlier(c) : c;
    const P = spec();
    c.physics = c.physics || {};
    P.groups.forEach(g => g.fields.forEach(f => { if (f.default !== undefined && c.physics[f.key] === undefined) c.physics[f.key] = clone(f.default); }));
    c.temperature = Object.assign({}, P.temperature_default, c.temperature || {});
    const d = clone(P.fca_default), f = c.fca || {};
    const front = Object.assign({}, d.front, f.front || {}), rear = Object.assign({}, d.rear, f.rear || {});
    c.fca = Object.assign(d, f, { front, rear });
    return c;
  };

  function check(path, label, help) {
    const w = A.checkbox(path, label); if (help) w.dataset.help = help; return w;
  }
  function physField(host, f) {
    const path = "physics." + f.key;
    const inp = f.kind === "select" ? A.selectInput(path, f.options, f.names) : A.numInput(path);
    return A.field(host, f.label, inp, f.kind === "float" ? f.unit : "", f.help);
  }

  // ------------------------------------------------------------------ Bulk tab: the temperature of the solve
  const HELP_ON = "Off: the cell is solved at the temperature of the Geometry tab, with every input as typed. On: the inputs are those at the temperature of the Geometry tab, and every task of the page solves the cell at the temperature given here. The intrinsic density follows its model, the surface saturation currents follow it too, and the absorption follows the law chosen in the Optics tab.";
  const HELP_T = "The temperature at which the cell is solved, reached from the inputs as typed (never from an earlier result).";
  const HELP_MODELS = "Sets a consistent group of silicon models that follow the temperature: the intrinsic density of Couderc 2014 fixed to 9.65e9 cm⁻³ at 300 K, Schenk narrowing, Klaassen mobility, radiative recombination with the coefficient of Nguyen 2014, Auger recombination of Black 2026, the surface saturation currents following ni,eff, the absorption of Green 2022 and, with a dopant, the incomplete ionisation of Altermatt 2006. While it is on, these choices replace the ones made below; the others stay.";
  const HELP_DOPANT = "The element that dopes the wafer, for the incomplete ionisation of the dopant. Automatic takes boron for p-type and phosphorus for n-type; None keeps every dopant atom ionised.";
  function buildTemperature() {
    const host = $("bulk-temperature"); if (!host || !A.case) return;
    const c = A.case, P = spec();
    host.innerHTML = "";
    host.appendChild(el("h3", "", "Temperature"));
    host.appendChild(el("p", "hint", "The temperature of the Geometry tab is the one at which the inputs are given. Here the cell can be solved at another temperature, and the silicon models can be made to follow the temperature."));
    const g = el("div", "fields"); host.appendChild(g);
    g.appendChild(check("temperature.on", "Solve at another temperature", HELP_ON));
    const t = A.numInput("temperature.t_c"); t.disabled = !c.temperature.on;
    A.field(g, "Temperature of the solve", t, "°C", HELP_T);
    g.appendChild(check("temperature.models", "Temperature-dependent models", HELP_MODELS));
    const own = P.dopants[c.device.type] || [];
    if (!["auto", "none"].concat(own).includes(c.temperature.dopant)) c.temperature.dopant = "auto";
    const opts = ["auto"].concat(own, ["none"]);
    const sel = A.selectInput("temperature.dopant", opts, opts.map(o => P.dopant_names[o])); sel.disabled = !c.temperature.models;
    A.field(g, "Dopant of the wafer", sel, "", HELP_DOPANT);
    const n = el("div"); n.id = "temperature-note"; host.appendChild(n);
    temperatureNote();
  }
  function note(host, cls, text) { const d = el("div", "note " + cls, text); host.appendChild(d); return d; }
  function temperatureNote() {
    const host = $("temperature-note"); if (!host) return;
    host.innerHTML = "";
    const p = (A.preview || {}).temperature, c = A.case;
    document.querySelectorAll("[data-overridden]").forEach(e => { delete e.dataset.overridden; e.disabled = false; const w = e.closest(".field"); if (w) w.style.opacity = 1; });
    if (!p || !c) return;
    if (c.temperature.on) note(host, "info", "Every task solves the cell at " + p.solve_c + " °C; the inputs are those at " + p.inputs_c + " °C.");
    if (c.temperature.on && p.note) note(host, "info", p.note);
    if (!c.temperature.on && p.unavailable) note(host, "info", "Temperature coefficients and the temperature sweep are not available for this case. " + p.unavailable);
    if (p.overrides && p.overrides.length) {
      note(host, "info", "The temperature-dependent models set: " + p.overrides.map(o => o.label + ": " + o.name).join("; ") + ". Dopant: " + p.dopant + ". The same choices below are not used while the switch is on.");
      p.overrides.forEach(o => {
        const e = document.querySelector("[data-path='physics." + o.key + "']"); if (!e) return;
        e.dataset.overridden = "1"; e.disabled = true; const w = e.closest(".field"); if (w) w.style.opacity = .45;
      });
    }
  }

  // ------------------------------------------------------------------ Bulk tab: further silicon models and the impurities
  function defectsTable(host, f) {
    const lib = spec().defect_library, c = A.case;
    const wrap = el("div", "tablewrap"); wrap.id = "defect-library"; host.appendChild(wrap);
    const tb = el("table", "grid"); wrap.appendChild(tb);
    const hr = el("tr"); tb.appendChild(hr);
    [["Impurity", "The metal impurity. Ni has two levels, each on its own line."], ["Level", "The band edge the level is measured from and its distance in eV."],
     ["σn (cm²)", "Capture cross-section of electrons at 300 K."], ["σp (cm²)", "Capture cross-section of holes at 300 K."],
     ["Change with temperature", "How both cross-sections change with temperature."],
     ["Thermal velocity (cm/s)", "The thermal velocity at 300 K that the lifetimes of this level are computed with: the value its source used with these cross-sections."],
     ["Density (cm⁻³)", f.help]].forEach(([t, h]) => { const th = el("th", "", t); th.dataset.help = h; hr.appendChild(th); });
    const cur = {}; (Array.isArray(c.physics.srh_defects) ? c.physics.srh_defects : []).forEach(r => { cur[r[0]] = r[1]; });
    const inputs = {};
    const store = () => {
      const rows = [];
      lib.forEach(d => {
        const s = inputs[d.name].value.trim(); if (s === "") { inputs[d.name].classList.remove("bad"); return; }
        const v = A.parse(s); inputs[d.name].classList.toggle("bad", isNaN(v) || v < 0);
        if (isNaN(v)) rows.push([d.name, s]); else if (v !== 0) rows.push([d.name, v]);
      });
      c.physics.srh_defects = rows; A.changed();
    };
    lib.forEach(d => {
      const tr = el("tr"); tb.appendChild(tr);
      tr.appendChild(el("td", "rowh", d.name.replace("_", " ")));
      tr.appendChild(el("td", "", (d.edge === "Ec" ? "Ec − " : "Ev + ") + d.depth_ev + " eV"));
      tr.appendChild(el("td", "", A.plain(d.sigma_n))); tr.appendChild(el("td", "", A.plain(d.sigma_p)));
      tr.appendChild(el("td", "", d.law));
      const tv = el("td", "", A.plain(d.vth)); tv.dataset.vth = d.name; tr.appendChild(tv);
      const td = el("td"), inp = el("input"); inp.type = "text"; inp.spellcheck = false; inp.dataset.defect = d.name;
      inp.value = cur[d.name] == null ? "" : (typeof cur[d.name] === "number" ? A.plain(cur[d.name]) : String(cur[d.name]));
      inp.addEventListener("input", store); inputs[d.name] = inp; td.appendChild(inp); tr.appendChild(td);
    });
  }
  function buildModels() {
    const host = $("bulk-thermal"); if (!host || !A.case) return;
    host.innerHTML = "";
    const th = group("thermal");
    host.appendChild(el("h3", "", th.title));
    host.appendChild(el("p", "hint", "Further models of the wafer, all off at first: the band gap and the densities of states, incomplete ionisation of the dopant, Fermi–Dirac statistics, photon recycling, and the change of the lifetimes with temperature."));
    const g = el("div", "fields"); host.appendChild(g);
    th.fields.filter(f => f.kind !== "defects").forEach(f => physField(g, f));
    const df = th.fields.find(f => f.kind === "defects");
    host.appendChild(el("h4", "", df.label));
    host.appendChild(el("p", "hint", df.help));
    defectsTable(host, df);
    const sh = $("surf-tlaw");
    if (sh) {
      sh.innerHTML = ""; const st = group("surface_temperature");
      sh.appendChild(el("h3", "", st.title));
      const g2 = el("div", "fields"); sh.appendChild(g2); st.fields.forEach(f => physField(g2, f));
    }
    const oh = $("optics-tlaw");
    if (oh) {
      oh.innerHTML = ""; const ot = group("optics_temperature");
      oh.appendChild(el("h3", "", ot.title));
      const g3 = el("div", "fields"); oh.appendChild(g3); ot.fields.forEach(f => physField(g3, f));
    }
  }

  // ------------------------------------------------------------------ Optics tab: free-carrier absorption
  const REGION_MODES = ["none", "sheet", "profile"], REGION_NAMES = ["No region", "Sheet densities", "Depth profile"];
  function buildFca() {
    const host = $("optics-fca"); if (!host || !A.case) return;
    const c = A.case, P = spec(), f = c.fca;
    host.innerHTML = "";
    host.appendChild(el("h3", "", "Free-carrier absorption"));
    host.appendChild(el("p", "hint", "Light absorbed by free carriers generates nothing; it matters at long wavelengths and in heavily doped surface regions. It acts in PC3D's optics and in Text-Z optics; a generation profile that is given is not changed by it."));
    const g = el("div", "fields"); host.appendChild(g);
    const fm = P.fca.find(x => x.key === "fca_model"), ft = P.fca.find(x => x.key === "fca_t_law");
    A.field(g, fm.label, A.selectInput("fca.model", fm.options, fm.names), "", fm.help);
    const on = f.model !== "none";
    if (!on) return;
    const tl = A.selectInput("fca.t_law", ft.options, ft.names); tl.disabled = f.model !== "baker_finch2014";
    A.field(g, ft.label, tl, "", ft.help);
    g.appendChild(check("fca.bulk", "The wafer's own carriers absorb too", "On: the carriers of the wafer at equilibrium absorb as well as the surface regions. Off: only the regions below."));
    const fo = check("fca.follow", "Follow the solved carrier densities (light I–V)", "On: every point of the light I–V is solved again with the absorption of the carriers that the solve itself found in the wafer, until the current no longer changes. Needs the wafer's own carriers switched on. The other tasks use the carriers at equilibrium.");
    fo.querySelector("input").disabled = !f.bulk; g.appendChild(fo);
    ["front", "rear"].forEach(side => {
      const r = f[side], S = side === "front" ? "Front" : "Rear";
      host.appendChild(el("h4", "", S + " surface region"));
      const gs = el("div", "fields"); host.appendChild(gs);
      A.field(gs, "Heavily doped region", A.selectInput("fca." + side + ".mode", REGION_MODES, REGION_NAMES), "", "The heavily doped layer at the " + side + " surface. Sheet densities: the electrons and holes of the layer per area. Depth profile: their densities against depth, which also counts the light absorbed between the carriers.");
      if (r.mode === "sheet") {
        A.field(gs, "Electrons", A.numInput("fca." + side + ".ne"), "cm⁻²", "Electrons of the region per area of the surface.");
        A.field(gs, "Holes", A.numInput("fca." + side + ".nh"), "cm⁻²", "Holes of the region per area of the surface.");
      } else if (r.mode === "profile") {
        const ta = A.rowsInput("fca." + side + ".profile", { unit: "depth µm, electrons cm⁻³, holes cm⁻³" }); ta.rows = 4;
        A.field(gs, "Depth profile", ta, "", "One line per depth: the depth from the " + side + " surface in µm, then the electron and the hole density in cm⁻³. The first depth is 0 and the depths increase.");
      }
      if (r.source && r.mode !== "none") { const s = el("p", "hint", "Taken from a " + r.source); s.dataset.fcaSource = side; host.appendChild(s); }
      const by = el("div"); by.id = "fca-by-" + side; by.dataset.sheets = "?"; host.appendChild(by);
    });
    const n = el("div"); n.id = "fca-note"; host.appendChild(n);
    fcaNote();
  }
  // The regions of a face with their own densities (Physics.fca_<side>_by_sheet): one line per sheet resistance the face
  // has (from the preview); an empty line leaves that region with the densities typed above.
  function bySheetTable(side) {
    const host = $("fca-by-" + side); if (!host || !A.case) return;
    const p = (A.preview || {}).fca, f = A.case.fca, key = side + "_by_sheet";
    const have = p && p.on && p.sheets ? p.sheets[side] : null;
    const rows = Array.isArray(f[key]) ? f[key] : [];
    const sig = JSON.stringify(have);
    if (host.dataset.sheets === sig) return;                  // unchanged: keep the inputs (and the cursor) as they are
    host.dataset.sheets = sig; host.innerHTML = "";
    if (have === null) return;
    const all = have.slice(); rows.forEach(r => { if (!all.includes(r[0])) all.push(r[0]); });
    if (all.length < 2 && rows.length === 0) return;          // one kind of region: the densities above are all there is
    const S = side === "front" ? "front" : "rear";
    host.appendChild(el("p", "hint", "Regions of the " + S + " surface with their own densities, named by their sheet resistance (as in the Surfaces tab). An empty line leaves the region with the densities above."));
    const wrap = el("div", "tablewrap"); host.appendChild(wrap);
    const tb = el("table", "grid"); wrap.appendChild(tb);
    const hr = el("tr"); tb.appendChild(hr);
    [["Sheet resistance of the region (Ω/sq)", "The sheet resistance that names the region, with its sign, as typed in the Surfaces tab or in the layout."],
     ["Electrons (cm⁻²)", "Electrons of this region per area of the surface."], ["Holes (cm⁻²)", "Holes of this region per area of the surface."]]
      .forEach(([t, h]) => { const th = el("th", "", t); th.dataset.help = h; hr.appendChild(th); });
    const inputs = [];
    const store = () => {
      const out = [];
      inputs.forEach(([rho, a, b]) => {
        const sa = a.value.trim(), sb = b.value.trim();
        if (sa === "" && sb === "") { a.classList.remove("bad"); b.classList.remove("bad"); return; }
        const va = sa === "" ? 0 : A.parse(sa), vb = sb === "" ? 0 : A.parse(sb);
        a.classList.toggle("bad", isNaN(va) || va < 0); b.classList.toggle("bad", isNaN(vb) || vb < 0);
        out.push([rho, isNaN(va) ? sa : va, isNaN(vb) ? sb : vb]);
      });
      const F = A.case.fca;                                    // the case's own object now (it is replaced when a case is filled in)
      if (out.length) F[key] = out; else delete F[key];
      A.changed();
    };
    all.forEach(rho => {
      const cur = rows.find(r => r[0] === rho), tr = el("tr"); tb.appendChild(tr);
      const known = have.includes(rho);
      const th = el("td", "rowh", A.plain(rho) + (known ? "" : " (no region of this surface has it)")); if (!known) th.classList.add("bad");
      tr.appendChild(th);
      const mk = (i, name) => { const td = el("td"), inp = el("input"); inp.type = "text"; inp.spellcheck = false; inp.dataset.fcaSheet = side + ":" + rho + ":" + name;
        inp.value = cur ? (typeof cur[i] === "number" ? A.plain(cur[i]) : String(cur[i])) : ""; inp.addEventListener("input", store); td.appendChild(inp); tr.appendChild(td); return inp; };
      inputs.push([rho, mk(1, "ne"), mk(2, "nh")]);
    });
  }
  function fcaNote() {
    bySheetTable("front"); bySheetTable("rear");
    const host = $("fca-note"); if (!host) return;
    host.innerHTML = "";
    const p = (A.preview || {}).fca; if (!p || !p.on) return;
    const sh = (s, v) => s + " region: " + A.plain(v[0]) + " electrons and " + A.plain(v[1]) + " holes per cm²";
    if (p.front_sheet && p.rear_sheet) note(host, "info", sh("Front", p.front_sheet) + "; " + sh("rear", p.rear_sheet).replace("rear", "rear") + ".");
    if (p.textz_ma != null) { const n = note(host, "info", "With Text-Z optics the free carriers take " + A.plain(parseFloat(p.textz_ma.toPrecision(4))) + " mA/cm² of the light absorbed in the wafer."); if (n) n.dataset.fcaTextz = "1"; }
    if (p.warning) { const n = note(host, "warn", p.warning); if (p.warning_limit) n.insertAdjacentHTML("beforeend", A.limitLink(p.warning_limit)); }
    if (p.follow) note(host, "info", "Following the solved densities takes about " + p.follow_factor + " times as long for the light I–V (each point is solved three or four times), and the current loss analysis is not made.");
  }

  // ------------------------------------------------------------------ Edge and Full cell tabs
  function buildCellThermal() {
    const host = $("f-thermal"); if (!host || !A.case || !A.case.full_cell) return;
    host.innerHTML = "";
    if (!A.case.temperature || !A.case.temperature.on) return;
    const fc = A.case.full_cell, m = A.info.wholecell.metal_tcr;
    if (fc.metal_tcr === undefined) fc.metal_tcr = "Ag";
    if (fc.metal_tcr_value === undefined) fc.metal_tcr_value = m.values.Ag;
    A.field(host, "Metal of the lines", A.selectInput("full_cell.metal_tcr", m.options, m.names), "",
      "The cell is solved at another temperature (Bulk tab): the resistances of the metal lines typed here are those at the temperature of the inputs, and they are taken to the temperature of the solve with the temperature coefficient of resistance of this metal. Sheet and contact resistances stay as typed.");
    if (fc.metal_tcr === "custom") A.field(host, "Temperature coefficient of resistance", A.numInput("full_cell.metal_tcr_value"), "1/K", "The coefficient α at 20 °C: the resistance is multiplied by (1 + α(T − 20)) / (1 + α(T0 − 20)).");
  }

  function buildAll() { buildTemperature(); buildModels(); buildFca(); buildCellThermal(); }
  A.buildThermal = buildAll;
  A.on("case", buildAll);
  A.on("reset", buildAll);
  A.on("preview", () => { temperatureNote(); fcaNote(); });
  A.on("select", p => {
    if (p === "device.type" || p.startsWith("temperature.")) { buildTemperature(); buildCellThermal(); }
    if (p.startsWith("fca.")) buildFca();
    if (p === "full_cell.metal_tcr") buildCellThermal();
  });
  A.on("tab", name => { if (name === "fullcell") buildCellThermal(); });
})();

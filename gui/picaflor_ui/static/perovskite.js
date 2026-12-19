/* The Perovskite tab: a perovskite cell with mobile ion vacancies (the engine's stack solver). The settings live in
   App.case.perovskite; they do not change the results of the other tabs. The Tandem tab can take this cell as its top cell. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const clone = o => JSON.parse(JSON.stringify(o));
  const f = (x, n) => (x == null || !isFinite(x) ? "–" : Number(x).toFixed(n));
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const P = window.Perovskite = { job: null, result: null, request: null, ok: false };

  const spec = () => A.info.perovskite;
  function ensure() {
    if (!A.case || !A.info) return;
    const d = clone(spec().defaults), c = A.case.perovskite || {};
    const out = Object.assign(d, c);
    ["etl", "absorber", "htl"].forEach(k => { out[k] = Object.assign(clone(spec().defaults[k]), c[k] || {}); });
    A.case.perovskite = out;
  }
  function saved() { A.saveDraft(); markStale(); if (window.Cost) Cost.schedule(); check(); A.emit("perovskite"); }

  // ------------------------------------------------------------------ inputs bound to App.case.perovskite
  function num(obj, key, blank) {
    const inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false; inp.setAttribute("inputmode", "decimal");
    inp.dataset.key = key;
    inp.value = obj[key] == null ? "" : (typeof obj[key] === "number" ? A.plain(obj[key]) : String(obj[key]));
    inp.addEventListener("input", () => {
      const raw = inp.value.trim();
      if (blank && raw === "") { inp.classList.remove("bad"); obj[key] = ""; saved(); return; }
      const n = A.parse(raw); inp.classList.toggle("bad", isNaN(n)); obj[key] = isNaN(n) ? inp.value : n; saved(); sketch();
    });
    return inp;
  }
  function sel(obj, key, options, labels, on) {
    const s = document.createElement("select"); s.dataset.key = key;
    options.forEach((o, i) => { const op = document.createElement("option"); op.value = String(o); op.textContent = labels[i]; s.appendChild(op); });
    s.value = String(obj[key]);
    s.addEventListener("change", () => { obj[key] = s.value; (on || saved)(); });
    return s;
  }
  function tick(obj, key, label, on) {
    const w = document.createElement("label"); w.className = "check";
    const c = document.createElement("input"); c.type = "checkbox"; c.dataset.key = key; c.checked = !!obj[key];
    c.addEventListener("change", () => { obj[key] = c.checked; (on || saved)(); });
    w.appendChild(c); w.appendChild(document.createTextNode(" " + label)); return w;
  }
  const field = (host, label, input, unit, help) => A.field(host, label, input, unit, help);

  const COMMON = [
    ["thickness", "Thickness", "nm", "Thickness of the layer."],
    ["eps", "Relative permittivity", "", "Static relative permittivity of the layer."],
    ["ec", "Conduction band edge", "eV", "Energy of the conduction band edge on a common scale (the vacuum level at 0, so the values are negative)."],
    ["ev", "Valence band edge", "eV", "Energy of the valence band edge on the same scale."],
    ["nc", "Conduction band states", "cm⁻³", "Effective density of states of the conduction band."],
    ["nv", "Valence band states", "cm⁻³", "Effective density of states of the valence band."]];
  function transport(host, obj, donor) {
    host.innerHTML = "";
    COMMON.forEach(r => field(host, r[1], num(obj, r[0]), r[2], r[3]));
    field(host, donor ? "Donor density" : "Acceptor density", num(obj, "doping"), "cm⁻³", "Density of the dopant of the layer; a small value such as 1e14 for an undoped layer.");
    field(host, "Majority-carrier mobility", num(obj, "mu_major"), "cm²/(V s)", "Mobility of the layer's own carrier (electrons in the electron transport layer, holes in the hole transport layer); it sets the layer's resistance.");
    field(host, "Minority-carrier mobility", num(obj, "mu_minor"), "cm²/(V s)", "Mobility of the other carrier in the layer; with the radiative coefficient or the lifetime it sets the loss of carriers that enter the layer.");
    field(host, "Radiative coefficient", num(obj, "radiative"), "cm³/s", "Radiative recombination coefficient of the layer. 0: none.");
    field(host, "Minority-carrier lifetime", num(obj, "lifetime"), "s", "Lifetime of the minority carriers in the layer; it replaces the radiative lifetime. 0: not given.");
  }
  function absorber(host, obj) {
    host.innerHTML = "";
    COMMON.forEach(r => field(host, r[1], num(obj, r[0]), r[2], r[3]));
    field(host, "Electron mobility", num(obj, "mu_n"), "cm²/(V s)", "Mobility of the electrons in the perovskite.");
    field(host, "Hole mobility", num(obj, "mu_p"), "cm²/(V s)", "Mobility of the holes in the perovskite.");
    field(host, "Vacancy density", num(obj, "vacancies"), "cm⁻³", "Mean density of the mobile ion vacancies; an immobile charge of the opposite sign and the same density balances it.");
    field(host, "Vacancy mobility", num(obj, "mu_vacancy"), "cm²/(V s)", "Mobility of the vacancies. It sets how fast the ions follow the voltage, and with it the scan rates at which the two scan directions differ.");
    field(host, "Largest vacancy density", num(obj, "ceiling"), "cm⁻³", "The density of lattice sites that vacancies can take: the vacancy density cannot pile up above it. 0: no ceiling.");
    if (obj.ion2 == null) obj.ion2 = "off";
    field(host, "Second mobile species", sel(obj, "ion2", ["off", "plus", "minus"], ["none", "positive (+1)", "negative (−1)"], () => {
      if (obj.ion2 !== "off") {                    // first use: the vacancies' density and ceiling, a tenth of their mobility
        if (obj.ion2_density == null) obj.ion2_density = obj.vacancies;
        if (obj.ion2_mu == null) obj.ion2_mu = typeof obj.mu_vacancy === "number" ? obj.mu_vacancy / 10 : obj.mu_vacancy;
        if (obj.ion2_ceiling == null) obj.ion2_ceiling = obj.ceiling;
      }
      absorber(host, obj); saved();
    }), "", "A second kind of mobile ion in the perovskite, beside the vacancies (which are positive). It may carry the same charge as the vacancies or the opposite one. Each kind keeps its own number and has its own immobile charge of the opposite sign that balances it. None: the vacancies alone.");
    if (obj.ion2 !== "off") {
      field(host, "Density of the second species", num(obj, "ion2_density"), "cm⁻³", "Mean density of the second mobile species in the perovskite.");
      field(host, "Mobility of the second species", num(obj, "ion2_mu"), "cm²/(V s)", "Mobility of the second mobile species. A species much slower than the vacancies stays where it was during a scan; one as fast adds to the charge that follows the voltage.");
      field(host, "Largest density of the second species", num(obj, "ion2_ceiling"), "cm⁻³", "The density of sites that the second species can take: its density cannot pile up above it. 0: no ceiling.");
    }
    field(host, "Electron lifetime", num(obj, "tau_n"), "s", "Lifetime of the electrons for recombination through defects in the perovskite. 0: none.");
    field(host, "Hole lifetime", num(obj, "tau_p"), "s", "Lifetime of the holes for recombination through defects in the perovskite. 0: none.");
    field(host, "Radiative coefficient", num(obj, "radiative"), "cm³/s", "Radiative recombination coefficient of the perovskite.");
  }
  function opticalRows(host) {
    const p = A.case.perovskite, mats = spec().materials;
    host.innerHTML = "";
    const tb = document.createElement("table"); tb.className = "data"; tb.id = "pk-optical";
    tb.innerHTML = "<thead><tr><th></th><th>Material (measured optical constants)</th><th>Thickness (nm)</th><th>Perovskite</th><th></th></tr></thead>";
    const body = document.createElement("tbody"); tb.appendChild(body);
    p.optical.forEach((row, i) => {
      const tr = document.createElement("tr");
      const td = () => { const c = document.createElement("td"); tr.appendChild(c); return c; };
      td().textContent = i + 1;
      const s = document.createElement("select");
      mats.forEach(m => { const o = document.createElement("option"); o.value = m.id; o.textContent = m.id.replace(/_/g, " "); o.title = m.description; s.appendChild(o); });
      s.value = row[0]; s.title = (mats.find(m => m.id === row[0]) || {}).description || "";
      s.addEventListener("change", () => { row[0] = s.value; build(); saved(); });
      td().appendChild(s);
      const inp = document.createElement("input"); inp.type = "text"; inp.value = typeof row[1] === "number" ? A.plain(row[1]) : String(row[1]);
      inp.addEventListener("input", () => { const n = A.parse(inp.value.trim()); inp.classList.toggle("bad", isNaN(n)); row[1] = isNaN(n) ? inp.value : n; saved(); });
      td().appendChild(inp);
      const r = document.createElement("input"); r.type = "radio"; r.name = "pk-absorber"; r.checked = p.optical_absorber === i + 1;
      r.addEventListener("change", () => { p.optical_absorber = i + 1; saved(); });
      td().appendChild(r);
      const del = document.createElement("button"); del.className = "btn"; del.textContent = "Remove"; del.disabled = p.optical.length < 2;
      del.addEventListener("click", () => { p.optical.splice(i, 1); if (p.optical_absorber > p.optical.length) p.optical_absorber = p.optical.length; build(); saved(); });
      td().appendChild(del);
      body.appendChild(tr);
    });
    host.appendChild(tb);
    const add = document.createElement("button"); add.className = "btn"; add.textContent = "Add a layer"; add.id = "pk-optical-add";
    add.addEventListener("click", () => { p.optical.push([mats[0].id, 50]); build(); saved(); });
    host.appendChild(add);
    const n = document.createElement("p"); n.className = "hint";
    n.textContent = "Listed from the side of the electron transport layer to the side of the hole transport layer. The perovskite's line has the perovskite's thickness. " + spec().optical_note;
    host.appendChild(n);
  }

  function build() {
    const p = A.case.perovskite;
    const again = () => { build(); saved(); };
    transport($("pk-etl"), p.etl, true); absorber($("pk-absorber"), p.absorber); transport($("pk-htl"), p.htl, false);
    const g = $("pk-general"); g.innerHTML = "";
    field(g, "Temperature", num(p, "temperature"), "K", "Temperature of the cell. The diffusivities follow from the mobilities and the thermal voltage at this temperature.");
    field(g, "Carrier statistics", sel(p, "statistics", ["boltzmann", "fermi-dirac"], ["Boltzmann", "Fermi–Dirac"]), "",
      "Boltzmann statistics hold while the carrier densities stay well below the densities of states; Fermi–Dirac statistics are slower and exact for any density.");
    field(g, "Electron velocity at the ETL interface", num(p, "etl_vn"), "cm/s", "Recombination velocity of electrons at the interface between the electron transport layer and the perovskite. Both velocities 0: no recombination there.");
    field(g, "Hole velocity at the ETL interface", num(p, "etl_vp"), "cm/s", "Recombination velocity of holes at that interface.");
    field(g, "Electron velocity at the HTL interface", num(p, "htl_vn"), "cm/s", "Recombination velocity of electrons at the interface between the perovskite and the hole transport layer. Both velocities 0: no recombination there.");
    field(g, "Hole velocity at the HTL interface", num(p, "htl_vp"), "cm/s", "Recombination velocity of holes at that interface.");
    [["etl", "ETL"], ["htl", "HTL"]].forEach(([sd, who]) => {                     // Gate G56: velocities set by the ions
      if (p[sd + "_ic"] == null) p[sd + "_ic"] = false;
      const D = { species: "vacancy", form: "power", gamma: 1.0, beta: 0.5, applies: "both", width: "node", width_nm: 5.0, v_min: "", v_max: "" };
      Object.keys(D).forEach(k => { if (p[sd + "_ic_" + k] == null) p[sd + "_ic_" + k] = D[k]; });
      const w = document.createElement("div"); w.className = "pk-ic"; w.dataset.side = sd;
      w.appendChild(tick(p, sd + "_ic", "velocities at the " + who + " interface set by the ions", again)); g.appendChild(w);
      w.title = "The recombination velocities of this interface follow the density of a mobile ionic species next to it: v = v0 g(x), x the density at the interface over its mean in the perovskite. Needs recombination at this interface, and the majority carriers of the transport layers solved or Fermi–Dirac statistics.";
      if (!p[sd + "_ic"]) return;
      field(g, "Species at the " + who, sel(p, sd + "_ic_species", ["vacancy", "second"], ["The vacancies", "The second species"]), "", "The ionic species whose density sets the velocities.");
      field(g, "Law at the " + who, sel(p, sd + "_ic_form", ["power", "linear"], ["Power: g = x^γ", "Linear: g = 1 + β (x − 1)"], again), "", "How the velocities follow x, the species' density at the interface over its mean in the perovskite. γ = 0 or β = 0: the velocities as typed. A law given as a function is available in a Python script only.");
      if (p[sd + "_ic_form"] === "linear") field(g, "Slope β at the " + who, num(p, sd + "_ic_beta"), "", "−10 to 10. A velocity that would fall below 1e-12 of its typed value is held there.");
      else field(g, "Exponent γ at the " + who, num(p, sd + "_ic_gamma"), "", "−10 to 10.");
      field(g, "Velocities set at the " + who, sel(p, sd + "_ic_applies", ["both", "v_n", "v_p"], ["Both", "The electrons'", "The holes'"]), "", "Which of the two velocities of this interface follow the ions; the other keeps its typed value.");
      field(g, "Density taken at the " + who, sel(p, sd + "_ic_width", ["node", "nm", "debye"], ["At the interface node", "Mean over a width", "Mean over the ions' Debye length"], again), "", "Where the species' density is read: the perovskite node at the interface, or its mean over the perovskite within a distance of the interface.");
      if (p[sd + "_ic_width"] === "nm") field(g, "Width at the " + who, num(p, sd + "_ic_width_nm"), "nm", "Above 0 and below the perovskite's thickness.");
      field(g, "Lowest velocity at the " + who, num(p, sd + "_ic_v_min", true), "cm/s", "Optional bound of each coupled velocity. Empty: none.");
      field(g, "Highest velocity at the " + who, num(p, sd + "_ic_v_max", true), "cm/s", "Optional bound of each coupled velocity. Empty: none.");
    });
    [["etl", "ETL"], ["htl", "HTL"]].forEach(([sd, who]) => {                     // Gate G57: fixed interface charges
      if (p[sd + "_qf"] == null) p[sd + "_qf"] = "";
      field(g, "Fixed charge at the " + who + " interface", num(p, sd + "_qf", true), "cm⁻²", "A sheet of fixed charge at the " + (sd === "etl" ? "ETL/perovskite" : "perovskite/HTL") + " interface, in elementary charges per cm²: positive or negative, at most 1e14 in size. Empty or 0: none.");
    });
    field(g, "Contact barrier at the ETL", num(p, "etl_barrier", true), "eV", "Distance of the metal's Fermi level below the conduction band edge of the electron transport layer. Empty: an ohmic contact.");
    field(g, "Contact barrier at the HTL", num(p, "htl_barrier", true), "eV", "Distance of the metal's Fermi level below the conduction band edge of the hole transport layer. Empty: an ohmic contact.");
    const l = $("pk-light"); l.innerHTML = "";
    field(l, "Light", sel(p, "light", ["beer", "tmm"], ["Beer–Lambert profile", "Optical stack (measured optical constants)"], again), "",
      "A Beer–Lambert profile: a photon flux absorbed with one absorption coefficient. An optical stack: the AM1.5 spectrum through the layers below, with reflection and interference (transfer matrices).");
    field(l, "Light enters through", sel(p, "through", ["ETL", "HTL"], ["the electron transport layer", "the hole transport layer"]), "", "The side of the cell that faces the light.");
    if (p.light === "beer") {
      field(l, "Photon flux", num(p, "flux"), "cm⁻² s⁻¹", "Photons per area and time that enter the perovskite.");
      field(l, "Absorption coefficient", num(p, "alpha"), "cm⁻¹", "Absorption coefficient of the perovskite for that light.");
    } else {
      const w = document.createElement("div"); w.appendChild(tick(p, "glass", "1 mm of glass in front (soda-lime, incoherent)")); l.appendChild(w);
    }
    $("pk-optical-box").hidden = false;
    $("pk-optical-used").textContent = p.light === "tmm" ? "Used for this cell's light and by the Tandem tab." : "Not used for this cell's light (a Beer–Lambert profile is chosen); the Tandem tab uses these layers when its optics are the optical stack.";
    opticalRows($("pk-optical-host"));
    const c = $("pk-calc"); c.innerHTML = "";
    const sw = document.createElement("div"); sw.appendChild(tick(p, "scans", "a forward and a reverse scan", again)); c.appendChild(sw);
    if (p.scans) field(c, "Scan rate", num(p, "scan_rate"), "V/s", "Rate of the two scans. The forward scan starts from the state the cell has at 0 V in the dark, with the light switched on at the start; the reverse scan follows it.");
    field(c, "Voltage step of the stabilised curve", num(p, "step"), "V", "Step between the points of the stabilised curve. The open-circuit voltage and the maximum power point are found exactly, not from these points.");
    field(c, "Largest voltage", num(p, "v_max", true), "V", "End of the curves. Empty: just above the open-circuit voltage.");
    if (p.series_r == null) p.series_r = 0; if (p.eqe == null) p.eqe = false; if (p.eqe_step == null) p.eqe_step = 20;
    field(c, "Series resistance", num(p, "series_r"), "Ω·cm²", "An external resistance in series with the cell (contacts, transparent electrode, wiring). 0: none. With a value, the stabilised curve and the scans are also given at the terminals behind the resistance: the cell then sits at the terminal voltage plus current times resistance, and the ions follow that voltage.");
    const qw = document.createElement("div"); qw.appendChild(tick(p, "eqe", "the quantum efficiency", again)); c.appendChild(qw);
    qw.title = "The external quantum efficiency of the cell at short circuit under the cell's light, the ions held as they are at that point (a chopped beam). It needs the optical stack as the light.";
    if (p.eqe || p.diffuse) field(c, "Wavelength step of the quantum efficiency", num(p, "eqe_step"), "nm", "Between 5 and 100 nm; the wavelengths are the multiples of the step inside the optical tables of every layer. One solve per wavelength of the quantum efficiency; the diffuse reflectance uses the same wavelengths.");
    const ew = document.createElement("div"); ew.appendChild(tick(p, "emission", "where the cell's own light goes (emission shares)", again)); c.appendChild(ew);   // Gate G55
    ew.title = "The share of the perovskite's band-to-band emission, at each depth, that leaves through the front (towards the light, through the glass if any) and through the back into air; the rest is absorbed again in the perovskite or in the other layers. From the table of optical layers (used for the light or not).";
    const dw = document.createElement("div"); dw.appendChild(tick(p, "diffuse", "the reflectance for diffuse light", again)); c.appendChild(dw);
    dw.title = "The reflectance of the stack for light coming from air on the side of the light from every direction (a Lambertian, cosine-weighted hemisphere), against wavelength. From the table of optical layers, without the glass.";
    measureInputs($("pk-measure"), p, again); modelInputs($("pk-model"), p, again);   // Gate G53
    const pr = $("pk-presets"); pr.innerHTML = "";
    spec().presets.forEach(x => {
      const b = document.createElement("button"); b.className = "btn"; b.textContent = x.label; b.title = "Put this published parameter set into the form: " + x.source; b.dataset.preset = x.id;
      b.addEventListener("click", () => example(x.id)); pr.appendChild(b);
    });
    sketch(); check();
  }
  // ------------------------------------------------------------------ Gate G53: losses, measurements, model and solver
  const MEASURE = [
    ["frozen", "a preconditioned curve with frozen ions", "The cell is held at a voltage for a time under a light (preconditioning), then its current is taken at the voltages of the stabilised curve with the ions held where the preconditioning left them: the limit of a very fast scan."],
    ["step", "a voltage step", "The cell rests at a first voltage, then the voltage jumps to a second one; the current is followed in time as the ions move."],
    ["photovoltage", "the photovoltage", "The open-circuit voltage in time: its rise when the light is switched on (from the cell at rest at 0 V in the dark) or its decay when the light is switched off (from the cell at rest at its open-circuit voltage)."],
    ["pulse", "a light pulse", "At a fixed voltage under a bias light, the light changes to another level for a while and back; the current is followed in time."],
    ["impedance", "the impedance", "Small-signal impedance about the cell at rest at a voltage under a light, at frequencies spread evenly on a logarithmic scale."]];
  function measureInputs(ms, p, again) {
    ms.innerHTML = "";
    if (p.losses == null) p.losses = false;
    const lw = document.createElement("div"); lw.appendChild(tick(p, "losses", "the losses at the maximum power point and at the open-circuit voltage")); ms.appendChild(lw);
    lw.title = "At the stabilised maximum power point and open-circuit voltage: the current lost to radiative recombination in the perovskite, the current lost in each transport layer (its minority carriers), the resistance of each transport layer, and the rest: recombination through defects in the perovskite and at its interfaces, as the difference.";
    const md = spec().defaults.measurements;
    p.measurements = p.measurements || {};
    MEASURE.forEach(([k, label, help]) => {
      const m = p.measurements[k] = Object.assign(clone(md[k]), p.measurements[k] || {});
      const w = document.createElement("div"); w.appendChild(tick(m, "on", label, again)); w.title = help; ms.appendChild(w);
      if (!m.on) return;
      const light = h => field(ms, "Light", num(m, "light"), "suns", h || "The light as a multiple of the cell's own light (1: as in the curves above; 0: dark).");
      const times = () => {
        field(ms, "First time", num(m, "t_min"), "s", "The first time at which the result is given.");
        field(ms, "Last time", num(m, "t_max"), "s", "The last time; the times between are spread evenly on a logarithmic scale.");
        field(ms, "Number of times", num(m, "n"), "", "From 2 to 400.");
      };
      if (k === "frozen") {
        field(ms, "Preconditioning voltage", num(m, "v_pre"), "V", "The voltage at which the cell is held before the curve.");
        field(ms, "Preconditioning time", num(m, "t_pre"), "s", "How long it is held there, from the cell at rest at 0 V in the dark.");
        light("The light during the preconditioning and the curve, as a multiple of the cell's own light.");
      } else if (k === "step") {
        field(ms, "Voltage before", num(m, "v0"), "V", "The voltage at which the cell rests before the step.");
        field(ms, "Voltage after", num(m, "v1"), "V", "The voltage after the step at time 0.");
        light(); times();
      } else if (k === "photovoltage") {
        field(ms, "Change of the light", sel(m, "mode", ["rise", "decay"], ["switched on (rise)", "switched off (decay)"]), "", "Rise: the light goes on at time 0 on the cell at rest at 0 V in the dark. Decay: the light goes off at time 0 on the cell at rest at its open-circuit voltage under the light.");
        light("The light that is switched on, or that was on before the decay, as a multiple of the cell's own light.");
        times();
      } else if (k === "pulse") {
        field(ms, "Voltage", num(m, "v"), "V", "The fixed voltage of the cell (0: short circuit).");
        field(ms, "Bias light", num(m, "base"), "suns", "The light before and after the pulse, as a multiple of the cell's own light.");
        field(ms, "Light of the pulse", num(m, "level"), "suns", "The light during the pulse.");
        field(ms, "Start of the pulse", num(m, "t1"), "s", "When the light changes to the pulse's level.");
        field(ms, "End of the pulse", num(m, "t2"), "s", "When it changes back.");
        field(ms, "Last time", num(m, "t_end"), "s", "The end of the record; the times are spread evenly from the start.");
        field(ms, "Number of times", num(m, "n"), "", "From 2 to 400.");
      } else {
        field(ms, "Voltage", num(m, "v", true), "V", "The voltage of the steady state about which the small signal is applied. Empty: the stabilised open-circuit voltage.");
        light();
        field(ms, "Lowest frequency", num(m, "f_min"), "Hz", "The lowest frequency.");
        field(ms, "Highest frequency", num(m, "f_max"), "Hz", "The highest frequency.");
        field(ms, "Number of frequencies", num(m, "n"), "", "Spread evenly on a logarithmic scale; from 2 to 400.");
      }
    });
  }
  function modelInputs(md, p, again) {
    md.innerHTML = "";
    if (p.model == null) p.model = "stack";
    field(md, "Model", sel(p, "model", ["stack", "reduced"], ["Stack solver (the three layers solved together)", "Reduced model (surface polarisation)"], again), "",
      "The stack solver solves the potential, the carriers and the ions through the three layers. The reduced model takes one ionic state, the charge of the perovskite's boundary layers, with closed-form boundary layers: it is fast and holds for thin ionic layers, doped transport layers and ions that follow the voltage (it warns outside that range); it has no contact barrier, Fermi–Dirac statistics, second species, series resistance, quantum efficiency, losses or measurements.");
    if (p.model === "reduced") {
      const r = p.reduced = Object.assign(clone(spec().defaults.reduced), p.reduced || {});
      field(md, "Scans start", sel(r, "scan_from", ["high", "equilibrium"], ["just above the open-circuit voltage", "from the state at 0 V"]), "", "High: the cell is stabilised just above the open-circuit voltage (or at the largest voltage), scanned down to 0 V and back up. From the state at 0 V: up to the largest voltage and back down.");
      field(md, "Points of each scan", num(r, "points"), "", "Voltages of each of the two scans, from 11 to 2001.");
      return;
    }
    const s = p.solver = Object.assign(clone(spec().defaults.solver), p.solver || {});
    field(md, "Nodes in the perovskite", num(s, "nodes"), "", "Grid points of the perovskite (50 to 2000; the program's default 300).");
    field(md, "Nodes in each transport layer", num(s, "layer_nodes"), "", "Grid points of each transport layer (20 to 1000; default 120).");
    field(md, "Tolerance of the carriers", num(s, "tol"), "", "Relative tolerance of the carrier solve (default 1e-6).");
    field(md, "Tolerance of the potential", num(s, "tol_psi"), "V", "Tolerance of the potential (default 1e-9).");
    field(md, "Largest number of passes", num(s, "max_passes"), "", "Passes of the iteration between the potential and the carriers before it gives up (default 80).");
    field(md, "Majority carriers of the transport layers", sel(s, "majority", ["auto", "solved", "flat"], ["chosen by the program", "solved", "flat"]), "",
      "Solved: each transport layer's own carriers are solved with the rest (needs both majority-carrier mobilities). Flat: they sit at the contact's quasi-Fermi level, faster per time step and less accurate for undoped or poorly conducting layers (the program warns). Chosen by the program: solved when both mobilities are given.");
    field(md, "Start of each time step", sel(s, "predictor", ["quadratic", "linear", "off"], ["quadratic in time (default)", "linear in time", "the last state"]), "", "How the iteration of each time step of the scans and measurements starts.");
    field(md, "Compiled assembly", sel(s, "compiled", ["auto", "on", "off"], ["when available (default)", "required", "off"]), "", "The equations are assembled by a compiled function when the numba package is installed; off uses plain numpy (slower, the same results to round-off).");
    const cw = document.createElement("div"); cw.appendChild(tick(s, "carrier_storage", "the storage of the carriers in time")); md.appendChild(cw);
    cw.title = "Off (the default): the carriers follow at once, and the times resolve only the ions. On: every time step carries the change of the carriers, so that the measurements resolve the charging of the cell's capacitance (nanoseconds to microseconds); slower.";
  }
  async function example(id) {
    let r;
    try { r = (await A.api("GET", "/api/perovskite/preset/" + id)).json(); } catch (e) { error($("pk-error"), e.message); return; }
    A.case.perovskite = r; build(); saved();
    const x = spec().presets.find(q => q.id === id);
    A.status("The published parameter set " + x.label + " is in the form.");
    $("pk-preset-note").textContent = x.label + ": " + x.source + ".";
  }

  // ------------------------------------------------------------------ sketch of the three layers
  function sketch() {
    const host = $("pk-sketch"); if (!host || !A.case || !A.case.perovskite) return;
    host.innerHTML = "";
    const p = A.case.perovskite, ink = A.css("--chart-ink"), W = 300, H = 170;
    const svg = E("svg", { viewBox: `0 0 ${W} ${H}`, "font-family": "Arial, sans-serif" });
    const d = [p.etl.thickness, p.absorber.thickness, p.htl.thickness].map(v => (typeof v === "number" && v > 0 ? v : 1));
    const tot = d.reduce((a, b) => a + Math.sqrt(b), 0);
    const names = ["ETL", "perovskite", "HTL"], fill = ["#c9d3dc", "#d9b26f", "#b9cfa4"];
    let x = 20;
    const left = p.through !== "HTL";
    d.forEach((v, i) => {
      const w = 260 * Math.sqrt(v) / tot;
      svg.appendChild(E("rect", { x, y: 40, width: w, height: 80, fill: fill[i], stroke: ink }));
      svg.appendChild(E("text", { x: x + w / 2, y: 84, "font-size": 11, fill: ink, "text-anchor": "middle" }, names[i]));
      svg.appendChild(E("text", { x: x + w / 2, y: 136, "font-size": 10, fill: ink, "text-anchor": "middle" }, (typeof [p.etl, p.absorber, p.htl][i].thickness === "number" ? A.plain([p.etl, p.absorber, p.htl][i].thickness) : "?") + " nm"));
      x += w;
    });
    for (let i = 0; i < 3; i++) { const y = 55 + i * 25, x0 = left ? 2 : W - 2, x1 = left ? 18 : W - 18; svg.appendChild(E("path", { d: `M ${x0} ${y} L ${x1} ${y}`, stroke: "#ff7f0e", "stroke-width": 1.5 })); }
    svg.appendChild(E("text", { x: W / 2, y: 18, "font-size": 11, fill: ink, "text-anchor": "middle" }, "light from the " + (left ? "left (through the ETL)" : "right (through the HTL)")));
    svg.appendChild(E("text", { x: W / 2, y: 160, "font-size": 10, fill: ink, "text-anchor": "middle" }, "widths drawn as the square root of the thickness"));
    host.appendChild(svg);
  }

  // ------------------------------------------------------------------ jobs
  function requestOf() { return JSON.stringify(A.case.perovskite); }
  function markStale() {
    const stale = !!P.result && P.request !== requestOf();
    $("pk-stale").hidden = !stale; $("pk-results").classList.toggle("stale", stale);
  }
  function steps(s) {
    const host = $("pk-steps"); host.innerHTML = "";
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
  function busy(b) { $("pk-run").hidden = b; $("pk-cancel").hidden = !b; }
  async function run() {
    if (P.job) return;
    $("pk-error").innerHTML = ""; $("pk-steps").innerHTML = "";
    const req = requestOf();
    let job;
    try { job = await A.postJSON("/api/perovskite/run", { case: A.case, force: $("pk-force").checked }); }
    catch (e) { error($("pk-error"), e.message); return; }
    P.job = job; busy(true); $("pk-status").textContent = "Running…";
    const s = await A.pollJob(job, { progress: s => { steps(s); $("pk-status").textContent = (s.state === "running" ? "Running… " : "") + s.elapsed.toFixed(1) + " s"; },
                                     error: msg => error($("pk-error"), msg) });
    P.job = null; busy(false);
    if (!s) return;
    if (s.state === "cancelled") { $("pk-status").textContent = "Cancelled."; return; }
    if (s.state === "error") { error($("pk-error"), s.error); $("pk-status").textContent = "Stopped."; return; }
    $("pk-status").textContent = (s.cached ? "Loaded from an earlier identical run. " : "Finished in ") + s.elapsed.toFixed(1) + " s.";
    P.result = s.result; P.request = req; P.jobKey = s.key;
    draw(); markStale(); A.status("Done.");
  }
  async function cancel() { if (P.job) { try { await A.postJSON(`/api/jobs/${P.job.id}/cancel`, {}); } catch (e) { /* finished */ } } }
  async function script() {
    try { const r = await A.api("POST", "/api/export/perovskite", { case: A.case }); A.download(A.safeName() + "_perovskite.py", r.text, "text/x-python"); }
    catch (e) { error($("pk-error"), e.message); }
  }
  async function check() {
    const host = $("pk-check"); if (!host || !A.case || !A.case.perovskite) return;
    let r;
    try { r = await A.postJSON("/api/perovskite/check", { case: A.case }); }
    catch (e) { host.innerHTML = ""; error(host, e.message); return; }
    host.innerHTML = "";
    r.items.forEach(x => { const n = document.createElement("div"); n.className = "note " + (x.ok ? "info" : "warn"); n.textContent = x.text; host.appendChild(n); });
    $("pk-run").disabled = !r.ok; $("pk-script").disabled = !r.ok; P.ok = r.ok;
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
  const pairs = (x, y, fn) => { const X = [], Y = []; x.forEach((v, i) => { const q = y[i]; if (q != null && isFinite(q) && (!fn || fn(q))) { X.push(v); Y.push(q); } }); return { x: X, y: Y }; };
  function bands(host, title, d) {
    const S = Charts.SERIES, c = panel(host, title);
    const ser = (name, y, color, dash) => Object.assign({ name, markers: false, color, dash: !!dash }, pairs(d.x, y));
    Charts.line(c, { series: [ser("conduction band", d.ec, S[0]), ser("valence band", d.ev, S[1]), ser("electron quasi-Fermi level", d.efn, S[0], true), ser("hole quasi-Fermi level", d.efp, S[1], true)],
                     xlabel: "Position (nm, 0 at the ETL–perovskite interface)", ylabel: "Energy (eV)", height: 320, legend: true, legendPos: "bl", xtight: true });
  }
  function densities(host, title, d) {
    const S = Charts.SERIES, c = panel(host, title), pos = v => v > 0;
    const ser = (name, y, color) => Object.assign({ name, markers: false, color }, pairs(d.x, y, pos));
    const all = [ser("electrons", d.n, S[0]), ser("holes", d.p, S[1]), ser("vacancies", d.vacancies, S[2])];
    if (d.ions2) {                                 // the second mobile species, named by its charge
      const a = (P.result && P.result.settings && P.result.settings.absorber) || {};
      all.push(ser("second species (" + (a.ion2 && a.ion2.charge < 0 ? "−1" : "+1") + ")", d.ions2, S[3]));
    }
    Charts.line(c, { series: all,
                     xlabel: "Position (nm, 0 at the ETL–perovskite interface)", ylabel: "Density (cm⁻³)", ylog: true, height: 320, legend: true, legendPos: "bl", xtight: true });
  }
  function draw() {
    const r = P.result; if (!r) return;
    $("pk-empty").hidden = true; $("pk-results").hidden = false; $("pk-csv").disabled = false;
    const g = r.figures, tl = $("pk-tiles"); tl.innerHTML = "";
    tile(tl, "Short-circuit current (mA/cm²)", f(g.jsc * 1000, 3), "generated " + f(r.generation_current * 1000, 3));
    tile(tl, "Open-circuit voltage (V)", f(g.voc, 4), "ions at rest");
    tile(tl, "Fill factor (%)", f(g.ff * 100, 2));
    tile(tl, "Maximum power (mW/cm²)", f(g.pmax * 1000, 3), g.vmpp == null ? "" : "at " + f(g.vmpp, 4) + " V");
    if (r.scans) {
      tile(tl, "Hysteresis index", f(r.scans.hi, 4), "(reverse − forward) / reverse, of the maximum power");
      tile(tl, "Maximum power, forward scan", f(r.scans.forward.figures.pmax * 1000, 3), "mW/cm² at " + A.plain(r.scans.rate) + " V/s");
      tile(tl, "Maximum power, reverse scan", f(r.scans.reverse.figures.pmax * 1000, 3), "mW/cm² at " + A.plain(r.scans.rate) + " V/s");
    }
    const bl = $("pk-balance"); bl.innerHTML = "";
    if (r.balance) {
      const b = r.balance, n = document.createElement("div"); n.className = "note info";
      n.textContent = "Photon balance between " + A.plain(b.range[0]) + " and " + A.plain(b.range[1]) + " nm, as current densities (mA/cm²): incident " + f(b.incident, 2) + ", reflected " + f(b.reflected, 2)
        + (b.glass != null ? ", glass " + f(b.glass, 2) : "") + ", " + b.layers.map(x => x[0].replace(/_/g, " ") + " " + f(x[1], 2)).join(", ") + ", leaving at the back " + f(b.transmitted, 2) + ".";
      bl.appendChild(n);
    }
    const host = $("pk-grid"); host.innerHTML = "";
    const S = Charts.SERIES, c1 = panel(host, "Current–voltage curves");
    const series = [{ name: "stabilised (ions at rest)", x: r.stabilised.v, y: r.stabilised.j.map(v => v * 1000), markers: false }];
    if (r.scans) {
      series.push({ name: "forward scan", x: r.scans.forward.v, y: r.scans.forward.j.map(v => v * 1000), markers: false, dash: true, color: S[1] });
      series.push({ name: "reverse scan", x: r.scans.reverse.v, y: r.scans.reverse.j.map(v => v * 1000), markers: false, dash: true, color: S[2] });
    }
    const top = Math.max(...r.stabilised.j) * 1000;
    Charts.line(c1, { series, xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl", ylim: [0, top * 1.08] });
    if (r.series) {                                                   // Gate G52: the curves at the terminals behind the series resistance
      const s = r.series, c2 = panel(host, "Current–voltage curves at the terminals, behind " + A.plain(s.rs) + " Ω·cm²");
      const ss = [{ name: "stabilised (ions at rest)", x: s.stabilised.v, y: s.stabilised.j.map(v => v * 1000), markers: false },
                  { name: "the cell itself, stabilised", x: r.stabilised.v, y: r.stabilised.j.map(v => v * 1000), markers: false, dash: true, color: S[3] }];
      if (s.scans) {
        ss.push({ name: "forward scan", x: s.scans.forward.v, y: s.scans.forward.j.map(v => v * 1000), markers: false, dash: true, color: S[1] });
        ss.push({ name: "reverse scan", x: s.scans.reverse.v, y: s.scans.reverse.j.map(v => v * 1000), markers: false, dash: true, color: S[2] });
      }
      Charts.line(c2, { series: ss, xlabel: "Terminal voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl", ylim: [0, top * 1.08] });
      tile(tl, "Fill factor at the terminals (%)", f(s.figures.ff * 100, 2), "behind " + A.plain(s.rs) + " Ω·cm²");
      tile(tl, "Maximum power at the terminals (mW/cm²)", f(s.figures.pmax * 1000, 3), "stabilised");
    }
    if (r.eqe) {
      const q = r.eqe, c3 = panel(host, "Quantum efficiency at " + A.plain(q.voltage) + " V");
      Charts.line(c3, { series: [{ name: "external quantum efficiency", x: q.lam, y: q.eqe.map(v => v * 100), markers: false },
                                 { name: "absorbed in the perovskite", x: q.lam, y: q.absorptance.map(v => v * 100), markers: false, dash: true, color: S[1] }],
                        xlabel: "Wavelength (nm)", ylabel: "Per incident photon (%)", height: 320, legend: true, legendPos: "bl", ylim: [0, 100] });
    }
    if (r.emission) {                                                  // Gate G55
      const e = r.emission, c4 = panel(host, "Where the cell's own light goes");
      Charts.line(c4, { series: [{ name: "out through the front", x: e.z_nm, y: e.front.map(v => v * 100), markers: false },
                                 { name: "out through the back", x: e.z_nm, y: e.back.map(v => v * 100), markers: false, dash: true, color: S[1] }],
                        xlabel: "Position in the perovskite (nm)", ylabel: "Share of the emission (%)", height: 300, legend: true, legendPos: "tr" });
      tile(tl, "Emission out through the front (%)", f(e.mean_front * 100, 2), "averaged over the perovskite");
      tile(tl, "Emission out through the back (%)", f(e.mean_back * 100, 2), "averaged over the perovskite");
    }
    if (r.diffuse) {
      const d = r.diffuse, c5 = panel(host, "Reflectance for diffuse light");
      Charts.line(c5, { series: [{ name: "reflectance", x: d.lam, y: d.reflectance.map(v => v * 100), markers: false }], xlabel: "Wavelength (nm)", ylabel: "Reflectance (%)", height: 300, ylim: [0, 100] });
    }
    measureDraw(host, tl, r);                                          // Gate G53
    bands(host, "Bands in the dark at 0 V", r.equilibrium);
    if (r.mpp) { bands(host, "Bands at the stabilised maximum power point", r.mpp); densities(host, "Densities at the stabilised maximum power point", r.mpp); }
    densities(host, "Densities in the dark at 0 V", r.equilibrium);
    const w = $("pk-warnings"); w.innerHTML = "";
    if (r.warnings && r.warnings.length) { const n = document.createElement("div"); n.className = "note warn"; n.innerHTML = "<b>Warnings</b><br>" + r.warnings.map(t => esc(t) + ((r.warning_limits || {})[t] ? A.limitLink(r.warning_limits[t]) : "")).join("<br>"); w.appendChild(n); }
  }
  function measureDraw(host, tl, r) {
    const S = Charts.SERIES, M = r.measurements || {};
    if (r.model === "reduced") tile(tl, "Model", "reduced", "surface polarisation model");
    const lb = $("pk-losses"); if (lb) lb.remove();
    if (r.losses) {
      const L = r.losses, d = document.createElement("div"); d.id = "pk-losses";
      const rows = [["Terminal current", "j"], ["Radiative recombination in the perovskite", "radiative"], ["Lost in the electron transport layer", "skin_etl"],
                    ["Lost in the hole transport layer", "skin_htl"], ["Recombination through defects in the perovskite and at its interfaces (the rest)", "rest"]];
      let h = "<table class='data'><thead><tr><th>Current density (mA/cm²)</th><th>at the maximum power point</th><th>at the open-circuit voltage</th></tr></thead><tbody>";
      const cell = (x, k) => (x && x[k] != null ? (x[k] * 1000).toExponential(4) : "–");
      rows.forEach(([n, k]) => { h += "<tr><td>" + n + "</td><td>" + cell(L.mpp, k) + "</td><td>" + cell(L.voc, k) + "</td></tr>"; });
      h += "<tr><td>Resistance of the electron transport layer (Ω·cm²)</td><td>" + (L.mpp ? L.mpp.r_etl.toExponential(4) : "–") + "</td><td>" + (L.voc ? L.voc.r_etl.toExponential(4) : "–") + "</td></tr>";
      h += "<tr><td>Resistance of the hole transport layer (Ω·cm²)</td><td>" + (L.mpp ? L.mpp.r_htl.toExponential(4) : "–") + "</td><td>" + (L.voc ? L.voc.r_htl.toExponential(4) : "–") + "</td></tr></tbody></table>";
      d.innerHTML = "<p class='hint'>Losses of the cell at rest. Generated in the perovskite " + f(L.generation * 1000, 4) + " mA/cm²; the rest is the generation minus the terminal current, the radiative and the two layers' losses.</p>" + h;
      $("pk-balance").appendChild(d);
    }
    if (M.frozen) {
      const m = M.frozen, s = r.settings.measurements.frozen, c = panel(host, "Curve with frozen ions after " + A.plain(s.t_pre) + " s at " + A.plain(s.v_pre) + " V");
      Charts.line(c, { series: [{ name: "stabilised (ions at rest)", x: r.stabilised.v, y: r.stabilised.j.map(v => v * 1000), markers: false },
                                { name: "ions frozen", x: m.v, y: m.j.map(v => v * 1000), markers: false, dash: true, color: S[1] }],
                       xlabel: "Voltage (V)", ylabel: "Current density (mA/cm²)", height: 320, legend: true, legendPos: "bl" });
      tile(tl, "Fill factor with frozen ions (%)", f(m.figures.ff * 100, 2), "after " + A.plain(s.t_pre) + " s at " + A.plain(s.v_pre) + " V");
    }
    if (M.step) {
      const s = r.settings.measurements.step, c = panel(host, "Current after a step from " + A.plain(s.v0) + " to " + A.plain(s.v1) + " V");
      Charts.line(c, { series: [{ name: "current", x: M.step.t, y: M.step.j.map(v => v * 1000), markers: false }], xlabel: "Time (s)", ylabel: "Current density (mA/cm²)", xlog: true, height: 320 });
    }
    if (M.photovoltage) {
      const s = r.settings.measurements.photovoltage, c = panel(host, "Photovoltage, light " + (s.mode === "rise" ? "switched on" : "switched off"));
      Charts.line(c, { series: [{ name: "open-circuit voltage", x: M.photovoltage.t, y: M.photovoltage.v, markers: false }], xlabel: "Time (s)", ylabel: "Voltage (V)", xlog: true, height: 320 });
    }
    if (M.pulse) {
      const s = r.settings.measurements.pulse, c = panel(host, "Current under a light pulse at " + A.plain(s.v) + " V");
      Charts.line(c, { series: [{ name: "current", x: M.pulse.t, y: M.pulse.j.map(v => v * 1000), markers: false }], xlabel: "Time (s)", ylabel: "Current density (mA/cm²)", height: 320 });
    }
    if (M.impedance) {
      const z = M.impedance, c = panel(host, "Impedance at " + f(z.v, 4) + " V (Nyquist)");
      Charts.line(c, { series: [{ name: "impedance", x: z.z_re, y: z.z_im.map(v => -v), markers: true }], xlabel: "Real part (Ω·cm²)", ylabel: "−Imaginary part (Ω·cm²)", height: 320 });
      const c2 = panel(host, "Capacitance against frequency");
      Charts.line(c2, { series: [{ name: "capacitance", x: z.f, y: z.capacitance.map(v => Math.abs(v)), markers: true }], xlabel: "Frequency (Hz)", ylabel: "|Im Y| / (2πf) (F/cm²)", xlog: true, ylog: true, height: 320 });
    }
  }
  function csv() {
    const r = P.result; if (!r) return;
    const L = ["# stabilised curve", "voltage_V,current_density_A_per_cm2"];
    r.stabilised.v.forEach((v, i) => L.push([v, r.stabilised.j[i]].join(",")));
    if (r.scans) ["forward", "reverse"].forEach(k => {
      L.push("", "# " + k + " scan at " + r.scans.rate + " V/s", "time_s,voltage_V,current_density_A_per_cm2");
      r.scans[k].v.forEach((v, i) => L.push([r.scans[k].t[i], v, r.scans[k].j[i]].join(",")));
    });
    if (r.series) {
      L.push("", "# stabilised curve at the terminals behind " + r.series.rs + " ohm cm2", "terminal_voltage_V,cell_voltage_V,current_density_A_per_cm2");
      r.series.stabilised.v.forEach((v, i) => L.push([v, r.series.stabilised.v_cell[i], r.series.stabilised.j[i]].join(",")));
      if (r.series.scans) ["forward", "reverse"].forEach(k => {
        L.push("", "# " + k + " scan at the terminals at " + r.series.scans.rate + " V/s", "time_s,terminal_voltage_V,cell_voltage_V,current_density_A_per_cm2");
        r.series.scans[k].v.forEach((v, i) => L.push([r.series.scans[k].t[i], v, r.series.scans[k].v_cell[i], r.series.scans[k].j[i]].join(",")));
      });
    }
    if (r.emission) {                                                  // Gate G55
      L.push("", "# emission shares", "position_nm,share_out_front,share_out_back");
      r.emission.z_nm.forEach((z, i) => L.push([z, r.emission.front[i], r.emission.back[i]].join(",")));
    }
    if (r.diffuse) {
      L.push("", "# reflectance for diffuse light", "wavelength_nm,reflectance");
      r.diffuse.lam.forEach((w, i) => L.push([w, r.diffuse.reflectance[i]].join(",")));
    }
    if (r.eqe) {
      L.push("", "# quantum efficiency at " + r.eqe.voltage + " V", "wavelength_nm,external_quantum_efficiency,absorptance_of_the_perovskite,collection");
      r.eqe.lam.forEach((w, i) => L.push([w, r.eqe.eqe[i], r.eqe.absorptance[i], r.eqe.collection[i]].join(",")));
    }
    if (r.losses) {                                                    // Gate G53
      L.push("", "# losses at rest (A/cm2; resistances ohm cm2); generation " + r.losses.generation, "point,voltage_V,terminal,radiative,etl_layer,htl_layer,rest,r_etl,r_htl");
      ["mpp", "voc"].forEach(k => { const x = r.losses[k]; if (x) L.push([k, x.v, x.j, x.radiative, x.skin_etl, x.skin_htl, x.rest, x.r_etl, x.r_htl].join(",")); });
    }
    const M = r.measurements || {};
    if (M.frozen) { L.push("", "# curve with frozen ions after preconditioning", "voltage_V,current_density_A_per_cm2"); M.frozen.v.forEach((v, i) => L.push([v, M.frozen.j[i]].join(","))); }
    if (M.step) { L.push("", "# voltage step", "time_s,voltage_V,current_density_A_per_cm2,mean_vacancy_density_over_N0"); M.step.t.forEach((t, i) => L.push([t, M.step.v[i], M.step.j[i], M.step.number[i]].join(","))); }
    if (M.photovoltage) { L.push("", "# photovoltage", "time_s,open_circuit_voltage_V"); M.photovoltage.t.forEach((t, i) => L.push([t, M.photovoltage.v[i]].join(","))); }
    if (M.pulse) { L.push("", "# light pulse", "time_s,current_density_A_per_cm2"); M.pulse.t.forEach((t, i) => L.push([t, M.pulse.j[i]].join(","))); }
    if (M.impedance) {
      const z = M.impedance;
      L.push("", "# impedance at " + z.v + " V", "frequency_Hz,Z_real_ohm_cm2,Z_imag_ohm_cm2,Y_real_S_per_cm2,Y_imag_S_per_cm2,capacitance_F_per_cm2");
      z.f.forEach((x, i) => L.push([x, z.z_re[i], z.z_im[i], z.y_re[i], z.y_im[i], z.capacitance[i]].join(",")));
    }
    [["in the dark at 0 V", r.equilibrium], ["at the stabilised maximum power point", r.mpp]].forEach(([name, d]) => {
      if (!d) return;
      const two = !!d.ions2;
      L.push("", "# densities " + name, "position_nm,electrons_per_cm3,holes_per_cm3,vacancies_per_cm3" + (two ? ",second_species_per_cm3" : ""));
      d.x.forEach((x, i) => L.push([x, d.n[i], d.p[i], d.vacancies[i]].concat(two ? [d.ions2[i]] : []).join(",")));
    });
    A.download(A.safeName() + "_perovskite.csv", L.join("\n") + "\n", "text/csv");
  }

  // ------------------------------------------------------------------ wiring
  function reset() { P.result = null; $("pk-results").hidden = true; $("pk-empty").hidden = false; $("pk-csv").disabled = true; $("pk-steps").innerHTML = ""; $("pk-error").innerHTML = ""; }
  function rebuild() { if (!A.case || !A.info) return; ensure(); build(); markStale(); }
  A.on("ready", () => {
    $("pk-run").addEventListener("click", run); $("pk-cancel").addEventListener("click", cancel);
    $("pk-script").addEventListener("click", script); $("pk-csv").addEventListener("click", csv);
    rebuild();
  });
  A.on("case", () => { reset(); rebuild(); });
  A.on("reset", reset);
  A.on("tab", name => { if (name === "perovskite") { check(); sketch(); if (P.result) draw(); } });
  A.on("theme", () => { sketch(); if (P.result) draw(); });
  P.ensure = ensure;
})();

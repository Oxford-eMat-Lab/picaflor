/* The optical model and the light shape (Optics tab), the bulk defects and the bulk lifetime table (Bulk tab).
   The settings live in App.case.optics_model, App.case.light_shape, App.case.defects and in two entries of App.case.physics.
   Every chart is drawn from numbers the server computed (or, for the lifetime table, from the table itself). */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const E = Charts.el;
  const clone = o => JSON.parse(JSON.stringify(o));
  const fx = (v, n) => (v == null || !isFinite(v) ? "–" : Number(v).toFixed(n));
  const sci = v => (v == null || !isFinite(v) ? "–" : Number(v).toExponential(3));
  const merge = (base, over) => {                        // the values of over on top of base, key by key
    if (over === undefined || over === null) return base;
    if (Array.isArray(base) || typeof base !== "object" || base === null) return over;
    if (typeof over !== "object" || Array.isArray(over)) return over;
    const o = Object.assign({}, base);
    Object.keys(over).forEach(k => { o[k] = k in base ? merge(base[k], over[k]) : over[k]; });
    return o;
  };

  // ------------------------------------------------------------------ a case from before these settings existed
  A.fillDefaults = function (c) {
    const d = A.info.features.defaults;
    ["optics_model", "light_shape", "defects"].forEach(k => { c[k] = merge(clone(d[k]), c[k]); });
    if (c.optics_model.profile && !(c.__profile_set) && c.device) {
      const t = c.optics_model.profile.table;
      if (t.length === 2 && t[0][0] === 0 && !(c.optics_model.profile.x_um || []).length) t[1][0] = +c.device.height_um || t[1][0];
    }
    c.physics = c.physics || {};
    if (c.physics.bulk_tau_table === undefined) c.physics.bulk_tau_table = [];
    if (c.physics.bulk_tau_kind === undefined) c.physics.bulk_tau_kind = "total";
    return c;
  };

  // ------------------------------------------------------------------ small builders
  const title = (host, text, grey) => {
    const h = document.createElement("h3"); h.textContent = text; host.appendChild(h);
    if (grey) { const p = document.createElement("p"); p.className = "hint"; p.textContent = grey; host.appendChild(p); }
  };
  const sub = (host, text, grey) => {
    const h = document.createElement("h4"); h.textContent = text; host.appendChild(h);
    if (grey) { const p = document.createElement("p"); p.className = "hint"; p.textContent = grey; host.appendChild(p); }
  };
  const fieldsBox = host => { const g = document.createElement("div"); g.className = "fields"; host.appendChild(g); return g; };
  const num = (g, label, path, unit, help, opts) => A.field(g, label, A.numInput(path, opts), unit, help);
  const select = (g, label, path, options, names, help) => A.field(g, label, A.selectInput(path, options, names), "", help);
  const rows = (g, label, path, unit, help, nrows) => {
    const ta = A.rowsInput(path, { unit }); ta.rows = nrows || 4;
    return A.field(g, label, ta, "", help + " One line per point: " + unit + ".");
  };
  const note = (host, text, cls) => { const n = document.createElement("div"); n.className = "note " + (cls || "info"); n.textContent = text; host.appendChild(n); return n; };
  const button = (host, text, help, fn) => {
    const b = document.createElement("button"); b.className = "btn"; b.textContent = text; b.dataset.help = help;
    b.addEventListener("click", fn); host.appendChild(b); return b;
  };
  const is3 = () => A.case && A.case.dimension === "3D";

  // ------------------------------------------------------------------ optical model
  const MODEL_NAMES = ["PC3D optics", "Text-Z", "Generation profile (typed table)"];
  const Z_NAMES = ["Green 2002 (index n)", "4n² (index n)", "McIntosh (three numbers)", "Table of Z against α", "Extended Basore (reflectances)"];

  function buildOptical() {
    const host = $("optical-model"); if (!host || !A.case) return;
    host.innerHTML = "";
    title(host, "Optical model",
      "Where the generation of the front light comes from. PC3D optics trace the light through the surface properties of the columns below. Text-Z replaces them with an external transmission and a path-length enhancement Z that depend on the wavelength. A generation profile replaces the optics with a table of generation against depth that you type. Text-Z and a profile light the front face only; the quantum efficiency needs the PC3D optics or Text-Z with the wavelengths kept.");
    const g = fieldsBox(host);
    select(g, "Optical model", "optics_model.mode", ["pc3d", "textz", "profile"], MODEL_NAMES, "PC3D optics: the default. Text-Z: lumped optics after Fell et al. (the transmission into the wafer and the path-length enhancement Z). Generation profile: the generation in cm⁻³ s⁻¹ at each depth (and each position across the cell, if you give positions), typed as a table. With either of the last two the rear light and the monochromatic light are not used.");
    const m = A.case.optics_model;
    if (m.mode === "textz") buildTextZ(host, m.textz);
    if (m.mode === "profile") buildProfile(host, m.profile);
    if (m.mode !== "pc3d") {
      const g2 = document.createElement("div"); g2.id = "gen-info"; g2.className = "hint"; host.appendChild(g2);
      const c1 = document.createElement("div"); c1.id = "chart-gen"; c1.className = "chart"; host.appendChild(c1);
      if (m.mode === "textz") { const c2 = document.createElement("div"); c2.id = "chart-az"; c2.className = "chart"; host.appendChild(c2); const c3 = document.createElement("div"); c3.id = "chart-zl"; c3.className = "chart"; host.appendChild(c3); }
      const er = document.createElement("div"); er.id = "optics-error"; host.appendChild(er);
    }
  }

  function buildTextZ(host, t) {
    sub(host, "Text-Z", "The light that enters the wafer is the incident spectrum times T_ext(λ); the fraction absorbed is 1 − exp(−α Z W), with Z the path-length enhancement; the first pass runs at the bulk angle and the rest of the absorption is spread evenly over the thickness. The values below are illustrative; use the numbers of your own cell.");
    const g = fieldsBox(host);
    num(g, "External transmission", "optics_model.textz.t_ext", "", "The share of the incident light that enters the wafer (0 to 1), the same at every wavelength. A table below overrides it.");
    rows(g, "Transmission against wavelength", "optics_model.textz.t_ext_table", "λ nm, T_ext (0 to 1)", "Leave empty to use the single number above. Wavelengths must increase; the value is held constant beyond the ends.", 3);
    select(g, "Path-length enhancement Z", "optics_model.textz.model", ["green", "4n2", "mcintosh", "user", "basore"], Z_NAMES, "How far the light travels in the wafer compared with one pass at normal incidence. Green 2002 and 4n² need the refractive index; McIntosh needs three numbers; a table gives Z against the absorption coefficient; the extended Basore model needs the reflectances of both faces.");
    const model = t.model;
    if (model === "green" || model === "4n2") {
      num(g, "Refractive index n", "optics_model.textz.n", "", "Refractive index of silicon, the same at every wavelength. A table below overrides it. About 3.5 in the near infrared.");
      rows(g, "Index against wavelength", "optics_model.textz.n_table", "λ nm, n", "Leave empty to use the single number above.", 3);
    }
    if (model === "user") rows(g, "Z against absorption", "optics_model.textz.z_table", "α cm⁻¹, Z", "Z at a few absorption coefficients; between lines Z follows a straight line in ln α. At least two lines, increasing α.", 4);
    if (model === "mcintosh") {
      num(g, "Z at weak absorption (Z0)", "optics_model.textz.z0", "", "Path-length enhancement for weakly absorbed light, such as 4n² for a textured cell.");
      num(g, "Z at strong absorption (Z∞)", "optics_model.textz.zinf", "", "Path-length enhancement for strongly absorbed light: the light that is absorbed on its first pass.");
      num(g, "Transition (Zp)", "optics_model.textz.zp", "", "How fast Z goes from Z0 to Z∞ as the absorption grows.");
    }
    if (model === "basore") {
      const b = "optics_model.textz.basore.";
      num(g, "Front reflectance, first pass", b + "rf1", "", "Reflectance of the front face seen by the light on its first return (0 to 1).");
      num(g, "Front reflectance, later passes", b + "rfn", "", "Reflectance of the front face for the light that has been reflected inside before (0 to 1).");
      num(g, "Rear reflectance, first pass", b + "rb1", "", "Reflectance of the rear face for the first arrival (0 to 1).");
      num(g, "Rear reflectance, later passes", b + "rbn", "", "Reflectance of the rear face for later arrivals (0 to 1).");
      select(g, "Rear scatters", b + "rear", ["diffuse", "specular"], ["Diffusely", "Specularly"], "Whether the rear face turns the light into a diffuse (Lambertian) stream or reflects it specularly.");
      select(g, "Front scatters", b + "front", ["diffuse", "specular"], ["Diffusely", "Specularly"], "Whether the front face turns the light that returns to it into a diffuse stream or reflects it specularly.");
    }
    num(g, "Angle of the first pass", "optics_model.textz.theta1_deg", "°", "Angle of the first pass in the wafer from the normal, 0 for a planar front face and up to about 41° for a textured one (from 0 to under 90).");
    const sp = A.checkbox("optics_model.textz.spectral", "Keep the wavelengths (for the quantum efficiency)");
    sp.id = "textz-spectral";
    sp.dataset.help = "Off: the light is one depth profile summed over the spectrum, which is enough for the I–V curves. On: the optics keep each wavelength, so the quantum efficiency can be calculated (from the front side); the I–V results are the same.";
    g.appendChild(sp);
    const bar = document.createElement("div"); bar.className = "btnrow"; host.appendChild(bar);
    button(bar, "Example values", "Fills in illustrative values: a transmission of 0.95, Green's model and n = 3.6. They are typical orders of magnitude chosen for this example, not taken from a reference.", () => {
      Object.assign(A.case.optics_model.textz, clone(A.info.features.defaults.optics_model.textz)); buildOptical(); A.changed();
    });
  }

  function buildProfile(host, p) {
    sub(host, "Generation profile", "The generation at each depth below the front surface (and, if you give lateral positions, at each position across the cell). The generation is used as typed for the front light: the front illumination factor of this tab does not scale it. The depths must start at 0 and reach the wafer thickness.");
    const g = fieldsBox(host);
    A.field(g, "Positions across the cell", A.listInput("optics_model.profile.x_um", { unit: "µm" }), "µm", "Leave empty for a profile of depth only (the same at every position). Otherwise give the lateral positions in µm, increasing from 0 to the cell width; each line of the table then holds the depth followed by one generation for each position.");
    rows(g, "Generation table", "optics_model.profile.table", (p.x_um || []).length ? "depth µm, G at each position cm⁻³ s⁻¹" : "depth µm, G cm⁻³ s⁻¹", "Depths from the front surface, increasing from 0 to the thickness; generation in carriers per cm³ and second.", 8);
    select(g, "Projection", "optics_model.profile.projection", ["spectral", "linear"], ["Spectral (exact for steep profiles)", "Linear (sampled at the nodes)"], "How the table is put on the solver's nodes. Spectral projects the profile onto the cosine basis the solver uses, so that a steep profile near the surface is represented well; linear interpolates it at the node depths.");
    const cw = A.checkbox("optics_model.profile.conserve", "Keep the total generation of the table"); g.appendChild(cw);
    cw.dataset.help = "On: the node values are scaled so that the total generation equals the integral of the table. Off: the interpolated values are used as they are.";
    const bar = document.createElement("div"); bar.className = "btnrow"; host.appendChild(bar);
    button(bar, "Example values", "Fills in an exponential profile for a single wavelength of strong absorption (absorption coefficient 100 cm⁻¹), over the thickness of the wafer. The numbers are illustrative, not taken from a reference.", () => {
      const H = +A.case.device.height_um, a = 100, g0 = 2e19, zs = [0, 2, 5, 10, 20, 40, 70, 100, 150].filter(z => z < H).concat([H]);
      A.case.optics_model.profile.x_um = []; A.case.optics_model.profile.table = zs.map(z => [z, +(g0 * Math.exp(-a * z * 1e-4)).toPrecision(5)]);
      buildOptical(); A.changed();
    });
  }

  // charts of the optical model (the numbers come from the server)
  async function drawOptical() {
    const info = $("gen-info"); if (!info || !A.case) return;
    const seq = ++drawOptical.seq;
    let r;
    try { r = await A.postJSON("/api/optics/preview", { case: A.case }); } catch (e) { return; }
    if (seq !== drawOptical.seq || !$("gen-info")) return;
    const er = $("optics-error"); er.innerHTML = "";
    if (r.error) { note(er, r.error, "warn"); info.textContent = ""; ["chart-gen", "chart-az", "chart-zl"].forEach(i => { if ($(i)) $(i).innerHTML = ""; }); return; }
    A.optics = r;
    info.textContent = "Generation current " + fx(r.j_g * 1000, 3) + " mA/cm² (the charge times the integral of the generation over the thickness" + (r.two_d ? ", averaged across the cell" : "") + "). The illumination power used for efficiencies is that of the spectrum above times the front illumination.";
    info.dataset.jg = r.j_g; info.dataset.integral = r.integral;
    const logy = r.mode === "textz" && r.g.every(v => v > 0);          // the light of Text-Z falls over several decades
    Charts.line($("chart-gen"), { series: [{ name: "generation", x: r.z_um, y: r.g, markers: r.z_um.length <= 40 }], xlabel: "Depth below the front surface (µm)", ylabel: "Generation (cm⁻³ s⁻¹)" + (r.two_d ? ", mean across the cell" : ""), ylog: logy, height: 280, xtight: true, ylim: logy ? undefined : [0, Math.max.apply(null, r.g) * 1.05], title: "Generation against depth" });
    if (r.mode === "textz" && $("chart-az")) {
      Charts.line($("chart-az"), { series: [{ name: "transmitted and absorbed", x: r.lam_nm, y: r.absorbed, markers: false }], xlabel: "Wavelength (nm)", ylabel: "T_ext × (1 − exp(−α Z W))", height: 240, xtight: true, ylim: [0, 1.02], title: "Share of the incident photons that is absorbed" });
      Charts.line($("chart-zl"), { series: [{ name: "Z", x: r.lam_nm, y: r.z, markers: false }], xlabel: "Wavelength (nm)", ylabel: "Path-length enhancement Z", ylog: true, height: 240, xtight: true, title: "Path-length enhancement against wavelength" });
    }
  }
  drawOptical.seq = 0;

  // ------------------------------------------------------------------ light shape
  function buildShape() {
    const host = $("light-shape"); if (!host || !A.case) return;
    host.innerHTML = "";
    title(host, "Shape of the light",
      "How the light is spread over each face. Uniform is the default. A spot or a line makes the light vary across the cell; the intensity of the Optics tab above is the value at the peak, so the power that arrives is that intensity times the average of the map. A spot and a line along the side or the diagonal need the 3D cell (Geometry tab); a line along the face varies with x and also works in 2D.");
    ["front", "rear"].forEach(side => {
      const d = A.case.light_shape[side], p = "light_shape." + side + ".";
      const box = document.createElement("div"); box.className = "subpanel"; host.appendChild(box);
      sub(box, side === "front" ? "Front face" : "Rear face");
      const g = fieldsBox(box);
      select(g, "Shape", p + "shape", ["Uniform", "Point", "Line"], ["Uniform", "Spot (Gaussian)", "Line"], "Uniform: the same light everywhere. Spot: a Gaussian spot, or a buried point source if the depth is above 0. Line: a Gaussian or box-shaped line.");
      if (d.shape === "Point") {
        num(g, "Spot position along x", p + "point_x", "% of W", "Centre of the spot, from x = 0, as a percentage of the cell width.");
        num(g, "Spot position along y", p + "point_y", "% of L", "Centre of the spot as a percentage of the cell length, counted from the far end y = L (so 100 is at y = 0).");
        num(g, "Spot diameter", p + "point_diameter", "mm", "Diameter at which the intensity has fallen to 1/e of the peak.");
        num(g, "Depth of the source", p + "point_z", "% of H", "0: the spot is on the surface of this face. Above 0: a point source buried in the wafer at this depth (a laser focused inside, for example); the surface is then dark.");
      }
      if (d.shape === "Line") {
        select(g, "Line runs", p + "line_direction", ["Face", "Side", "Diagonal"], ["Along y, across the cell width (varies in x)", "Along x (varies in y)", "Along the diagonal"], "Along y: the line is at a position in x. Along x: it is at a position in y. The diagonal runs corner to corner.");
        select(g, "Profile across the line", p + "line_shape", ["Gaussian", "Box"], ["Gaussian", "Box (top hat)"], "Gaussian: the intensity falls to 1/e at the width given. Box: full intensity inside the width, none outside.");
        num(g, "Line position", p + "line_peak", "% of W or L", "Position of the line centre: a percentage of the width for a line along y, of the length (from y = L) for a line along x.");
        num(g, "Line width", p + "line_width", "mm", "Gaussian: the width at which the intensity has fallen to 1/e. Box: the full width.");
      }
      const mp = document.createElement("div"); mp.id = "shape-map-" + side; mp.className = "chart"; box.appendChild(mp);
    });
    const er = document.createElement("div"); er.id = "shape-error"; host.appendChild(er);
  }

  async function drawShape() {
    if (!$("light-shape") || !A.case) return;
    const seq = ++drawShape.seq;
    let r;
    try { r = await A.postJSON("/api/shape/preview", { case: A.case }); } catch (e) { return; }
    if (seq !== drawShape.seq) return;
    A.shapes = r;
    const er = $("shape-error"); if (er) er.innerHTML = "";
    if (r.error) { if (er) note(er, r.error, "warn"); ["front", "rear"].forEach(s => { if ($("shape-map-" + s)) $("shape-map-" + s).innerHTML = ""; }); drawDefectView(); return; }
    ["front", "rear"].forEach(side => {
      const host = $("shape-map-" + side), m = r.maps[side]; if (!host) return;
      if (m.shape === "Uniform") { host.innerHTML = ""; const t = document.createElement("p"); t.className = "hint"; t.textContent = "Uniform light: nothing to draw."; host.appendChild(t); return; }
      const xs = Array.from({ length: r.nx }, (_, i) => r.width_mm * i / (r.nx - 1)), ys = Array.from({ length: r.ny }, (_, j) => r.length_mm * j / (r.ny - 1));
      host.style.width = Math.round(Math.min((host.parentNode.clientWidth || 700), Math.max(380, 152 + 260 * r.width_mm / r.length_mm))) + "px";   // wide enough to draw the face to scale
      Charts.heatmap(host, { values: m.map, x: xs, z: ys, zscale: 1, clim: [0, 1], xlabel: "x (mm)", zlabel: "y (mm)", clabel: "Relative intensity" });
      const cap = document.createElement("p"); cap.className = "hint";
      cap.textContent = (m.buried ? "A buried point source: the surface is dark. " : "") + (m.lit ? "" : "This face has no light (its illumination is 0). ") + "Average of the map " + fx(m.average, 4) + ": the power that arrives is that share of the power of a uniform face.";
      cap.dataset.average = m.average; host.appendChild(cap);
    });
    drawDefectView();
  }
  drawShape.seq = 0;

  // ------------------------------------------------------------------ defects
  const ROLES = {
    point: "The defect is at the point x, y, z.",
    line: { Side: ["Length of the line from x = 0 (% of W)", "Position along y (% of L, from y = L)", "Position in depth (% of H)"],
            Face: ["Position along x (% of W)", "Length of the line from y = L (% of L)", "Position in depth (% of H)"],
            Top: ["Position along x (% of W)", "Position along y (% of L, from y = L)", "Depth of the line from the front (% of H)"] },
    plane: { Side: ["Position along x (% of W)", "Extent along y from y = L (% of L)", "Extent in depth (% of H)"],
             Face: ["Extent along x from x = 0 (% of W)", "Position along y (% of L, from y = L)", "Extent in depth (% of H)"],
             Top: ["Extent along x from x = 0 (% of W)", "Extent along y from y = L (% of L)", "Position in depth (% of H)"] },
  };
  const KINDS = [["point", "Point defect", "A single recombination centre in the bulk: a precipitate or a small cluster. Needs the 3D cell."],
                 ["line", "Line defect", "A recombination line in the bulk: a dislocation or a grain boundary seen edge-on. A line along y from edge to edge also works in 2D."],
                 ["plane", "Plane defect", "A recombination plane in the bulk: a grain boundary or a crack. A plane across the cell length also works in 2D."]];

  function buildDefects() {
    const host = $("bulk-defects"); if (!host || !A.case) return;
    host.innerHTML = "";
    title(host, "Bulk defects",
      "Local recombination in the bulk, each a diode with its own saturation current and ideality factor, placed at a position that is a percentage of the width, the length and the thickness. The cell length is set in the Geometry tab. A point defect, or a line or plane that does not run across the whole cell length, needs the 3D cell. A very strong defect pins the carrier density where it sits, and the open-circuit solve may then fail to converge (the open-circuit voltage is not found): use a smaller saturation current.");
    KINDS.forEach(([k, name, grey]) => {
      const d = A.case.defects[k], p = "defects." + k + ".";
      const box = document.createElement("div"); box.className = "subpanel"; host.appendChild(box);
      sub(box, name, grey);
      const ck = A.checkbox(p + "on", "Include this defect"); ck.dataset.help = "Switch the defect on to solve with it."; box.appendChild(ck);
      const g = fieldsBox(box);
      const lab = k === "point" ? ["Position along x (% of W)", "Position along y (% of L, from y = L)", "Position in depth (% of H)"] : ROLES[k][d.direction];
      if (k !== "point") select(g, k === "line" ? "Line runs" : "Plane faces", p + "direction", ["Side", "Face", "Top"],
        k === "line" ? ["Along x", "Along y", "Along z (through the thickness)"] : ["Across x (normal along x)", "Across y (normal along y)", "Across z (parallel to the faces)"],
        k === "line" ? "The axis the line runs along." : "The direction normal to the plane. The numbers below say where it is and how far it reaches.");
      num(g, lab[0], p + "x", "%", "Where the defect is, or how far it reaches, along x (0 to 100).");
      num(g, lab[1], p + "y", "%", "Where the defect is, or how far it reaches, along y, counted from the far end y = L (0 to 100).");
      num(g, lab[2], p + "z", "%", "Where the defect is, or how far it reaches, in depth from the front surface (0 to 100).");
      num(g, "Saturation current", p + "io", k === "point" ? "A" : (k === "line" ? "A/cm" : "A/cm²"), "Saturation current of the defect's diode: in A for a point, per length of line in A/cm, per area of plane in A/cm². Larger is more recombination.");
      num(g, "Ideality factor", p + "n", "", "Ideality factor of the defect's diode, from 0.5 to 4. 1: recombination as in the neutral bulk, 2: as in a space-charge region.");
    });
    const bar = document.createElement("div"); bar.className = "btnrow"; host.appendChild(bar);
    button(bar, "Example values", "Fills in illustrative positions, saturation currents and ideality factors for the three defects (they stay off or on as they are). The numbers are typical orders of magnitude chosen for this example, not taken from a reference.", () => {
      const dflt = clone(A.info.features.defaults.defects);
      KINDS.forEach(([k]) => { const on = A.case.defects[k].on; A.case.defects[k] = Object.assign(dflt[k], { on }); });
      buildDefects(); A.changed();
    });
    const c = document.createElement("div"); c.id = "defect-view"; c.className = "chart"; host.appendChild(c);
    drawDefectView();
  }

  /* The cell seen from above: the frame is W by L; the defects are drawn where the inputs put them. y runs down from y = 0 to y = L, as
     in the maps of the light. Every mark carries its kind and its position in mm. */
  function drawDefectView() {
    const host = $("defect-view"); if (!host || !A.case) return;
    host.innerHTML = "";
    const W = +A.case.device.width_mm, L = +A.case.device.length_mm, d = A.case.defects;
    if (!(W > 0 && L > 0)) return;
    const w = Math.max(320, Math.min(520, host.clientWidth || 420)), m = { l: 56, r: 20, t: 16, b: 44 }, iw = w - m.l - m.r, ih = Math.max(120, Math.min(300, iw * L / W)), h = m.t + ih + m.b;
    const svg = E("svg", { viewBox: `0 0 ${w} ${h}`, width: w, height: h, role: "img", "font-family": "Arial, Liberation Sans, sans-serif", "data-w-mm": W, "data-l-mm": L, "data-px0": m.l, "data-py0": m.t, "data-pw": iw, "data-ph": ih });
    const K = getComputedStyle(document.body).getPropertyValue("--chart-ink").trim() || "#000", bgc = getComputedStyle(document.body).getPropertyValue("--chart-bg").trim() || "#fff";
    svg.appendChild(E("rect", { x: 0, y: 0, width: w, height: h, fill: bgc }));
    svg.appendChild(E("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "none", stroke: K }));
    const X = pct => m.l + pct / 100 * iw, Y = pct => m.t + (1 - pct / 100) * ih;       // y in % counts from y = L, which is at the bottom
    [0, 0.5, 1].forEach(f => {
      svg.appendChild(E("text", { x: m.l + f * iw, y: m.t + ih + 16, "text-anchor": "middle", "font-size": 12, fill: K }, Charts.fmt(f * W)));
      svg.appendChild(E("text", { x: m.l - 8, y: m.t + f * ih + 4, "text-anchor": "end", "font-size": 12, fill: K }, Charts.fmt(f * L)));
    });
    svg.appendChild(E("text", { x: m.l + iw / 2, y: h - 8, "text-anchor": "middle", "font-size": 13, fill: K }, "x (mm)"));
    svg.appendChild(E("text", { transform: `translate(14 ${m.t + ih / 2}) rotate(-90)`, "text-anchor": "middle", "font-size": 13, fill: K }, "y (mm)"));
    const mk = (kind, attrs, el) => { el.setAttribute("data-defect", kind); Object.entries(attrs).forEach(([a, v]) => el.setAttribute("data-" + a, v)); svg.appendChild(el); };
    const col = { point: "#d62728", line: "#ff7f0e", plane: "#1f77b4" };
    const pt = d.point;
    if (pt.on) {
      const cx = X(+pt.x), cy = Y(+pt.y);
      mk("point", { "x-mm": +pt.x / 100 * W, "y-mm": (1 - +pt.y / 100) * L }, E("circle", { cx, cy, r: 5, fill: col.point, stroke: K, "stroke-width": 0.8 }));
    }
    const ln = d.line;
    if (ln.on) {
      const px = +ln.x, py = +ln.y;
      if (ln.direction === "Side") mk("line", { dir: "Side", "x0-mm": 0, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": (1 - py / 100) * L }, E("line", { x1: X(0), y1: Y(py), x2: X(px), y2: Y(py), stroke: col.line, "stroke-width": 3 }));
      else if (ln.direction === "Face") mk("line", { dir: "Face", "x0-mm": px / 100 * W, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": L }, E("line", { x1: X(px), y1: Y(py), x2: X(px), y2: Y(0), stroke: col.line, "stroke-width": 3 }));
      else mk("line", { dir: "Top", "x0-mm": px / 100 * W, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": (1 - py / 100) * L }, E("circle", { cx: X(px), cy: Y(py), r: 6, fill: "none", stroke: col.line, "stroke-width": 3 }));
    }
    const pl = d.plane;
    if (pl.on) {
      const px = +pl.x, py = +pl.y;
      if (pl.direction === "Side") mk("plane", { dir: "Side", "x0-mm": px / 100 * W, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": L }, E("line", { x1: X(px), y1: Y(py), x2: X(px), y2: Y(0), stroke: col.plane, "stroke-width": 5, opacity: 0.7 }));
      else if (pl.direction === "Face") mk("plane", { dir: "Face", "x0-mm": 0, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": (1 - py / 100) * L }, E("line", { x1: X(0), y1: Y(py), x2: X(px), y2: Y(py), stroke: col.plane, "stroke-width": 5, opacity: 0.7 }));
      else mk("plane", { dir: "Top", "x0-mm": 0, "x1-mm": px / 100 * W, "y0-mm": (1 - py / 100) * L, "y1-mm": L }, E("rect", { x: X(0), y: Y(py), width: X(px) - X(0), height: Y(0) - Y(py), fill: col.plane, opacity: 0.35, stroke: col.plane }));
    }
    host.appendChild(svg);
    const cap = document.createElement("p"); cap.className = "hint";
    cap.textContent = "The cell seen from above, with the defects that are switched on: a dot for the point, a thick line for the line (a ring when it runs through the thickness), a bar or a shaded area for the plane. The depth of each is in the table above.";
    host.appendChild(cap);
  }

  // ------------------------------------------------------------------ bulk lifetime table
  function buildTau() {
    const host = $("bulk-tau"); if (!host || !A.case) return;
    host.innerHTML = "";
    title(host, "Bulk lifetime table", "The table is typed in the Bulk extras above. The chart shows its points and the interpolation the solver uses between them: a straight line in a plot of ln τ against ln Δn, constant beyond the first and the last point.");
    const note1 = document.createElement("p"); note1.id = "tau-note"; note1.className = "hint"; host.appendChild(note1);
    const c = document.createElement("div"); c.id = "chart-tau"; c.className = "chart"; host.appendChild(c);
    drawTau();
  }
  function tauRows() {
    const t = A.case && A.case.physics && A.case.physics.bulk_tau_table;
    if (!Array.isArray(t)) return [];
    return t.filter(r => Array.isArray(r) && r.length === 2 && r.every(v => typeof v === "number" && isFinite(v)) && r[0] > 0 && r[1] > 0);
  }
  function drawTau() {
    const host = $("chart-tau"); if (!host) return;
    const rows = tauRows(), nt = $("tau-note");
    if (!rows.length) { host.innerHTML = ""; if (nt) nt.textContent = "No table: the bulk recombination comes from the lifetimes, the Auger coefficient and the models of the Bulk tab."; return; }
    const kind = A.case.physics.bulk_tau_kind;
    if (nt) nt.textContent = kind === "extrinsic" ? "The table's recombination is added to that of the models and lifetimes of the Bulk tab." : "The table replaces the Shockley-Read-Hall, Auger and radiative recombination of the wafer; the surfaces and contacts are not changed.";
    const pts = rows.slice().sort((a, b) => a[0] - b[0]), xs = [], ys = [];
    const lo = pts[0][0] / 10, hi = pts[pts.length - 1][0] * 10;
    const curve = [[lo, pts[0][1]]];
    pts.forEach((p, i) => {
      if (i > 0) { const q = pts[i - 1]; for (let k = 1; k < 12; k++) { const f = k / 12; curve.push([Math.exp(Math.log(q[0]) + f * (Math.log(p[0]) - Math.log(q[0]))), Math.exp(Math.log(q[1]) + f * (Math.log(p[1]) - Math.log(q[1])))]); } }
      curve.push(p);
    });
    curve.push([hi, pts[pts.length - 1][1]]);
    Charts.line(host, { series: [{ name: "interpolation", x: curve.map(r => r[0]), y: curve.map(r => r[1]), markers: false },
                                 { name: "table", x: pts.map(r => r[0]), y: pts.map(r => r[1]), markers: true, line: false }],
      xlabel: "Excess carrier density Δn (cm⁻³)", ylabel: "Lifetime τ (µs)", xlog: true, ylog: true, height: 280, title: "Bulk lifetime table" });
  }

  // ------------------------------------------------------------------ wiring
  let timer = null;
  function schedule() {
    clearTimeout(timer);
    timer = setTimeout(() => {
      if ($("gen-info") && $("tab-optics").classList.contains("active")) drawOptical();
      if ($("tab-optics").classList.contains("active") || $("tab-bulk").classList.contains("active")) drawShape();
      drawTau();
    }, 300);
  }
  function eqeNote() {                                   // the engine's sentence when it will refuse the quantum efficiency
    const card = $("cost-eqe") && $("cost-eqe").closest(".task"); if (!card) return;
    let n = $("eqe-note");
    if (!n) { n = document.createElement("div"); n.id = "eqe-note"; n.className = "note info"; card.appendChild(n); }
    const m = A.case && A.case.optics_model, sentences = (A.info.features || {}).eqe_sentences || {};
    let why = null;
    if (m && m.mode === "profile") why = sentences.profile;
    else if (m && m.mode === "textz" && !m.textz.spectral) why = sentences.textz_not_spectral;
    else if (m && m.mode === "textz" && A.case.tasks.eqe.side === "Rear") why = sentences.textz_rear;
    n.hidden = !why;
    n.textContent = why ? why + " The other tasks run." : "";
  }
  function buildAll() { buildOptical(); buildShape(); buildDefects(); buildTau(); eqeNote(); schedule(); }
  A.on("case", buildAll);
  A.on("changed", schedule);
  A.on("tab", name => { if (name === "optics" || name === "bulk") { drawOptical(); drawShape(); } if (name === "bulk") drawTau(); });
  A.on("select", p => {
    if (p === "optics_model.mode" || p === "optics_model.textz.model") { buildOptical(); drawOptical(); eqeNote(); }
    if (p === "optics_model.textz.spectral" || p === "tasks.eqe.side") eqeNote();
    if (/^light_shape\.(front|rear)\.(shape|line_direction)$/.test(p)) { buildShape(); drawShape(); }
    if (/^defects\.(line|plane)\.direction$/.test(p)) buildDefects();
    if (/^defects\.\w+\.on$/.test(p)) drawDefectView();
    if (p === "physics.bulk_tau_kind") drawTau();
  });
  A.on("resize", drawDefectView);
  A.drawDefectView = drawDefectView;
})();

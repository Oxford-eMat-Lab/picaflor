/* Coating n,k tab: the five-parameter model of picaflor-s, a table import that is fitted to it, and a template file. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const N = window.NK = { params: [1.9, 0.1, 5, 0, 0], name: "", fit: null, last: null };
  const LABELS = [["n2", "n at 2 eV", ""], ["dn_de", "dn/dE", "1/eV"], ["eg", "Absorption edge Eg", "eV"], ["k_band", "k, band-to-band", ""], ["k_fca", "k, free carrier", ""]];
  const HELPS = [
    "Refractive index at a photon energy of 2 eV (620 nm).", "Slope of the refractive index with photon energy; positive values give the usual rise of n towards the blue.",
    "Photon energy above which the material absorbs through the band gap. Use 0 for a material that does not.",
    "Strength of the band-to-band absorption above Eg, as an extinction coefficient.", "Strength of the absorption below Eg that grows with wavelength (free carriers, defects).",
  ];
  let timer = 0;

  function build() {
    const root = $("nk-root"); root.innerHTML = "";
    const lay = document.createElement("div"); lay.className = "nk-layout";
    const left = document.createElement("div"), right = document.createElement("div"); lay.appendChild(left); lay.appendChild(right);
    root.appendChild(lay);

    // material choice
    const h1 = document.createElement("h3"); h1.textContent = "Material"; left.appendChild(h1);
    const sel = document.createElement("select"); sel.id = "nk-material"; sel.dataset.help = "Materials of the picaflor-s coating lists and the materials you added."; left.appendChild(sel);
    const note = document.createElement("div"); note.id = "nk-note"; note.className = "hint"; left.appendChild(note);
    const h2 = document.createElement("h3"); h2.textContent = "Parameters"; left.appendChild(h2);
    const grid = document.createElement("div"); grid.className = "fields"; left.appendChild(grid);
    LABELS.forEach(([k, l, u], i) => {
      const w = document.createElement("label"); w.className = "field"; w.dataset.help = HELPS[i];
      const s = document.createElement("span"); s.className = "lab"; s.textContent = l; w.appendChild(s);
      const row = document.createElement("div"); row.className = "inp";
      const inp = document.createElement("input"); inp.type = "text"; inp.spellcheck = false; inp.dataset.nk = k; inp.value = A.plain(N.params[i]);
      inp.addEventListener("input", () => {
        const v = A.parse(inp.value.trim()); inp.classList.toggle("bad", isNaN(v));
        if (!isNaN(v)) { N.params[i] = v; $("nk-name").value = $("nk-name").value || ""; schedule(); }
      });
      row.appendChild(inp); if (u) { const un = document.createElement("span"); un.className = "unit"; un.textContent = u; row.appendChild(un); }
      w.appendChild(row); grid.appendChild(w);
    });
    const rng = document.createElement("div"); rng.className = "row";
    rng.innerHTML = "<label>Wavelength from <input id='nk-from' type='text' size='6' value='300'></label> <label>to <input id='nk-to' type='text' size='6' value='1200'></label> nm";
    rng.dataset.help = "Wavelength range of the plot, 250 to 2500 nm."; left.appendChild(rng);
    ["nk-from", "nk-to"].forEach(id => $(id).addEventListener("input", schedule));

    // use in picaflor-s
    const h3 = document.createElement("h3"); h3.textContent = "Use in picaflor-s"; left.appendChild(h3);
    const use = document.createElement("div"); use.className = "row";
    use.innerHTML = "<label>Name <input id='nk-name' type='text' size='22' placeholder='my coating'></label> <button class='btn' id='nk-use'>Add to the picaflor-s coating lists</button>";
    use.dataset.help = "Name the material and add it to the picaflor-s coating lists; it is then stored in the picaflor-s case."; left.appendChild(use);
    const msg = document.createElement("div"); msg.id = "nk-msg"; msg.className = "hint"; left.appendChild(msg);

    // import and template
    const h4 = document.createElement("h3"); h4.textContent = "Table of wavelength, n and k"; left.appendChild(h4);
    const p = document.createElement("p"); p.className = "hint";
    p.textContent = "A text file with one line per wavelength: wavelength in nm, n and k, separated by commas, semicolons, tabs or spaces. Lines starting with # and one header line are ignored; at least four lines, wavelengths between 250 and 2500 nm, n of at least 1, k of at least 0. A file with two columns is read as n with k = 0. The table is fitted to the five parameters above; the fit is shown against the data.";
    left.appendChild(p);
    const imp = document.createElement("div"); imp.className = "row";
    const file = document.createElement("input"); file.type = "file"; file.id = "nk-file"; file.accept = ".csv,.txt,.tsv,.dat";
    const tmpl = document.createElement("button"); tmpl.className = "btn"; tmpl.id = "nk-template"; tmpl.textContent = "Download a template (current material)";
    tmpl.dataset.help = "A table in exactly the format the import reads, filled with the n and k of the material shown now. Replace the numbers with your data.";
    imp.dataset.help = "Import a text table of wavelength, n and k, or download a template of the format."; imp.appendChild(file); imp.appendChild(tmpl); left.appendChild(imp);
    const ta = document.createElement("textarea"); ta.id = "nk-text"; ta.rows = 6; ta.placeholder = "or paste the table here"; ta.spellcheck = false; ta.style.width = "100%"; ta.dataset.help = "Paste a table of wavelength (nm), n and k here and press Fit."; left.appendChild(ta);
    const fitb = document.createElement("button"); fitb.className = "btn primary"; fitb.id = "nk-fit"; fitb.textContent = "Fit the table"; fitb.dataset.help = "Fit the five parameters to the table; the fit is drawn against the data."; left.appendChild(fitb);
    const fres = document.createElement("div"); fres.id = "nk-fitres"; left.appendChild(fres);

    // plot
    const panel = document.createElement("div"); panel.className = "panel";
    const hd = document.createElement("header"); hd.innerHTML = "<span>Refractive index and extinction coefficient</span>";
    const png = document.createElement("button"); png.className = "btn"; png.textContent = "PNG"; hd.appendChild(png);
    const csvb = document.createElement("button"); csvb.className = "btn"; csvb.id = "nk-csv"; csvb.textContent = "CSV"; csvb.title = "The plotted n and k as a table"; hd.appendChild(csvb);
    const chart = document.createElement("div"); chart.className = "chart"; chart.id = "nk-chart"; panel.appendChild(hd); panel.appendChild(chart); right.appendChild(panel);
    const err = document.createElement("div"); err.id = "nk-error"; right.appendChild(err);
    png.addEventListener("click", () => Charts.toPNG(chart, "coating_nk"));
    csvb.addEventListener("click", () => {
      const c = N.last; if (!c) return;
      const L = ["# " + (c.name || "material") + ": n2=" + c.params[0] + " dn_de=" + c.params[1] + " eg=" + c.params[2] + " k_band=" + c.params[3] + " k_fca=" + c.params[4], "wavelength_nm,n,k"];
      c.lam.forEach((l, i) => L.push([l, c.n[i], c.k[i]].join(",")));
      A.download("coating_nk.csv", L.join("\r\n") + "\r\n", "text/csv");
    });

    sel.addEventListener("change", () => choose(sel.value));
    $("nk-use").addEventListener("click", useIn);
    tmpl.addEventListener("click", template);
    fitb.addEventListener("click", doFit);
    file.addEventListener("change", async () => { const f = file.files[0]; if (!f) return; ta.value = await f.text(); file.value = ""; doFit(); });
    fillList();
  }

  function materials() {
    const base = (A.info && A.info.picaflor_s && A.info.picaflor_s.material_params) || {};
    const custom = (window.picaflor_s && picaflor_s.case && picaflor_s.case.custom_materials) || {};
    return { base, custom };
  }
  function fillList() {
    const sel = $("nk-material"); if (!sel) return;
    const { base, custom } = materials(), cur = sel.value;
    sel.innerHTML = "";
    const g1 = document.createElement("optgroup"); g1.label = "picaflor-s materials";
    Object.keys(base).forEach(n => { const o = document.createElement("option"); o.value = n; o.textContent = n; g1.appendChild(o); });
    sel.appendChild(g1);
    const cn = Object.keys(custom);
    if (cn.length) { const g2 = document.createElement("optgroup"); g2.label = "Your materials"; cn.forEach(n => { const o = document.createElement("option"); o.value = "custom:" + n; o.textContent = n; g2.appendChild(o); }); sel.appendChild(g2); }
    if (cur && [...sel.options].some(o => o.value === cur)) sel.value = cur;
    else { const first = Object.keys(base).find(n => /SiN/.test(n)) || Object.keys(base)[0]; sel.value = first; choose(first); }
  }
  function setParams(p) {
    N.params = p.slice();
    document.querySelectorAll("[data-nk]").forEach((inp, i) => { inp.value = A.plain(N.params[i]); inp.classList.remove("bad"); });
  }
  function choose(v) {
    const { base, custom } = materials();
    let p, note = "", name = v;
    if (v.startsWith("custom:")) { name = v.slice(7); p = custom[name]; note = "A material of your own, stored in the picaflor-s case."; }
    else { const m = base[v]; p = m.params; note = m.note + (m.sellmeier ? " The dashed line is the published Sellmeier curve for comparison." : ""); }
    N.name = name; setParams(p); $("nk-note").textContent = note; $("nk-name").value = v.startsWith("custom:") ? name : "";
    N.fit = null; $("nk-fitres").innerHTML = ""; schedule(true);
  }

  function schedule(now) { clearTimeout(timer); timer = setTimeout(draw, now ? 0 : 200); }
  async function draw() {
    const err = $("nk-error"); if (!err) return;
    err.innerHTML = "";
    const body = { params: N.params, name: N.name, lam_from: A.parse($("nk-from").value), lam_to: A.parse($("nk-to").value) };
    try {
      const c = (await A.api("POST", "/api/nk/curve", body)).json(); N.last = c;
      const ser = [{ name: "n", x: c.lam, y: c.n, markers: false }, { name: "k", x: c.lam, y: c.k, markers: false, axis: 2, color: "#d62728" }];
      if (c.sellmeier) ser.push({ name: "n, Sellmeier", x: c.sellmeier.lam, y: c.sellmeier.n, dash: true, markers: false });
      if (N.fit && N.fit.data) {
        ser.push({ name: "n, table", x: N.fit.data.lam, y: N.fit.data.n, markers: true, line: false });
        ser.push({ name: "k, table", x: N.fit.data.lam, y: N.fit.data.k, markers: true, line: false, axis: 2, color: "#d62728" });
      }
      Charts.line($("nk-chart"), { series: ser, xlabel: "Wavelength (nm)", ylabel: "Refractive index n", y2label: "Extinction coefficient k", y2lin: true, height: 360, xtight: true, legend: true, legendPos: "tr" });
    } catch (e) { const n = document.createElement("div"); n.className = "note err"; n.textContent = e.message; err.appendChild(n); }
  }

  async function template() {
    try {
      const r = await A.api("POST", "/api/nk/template", { params: N.params, name: N.name });
      A.download("coating_nk_template.csv", r.text, "text/csv");
      $("nk-msg").textContent = "Saved a template with the n and k of the material shown. Replace the numbers with your own data and import it again.";
    } catch (e) { $("nk-msg").textContent = e.message; }
  }
  async function doFit() {
    const out = $("nk-fitres"); out.innerHTML = "";
    try {
      const r = (await A.api("POST", "/api/nk/fit", { text: $("nk-text").value })).json();
      N.fit = { data: { lam: r.lam, n: r.n_data, k: r.k_data }, result: r };
      setParams(r.params); N.name = "fit of the table"; $("nk-note").textContent = "Fitted to your table.";
      const t = document.createElement("div"); t.className = "note info";
      t.textContent = "Fitted n at 2 eV " + Charts.fmt(r.params[0]) + ", dn/dE " + Charts.fmt(r.params[1]) + ", Eg " + Charts.fmt(r.params[2]) + " eV, k band " + Charts.fmt(r.params[3]) + ", k free carrier " + Charts.fmt(r.params[4]) + ". R.m.s. difference: n " + Charts.fmt(r.rms_n) + ", k " + Charts.fmt(r.rms_k) + ".";
      out.appendChild(t);
      (r.warnings || []).forEach(w => { const n = document.createElement("div"); n.className = "note warn"; n.textContent = w; out.appendChild(n); });
      $("nk-from").value = String(Math.floor(r.lam[0])); $("nk-to").value = String(Math.ceil(r.lam[r.lam.length - 1]));
      schedule(true);
    } catch (e) { const n = document.createElement("div"); n.className = "note err"; n.textContent = e.message; out.appendChild(n); }
  }
  function useIn() {
    const name = $("nk-name").value.trim(), msg = $("nk-msg");
    if (!name) { msg.textContent = "Give the material a name first."; return; }
    if (name.length > 60) { msg.textContent = "The name is too long (60 characters at most)."; return; }
    const { base } = materials();
    if (base[name] || /^\(none\)$/i.test(name)) { msg.textContent = "That name belongs to a picaflor-s material; choose another."; return; }
    if (N.params.some(x => !isFinite(x))) { msg.textContent = "Every parameter must be a number."; return; }
    picaflor_s.useMaterial(name, N.params.slice());
    fillList();
  }

  A.on("ready", () => { build(); });
  A.on("tab", n => { if (n === "nk") { fillList(); schedule(true); } });
  A.on("resize", () => { if ($("tab-nk") && $("tab-nk").classList.contains("active")) schedule(true); });
})();

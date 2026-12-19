/* The two-diode fit of the light I-V (Gate G15): the program fit with its options, re-run alone through /api/fit. */
(function () {
  "use strict";
  const A = window.App;
  const $ = id => document.getElementById(id);
  const fmt = Charts.fmt;
  const DEFAULTS = { weights: "relative", n2: 2, n2_free: false, n2_min: 1, n2_max: 2.5, rs_mode: "fit", rs: 0, gsh: true, v_min: null, v_max: null };
  const same = (a, b) => Object.keys(DEFAULTS).every(k => a[k] === b[k]);
  const isDefault = o => same(Object.assign({}, DEFAULTS, o || {}), DEFAULTS);
  const mA = x => x * 1000;
  A.fitOpts = A.fitOpts || null;                 // null: the defaults
  let state = null;                              // {li, res}

  const el = (tag, attrs, text) => { const e = document.createElement(tag); Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v)); if (text != null) e.textContent = text; return e; };
  const lab = (text, ctl, help) => { const l = el("label", { class: "inline", title: help }); l.appendChild(document.createTextNode(text + " ")); l.appendChild(ctl); return l; };
  const num = (id, help, w) => el("input", { type: "number", id, step: "any", title: help, style: "width:" + (w || "5.5em") });
  const sci = v => v == null || !isFinite(v) ? "–" : (v === 0 ? "0" : fmt(v));

  function temperatureOf(li) { return li.circuit && li.circuit.temperature != null ? li.circuit.temperature : (A.case && A.case.device && A.case.device.temperature_c != null ? A.case.device.temperature_c : 25); }

  function chartSeries(li, F) {
    const isc = li.isc, P = li.points, fc = F.curve, jf0 = Results.jAtZero(fc.v, fc.j), B = "#1f77b4", R = "#d62728";
    return [
      { name: "J, simulation", x: P.map(p => p[0]), y: P.map(p => mA(p[1])), color: B, markers: true, line: false },
      { name: "J, fit", x: fc.v, y: fc.j.map(mA), color: B },
      { name: "|Jsc − J|, simulation", x: P.map(p => p[0]), y: P.map(p => Math.abs(mA(isc - p[1]))), color: R, markers: true, line: false, axis: 2 },
      { name: "|Jsc − J|, fit", x: fc.v, y: fc.j.map(j => Math.abs(mA(jf0 - j))), color: R, dash: true, axis: 2 },
    ];
  }

  function render(g, li) {
    const c = Results.panel(g, "Two-diode fit of the light I–V (program fit)");
    const p = c.parentNode; p.classList.add("full"); p.id = "fit-panel";
    if (!state || state.li !== li) {
      state = { li, res: isDefault(A.fitOpts) ? li.fit_gui : null };
      if (!state.res) setTimeout(() => run(li, A.fitOpts, null), 0);
    }
    // ---- controls
    const ctl1 = el("div", { class: "axis-ctl", id: "fit-controls" }), ctl2 = el("div", { class: "axis-ctl" });
    const weights = el("select", { id: "fit-weights", title: "How the points count. Relative: every point by its error divided by the larger of |J| and 5 % of the largest |J|, so the points near open circuit count as much as those near short circuit. Unit: every point by its error in A/cm², as the PC3D fit does." });
    [["relative", "relative"], ["unit", "unit (absolute)"]].forEach(([v, t]) => weights.appendChild(el("option", { value: v }, t)));
    const n2 = num("fit-n2", "The ideality factor of the second diode, 1 to 3. The usual value, and the default, is 2 (recombination in the space-charge region).");
    const n2free = el("input", { type: "checkbox", id: "fit-n2free", title: "Let the fit choose n2 inside the range below. J01, J02 and n2 are strongly coupled: a free n2 often lands at 1.1 to 1.3 with a J01 of a few fA/cm², which fits the points but no longer means two diodes." });
    const n2min = num("fit-n2min", "Lowest n2 of the range, 1 to 3."), n2max = num("fit-n2max", "Highest n2 of the range, 1 to 3.");
    const range = el("span", { id: "fit-range" }); range.appendChild(lab("from", n2min, n2min.title)); range.appendChild(lab("to", n2max, n2max.title));
    const rsmode = el("select", { id: "fit-rsmode", title: "Fit the series resistance (search from 0 to 5 Ω·cm²) or hold it at a value you choose." });
    [["fit", "fitted"], ["fixed", "fixed at"]].forEach(([v, t]) => rsmode.appendChild(el("option", { value: v }, t)));
    const rs = num("fit-rs", "The series resistance to hold, in Ω·cm² (0 to 20). The device input is the series resistance outside the simulated cell; the fit also contains the resistance of the lateral transport in the simulation.");
    const gsh = el("input", { type: "checkbox", id: "fit-gsh", title: "Allow a shunt conductance (never negative). Untick to force it to zero." });
    const vmin = num("fit-vmin", "Lowest voltage used by the fit (blank: all points). At least 6 points must lie inside the window."), vmax = num("fit-vmax", "Highest voltage used by the fit (blank: all points).");
    const run_ = el("button", { class: "btn primary", id: "fit-run", title: "Fit these options to the I–V points of the result. The simulation is not run again." }, "Fit");
    const def_ = el("button", { class: "btn", id: "fit-defaults", title: "Back to the default options: relative weights, n2 = 2, series resistance fitted, shunt allowed, all points." }, "Defaults");
    const msg = el("span", { class: "hint", id: "fit-msg" });
    ctl1.appendChild(lab("Weights", weights, weights.title)); ctl1.appendChild(lab("n2", n2, n2.title)); ctl1.appendChild(lab("fit n2 freely", n2free, n2free.title)); ctl1.appendChild(range);
    ctl2.appendChild(lab("Rs", rsmode, rsmode.title)); ctl2.appendChild(rs); ctl2.appendChild(document.createTextNode(" Ω·cm²"));
    ctl2.appendChild(lab("Shunt allowed", gsh, gsh.title));
    ctl2.appendChild(lab("Voltage window from", vmin, vmin.title)); ctl2.appendChild(lab("to", vmax, vmax.title)); ctl2.appendChild(document.createTextNode(" V"));
    ctl2.appendChild(run_); ctl2.appendChild(def_); ctl2.appendChild(msg);
    p.insertBefore(ctl1, c); p.insertBefore(ctl2, c);

    const setControls = o => {
      o = Object.assign({}, DEFAULTS, o || {});
      weights.value = o.weights; n2.value = o.n2; n2free.checked = !!o.n2_free; n2min.value = o.n2_min; n2max.value = o.n2_max;
      rsmode.value = o.rs_mode; rs.value = o.rs; gsh.checked = !!o.gsh; vmin.value = o.v_min == null ? "" : o.v_min; vmax.value = o.v_max == null ? "" : o.v_max;
      sync();
    };
    const sync = () => { range.hidden = !n2free.checked; n2.disabled = n2free.checked; rs.hidden = rsmode.value !== "fit" ? false : true; };
    const read = () => ({
      weights: weights.value, n2: n2.value === "" ? null : Number(n2.value), n2_free: n2free.checked, n2_min: n2min.value === "" ? null : Number(n2min.value),
      n2_max: n2max.value === "" ? null : Number(n2max.value), rs_mode: rsmode.value, rs: rs.value === "" ? null : Number(rs.value), gsh: gsh.checked,
      v_min: vmin.value === "" ? null : Number(vmin.value), v_max: vmax.value === "" ? null : Number(vmax.value),
    });
    n2free.addEventListener("change", sync); rsmode.addEventListener("change", sync);
    setControls(A.fitOpts);
    run_.addEventListener("click", () => run(li, read(), msg));
    def_.addEventListener("click", () => { A.fitOpts = null; setControls(null); msg.textContent = ""; state = { li, res: li.fit_gui }; run(li, null, msg, true); });

    // ---- results
    const body = el("div", { id: "fit-body" }); p.appendChild(body);
    const F = state.res;
    if (!F) { body.appendChild(el("div", { class: "hint", id: "fit-wait" }, "Fitting with the options set before …")); return; }
    drawBody(c, p, body, li, F);
  }

  function drawBody(c, p, body, li, F) {
    const isc = li.isc, P = li.points, hi = mA(isc), fc = F.curve;
    const dj = P.map(q => Math.abs(mA(isc - q[1]))), FLOOR = 1e-6;
    const drawn = dj.filter(v => v >= FLOOR), lost = dj.length - drawn.length;
    const jf0 = Results.jAtZero(fc.v, fc.j), lo = Math.min(...drawn, ...fc.j.map(j => Math.abs(mA(jf0 - j))).filter(v => v >= FLOOR));
    const y2 = [Math.pow(10, Math.floor(Math.log10(isFinite(lo) ? lo : hi * 1e-5))), Math.pow(10, Math.ceil(Math.log10(hi)))];
    Results.line(c, { series: chartSeries(li, F), xlabel: "Voltage (V)", ylabel: "Current density J (mA/cm²)", y2label: "|Jsc − J| (mA/cm², log)",
      xlim: [0, fc.v[fc.v.length - 1]], ylim: [-0.12 * hi, 1.12 * hi], y2lim: y2, height: 340, legend: true, legendPos: "bl" });
    const old = p.querySelector("#fit-extra"); if (old) old.remove();
    const ex = el("div", { id: "fit-extra" }); p.appendChild(ex);
    const cnt = el("div", { class: "hint", id: "fit-count" });
    cnt.dataset.total = P.length; cnt.dataset.drawn = drawn.length; cnt.dataset.lost = lost;
    cnt.textContent = drawn.length + " of " + P.length + " simulated points drawn on the right axis" + (lost ? "; " + lost + " with |Jsc − J| below 1e-6 mA/cm² (the voltage points close to V = 0, where J equals Jsc) cannot be shown on a logarithmic axis." : ".");
    ex.appendChild(cnt);
    ex.appendChild(el("div", { class: "hint" }, "Points: the simulated light I–V. Lines: the two-diode model with the fitted parameters of the table. Right axis: |Jsc − J|, where Jsc is the current of the same curve at V = 0 (the simulation for the points, the fit for its own line)."));
    // relative error of every point used
    const c2 = el("div", { class: "chart", id: "fit-rel-chart" }); ex.appendChild(c2);
    const R = F.residuals, zero = [{ name: "", x: [Math.min.apply(null, R.v), Math.max.apply(null, R.v)], y: [0, 0], color: "#7f7f7f", dash: true, width: 1.2 }];
    Results.line(c2, { series: [{ name: "Relative error of the fit (%)", x: R.v, y: R.rel.map(r => r * 100), markers: true, line: false, color: "#d62728" }].concat(zero),
      xlabel: "Voltage (V)", ylabel: "Fit − simulation, relative (%)", height: 240, legend: false, regAppend: true });
    // table
    const tbl = el("table", { class: "grid", id: "fit-table" });
    const row = (cls, cells) => { const tr = el("tr"); cells.forEach((t, i) => { const td = el(i === 0 ? "th" : "td", i === 0 ? { class: "rowh" } : { class: "n" }); td.textContent = t; tr.appendChild(td); }); tbl.appendChild(tr); return tr; };
    const th = el("tr"); ["Parameter", "Value", "± standard error", "Unit"].forEach(t => th.appendChild(el("th", {}, t))); tbl.appendChild(th);
    const o = F.options, se = F.se;
    row("p", ["Photocurrent JL", fmt(mA(F.jl)), se.jl == null ? "–" : fmt(mA(se.jl)), "mA/cm²"]);
    row("p", ["J01 (first diode, n = 1)", fmt(F.j01 * 1e15), se.j01 == null ? "–" : fmt(se.j01 * 1e15), "fA/cm²"]);
    row("p", ["J02 (second diode)", fmt(F.j02 * 1e9), se.j02 == null ? "–" : fmt(se.j02 * 1e9), "nA/cm²"]);
    row("p", ["n2 (" + (o.n2_free ? "fitted" : "fixed") + ")", fmt(F.n2), "", ""]);
    row("p", ["Series resistance Rs (" + (o.rs_mode === "fixed" ? "fixed" : "fitted") + ")", fmt(F.rs), "", "Ω·cm²"]);
    row("p", ["Shunt conductance", fmt(F.gsh * 1e3), se.gsh == null ? "–" : fmt(se.gsh * 1e3), "mS/cm²"]);
    row("q", ["Points used", F.n_points + " of " + F.n_total, "", ""]);
    row("q", ["R.m.s. relative error", fmt(F.rms_relative * 100), "", "%"]);
    row("q", ["Largest relative error", fmt(F.max_relative * 100), "", "%"]);
    row("q", ["R.m.s. absolute error", fmt(mA(F.rms_absolute)), "", "mA/cm²"]);
    row("q", ["Correlation of J01 and J02", F.corr_j01_j02 == null ? "–" : fmt(F.corr_j01_j02), "", ""]);
    row("q", ["Condition number of the weighted fit", F.cond == null ? "–" : F.cond.toExponential(2), "", ""]);
    ex.appendChild(tbl);
    F.notes.forEach(t => ex.appendChild(el("div", { class: "note warn fit-note-line" }, t)));
    const about = el("div", { class: "hint", id: "fit-about" });
    about.textContent = "Program fit and PC3D fit. The program fit, the one in this panel, weights the points as chosen above (by default relative to the current, so the points near open circuit, where J01 and J02 act, count as much as those near short circuit), holds n2 at 2 unless told otherwise and searches Rs from 0 to 5 Ω·cm². " +
      "The PC3D fit is the one of the original PC3D program; it fixes n2 at 2, weights every point by its absolute error, so the points near short circuit and the maximum power point decide, and finds Rs by steps of 0.02 Ω·cm² and a parabola; it is no longer shown here. With n2 at 2 both fits solve the same model, so on the examples J01 agrees within about 10 % and J02 within a factor of two; the rest is the effect of the weights (J02 is the least well determined parameter). " +
      "With n2 free the program fit can reach a smaller error with parameters that no longer describe two diodes (n2 near 1.2, J01 of a few fA/cm²). J01, J02 and n2 are strongly coupled: the correlation of J01 and J02 in the table says how far raising one and lowering the other leaves the curve nearly unchanged (close to −1: very far), so compare the curves and the errors, not single parameters. " +
      "The standard errors are those of a weighted least-squares fit at the fitted Rs and n2; a parameter at zero has none.";
    ex.appendChild(about);
  }

  async function run(li, options, msgEl, force) {
    const msg = msgEl || $("fit-msg");
    try {
      if (msg) msg.textContent = "";
      const r = (await A.api("POST", "api/fit", { points: li.points, temperature_c: temperatureOf(li), options: options || undefined })).json();
      if (!(state && state.li === li) && !force) return;
      A.fitOpts = isDefault(options) ? null : options;
      state = { li, res: r };
      refill(li, r);
    } catch (e) {
      const m = $("fit-msg"); if (m) m.textContent = e.message;
      const w = $("fit-wait"); if (w) w.textContent = e.message;
    }
  }

  function refill(li, F) {
    const p = $("fit-panel"); if (!p) return;
    const c = p.querySelector(".chart"), body = $("fit-body");
    if (!c || !body) return;
    const w = $("fit-wait"); if (w) w.remove();
    drawBody(c, p, body, li, F);
    A.emit("fit");
  }

  window.FitPanel = { render, DEFAULTS, isDefault };
})();

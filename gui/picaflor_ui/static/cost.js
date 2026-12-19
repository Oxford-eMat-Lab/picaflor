/* Run-time estimates beside every Run button. The numbers come from the server (/api/estimate); nothing is solved to make them. */
(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const A = window.App;
  const C = window.Cost = { last: {}, count: 0 };
  let timer = null;
  const seq = {};

  const visible = id => { const e = $(id); return !!e && e.offsetParent !== null; };
  const tip = est => est.parts.map(p => p.label + ": " + p.short).join("\n") + (est.notes.length ? "\n\n" + est.notes.join("\n") : "");

  // each item: the element it fills, whether it is wanted now, and the request
  const ITEMS = [
    { key: "run", wanted: () => !!A.case, request: () => ({ kind: "run", case: A.case }), show: showRun },
    { key: "sweep", wanted: () => visible("sw-cost"), request: () => { const r = A.sweepRequest(); return { kind: "sweep", case: A.case, param: r.param, values: r.values }; }, show: est => line("sw-cost", est), clear: ["sw-cost"] },
    { key: "fields", wanted: () => visible("ex-cost"), request: () => ({ kind: "fields", case: A.resultCase, opts: { voltage: parseFloat($("ex-cost").dataset.voltage) } }), show: est => line("ex-cost", est), clear: ["ex-cost"] },
    { key: "picaflor_s", wanted: () => visible("s-cost") && !!window.picaflor_s && !!window.picaflor_s.case, request: () => ({ kind: "picaflor_s", case: window.picaflor_s.case }), show: est => line("s-cost", est), clear: ["s-cost"] },
    { key: "explore", wanted: () => visible("s-ex-cost") && !!window.picaflor_s && !!window.picaflor_s.exOpts && !!window.picaflor_s.exOpts(), request: () => ({ kind: "picaflor_s_explore", case: window.picaflor_s.case, opts: window.picaflor_s.exOpts() }), show: est => line("s-ex-cost", est), clear: ["s-ex-cost"] },
    { key: "edge", wanted: () => visible("e-cost") && !!A.case && !!A.case.edge_cell, request: () => ({ kind: "edge", case: A.case }), show: est => line("e-cost", est), clear: ["e-cost"] },
    { key: "fullcell", wanted: () => visible("f-cost") && !!A.case && !!A.case.full_cell && !!A.case.full_cell.geometry, request: () => ({ kind: "fullcell", case: A.case }), show: est => line("f-cost", est), clear: ["f-cost"] },
    { key: "transient", wanted: () => visible("t-cost") && !!A.case && !!A.case.transient, request: () => ({ kind: "transient", case: A.case }), show: est => line("t-cost", est), clear: ["t-cost"] },
    { key: "optimise", wanted: () => visible("fo-cost") && !!A.case && !!window.FitOpt && !!FitOpt.opts(), request: () => ({ kind: "optimise", case: A.case, opts: FitOpt.opts() }), show: est => line("fo-cost", est), clear: ["fo-cost"] },
    { key: "tandem", wanted: () => visible("td-cost") && !!A.case && !!A.case.tandem, request: () => ({ kind: "tandem", case: A.case }), show: est => line("td-cost", est), clear: ["td-cost"] },
    { key: "perovskite", wanted: () => visible("pk-cost") && !!A.case && !!A.case.perovskite, request: () => ({ kind: "pvk", case: A.case }), show: est => line("pk-cost", est), clear: ["pk-cost"] },
    { key: "lumin", wanted: () => visible("l-cost") && !!A.case && !!A.case.luminescence, request: () => ({ kind: "lumin", case: A.case }), show: est => line("l-cost", est), clear: ["l-cost"] },
  ];

  function line(id, est) {
    const e = $(id); if (!e) return;
    e.textContent = est.stored ? "Stored result: appears instantly." : "Estimated time: " + est.text + ".";
    e.title = tip(est); e.classList.toggle("long", !!est.long);
  }
  function showRun(est) {
    const top = $("cost-top");
    if (top) { top.textContent = est.stored ? "stored, instant" : "≈ " + est.text.replace(/^about /, ""); top.title = tip(est); top.classList.toggle("long", !!est.long); }
    const r2 = $("cost-run2");
    if (r2) { r2.textContent = est.line + "."; r2.title = tip(est); r2.classList.toggle("long", !!est.long); }
    const nt = $("cost-notes");
    if (nt) { nt.innerHTML = ""; est.notes.forEach(n => { const d = document.createElement("div"); d.textContent = n; if (/long run/.test(n)) d.className = "warn-text"; nt.appendChild(d); }); }
    const side = $("cost");
    if (side) { side.textContent = est.line + ". " + est.notes.join(" "); }
    const shares = {}; est.parts.forEach(p => { shares[p.key] = p; });
    ["light_iv", "dark_iv", "pseudo_iv", "suns_voc", "eqe", "qss", "tempco", "rs_mpp", "reverse"].forEach(k => {
      const e = $("cost-" + k); if (!e) return;
      const on = A.case && A.case.tasks[k] && A.case.tasks[k].on;
      e.textContent = on && shares[k] ? "≈ " + shares[k].short : "";
    });
  }
  function clearRun() {
    ["cost-top", "cost-run2", "cost-notes", "cost"].forEach(id => { const e = $(id); if (e) e.textContent = ""; });
  }

  async function refreshItem(it) {
    const n = (seq[it.key] = (seq[it.key] || 0) + 1);
    if (!it.wanted()) return;
    let body;
    try { body = it.request(); } catch (e) { (it.clear || []).forEach(id => { const x = $(id); if (x) x.textContent = ""; }); if (it.key === "run") clearRun(); return; }
    let est;
    try { est = (await A.api("POST", "/api/estimate", body)).json(); if (est.error) throw new Error(est.error); }
    catch (e) { (it.clear || []).forEach(id => { const x = $(id); if (x) { x.textContent = ""; x.title = e.message; } }); if (it.key === "run") { clearRun(); if ($("cost")) $("cost").textContent = e.message; } return; }
    if (n !== seq[it.key]) return;                       // a newer request is on its way
    C.last[it.key] = est; C.count += 1;
    it.show(est);
  }
  C.refresh = function () { return Promise.all(ITEMS.map(refreshItem)); };
  function schedule() { clearTimeout(timer); timer = setTimeout(C.refresh, 400); }
  C.schedule = schedule;

  document.addEventListener("input", schedule, true);
  document.addEventListener("change", schedule, true);
  const tabs = $("tabs"); if (tabs) tabs.addEventListener("click", schedule);
  if (A.on) ["changed", "select", "case", "reset", "ready", "tab", "result", "perovskite"].forEach(e => A.on(e, schedule));
  const orig = A.pollJob;
  if (orig) A.pollJob = async function () { try { return await orig.apply(this, arguments); } finally { schedule(); } };
  window.addEventListener("load", () => setTimeout(schedule, 300));
  schedule();
})();

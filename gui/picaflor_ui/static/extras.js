/* picaflor interface (Gate G54): the further inputs of the device file and the numerical options. The monochromatic light,
   PC3D's optical filter and a spectrum of one's own (Optics tab), PC3D's temperature and doping models and the damping of
   the defect rates (Bulk tab), and the options of the newer numerics (Problem tab). An input left empty takes the device
   file's value. */
(function () {
  "use strict";
  const A = window.App, $ = id => document.getElementById(id);
  const LIGHT = ["mono_lambda", "front_power", "rear_power", "filter_on", "filter_bandgap", "filter_edge", "filter_subgap"];
  const MODELS = ["temperature_model", "temp_ni_model", "temp_optics_model", "temp_exponent", "temp_surface_model",
                  "doping_model", "doping_bulk_model", "doping_surface_model", "defect_damping"];

  const earlier = A.fillDefaults;
  A.fillDefaults = function (c) {                    // a case saved before these inputs: empty, the device file's values
    c = earlier ? earlier(c) : c;
    c.illumination = c.illumination || {};
    LIGHT.forEach(k => { if (c.illumination[k] === undefined) c.illumination[k] = ""; });
    c.pc3d_models = c.pc3d_models || {};
    MODELS.forEach(k => { if (c.pc3d_models[k] === undefined) c.pc3d_models[k] = ""; });
    return c;
  };
  const field = (h, l, i, u, t) => A.field(h, l, i, u, t);
  function check(path, label, help) { const w = A.checkbox(path, label); w.dataset.help = help; return w; }
  function rows(path, unit, n) { const t = A.rowsInput(path, { unit }); t.rows = n || 4; return t; }

  function buildLight() {
    const h = $("optics-extra"); if (!h || !A.case) return;
    h.innerHTML = "";
    const il = A.case.illumination;
    const t = document.createElement("h3"); t.textContent = "Monochromatic light, optical filter and spectrum of one's own"; h.appendChild(t);
    const g = document.createElement("div"); g.className = "fields"; h.appendChild(g);
    if (il.spectrum_select === "Mono" || il.spectrum_select === "Both") {
      field(g, "Wavelength of the monochromatic light", A.numInput("illumination.mono_lambda"), "nm", "250 to 1500 nm. Empty: the device file's value.");
      field(g, "Monochromatic power on the front", A.numInput("illumination.front_power"), "W/cm²", "0 to 10 W/cm². Empty: the device file's value.");
      field(g, "Monochromatic power on the rear", A.numInput("illumination.rear_power"), "W/cm²", "0 to 10 W/cm². Empty: the device file's value.");
    }
    g.appendChild(check("illumination.filter_on", "an optical filter on the front light (a top cell)",
      "PC3D's filter: the front light of the spectrum table passes a filter that absorbs above its band gap, with an edge of a width and a loss below the gap; for example a top cell of a tandem."));
    if (il.filter_on === true || (il.filter_on === "" && false)) {
      field(g, "Band gap of the filter", A.numInput("illumination.filter_bandgap"), "eV", "0.5 to 4 eV. Empty: the device file's value.");
      field(g, "Width of the filter's edge", A.numInput("illumination.filter_edge"), "eV", "The filter passes nothing above its band gap plus this width (0.001 to 2 eV). Empty: the device file's value.");
      field(g, "Loss of the filter below its band gap", A.numInput("illumination.filter_subgap"), "%", "0 to 100 %. Empty: the device file's value.");
    }
    if ((il.standard || "table") === "own") {
      if (!Array.isArray(il.own_spectrum)) il.own_spectrum = [];
      field(g, "Spectrum of one's own", rows("illumination.own_spectrum", "wavelength nm, spectral irradiance W/m² per nm", 8), "",
        "One line per point: the wavelength in nm and the spectral irradiance in W/m² per nm, the wavelengths increasing; linear between the points. The table has bins of the bin width above (1 to 100 nm) over the wavelengths given (within 280 to 4000 nm), with silicon's absorption; the efficiency is referred to the integral of the irradiance given.");
    }
  }
  function buildModels() {
    const h = $("bulk-pc3d-models"); if (!h || !A.case) return;
    h.innerHTML = "";
    const t = document.createElement("h3"); t.textContent = "PC3D's temperature and doping models"; h.appendChild(t);
    const p = document.createElement("p"); p.className = "hint";
    p.textContent = "The models of the device file's Models sheet in PC3D. Empty fields keep the device file's values.";
    h.appendChild(p);
    const g = document.createElement("div"); g.className = "fields"; h.appendChild(g);
    g.appendChild(check("pc3d_models.temperature_model", "PC3D's temperature model",
      "When the case is solved at another temperature: the intrinsic density from the three points below, the band gap of the absorption by Varshni's law, the lifetimes by a power of the temperature and J01, J02 and Gsh by powers of the intrinsic density, as PC3D does. Off: the temperature laws of the Bulk and Surfaces tabs."));
    field(g, "Intrinsic density against temperature", rows("pc3d_models.temp_ni_model", "T K, ni cm⁻³ (three lines)", 3), "", "Three points (temperature in K, intrinsic density in cm⁻³) of PC3D's fit of ni(T).");
    field(g, "Band gap against temperature", A.listInput("pc3d_models.temp_optics_model", { unit: "β meV/K, γ K" }), "", "Varshni's β (meV/K) and γ (K) for the shift of the absorption.");
    field(g, "Exponent of the lifetimes", A.numInput("pc3d_models.temp_exponent"), "", "The lifetimes scale as (T/T0) to this power.");
    field(g, "Exponents of J01, J02 and Gsh", A.listInput("pc3d_models.temp_surface_model", { unit: "x1, x2, x3" }), "", "J01, J02 and Gsh scale as ni to these powers.");
    g.appendChild(check("pc3d_models.doping_model", "PC3D's doping model",
      "When the doping of the Bulk tab differs from the device file's: the lifetimes and the J01 of undoped surface regions change with it, as PC3D changes them when its doping cell is edited. The values typed are taken to be those at the device file's doping."));
    field(g, "Lifetime against doping", A.listInput("pc3d_models.doping_bulk_model", { unit: "onset cm⁻³, exponent" }), "", "Above the onset doping the lifetimes scale as (N/onset) to the exponent.");
    field(g, "J01 of undoped regions against doping", A.listInput("pc3d_models.doping_surface_model", { unit: "Nref cm⁻³, α" }), "", "J01 scales as 1/(1 + (N/Nref)^α).");
    field(g, "Damping of the defect rates", A.listInput("pc3d_models.defect_damping", { unit: "point, line, plane" }), "", "Under-relaxation of the rates of the point, line and plane defects in the solve, each above 0 and at most 1 (0.5 in PC3D).");
  }
  const NUM = [["outer", "select", ["newton", "pc3d"], ["PC3D's iteration, then Newton (default)", "PC3D's iteration only"], "How each operating point is solved."],
               ["surface_solver", "select", ["sparse", "dense", "banded"], ["sparse (default)", "dense (PC3D)", "banded"], "The linear solve of the surface step."],
               ["continuation", "check", "a failed solve is continued from a state that converges", "With the Newton stage: a solve that fails is reached in steps from one that converges."],
               ["table_reference", "check", "a bulk lifetime table sets the reference diffusion length", "The diffusion length of the table, not of the lifetimes, sets the reference and the starting open-circuit voltage."],
               ["table_resolution", "check", "the Auto resolution takes a lifetime table's diffusion length", "The number of harmonics chosen by Auto also follows the diffusion length of a bulk lifetime table."],
               ["defect_unknowns", "check", "the Newton stage solves the density at bulk defects", "The carrier density at point, line and plane defects is solved with the rest."],
               ["reverse_bias", "check", "solves below 0 V use the unknown that reaches reverse bias", "Contact-mode solves at negative voltage use a surface unknown that reaches reverse bias."],
               ["vectorised", "check", "vectorised solvers", "The faster solvers; off: the loops of PC3D (the same results to the last digit)."],
               ["mp_context", "select", ["", "spawn", "fork", "forkserver"], ["the system's default", "spawn", "fork", "forkserver"], "How the processes of several workers are started."]];
  function buildNumerics() {
    const h = $("numerics-adv"); if (!h || !A.case) return;
    h.innerHTML = "";
    const n = A.case.numerics;
    if (n.legacy) return;
    const D = { outer: "newton", surface_solver: "sparse", mp_context: "", continuation: true, table_reference: true, table_resolution: true, defect_unknowns: true, reverse_bias: true, vectorised: true };
    Object.keys(D).forEach(k => { if (n[k] === undefined) n[k] = D[k]; });
    NUM.forEach(([k, kind, a, b, help]) => {
      if (kind === "select") field(h, k === "outer" ? "Solve of each point" : k === "surface_solver" ? "Surface step" : "Start of the workers", A.selectInput("numerics." + k, a, b), "", help);
      else h.appendChild(check("numerics." + k, a, b));
    });
  }
  function buildAll() { buildLight(); buildModels(); buildNumerics(); }
  A.on("case", buildAll);
  A.on("reset", buildAll);
  A.on("select", p => {
    if (p === "illumination.spectrum_select" || p === "illumination.standard" || p === "illumination.filter_on") buildLight();
    if (p === "numerics.legacy") buildNumerics();
  });
})();

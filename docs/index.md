# picaflor

```{image} _static/logo/picaflor_logo_white_1600.png
:alt: picaflor: solar cell device simulation
:width: 600px
```

The name is Andean Spanish for hummingbird. Releases up to 2.3.0 were published as PyC3D. Developed in the
Electronic Materials group, Department of Materials, University of Oxford.

picaflor is a Python solar-cell device simulator. It ports **PC3D** (version 1.7) and **PC3S** (version 1.0) by
Paul A. Basore, which run inside Microsoft Excel, and solves the same physics without Excel. With
`Numerics.legacy()` it reproduces the results of the original programs to numerical round-off. By default it returns
the converged solution of the same equations.

- **PC3D** simulates a complete silicon wafer solar cell in one, two or three dimensions. The wafer bulk is a
  quasi-neutral region, solved with Fourier series in the lateral directions and exact hyperbolic functions in depth.
  The thin surface layers (diffusions, passivation layers, metal contacts) are *conductive boundaries* described by a
  few lumped parameters. Light is a mix of specular and Lambertian rays.
- **PC3S** simulates the textured near-surface region itself: the coupled drift-diffusion and Poisson equations inside
  pyramids or grooves, ray optics and anti-reflection coatings. It computes the surface parameters that PC3D needs.
  The add-on **picaflor-s** (`picaflor_s`, installed with picaflor) is a standalone implementation of PC3S with its own manual
  ({doc}`picaflor_s/index`). picaflor runs without it.
- **Perovskite cells with mobile ions** are simulated by the module `picaflor.pvk` ({doc}`perovskite/index`): a planar
  perovskite between two transport layers in one dimension, with one mobile vacancy species, Poisson's equation and the
  drift-diffusion equations through the whole stack, scans, transients, impedance and transfer-matrix optics. It is
  independent of the silicon solvers.

picaflor also adds opt-in models beyond PC3D: modern silicon models, injection-dependent surfaces, MIS, Schottky and
transport-layer selective contacts, surface layouts for IBC cells, luminescence, tandems, transients, analysis
functions, an edge cell and a full-cell integrator. With every extension off and `Numerics.legacy()`, picaflor reproduces
PC3D v1.7 bit for bit. {doc}`validation` lists the checks.

## Gallery

Results from the example devices. The devices are illustrative. Click a picture to enlarge it; the arrow keys step through the gallery and Esc closes it.

```{raw} html
<div class="gallery">
<h3 class="gallery-group">TOPCon cell, 2D unit cell</h3>
<div class="gallery-grid">
<figure class="gallery-item"><a href="_static/gallery/topcon_layout.png"><img loading="lazy" src="_static/gallery/topcon_layout.png" alt="Unit cell of the TOPCon example: p⁺ emitter with a front finger, full-area n⁺ poly-Si with rear fingers on an n-type wafer."></a><figcaption>Unit cell of the TOPCon example: p⁺ emitter with a front finger, full-area n⁺ poly-Si with rear fingers on an n-type wafer.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/topcon_jv.png"><img loading="lazy" src="_static/gallery/topcon_jv.png" alt="Light I–V and power density: Voc 0.711 V, Jsc 39.47 mA cm⁻², FF 82.1 %, efficiency 23.0 %."></a><figcaption>Light I–V and power density: <i>V</i><sub>oc</sub> 0.711 V, <i>J</i><sub>sc</sub> 39.47 mA cm⁻², FF 82.1 %, efficiency 23.0 %.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/topcon_eqe.png"><img loading="lazy" src="_static/gallery/topcon_eqe.png" alt="External and internal quantum efficiency. The EQE-integrated current is 39.5 mA cm⁻²."></a><figcaption>External and internal quantum efficiency. The EQE-integrated current is 39.5 mA cm⁻².</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/topcon_gamma.png"><img loading="lazy" src="_static/gallery/topcon_gamma.png" alt="Excess carrier density Γ in the unit cell at maximum power and at open circuit."></a><figcaption>Excess carrier density Γ in the unit cell at maximum power and at open circuit.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/topcon_fela.png"><img loading="lazy" src="_static/gallery/topcon_fela.png" alt="Free-energy loss analysis at maximum power: each loss as a share of the free energy generated (total 7.6 %)."></a><figcaption>Free-energy loss analysis at maximum power: each loss as a share of the free energy generated (total 7.6 %).</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/topcon_dark.png"><img loading="lazy" src="_static/gallery/topcon_dark.png" alt="Dark I–V and Suns–Voc curves."></a><figcaption>Dark I–V and Suns–<i>V</i><sub>oc</sub> curves.</figcaption></figure>
</div>
<h3 class="gallery-group">IBC cell, 3D unit cell</h3>
<div class="gallery-grid">
<figure class="gallery-item"><a href="_static/gallery/ibc_layout.png"><img loading="lazy" src="_static/gallery/ibc_layout.png" alt="Rear surface of the 3D interdigitated back-contact example: p⁺ and n⁺ regions, undiffused gap and contacts."></a><figcaption>Rear surface of the 3D interdigitated back-contact example: p⁺ and n⁺ regions, undiffused gap and point contacts.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/ibc_jv.png"><img loading="lazy" src="_static/gallery/ibc_jv.png" alt="Light I–V and power density: Voc 0.708 V, Jsc 41.28 mA cm⁻², FF 81.3 %, efficiency 23.8 %."></a><figcaption>Light I–V and power density: <i>V</i><sub>oc</sub> 0.708 V, <i>J</i><sub>sc</sub> 41.28 mA cm⁻², FF 81.3 %, efficiency 23.8 %.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/ibc_eqe.png"><img loading="lazy" src="_static/gallery/ibc_eqe.png" alt="External and internal quantum efficiency. The EQE-integrated current is 41.3 mA cm⁻²."></a><figcaption>External and internal quantum efficiency. The EQE-integrated current is 41.3 mA cm⁻².</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/ibc_gamma.png"><img loading="lazy" src="_static/gallery/ibc_gamma.png" alt="Excess carrier density Γ at maximum power on the rear and front surfaces and in a vertical plane."></a><figcaption>Excess carrier density Γ at maximum power on the rear and front surfaces and in a vertical plane.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/ibc_fela.png"><img loading="lazy" src="_static/gallery/ibc_fela.png" alt="Free-energy loss analysis at maximum power (total 10.1 % of the free energy generated)."></a><figcaption>Free-energy loss analysis at maximum power (total 10.1 % of the free energy generated).</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/ibc_dark.png"><img loading="lazy" src="_static/gallery/ibc_dark.png" alt="Dark I–V and Suns–Voc curves."></a><figcaption>Dark I–V and Suns–<i>V</i><sub>oc</sub> curves.</figcaption></figure>
</div>
<h3 class="gallery-group">picaflor-s, textured TOPCon front</h3>
<div class="gallery-grid">
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_texture.png"><img loading="lazy" src="_static/gallery/picaflor_s_texture.png" alt="Pyramid texture and boron doping on a cross-section through the pyramids, computed in three dimensions."></a><figcaption>Pyramid texture and boron doping on a cross-section through the pyramids, computed in three dimensions.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_profiles.png"><img loading="lazy" src="_static/gallery/picaflor_s_profiles.png" alt="Doping profile normal to the local surface at the pyramid tip, on the facet and at the valley."></a><figcaption>Doping profile normal to the local surface at the pyramid tip, on the facet and at the valley.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_optics.png"><img loading="lazy" src="_static/gallery/picaflor_s_optics.png" alt="Reflection and coating absorption by ray tracing on the pyramids behind an Al₂O₃/SiNx coating; reflection 0.12 % at 600 nm."></a><figcaption>Reflection and coating absorption by ray tracing on the pyramids behind an Al₂O₃/SiN<sub>x</sub> coating; reflection 0.12 % at 600 nm.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_recombination.png"><img loading="lazy" src="_static/gallery/picaflor_s_recombination.png" alt="Recombination rate at 0.6 V on the same cross-section."></a><figcaption>Recombination rate at 0.6 V on the same cross-section.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_spectral.png"><img loading="lazy" src="_static/gallery/picaflor_s_spectral.png" alt="Spectral transmission and carrier collection of the front; it passes 44.9 mA cm⁻² of the AM1.5G photon current between 300 and 1200 nm."></a><figcaption>Spectral transmission and carrier collection of the front; it passes 44.9 mA cm⁻² of the AM1.5G photon current between 300 and 1200 nm.</figcaption></figure>
<figure class="gallery-item"><a href="_static/gallery/picaflor_s_dark.png"><img loading="lazy" src="_static/gallery/picaflor_s_dark.png" alt="Saturation current density J0(V) of the front: J01 31.4 fA cm⁻², sheet resistance 95 Ω/sq."></a><figcaption>Saturation current density <i>J</i><sub>0</sub>(<i>V</i>) of the front: <i>J</i><sub>01</sub> 31.4 fA cm⁻², sheet resistance 95 Ω/sq.</figcaption></figure>
</div>
</div>
<script>
(function () {
  var items = Array.prototype.slice.call(document.querySelectorAll(".gallery-item a"));
  if (!items.length) { return; }
  var box = document.createElement("div");
  box.id = "gallery-lightbox";
  box.setAttribute("role", "dialog");
  box.setAttribute("aria-modal", "true");
  box.innerHTML = '<button type="button" class="gl-close" aria-label="Close">&times;</button>' +
    '<button type="button" class="gl-prev" aria-label="Previous">&#8249;</button>' +
    '<button type="button" class="gl-next" aria-label="Next">&#8250;</button>' +
    '<figure><img alt=""><figcaption></figcaption></figure>';
  document.body.appendChild(box);
  var img = box.querySelector("img"), cap = box.querySelector("figcaption"), cur = 0;
  function show(k) {
    cur = (k + items.length) % items.length;
    var a = items[cur];
    img.src = a.getAttribute("href");
    img.alt = a.querySelector("img").alt;
    cap.innerHTML = a.parentNode.querySelector("figcaption").innerHTML;
    box.classList.add("open");
    document.documentElement.classList.add("gl-noscroll");
  }
  function hide() {
    box.classList.remove("open");
    document.documentElement.classList.remove("gl-noscroll");
    img.removeAttribute("src");
  }
  items.forEach(function (a, k) {
    a.addEventListener("click", function (e) { e.preventDefault(); show(k); });
  });
  box.addEventListener("click", function (e) {
    if (e.target.classList.contains("gl-prev")) { show(cur - 1); }
    else if (e.target.classList.contains("gl-next")) { show(cur + 1); }
    else if (e.target.tagName !== "IMG") { hide(); }
    else { hide(); }
  });
  document.addEventListener("keydown", function (e) {
    if (!box.classList.contains("open")) { return; }
    if (e.key === "Escape") { hide(); }
    else if (e.key === "ArrowLeft") { show(cur - 1); }
    else if (e.key === "ArrowRight") { show(cur + 1); }
  });
})();
</script>
```

## Start here

| to... | read |
|---|---|
| install picaflor and run a first simulation | {doc}`installation`, {doc}`quickstart` |
| understand the steps of a simulation | {doc}`user_guide/workflow` |
| build or modify a device | {doc}`user_guide/devices`, {doc}`user_guide/building`, {doc}`user_guide/modifying` |
| compute I–V curves, quantum efficiency and losses | {doc}`user_guide/simulations`, {doc}`user_guide/iv_curves`, {doc}`user_guide/eqe`, {doc}`user_guide/analysis` |
| use the opt-in models | {doc}`user_guide/extensions` |
| simulate a whole cell with its edge | {doc}`user_guide/edge_and_full_cell` |
| compute surface parameters of a textured emitter | {doc}`picaflor_s/index` |
| simulate a perovskite cell with mobile ions | {doc}`perovskite/index` |
| find out which cell architectures picaflor can describe | {doc}`user_guide/architectures` |
| read the equations and their sources | {doc}`modelling/index` |
| look up a parameter, function or class | {doc}`reference/index`, {doc}`api/index` |
| work through complete examples | {doc}`tutorials/index` |
| check where the model is not valid | {doc}`limits` |
| compare picaflor with Quokka3 | {doc}`capabilities`, {doc}`user_guide/quokka3` |

## Versions

| version | change |
|---|---|
| 1.0 | opt-in extensions: modern silicon models, injection-dependent surfaces, MIS contacts, surface layouts, user-defined generation, PL and EL, a full-cell network, a bridge to Quokka3 |
| 2.0 | new default numerics: PC3D's iteration followed by a Newton stage that solves PC3D's equations to round-off ({doc}`user_guide/numerics`) |
| 2.1 | more opt-in models (defect-level SRH, Schottky and transport-layer selective contacts, fixed surface charge, resistive metal, Text-Z optics, tandems, transients, Fermi–Dirac statistics in picaflor-s) and the analysis functions |
| 2.3 | the edge cell and the full-cell integrator; Schenk band-gap narrowing and Klaassen mobility in picaflor-s |
| 2.4 | the edge cell with the modern physics, an edge zone and the edge of a 3D cell; sentences for solver failures; Text-Z quantum efficiency; the perovskite module `picaflor.pvk` |

The {doc}`changelog` has the detail. Every opt-in model is off by default.

## Citing and licence

PC3D and PC3S are distributed free of charge by their author, who asks that they be cited in any resulting
publication. If you use picaflor, cite the original programs and the papers that describe them ({doc}`references`).

picaflor is © 2026 Sebastian Bonilla and is licensed under the PolyForm Noncommercial License 1.0.0. Noncommercial use,
change and redistribution are free. Commercial use needs a licence from the copyright holder ({doc}`license`).

```{toctree}
:caption: Getting started
:maxdepth: 1
:hidden:

installation
quickstart
```

```{toctree}
:caption: Guides
:maxdepth: 1
:hidden:

user_guide/index
modelling/index
tutorials/index
picaflor_s/index
perovskite/index
```

```{toctree}
:caption: Reference
:maxdepth: 1
:hidden:

reference/index
api/index
limits
validation
faq
```

```{toctree}
:caption: About
:maxdepth: 1
:hidden:

comparison
capabilities
references
changelog
license
```

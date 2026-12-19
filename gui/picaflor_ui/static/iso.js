/* Isometric drawings (SVG): the picaflor-s solution domain as a whole pyramid with the simulated quarter marked, and the
   picaflor cell seen from the front or from the rear. Schematics: layer thicknesses are not to scale. */
(function () {
  "use strict";
  const E = Charts.el;
  const C30 = Math.cos(Math.PI / 6);
  const KIND = { contact: "#8c8c8c", p: "#ff7f0e", n: "#1f77b4", none: "#d9dde2" };
  const SI = "#9aa5b1";
  const COAT = ["#8fbf8f", "#e6c35c", "#c58bd1", "#7fcdcd"];

  const proj = (x, y, z) => [(x - y) * C30, (x + y) * 0.5 - z];
  function shade(hex, f) {
    const c = k => Math.max(0, Math.min(255, Math.round(parseInt(hex.substr(1 + 2 * k, 2), 16) * f)));
    return `rgb(${c(0)},${c(1)},${c(2)})`;
  }
  function pts(list, sc, ox, oy) { return list.map(p => { const q = proj(p[0], p[1], p[2]); return (ox + q[0] * sc).toFixed(2) + "," + (oy + q[1] * sc).toFixed(2); }).join(" "); }

  /* The scene collects polygons with a depth key and draws them far to near. */
  function Scene(sc, ox, oy) {
    const items = [];
    return {
      poly(list, fill, depth, o) { items.push({ d: depth, list, fill, o: o || {} }); },
      draw(svg) {
        items.sort((a, b) => a.d - b.d);
        items.forEach(it => {
          const attr = Object.assign({ points: pts(it.list, sc, ox, oy), fill: it.fill, stroke: it.o.stroke || it.fill, "stroke-width": it.o.sw == null ? 0.6 : it.o.sw, "stroke-linejoin": "round" }, it.o.attr || {});
          svg.appendChild(E("polygon", attr));
        });
      },
      items,
    };
  }

  /* ------------------------------------------------------------------ picaflor-s: the whole pyramid */
  /* A view is {az, el} in degrees. The viewer looks from the side (sin az, cos az) of the footprint; az = 45 and el = 30 is the
     isometric drawing of earlier versions. Everything is built in world coordinates (the box is [-1, 1]^2 wide, the quarter is
     x, y >= 0) and projected for the view, so a drag redraws the same scene from another side (Gate G16). */
  const AZ0 = 45, EL0 = 30, EL_MIN = 15, EL_MAX = 60, MARGIN = 6, VBW = 440, AZ_PER_PX = 0.5, EL_PER_PX = 0.4;
  const clampView = v => ({ az: ((+v.az % 360) + 360) % 360, el: Math.max(EL_MIN, Math.min(EL_MAX, +v.el)) });

  function projView(az, el) {
    const a = az * Math.PI / 180, e = el * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a), s2 = Math.SQRT2, se = Math.sin(e), ce = Math.cos(e) / C30;
    return (x, y, z) => [(x * ca - y * sa) * s2 * C30, (x * sa + y * ca) * s2 * se - z * ce];
  }
  function geometry(spec) {
    const tex = spec.texture;
    const h = tex === "Planar" ? 0 : Math.max(0, +spec.depth_um);
    const ang = Math.max(1, Math.min(89, +spec.angle_deg)) * Math.PI / 180;
    const base = Math.max(0.01, +spec.base_um);
    const planar = tex === "Planar" || h === 0 || ang === 0;
    const W = planar ? base : h / Math.tan(ang);
    return { planar, h: planar ? 0 : h, W, base, tex: planar ? "Planar" : tex };
  }
  function ztop(g, x, y) {
    const u = Math.abs(x) / g.W, v = Math.abs(y) / g.W;
    if (g.tex === "Pyramids") return g.h * (1 - Math.max(u, v));
    if (g.tex === "Inverted") return g.h * Math.max(u, v);
    if (g.tex === "Grooves") return g.h * (1 - u);
    return 0;
  }
  function colorOf(name, i) { return COAT[i % COAT.length]; }
  const WALLS = [{ name: "x+", fixed: 1, axis: "x", n: [1, 0] }, { name: "x-", fixed: -1, axis: "x", n: [-1, 0] },
                 { name: "y+", fixed: 1, axis: "y", n: [0, 1] }, { name: "y-", fixed: -1, axis: "y", n: [0, -1] }];

  /* The polygons of the scene for one view: walls facing the viewer, then the 40 x 40 top cells, far to near. */
  function pyramidScene(spec, view) {
    const g = geometry(spec), N = 20, W1 = 1;
    const k = W1 / g.W;                           // normalise so that the quarter is 1 wide
    const H = g.h * k, B = g.base * k;
    const layers = (spec.layers || []).filter(l => l && l.material && l.material !== "(none)" && +l.nm > 0);
    const tv = 0.09 * Math.max(H + B, 0.8);        // drawn thickness of a coating layer (not to scale)
    const td = spec.diffusion ? 0.09 * Math.max(H + B, 0.8) : 0;
    const coatTotal = layers.length * tv, zmin = -B;
    const dkind = KIND[spec.diffusion_type === "p-type" ? "p" : "n"];
    const fz = (x, y) => ztop({ tex: g.tex, W: W1, h: H }, x, y);
    const a = view.az * Math.PI / 180, sa = Math.sin(a), ca = Math.cos(a);
    const depthOf = (x, y) => (x * sa + y * ca) * Math.SQRT2;
    const out = { g, H, B, layers, td, coatTotal, fz, walls: [], top: [], edges: [], zmin };
    // walls whose outward normal faces the viewer
    for (const w of WALLS) {
      if (w.n[0] * sa + w.n[1] * ca <= 1e-9) continue;
      const right = w.n[0] * ca - w.n[1] * sa > 0, f = right ? 0.92 : 0.76;
      const P = (t, z) => w.axis === "x" ? [w.fixed, t, z] : [t, w.fixed, z];
      const Z = t => w.axis === "x" ? fz(w.fixed, t) : fz(t, w.fixed);
      const n = 24;
      for (let i = 0; i < n; i++) {
        const t0 = -1 + 2 * i / n, t1 = -1 + 2 * (i + 1) / n, za = Z(t0), zb = Z(t1);
        const d = w.axis === "x" ? depthOf(w.fixed, (t0 + t1) / 2) : depthOf((t0 + t1) / 2, w.fixed);
        const add = (list, fill) => out.walls.push({ pts: list, fill: shade(fill, f), d, wall: w.name });
        add([P(t0, zmin), P(t1, zmin), P(t1, zb - td), P(t0, za - td)], SI);
        if (td > 0) add([P(t0, za - td), P(t1, zb - td), P(t1, zb), P(t0, za)], dkind);
        layers.forEach((l, li) => add([P(t0, za + li * tv), P(t1, zb + li * tv), P(t1, zb + (li + 1) * tv), P(t0, za + (li + 1) * tv)], colorOf(l.material, li)));
      }
      const ring = [P(-1, zmin), P(1, zmin)];                              // bottom, right edge, the surface profile back, left edge
      for (let i = 0; i <= 24; i++) { const t = 1 - 2 * i / 24; ring.push(P(t, Z(t) + coatTotal)); }
      out.edges.push({ pts: ring, wall: w.name });
    }
    out.walls.sort((p, q) => p.d - q.d);
    // top surface: 2N x 2N cells; the light is fixed to the viewer, so it turns with the view
    const d0 = (view.az - AZ0) * Math.PI / 180, cd = Math.cos(d0), sd = Math.sin(d0);
    const L0 = [-0.4, -0.5, 0.8], L = [L0[0] * cd + L0[1] * sd, -L0[0] * sd + L0[1] * cd, L0[2]], Ln = Math.hypot(...L);
    const outer = layers.length ? colorOf(layers[layers.length - 1].material, layers.length - 1) : (td > 0 ? dkind : SI);
    const M = 2 * N, zc = c => c + coatTotal;
    for (let i = 0; i < M; i++) for (let j = 0; j < M; j++) {
      const x0 = -1 + 2 * i / M, x1 = -1 + 2 * (i + 1) / M, y0 = -1 + 2 * j / M, y1 = -1 + 2 * (j + 1) / M;
      const xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
      const e = 1e-4, gx = (fz(xm + e, ym) - fz(xm - e, ym)) / (2 * e), gy = (fz(xm, ym + e) - fz(xm, ym - e)) / (2 * e);
      const nx = -gx, ny = -gy, nl = Math.hypot(nx, ny, 1);
      const lam = Math.max(0, (nx * L[0] + ny * L[1] + L[2]) / (nl * Ln));
      out.top.push({ pts: [[x0, y0, zc(fz(x0, y0))], [x1, y0, zc(fz(x1, y0))], [x1, y1, zc(fz(x1, y1))], [x0, y1, zc(fz(x0, y1))]],
        fill: shade(outer, 0.78 + 0.34 * lam), d: depthOf(xm, ym), cell: i + "," + j, dim: !(xm >= 0 && ym >= 0) });
    }
    out.top.sort((p, q) => p.d - q.d);
    return out;
  }

  function rawBox(sc3, proj) {
    let x0 = 1e300, y0 = 1e300, x1 = -1e300, y1 = -1e300;
    const eat = list => list.forEach(p => { const q = proj(p[0], p[1], p[2]); if (q[0] < x0) x0 = q[0]; if (q[0] > x1) x1 = q[0]; if (q[1] < y0) y0 = q[1]; if (q[1] > y1) y1 = q[1]; });
    sc3.walls.forEach(w => eat(w.pts)); sc3.top.forEach(c => eat(c.pts));
    return [x0, y0, x1, y1];
  }
  /* The box of the drawing is the default view's content plus MARGIN on every side; the scale of every other view is the largest
     that keeps its content inside that box, so the box never changes while the drawing turns. */
  function boxOf(spec) {
    const r = rawBox(pyramidScene(spec, { az: AZ0, el: EL0 }), projView(AZ0, EL0));
    const sc0 = (VBW - 2 * MARGIN) / (r[2] - r[0]);
    return { W: VBW, H: Math.ceil((r[3] - r[1]) * sc0 + 2 * MARGIN), sc0 };
  }

  function drawPyramid(spec, view, box) {
    const S = pyramidScene(spec, view), proj = projView(view.az, view.el), r = rawBox(S, proj);
    const sc = Math.min((box.W - 2 * MARGIN) / (r[2] - r[0]), (box.H - 2 * MARGIN) / (r[3] - r[1]));
    const ox = box.W / 2 - (r[0] + r[2]) / 2 * sc, oy = box.H / 2 - (r[1] + r[3]) / 2 * sc;
    const pt = p => { const q = proj(p[0], p[1], p[2]); return (ox + q[0] * sc).toFixed(2) + "," + (oy + q[1] * sc).toFixed(2); };
    const P = list => list.map(pt).join(" ");
    const svg = E("svg", { viewBox: `0 0 ${box.W} ${box.H}`, "font-family": "Arial, sans-serif", class: "iso-pyramid", "data-az": view.az.toFixed(2), "data-el": view.el.toFixed(2) });
    S.walls.forEach(w => svg.appendChild(E("polygon", { points: P(w.pts), fill: w.fill, stroke: w.fill, "stroke-width": 0.6, "stroke-linejoin": "round", "data-wall": w.wall })));
    S.top.forEach(c => {
      const at = { points: P(c.pts), fill: c.fill, stroke: c.fill, "stroke-width": 0.5, "stroke-linejoin": "round", "data-cell": c.cell };
      if (c.dim) at.opacity = 0.62;
      svg.appendChild(E("polygon", at));
    });
    const ink = Charts.ink();
    S.edges.forEach(e => svg.appendChild(E("polygon", { points: P(e.pts), fill: "none", stroke: "#2b2f36", "stroke-width": 0.9, "stroke-linejoin": "round", "stroke-opacity": 0.75, class: "block-edge", "data-wall": e.wall })));
    // outline of the simulated quarter on the surface
    const ez = (x, y) => S.fz(x, y) + S.coatTotal, edge = [];
    for (let i = 0; i <= 20; i++) edge.push([i / 20, 0, ez(i / 20, 0)]);
    for (let i = 0; i <= 20; i++) edge.push([1, i / 20, ez(1, i / 20)]);
    for (let i = 20; i >= 0; i--) edge.push([i / 20, 1, ez(i / 20, 1)]);
    for (let i = 20; i >= 0; i--) edge.push([0, i / 20, ez(0, i / 20)]);
    svg.appendChild(E("polygon", { points: P(edge), fill: "none", stroke: "#000", "stroke-width": 1.6, "stroke-linejoin": "round", class: "quarter-outline" }));
    const q = proj(0.5, 0.5, ez(0.5, 0.5) + 0.15);
    const lx = Math.max(MARGIN + 48, Math.min(box.W - MARGIN - 48, ox + q[0] * sc)), ly = Math.max(MARGIN + 11, Math.min(box.H - MARGIN - 3, oy + q[1] * sc));   // the label stays inside the box
    svg.appendChild(E("text", { x: lx, y: ly, "font-size": 11, fill: ink, "text-anchor": "middle", stroke: "#fff", "stroke-width": 3,
      "paint-order": "stroke", "stroke-linejoin": "round", class: "iso-label", "pointer-events": "none" }, "simulated quarter"));
    return { svg, S };
  }

  function pyramid(host, spec, view0) {
    const st = host._iso || (host._iso = { view: { az: AZ0, el: EL0 } });
    if (view0) st.view = clampView(view0);
    st.spec = spec; st.box = boxOf(spec);
    host.innerHTML = "";
    const g = geometry(spec);
    const redraw = () => {
      const d = drawPyramid(st.spec, st.view, st.box);
      if (st.svg && st.svg.parentNode === host) host.replaceChild(d.svg, st.svg); else host.insertBefore(d.svg, host.firstChild);
      st.svg = d.svg; st.drawn = st.view.az + "," + st.view.el; return d;
    };
    st.redraw = redraw;
    const d = redraw();
    host.style.touchAction = "none"; host.style.cursor = "grab";
    const note = document.createElement("div"); note.className = "hint iso-note";
    note.textContent = "Box " + Charts.fmt(g.W) + " × " + Charts.fmt(g.W) + " µm (quarter), " + Charts.fmt(g.h + g.base) + " µm high; layers not to scale. Drag to rotate, double-click to reset.";
    host.appendChild(note);
    const lg = document.createElement("div"); lg.className = "hint iso-legend";
    const sw = (c, t) => `<span class="sw" style="background:${c}"></span>${t}`;
    const dk = KIND[spec.diffusion_type === "p-type" ? "p" : "n"];
    const items = [sw(SI, "silicon")];
    if (d.S.td > 0) items.push(sw(dk, (spec.diffusion_type === "p-type" ? "p-type" : "n-type") + " diffusion"));
    d.S.layers.forEach((l, i) => items.push(sw(colorOf(l.material, i), `coating ${i + 1}${i === 0 ? " (next to the silicon)" : ""}: ${l.material.replace(/ \(.*/, "")}, ${Charts.fmt(+l.nm)} nm`)));
    if (!d.S.layers.length) items.push("no coating layer");
    lg.innerHTML = items.join(" &nbsp; ");
    host.appendChild(lg);
    if (!st.bound) {                                   // handlers sit on the host, which is not rebuilt while dragging
      st.bound = true;
      let drag = null, raf = 0;
      const later = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; st.redraw(); }); };
      host.addEventListener("pointerdown", e => { if (e.button !== 0) return; drag = { x: e.clientX, y: e.clientY, az: st.view.az, el: st.view.el }; try { host.setPointerCapture(e.pointerId); } catch (x) { /* synthetic events */ } host.style.cursor = "grabbing"; });
      host.addEventListener("pointermove", e => { if (!drag) return; st.view = clampView({ az: drag.az + (e.clientX - drag.x) * AZ_PER_PX, el: drag.el - (e.clientY - drag.y) * EL_PER_PX }); later(); });
      const end = () => { if (!drag) return; drag = null; host.style.cursor = "grab"; if (raf) { cancelAnimationFrame(raf); raf = 0; }
        if (st.drawn !== st.view.az + "," + st.view.el) st.redraw(); };               // a click without a move must not replace the SVG: the double-click needs it
      host.addEventListener("pointerup", end); host.addEventListener("pointercancel", end);
      host.addEventListener("dblclick", () => { st.view = { az: AZ0, el: EL0 }; if (st.drawn !== AZ0 + "," + EL0) st.redraw(); });
    }
    return { quarter_um: g.W, height_um: g.h + g.base, texture: g.tex, layers: d.S.layers.map(l => l.material), diffusion: d.S.td > 0, view: Object.assign({}, st.view) };
  }
  const viewOf = host => Object.assign({}, host && host._iso ? host._iso.view : { az: AZ0, el: EL0 });

  /* ------------------------------------------------------------------ picaflor: the cell from the front or the rear */
  /* spec: { periods, width, depth, thickness, columns:[{w,layer,metal}] } or { layout: {bg, features, width, length} } */
  function cell(host, spec, title) {
    host.innerHTML = "";
    const P = spec.periods, Wt = spec.width * P;
    const Dp = spec.depth;
    const k = 1 / Wt, flip = !!spec.flip;
    const tl = 0.03, zm = 0.03;                       // drawn thickness of the doped layer and of the metal (not to scale)
    const width = 420, sy = Dp * k, sz = 0.16;
    const sc = (width - 24) / ((1 + sy) * C30), ox = 12 + sy * C30 * sc;
    const X = x => (flip ? Wt - x : x) * k;
    const ztopv = sz;
    const bounds = [[0, 0, ztopv + zm], [1, 0, 0], [0, sy, 0], [1, sy, 0], [1, sy, ztopv + zm]];
    const ys = bounds.map(b => proj(b[0], b[1], b[2])[1]);
    const top = 22, oy = top - Math.min(...ys) * sc;
    const height = Math.ceil(oy + Math.max(...ys) * sc + 26);
    const svg = E("svg", { viewBox: `0 0 ${width} ${height}`, "font-family": "Arial, sans-serif", class: "iso-cell" });
    const sc3 = Scene(sc, ox, oy);
    const mk = (x0, x1, y0, y1, z0, z1, fill, dep, o) => {
      // a box: visible faces are the top, the x = x1 side and the y = y1 side
      sc3.poly([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], shade(fill, 1.0), dep + 0.5, o);
      sc3.poly([[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]], shade(fill, 0.78), dep + 0.2, o);
      sc3.poly([[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], shade(fill, 0.88), dep + 0.3, o);
    };
    const attrs = { class: "cellpart" };
    // wafer body
    mk(0, 1, 0, sy, 0, ztopv - tl, SI, 0, {});
    const cls = [];
    if (spec.columns) {
      let x = 0;
      for (let rp = 0; rp < P; rp++) {
        const cols = rp % 2 ? spec.columns.slice().reverse() : spec.columns;
        cols.forEach(c => {
          const xa = X(x), xb = X(x + c.w), x0 = Math.min(xa, xb), x1 = Math.max(xa, xb);
          const layerKind = c.layer;
          mk(x0, x1, 0, sy, ztopv - tl, ztopv, KIND[layerKind], 1 + x0, { attr: { "data-kind": layerKind, class: "stripe" } });
          if (c.metal) mk(x0, x1, 0, sy, ztopv, ztopv + zm, KIND.contact, 2 + x0, { attr: { "data-kind": "contact", class: "stripe metal" } });
          x += c.w;
        });
      }
    } else {
      const L = spec.layout, kx = k, ky = sy / L.length;
      mk(0, 1, 0, sy, ztopv - tl, ztopv, KIND[L.bg], 1, { attr: { "data-kind": L.bg, class: "stripe" } });
      for (let px = 0; px < P; px++) {
        const mirror = px % 2 === 1;
        const mapx = x => { const u = px * L.width + (mirror ? L.width - x : x); return (flip ? Wt - u : u) * kx; };
        L.features.forEach((f, fi) => {
          const metal = f.kind === "contact";
          const z0 = ztopv - (metal ? 0 : tl), z1 = ztopv + (metal ? zm : 0);
          const dep = 2 + px + fi * 0.001;
          if (f.shape === "circle") {
            const n = 18, poly = [];
            for (let a = 0; a < n; a++) { const t = 2 * Math.PI * a / n; poly.push([mapx(f.cx + f.r * Math.cos(t)), (f.cy + f.r * Math.sin(t)) * ky]); }
            const cy = f.cy * ky, cx = mapx(f.cx);
            if (metal) {
              for (let a = 0; a < n; a++) { const b = (a + 1) % n; const mx = (poly[a][0] + poly[b][0]) / 2 - cx, my = (poly[a][1] + poly[b][1]) / 2 - cy; if (mx + my > 0) sc3.poly([[poly[a][0], poly[a][1], z0], [poly[b][0], poly[b][1], z0], [poly[b][0], poly[b][1], z1], [poly[a][0], poly[a][1], z1]], shade(KIND.contact, 0.8), dep + 0.2, { attr: { class: "stripe metal" } }); }
            }
            sc3.poly(poly.map(p => [p[0], p[1], z1]), KIND[f.kind], dep + 0.5, { attr: { "data-kind": f.kind, class: "stripe circle" + (metal ? " metal" : "") } });
          } else {
            const xa = mapx(f.x0), xb = mapx(f.x1), x0 = Math.min(xa, xb), x1 = Math.max(xa, xb);
            const y0 = Math.max(0, f.y0 == null ? 0 : f.y0) * ky, y1 = Math.min(L.length, f.y1 == null ? L.length : f.y1) * ky;
            mk(x0, x1, y0, y1, z0, z1, KIND[f.kind], dep, { attr: { "data-kind": f.kind, class: "stripe" + (metal ? " metal" : "") }, stroke: f.stroke, sw: f.sw });
          }
        });
      }
    }
    sc3.draw(svg);
    const ink = Charts.ink();
    if (spec.layout && spec.layout.labels) {            // region numbers "row,column" on the top face
      const L = spec.layout, ky = sy / L.length;
      L.labels.forEach(lb => {
        const u = flip ? Wt - lb.x : lb.x, q = proj(u * k, lb.y * ky, ztopv + zm);
        svg.appendChild(E("text", { x: ox + q[0] * sc, y: oy + q[1] * sc + 3, "text-anchor": "middle", "font-size": 8, fill: "#000", stroke: "#fff", "stroke-width": 2.2,
          "paint-order": "stroke", class: "region-label", "pointer-events": "none" }, lb.t));
      });
    }
    svg.appendChild(E("text", { x: 8, y: 14, "font-size": 11, fill: ink }, title));
    svg.appendChild(E("text", { x: 8, y: height - 6, "font-size": 10, fill: ink }, "Width " + Charts.fmt(Wt) + " mm (" + P + (P > 1 ? " periods" : " period") + "); thickness and layers not to scale"));
    host.appendChild(svg);
    return svg;
  }

  window.Iso = { pyramid, cell, geometry, KIND, proj, projView, viewOf, VIEW0: { az: AZ0, el: EL0 }, EL_MIN, EL_MAX };
})();

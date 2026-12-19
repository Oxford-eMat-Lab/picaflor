/* Field explorer shared by the picaflor results and the picaflor-s explorer.
   Explore.mount(host, cfg) draws: a quantity list, an isometric cut block (3D) with three slice maps and sliders,
   or one map (2D); and a profile against depth at the chosen position.
   cfg = { grid:{dims:2|3, x:[], y:[]|null, z:[], xunit:"mm", zunit:"µm", zfac: z unit expressed in x units},
           fields:[{key,label,unit,kind}], variants:[label]|null, get(key, variant) -> Float64Array (C order x[,y],z),
           name }
   The first face of the depth axis (index 0) is the front surface, drawn at the top. */
(function () {
  "use strict";
  const E = Charts.el, fmt = Charts.fmt;

  function decode(b64) {
    const bin = atob(b64), n = bin.length, u8 = new Uint8Array(n);
    for (let i = 0; i < n; i++) u8[i] = bin.charCodeAt(i);
    return new Float64Array(u8.buffer);
  }
  const C30 = Math.cos(Math.PI / 6);

  function stats(a) {
    let lo = Infinity, hi = -Infinity, s = 0, n = 0;
    for (let i = 0; i < a.length; i++) { const v = a[i]; if (v === v && isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; s += v; n++; } }
    return { lo: n ? lo : NaN, hi: n ? hi : NaN, mean: n ? s / n : NaN, n };
  }

  function mount(host, cfg) {
    host.innerHTML = "";
    const G = cfg.grid, nx = G.x.length, ny = G.dims === 3 ? G.y.length : 1, nz = G.z.length, is3 = G.dims === 3;
    const st = { key: cfg.fields[0].key, variant: 0, scale: "Linear", ix: Math.floor(nx / 2), iy: Math.floor(ny / 2), iz: Math.floor(nz / 3) };
    if (cfg.start) Object.assign(st, cfg.start);
    const idx = (ix, iy, iz) => is3 ? (ix * ny + iy) * nz + iz : ix * nz + iz;
    const fieldOf = k => cfg.fields.find(f => f.key === k) || cfg.fields[0];

    const bar = document.createElement("div"); bar.className = "row explore-bar";
    const sel = document.createElement("select"); sel.className = "ex-quantity";
    const groups = {};
    cfg.fields.forEach(f => {
      const g = f.group || "Fields";
      if (!groups[g]) { groups[g] = document.createElement("optgroup"); groups[g].label = g; sel.appendChild(groups[g]); }
      const o = document.createElement("option"); o.value = f.key; o.textContent = f.label + (f.unit ? " (" + f.unit + ")" : ""); groups[g].appendChild(o);
    });
    sel.value = st.key;
    const lab = (t, w) => { const l = document.createElement("label"); l.appendChild(document.createTextNode(t + " ")); l.appendChild(w); return l; };
    const labH = (t, w, h) => { const l = lab(t, w); l.dataset.help = h; return l; };
    bar.appendChild(labH("Quantity", sel, "The quantity coloured on the block, the slices and drawn as a profile against depth."));
    let vsel = null;
    if (cfg.variants && cfg.variants.length > 1) {
      vsel = document.createElement("select"); vsel.className = "ex-variant";
      cfg.variants.forEach((v, i) => { const o = document.createElement("option"); o.value = i; o.textContent = v; vsel.appendChild(o); });
      bar.appendChild(labH(cfg.variantLabel || "Case", vsel, "Which of the solved voltages is shown."));
    }
    const ssel = document.createElement("select"); ssel.className = "ex-scale";
    ["Linear", "Logarithmic"].forEach(t => { const o = document.createElement("option"); o.value = t; o.textContent = t; ssel.appendChild(o); });
    bar.appendChild(labH("Scale", ssel, "Linear or logarithmic colours. Logarithmic is available for quantities that are positive everywhere."));
    host.appendChild(bar);
    const desc = document.createElement("div"); desc.className = "hint ex-desc"; host.appendChild(desc);

    const sl = document.createElement("div"); sl.className = "ex-sliders"; host.appendChild(sl);
    const sliders = {};
    const addSlider = (name, label, n, coords, unit) => {
      const w = document.createElement("label"); w.className = "ex-slider"; w.dataset.help = "Position of the cut (x, y) or of the horizontal slice (depth). The red dashed lines on the slice maps mark it.";
      const r = document.createElement("input"); r.type = "range"; r.min = 0; r.max = n - 1; r.value = st["i" + name]; r.dataset.axis = name;
      const t = document.createElement("span"); t.className = "ex-slider-val";
      w.appendChild(document.createTextNode(label + " ")); w.appendChild(r); w.appendChild(t); sl.appendChild(w);
      r.addEventListener("input", () => { st["i" + name] = +r.value; draw(); });
      sliders[name] = { r, t, coords, unit };
    };
    addSlider("x", "x", nx, G.x, G.xunit);
    if (is3) addSlider("y", "y", ny, G.y, G.xunit);
    addSlider("z", "depth z", nz, G.z, G.zunit);

    const stat = document.createElement("div"); stat.className = "ex-stats"; host.appendChild(stat);
    const views = document.createElement("div"); views.className = "ex-views"; host.appendChild(views);
    const blockWrap = document.createElement("div"); blockWrap.className = "panel ex-blockpanel"; blockWrap.hidden = !is3;
    const bh = document.createElement("header"); bh.innerHTML = "<span>Block with a cut-out</span>";
    const bpng = document.createElement("button"); bpng.className = "btn"; bpng.textContent = "PNG"; bpng.title = "Save the block as an image"; bh.appendChild(bpng);
    const canvas = document.createElement("canvas"); canvas.className = "ex-block"; canvas.width = 520; canvas.height = 380;
    const pyr = !!cfg.surface;                         // picaflor-s: the first panel is the textured surface, painted facet by facet
    const pst = { az: 40, el: 32, tile: false };
    const pyrHost = document.createElement("div"); pyrHost.className = "chart ex-pyramid"; pyrHost.style.touchAction = "none";
    if (pyr) {
      bh.firstChild.textContent = "Textured surface and walls of the box, coloured by the quantity";
      const tl = document.createElement("label"); tl.className = "check"; tl.dataset.help = "Show the box four times, mirrored about its two mirror planes: for a pyramid texture this is the whole pyramid.";
      const tc = document.createElement("input"); tc.type = "checkbox"; tc.className = "ex-tile"; tl.appendChild(tc); tl.appendChild(document.createTextNode(" 2 × 2 periodic tiling"));
      tc.addEventListener("change", () => { pst.tile = tc.checked; drawPyramid(); });
      bh.insertBefore(tl, bpng);
    }
    blockWrap.appendChild(bh);
    if (pyr) { const hn = document.createElement("div"); hn.className = "hint"; hn.textContent = "Drag to rotate, double-click to reset. Each facet takes the value at its node; the walls show the field with depth."; blockWrap.appendChild(hn); }
    blockWrap.appendChild(pyr ? pyrHost : canvas); views.appendChild(blockWrap);
    const maps = [];
    const mkPanel = (title, cls) => {
      const p = document.createElement("div"); p.className = "panel " + cls;
      const h = document.createElement("header"); const t = document.createElement("span"); t.textContent = title; h.appendChild(t);
      const b = document.createElement("button"); b.className = "btn"; b.textContent = "PNG"; h.appendChild(b);
      const c = document.createElement("div"); c.className = "chart"; p.appendChild(h); p.appendChild(c); views.appendChild(p);
      b.addEventListener("click", () => Charts.toPNG(c, (cfg.name || "explorer") + "_" + title.replace(/[^A-Za-z0-9]+/g, "_")));
      return { c, t };
    };
    const mXZ = mkPanel(is3 ? "Slice at fixed y" : "Map", "ex-map-xz");
    const mYZ = is3 ? mkPanel("Slice at fixed x", "ex-map-yz") : null;
    const mXY = is3 ? mkPanel("Slice at fixed depth", "ex-map-xy") : null;
    const prof = mkPanel("Profile against depth", "ex-profile");
    const csvb = document.createElement("button"); csvb.className = "btn"; csvb.textContent = "CSV";
    prof.c.parentNode.firstChild.appendChild(csvb);

    let cur = null;      // {field, data, lo, hi, log}
    let autoFor = null;
    function load() {
      const f = fieldOf(st.key), data = cfg.get(st.key, st.variant);
      const s = stats(data);
      const canLog = s.lo > 0;
      if (autoFor !== st.key) { autoFor = st.key; if (canLog && s.hi / s.lo > 1e3) st.scale = "Logarithmic"; else if (!canLog) st.scale = "Linear"; ssel.value = st.scale; }
      ssel.disabled = !canLog; if (!canLog && st.scale === "Logarithmic") { st.scale = "Linear"; ssel.value = "Linear"; }
      cur = { f, data, lo: s.lo, hi: s.hi, mean: s.mean, n: s.n, log: st.scale === "Logarithmic" && canLog };
      desc.textContent = f.help || "";
    }
    const norm = v => cur.log ? (Math.log10(v) - Math.log10(cur.lo)) / (Math.log10(cur.hi) - Math.log10(cur.lo) || 1) : (v - cur.lo) / (cur.hi - cur.lo || 1);
    const rgb = v => { if (!(v === v) || !isFinite(v)) return "rgb(235,235,235)"; const c = Charts.earth(Math.max(0, Math.min(1, norm(v)))); return `rgb(${c[0]},${c[1]},${c[2]})`; };

    function drawBlock() {
      const ctx = canvas.getContext("2d"), W = canvas.width, H = canvas.height;
      ctx.fillStyle = getComputedStyle(document.body).getPropertyValue("--chart-bg").trim() || "#fff"; ctx.fillRect(0, 0, W, H);
      const Lx = G.x[nx - 1] - G.x[0] || 1, Ly = G.y[ny - 1] - G.y[0] || 1, Lz = (G.z[nz - 1] - G.z[0]) * (G.zfac || 1);
      const M = Math.max(Lx, Ly), Zd = Math.max(Lz, 0.3 * M);
      const ax = Lx / M, ay = Ly / M, az = Zd / M;
      const bw = (ax + ay) * C30, bh_ = (ax + ay) * 0.5 + az;
      const sc = Math.min((W - 90) / bw, (H - 30) / bh_);
      const ox = 14 + ay * C30 * sc, oy = 12 + az * sc;
      const P = (x, y, z) => [ox + (x - y) * C30 * sc, oy + ((x + y) * 0.5 - z) * sc];
      const sx = Math.max(1, Math.ceil(nx / 48)), sy = Math.max(1, Math.ceil(ny / 48)), sz = Math.max(1, Math.ceil(nz / 48));
      const cx = st.ix, cy = st.iy, cz = st.iz;
      const X = i => (i / nx) * ax, Y = i => (i / ny) * ay, Z = i => az * (1 - i / nz);   // i: cell edge index
      const quad = (pts, v) => { ctx.beginPath(); pts.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath(); const c = rgb(v); ctx.fillStyle = c; ctx.strokeStyle = c; ctx.lineWidth = 0.7; ctx.fill(); ctx.stroke(); };
      const D = cur.data;
      // top face (iz = 0)
      for (let ix = 0; ix < nx; ix += sx) for (let iy = 0; iy < ny; iy += sy) {
        if (cz > 0 && ix > cx && iy > cy) continue;
        const xe = Math.min(nx, ix + sx), ye = Math.min(ny, iy + sy);
        quad([P(X(ix), Y(iy), Z(0)), P(X(xe), Y(iy), Z(0)), P(X(xe), Y(ye), Z(0)), P(X(ix), Y(ye), Z(0))], D[idx(ix, iy, 0)]);
      }
      // right wall x = xmax
      for (let iy = 0; iy < ny; iy += sy) for (let iz = 0; iz < nz; iz += sz) {
        if (cz > 0 && iy > cy && iz < cz) continue;
        const ye = Math.min(ny, iy + sy), ze = Math.min(nz, iz + sz);
        quad([P(ax, Y(iy), Z(iz)), P(ax, Y(ye), Z(iz)), P(ax, Y(ye), Z(ze)), P(ax, Y(iy), Z(ze))], D[idx(nx - 1, iy, iz)]);
      }
      // left wall y = ymax
      for (let ix = 0; ix < nx; ix += sx) for (let iz = 0; iz < nz; iz += sz) {
        if (cz > 0 && ix > cx && iz < cz) continue;
        const xe = Math.min(nx, ix + sx), ze = Math.min(nz, iz + sz);
        quad([P(X(ix), ay, Z(iz)), P(X(xe), ay, Z(iz)), P(X(xe), ay, Z(ze)), P(X(ix), ay, Z(ze))], D[idx(ix, ny - 1, iz)]);
      }
      if (cz > 0) {
        // faces of the cut-out: plane x = cx, plane y = cy, floor at depth cz
        for (let iy = cy + 1; iy < ny; iy += sy) for (let iz = 0; iz < cz; iz += sz) {
          const ye = Math.min(ny, iy + sy), ze = Math.min(cz, iz + sz), xp = X(cx + 1);
          quad([P(xp, Y(iy), Z(iz)), P(xp, Y(ye), Z(iz)), P(xp, Y(ye), Z(ze)), P(xp, Y(iy), Z(ze))], D[idx(cx, iy, iz)]);
        }
        for (let ix = cx + 1; ix < nx; ix += sx) for (let iz = 0; iz < cz; iz += sz) {
          const xe = Math.min(nx, ix + sx), ze = Math.min(cz, iz + sz), yp = Y(cy + 1);
          quad([P(X(ix), yp, Z(iz)), P(X(xe), yp, Z(iz)), P(X(xe), yp, Z(ze)), P(X(ix), yp, Z(ze))], D[idx(ix, cy, iz)]);
        }
        for (let ix = cx + 1; ix < nx; ix += sx) for (let iy = cy + 1; iy < ny; iy += sy) {
          const xe = Math.min(nx, ix + sx), ye = Math.min(ny, iy + sy), zp = Z(cz);
          quad([P(X(ix), Y(iy), zp), P(X(xe), Y(iy), zp), P(X(xe), Y(ye), zp), P(X(ix), Y(ye), zp)], D[idx(ix, iy, cz)]);
        }
      }
      // outline
      const ink = Charts.ink();
      ctx.strokeStyle = ink; ctx.lineWidth = 1;
      const line = pts => { ctx.beginPath(); pts.forEach((p, k) => k ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke(); };
      line([P(0, 0, az), P(ax, 0, az), P(ax, ay, az), P(0, ay, az), P(0, 0, az)]);
      line([P(ax, 0, az), P(ax, 0, 0), P(ax, ay, 0), P(0, ay, 0), P(0, ay, az)]);
      line([P(ax, ay, az), P(ax, ay, 0)]);
      ctx.font = "11px Arial"; ctx.fillStyle = ink;
      ctx.fillText("x →", P(ax * 0.5, 0, 0)[0] + 14, P(ax * 0.5, 0, 0)[1] + 12);
      ctx.fillText("← y", P(0, ay * 0.5, 0)[0] - 36, P(0, ay * 0.5, 0)[1] + 12);
      ctx.fillText("depth z", 6, 10);
      // colour bar
      const bx = W - 40, by = 24, bhh = H - 60;
      for (let i = 0; i < bhh; i++) { const c = Charts.earth(1 - i / bhh); ctx.fillStyle = `rgb(${c[0]},${c[1]},${c[2]})`; ctx.fillRect(bx, by + i, 14, 1); }
      ctx.strokeStyle = ink; ctx.strokeRect(bx, by, 14, bhh);
      ctx.fillStyle = ink; ctx.fillText(fmt(cur.hi), bx - 4, by - 6); ctx.fillText(fmt(cur.lo), bx - 4, by + bhh + 14);
    }

    function drawPyramid() {
      const W = 520, H = 400, svg = E("svg", { viewBox: `0 0 ${W} ${H}`, "font-family": "Arial, sans-serif", class: "ex-pyramid-svg", width: W, height: H });
      const T = pst.tile, ms = 1;
      const sx = Math.max(1, Math.ceil(nx / 40)), sy = Math.max(1, Math.ceil(ny / 40)), sz = Math.max(1, Math.ceil(nz / 30));
      const Jn = T ? 2 * (nx - 1) : nx - 1, Kn = T ? 2 * (ny - 1) : ny - 1;                  // last node index of the (tiled) domain
      const m = (j, n) => T ? Math.abs(j - (n - 1)) : j;                                    // domain node -> grid node (mirror about the apex plane)
      const cx = j => T ? (j - (nx - 1) >= 0 ? 1 : -1) * G.x[m(j, nx)] : G.x[j], cy = k => T ? (k - (ny - 1) >= 0 ? 1 : -1) * G.y[m(k, ny)] : G.y[k];
      const zf = G.zfac || 1, zz = i => -G.z[i] * zf;
      const K0 = (i, k) => cfg.surface[i][k];
      const hs = (j, k) => zz(K0(m(j, nx), m(k, ny)));
      const v = (i, k, iz) => cur.data[idx(i, k, iz)];
      const th = pst.az * Math.PI / 180, ph = pst.el * Math.PI / 180, ca = Math.cos(th), sa = Math.sin(th), ce = Math.cos(ph), se = Math.sin(ph);
      const proj = (X, Y, Z) => { const xr = X * ca - Y * sa, yr = X * sa + Y * ca; return [xr, -(Z * ce + yr * se), -yr * ce + Z * se]; };
      const polys = [];
      const add = (pts, val, depthPts, attrs) => { polys.push({ p: pts.map(q => proj(q[0], q[1], q[2])), val, attrs }); };
      // surface facets
      for (let j = 0; j < Jn; j += sx) for (let k = 0; k < Kn; k += sy) {
        const j1 = Math.min(Jn, j + sx), k1 = Math.min(Kn, k + sy);
        const i0 = Math.min(m(j, nx), m(j1, nx)), l0 = Math.min(m(k, ny), m(k1, ny));
        const val = v(i0, l0, K0(i0, l0));
        add([[cx(j), cy(k), hs(j, k)], [cx(j1), cy(k), hs(j1, k)], [cx(j1), cy(k1), hs(j1, k1)], [cx(j), cy(k1), hs(j, k1)]], val, null, { "data-kind": "top", "data-ix": i0, "data-iy": l0 });
      }
      // the four walls, from the surface down to the bottom of the box
      const wall = (fixedAxis, fixedJ) => {
        const n = fixedAxis === "x" ? Kn : Jn, st_ = fixedAxis === "x" ? sy : sx;
        for (let a = 0; a < n; a += st_) {
          const a1 = Math.min(n, a + st_);
          const node = q => fixedAxis === "x" ? [m(fixedJ, nx), m(q, ny)] : [m(q, nx), m(fixedJ, ny)];
          const pt = (q, z) => fixedAxis === "x" ? [cx(fixedJ), cy(q), z] : [cx(q), cy(fixedJ), z];
          const [iA, kA] = node(a), [iB, kB] = node(a1);
          const kA0 = K0(iA, kA), kB0 = K0(iB, kB), km = Math.max(kA0, kB0);
          const zA = zz(kA0), zB = zz(kB0);
          add([pt(a, zA), pt(a1, zB), pt(a1, zz(km)), pt(a, zz(km))], v(iA, kA, kA0), null, { "data-kind": "wall", "data-ix": iA, "data-iy": kA });
          for (let iz = km; iz < nz - 1; iz += sz) {
            const iz1 = Math.min(nz - 1, iz + sz);
            add([pt(a, zz(iz)), pt(a1, zz(iz)), pt(a1, zz(iz1)), pt(a, zz(iz1))], v(iA, kA, iz), null, { "data-kind": "wall", "data-ix": iA, "data-iy": kA, "data-iz": iz });
          }
        }
      };
      wall("x", 0); wall("x", Jn); wall("y", 0); wall("y", Kn);
      polys.forEach(o => { o.d = o.p.reduce((s_, q) => s_ + q[2], 0) / o.p.length; });
      polys.sort((a, b) => a.d - b.d);
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
      polys.forEach(o => o.p.forEach(q => { x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]); }));
      const sc = Math.min((W - 90) / (x1 - x0 || 1), (H - 40) / (y1 - y0 || 1)), ox = 14 - x0 * sc, oy = 28 - y0 * sc;
      const g = E("g", {});
      polys.forEach(o => {
        const c = rgb(o.val);
        const el = E("polygon", Object.assign({ points: o.p.map(q => (ox + q[0] * sc).toFixed(1) + "," + (oy + q[1] * sc).toFixed(1)).join(" "), fill: c, stroke: c, "stroke-width": 0.6, "stroke-linejoin": "round",
          "data-v": String(o.val), class: "facet" }, o.attrs));
        g.appendChild(el);
      });
      svg.appendChild(g);
      const ink = Charts.ink();
      svg.appendChild(E("text", { x: 8, y: 14, "font-size": 11, fill: ink }, (T ? "2 × 2 periods, mirrored" : "One simulated box") + "; x, y, depth in " + G.xunit + "; thickness to scale"));
      // colour bar
      const bx = W - 44, by = 30, bhh = H - 70;
      const defs = E("defs"), gr = E("linearGradient", { id: "pyrbar", x1: 0, y1: 1, x2: 0, y2: 0 });
      for (let i = 0; i <= 10; i++) { const c = Charts.earth(i / 10); gr.appendChild(E("stop", { offset: (i * 10) + "%", "stop-color": `rgb(${c[0]},${c[1]},${c[2]})` })); }
      defs.appendChild(gr); svg.appendChild(defs);
      svg.appendChild(E("rect", { x: bx, y: by, width: 14, height: bhh, fill: "url(#pyrbar)", stroke: ink, class: "colourbar" }));
      svg.appendChild(E("text", { x: bx + 7, y: by - 6, "font-size": 10, fill: ink, "text-anchor": "middle" }, fmt(cur.hi)));
      svg.appendChild(E("text", { x: bx + 7, y: by + bhh + 13, "font-size": 10, fill: ink, "text-anchor": "middle" }, fmt(cur.lo)));
      svg.appendChild(E("text", { x: bx + 7, y: by + bhh + 26, "font-size": 10, fill: ink, "text-anchor": "middle" }, (cur.f.unit || "") + (cur.log ? " (log)" : "")));
      pyrHost.innerHTML = ""; pyrHost.appendChild(svg); pyrHost.__svg = svg;
      pyrHost.dataset.az = pst.az; pyrHost.dataset.el = pst.el; pyrHost.dataset.facets = polys.length;
    }
    {
      let drag = null;                                   // handlers sit on the host, which is not rebuilt while dragging
      pyrHost.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, az: pst.az, el: pst.el }; try { pyrHost.setPointerCapture(e.pointerId); } catch (_) {} });
      pyrHost.addEventListener("pointermove", e => { if (!drag) return; pst.az = drag.az + (e.clientX - drag.x) * 0.5; pst.el = Math.max(5, Math.min(85, drag.el + (e.clientY - drag.y) * 0.4)); drawPyramid(); });
      pyrHost.addEventListener("pointerup", () => { drag = null; });
      pyrHost.addEventListener("dblclick", () => { pst.az = 40; pst.el = 32; drawPyramid(); });
    }

    function slice(kind) {
      const o = [];
      if (kind === "xz") { for (let ix = 0; ix < nx; ix++) { const r = new Array(nz); for (let iz = 0; iz < nz; iz++) r[iz] = cur.data[idx(ix, st.iy, iz)]; o.push(r); } }
      if (kind === "yz") { for (let iy = 0; iy < ny; iy++) { const r = new Array(nz); for (let iz = 0; iz < nz; iz++) r[iz] = cur.data[idx(st.ix, iy, iz)]; o.push(r); } }
      if (kind === "xy") { for (let ix = 0; ix < nx; ix++) { const r = new Array(ny); for (let iy = 0; iy < ny; iy++) r[iy] = cur.data[idx(ix, iy, st.iz)]; o.push(r); } }
      return o;
    }

    function profile() {
      const z = Array.from(G.z), y = [];
      for (let iz = 0; iz < nz; iz++) y.push(cur.data[idx(st.ix, is3 ? st.iy : 0, iz)]);
      return { z, y };
    }

    function draw() {
      load();
      const f = cur.f, unit = f.unit || "";
      for (const k in sliders) { const s = sliders[k]; s.r.value = st["i" + k]; s.t.textContent = fmt(s.coords[st["i" + k]]) + " " + s.unit; }
      const cv = cur.data[idx(st.ix, is3 ? st.iy : 0, st.iz)];
      stat.textContent = "Range " + fmt(cur.lo) + " to " + fmt(cur.hi) + " " + unit + "; mean " + fmt(cur.mean) + " " + unit + "; value at the cursor " + (cv === cv ? fmt(cv) + " " + unit : "none (outside the silicon)");
      const zl = "depth z (" + G.zunit + ")", opt = { log: cur.log, clim: [cur.lo, cur.hi], clabel: unit };
      if (is3) {
        if (pyr) drawPyramid(); else drawBlock();
        Charts.heatmap(mXZ.c, { values: slice("xz"), x: G.x, z: G.z, zscale: G.zfac, xlabel: "x (" + G.xunit + ")", zlabel: zl, marks: { x: G.x[st.ix], z: G.z[st.iz] }, ...opt });
        Charts.heatmap(mYZ.c, { values: slice("yz"), x: G.y, z: G.z, zscale: G.zfac, xlabel: "y (" + G.xunit + ")", zlabel: zl, marks: { x: G.y[st.iy], z: G.z[st.iz] }, ...opt });
        Charts.heatmap(mXY.c, { values: slice("xy"), x: G.x, z: G.y, zscale: 1, xlabel: "x (" + G.xunit + ")", zlabel: "y (" + G.xunit + ")", marks: { x: G.x[st.ix], z: G.y[st.iy] }, ...opt });
      } else {
        const vals = []; for (let ix = 0; ix < nx; ix++) { const r = new Array(nz); for (let iz = 0; iz < nz; iz++) r[iz] = cur.data[idx(ix, 0, iz)]; vals.push(r); }
        Charts.heatmap(mXZ.c, { values: vals, x: G.x, z: G.z, zscale: G.zfac, xlabel: "x (" + G.xunit + ")", zlabel: zl, marks: { x: G.x[st.ix], z: G.z[st.iz] }, ...opt });
      }
      const p = profile();
      Charts.line(prof.c, { series: [{ name: f.label, x: p.z, y: p.y.map(v => (v === v ? v : null)), markers: false }], xlabel: "depth z (" + G.zunit + ")", ylabel: f.label + (unit ? " (" + unit + ")" : ""), ylog: cur.log, height: 260, legend: false, xtight: true });
      host.dataset.key = st.key; host.dataset.min = cur.lo; host.dataset.max = cur.hi;
      if (cfg.onchange) cfg.onchange(st, api);
    }

    sel.addEventListener("change", () => { st.key = sel.value; draw(); });
    if (vsel) vsel.addEventListener("change", () => { st.variant = +vsel.value; draw(); });
    ssel.addEventListener("change", () => { st.scale = ssel.value; draw(); });
    bpng.addEventListener("click", () => {
      if (pyr) { Charts.toPNG(pyrHost, (cfg.name || "explorer") + "_surface_" + st.key); return; }
      canvas.toBlob(b => { const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = (cfg.name || "explorer") + "_block_" + st.key + ".png"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); });
    });
    csvb.addEventListener("click", () => {
      load(); const p = profile();
      const L = ["# " + cur.f.label + (cur.f.unit ? " (" + cur.f.unit + ")" : "") + " against depth at x = " + G.x[st.ix] + " " + G.xunit + (is3 ? ", y = " + G.y[st.iy] + " " + G.xunit : ""), "z_" + G.zunit + "," + cur.f.key];
      p.z.forEach((z, i) => L.push(z + "," + (p.y[i] === p.y[i] ? p.y[i] : "")));
      const blob = new Blob([L.join("\r\n") + "\r\n"], { type: "text/csv" }), a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = (cfg.name || "explorer") + "_" + cur.f.key + "_profile.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    });
    const api = { state: st, redraw: draw, current: () => cur };
    host.__explore = api;
    draw();
    return api;
  }

  /* Groups and short explanations for the picaflor field keys */
  const picaflor_GROUP = k => /^(gamma|p|n|qfls|gen|recomb|net)$/.test(k) ? "Carriers and rates" : /^gg/.test(k) ? "Gradient of the excess density" : /^e/.test(k) ? "Electric field" : /^jp/.test(k) ? "Hole current" : /^jn/.test(k) ? "Electron current" : "Total current";
  const picaflor_HELP = {
    gamma: "Excess carrier density Γ: the number of electron–hole pairs above equilibrium, the unknown PC3D solves for.",
    qfls: "Splitting of the quasi-Fermi levels, Vt·ln(p·n/ni²), with the equilibrium ni of the solver. The local limit on the voltage the cell could give at this point.",
    p: "Hole density, equilibrium p0 plus Γ.", n: "Electron density, equilibrium n0 plus Γ.",
    gen: "Generation rate of electron–hole pairs by the absorbed light.", recomb: "Recombination rate in the bulk (Shockley–Read–Hall, radiative and Auger).",
    net: "Recombination minus generation. Negative where light creates more pairs than recombination removes.",
    emag: "Magnitude of the electric field in the quasi-neutral wafer, from the condition that the net charge stays zero.",
    jmag: "Magnitude of the total current density (holes plus electrons).",
  };
  function picaflorFields(res) {
    return Object.keys(res.fields).map(k => { const f = res.fields[k]; return { key: k, label: f.label, unit: f.unit, group: picaflor_GROUP(k), help: picaflor_HELP[k] || (/^j/.test(k) ? "Current density; the sign follows the coordinate axis (x to the right, y into the page, z towards the rear)." : "") }; });
  }

  window.Explore = { mount, decode, stats, picaflorFields, picaflor_GROUP };
})();

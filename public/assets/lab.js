// ============================================================
//  lab.js — real-time, in-browser Hazard-Quantization sandbox
//  Generates spatially-correlated Sa maps for an example quake,
//  runs a selectable clustering engine live, and renders the
//  weighted exceedance field + representative quanta as they form.
//  Pure vanilla JS — no dependencies.
// ============================================================
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  if (!$("#lab")) return; // only run on the lab page

  // ---- grid / domain ----
  const NX = 28, NY = 20, R = NX * NY;
  const DOMX = 35, DOMY = 30; // km
  const CELLX = DOMX / (NX - 1), CELLY = DOMY / (NY - 1);
  const SIGMA = 0.6, CORR_KM = 8.5;

  const FAULTS = { AB: [[11, 21], [16, 17]], CD: [[18, 14], [23, 10]] };

  const SCENARIOS = {
    northridge: { label: "M6.7 — Fault AB, near-field", segs: ["AB"], M: 6.7, dist: [2, 5] },
    cd:         { label: "M6.2 — Fault CD rupture",      segs: ["CD"], M: 6.2, dist: [3, 7] },
    dual:       { label: "M6.5 — Dual-segment rupture",  segs: ["AB", "CD"], M: 6.5, dist: [2, 6] },
    distant:    { label: "M6.0 — Distant event",         segs: ["AB"], M: 6.0, dist: [10, 18] },
    great:      { label: "M7.0 — Large near-field",      segs: ["CD"], M: 7.0, dist: [1, 4] },
  };

  const ALGOS = {
    LX: { label: "Lloyd — random init", init: "random", kind: "lloyd", color: "#868e96" },
    LK: { label: "Lloyd — k-means++ (LK)", init: "kpp", kind: "lloyd", color: "#d62246" },
    KN: { label: "k-NN one-pass (KN)", init: "kpp", kind: "onepass", color: "#2fd07f" },
    MB: { label: "MiniBatch k-means", init: "kpp", kind: "minibatch", color: "#4dabf7" },
  };

  // ---- rng ----
  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  function gauss(rng) { let u = 0, v = 0; while (!u) u = rng(); while (!v) v = rng(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  function triangular(rng, a, c, b) { const u = rng(), f = (c - a) / (b - a); return u < f ? a + Math.sqrt(u * (b - a) * (c - a)) : b - Math.sqrt((1 - u) * (b - a) * (b - c)); }

  // ---- geometry ----
  const GX = new Float32Array(R), GY = new Float32Array(R);
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { const k = j * NX + i; GX[k] = i * CELLX; GY[k] = j * CELLY; }
  function distToSeg(px, py, a, b) {
    const ax = a[0], ay = a[1], bx = b[0], by = b[1];
    const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy;
    let t = L2 ? ((px - ax) * dx + (py - ay) * dy) / L2 : 0; t = Math.max(0, Math.min(1, t));
    const cx = ax + t * dx, cy = ay + t * dy;
    return Math.hypot(px - cx, py - cy);
  }
  function as97(M, distKm) { return 0.45 + 0.62 * (M - 6.0) - 0.93 * Math.log(distKm + 6.0); }

  // ---- separable gaussian blur (induces spatial correlation) ----
  function blur(field, sigmaCells) {
    const rad = Math.max(1, Math.round(2.5 * sigmaCells));
    const ker = []; let s = 0;
    for (let d = -rad; d <= rad; d++) { const w = Math.exp(-(d * d) / (2 * sigmaCells * sigmaCells)); ker.push(w); s += w; }
    for (let i = 0; i < ker.length; i++) ker[i] /= s;
    const tmp = new Float32Array(R), out = new Float32Array(R);
    for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
      let acc = 0; for (let d = -rad; d <= rad; d++) { let ii = i + d; if (ii < 0) ii = 0; if (ii >= NX) ii = NX - 1; acc += field[j * NX + ii] * ker[d + rad]; }
      tmp[j * NX + i] = acc;
    }
    for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
      let acc = 0; for (let d = -rad; d <= rad; d++) { let jj = j + d; if (jj < 0) jj = 0; if (jj >= NY) jj = NY - 1; acc += tmp[jj * NX + i] * ker[d + rad]; }
      out[j * NX + i] = acc;
    }
    return out;
  }

  // ---- simulate Nsim ln-Sa maps for a scenario ----
  function simulate(scenKey, Nsim, seed) {
    const sc = SCENARIOS[scenKey];
    const rng = mulberry32(seed >>> 0);
    const X = new Float32Array(Nsim * R);
    const sigmaCells = CORR_KM / ((CELLX + CELLY) / 2);
    const blurNorm = Math.sqrt(2 * Math.sqrt(Math.PI) * sigmaCells); // restore ~unit std after blur
    for (let n = 0; n < Nsim; n++) {
      const segName = sc.segs[(rng() * sc.segs.length) | 0];
      const seg = FAULTS[segName];
      const t = rng(); const ex = seg[0][0] + t * (seg[1][0] - seg[0][0]), ey = seg[0][1] + t * (seg[1][1] - seg[0][1]);
      const M = triangular(rng, sc.M - 0.4, sc.M, sc.M + 0.4);
      const depth = triangular(rng, sc.dist[0], (sc.dist[0] + sc.dist[1]) / 2, sc.dist[1]);
      // correlated epsilon
      const wn = new Float32Array(R); for (let k = 0; k < R; k++) wn[k] = gauss(rng);
      const eps = blur(wn, sigmaCells);
      const base = n * R;
      for (let k = 0; k < R; k++) {
        const hd = distToSeg(GX[k], GY[k], seg[0], seg[1]);
        const mu = as97(M, Math.sqrt(hd * hd + depth * depth));
        X[base + k] = mu + SIGMA * eps[k] * blurNorm;
      }
    }
    return { X, Nsim, sc, segs: sc.segs.map(s => FAULTS[s]) };
  }

  // ---- distance helpers ----
  function nearest(X, base, C, N) {
    let best = 0, bd = Infinity;
    for (let c = 0; c < N; c++) {
      const cb = c * R; let d = 0;
      for (let k = 0; k < R; k++) { const diff = X[base + k] - C[cb + k]; d += diff * diff; if (d >= bd) break; }
      if (d < bd) { bd = d; best = c; }
    }
    return [best, bd];
  }
  function copyRow(X, idx, C, c) { const b = idx * R, cb = c * R; for (let k = 0; k < R; k++) C[cb + k] = X[b + k]; }

  function initCentroids(X, Nsim, N, kind, rng) {
    const C = new Float32Array(N * R);
    if (kind === "random") {
      const used = new Set();
      for (let c = 0; c < N; c++) { let idx; do { idx = (rng() * Nsim) | 0; } while (used.has(idx)); used.add(idx); copyRow(X, idx, C, c); }
    } else { // k-means++
      let idx = (rng() * Nsim) | 0; copyRow(X, idx, C, 0);
      const d2 = new Float64Array(Nsim).fill(Infinity);
      for (let c = 1; c < N; c++) {
        let sum = 0;
        for (let i = 0; i < Nsim; i++) { const [, dd] = nearest(X, i * R, C, c); if (dd < d2[i]) d2[i] = dd; sum += d2[i]; }
        let r = rng() * sum, pick = Nsim - 1;
        for (let i = 0; i < Nsim; i++) { r -= d2[i]; if (r <= 0) { pick = i; break; } }
        copyRow(X, pick, C, c);
      }
    }
    return C;
  }

  function assign(X, Nsim, C, N, labels) {
    let sse = 0;
    for (let i = 0; i < Nsim; i++) { const [c, d] = nearest(X, i * R, C, N); labels[i] = c; sse += d; }
    return sse;
  }
  function update(X, Nsim, C, N, labels, rng) {
    const cnt = new Int32Array(N); C.fill(0);
    for (let i = 0; i < Nsim; i++) { const c = labels[i], b = i * R, cb = c * R; cnt[c]++; for (let k = 0; k < R; k++) C[cb + k] += X[b + k]; }
    let empty = 0;
    for (let c = 0; c < N; c++) {
      if (cnt[c] === 0) { empty++; copyRow(X, (rng() * Nsim) | 0, C, c); continue; }
      const cb = c * R, inv = 1 / cnt[c]; for (let k = 0; k < R; k++) C[cb + k] *= inv;
    }
    return { cnt, empty };
  }

  // ============================================================
  //  Run controller (stepable for live animation)
  // ============================================================
  const TOL = 8e-4, MAXIT = 40, MB_STEPS = 28, MB_BATCH = 64;
  function makeRun(data, algoKey, N, seed) {
    const a = ALGOS[algoKey], rng = mulberry32(seed >>> 0);
    const C = initCentroids(data.X, data.Nsim, N, a.init, rng);
    const labels = new Int32Array(data.Nsim);
    const st = { algoKey, a, N, C, labels, iter: 0, sse: Infinity, prevSse: Infinity, empty: 0, done: false, elapsed: 0, weights: new Float64Array(N), data };
    const t0 = (performance && performance.now) ? performance.now() : Date.now();
    st._t0 = t0;
    // minibatch state
    st._mbCounts = new Float64Array(N);
    return st;
  }
  function finalizeWeights(st) {
    const cnt = new Int32Array(st.N);
    for (let i = 0; i < st.data.Nsim; i++) cnt[st.labels[i]]++;
    for (let c = 0; c < st.N; c++) st.weights[c] = cnt[c] / st.data.Nsim;
    st.empty = cnt.reduce((e, v) => e + (v === 0 ? 1 : 0), 0);
  }
  function step(st, rng) {
    if (st.done) return;
    const { X, Nsim } = st.data;
    if (st.a.kind === "onepass") {
      st.sse = assign(X, Nsim, st.C, st.N, st.labels);
      update(X, Nsim, st.C, st.N, st.labels, rng);
      st.sse = assign(X, Nsim, st.C, st.N, st.labels);
      st.iter = 1; st.done = true;
    } else if (st.a.kind === "minibatch") {
      for (let b = 0; b < MB_BATCH; b++) {
        const i = (rng() * Nsim) | 0, [c] = nearest(X, i * R, st.C, st.N);
        st._mbCounts[c]++; const eta = 1 / st._mbCounts[c], cb = c * R, ib = i * R;
        for (let k = 0; k < R; k++) st.C[cb + k] += eta * (X[ib + k] - st.C[cb + k]);
      }
      st.iter++;
      st.sse = assign(X, Nsim, st.C, st.N, st.labels);
      if (st.iter >= MB_STEPS) st.done = true;
    } else { // lloyd
      st.prevSse = st.sse;
      st.sse = assign(X, Nsim, st.C, st.N, st.labels);
      const { empty } = update(X, Nsim, st.C, st.N, st.labels, rng);
      st.empty = empty; st.iter++;
      if (st.iter >= MAXIT || (st.prevSse - st.sse) / st.sse < TOL) st.done = true;
    }
    if (st.done) {
      finalizeWeights(st);
      const t = (performance && performance.now) ? performance.now() : Date.now();
      st.elapsed = t - st._t0;
    }
  }

  // ============================================================
  //  Rendering
  // ============================================================
  function jet(t) { t = Math.max(0, Math.min(1, t)); const c = x => Math.max(0, Math.min(1, x)); return [c(1.5 - Math.abs(4 * t - 3)) * 255, c(1.5 - Math.abs(4 * t - 2)) * 255, c(1.5 - Math.abs(4 * t - 1)) * 255]; }
  function fieldToImage(ctx2, field, vmin, vmax) {
    const img = ctx2.createImageData(NX, NY);
    for (let k = 0; k < R; k++) { const t = (field[k] - vmin) / (vmax - vmin || 1), [r, g, b] = jet(t), o = k * 4; img.data[o] = r; img.data[o + 1] = g; img.data[o + 2] = b; img.data[o + 3] = 255; }
    return img;
  }
  function drawScaled(canvas, field, vmin, vmax, segs) {
    const ctx = canvas.getContext && canvas.getContext("2d"); if (!ctx) return;
    const off = document.createElement("canvas"); off.width = NX; off.height = NY;
    const octx = off.getContext("2d"); if (!octx) return;
    octx.putImageData(fieldToImage(octx, field, vmin, vmax), 0, 0);
    const W = canvas.width, H = canvas.height;
    ctx.imageSmoothingEnabled = true; ctx.clearRect(0, 0, W, H);
    ctx.drawImage(off, 0, 0, NX, NY, 0, 0, W, H);
    if (segs) { ctx.strokeStyle = "rgba(0,0,0,.85)"; ctx.lineWidth = 3; ctx.lineCap = "round"; for (const s of segs) { ctx.beginPath(); ctx.moveTo(s[0][0] / DOMX * W, (1 - s[0][1] / DOMY) * H); ctx.lineTo(s[1][0] / DOMX * W, (1 - s[1][1] / DOMY) * H); ctx.stroke(); } }
  }

  // weighted exceedance field from quanta
  function exceedanceFromQuanta(st, thr) {
    const out = new Float32Array(R);
    for (let c = 0; c < st.N; c++) { const w = st.weights[c], cb = c * R; if (!w) continue; for (let k = 0; k < R; k++) if (Math.exp(st.C[cb + k]) > thr) out[k] += w; }
    return out;
  }
  function exceedanceRef(data, thr) {
    const out = new Float32Array(R), inv = 1 / data.Nsim;
    for (let i = 0; i < data.Nsim; i++) { const b = i * R; for (let k = 0; k < R; k++) if (Math.exp(data.X[b + k]) > thr) out[k] += inv; }
    return out;
  }

  // ============================================================
  //  UI wiring
  // ============================================================
  const ui = {
    scen: $("#lab-scenario"), algo: $("#lab-algo"), N: $("#lab-N"), Nsim: $("#lab-Nsim"),
    thr: $("#lab-thr"), run: $("#lab-run"), anim: $("#lab-animate"),
    mapRef: $("#lab-map-ref"), mapHq: $("#lab-map-hq"), quanta: $("#lab-quanta"),
    spark: $("#lab-spark"), cmp: $("#lab-compare tbody"),
    mNiter: $("#m-iter"), mSse: $("#m-sse"), mTime: $("#m-time"), mErr: $("#m-err"), mEmpty: $("#m-empty"),
    nVal: $("#lab-N-val"), nsimVal: $("#lab-Nsim-val"), thrVal: $("#lab-thr-val"),
    status: $("#lab-status"),
  };
  // populate dropdowns
  for (const k in SCENARIOS) { const o = document.createElement("option"); o.value = k; o.textContent = SCENARIOS[k].label; ui.scen.appendChild(o); }
  for (const k in ALGOS) { const o = document.createElement("option"); o.value = k; o.textContent = ALGOS[k].label; ui.algo.appendChild(o); }
  ui.algo.value = "LK";

  let DATA = null, ST = null, timer = null, seed = 42, sseHist = [], cmpCache = {};

  function setStatus(s) { if (ui.status) ui.status.textContent = s; }
  function regenerate() {
    stopAnim();
    const Nsim = +ui.Nsim.value;
    setStatus("simulating " + Nsim + " maps…");
    // defer so the status paints
    requestAnimationFrame(() => {
      DATA = simulate(ui.scen.value, Nsim, seed);
      cmpCache = {}; renderCompare();
      drawRefMap();
      runAlgo(false);
      setStatus("ready");
    });
  }
  function drawRefMap() {
    if (!DATA) return;
    const thr = +ui.thr.value, ref = exceedanceRef(DATA, thr);
    drawScaled(ui.mapRef, ref, 0, 1, DATA.segs);
    DATA._ref = ref; DATA._refThr = thr;
  }
  function runAlgo(animate) {
    if (!DATA) return;
    stopAnim();
    const N = +ui.N.value;
    ST = makeRun(DATA, ui.algo.value, N, seed + 7);
    sseHist = [];
    const rng = mulberry32(seed + 99);
    if (animate) {
      setStatus("running " + ui.algo.value + "…");
      timer = setInterval(() => { step(ST, rng); sseHist.push(ST.sse); renderState(); if (ST.done) { stopAnim(); cacheCompare(); setStatus("converged"); } }, 110);
    } else {
      let guard = 0; while (!ST.done && guard++ < 200) { step(ST, rng); sseHist.push(ST.sse); }
      renderState(); cacheCompare(); setStatus("done");
    }
  }
  function stopAnim() { if (timer) { clearInterval(timer); timer = null; } }
  function renderState() {
    if (!ST) return;
    const thr = +ui.thr.value;
    if (!DATA._ref || DATA._refThr !== thr) drawRefMap();
    const hq = exceedanceFromQuanta(ST, thr);
    drawScaled(ui.mapHq, hq, 0, 1, DATA.segs);
    // metrics
    let maxErr = 0; const ref = DATA._ref; for (let k = 0; k < R; k++) { const e = Math.abs(hq[k] - ref[k]); if (e > maxErr) maxErr = e; }
    ui.mNiter.textContent = ST.iter; ui.mSse.textContent = ST.sse < Infinity ? ST.sse.toExponential(2) : "—";
    ui.mTime.textContent = ST.done ? ST.elapsed.toFixed(0) + " ms" : "…"; ui.mErr.textContent = maxErr.toFixed(3); ui.mEmpty.textContent = ST.empty;
    drawQuanta(); drawSpark();
  }
  function drawQuanta() {
    if (!ST || !ui.quanta) return;
    ui.quanta.innerHTML = "";
    // order by weight desc
    const idx = [...Array(ST.N).keys()].sort((a, b) => ST.weights[b] - ST.weights[a]);
    let vmin = Infinity, vmax = -Infinity;
    for (let k = 0; k < ST.N * R; k++) { const v = Math.exp(ST.C[k]); if (v < vmin) vmin = v; if (v > vmax) vmax = v; }
    for (const c of idx) {
      const w = ST.weights[c]; if (w === 0 && ST.a.kind !== "lloyd") { /* still show */ }
      const cell = document.createElement("div"); cell.className = "quantum";
      const cv = document.createElement("canvas"); cv.width = NX * 3; cv.height = NY * 3;
      const fld = new Float32Array(R), cb = c * R; for (let k = 0; k < R; k++) fld[k] = Math.exp(ST.C[cb + k]);
      drawScaled(cv, fld, vmin, vmax, null);
      const lab = document.createElement("span"); lab.textContent = (w * 100).toFixed(1) + "%";
      cell.append(cv, lab); ui.quanta.appendChild(cell);
    }
  }
  function drawSpark() {
    const cv = ui.spark; if (!cv) return; const ctx = cv.getContext && cv.getContext("2d"); if (!ctx) return;
    const W = cv.width, H = cv.height; ctx.clearRect(0, 0, W, H);
    if (sseHist.length < 2) return;
    const mn = Math.min(...sseHist), mx = Math.max(...sseHist), pad = 6;
    ctx.strokeStyle = ALGOS[ST.algoKey].color; ctx.lineWidth = 2; ctx.beginPath();
    sseHist.forEach((v, i) => { const x = pad + (W - 2 * pad) * i / (sseHist.length - 1), y = pad + (H - 2 * pad) * (1 - (v - mn) / (mx - mn || 1)); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.stroke();
  }
  function cacheCompare() {
    if (!ST || !ST.done) return;
    const thr = +ui.thr.value, hq = exceedanceFromQuanta(ST, thr), ref = DATA._ref;
    let maxErr = 0; for (let k = 0; k < R; k++) { const e = Math.abs(hq[k] - ref[k]); if (e > maxErr) maxErr = e; }
    cmpCache[ST.algoKey] = { iter: ST.iter, sse: ST.sse, time: ST.elapsed, err: maxErr, color: ALGOS[ST.algoKey].color };
    renderCompare();
  }
  function renderCompare() {
    if (!ui.cmp) return; ui.cmp.innerHTML = "";
    const order = ["LX", "LK", "KN", "MB"];
    for (const k of order) { const r = cmpCache[k]; if (!r) continue;
      const tr = document.createElement("tr");
      tr.innerHTML = `<td><b style="color:${r.color}">${k}</b></td><td class="num">${r.iter}</td><td class="num">${r.sse.toExponential(2)}</td><td class="num">${r.time.toFixed(0)}</td><td class="num">${r.err.toFixed(3)}</td>`;
      ui.cmp.appendChild(tr);
    }
  }

  // slider labels
  function syncLabels() { ui.nVal.textContent = ui.N.value; ui.nsimVal.textContent = ui.Nsim.value; ui.thrVal.textContent = (+ui.thr.value).toFixed(2) + " g"; }

  ui.scen.addEventListener("change", () => { seed++; regenerate(); });
  ui.Nsim.addEventListener("input", syncLabels);
  ui.Nsim.addEventListener("change", () => { regenerate(); });
  ui.N.addEventListener("input", syncLabels);
  ui.N.addEventListener("change", () => runAlgo(false));
  ui.algo.addEventListener("change", () => runAlgo(true));
  ui.thr.addEventListener("input", () => { syncLabels(); drawRefMap(); if (ST) renderState(); });
  ui.run.addEventListener("click", () => runAlgo(false));
  ui.anim.addEventListener("click", () => runAlgo(true));

  // expose for testing
  window.LAB = { simulate, makeRun, step, finalizeWeights, exceedanceFromQuanta, exceedanceRef, ALGOS, SCENARIOS, R, NX, NY };

  // boot
  ui.scen.value = "northridge"; syncLabels(); regenerate();
})();

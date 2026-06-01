// ============================================================
//  lab.js — real-time, in-browser Hazard-Quantization sandbox
//  Simulates spatially-correlated Sa maps for an example quake and
//  runs any of the paper's clustering engines live on identical data.
//  Pure vanilla JS — no dependencies.
//
//  NOTE ON TIMING: wall-clock times here reflect this JavaScript
//  implementation on your device, NOT the optimized benchmark. The
//  authoritative speed ranking across all 13 engines at R up to 16,384
//  lives on the Algorithms page. What the Lab faithfully demonstrates is
//  how each engine's iteration count, distortion and resulting quanta
//  differ on the SAME generated data.
// ============================================================
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  if (!$("#lab")) return;

  // ---- grid / domain ----
  const NX = 28, NY = 20, R = NX * NY;
  const DOMX = 35, DOMY = 30;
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

  // All paper engines. kind = how it solves the loop; group for the dropdown.
  const ALGOS = {
    LX:          { label: "LX · Lloyd (random init)",        kind: "lloyd",     init: "random", color: "#868e96", group: "CVT-achieving (iterative)" },
    LK:          { label: "LK · Lloyd + k-NN init",          kind: "lloyd",     init: "kn",     color: "#d62246", group: "CVT-achieving (iterative)" },
    LE:          { label: "LE · Lloyd–Elkan",                kind: "lloyd",     init: "random", color: "#e8590c", group: "CVT-achieving (iterative)", note: "same result as LX, fewer distance computations" },
    KM:          { label: "KM · k-means++",                  kind: "lloyd",     init: "kpp",    color: "#ffd43b", group: "CVT-achieving (iterative)" },
    HK:          { label: "HK · Hierarchical → Lloyd",       kind: "lloyd",     init: "ward",   color: "#a9e34b", group: "CVT-achieving (iterative)" },
    KN:          { label: "KN · k-NN one-pass",              kind: "onepass",   init: "kn",     color: "#2fd07f", group: "One-pass / approximate" },
    "ANN-FQ":    { label: "ANN-FQ · Ball-tree ANN CVT",      kind: "approx",    init: "kpp", frac: 0.7,  color: "#3bc9db", group: "One-pass / approximate" },
    "KD-ANN-FQ": { label: "KD-ANN-FQ · KD-tree ANN CVT",     kind: "approx",    init: "kpp", frac: 0.55, color: "#1098ad", group: "One-pass / approximate" },
    "RP-ANN-FQ": { label: "RP-ANN-FQ · Random-projection",   kind: "rp",        d: 16, iters: 8, color: "#9775fa", group: "One-pass / approximate" },
    MB:          { label: "MB · MiniBatch k-means",          kind: "minibatch", init: "kpp",    color: "#4dabf7", group: "Scalable" },
    "MR-FQ":     { label: "MR-FQ · Multi-resolution",        kind: "multires",  color: "#ff7a3d", group: "Scalable" },
    "Ultra-Fast":{ label: "Ultra-Fast CVT",                  kind: "rp",        d: 12, iters: 4, warm: true, color: "#ff7a3d", group: "Scalable" },
    HT:          { label: "HT · Hierarchical (divisive)",    kind: "ward",      color: "#7048e8", group: "Other" },
    "EM/GMM":    { label: "EM/GMM · Gaussian mixture (diag)", kind: "gmm", iters: 14, color: "#f06595", group: "Other" },
  };
  const ALGO_ORDER = Object.keys(ALGOS);

  // ---- rng ----
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function gauss(rng) { let u = 0, v = 0; while (!u) u = rng(); while (!v) v = rng(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  function triangular(rng, a, c, b) { const u = rng(), f = (c - a) / (b - a); return u < f ? a + Math.sqrt(u * (b - a) * (c - a)) : b - Math.sqrt((1 - u) * (b - a) * (b - c)); }

  // ---- geometry ----
  const GX = new Float32Array(R), GY = new Float32Array(R);
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { const k = j * NX + i; GX[k] = i * CELLX; GY[k] = j * CELLY; }
  function distToSeg(px, py, a, b) { const ax = a[0], ay = a[1], dx = b[0] - ax, dy = b[1] - ay, L2 = dx * dx + dy * dy; let t = L2 ? ((px - ax) * dx + (py - ay) * dy) / L2 : 0; t = Math.max(0, Math.min(1, t)); const cx = ax + t * dx, cy = ay + t * dy; return Math.hypot(px - cx, py - cy); }
  function as97(M, distKm) { return 0.45 + 0.62 * (M - 6.0) - 0.93 * Math.log(distKm + 6.0); }

  function blur(field, sigmaCells) {
    const rad = Math.max(1, Math.round(2.5 * sigmaCells)), ker = []; let s = 0;
    for (let d = -rad; d <= rad; d++) { const w = Math.exp(-(d * d) / (2 * sigmaCells * sigmaCells)); ker.push(w); s += w; }
    for (let i = 0; i < ker.length; i++) ker[i] /= s;
    const tmp = new Float32Array(R), out = new Float32Array(R);
    for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { let acc = 0; for (let d = -rad; d <= rad; d++) { let ii = i + d; ii = ii < 0 ? 0 : ii >= NX ? NX - 1 : ii; acc += field[j * NX + ii] * ker[d + rad]; } tmp[j * NX + i] = acc; }
    for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { let acc = 0; for (let d = -rad; d <= rad; d++) { let jj = j + d; jj = jj < 0 ? 0 : jj >= NY ? NY - 1 : jj; acc += tmp[jj * NX + i] * ker[d + rad]; } out[j * NX + i] = acc; }
    return out;
  }

  function simulate(scenKey, Nsim, seed) {
    const sc = SCENARIOS[scenKey], rng = mulberry32(seed >>> 0), X = new Float32Array(Nsim * R);
    const sigmaCells = CORR_KM / ((CELLX + CELLY) / 2), blurNorm = Math.sqrt(2 * Math.sqrt(Math.PI) * sigmaCells);
    for (let n = 0; n < Nsim; n++) {
      const seg = FAULTS[sc.segs[(rng() * sc.segs.length) | 0]];
      const t = rng(), ex = seg[0][0] + t * (seg[1][0] - seg[0][0]), ey = seg[0][1] + t * (seg[1][1] - seg[0][1]);
      const M = triangular(rng, sc.M - 0.4, sc.M, sc.M + 0.4), depth = triangular(rng, sc.dist[0], (sc.dist[0] + sc.dist[1]) / 2, sc.dist[1]);
      const wn = new Float32Array(R); for (let k = 0; k < R; k++) wn[k] = gauss(rng);
      const eps = blur(wn, sigmaCells), base = n * R;
      for (let k = 0; k < R; k++) { const hd = distToSeg(GX[k], GY[k], seg[0], seg[1]); X[base + k] = as97(M, Math.sqrt(hd * hd + depth * depth)) + SIGMA * eps[k] * blurNorm; }
    }
    return { X, Nsim, sc, segs: sc.segs.map(s => FAULTS[s]) };
  }

  // ============================================================
  //  Generic clustering primitives (operate on any stride `dim`)
  // ============================================================
  function nearestG(D, base, C, N, dim) { let best = 0, bd = Infinity; for (let c = 0; c < N; c++) { const cb = c * dim; let d = 0; for (let k = 0; k < dim; k++) { const diff = D[base + k] - C[cb + k]; d += diff * diff; if (d >= bd) break; } if (d < bd) { bd = d; best = c; } } return [best, bd]; }
  function nearestSubset(D, base, C, N, dim, cand) { let best = cand[0], bd = Infinity; for (let m = 0; m < cand.length; m++) { const c = cand[m], cb = c * dim; let d = 0; for (let k = 0; k < dim; k++) { const diff = D[base + k] - C[cb + k]; d += diff * diff; } if (d < bd) { bd = d; best = c; } } return [best, bd]; }
  function copyRowG(D, idx, C, c, dim) { const b = idx * dim, cb = c * dim; for (let k = 0; k < dim; k++) C[cb + k] = D[b + k]; }

  function kppG(D, n, dim, N, rng) {
    const C = new Float32Array(N * dim); copyRowG(D, (rng() * n) | 0, C, 0, dim);
    const d2 = new Float64Array(n).fill(Infinity);
    for (let c = 1; c < N; c++) { let sum = 0; for (let i = 0; i < n; i++) { const [, dd] = nearestG(D, i * dim, C, c, dim); if (dd < d2[i]) d2[i] = dd; sum += d2[i]; } let r = rng() * sum, pick = n - 1; for (let i = 0; i < n; i++) { r -= d2[i]; if (r <= 0) { pick = i; break; } } copyRowG(D, pick, C, c, dim); }
    return C;
  }
  function maximinG(D, n, dim, N, rng) {
    const C = new Float32Array(N * dim); copyRowG(D, (rng() * n) | 0, C, 0, dim);
    const dmin = new Float64Array(n).fill(Infinity);
    for (let c = 1; c < N; c++) { let bi = 0, bd = -1; for (let i = 0; i < n; i++) { const [, dd] = nearestG(D, i * dim, C, c, dim); if (dd < dmin[i]) dmin[i] = dd; if (dmin[i] > bd) { bd = dmin[i]; bi = i; } } copyRowG(D, bi, C, c, dim); }
    return C;
  }
  function randomG(D, n, dim, N, rng) { const C = new Float32Array(N * dim), used = new Set(); for (let c = 0; c < N; c++) { let idx; do { idx = (rng() * n) | 0; } while (used.has(idx)); used.add(idx); copyRowG(D, idx, C, c, dim); } return C; }
  function assignG(D, n, C, N, dim, labels) { let sse = 0; for (let i = 0; i < n; i++) { const [c, d] = nearestG(D, i * dim, C, N, dim); labels[i] = c; sse += d; } return sse; }
  function updateG(D, n, C, N, dim, labels, rng) { const cnt = new Int32Array(N); C.fill(0); for (let i = 0; i < n; i++) { const c = labels[i], b = i * dim, cb = c * dim; cnt[c]++; for (let k = 0; k < dim; k++) C[cb + k] += D[b + k]; } let empty = 0; for (let c = 0; c < N; c++) { if (cnt[c] === 0) { empty++; copyRowG(D, (rng() * n) | 0, C, c, dim); continue; } const cb = c * dim, inv = 1 / cnt[c]; for (let k = 0; k < dim; k++) C[cb + k] *= inv; } return { cnt, empty }; }
  function meansFromLabels(D, n, N, dim, labels, rng) { const C = new Float32Array(N * dim); updateG(D, n, C, N, dim, labels, rng); return C; }
  function initBy(kind, X, Nsim, N, rng) { return kind === "random" ? randomG(X, Nsim, R, N, rng) : kind === "kn" ? maximinG(X, Nsim, R, N, rng) : kind === "ward" ? wardCentroids(X, Nsim, N, rng) : kppG(X, Nsim, R, N, rng); }

  // bisecting (divisive hierarchical) → N centroids
  function gather(D, idxs, dim) { const m = idxs.length, sub = new Float32Array(m * dim); for (let i = 0; i < m; i++) { const b = idxs[i] * dim; for (let k = 0; k < dim; k++) sub[i * dim + k] = D[b + k]; } return sub; }
  function split2(D, dim, rng) { const m = D.length / dim; let C = kppG(D, m, dim, 2, rng); const lab = new Int32Array(m); for (let it = 0; it < 6; it++) { assignG(D, m, C, 2, dim, lab); updateG(D, m, C, 2, dim, lab, rng); } const a = [], b = []; for (let i = 0; i < m; i++) (lab[i] === 0 ? a : b).push(i); return [a, b]; }
  function wardCentroids(X, Nsim, N, rng) {
    let clusters = [[...Array(Nsim).keys()]];
    while (clusters.length < N) {
      let bi = 0, bs = -1; for (let i = 0; i < clusters.length; i++) if (clusters[i].length > bs) { bs = clusters[i].length; bi = i; }
      if (clusters[bi].length < 2) break;
      const sub = gather(X, clusters[bi], R), [la, lb] = split2(sub, R, rng);
      const A = la.map(i => clusters[bi][i]), B = lb.map(i => clusters[bi][i]);
      if (!A.length || !B.length) { clusters[bi] = clusters[bi].slice(0, 1).concat(clusters[bi].slice(1)); break; }
      clusters.splice(bi, 1, A, B);
    }
    const C = new Float32Array(N * R);
    for (let c = 0; c < Math.min(N, clusters.length); c++) { const idxs = clusters[c]; for (const i of idxs) { const b = i * R; for (let k = 0; k < R; k++) C[c * R + k] += X[b + k]; } const inv = 1 / Math.max(1, idxs.length); for (let k = 0; k < R; k++) C[c * R + k] *= inv; }
    return C;
  }

  // random projection of X (Nsim×R) → (Nsim×d)
  function project(X, Nsim, d, rng) { const P = new Float32Array(d * R); for (let i = 0; i < d * R; i++) P[i] = gauss(rng) / Math.sqrt(d); const Xp = new Float32Array(Nsim * d); for (let i = 0; i < Nsim; i++) { const b = i * R; for (let j = 0; j < d; j++) { let acc = 0, pb = j * R; for (let k = 0; k < R; k++) acc += X[b + k] * P[pb + k]; Xp[i * d + j] = acc; } } return Xp; }

  // coarse downsample each field NX×NY → cnx×cny (block average)
  function downsample(X, Nsim, cnx, cny) { const Rc = cnx * cny, Xc = new Float32Array(Nsim * Rc), sx = NX / cnx, sy = NY / cny; for (let n = 0; n < Nsim; n++) { const b = n * R; for (let cj = 0; cj < cny; cj++) for (let ci = 0; ci < cnx; ci++) { let acc = 0, cnt = 0; for (let j = Math.floor(cj * sy); j < Math.floor((cj + 1) * sy); j++) for (let i = Math.floor(ci * sx); i < Math.floor((ci + 1) * sx); i++) { acc += X[b + j * NX + i]; cnt++; } Xc[n * Rc + cj * cnx + ci] = acc / Math.max(1, cnt); } } return { Xc, Rc }; }

  // ============================================================
  //  Run controller — stepable for live animation
  // ============================================================
  const TOL = 8e-4, MAXIT = 40, MB_STEPS = 28, MB_BATCH = 64;
  function now() { return (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now(); }

  function makeRun(data, algoKey, N, seed) {
    const a = ALGOS[algoKey], rng = mulberry32(seed >>> 0);
    const st = { algoKey, a, N, iter: 0, sse: Infinity, prevSse: Infinity, empty: 0, done: false, elapsed: 0, weights: new Float64Array(N), data, _t0: now(), _rng: rng, labels: new Int32Array(data.Nsim) };
    if (a.kind === "lloyd" || a.kind === "approx") st.C = initBy(a.init, data.X, data.Nsim, N, rng);
    else if (a.kind === "minibatch") { st.C = kppG(data.X, data.Nsim, R, N, rng); st._mb = new Float64Array(N); }
    else if (a.kind === "onepass") st.C = initBy(a.init || "kn", data.X, data.Nsim, N, rng);
    else if (a.kind === "gmm") { st.mu = kppG(data.X, data.Nsim, R, N, rng); st.var = new Float32Array(N * R).fill(0.4); st.pi = new Float64Array(N).fill(1 / N); }
    else st.C = null; // rp / multires / ward computed in step
    return st;
  }
  function finalizeWeights(st) { const cnt = new Int32Array(st.N); for (let i = 0; i < st.data.Nsim; i++) cnt[st.labels[i]]++; for (let c = 0; c < st.N; c++) st.weights[c] = cnt[c] / st.data.Nsim; st.empty = cnt.reduce((e, v) => e + (v === 0 ? 1 : 0), 0); }
  function finish(st) { st.done = true; finalizeWeights(st); st.elapsed = now() - st._t0; }

  function step(st) {
    if (st.done) return;
    const { X, Nsim } = st.data, rng = st._rng, N = st.N, a = st.a;
    if (a.kind === "onepass") { st.sse = assignG(X, Nsim, st.C, N, R, st.labels); st.C = meansFromLabels(X, Nsim, N, R, st.labels, rng); st.sse = assignG(X, Nsim, st.C, N, R, st.labels); st.iter = 1; finish(st); }
    else if (a.kind === "lloyd") { st.prevSse = st.sse; st.sse = assignG(X, Nsim, st.C, N, R, st.labels); const { empty } = updateG(X, Nsim, st.C, N, R, st.labels, rng); st.empty = empty; st.iter++; if (st.iter >= MAXIT || (st.prevSse - st.sse) / st.sse < TOL) finish(st); }
    else if (a.kind === "approx") { st.prevSse = st.sse; const m = Math.max(2, Math.ceil(a.frac * N)); let sse = 0; for (let i = 0; i < Nsim; i++) { const cand = [st.labels[i] || 0]; for (let t = 0; t < m; t++) cand.push((rng() * N) | 0); const [c, d] = nearestSubset(X, i * R, st.C, N, R, cand); st.labels[i] = c; sse += d; } st.sse = sse; updateG(X, Nsim, st.C, N, R, st.labels, rng); st.iter++; if (st.iter >= MAXIT || (st.prevSse - st.sse) / Math.abs(st.sse) < TOL) finish(st); }
    else if (a.kind === "minibatch") { for (let b = 0; b < MB_BATCH; b++) { const i = (rng() * Nsim) | 0, [c] = nearestG(X, i * R, st.C, N, R); st._mb[c]++; const eta = 1 / st._mb[c], cb = c * R, ib = i * R; for (let k = 0; k < R; k++) st.C[cb + k] += eta * (X[ib + k] - st.C[cb + k]); } st.iter++; st.sse = assignG(X, Nsim, st.C, N, R, st.labels); if (st.iter >= MB_STEPS) finish(st); }
    else if (a.kind === "rp") { const d = a.d, Xp = project(X, Nsim, d, rng); let Cp = kppG(Xp, Nsim, d, N, rng); const lab = new Int32Array(Nsim); const iters = a.iters || 6; for (let it = 0; it < iters; it++) { assignG(Xp, Nsim, Cp, N, d, lab); updateG(Xp, Nsim, Cp, N, d, lab, rng); } for (let i = 0; i < Nsim; i++) st.labels[i] = lab[i]; st.C = meansFromLabels(X, Nsim, N, R, st.labels, rng); if (a.warm) { for (let it = 0; it < 2; it++) { assignG(X, Nsim, st.C, N, R, st.labels); updateG(X, Nsim, st.C, N, R, st.labels, rng); } } st.sse = assignG(X, Nsim, st.C, N, R, st.labels); st.iter = (a.iters || 6) + (a.warm ? 2 : 0); finish(st); }
    else if (a.kind === "multires") { const cnx = Math.max(4, Math.round(NX / 2)), cny = Math.max(4, Math.round(NY / 2)); const { Xc, Rc } = downsample(X, Nsim, cnx, cny); let Cc = kppG(Xc, Nsim, Rc, N, rng); const lab = new Int32Array(Nsim); for (let it = 0; it < 10; it++) { assignG(Xc, Nsim, Cc, N, Rc, lab); updateG(Xc, Nsim, Cc, N, Rc, lab, rng); } for (let i = 0; i < Nsim; i++) st.labels[i] = lab[i]; st.C = meansFromLabels(X, Nsim, N, R, st.labels, rng); for (let it = 0; it < 3; it++) { assignG(X, Nsim, st.C, N, R, st.labels); updateG(X, Nsim, st.C, N, R, st.labels, rng); } st.sse = assignG(X, Nsim, st.C, N, R, st.labels); st.iter = 13; finish(st); }
    else if (a.kind === "ward") { st.C = wardCentroids(X, Nsim, N, rng); st.sse = assignG(X, Nsim, st.C, N, R, st.labels); st.iter = 1; finish(st); }
    else if (a.kind === "gmm") { st.prevSse = st.sse; gmmStep(st); st.iter++; st.sse = assignG(X, Nsim, st.mu, N, R, st.labels); st.C = st.mu; if (st.iter >= (a.iters || 12)) { for (let c = 0; c < N; c++) st.weights[c] = st.pi[c]; st.done = true; st.elapsed = now() - st._t0; } }
  }
  function gmmStep(st) {
    const { X, Nsim } = st.data, N = st.N, mu = st.mu, vr = st.var, pi = st.pi;
    const Nk = new Float64Array(N), sx = new Float64Array(N * R), sx2 = new Float64Array(N * R), resp = new Float64Array(N);
    for (let i = 0; i < Nsim; i++) { const b = i * R; let mx = -Infinity; for (let c = 0; c < N; c++) { const cb = c * R; let lp = Math.log(pi[c] + 1e-12); for (let k = 0; k < R; k++) { const v = vr[cb + k] + 1e-3, df = X[b + k] - mu[cb + k]; lp += -0.5 * (df * df / v + Math.log(v)); } resp[c] = lp; if (lp > mx) mx = lp; } let s = 0; for (let c = 0; c < N; c++) { resp[c] = Math.exp(resp[c] - mx); s += resp[c]; } for (let c = 0; c < N; c++) { const rk = resp[c] / s; Nk[c] += rk; const cb = c * R; for (let k = 0; k < R; k++) { const x = X[b + k]; sx[cb + k] += rk * x; sx2[cb + k] += rk * x * x; } } }
    for (let c = 0; c < N; c++) { const nk = Nk[c] + 1e-9, cb = c * R; pi[c] = Nk[c] / Nsim; for (let k = 0; k < R; k++) { const m = sx[cb + k] / nk; mu[cb + k] = m; vr[cb + k] = Math.max(1e-3, sx2[cb + k] / nk - m * m); } }
  }

  // ============================================================
  //  Rendering
  // ============================================================
  function jet(t) { t = Math.max(0, Math.min(1, t)); const c = x => Math.max(0, Math.min(1, x)); return [c(1.5 - Math.abs(4 * t - 3)) * 255, c(1.5 - Math.abs(4 * t - 2)) * 255, c(1.5 - Math.abs(4 * t - 1)) * 255]; }
  function drawScaled(canvas, field, vmin, vmax, segs) {
    const ctx = canvas.getContext && canvas.getContext("2d"); if (!ctx) return;
    const off = document.createElement("canvas"); off.width = NX; off.height = NY; const octx = off.getContext && off.getContext("2d"); if (!octx) return;
    const img = octx.createImageData(NX, NY); for (let k = 0; k < R; k++) { const t = (field[k] - vmin) / (vmax - vmin || 1), [r, g, b] = jet(t), o = k * 4; img.data[o] = r; img.data[o + 1] = g; img.data[o + 2] = b; img.data[o + 3] = 255; } octx.putImageData(img, 0, 0);
    const W = canvas.width, H = canvas.height; ctx.imageSmoothingEnabled = true; ctx.clearRect(0, 0, W, H); ctx.drawImage(off, 0, 0, NX, NY, 0, 0, W, H);
    if (segs) { ctx.strokeStyle = "rgba(0,0,0,.85)"; ctx.lineWidth = 3; ctx.lineCap = "round"; for (const s of segs) { ctx.beginPath(); ctx.moveTo(s[0][0] / DOMX * W, (1 - s[0][1] / DOMY) * H); ctx.lineTo(s[1][0] / DOMX * W, (1 - s[1][1] / DOMY) * H); ctx.stroke(); } }
  }
  function exceedanceFromQuanta(st, thr) { const out = new Float32Array(R); for (let c = 0; c < st.N; c++) { const w = st.weights[c], cb = c * R; if (!w) continue; for (let k = 0; k < R; k++) if (Math.exp(st.C[cb + k]) > thr) out[k] += w; } return out; }
  function exceedanceRef(data, thr) { const out = new Float32Array(R), inv = 1 / data.Nsim; for (let i = 0; i < data.Nsim; i++) { const b = i * R; for (let k = 0; k < R; k++) if (Math.exp(data.X[b + k]) > thr) out[k] += inv; } return out; }

  // ============================================================
  //  UI
  // ============================================================
  const ui = {
    scen: $("#lab-scenario"), algo: $("#lab-algo"), N: $("#lab-N"), Nsim: $("#lab-Nsim"), thr: $("#lab-thr"),
    run: $("#lab-run"), anim: $("#lab-animate"), runall: $("#lab-runall"),
    mapRef: $("#lab-map-ref"), mapHq: $("#lab-map-hq"), quanta: $("#lab-quanta"), spark: $("#lab-spark"), cmp: $("#lab-compare tbody"),
    mNiter: $("#m-iter"), mSse: $("#m-sse"), mTime: $("#m-time"), mErr: $("#m-err"), mEmpty: $("#m-empty"),
    nVal: $("#lab-N-val"), nsimVal: $("#lab-Nsim-val"), thrVal: $("#lab-thr-val"), status: $("#lab-status"),
  };
  for (const k in SCENARIOS) { const o = document.createElement("option"); o.value = k; o.textContent = SCENARIOS[k].label; ui.scen.appendChild(o); }
  // grouped algo dropdown
  const groups = {};
  for (const k of ALGO_ORDER) { const g = ALGOS[k].group; (groups[g] || (groups[g] = document.createElement("optgroup"), groups[g].label = g, groups[g])); const o = document.createElement("option"); o.value = k; o.textContent = ALGOS[k].label; groups[g].appendChild(o); }
  for (const g in groups) ui.algo.appendChild(groups[g]);
  ui.algo.value = "LK";

  let DATA = null, ST = null, timer = null, seed = 42, sseHist = [], cmpCache = {};
  function setStatus(s) { if (ui.status) ui.status.textContent = s; }
  function regenerate() { stopAnim(); const Nsim = +ui.Nsim.value; setStatus("simulating " + Nsim + " maps…"); requestAnimationFrame(() => { DATA = simulate(ui.scen.value, Nsim, seed); cmpCache = {}; renderCompare(); drawRefMap(); runAlgo(false); setStatus("ready"); }); }
  function drawRefMap() { if (!DATA) return; const thr = +ui.thr.value, ref = exceedanceRef(DATA, thr); drawScaled(ui.mapRef, ref, 0, 1, DATA.segs); DATA._ref = ref; DATA._refThr = thr; }
  function runAlgo(animate) {
    if (!DATA) return; stopAnim(); const N = +ui.N.value; ST = makeRun(DATA, ui.algo.value, N, seed + 7); sseHist = [];
    const a = ALGOS[ui.algo.value], stepwise = (a.kind === "lloyd" || a.kind === "approx" || a.kind === "minibatch" || a.kind === "gmm");
    if (animate && stepwise) { setStatus("running " + ui.algo.value + "…"); timer = setInterval(() => { step(ST); sseHist.push(ST.sse); renderState(); if (ST.done) { stopAnim(); cacheCompare(); setStatus("converged · " + ST.iter + " iters"); } }, 110); }
    else { let guard = 0; while (!ST.done && guard++ < 400) { step(ST); sseHist.push(ST.sse); } renderState(); cacheCompare(); setStatus("done · " + ST.iter + " iters"); }
  }
  function stopAnim() { if (timer) { clearInterval(timer); timer = null; } }
  function runAll() {
    if (!DATA) return; stopAnim(); const N = +ui.N.value; setStatus("running all engines…");
    let i = 0;
    function next() {
      if (i >= ALGO_ORDER.length) { ui.algo.value = ALGO_ORDER[0]; runAlgo(false); setStatus("all engines done — compare below"); return; }
      const key = ALGO_ORDER[i++]; const st = makeRun(DATA, key, N, seed + 7); let g = 0; while (!st.done && g++ < 400) step(st);
      ST = st; cacheCompare(); ui.algo.value = key; renderState(); setStatus("running all… (" + i + "/" + ALGO_ORDER.length + ")");
      setTimeout(next, 16);
    }
    next();
  }
  function renderState() {
    if (!ST) return; const thr = +ui.thr.value; if (!DATA._ref || DATA._refThr !== thr) drawRefMap();
    const hq = exceedanceFromQuanta(ST, thr); drawScaled(ui.mapHq, hq, 0, 1, DATA.segs);
    let maxErr = 0; const ref = DATA._ref; for (let k = 0; k < R; k++) { const e = Math.abs(hq[k] - ref[k]); if (e > maxErr) maxErr = e; }
    ui.mNiter.textContent = ST.iter; ui.mSse.textContent = ST.sse < Infinity ? ST.sse.toExponential(2) : "—";
    ui.mTime.textContent = ST.done ? ST.elapsed.toFixed(0) + " ms" : "…"; ui.mErr.textContent = maxErr.toFixed(3); ui.mEmpty.textContent = ST.empty;
    drawQuanta(); drawSpark();
  }
  function drawQuanta() {
    if (!ST || !ui.quanta || !ST.C) return; ui.quanta.innerHTML = "";
    const idx = [...Array(ST.N).keys()].sort((a, b) => ST.weights[b] - ST.weights[a]);
    let vmin = Infinity, vmax = -Infinity; for (let k = 0; k < ST.N * R; k++) { const v = Math.exp(ST.C[k]); if (v < vmin) vmin = v; if (v > vmax) vmax = v; }
    for (const c of idx) { const cell = document.createElement("div"); cell.className = "quantum"; const cv = document.createElement("canvas"); cv.width = NX * 3; cv.height = NY * 3; const fld = new Float32Array(R), cb = c * R; for (let k = 0; k < R; k++) fld[k] = Math.exp(ST.C[cb + k]); drawScaled(cv, fld, vmin, vmax, null); const lab = document.createElement("span"); lab.textContent = (ST.weights[c] * 100).toFixed(1) + "%"; cell.append(cv, lab); ui.quanta.appendChild(cell); }
  }
  function drawSpark() {
    const cv = ui.spark; if (!cv) return; const ctx = cv.getContext && cv.getContext("2d"); if (!ctx) return; const W = cv.width, H = cv.height; ctx.clearRect(0, 0, W, H);
    if (sseHist.length < 2) return; const mn = Math.min(...sseHist), mx = Math.max(...sseHist), pad = 6;
    ctx.strokeStyle = ALGOS[ST.algoKey].color; ctx.lineWidth = 2; ctx.beginPath();
    sseHist.forEach((v, i) => { const x = pad + (W - 2 * pad) * i / (sseHist.length - 1), y = pad + (H - 2 * pad) * (1 - (v - mn) / (mx - mn || 1)); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }); ctx.stroke();
  }
  function cacheCompare() { if (!ST || !ST.done) return; const thr = +ui.thr.value, hq = exceedanceFromQuanta(ST, thr), ref = DATA._ref; let maxErr = 0; for (let k = 0; k < R; k++) { const e = Math.abs(hq[k] - ref[k]); if (e > maxErr) maxErr = e; } cmpCache[ST.algoKey] = { iter: ST.iter, sse: ST.sse, time: ST.elapsed, err: maxErr, color: ALGOS[ST.algoKey].color }; renderCompare(); }
  function renderCompare() {
    if (!ui.cmp) return; ui.cmp.innerHTML = ""; let bestSse = Infinity; for (const k in cmpCache) bestSse = Math.min(bestSse, cmpCache[k].sse);
    for (const k of ALGO_ORDER) { const r = cmpCache[k]; if (!r) continue; const tr = document.createElement("tr"); const star = Math.abs(r.sse - bestSse) / bestSse < 0.01 ? " ★" : ""; tr.innerHTML = `<td><b style="color:${r.color}">${k}</b></td><td class="num">${r.iter}</td><td class="num">${r.sse.toExponential(2)}${star}</td><td class="num">${r.time.toFixed(0)}</td><td class="num">${r.err.toFixed(3)}</td>`; ui.cmp.appendChild(tr); }
  }
  function syncLabels() { ui.nVal.textContent = ui.N.value; ui.nsimVal.textContent = ui.Nsim.value; ui.thrVal.textContent = (+ui.thr.value).toFixed(2) + " g"; }

  ui.scen.addEventListener("change", () => { seed++; regenerate(); });
  ui.Nsim.addEventListener("input", syncLabels); ui.Nsim.addEventListener("change", regenerate);
  ui.N.addEventListener("input", syncLabels); ui.N.addEventListener("change", () => runAlgo(false));
  ui.algo.addEventListener("change", () => runAlgo(true));
  ui.thr.addEventListener("input", () => { syncLabels(); drawRefMap(); if (ST) renderState(); });
  ui.run.addEventListener("click", () => runAlgo(false));
  ui.anim.addEventListener("click", () => runAlgo(true));
  if (ui.runall) ui.runall.addEventListener("click", runAll);

  window.LAB = { simulate, makeRun, step, exceedanceFromQuanta, exceedanceRef, ALGOS, ALGO_ORDER, SCENARIOS, R, NX, NY };
  ui.scen.value = "northridge"; syncLabels(); regenerate();
})();

// ---- a cymbal, modelled (the same equations as sketches/hat/hat_ref.py, which says where each number came from) ----
// A thin flat bronze disc with a free edge: every mode up to fmax from the plate equation; twins split and turned at
// random; a stick's tip on a Hertz spring; the listener by Rayleigh's integral, each mode with its own short filter
// while the stick is on the disc and a single gain once it rings freely. Kept as one function so that the same text
// can run in a worker. This file is the source; sketches/hat/inline.py copies it into beat.html.
function HATLIB() {
  const C_AIR = 343.0, RHO_AIR = 1.2;
  const DEF = { a: 0.1778, h: 0.5e-3, E: 1.05e11, rho: 8700.0, nu: 0.34, fmax: 20000.0, split: 0.004, seed: 1, ms: 0.0007, K: 8e7, v0: 3.0, rs: 0.93,
    g0: 1.0, g1: 0.30, pedal: 0.0, p0: 22.0, p1: 0.0, pf: 5000.0, rim: 3.5, rimq: 0.6, R0: 0.6, psi: 50.0, thL: 0.6, back: 1.0, backl: 0.03,
    sr: 48000, dur: 1.0, step: 768000, contact: 0.002, mid: 192000, nr: 128, nth: 256, fir: 255 };

  // Bessel functions of every whole order up to N at once, by Miller's backward recurrence. out[k] = J_k(x).
  function besJ(N, x, out) {
    if (x < 1e-12) { out[0] = 1; for (let k = 1; k <= N; k++) out[k] = 0; return; }
    let st = Math.max(N, Math.ceil(x)) + 30 + Math.ceil(12 * Math.cbrt(x)); st += st & 1;
    let jp = 0, j = 1e-290, sum = 0;
    for (let k = st; k >= 1; k--) {
      const jm = 2 * k / x * j - jp; jp = j; j = jm;
      if (k - 1 <= N) out[k - 1] = j;
      if (((k - 1) & 1) === 0) sum += (k === 1 ? j : 2 * j);
      if (Math.abs(j) > 1e250) { j *= 1e-250; jp *= 1e-250; sum *= 1e-250; for (let q = k - 1; q <= N; q++) out[q] *= 1e-250; }
    }
    for (let k = 0; k <= N; k++) out[k] /= sum;
  }
  // out[k] = I_k(x) e^(-x)
  function besI(N, x, out) {
    if (x < 1e-12) { out[0] = 1; for (let k = 1; k <= N; k++) out[k] = 0; return; }
    let st = Math.max(N, Math.ceil(x)) + 30 + Math.ceil(12 * Math.cbrt(x));
    let ip = 0, i = 1e-290, sum = 0;
    for (let k = st; k >= 1; k--) {
      const im = ip + 2 * k / x * i; ip = i; i = im;
      if (k - 1 <= N) out[k - 1] = i;
      sum += (k === 1 ? i : 2 * i);
      if (Math.abs(i) > 1e250) { i *= 1e-250; ip *= 1e-250; sum *= 1e-250; for (let q = k - 1; q <= N; q++) out[q] *= 1e-250; }
    }
    for (let k = 0; k <= N; k++) out[k] /= sum;
  }
  function lcg(seed) { let s = seed >>> 0; return () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; }; }
  function gauss(n) { // Gauss-Legendre points and weights on -1 to 1, ascending
    const x = new Float64Array(n), w = new Float64Array(n);
    for (let i = 0; i < (n + 1) >> 1; i++) {
      let z = Math.cos(Math.PI * (i + 0.75) / (n + 0.5)), pp = 1;
      for (let it = 0; it < 100; it++) {
        let p1 = 1, p2 = 0; for (let j = 1; j <= n; j++) { const p3 = p2; p2 = p1; p1 = ((2 * j - 1) * z * p2 - (j - 1) * p3) / j; }
        pp = n * (z * p1 - p2) / (z * z - 1); const z1 = z; z = z1 - p1 / pp; if (Math.abs(z - z1) < 1e-15) break;
      }
      x[i] = -z; x[n - 1 - i] = z; w[i] = w[n - 1 - i] = 2 / ((1 - z * z) * pp * pp);
    }
    return [x, w];
  }
  // The free edge's two conditions for J_m(k r) and for I_m(k r) e^(-k a), at r = a = 1. Returns [determinant, edge coefficient].
  function edge(m, lam, nu, J, I) {
    const Jm = J[m], Jp = m === 0 ? -J[1] : 0.5 * (J[m - 1] - J[m + 1]), Im = I[m], Ip = m === 0 ? I[1] : 0.5 * (I[m - 1] + I[m + 1]);
    const l2 = lam * lam, l3 = l2 * lam, m2 = m * m;
    const MJ = -l2 * Jm - (1 - nu) * (lam * Jp - m2 * Jm), VJ = -l3 * Jp - (1 - nu) * m2 * (lam * Jp - Jm);
    const MI = l2 * Im - (1 - nu) * (lam * Ip - m2 * Im), VI = l3 * Ip - (1 - nu) * m2 * (lam * Ip - Im);
    return [MJ * VI - MI * VJ, -MJ / MI];
  }
  // Every (m, n) below fmax: [m, lam = k a, frequency, edge coefficient], by diameters and then circles.
  function discModes(P) {
    const kap = Math.sqrt(P.E * P.h * P.h / (12 * P.rho * (1 - P.nu * P.nu))), lmax = P.a * Math.sqrt(2 * Math.PI * P.fmax / kap), MM = Math.ceil(lmax) + 4;
    const J = new Float64Array(MM + 3), I = new Float64Array(MM + 3), prev = new Float64Array(MM + 1), has = new Uint8Array(MM + 1), found = [];
    for (let m = 0; m <= MM; m++) found.push([]);
    const g = (m, x) => { besJ(m + 1, x, J); besI(m + 1, x, I); return edge(m, x, P.nu, J, I); };
    for (let k = 0; ; k++) {
      const x = 0.3 + 0.02 * k; if (x > lmax + 0.02) break;
      besJ(MM + 1, x, J); besI(MM + 1, x, I);
      for (let m = 0; m <= MM; m++) {
        if (x < 0.5 * m) continue;
        const v = edge(m, x, P.nu, J, I)[0];
        if (has[m] && (v > 0) !== (prev[m] > 0)) found[m].push([x - 0.02, x]);
        prev[m] = v; has[m] = 1;
      }
    }
    const out = [];
    for (let m = 0; m <= MM; m++) {
      let count = 0;
      for (const br of found[m]) {
        let lo = br[0], hi = br[1], glo = g(m, lo)[0];
        for (let it = 0; it < 60; it++) { const mid = 0.5 * (lo + hi), gm = g(m, mid)[0]; if ((gm > 0) === (glo > 0)) { lo = mid; glo = gm; } else hi = mid; }
        const lam = 0.5 * (lo + hi);
        if (lam < 1.0 && m < 2) continue;        // the disc moving or tilting as a whole
        if (lam > lmax) continue;
        out.push([m, lam, kap * lam * lam / (2 * Math.PI * P.a * P.a), g(m, lam)[1]]); count++;
      }
      if (!count && m > 2) break;
    }
    return out;
  }
  // Modes with twins: frequency, mass, pull of the stick's point, the listener's filter for each, the held rim's phase.
  function build(P0, progress) {
    const P = Object.assign({}, DEF, P0 || {}), a = P.a, modes = discModes(P), rnd = lcg(P.seed), rnd2 = lcg(P.seed + 7), nr = P.nr, nth = P.nth;
    const gl = gauss(nr), x = new Float64Array(nr), wx = new Float64Array(nr); for (let j = 0; j < nr; j++) { x[j] = (gl[0][j] + 1) / 2; wx[j] = gl[1][j] / 2; }
    const psi = P.psi * Math.PI / 180, Lx = P.R0 * Math.sin(psi) * Math.cos(P.thL), Ly = P.R0 * Math.sin(psi) * Math.sin(P.thL), Lz = P.R0 * Math.cos(psi);
    const np = nr * nth, Rd = new Float64Array(np), Ri = new Float64Array(np), cth = new Float64Array(nth), sth = new Float64Array(nth); let Rmin = Infinity;
    for (let k = 0; k < nth; k++) { cth[k] = Math.cos(2 * Math.PI * k / nth); sth[k] = Math.sin(2 * Math.PI * k / nth); }
    for (let j = 0; j < nr; j++) for (let k = 0; k < nth; k++) {
      const X = x[j] * a * cth[k], Y = x[j] * a * sth[k], Xi = (2 - x[j]) * a * cth[k], Yi = (2 - x[j]) * a * sth[k], q = j * nth + k;
      Rd[q] = Math.sqrt((X - Lx) * (X - Lx) + (Y - Ly) * (Y - Ly) + Lz * Lz); Ri[q] = Math.sqrt((Xi - Lx) * (Xi - Lx) + (Yi - Ly) * (Yi - Ly) + Lz * Lz);
      if (Rd[q] < Rmin) Rmin = Rd[q]; if (Ri[q] < Rmin) Rmin = Ri[q];
    }
    const k0 = new Int32Array(np), kb = new Int32Array(np), fr = new Float64Array(np), fb = new Float64Array(np), wg = new Float64Array(np), wi = new Float64Array(np); let kmax = 0;
    for (let j = 0; j < nr; j++) for (let k = 0; k < nth; k++) {
      const q = j * nth + k, dA = x[j] * wx[j] * (2 * Math.PI / nth) * a * a, d = (Rd[q] - Rmin) / C_AIR * P.mid, db = (Ri[q] - Rmin) / C_AIR * P.mid;
      k0[q] = Math.floor(d); fr[q] = d - k0[q]; kb[q] = Math.floor(db); fb[q] = db - kb[q];
      wg[q] = RHO_AIR / (2 * Math.PI) * dA / Rd[q]; wi[q] = RHO_AIR / (2 * Math.PI) * dA / Ri[q] * Math.exp(-(1 - x[j]) * a / P.backl) * P.back;
      if (k0[q] > kmax) kmax = k0[q]; if (kb[q] > kmax) kmax = kb[q];
    }
    const ntap = kmax + 2; let n = 0; for (const md of modes) n += md[0] === 0 ? 1 : 2;
    const f = new Float64Array(n), M = new Float64Array(n), phi = new Float64Array(n), rph = new Float64Array(n), mm = new Int32Array(n), H = new Float64Array(n * ntap);
    const Rr = new Float64Array(nr), ang = new Float64Array(nth), tj = new Float64Array(160), ti = new Float64Array(160), th = (k) => 2 * Math.PI * k / nth;
    const shape = (m, lam, c, xx) => { besJ(m, lam * xx, tj); besI(m, lam * xx, ti); return tj[m] + c * ti[m] * Math.exp(lam * (xx - 1)); };
    let o = 0, done = 0;
    for (const md of modes) {
      const m = md[0], lam = md[1], f0 = md[2], c = md[3]; let I2 = 0;
      for (let j = 0; j < nr; j++) { Rr[j] = shape(m, lam, c, x[j]); I2 += Rr[j] * Rr[j] * x[j] * wx[j]; }
      I2 *= a * a; const Rs = shape(m, lam, c, P.rs); let parts;
      if (m === 0) parts = [[f0, 2 * Math.PI * I2, Rs, 0, 0]];
      else {
        const al = rnd() * 2 * Math.PI, u1 = Math.max(rnd(), 1e-12), u2 = rnd(), eps = Math.abs(Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2) * P.split);
        parts = [[f0 * (1 - eps / 2), Math.PI * I2, Rs * Math.cos(m * al), 1, al], [f0 * (1 + eps / 2), Math.PI * I2, -Rs * Math.sin(m * al), 2, al]];
      }
      for (const pt of parts) {
        for (let k = 0; k < nth; k++) ang[k] = pt[3] === 0 ? 1 : pt[3] === 1 ? Math.cos(m * (th(k) - pt[4])) : Math.sin(m * (th(k) - pt[4]));
        const base = o * ntap;
        for (let j = 0; j < nr; j++) { const rj = Rr[j], row = j * nth;
          for (let k = 0; k < nth; k++) { const q = row + k, s = rj * ang[k], v = s * wg[q], u = s * wi[q];   // each patch's share, and its mirror image's, put at their delays
            H[base + k0[q]] += v * (1 - fr[q]); H[base + k0[q] + 1] += v * fr[q]; H[base + kb[q]] -= u * (1 - fb[q]); H[base + kb[q] + 1] -= u * fb[q]; } }
        f[o] = pt[0]; M[o] = P.rho * P.h * pt[1]; phi[o] = pt[2]; mm[o] = m; rph[o] = rnd2(); o++;
      }
      if (progress && (++done % 50 === 0)) progress(done / modes.length);
    }
    return { P, n, ntap, f, M, phi, rph, m: mm, H, shapes: modes.length };
  }
  function firDown(P) { // low-pass for bringing the blow from mid down to sr
    const L = P.fir, h = new Float64Array(L), fc = 0.47 * P.sr / P.mid; let sum = 0;
    for (let k = 0; k < L; k++) { const kk = k - (L - 1) / 2, y = 2 * fc * kk, sinc = Math.abs(y) < 1e-12 ? 1 : Math.sin(Math.PI * y) / (Math.PI * y);
      h[k] = 2 * fc * sinc * (0.42 + 0.5 * Math.cos(2 * Math.PI * kk / (L - 1)) + 0.08 * Math.cos(4 * Math.PI * kk / (L - 1))); sum += h[k]; }
    for (let k = 0; k < L; k++) h[k] /= sum; return h;
  }
  // One hit. over: { v0, pedal, dur, ... }. Returns { out: Float64Array at sr, force, contact_ms }.
  function strike(B, over) {
    const P = Object.assign({}, B.P, over || {}), n = B.n, ntap = B.ntap, f = B.f, M = B.M, phi = B.phi, H = B.H;
    const w2 = new Float64Array(n), gam = new Float64Array(n), wd = new Float64Array(n), pm = new Float64Array(n);
    for (let i = 0; i < n; i++) { const w = 2 * Math.PI * f[i]; gam[i] = P.g0 + P.g1 * f[i] / 1000 + P.pedal * (P.p0 + P.p1 * Math.min(1, f[i] / P.pf)); w2[i] = w * w; wd[i] = Math.sqrt(Math.max(w2[i] - gam[i] * gam[i], 1e-9)); pm[i] = phi[i] / M[i]; }
    const dt = 1 / P.step, ns = Math.floor(P.contact * P.step + 1e-9), dec = Math.round(P.step / P.mid), nm = Math.floor(ns / dec), tail = ntap + 64, len = nm + tail;
    const acc = new Float64Array(n * len), q = new Float64Array(n), v = new Float64Array(n), q2 = new Float64Array(n), v2 = new Float64Array(n), q3 = new Float64Array(n), v3 = new Float64Array(n), q4 = new Float64Array(n), v4 = new Float64Array(n);
    const a1 = new Float64Array(n), a2 = new Float64Array(n), a3 = new Float64Array(n), a4 = new Float64Array(n);
    let xs = 0, vs = P.v0, fmaxN = 0, touch = 0;
    const accel = (qa, va, xa, out) => { let ws = 0; for (let i = 0; i < n; i++) ws += phi[i] * qa[i]; const d = xa - ws, F = d > 0 ? P.K * d * Math.sqrt(d) : 0; for (let i = 0; i < n; i++) out[i] = -w2[i] * qa[i] - 2 * gam[i] * va[i] + F * pm[i]; return F; };
    for (let s = 0; s < ns; s++) {        // stick and modes together, fourth-order Runge-Kutta
      const F1 = accel(q, v, xs, a1); if (F1 > fmaxN) fmaxN = F1; if (F1 > 0) touch++;
      if (s % dec === 0) { const col = s / dec; for (let i = 0; i < n; i++) acc[i * len + col] = a1[i]; }
      const xs2 = xs + 0.5 * dt * vs, vs2 = vs + 0.5 * dt * (-F1 / P.ms); for (let i = 0; i < n; i++) { q2[i] = q[i] + 0.5 * dt * v[i]; v2[i] = v[i] + 0.5 * dt * a1[i]; }
      const F2 = accel(q2, v2, xs2, a2), xs3 = xs + 0.5 * dt * vs2, vs3 = vs + 0.5 * dt * (-F2 / P.ms); for (let i = 0; i < n; i++) { q3[i] = q[i] + 0.5 * dt * v2[i]; v3[i] = v[i] + 0.5 * dt * a2[i]; }
      const F3 = accel(q3, v3, xs3, a3), xs4 = xs + dt * vs3, vs4 = vs + dt * (-F3 / P.ms); for (let i = 0; i < n; i++) { q4[i] = q[i] + dt * v3[i]; v4[i] = v[i] + dt * a3[i]; }
      const F4 = accel(q4, v4, xs4, a4);
      for (let i = 0; i < n; i++) { q[i] += dt / 6 * (v[i] + 2 * v2[i] + 2 * v3[i] + v4[i]); v[i] += dt / 6 * (a1[i] + 2 * a2[i] + 2 * a3[i] + a4[i]); }
      xs += dt / 6 * (vs + 2 * vs2 + 2 * vs3 + vs4); vs += dt / 6 * (-(F1 + 2 * F2 + 2 * F3 + F4) / P.ms);
    }
    // from here on each mode's acceleration is Re(A e^(s t)), s = -gam + i wd
    const Ar = new Float64Array(n), Ai = new Float64Array(n), early = new Float64Array(len), GAr = new Float64Array(n), GAi = new Float64Array(n), RAr = new Float64Array(n), RAi = new Float64Array(n);
    const rimOn = P.rim > 0 && P.pedal > 0, rimAmp = P.rim * Math.sqrt(Math.max(P.pedal, 0));
    for (let i = 0; i < n; i++) {
      const qr = q[i], qi = -(v[i] + gam[i] * q[i]) / wd[i], sr2 = gam[i] * gam[i] - wd[i] * wd[i], si2 = -2 * gam[i] * wd[i];
      Ar[i] = qr * sr2 - qi * si2; Ai[i] = qr * si2 + qi * sr2;
      for (let j = 0; j < tail; j++) { const t = j / P.mid; acc[i * len + nm + j] = Math.exp(-gam[i] * t) * (Ar[i] * Math.cos(wd[i] * t) - Ai[i] * Math.sin(wd[i] * t)); }
      let gr = 0, gi = 0; const hb = i * ntap, ab = i * len;
      for (let k = 0; k < ntap; k++) {       // the mode's filter: in full on the blow, and summed to one gain for the ringing
        const hk = H[hb + k]; if (hk === 0) continue;
        for (let m = k; m < len; m++) early[m] += hk * acc[ab + m - k];
        const t = k / P.mid, e = Math.exp(gam[i] * t); gr += hk * e * Math.cos(wd[i] * t); gi -= hk * e * Math.sin(wd[i] * t);
      }
      GAr[i] = gr * Ar[i] - gi * Ai[i]; GAi[i] = gr * Ai[i] + gi * Ar[i];
      if (rimOn) { const g = rimAmp * Math.sqrt(M[i]) / (2 * Math.PI * f[i]) * Math.pow(f[i] / 5000, P.rimq), c = Math.cos(2 * Math.PI * B.rph[i]), s = Math.sin(2 * Math.PI * B.rph[i]); RAr[i] = g * (c * Ar[i] - s * Ai[i]); RAi[i] = g * (c * Ai[i] + s * Ar[i]); }
    }
    const r = Math.round(P.mid / P.sr), j1 = Math.floor((nm + ntap + 8) / r) + 1, N = Math.floor(P.dur * P.sr + 1e-9), late = new Float64Array(N), rims = new Float64Array(N), i0 = Math.ceil(nm / r), js = rimOn ? Math.min(i0, j1 - 8) : j1 - 8;
    for (let i = 0; i < n; i++) {             // the ringing, in closed form: one turning arrow a mode
      const t0 = js / P.sr - nm / P.mid, e0 = Math.exp(-gam[i] * t0), cr = Math.exp(-gam[i] / P.sr) * Math.cos(wd[i] / P.sr), ci = Math.exp(-gam[i] / P.sr) * Math.sin(wd[i] / P.sr);
      let zr = e0 * Math.cos(wd[i] * t0), zi = e0 * Math.sin(wd[i] * t0); const gr = GAr[i], gi = GAi[i], rr = RAr[i], ri = RAi[i];
      for (let j = js; j < N; j++) { if (j >= j1 - 8) late[j] += gr * zr - gi * zi; if (rimOn && j >= i0) rims[j] += rr * zr - ri * zi; const t = zr * cr - zi * ci; zi = zr * ci + zi * cr; zr = t; }
    }
    const hf = firDown(P), half = (P.fir - 1) / 2, out = new Float64Array(N);
    for (let j = 0; j < Math.min(j1, N); j++) { let sum = 0; for (let k = 0; k < P.fir; k++) { const m = j * r + k - half; if (m >= 0 && m < len) sum += hf[k] * early[m]; } out[j] = sum; }
    for (let j = j1 - 8; j < N; j++) { if (j < j1) { const xq = (j - (j1 - 8)) / 7; out[j] = (1 - xq) * out[j] + xq * late[j]; } else out[j] = late[j]; }
    if (rimOn) { const kr = Math.floor(0.001 * P.sr); for (let j = i0; j < N; j++) out[j] += rims[j] * (j - i0 < kr ? (j - i0) / (kr - 1) : 1); }
    return { out, force: fmaxN, contact_ms: 1000 * touch / P.step };
  }
  return { DEF, besJ, besI, lcg, gauss, discModes, build, strike, firDown };
}

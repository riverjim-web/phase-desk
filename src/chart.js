/* ───────── chart recorder: the patch rendered offline, each voice drawn as a spectrogram in its own ink ───────── */

// ref is the level drawn at full ink (the peak of one note with its fader at 0 dB); range is how far below that still marks the paper.
// ml, mr, head, gap and foot lay out the sheet, in units that a view scales by z.
const CHART = { sr: 16000, Q: 17, ref: 0.2, range: 46, ml: 46, mr: 44, head: 96, gap: 24, foot: 78 };
// Two views of the same sheet. One row is rowSec of sound at pps pixels a second and rowH pixels of log frequency.
// The close-up spends its pixels on the first minute and a half; the long view runs until the voices meet again.
// maxRows caps the length, and open is the length when no meeting is in sight.
const VIEWS = {
  close: { z: 2, pps: 200, rowSec: 10, rowH: 192, maxRows: 9, open: 9 },
  long: { z: 1, pps: 100, rowSec: 12, rowH: 96, maxRows: 16, open: 12 },
};
const INKS = { 0: [0.84, 0.42, 0.06], 1: [0.04, 0.5, 0.48], 2: [0.78, 0.2, 0.46], 3: [0.25, 0.35, 0.84], r: [0.22, 0.19, 0.16], room: [0.5, 0.52, 0.54], loop: [0.42, 0.47, 0.12] };
const PAPER = [244, 238, 222], CHART_INK = '#2a2622';

function offlineCtx(ch, frames, sr) {
  const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  return new OAC(ch, frames, sr);
}

// What to draw: which strips sound, how long until the voices meet again, and the span of pitch to show.
function chartPlan(patch, view) {
  const P = clone(patch), C = CHART, V = VIEWS[view] || VIEWS.close;
  const vsolo = P.voices.some((v) => v.on && v.solo), solo = vsolo || P.result.solo;
  const fed = [], chans = [];
  for (let i = 0; i < 4; i++) {
    const v = P.voices[i];
    if (v.on && !v.mute && (!vsolo || v.solo)) fed.push(i);
    if (v.on && !v.mute && (!solo || v.solo) && v.level > -59.5) chans.push(String(i));
  }
  const voices = chans.slice();
  if (!P.result.mute && (!solo || P.result.solo) && P.result.level > -59.5 && fed.length > 1) chans.push('r');
  if (!chans.length) return null;
  const strips = chans.slice();
  if (strips.some((k) => (k === 'r' ? P.result : P.voices[+k]).send > 0.001)) chans.push('room');
  if (P.loop && P.loop.on && strips.some((k) => ((k === 'r' ? P.result : P.voices[+k]).loop || 0) > 0.001)) chans.push('loop');

  const v = speedOf(P);
  let lo = Infinity, hi = 0;
  const span = (oct) => { for (const d of P.pattern) if (d != null) { const f = 440 * Math.pow(2, (degToMidi(P, d) + 12 * oct - 69) / 12) * v; if (f < lo) lo = f; if (f > hi) hi = f; } };
  for (const k of voices) span(P.voices[+k].oct);
  if (chans.indexOf('r') >= 0) for (const i of fed) span(P.voices[i].oct + P.result.oct);
  if (!(hi > 0)) return null;

  let sr = C.sr, probe;
  try { probe = offlineCtx(1, 256, sr); } catch (e) { probe = offlineCtx(1, 256, 44100); }
  sr = probe.sampleRate;
  // the forecast comes from a throwaway engine at the starting line, so the chart ends where the voices meet again
  const eng = createEngine(probe, probe.createGain(), { patch: clone(P) });
  eng.start(0); eng.schedule(0);
  const maxRows = sr > 24000 ? Math.ceil(V.maxRows / 2) : V.maxRows;   // a browser that only renders at full rate gets half the length
  const u = eng.predictUnison(maxRows * V.rowSec - 3);
  const rows = u ? clamp(Math.ceil((u.mid + 3) / V.rowSec), 4, maxRows) : Math.min(V.open, maxRows);
  // room above the top note for its strike, or for a bar's partial at four times its pitch (and ten times the lowest note's)
  const bars = strips.some((k) => isBar(k === 'r' ? P.result : P.voices[+k]));
  const fLo = lo / 1.3, fHi = Math.min(0.45 * sr, fLo * 45, Math.max(hi * 4.6, fLo * 8, bars ? lo * 11.5 : 0));
  return { P, V, sr, chans, rows, dur: rows * V.rowSec, fLo, fHi, unison: u ? u.mid : null };
}

// Render the plan through the real engine, ticked every 25 ms as the live page is. One mono channel per strip, after its fader.
async function chartAudio(plan, progress) {
  await loopReady;
  const n = plan.chans.length, ctx = offlineCtx(n, Math.ceil(plan.sr * plan.dur), plan.sr);
  const merger = ctx.createChannelMerger(n);
  merger.connect(ctx.destination);
  const eng = createEngine(ctx, ctx.createGain(), { patch: clone(plan.P) });
  plan.chans.forEach((k, c) => (k === 'room' ? eng.nodes.roomOut : k === 'loop' ? eng.loop().ret : eng.strips[k].fader).connect(merger, 0, c));
  const TICK = 0.025, ticks = Math.floor((plan.dur - 0.02) / TICK);
  let err = null;
  eng.start(0); eng.schedule(0);
  if (ctx.suspend && ctx.suspend.length) {
    for (let i = 1; i <= ticks; i++) {
      ctx.suspend(i * TICK).then(() => {
        try { if (!err) { eng.schedule(ctx.currentTime); if (progress && i % 40 === 0) progress(i * TICK); } } catch (e) { err = e; }
        ctx.resume();
      }, () => {});
    }
  } else for (let i = 1; i <= ticks; i++) eng.schedule(i * TICK);   // no way to pause the render: lay every note out first
  const p = ctx.startRendering();
  const buf = await (p && p.then ? p : new Promise((res) => { ctx.oncomplete = (e) => res(e.renderedBuffer); }));
  if (err) throw err;
  return plan.chans.map((k, c) => buf.getChannelData(c));
}

// Constant-Q analysis. Every band is a Hann window Q cycles long (110 ms at most), so low notes are sharp in pitch
// and high partials are sharp in time. Bands low enough are read from a copy of the signal at a quarter of the rate,
// and the lowest from a copy at a sixteenth: tier 0, 1 or 2.
function cqPlan(sr, fLo, fHi, nb, Q) {
  const bands = [];
  for (let k = 0; k < nb; k++) {
    const f = fLo * Math.pow(fHi / fLo, k / (nb - 1)), top = f * (1 + 1 / Q);
    const tier = top <= 0.55 * (sr / 32) ? 2 : top <= 0.55 * (sr / 8) ? 1 : 0, r = sr / [1, 4, 16][tier];
    const L = Math.max(8, Math.round(Math.min(Q / f, 0.11) * r)), re = new Float32Array(L), im = new Float32Array(L);
    let sw = 0;
    for (let n = 0; n < L; n++) sw += 0.5 - 0.5 * Math.cos((2 * Math.PI * (n + 0.5)) / L);
    for (let n = 0; n < L; n++) {
      const w = ((0.5 - 0.5 * Math.cos((2 * Math.PI * (n + 0.5)) / L)) * 2) / sw, ph = (2 * Math.PI * f * (n - L / 2)) / r;
      re[n] = w * Math.cos(ph); im[n] = w * Math.sin(ph);
    }
    bands.push({ f, tier, r, L, re, im });
  }
  return bands;
}
// a quarter of the rate, through a 33-tap low-pass centred on each output sample
function decimate4(x) {
  const T = 33, h = new Float32Array(T), m = Math.floor(x.length / 4), y = new Float32Array(m);
  let s = 0;
  for (let j = 0; j < T; j++) { const n = j - 16, a = (Math.PI * n) / 4; h[j] = (n ? Math.sin(a) / a : 1) * (0.54 - 0.46 * Math.cos((2 * Math.PI * j) / (T - 1))); s += h[j]; }
  for (let j = 0; j < T; j++) h[j] /= s;
  for (let i = 0; i < m; i++) {
    const c = 4 * i - 16, a = Math.max(0, -c), e = Math.min(T, x.length - c);
    let acc = 0;
    for (let j = a; j < e; j++) acc += h[j] * x[c + j];
    y[i] = acc;
  }
  return y;
}
// the signal at its own rate, a quarter and a sixteenth
function cqSources(x) { const x4 = decimate4(x); return [x, x4, decimate4(x4)]; }
// amplitudes for columns c0 to c1, one column per pixel, as out[(c - c0) * bands + k]; a steady sine reads as its own amplitude
function cqColumns(srcs, bands, pps, c0, c1, out) {
  const nb = bands.length;
  for (let c = c0; c < c1; c++) {
    const t = (c + 0.5) / pps, o = (c - c0) * nb;
    for (let k = 0; k < nb; k++) {
      const b = bands[k], src = srcs[b.tier], n0 = Math.round(t * b.r) - (b.L >> 1), kr = b.re, ki = b.im;
      const e = Math.min(b.L, src.length - n0);
      let re = 0, im = 0;
      for (let n = Math.max(0, -n0); n < e; n++) { const v = src[n0 + n]; re += v * kr[n]; im += v * ki[n]; }
      out[o + k] = Math.sqrt(re * re + im * im);
    }
  }
}

// Where things are on the sheet, in pixels of the finished picture.
function chartGeo(plan) {
  const C = CHART, V = plan.V, z = V.z, cols = Math.round(V.pps * V.rowSec);
  const top = (r) => (C.head + r * (V.rowH / z + C.gap) + 14) * z;
  const yOf = (f) => V.rowH - 1 - Math.round(((V.rowH - 1) * Math.log(f / plan.fLo)) / Math.log(plan.fHi / plan.fLo));
  return { cols, W: (C.ml + cols / z + C.mr) * z, H: (C.head + plan.rows * (V.rowH / z + C.gap) + C.foot) * z, top, yOf,
    xy(t, f) { const c = Math.floor(t * V.pps); return [C.ml * z + (c % cols), top(Math.floor(c / cols)) + yOf(f)]; } };
}

// Draw the chart row by row. step() is awaited between slices so the page, and the live scheduler, keep running.
// Lettering and rules are drawn in sheet units under a transform of z; the spectrogram itself is set pixel by pixel.
async function chartDraw(cv, plan, audio, info, step) {
  const C = CHART, V = plan.V, z = V.z, G = chartGeo(plan), cols = G.cols, nb = V.rowH, SL = Math.round(100 / z);
  const colsU = cols / z, rowU = nb / z, ups = V.pps / z;
  const typed = (px, bold) => (bold ? '700 ' : '400 ') + px + 'px "Courier Prime", "Courier New", ui-monospace, monospace';
  const fmtT = (s) => Math.floor(s / 60) + ':' + String(Math.round(s % 60)).padStart(2, '0');
  cv.width = G.W; cv.height = G.H;
  const g = cv.getContext('2d');
  g.setTransform(z, 0, 0, z, 0, 0);
  g.fillStyle = 'rgb(' + PAPER.join(',') + ')'; g.fillRect(0, 0, G.W / z, G.H / z);
  g.fillStyle = CHART_INK; g.textBaseline = 'alphabetic';

  // header: what this is, the patch in one line, and which ink is which
  g.font = '400 17px Michroma, "Avenir Next", "Segoe UI", sans-serif';
  g.fillText(('Phase Desk · ' + info.title).toUpperCase(), C.ml, 34);
  g.font = typed(13); g.textAlign = 'right';
  g.fillText(fmtT(plan.dur) + ' from unison', C.ml + colsU, 34);
  g.textAlign = 'left';
  g.fillText(info.line, C.ml, 57);
  let lx = C.ml;
  for (const k of plan.chans) {
    const ink = INKS[k];
    g.fillStyle = 'rgb(' + ink.map((c) => Math.round(c * 255)).join(',') + ')'; g.fillRect(lx, 70, 22, 11);
    g.fillStyle = CHART_INK; g.fillText(info.legend[k], lx + 28, 81);
    lx += 28 + g.measureText(info.legend[k]).width + 22;
  }

  const bands = cqPlan(plan.sr, plan.fLo, plan.fHi, nb, C.Q), srcs = [];
  for (const x of audio) { srcs.push(cqSources(x)); await step('reading the tape'); }
  const mags = new Float32Array(SL * nb), rgb = new Float32Array(cols * nb * 3), img = g.createImageData(cols, nb);
  const floor = C.ref * Math.pow(10, -C.range / 20);
  for (let r = 0; r < plan.rows; r++) {
    for (let q = 0; q < rgb.length; q += 3) { rgb[q] = PAPER[0]; rgb[q + 1] = PAPER[1]; rgb[q + 2] = PAPER[2]; }
    for (let c = 0; c < audio.length; c++) {
      const ink = INKS[plan.chans[c]], wgt = plan.chans[c] === 'room' ? 0.45 : plan.chans[c] === 'loop' ? 0.7 : 1;
      for (let c0 = 0; c0 < cols; c0 += SL) {
        cqColumns(srcs[c], bands, V.pps, r * cols + c0, r * cols + c0 + SL, mags);
        for (let x = 0; x < SL; x++) for (let k = 0; k < nb; k++) {
          const m = mags[x * nb + k];
          if (m <= floor) continue;
          let d = 1 + (20 * Math.log10(m / C.ref)) / C.range;
          d = (d > 1 ? 1 : d * Math.sqrt(d)) * wgt;
          const q = ((nb - 1 - k) * cols + c0 + x) * 3;
          rgb[q] *= 1 - d * (1 - ink[0]); rgb[q + 1] *= 1 - d * (1 - ink[1]); rgb[q + 2] *= 1 - d * (1 - ink[2]);
        }
        await step('drawing row ' + (r + 1) + ' of ' + plan.rows);
      }
    }
    for (let p = 0, q = 0; q < rgb.length; p += 4, q += 3) { img.data[p] = rgb[q]; img.data[p + 1] = rgb[q + 1]; img.data[p + 2] = rgb[q + 2]; img.data[p + 3] = 255; }
    const y0 = G.top(r) / z;
    g.putImageData(img, C.ml * z, G.top(r));
    g.strokeStyle = 'rgba(42,38,34,0.35)'; g.lineWidth = 1; g.strokeRect(C.ml - 0.5, y0 - 0.5, colsU + 1, rowU + 1);
    g.fillStyle = CHART_INK; g.font = typed(11); g.textAlign = 'right';
    g.fillText(fmtT(r * V.rowSec), C.ml - 7, y0 + 10);
    g.textAlign = 'left';
    for (let s = 0; s <= V.rowSec; s++) g.fillRect(C.ml + s * ups, y0 + rowU + 1, 1, s % 5 ? 3 : 6);
    // pitch ruler on the right: one tick for every note of the loop, with the lowest and highest named
    info.pitches.forEach((p, i) => {
      const y = y0 + G.yOf(p.f) / z, end = i === 0 || i === info.pitches.length - 1;
      g.fillRect(C.ml + colsU + 2, y, end ? 6 : 3, 1);
      if (end) g.fillText(p.name, C.ml + colsU + 10, y + 4);
    });
    // where every voice is together
    for (const tu of [0.1, plan.unison]) {
      if (tu == null || Math.floor((tu * V.pps) / cols) !== r) continue;
      const x = C.ml + (Math.floor(tu * V.pps) % cols) / z;
      g.beginPath(); g.moveTo(x - 4, y0 - 8); g.lineTo(x + 4, y0 - 8); g.lineTo(x, y0 - 2); g.fill();
      g.fillText('unison', x + 8, y0 - 3);
    }
  }

  g.fillStyle = CHART_INK; g.font = typed(12);
  const fy = G.H / z - C.foot + 22, hz = (f) => (f >= 1000 ? (f / 1000).toFixed(1) + ' kHz' : Math.round(f) + ' Hz');
  g.fillText('Read like a page: each row is ' + V.rowSec + ' s, left to right, then the next row down. The ticks under a row are seconds.', C.ml, fy);
  g.fillText('Up is higher pitch, on a log scale from ' + hz(plan.fLo) + ' to ' + hz(plan.fHi) + (info.tines ? '. A plucked tine also rings near 6 and near 17 times its pitch, briefly.' : info.kinds && info.kinds.length && info.kinds.every((k) => k === 'block') ? '. A struck block also rings near 2.2 times its pitch, briefly.' : info.kinds && info.kinds.length && info.kinds.every((k) => k === 'pair' || k === 'block') ? '. A struck stick also rings near 2.4 times its pitch, briefly.' : info.bars ? '. A struck bar also rings near 4 and near 10 times its pitch, lower on the high bars.' : '. The marks high in a row are the strike of each note.'), C.ml, fy + 18);
  g.fillText('Each ink is one channel, taken after its fader. Where voices sound together their inks mix and darken.', C.ml, fy + 36);
}

Object.assign(window.PhaseDesk, { chart: { CHART, VIEWS, INKS, PAPER, chartPlan, chartAudio, cqPlan, decimate4, cqSources, cqColumns, chartGeo, chartDraw } });

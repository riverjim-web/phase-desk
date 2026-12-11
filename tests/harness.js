/* Test harness, loaded into the real page. Renders the shipped engine offline and uploads raw float32 buffers for Python to analyze. */
window.T = (() => {
  const PD = window.PhaseDesk;

  async function put(name, f32) {
    const r = await fetch('/put/' + name, { method: 'POST', body: new Blob([f32]) });
    if (!r.ok) throw new Error('upload failed: ' + name);
  }

  // Step an offline context the way the live page runs: one scheduler tick every 25 ms of audio time.
  async function drive(ctx, dur, onTick) {
    const TICK = 0.025, n = Math.floor((dur - 0.02) / TICK);
    let err = null;
    for (let i = 1; i <= n; i++) {
      ctx.suspend(i * TICK).then(() => {
        try { if (!err) onTick(ctx.currentTime, i); } catch (e) { err = e; }
        ctx.resume();
      });
    }
    onTick(0, 0);
    const buf = await ctx.startRendering();
    if (err) throw err;
    return buf;
  }

  /* The original Phase by c03, transcribed from the published artifact. Only change: ctx and master are parameters,
     and the bookkeeping for the drawing (hist) is dropped. The arithmetic and the node graph are as published. */
  function makeOriginal(ctx, master) {
    const PATTERN = [62, 69, 74, 66, 71, 64, 76, 69]; // D major pentatonic, eight notes
    const N = PATTERN.length;
    const D = 0.1875;            // seconds per note for the steady voice (♩ = 160, two notes per beat)
    const HOLD_NOTES = N * 4;    // step and hold: four rounds at each alignment
    const LOOK = 0.15;
    let mode = 'gradual';
    let secPerNote = 20;

    const A = { next: 0, idx: 0 };
    const B = { next: 0, idx: 0, lead: 0, target: 1, holdLeft: 0, cur: D };

    const rate = () => D / secPerNote; // speed-up that gains one note every secPerNote seconds

    function nextIntervalB() {
      const r = rate(), gain = r / (1 + r);
      let x;
      if (mode === 'gradual') { x = D / (1 + r); B.lead += gain; }
      else if (B.holdLeft > 0) { x = D; B.holdLeft--; }
      else if (B.lead + gain >= B.target - 1e-9) {
        const need = B.target - B.lead;
        x = D * (1 - need); B.lead = B.target; B.target++; B.holdLeft = HOLD_NOTES;
      } else { x = D / (1 + r); B.lead += gain; }
      if (B.lead >= N - 1e-9) { B.lead -= N; B.target -= N; }
      B.cur = x;
      return x;
    }

    function note(time, midi, voice) {
      const f = 440 * Math.pow(2, (midi - 69) / 12);
      const o1 = ctx.createOscillator(), o2 = ctx.createOscillator();
      const g1 = ctx.createGain(), g2 = ctx.createGain();
      o1.type = 'sine'; o1.frequency.value = f;
      o2.type = 'sine'; o2.frequency.value = f * (voice === 'a' ? 4 : 3.01);
      g1.gain.setValueAtTime(0.0001, time);
      g1.gain.exponentialRampToValueAtTime(0.2, time + 0.004);
      g1.gain.exponentialRampToValueAtTime(0.0001, time + 0.85);
      g2.gain.setValueAtTime(0.0001, time);
      g2.gain.exponentialRampToValueAtTime(0.045, time + 0.002);
      g2.gain.exponentialRampToValueAtTime(0.0001, time + 0.12);
      let out = master;
      if (ctx.createStereoPanner) {
        const p = ctx.createStereoPanner(); p.pan.value = voice === 'a' ? -0.45 : 0.45; p.connect(master); out = p;
      }
      o1.connect(g1); o2.connect(g2); g1.connect(out); g2.connect(out);
      o1.start(time); o2.start(time); o1.stop(time + 0.9); o2.stop(time + 0.15);
    }

    function schedule() {
      const ahead = ctx.currentTime + LOOK;
      while (A.next < ahead) {
        note(A.next, PATTERN[A.idx % N], 'a'); A.idx++; A.next += D;
      }
      while (B.next < ahead) {
        note(B.next, PATTERN[B.idx % N], 'b'); B.idx++; B.next += nextIntervalB();
      }
    }

    function realign() {
      const t0 = ctx.currentTime + 0.1;
      A.next = t0; B.next = t0; B.idx = A.idx;
      B.lead = 0; B.target = 1; B.holdLeft = mode === 'step' ? HOLD_NOTES : 0; B.cur = D;
    }
    return { schedule, realign };
  }

  // Original and new engine in one offline context, on separate channel pairs, both tapped before any master processing.
  async function nullTest(arg) {
    const dur = typeof arg === 'number' ? arg : arg.dur;
    const sr = 44100, ctx = new OfflineAudioContext(4, Math.round(sr * dur), sr);
    const merger = ctx.createChannelMerger(4); merger.connect(ctx.destination);
    const refBus = ctx.createGain(), sp1 = ctx.createChannelSplitter(2);
    refBus.connect(sp1); sp1.connect(merger, 0, 0); sp1.connect(merger, 1, 1);
    const ref = makeOriginal(ctx, refBus);
    const sink = ctx.createGain();
    const patch = PD.clone(PD.PRESETS.classic);
    for (const o of (arg && arg.overrides) || []) PD.mutate(patch, o.path, o.val);
    const eng = PD.createEngine(ctx, sink, { patch });
    const sp2 = ctx.createChannelSplitter(2);
    eng.nodes.mix.connect(sp2); sp2.connect(merger, 0, 2); sp2.connect(merger, 1, 3);
    const t0 = performance.now();
    const buf = await drive(ctx, dur, (now, k) => {
      if (k === 0) { ref.realign(); eng.start(0); }
      ref.schedule(); eng.schedule(now);
    });
    const names = ['null_ref_L', 'null_ref_R', 'null_new_L', 'null_new_R'];
    for (let c = 0; c < 4; c++) await put(names[c] + '.f32', buf.getChannelData(c));
    return { sr, frames: buf.length, ms: performance.now() - t0 };
  }

  // Generic render. taps: 'out' (final stereo), 'outpre' (final stereo plus the signal before the ceiling), 'voices' (each voice alone, before its fader).
  async function render(spec) {
    await PD.tape.loopReady;
    const sr = spec.sr || 44100, dur = spec.dur;
    const patch = PD.clone(spec.patch || PD.PRESETS[spec.preset]);
    for (const o of spec.overrides || []) PD.mutate(patch, o.path, o.val);
    const chans = spec.taps === 'voices' || spec.taps === 'outpre' || spec.taps === 'premix' || spec.taps === 'loop' ? 4 : 2;
    const ctx = new OfflineAudioContext(chans, Math.round(sr * dur), sr);
    const merger = ctx.createChannelMerger(chans); merger.connect(ctx.destination);
    const sink = ctx.createGain(), log = [];
    const eng = PD.createEngine(ctx, sink, {
      patch, maxOsc: spec.maxOsc,
      onNote: spec.log ? (n) => log.push([n.v === 'r' ? 4 : n.v, n.t, n.idx == null ? -1 : n.idx, n.k, n.midi == null ? -1 : n.midi, n.hand || 0]) : null,
    });
    if (spec.taps === 'voices') {
      for (let i = 0; i < 4; i++) eng.strips[i].input.connect(merger, 0, i);
    } else if (spec.taps === 'loop') {
      // what is sent to the tape (both tracks) and what comes back from it to the output bus (both tracks)
      const L = eng.loop(), a = ctx.createChannelSplitter(2), b = ctx.createChannelSplitter(2), two = ctx.createGain();
      two.channelCount = 2; two.channelCountMode = 'explicit';
      for (const k of ['0', '1', '2', '3', 'r']) eng.strips[k].loop.connect(two);   // the sends, before Hold's gate
      two.connect(a); a.connect(merger, 0, 0); a.connect(merger, 1, 1);
      L.ret.connect(b); b.connect(merger, 0, 2); b.connect(merger, 1, 3);
    } else if (spec.taps === 'premix') {
      const a = ctx.createChannelSplitter(2), b = ctx.createChannelSplitter(2);
      eng.nodes.pre.connect(a); a.connect(merger, 0, 0); a.connect(merger, 1, 1);
      eng.nodes.mix.connect(b); b.connect(merger, 0, 2); b.connect(merger, 1, 3);
    } else {
      const sp = ctx.createChannelSplitter(2); sink.connect(sp); sp.connect(merger, 0, 0); sp.connect(merger, 1, 1);
      if (spec.taps === 'outpre') { const sp2 = ctx.createChannelSplitter(2); eng.nodes.trim.connect(sp2); sp2.connect(merger, 0, 2); sp2.connect(merger, 1, 3); }
    }
    const ev = new Map();
    for (const e of spec.events || []) { if (!ev.has(e.tick)) ev.set(e.tick, []); ev.get(e.tick).push(e); }
    const nows = {}, preds = {};
    let prevNow = 0, peakOsc = 0;
    const t0 = performance.now();
    const buf = await drive(ctx, dur, (now, k) => {
      if (k === 0) eng.start(0);
      const list = ev.get(k);
      if (list) {
        nows[k] = [prevNow, now];
        for (const e of list) {
          if (e.op === 'realign') eng.realign(now, false);
          else if (e.op === 'preset') { PD.assign(eng.P, PD.PRESETS[e.val]); eng.reload(now); }
          else if (e.op === 'predict') preds[k] = eng.predictUnison(e.val || 7200);
          else if (e.op === 'wipe') eng.loopWipe(now);
          else eng.set(e.path, e.val, now);
        }
      }
      eng.schedule(now); prevNow = now;
      const o = eng.stats(now).osc; if (o > peakOsc) peakOsc = o;
    });
    for (let c = 0; c < chans; c++) await put(spec.name + '_' + c + '.f32', buf.getChannelData(c));
    const st = eng.stats(dur);
    return { log, nows, preds, sr, frames: buf.length, maxOsc: st.maxOsc, peakOscNow: peakOsc, stolen: st.stolen, ms: performance.now() - t0 };
  }

  // The chart recorder: its own offline render (uploaded per channel) and its picture, sampled at the given (time, frequency) points.
  async function chart(spec) {
    const CH = PD.chart, plan = CH.chartPlan(PD.clone(spec.patch || PD.PRESETS[spec.preset]), spec.view);
    const audio = await CH.chartAudio(plan);
    for (let c = 0; c < audio.length; c++) await put(spec.name + '_' + plan.chans[c] + '.f32', audio[c]);
    const cv = document.createElement('canvas');
    const info = { title: 'test', line: '', legend: { 0: 'one', 1: 'two', 2: 'three', 3: 'four', r: 'result', room: 'room' }, pitches: [] };
    await CH.chartDraw(cv, plan, audio, info, async () => {});
    const G = CH.chartGeo(plan), g = cv.getContext('2d');
    const px = (spec.points || []).map(([t, f]) => { const [x, y] = G.xy(t, f); return Array.from(g.getImageData(x, y, 1, 1).data).slice(0, 3); });
    return { plan: { sr: plan.sr, chans: plan.chans, rows: plan.rows, dur: plan.dur, fLo: plan.fLo, fHi: plan.fHi, unison: plan.unison },
      size: [cv.width, cv.height], geo: [G.W, G.H], px, paper: CH.PAPER, chart: Object.assign({}, CH.CHART, plan.V) };
  }

  // The chart's analysis alone, on a signal of gated sines made here.
  function cq(spec) {
    const CH = PD.chart, sr = spec.sr, x = new Float32Array(Math.round(sr * spec.dur));
    for (const s of spec.tones) for (let n = Math.round(s.t0 * sr); n < Math.round(s.t1 * sr); n++) x[n] += s.a * Math.sin((2 * Math.PI * s.f * n) / sr);
    const bands = CH.cqPlan(sr, spec.fLo, spec.fHi, spec.nb, CH.CHART.Q), cols = Math.floor(spec.dur * spec.pps), out = new Float32Array(cols * spec.nb);
    CH.cqColumns(CH.cqSources(x), bands, spec.pps, 0, cols, out);
    return { freqs: bands.map((b) => b.f), tier: bands.map((b) => b.tier), cols, mags: Array.from(out) };
  }

  // The long loop alone: a test signal put straight onto the tape's input, and what comes back. No notes are played.
  // signal: 'impulse' (one sample of height amp at `at` seconds) or 'sine' (freq, amp, from `at` for `len` seconds, with 5 ms fades).
  async function loopProbe(spec) {
    await PD.tape.loopReady;
    const sr = spec.sr || 48000, n = Math.round(sr * spec.dur), ctx = new OfflineAudioContext(2, n, sr);
    const merger = ctx.createChannelMerger(2); merger.connect(ctx.destination);
    const patch = PD.clone(PD.PRESETS.classic);
    for (const v of patch.voices) v.on = false;
    patch.loop = Object.assign(PD.clone(PD.tape.LOOP_DEF), { on: true }, spec.loop || {});
    const eng = PD.createEngine(ctx, ctx.createGain(), { patch }), L = eng.loop();
    const buf = ctx.createBuffer(1, n, sr), d = buf.getChannelData(0), i0 = Math.round((spec.at || 0.01) * sr);
    if (spec.signal === 'sine') {
      const m = Math.round((spec.len || 0.5) * sr), fade = Math.round(0.005 * sr);
      for (let i = 0; i < m && i0 + i < n; i++) d[i0 + i] = spec.amp * Math.sin((2 * Math.PI * spec.freq * i) / sr) * Math.min(1, i / fade, (m - 1 - i) / fade);
    } else d[i0] = spec.amp;
    const src = ctx.createBufferSource(); src.buffer = buf; src.connect(L.inp); src.connect(merger, 0, 0); src.start(0);
    const sp = ctx.createChannelSplitter(2); L.ret.connect(sp); sp.connect(merger, 0, 1);
    for (const e of spec.events || []) ctx.suspend(e.at).then(() => { if (e.op === 'wipe') eng.loopWipe(ctx.currentTime); else eng.set(e.path, e.val, ctx.currentTime); ctx.resume(); });
    spec.secAtStart = eng.loopSec();
    const out = await ctx.startRendering();
    await put(spec.name + '_in.f32', out.getChannelData(0)); await put(spec.name + '_ret.f32', out.getChannelData(1));
    return { sr, frames: n, sec: eng.loopSec(), built: !!L, delay: L.delay.delayTime.value, lag: { frames: PD.tape.LOOP_LAG.frames, known: PD.tape.LOOP_LAG.known } };
  }

  return { nullTest, render, chart, cq, loopProbe };
})();

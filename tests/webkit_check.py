"""Load the built page in Playwright's WebKit (the engine iPhones use) and try the long loop there: does the page start without errors, what
does this engine add each time round a ring of nodes, does a click sent round the loop come back on time, and does a preset that uses the
loop render. Not part of run_all.py: WebKit has to be installed (playwright install webkit). usage (from tests/): python webkit_check.py"""
import os
from playwright.sync_api import sync_playwright

JS = """async () => {
  const PD = window.PhaseDesk; await PD.tape.loopReady;
  const sr = 44100, n = sr * 2, ctx = new (window.OfflineAudioContext || window.webkitOfflineAudioContext)(2, n, sr), patch = PD.clone(PD.PRESETS.classic);
  for (const v of patch.voices) v.on = false;
  patch.loop = Object.assign(PD.clone(PD.tape.LOOP_DEF), { on: true, len: 2, back: 0.8, speed: 15, hiss: false });
  const eng = PD.createEngine(ctx, ctx.createGain(), { patch }), L = eng.loop(), buf = ctx.createBuffer(1, n, sr), src = ctx.createBufferSource();
  buf.getChannelData(0)[441] = 0.01; src.buffer = buf; src.connect(L.inp); L.ret.connect(ctx.destination); src.start(0);
  const p = ctx.startRendering(), out = await (p && p.then ? p : new Promise((res) => { ctx.oncomplete = (e) => res(e.renderedBuffer); }));
  const y = out.getChannelData(0), len = Math.round(eng.loopSec() * sr), late = [];
  for (let k = 1; k <= 3; k++) { let best = 0, at = 0; for (let i = -400; i <= 400; i++) { const v = Math.abs(y[441 + k * len + i]); if (v > best) { best = v; at = i; } } late.push(at); }
  // a preset that uses the loop, through the chart recorder's own render
  const plan = PD.chart.chartPlan(PD.clone(PD.PRESETS.lag), 'close'); plan.rows = 1; plan.dur = 6;
  const audio = await PD.chart.chartAudio(plan), loopCh = plan.chans.indexOf('loop'); let peak = 0;
  if (loopCh >= 0) for (const v of audio[loopCh]) if (Math.abs(v) > peak) peak = Math.abs(v);
  return { lag: PD.tape.LOOP_LAG, late, len, hold: !!L.delay.delayTime.cancelAndHoldAtTime, chans: plan.chans, loopPeak: peak };
}"""
with sync_playwright() as p:
    b = p.webkit.launch(); page = b.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto("file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html"))
    page.wait_for_function("window.PhaseDesk")
    r = page.evaluate(JS)
    print("WebKit", b.version, "| page errors:", errs)
    print("each time round a ring this engine adds", r["lag"]["frames"], "samples (measured:", r["lag"]["known"], ")")
    print("a click round a loop of", r["len"], "samples comes back", r["late"], "samples off on passes 1 to 3")
    print("can hold a slide where it has got to:", r["hold"], "| Time Lag draws channels", r["chans"], "| the tape's return peaks at", round(r["loopPeak"], 4))
    b.close()

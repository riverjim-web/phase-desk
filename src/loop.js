/* ───────── the long loop: two tape decks and the tape that runs from one to the other, modelled ───────── */

// The first deck records; the tape travels to the second, which plays it back some seconds later; some of what it plays is sent round to the
// first again. So a sound returns, and returns again, each time having been through the tape once more. One pass through the tape does this:
//   - It dulls the highs by wavelength. A wavelength on the tape is the tape's speed over the frequency, and two losses grow as it shrinks:
//     the playback head's gap averages over it (the response is sin(x)/x with x = pi·gap/wavelength, nothing at all when the gap holds a whole
//     wave), and the head sits a little way off the tape (55 dB lost for every wavelength of spacing, exactly e^(-2·pi·spacing/wavelength)).
//     Both formulas are the textbook ones (cited). So at half the speed the same loss comes an octave lower.
//   - It rolls off the lows below `low`.
//   - It saturates: the tape can only be magnetised so far. A tanh curve, scaled so that a tone at `mol` comes back with 3 % third harmonic,
//     which is how a tape's top level is specified. With everything coming back, this is what stops the loop growing without end.
//   - It adds hiss.
// "cited": the two loss formulas; a Revox A77's published response (30 Hz to 20 kHz, +2/-3 dB at 7½ inches a second) and noise (58 to 66 dB
// below top level, by source); the effective gap of a head with a 100 micro-inch spacer (about 115 micro-inches, Standard Tape Manual).
// "fitted": the spacing, set so that one pass is 3 dB down at 20 kHz at 7½ inches a second, as that machine is. "chosen": the rest.
// Not modelled: the speed wavering (wow and flutter), the bump in the lows a real head has, print-through, drop-outs.
const TAPE = {
  gap: 2.9e-6, // m: the playback head's effective gap (cited example)
  spacing: 0.285e-6, // m: how far the head sits off the tape, record and playback together (fitted to the cited response)
  low: 30, // Hz: 3 dB down here (cited response), a second-order roll-off (chosen)
  mol: 0.5, drive: 0.62879, // a tone of this peak comes back with 3 % third harmonic (level chosen: a single note on the desk peaks at 0.2); mol over the tanh curve's ceiling, which makes it 3 %
  span: 4, curveN: 8193, // the saturation curve as a table: inputs up to this, in this many points
  taps: 127, grid: 2048, // the loss as a short symmetric filter, worked out from the formulas on this many frequencies
  speeds: { 3.75: 0.09525, 7.5: 0.1905, 15: 0.381 }, // inches a second, as m/s
  snr: { 3.75: 58, 7.5: 62, 15: 64 }, // hiss, dB below the tape's ceiling (7½ inside the cited range; slower tape noisier, chosen)
};
const LOOP_DEF = { on: false, len: 8, back: 0.5, speed: 7.5, level: 0, hold: false, hiss: true };
const LOOP_MIN = 0.05, LOOP_MAX = 30;   // seconds: the shortest and the longest loop
// Changing the loop's length moves the decks, and that cannot be done at once. While they move apart the playing deck reads the tape slower
// (at 3/4 speed, a fourth down); while they close up, faster (4/3, a fourth up). So: seconds of length gained or lost for each second of moving (chosen).
const LOOP_OUT = 0.25, LOOP_IN = 1 / 3;
// Browsers differ in one thing a loop of nodes depends on. Sound that goes round a ring of nodes has to be held back somewhere, and some browsers
// hold it one block (128 samples) longer than the delay asked for, each time round. Left alone, every pass would come back a few milliseconds
// later than the one before. So it is measured once, here, off the air: a click round a small ring, and when its second echo lands.
const LOOP_LAG = { frames: 128, known: false };
const loopReady = new Promise((done) => {
  try {
    const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext, sr = 44100, ctx = new OAC(1, 1024, sr);
    const b = ctx.createBuffer(1, 8, sr), src = ctx.createBufferSource(), sum = ctx.createGain(), dl = ctx.createDelay(1), fb = ctx.createGain();
    b.getChannelData(0)[0] = 1; src.buffer = b; dl.delayTime.value = 256 / sr; fb.gain.value = 0.5;
    src.connect(sum); sum.connect(dl); dl.connect(ctx.destination); dl.connect(fb); fb.connect(sum); src.start(0);
    const got = (buf) => {
      const d = buf.getChannelData(0);
      for (let i = 300; i < 1024; i++) if (Math.abs(d[i]) > 0.25) { if (i >= 512 && i <= 512 + 256) { LOOP_LAG.frames = i - 512; LOOP_LAG.known = true; } break; }
      done();
    };
    const p = ctx.startRendering();
    if (p && p.then) p.then(got, () => done()); else ctx.oncomplete = (e) => got(e.renderedBuffer);
  } catch (e) { done(); }
});
const tapeCeil = () => TAPE.mol / TAPE.drive;
// what one pass keeps of a tone at f Hz with the tape moving at v m/s, by wavelength
function tapeLoss(f, v) {
  const x = (Math.PI * TAPE.gap * f) / v;
  return (x < 1e-9 ? 1 : Math.abs(Math.sin(x) / x)) * Math.exp((-2 * Math.PI * TAPE.spacing * f) / v);
}
// that loss as a filter: symmetric, so that every frequency takes the same time to pass (a playback head does see a wave coming and going),
// with a Blackman window, and scaled to pass a steady level unchanged. taps is odd; the middle tap is the present.
function tapeKernel(sr, v) {
  const N = TAPE.taps, M = (N - 1) / 2, K = TAPE.grid, h = new Float32Array(N), A = new Float64Array(K);
  for (let k = 0; k < K; k++) A[k] = tapeLoss(((k + 0.5) * sr) / (2 * K), v);
  let sum = 0;
  const half = new Float64Array(M + 1);
  for (let m = 0; m <= M; m++) {
    let s = 0;
    for (let k = 0; k < K; k++) s += A[k] * Math.cos((Math.PI * (k + 0.5) * m) / K);
    half[m] = (s / K) * (0.42 + 0.5 * Math.cos((Math.PI * m) / (M + 1)) + 0.08 * Math.cos((2 * Math.PI * m) / (M + 1)));
    sum += m ? 2 * half[m] : half[m];
  }
  for (let m = 0; m <= M; m++) h[M + m] = h[M - m] = half[m] / sum;
  return h;
}
// the saturation curve for a WaveShaper: the input, divided by span, runs -1..1 across the table
function tapeCurve() {
  const n = TAPE.curveN, c = new Float32Array(n), S = tapeCeil();
  for (let i = 0; i < n; i++) c[i] = S * Math.tanh((((i / (n - 1)) * 2 - 1) * TAPE.span) / S);
  return c;
}
// hiss: white noise of unit strength, always the same, one run for each channel
function tapeHiss(n, ch) {
  const d = new Float32Array(n);
  let seed = (0x1f83d9ab ^ Math.imul(ch + 1, 0x9e3779b1)) >>> 0, sq = 0;
  const rnd = () => { seed = (seed + 0x6d2b79f5) >>> 0; let z = seed; z = Math.imul(z ^ (z >>> 15), z | 1); z ^= z + Math.imul(z ^ (z >>> 7), z | 61); return ((z ^ (z >>> 14)) >>> 0) / 4294967296; };
  for (let i = 0; i < n; i++) { d[i] = rnd() + rnd() + rnd() + rnd() - 2; sq += d[i] * d[i]; }
  const g = 1 / Math.sqrt(sq / n);
  for (let i = 0; i < n; i++) d[i] *= g;
  return d;
}


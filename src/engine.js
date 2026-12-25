/* ───────── model: everything the instrument is lives in one JSON patch ───────── */

const SCALES = {
  majPent: { name: 'Major pentatonic', iv: [0, 2, 4, 7, 9] },
  minPent: { name: 'Minor pentatonic', iv: [0, 3, 5, 7, 10] },
  sus: { name: 'Suspended', iv: [0, 2, 5, 7, 10] },
  hira: { name: 'Hirajoshi', iv: [0, 2, 3, 7, 8] },
  dorian: { name: 'Dorian', iv: [0, 2, 3, 5, 7, 9, 10] },
  major: { name: 'Major', iv: [0, 2, 4, 5, 7, 9, 11] },
  whole: { name: 'Whole tone', iv: [0, 2, 4, 6, 8, 10] },
};
const STRIKES = {
  soft: { ratio: 4, level: 0.045, decay: 0.12 },
  glass: { ratio: 3.01, level: 0.045, decay: 0.12 },
  bell: { ratio: 5.404, level: 0.05, decay: 0.45 },
  wood: { ratio: 9.17, level: 0.06, decay: 0.035 },
  none: { ratio: 0 },
};
const MAX_DEG = 11, MAX_OSC = 64, LEN_MIN = 4, LEN_MAX = 16, TONE_MAX = 15;

const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const clone = (o) => JSON.parse(JSON.stringify(o));
const dbToGain = (db) => (db <= -59.5 ? 0 : Math.pow(10, db / 20));

function degToMidi(P, deg) {
  const iv = SCALES[P.scale].iv;
  return P.root + 12 * Math.floor(deg / iv.length) + iv[deg % iv.length];
}

// Smallest rotation that maps the pattern onto itself: voices sound in unison whenever their offset is a multiple of this.
function period(pat) {
  const n = pat.length;
  for (let d = 1; d < n; d++) {
    if (n % d) continue;
    let ok = true;
    for (let k = 0; k < n && ok; k++) if (pat[k] !== pat[(k + d) % n]) ok = false;
    if (ok) return d;
  }
  return n;
}

// One voice, one note: how long until its next onset. Shared by the live scheduler and the unison forecast.
function advance(st, drift, D, mode, holdNotes) {
  if (!drift) { st.cur = D; return D; }
  const r = D / drift, gain = r / (1 + r);
  let x;
  if (mode === 'gradual') { x = D / (1 + r); st.lead += gain; }
  else if (st.holdLeft > 0) { x = D; st.holdLeft--; }
  else if (st.lead + gain >= st.target - 1e-9) {
    const need = st.target - st.lead;
    x = D * (1 - need); st.lead = st.target; st.target++; st.holdLeft = holdNotes;
  } else { x = D / (1 + r); st.lead += gain; }
  st.cur = x;
  return x;
}

// Breathe: the pulse eases down as the voices come together and picks up as they part. Pitch is left alone.
// Closeness is 1 at unison and falls to 0 once a pair is BREATH_W notes apart; with several voices it is the mean over pairs.
const BREATH_MAX = 0.5, BREATH_W = 2, BREATH_TC = 1.5;
function closeness(leads, Ne) {
  const n = leads.length;
  if (n < 2) return 0;
  const w = Math.min(BREATH_W, Ne / 2);
  let sum = 0;
  for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
    let d = (leads[j] - leads[i]) % Ne;
    if (d < 0) d += Ne;
    if (d > Ne / 2) d = Ne - d;
    if (d < w) sum += 0.5 * (1 + Math.cos((Math.PI * d) / w));
  }
  return sum / ((n * (n - 1)) / 2);
}
// The breath is a warp from score time (what advance() counts in) to clock time. It is stepped from one onset to the
// next in score order, so it depends only on the notes and never on when the scheduler happened to run.
function breathTo(b, s, target, amt) {
  const ds = s - b.s;
  if (ds > 0) {
    b.t += ds * b.m; b.s = s;
    b.c += (target() - b.c) * (1 - Math.exp(-ds / BREATH_TC));
    b.m = 1 / (1 - amt * b.c);
  }
  return b.t;
}

const V = (o) => Object.assign({ on: false, drift: 0, level: 0, pan: 0, oct: 0, inst: 'tone', tone: 0, strike: 'soft', spot: 'off', strokes: 'varied', motor: 0, decay: 0.85, send: 0, loop: 0, mute: false, solo: false }, o);
const RES = (o) => Object.assign({ mute: true, solo: false, pick: 'high', level: -8, pan: 0, oct: 1, inst: 'tone', tone: 0, strike: 'bell', spot: 'off', strokes: 'varied', motor: 0, decay: 0.7, send: 0.35, loop: 0 }, o);

const PRESETS = {
  // Phase, as c03 wrote it: eight notes of D major pentatonic, one steady voice, one gaining a note every 20 s.
  classic: {
    tempo: 160, root: 62, scale: 'majPent', pattern: [0, 3, 5, 2, 4, 1, 6, 3], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.45, strike: 'soft' }),
      V({ on: true, drift: 20, pan: 0.45, strike: 'glass' }),
      V({ drift: 30, pan: -0.15, level: -3, tone: 0.2 }),
      V({ drift: 45, pan: 0.15, level: -3, tone: 0.2, strike: 'glass' }),
    ],
    result: RES({}),
    master: { level: 20 * Math.log10(0.7), roomSize: 2.4, roomDamp: 0.5 },
  },
  tide: {
    tempo: 96, root: 57, scale: 'minPent', pattern: [0, 3, 5, 2, 4, 7, 3, 6, 2, 4], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.35, level: -2, tone: 0.2, strike: 'soft', decay: 1.9, send: 0.5 }),
      V({ on: true, drift: 36, pan: 0.35, level: -2, tone: 0.27, strike: 'glass', decay: 1.9, send: 0.5 }),
      V({ drift: 24, pan: -0.1, level: -5, tone: 0.2, decay: 1.6, send: 0.5 }),
      V({ drift: 54, pan: 0.1, level: -5, tone: 0.2, strike: 'glass', decay: 1.6, send: 0.5 }),
    ],
    result: RES({ mute: false, pick: 'low', level: -7, oct: -1, tone: 0.53, strike: 'none', decay: 2.4, send: 0.4 }),
    master: { level: -3, roomSize: 3.8, roomDamp: 0.55 },
  },
  stair: {
    tempo: 144, root: 62, scale: 'sus', pattern: [0, 2, 4, null, 3, 5, 2, null, 4, 1, 3, 6], mode: 'step', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.6, level: 0, tone: 0.33, strike: 'wood', decay: 0.42, send: 0.45 }),
      V({ on: true, drift: 12, pan: 0, level: 0, tone: 0.2, strike: 'glass', decay: 0.5, send: 0.45 }),
      V({ on: true, drift: 18, pan: 0.6, level: 0, tone: 0.47, strike: 'soft', decay: 0.42, send: 0.45 }),
      V({ drift: 27, pan: 0.25, level: -4, tone: 0.27, strike: 'glass', decay: 0.42, send: 0.45 }),
    ],
    result: RES({ level: -9, decay: 0.5 }),
    master: { level: 0, roomSize: 1.6, roomDamp: 0.4 },
  },
  engine: {
    tempo: 184, root: 57, scale: 'dorian', pattern: [0, 4, 2, 7, 4, 6], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, oct: -1, pan: -0.7, level: 0, tone: 0.6, strike: 'wood', decay: 0.22, send: 0.3 }),
      V({ on: true, drift: 16, pan: -0.25, level: -2, tone: 0.73, strike: 'wood', decay: 0.2, send: 0.3 }),
      V({ on: true, drift: 24, pan: 0.25, level: -2, tone: 0.53, strike: 'soft', decay: 0.24, send: 0.3 }),
      V({ on: true, drift: 48, oct: 1, pan: 0.7, level: -4, tone: 0.33, strike: 'glass', decay: 0.3, send: 0.35 }),
    ],
    result: RES({ mute: false, level: -7, decay: 0.5, send: 0.4 }),
    master: { level: 2, roomSize: 1.2, roomDamp: 0.6 },
  },
  // two marimbas and a third player on the resulting pattern: wooden bars over tubes, struck and left to ring
  rosewood: {
    tempo: 168, root: 65, scale: 'majPent', pattern: [0, 2, 4, 1, 3, 5, 2, 4, 6, 3, 5, 4], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.4, level: 0, inst: 'marimba', tone: 0.6, spot: 'off', decay: 2, send: 0.3 }),
      V({ on: true, drift: 24, pan: 0.4, level: 0, inst: 'marimba', tone: 0.6, spot: 'off', decay: 2, send: 0.3 }),
      V({ drift: 36, pan: -0.1, level: -3, inst: 'marimba', tone: 0.6, spot: 'off', decay: 2, send: 0.3 }),
      V({ drift: 16, pan: 0.1, level: -3, inst: 'marimba', tone: 0.6, spot: 'center', decay: 2, send: 0.3 }),
    ],
    result: RES({ mute: false, level: -9, oct: 1, inst: 'marimba', tone: 0.8, spot: 'center', decay: 2, send: 0.35 }),
    master: { level: -3, roomSize: 1.8, roomDamp: 0.5 },
  },
  // two vibraphones with the pedal half down: aluminium bars that ring on, so the loop hangs in the air and the drift is heard as harmony
  tines: {
    tempo: 126, root: 60, scale: 'major', pattern: [0, 4, 2, 7, 5, 9, 4, 6, 2, 7, 3, 8], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.5, level: 0, inst: 'kalimba', tone: 1, decay: 2.2, send: 0.3 }),
      V({ on: true, drift: 26, pan: 0.5, level: 0, inst: 'kalimba', tone: 1, decay: 2.2, send: 0.3 }),
      V({ drift: 40, pan: 0, level: -4, inst: 'kalimba', tone: 0.6, decay: 2.2, send: 0.3 }),
      V({ drift: 18, oct: -1, pan: 0.1, level: -4, inst: 'marimba', tone: 0.33, spot: 'off', decay: 2, send: 0.3 }),
    ],
    result: RES({ mute: false, level: -12, oct: 1, inst: 'kalimba', tone: 1, decay: 1, send: 0.35 }),
    master: { level: -4.7, roomSize: 1.8, roomDamp: 0.5 },
  },
  sticks: {
    tempo: 152, root: 86, scale: 'minPent', pattern: [0, null, 2, 0, null, 3, null, 1, 0, null, 2, null], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, oct: 1, pan: -0.5, level: 0, inst: 'claves', tone: 0.6, decay: 0.6, send: 0.2 }),
      V({ on: true, drift: 22, oct: 1, pan: 0.5, level: 0, inst: 'claves', tone: 0.6, decay: 0.6, send: 0.2 }),
      V({ drift: 34, oct: 0, pan: 0, level: -3, inst: 'claves', tone: 0.4, decay: 0.6, send: 0.2 }),
      V({ drift: 16, oct: -1, pan: 0.1, level: -4, inst: 'marimba', tone: 0.6, spot: 'off', decay: 1, send: 0.25 }),
    ],
    result: RES({ mute: true, level: -10, oct: 1, inst: 'claves', tone: 0.8, decay: 0.4, send: 0.3 }),
    master: { level: -1.5, roomSize: 1.4, roomDamp: 0.5 },
  },
  // a row of woodblocks, one cut for each note of the scale, and two players: dry wood, the drift as rhythm with a little tune left in it.
  // Revoiced 2026-12-11 after the owner's first hearing ("like a faucet dripping but pleasant"): up a fifth to where the recorded block sounds,
  // so each note is shorter; a harder beater; one player off the middle, which adds the twisting partial; less room; fewer rests.
  blocks: {
    tempo: 144, root: 84, scale: 'minPent', pattern: [0, 3, 1, null, 4, 2, 0, 5, null, 2, 3, 1], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.5, level: 0, inst: 'woodblock', tone: 12 / 15, spot: 'center', decay: 0.6, send: 0.08 }),
      V({ on: true, drift: 24, pan: 0.5, level: 0, inst: 'woodblock', tone: 12 / 15, spot: 'off', decay: 0.6, send: 0.08 }),
      V({ drift: 36, oct: -1, pan: 0, level: -3, inst: 'woodblock', tone: 10 / 15, spot: 'edge', decay: 0.6, send: 0.08 }),
      V({ drift: 16, oct: -2, pan: 0.1, level: -4, inst: 'marimba', tone: 0.6, spot: 'off', decay: 1, send: 0.2 }),
    ],
    result: RES({ mute: true, level: -10, oct: 1, inst: 'woodblock', tone: 1, spot: 'node', decay: 0.4, send: 0.15 }),
    master: { level: -1.5, roomSize: 1.0, roomDamp: 0.5 },
  },
  // the long loop as a slow wash: two kalimbas into slow tape, nine notes long against a loop of twelve, so what comes back never lands where it left
  lag: {
    tempo: 96, root: 60, scale: 'sus', pattern: [0, null, 4, null, null, 2, null, 5, null, null, 3, null], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.4, level: 0, inst: 'kalimba', tone: 0.8, decay: 2.2, send: 0.2, loop: 0.8 }),
      V({ on: true, drift: 40, pan: 0.4, level: 0, inst: 'kalimba', tone: 0.8, decay: 2.2, send: 0.2, loop: 0.8 }),
      V({ drift: 60, oct: 1, pan: 0, level: -5, inst: 'vibraphone', tone: 0.47, spot: 'off', decay: 2, send: 0.25, loop: 0.6 }),
      V({ drift: 24, oct: -1, pan: 0.1, level: -4, inst: 'marimba', tone: 0.33, spot: 'off', decay: 2, send: 0.3, loop: 0 }),
    ],
    result: RES({ mute: true, level: -12, oct: 1, inst: 'kalimba', tone: 1, decay: 1, send: 0.35 }),
    master: { level: -6, roomSize: 2.0, roomDamp: 0.5 },
    loop: { on: true, len: 9, back: 0.75, speed: 3.75, level: -3, hold: false, hiss: true },
  },
  // the long loop as a round: claves answered three notes later by themselves, and again, while the second pair drifts
  rounds: {
    tempo: 132, root: 86, scale: 'minPent', pattern: [0, null, null, 2, null, 0, null, null, 3, null, null, 1], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, oct: 1, pan: -0.5, level: 0, inst: 'claves', tone: 0.6, decay: 0.6, send: 0.1, loop: 0.9 }),
      V({ on: true, drift: 30, oct: 1, pan: 0.5, level: 0, inst: 'claves', tone: 0.6, decay: 0.6, send: 0.1, loop: 0.9 }),
      V({ drift: 44, oct: 0, pan: 0, level: -3, inst: 'woodblock', tone: 0.8, spot: 'off', decay: 0.6, send: 0.1, loop: 0.7 }),
      V({ drift: 16, oct: -1, pan: 0.1, level: -4, inst: 'marimba', tone: 0.6, spot: 'off', decay: 1, send: 0.2, loop: 0 }),
    ],
    result: RES({ mute: true, level: -10, oct: 1, inst: 'claves', tone: 0.8, decay: 0.4, send: 0.2 }),
    master: { level: -4, roomSize: 1.2, roomDamp: 0.5 },
    loop: { on: true, len: 3, back: 0.6, speed: 7.5, level: -2, hold: false, hiss: true },
  },
  alloy: {
    tempo: 132, root: 53, scale: 'sus', pattern: [0, 4, 2, 5, 3, 7, 5, 2, 6, 4], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.45, level: 0, inst: 'vibraphone', tone: 0.47, spot: 'off', motor: 4.3, decay: 2.4, send: 0.25 }),
      V({ on: true, drift: 30, pan: 0.45, level: 0, inst: 'vibraphone', tone: 0.47, spot: 'off', motor: 4.7, decay: 2.4, send: 0.25 }),
      V({ drift: 45, pan: 0, level: -4, inst: 'vibraphone', tone: 0.47, spot: 'center', decay: 2.4, send: 0.25 }),
      V({ drift: 20, oct: -1, pan: 0.1, level: -4, inst: 'marimba', tone: 0.33, spot: 'off', decay: 2, send: 0.3 }),
    ],
    result: RES({ mute: false, level: -12, oct: 1, inst: 'vibraphone', tone: 0.53, spot: 'center', decay: 1.2, send: 0.35 }),
    master: { level: 0, roomSize: 2.2, roomDamp: 0.45 },
  },
  // a kalimba and a slow vibraphone over the long loop: nine places in the round and the fifth left empty, so that what comes back from the tape is what is heard there
  lantern: {
    tempo: 88, root: 60, scale: 'majPent', pattern: [0, 4, 2, 5, null, 3, 6, 1, 4], mode: 'gradual', holdRounds: 4, varispeed: 0, tape: false, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.35, level: 0, inst: 'kalimba', tone: 0.7, decay: 2.4, send: 0.2, loop: 0.7 }),
      V({ on: true, drift: 45, pan: 0.35, level: -1, inst: 'vibraphone', tone: 0.4, spot: 'off', motor: 3.5, decay: 2.6, send: 0.25, loop: 0.7 }),
      V({ drift: 60, oct: -1, pan: 0, level: -4, inst: 'marimba', tone: 0.33, spot: 'off', decay: 2, send: 0.3, loop: 0 }),
      V({ drift: 30, oct: 1, pan: 0.1, level: -6, inst: 'kalimba', tone: 0.8, decay: 1.6, send: 0.25, loop: 0.5 }),
    ],
    result: RES({ mute: true, level: -12, oct: 1, inst: 'vibraphone', tone: 0.5, spot: 'center', decay: 1.2, send: 0.35 }),
    master: { level: -6, roomSize: 2.4, roomDamp: 0.5 },
    loop: { on: true, len: 12, back: 0.7, speed: 3.75, level: -4, hold: false, hiss: true },
  },
  // two tape machines: the loop runs a minor third slow, and the drifting voice is sharp by its own speed
  machines: {
    tempo: 132, root: 62, scale: 'majPent', pattern: [0, 2, 4, 3, 5, 2, 6, 4], mode: 'gradual', holdRounds: 4, varispeed: -3, tape: true, breathe: 0,
    voices: [
      V({ on: true, drift: 0, pan: -0.5, level: 0, tone: 0.13, strike: 'soft', decay: 1.4, send: 0.45 }),
      V({ on: true, drift: 24, pan: 0.5, level: 0, tone: 0.13, strike: 'glass', decay: 1.4, send: 0.45 }),
      V({ drift: 36, pan: -0.1, level: -3, tone: 0.2, decay: 1.2, send: 0.45 }),
      V({ drift: 16, pan: 0.1, level: -3, tone: 0.2, strike: 'glass', decay: 1.2, send: 0.45 }),
    ],
    result: RES({ level: -9, decay: 0.9, send: 0.45 }),
    master: { level: -5, roomSize: 3.0, roomDamp: 0.5 },
  },
};

for (const k in PRESETS) if (!PRESETS[k].loop) PRESETS[k].loop = clone(LOOP_DEF);

// Change the patch only. The engine wraps this and adds the audio side effects.
function mutate(P, path, val) {
  const p = path.split('.');
  if (p[0] === 'voices') { const pv = P.voices[+p[1]], was = pv[p[2]]; pv[p[2]] = val; return { g: 'v', i: +p[1], k: p[2], was }; }
  if (p[0] === 'result') { P.result[p[1]] = val; return { g: 'r', k: p[1] }; }
  if (p[0] === 'master') { P.master[p[1]] = val; return { g: 'm', k: p[1] }; }
  if (p[0] === 'loop') { if (!P.loop) P.loop = clone(LOOP_DEF); P.loop[p[1]] = val; return { g: 'l', k: p[1] }; }
  if (p[0] === 'step') { P.pattern[+p[1]] = val; return { g: 'p', k: 'step' }; }
  if (p[0] === 'length') {
    const old = P.pattern.length, n = clamp(val, LEN_MIN, LEN_MAX);
    while (P.pattern.length < n) P.pattern.push(P.pattern[P.pattern.length % old]);
    P.pattern.length = n;
    return { g: 'p', k: 'length' };
  }
  P[p[0]] = val;
  return { g: 'g', k: p[0] };
}
function assign(P, src) { const s = clone(src); for (const k of Object.keys(P)) delete P[k]; Object.assign(P, s); if (P.varispeed == null) P.varispeed = 0; if (P.tape == null) P.tape = false; if (P.breathe == null) P.breathe = 0; P.loop = Object.assign(clone(LOOP_DEF), P.loop || {}); for (const o of P.voices.concat([P.result])) { if (!o.inst) o.inst = 'tone'; if (!o.spot) o.spot = 'off'; if (!o.strokes) o.strokes = 'varied'; if (o.motor == null) o.motor = 0; if (o.loop == null) o.loop = 0; } }
// tape speed as a ratio: varispeed is kept in semitones, so 0 is exactly 1
const speedOf = (P) => Math.pow(2, (P.varispeed || 0) / 12);
const noteLen = (P) => 30 / (P.tempo * speedOf(P));

/* ───────── engine: scheduler, voices, strips, room, output ───────── */

function createEngine(ctx, dest, opt) {
  opt = opt || {};
  const P = opt.patch;
  if (!P.loop) P.loop = clone(LOOP_DEF);
  const onNote = opt.onNote || function () {};
  const lookFn = opt.look || function () { return 0.15; };
  const TC = 0.02, CAP = opt.maxOsc || MAX_OSC;
  const S = { started: false, rev: 0, maxOsc: 0, stolen: 0, roomDirty: false, roomAt: -1, speedOn: false, speedAt: -10 };
  const R = [0, 1, 2, 3].map(() => ({ next: 0, idx: 0, lead: 0, target: 1, holdLeft: 0, cur: noteLen(P), sn: 0 }));
  // breath: s is score time and t clock time at the last onset, m the current stretch, c the smoothed closeness
  const B = { on: false, s: 0, t: 0, m: 1, c: 0 };
  const breathAmt = () => clamp(P.breathe || 0, 0, BREATH_MAX);
  const live = [], pending = [], retire = [], waves = [];

  const mix = ctx.createGain(), pre = ctx.createGain(), mf = ctx.createGain();
  const comp = ctx.createDynamicsCompressor(), trim = ctx.createGain(), clip = ctx.createWaveShaper();
  const roomIn = ctx.createGain(), roomOut = ctx.createGain();
  // output ceiling: linear to 0.7, then a soft knee that can never pass 0.885
  const CN = 4097, curve = new Float32Array(CN), KNEE = 0.7, CEIL = 0.885;
  for (let n = 0; n < CN; n++) {
    const x = (n / (CN - 1)) * 2 - 1, a = Math.abs(x);
    curve[n] = Math.sign(x) * (a <= KNEE ? a : KNEE + (CEIL - KNEE) * Math.tanh((a - KNEE) / (CEIL - KNEE)));
  }
  clip.curve = curve;
  trim.gain.value = 1;
  roomOut.gain.value = 1.6;
  mix.connect(pre); roomOut.connect(pre); pre.connect(mf); mf.connect(comp); comp.connect(trim); trim.connect(clip); clip.connect(dest);
  // varispeed: one signal, in cents, feeds the detune of every oscillator, so sounding notes bend like tape.
  // It is only wired in while varispeed is away from zero or moving, so that at rest the sound is untouched.
  const cs = ctx.createConstantSource ? ctx.createConstantSource() : null;
  if (cs) { cs.offset.value = (P.varispeed || 0) * 100; cs.start(0); }
  S.speedOn = !!cs && (P.varispeed || 0) !== 0;
  function engage() {
    if (S.speedOn || !cs) return;
    S.speedOn = true;
    for (const r of live) { if (r.stolen) continue; if (r.o1.detune) cs.connect(r.o1.detune); if (r.o2 && r.o2.detune) cs.connect(r.o2.detune); }
  }
  function speedSync(t) {
    if (!cs) return;
    if ((P.varispeed || 0) !== 0) engage();
    if (S.speedOn) { cs.offset.setTargetAtTime((P.varispeed || 0) * 100, t + lookFn(), 0.06); S.speedAt = t; }
  }
  let outMeter = null;
  if (opt.meters) { outMeter = ctx.createAnalyser(); outMeter.fftSize = 512; clip.connect(outMeter); }

  function makeStrip() {
    const s = { input: ctx.createGain(), fader: ctx.createGain(), send: ctx.createGain(), pan: ctx.createStereoPanner ? ctx.createStereoPanner() : null, meter: null };
    s.input.connect(s.fader);
    if (s.pan) { s.fader.connect(s.pan); s.pan.connect(mix); } else s.fader.connect(mix);
    s.fader.connect(s.send); s.send.connect(roomIn);
    if (opt.meters) { s.meter = ctx.createAnalyser(); s.meter.fftSize = 512; s.fader.connect(s.meter); }
    return s;
  }
  const strips = { 0: makeStrip(), 1: makeStrip(), 2: makeStrip(), 3: makeStrip(), r: makeStrip() };

  const voiceSolo = () => P.voices.some((v) => v.on && v.solo);
  const anySolo = () => voiceSolo() || P.result.solo;
  // a voice feeds the resulting pattern if you would hear it with the result strip set aside
  const feeds = (i) => { const v = P.voices[i]; return v.on && !v.mute && (!voiceSolo() || v.solo); };

  function setP(param, v, t, instant) { if (instant) param.value = v; else param.setTargetAtTime(v, t, TC); }
  function refresh(t, instant) {
    const solo = anySolo();
    for (let i = 0; i < 4; i++) {
      const v = P.voices[i], s = strips[i];
      setP(s.fader.gain, v.on && !v.mute && (!solo || v.solo) ? dbToGain(v.level) : 0, t, instant);
      if (s.pan) setP(s.pan.pan, v.pan, t, instant);
      setP(s.send.gain, v.send * v.send, t, instant);
    }
    const rs = P.result, s = strips.r;
    setP(s.fader.gain, !rs.mute && (!solo || rs.solo) ? dbToGain(rs.level) : 0, t, instant);
    if (s.pan) setP(s.pan.pan, rs.pan, t, instant);
    setP(s.send.gain, rs.send * rs.send, t, instant);
    setP(mf.gain, dbToGain(P.master.level), t, instant);
    if (LP) for (const k of ['0', '1', '2', '3', 'r']) { const o = k === 'r' ? P.result : P.voices[+k]; setP(strips[k].loop.gain, (o.loop || 0) * (o.loop || 0), t, instant); }
  }

  /* the long loop (loop.js): a side chain off the strips, built the first time it is switched on. Until then none of it exists. */
  // strips -> in -> [+ what comes back] -> saturation -> the tape's travel (a delay) -> the tape's loss (a short filter) -> low roll-off -> [+ hiss] -> wipe
  //   wipe -> return -> the output bus, beside the room        wipe -> back -> the record head again
  let LP = null;
  const loopSec = () => clamp(P.loop.len * noteLen(P), LOOP_MIN, LOOP_MAX);
  // the delay to ask for, in whole samples: the loop's length, less the loss filter's own half length, less what the browser adds each time round
  const loopDelay = () => Math.max(256, Math.round(loopSec() * ctx.sampleRate) - (TAPE.taps - 1) / 2 - LOOP_LAG.frames) / ctx.sampleRate;
  function loopConv(speed, t) {
    const key = String(speed);
    if (!LP.convs[key]) {
      const c = ctx.createConvolver(), g = ctx.createGain(), h = tapeKernel(ctx.sampleRate, TAPE.speeds[key] || TAPE.speeds[7.5]), b = ctx.createBuffer(1, h.length, ctx.sampleRate);
      b.getChannelData(0).set(h); c.normalize = false; c.buffer = b; g.gain.value = 0;
      LP.delay.connect(c); c.connect(g); g.connect(LP.hp);
      LP.convs[key] = { c, g };
    }
    return LP.convs[key];
  }
  function loopBuild() {
    const sr = ctx.sampleRate, mk = () => ctx.createGain();
    LP = { inp: mk(), rec: mk(), sat: ctx.createWaveShaper(), delay: ctx.createDelay(LOOP_MAX + 1), hp: ctx.createBiquadFilter(), play: mk(), wipe: mk(), back: mk(), ret: mk(), hissG: mk(), hiss: ctx.createBufferSource(), convs: {} };
    LP.rec.channelCount = 2; LP.rec.channelCountMode = 'explicit';   // the tape has two tracks whatever is sent to it
    LP.rec.gain.value = 1 / TAPE.span; LP.sat.curve = tapeCurve();
    LP.hp.type = 'highpass'; LP.hp.frequency.value = TAPE.low; LP.hp.Q.value = 20 * Math.log10(Math.SQRT1_2);   // this filter's Q is in dB: no peak
    const nb = Math.round(2.5 * sr), hb = ctx.createBuffer(2, nb, sr);
    for (let c = 0; c < 2; c++) hb.getChannelData(c).set(tapeHiss(nb, c));
    LP.hiss.buffer = hb; LP.hiss.loop = true; LP.hissG.gain.value = 0; LP.back.gain.value = 0; LP.ret.gain.value = 0;
    const d0 = loopDelay(); LP.delay.delayTime.value = d0; LP.slide = { t0: 0, v0: d0, t1: 0, v1: d0 };
    LP.inp.connect(LP.rec); LP.back.connect(LP.rec); LP.rec.connect(LP.sat); LP.sat.connect(LP.delay);
    LP.hp.connect(LP.play); LP.hiss.connect(LP.hissG); LP.hissG.connect(LP.play); LP.play.connect(LP.wipe);
    LP.wipe.connect(LP.back); LP.ret.connect(pre);
    // what goes to the desk has not been round the ring, so it is given the browser's extra block by hand; every pass then lands on time
    if (LOOP_LAG.frames > 0) { LP.lag = ctx.createDelay(1); LP.lag.delayTime.value = LOOP_LAG.frames / sr; LP.wipe.connect(LP.lag); LP.lag.connect(LP.ret); } else LP.wipe.connect(LP.ret);
    for (const k of ['0', '1', '2', '3', 'r']) { const s = strips[k]; s.loop = mk(); s.loop.gain.value = 0; (s.pan || s.fader).connect(s.loop); s.loop.connect(LP.inp); }
    LP.hiss.start(0);
  }
  // bring the loop in line with the patch. Moving the decks apart or changing the tempo bends what is on the tape, as it would.
  function loopSync(t, instant) {
    if (!LP) { if (!P.loop.on) return; loopBuild(); }
    const L = P.loop, on = !!L.on, hold = on && !!L.hold, key = String(TAPE.speeds[L.speed] ? L.speed : 7.5);
    setP(LP.inp.gain, on && !hold ? 1 : 0, t, instant);
    setP(LP.back.gain, !on ? 0 : hold ? 1 : clamp(L.back, 0, 1), t, instant);
    setP(LP.ret.gain, on ? dbToGain(L.level) : 0, t, instant);
    setP(LP.hissG.gain, on && L.hiss ? tapeCeil() * Math.pow(10, -TAPE.snr[key] / 20) : 0, t, instant);
    loopConv(key, t);
    for (const k in LP.convs) setP(LP.convs[k].g.gain, k === key ? 1 : 0, t, instant);
    // the decks' distance: a straight slide from where it is now to where it is wanted, at the pace decks can be moved
    const d = loopDelay(), p = LP.delay.delayTime, r = LP.slide;
    if (instant) { p.value = d; LP.slide = { t0: t, v0: d, t1: t, v1: d }; }
    else if (Math.abs(d - r.v1) > 1e-9) {
      const cur = t >= r.t1 ? r.v1 : t <= r.t0 ? r.v0 : r.v0 + ((r.v1 - r.v0) * (t - r.t0)) / (r.t1 - r.t0), T = Math.abs(d - cur) / (d > cur ? LOOP_OUT : LOOP_IN);
      // Re-aiming a slide that is under way: the browser's own hand-over holds the value where it has got to. Done by hand (cancel, then set
      // the reckoned value) one sample at the join could be read at the slide's old starting place, which is a click on the tape.
      if (p.cancelAndHoldAtTime) p.cancelAndHoldAtTime(t); else { p.cancelScheduledValues(t); p.setValueAtTime(cur, t); }
      p.linearRampToValueAtTime(d, t + T);
      LP.slide = { t0: t, v0: cur, t1: t + T, v1: d };
    }
    refresh(t, instant);
  }
  // wipe the tape: what comes off it is thrown away for one whole pass, so nothing recorded before now is left
  function loopWipe(t) {
    if (!LP) return;
    const g = LP.wipe.gain;
    g.cancelScheduledValues(t); g.setTargetAtTime(0, t, 0.004); g.setTargetAtTime(1, t + loopSec() + 0.03, 0.004);
  }

  /* room: one convolver on a shared send, with a generated impulse response */
  let conv = null, convGain = null, roomKey = '';
  function buildIR(size, damp) {
    const sr = ctx.sampleRate, len = Math.max(1, Math.floor(sr * size)), buf = ctx.createBuffer(2, len, sr);
    const pre0 = Math.floor(0.012 * sr);
    for (let ch = 0; ch < 2; ch++) {
      const d = buf.getChannelData(ch);
      let seed = (0x9e3779b9 ^ (ch * 0x85ebca6b) ^ Math.floor(size * 1000)) >>> 0, lp = 0;
      const rnd = () => { seed = (seed + 0x6d2b79f5) >>> 0; let z = seed; z = Math.imul(z ^ (z >>> 15), z | 1); z ^= z + Math.imul(z ^ (z >>> 7), z | 61); return ((z ^ (z >>> 14)) >>> 0) / 4294967296; };
      for (let n = pre0; n < len; n++) {
        const x = n / len, a = clamp(1 - damp * (0.3 + 0.65 * x), 0.04, 1);
        lp += (rnd() * 2 - 1 - lp) * a;
        d[n] = lp * Math.pow(10, -3 * x);
      }
    }
    return buf;
  }
  const roomWanted = () => P.voices.some((v) => v.on && v.send > 0.001) || P.result.send > 0.001;
  function roomBuild(t) {
    const key = P.master.roomSize.toFixed(2) + '/' + P.master.roomDamp.toFixed(2);
    S.roomDirty = false;
    if (conv && key === roomKey) return;
    const c = ctx.createConvolver(), g = ctx.createGain();
    c.buffer = buildIR(P.master.roomSize, P.master.roomDamp);
    roomIn.connect(c); c.connect(g); g.connect(roomOut);
    if (conv) {
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + 0.15);
      convGain.gain.setValueAtTime(1, t); convGain.gain.linearRampToValueAtTime(0, t + 0.15);
      retire.push({ at: t + 0.3, c: conv, g: convGain });
    }
    conv = c; convGain = g; roomKey = key; S.roomAt = t;
  }
  // rebuilds are spaced out so one crossfade always finishes before the next begins
  function room(t) {
    if (!conv && !roomWanted()) return;
    if (t - S.roomAt >= 0.35) roomBuild(t); else S.roomDirty = true;
  }

  /* one note: a body oscillator with a long envelope and a strike partial with a short one */
  function wave(ti) {
    if (!waves[ti]) {
      const H = 14, re = new Float32Array(H + 1), im = new Float32Array(H + 1);
      const q = 4.2 - 3.2 * Math.pow(ti / TONE_MAX, 0.85);
      for (let n = 1; n <= H; n++) im[n] = Math.pow(n, -q) * (n % 2 ? 1 : 0.55);
      waves[ti] = ctx.createPeriodicWave(re, im);
    }
    return waves[ti];
  }
  function oscAt(t) {
    let n = 0;
    for (const r of live) { if (r.stolen) continue; if (t < r.endB) n++; if (r.o2 && t < r.endS) n++; }
    return n;
  }
  function steal(t) {
    let best = null;
    for (const r of live) if (!r.stolen && r.t < t && t < r.endB && (!best || r.endB < best.endB)) best = r;
    if (!best) return false;
    best.stolen = true;
    best.out.gain.setValueAtTime(1, t);
    best.out.gain.linearRampToValueAtTime(0, t + 0.012);
    if (best.out2) { best.out2.gain.setValueAtTime(1, t); best.out2.gain.linearRampToValueAtTime(0, t + 0.012); }
    best.endB = t + 0.02; best.endS = Math.min(best.endS, t + 0.02);
    try { best.o1.stop(t + 0.02); if (best.o2) best.o2.stop(Math.min(best.endS, t + 0.02)); } catch (e) { /* older engines refuse a second stop; the fade already silenced it */ }
    S.stolen++;
    return true;
  }
  // A mallet voice plays a recording of a modelled strike (mallet.js). Tape speed and drift bend it as they would a tape,
  // and Decay is a damper: it can shorten the bar's own ring to that many seconds, never lengthen it.
  const tapes = new Map();
  let tapeSec = 0;
  // keep at most BAR_TAPE_SEC seconds of tape (about 46 MB at 48 kHz), dropping what was played longest ago; a dropped strike is worked out again when next needed
  function keep(key, data) {
    const buf = ctx.createBuffer(1, data.length, ctx.sampleRate);
    buf.getChannelData(0).set(data);
    tapes.set(key, buf);
    tapeSec += buf.duration;
    while (tapeSec > BAR_TAPE_SEC && tapes.size > 1) { const k0 = tapes.keys().next().value; if (k0 === key) break; tapeSec -= tapes.get(k0).duration; tapes.delete(k0); }
    return buf;
  }
  const touch = (key) => { const b = tapes.get(key); if (b) { tapes.delete(key); tapes.set(key, b); } return b; };

  // The motor: one shaft for each channel, turning a disc in every tube's mouth. A sine at half the pulse rate, folded, is how much of
  // the mouth the disc covers. The mouth passes sound both ways in proportion to what is open, so a tube's sound is multiplied by the
  // opening twice: once as it is (the way out) and once smoothed at the rate that tube answers (the way in, which the tube takes time to follow).
  const MOTOR_TC = 0.2;   // a shaft does not change speed at once (chosen)
  const motorHz = (o) => (o.motor / 2) * (cs ? speedOf(P) : 1);
  function motorOf(s, o) {
    if (!s.motor) {
      const osc = ctx.createOscillator(), fold = ctx.createWaveShaper(), neg = ctx.createGain(), gate = ctx.createGain();
      fold.curve = new Float32Array([1, 0, 1]);
      osc.frequency.value = motorHz(o); neg.gain.value = -BARS[o.inst].disc;
      osc.connect(fold); fold.connect(neg); neg.connect(gate.gain); gate.connect(s.input);
      osc.start(0);
      s.motor = { osc, neg, gate, buses: new Map() };
    }
    return s.motor;
  }
  function motorBus(s, o, midi) {
    const m = motorOf(s, o), key = o.inst + '|' + midi;
    let b = m.buses.get(key);
    if (!b) {
      const r = Math.exp(-barTubeRate(o.inst, midi) / ctx.sampleRate), lag = ctx.createIIRFilter([1 - r], [1, -r]), g = ctx.createGain();
      m.neg.connect(lag); lag.connect(g.gain); g.connect(m.gate);
      m.buses.set(key, (b = g));
    }
    return b;
  }
  // shafts are set turning, and the tubes of the loop's own notes made ready, before the first note needs them
  function motorSync(t, instant) {
    const all = [0, 1, 2, 3].map((i) => [strips[i], P.voices[i]]).concat([[strips.r, P.result]]);
    const mids = P.pattern.filter((d) => d != null).map((d) => degToMidi(P, d));
    for (const [s, o] of all) {
      if (!hasMotor(o) && !s.motor) continue;
      if (!s.motor && !ctx.createIIRFilter) continue;
      const m = motorOf(s, o);
      if (hasMotor(o)) {
        if (!instant) m.osc.frequency.setTargetAtTime(motorHz(o), t, MOTOR_TC);
        if (o === P.result) { for (const v of P.voices) if (v.on) for (const q of mids) motorBus(s, o, q + 12 * v.oct + 12 * o.oct); }
        else for (const q of mids) motorBus(s, o, q + 12 * o.oct);
      }
    }
  }
  function strikeBar(s, t, midi, tv, cents, hand) {
    const v = speedOf(P), f = 440 * Math.pow(2, (midi - 69) / 12) * (cs ? 1 : v);
    if (!(f > 16 && f < 9000)) return;
    const ti = Math.round(clamp(tv.tone, 0, 1) * TONE_MAX), sp = tv.spot || 'off', turning = hasMotor(tv) && !!ctx.createIIRFilter;
    let rec = barNote(tv.inst, midi, ti, sp, ctx.sampleRate, hand, true), buf, bufT = null;
    if (turning) {
      // with the motor on, the bar's own sound and its tube's are two tapes, so that the discs can work on the tube alone
      buf = touch(rec.key + '|bar'); bufT = touch(rec.key + '|tube');
      if (!buf || !bufT) {
        if (!rec.data) rec = barNote(tv.inst, midi, ti, sp, ctx.sampleRate, hand);
        const d = new Float32Array(rec.data.length);
        for (let k = 0; k < d.length; k++) d[k] = rec.data[k] - rec.tube[k];
        buf = keep(rec.key + '|bar', d); bufT = keep(rec.key + '|tube', rec.tube);
      }
    } else {
      buf = touch(rec.key);
      if (!buf) {
        if (!rec.data) rec = barNote(tv.inst, midi, ti, sp, ctx.sampleRate, hand);
        buf = keep(rec.key, rec.data);
        rec.data = null; rec.tube = null;   // the tape holds it now; barNote plays the stroke again if anyone else asks
      }
    }
    const need = turning ? 2 : 1;
    let n = oscAt(t);
    while (n + need > CAP) { if (!steal(t)) break; n = oscAt(t); }
    const extra = Math.log(1000) / tv.decay - rec.as;
    let end = t + rec.dur / v + 0.01;
    if (extra > 0) end = Math.min(end, t + tv.decay / v + 0.01);
    const tape = (b, to) => {
      const out = ctx.createGain(), src = ctx.createBufferSource(), g = ctx.createGain();
      src.buffer = b;
      let rate = cs ? 1 : v;
      if (cents) { if (src.detune) src.detune.value = cents; else rate *= Math.pow(2, cents / 1200); }
      if (rate !== 1) src.playbackRate.value = rate;
      if (S.speedOn && src.detune) cs.connect(src.detune);
      if (extra > 0) {
        const T = tv.decay / v;
        g.gain.setValueAtTime(1, t);
        g.gain.exponentialRampToValueAtTime(Math.exp(-extra * tv.decay), t + T);
        g.gain.linearRampToValueAtTime(0, t + T + 0.006);
      }
      src.connect(g); g.connect(out); out.connect(to);
      src.start(t); src.stop(end);
      return { out, src };
    };
    const a = tape(buf, s.input), b = turning ? tape(bufT, motorBus(s, tv, midi)) : null;
    const note = { t, endB: end, endS: b ? end : t, out: a.out, o1: a.src, o2: b ? b.src : null, out2: b ? b.out : null };
    live.push(note);
    a.src.onended = () => { try { a.out.disconnect(); if (b) b.out.disconnect(); } catch (e) { /* already gone */ } const ix = live.indexOf(note); if (ix >= 0) live.splice(ix, 1); };
    if (n + need > S.maxOsc) S.maxOsc = n + need;
  }
  function play(s, t, midi, tv, cents, hand) {
    if (isBar(tv)) { strikeBar(s, t, midi, tv, cents, hand); return; }
    const v = speedOf(P), f = 440 * Math.pow(2, (midi - 69) / 12) * (cs ? 1 : v);
    if (!(f > 16 && f < 9000)) return;
    const sk = STRIKES[tv.strike] || STRIKES.none;
    const hasStrike = sk.ratio > 0 && f * sk.ratio < ctx.sampleRate * 0.45;
    const need = hasStrike ? 2 : 1;
    let n = oscAt(t);
    while (n + need > CAP) { if (!steal(t)) break; n = oscAt(t); }
    const out = ctx.createGain(), o1 = ctx.createOscillator(), g1 = ctx.createGain();
    const ti = Math.round(clamp(tv.tone, 0, 1) * TONE_MAX);
    if (ti === 0) o1.type = 'sine'; else o1.setPeriodicWave(wave(ti));
    o1.frequency.value = f;
    g1.gain.setValueAtTime(0.0001, t);
    g1.gain.exponentialRampToValueAtTime(0.2 * (1 - 0.3 * (ti / TONE_MAX)), t + 0.004 / v);
    g1.gain.exponentialRampToValueAtTime(0.0001, t + tv.decay / v);
    o1.connect(g1); g1.connect(out);
    if (cents) o1.detune.value = cents;
    if (S.speedOn) cs.connect(o1.detune);
    o1.start(t); o1.stop(t + tv.decay / v + 0.05);
    let o2 = null, endS = t;
    if (hasStrike) {
      o2 = ctx.createOscillator();
      const g2 = ctx.createGain();
      o2.type = 'sine'; o2.frequency.value = f * sk.ratio;
      g2.gain.setValueAtTime(0.0001, t);
      g2.gain.exponentialRampToValueAtTime(sk.level, t + 0.002 / v);
      g2.gain.exponentialRampToValueAtTime(0.0001, t + sk.decay / v);
      o2.connect(g2); g2.connect(out);
      if (cents) o2.detune.value = cents;
      if (S.speedOn) cs.connect(o2.detune);
      endS = t + sk.decay / v + 0.03;
      o2.start(t); o2.stop(endS);
    }
    out.connect(s.input);
    const rec = { t, endB: t + tv.decay / v + 0.05, endS, out, o1, o2 };
    live.push(rec);
    o1.onended = () => { try { out.disconnect(); } catch (e) { /* already gone */ } const ix = live.indexOf(rec); if (ix >= 0) live.splice(ix, 1); };
    if (n + need > S.maxOsc) S.maxOsc = n + need;
  }

  // the stroke a bar channel plays next; channel 4 is the Result
  const hands = [{ n: 0, last: -1 }, { n: 0, last: -1 }, { n: 0, last: -1 }, { n: 0, last: -1 }, { n: 0, last: -1 }];
  function stroke(ch, o) {
    if (!isBar(o) || o.strokes === 'same') return 0;
    const c = hands[ch], h = handOf(ch, c.n++, c.last);
    c.last = h;
    return h;
  }
  function fire(i, t, idx, ratio) {
    const N = P.pattern.length, k = idx % N, deg = P.pattern[k], pv = P.voices[i];
    let midi = null, hand = 0;
    if (deg != null) {
      midi = degToMidi(P, deg) + 12 * pv.oct;
      hand = stroke(i, pv);
      play(strips[i], t, midi, pv, P.tape && ratio !== 1 ? 1200 * Math.log2(ratio) : 0, hand);
      if (feeds(i)) pending.push({ t, i, k, midi });
    }
    onNote({ v: i, t, idx, k, midi, hand });
  }

  // resulting pattern: wherever two or more voices land within a short window, double the highest or lowest note
  function resultPass(ahead, D) {
    const rs = P.result, w = Math.min(0.2 * D, 0.06), horizon = ahead - w - 1e-6;
    if (pending.length > 1) pending.sort((a, b) => a.t - b.t);
    while (pending.length && pending[0].t <= horizon) {
      const f = pending.shift();
      let hi = f.midi, lo = f.midi, mask = 1 << f.i;
      while (pending.length && pending[0].t - f.t <= w) {
        const e = pending.shift();
        mask |= 1 << e.i; if (e.midi > hi) hi = e.midi; if (e.midi < lo) lo = e.midi;
      }
      if ((mask & (mask - 1)) && !rs.mute) {
        const m = (rs.pick === 'low' ? lo : hi) + 12 * rs.oct;
        const hand = stroke(4, rs);
        play(strips.r, f.t, m, rs, 0, hand);
        onNote({ v: 'r', t: f.t, k: f.k, midi: m, hand });
      }
    }
  }

  const liveLeads = () => { const a = []; for (let i = 0; i < 4; i++) if (feeds(i)) a.push(R[i].lead); return a; };
  const liveClose = () => closeness(liveLeads(), period(P.pattern));
  function breathStart() {
    let t0 = Infinity;
    for (let i = 0; i < 4; i++) if (P.voices[i].on && R[i].next < t0) t0 = R[i].next;
    for (const r of R) r.sn = r.next - t0;
    B.on = true; B.s = 0; B.t = t0; B.c = liveClose(); B.m = 1 / (1 - breathAmt() * B.c);
  }
  // With Breathe up, notes are taken in score order across the voices and each is placed on the clock through the warp.
  function scheduleBreath(ahead, D, hold) {
    const amt = breathAmt();
    for (;;) {
      let i = -1;
      for (let q = 0; q < 4; q++) if (P.voices[q].on && (i < 0 || R[q].sn < R[i].sn)) i = q;
      if (i < 0) break;
      const st = R[i];
      if (B.t + (st.sn - B.s) * B.m >= ahead) break;
      const t = breathTo(B, st.sn, liveClose, amt);
      const x = advance(st, P.voices[i].drift, D, P.mode, hold);
      fire(i, t, st.idx, D / x);
      st.idx++;
      st.sn += x;
    }
    for (const r of R) r.next = B.t + (r.sn - B.s) * B.m;
  }

  function schedule(now) {
    if (!S.started) return;
    const ahead = now + lookFn(), D = noteLen(P), hold = P.holdRounds * P.pattern.length;
    if (breathAmt() > 0) { if (!B.on) breathStart(); scheduleBreath(ahead, D, hold); }
    else B.on = false;
    if (!B.on) for (let i = 0; i < 4; i++) {
      const pv = P.voices[i];
      if (!pv.on) continue;
      const st = R[i];
      while (st.next < ahead) {
        const x = advance(st, pv.drift, D, P.mode, hold);
        fire(i, st.next, st.idx, D / x);
        st.idx++;
        st.next += x;
      }
    }
    resultPass(ahead, D);
    for (let q = live.length - 1; q >= 0; q--) if (live[q].endB <= now - 0.5 && live[q].endS <= now - 0.5) live.splice(q, 1);
    while (retire.length && retire[0].at <= now) { const o = retire.shift(); try { o.c.disconnect(); o.g.disconnect(); roomIn.disconnect(o.c); } catch (e) { /* already gone */ } }
    if (S.roomDirty && now - S.roomAt >= 0.35) roomBuild(now);
    if (S.speedOn && (P.varispeed || 0) === 0 && now - S.speedAt > 2) S.speedOn = false;
  }

  function realign(now, fromTop) {
    const t0 = now + 0.1, base = fromTop ? 0 : R[0].idx, N = P.pattern.length;
    for (const r of R) { r.next = t0; r.idx = base; r.lead = 0; r.target = 1; r.holdLeft = P.mode === 'step' ? P.holdRounds * N : 0; r.cur = noteLen(P); }
    B.on = false; pending.length = 0; S.started = true; S.rev++;
  }
  function join(i) {
    const a = R[0], r = R[i];
    r.next = a.next; r.idx = a.idx; r.lead = a.lead; r.target = Math.floor(a.lead + 1e-9) + 1; r.holdLeft = 0; r.cur = a.cur; r.sn = a.sn;
  }

  function set(path, val, when) {
    const t = when == null ? ctx.currentTime : when, m = mutate(P, path, val);
    if (m.g === 'v') {
      if (m.k === 'on' && val && !m.was) join(m.i);
      if (m.k === 'inst') warmBars(P);
      if (m.k === 'inst' || m.k === 'motor' || m.k === 'oct' || m.k === 'on') motorSync(t);
      if (m.k === 'drift') { const r = R[m.i]; r.target = Math.floor(r.lead + 1e-9) + 1; r.holdLeft = 0; }
      if (m.k === 'on' || m.k === 'mute' || m.k === 'solo' || m.k === 'level' || m.k === 'pan' || m.k === 'send') refresh(t);
      if (m.k === 'send' || m.k === 'on') room(t);
      if (m.k === 'loop') refresh(t);
    } else if (m.g === 'r') { refresh(t); if (m.k === 'send') room(t); if (m.k === 'inst') warmBars(P); if (m.k === 'inst' || m.k === 'motor' || m.k === 'oct') motorSync(t); }
    else if (m.g === 'p') motorSync(t);
    else if (m.g === 'm') { if (m.k === 'level') refresh(t); else room(t); }
    else if (m.g === 'l') loopSync(t);
    else if (m.g === 'g' && m.k === 'mode') {
      for (const r of R) { r.target = Math.floor(r.lead + 1e-9) + 1; r.holdLeft = 0; }
    } else if (m.g === 'g' && m.k === 'varispeed') { speedSync(t); motorSync(t + lookFn()); loopSync(t); }
    else if (m.g === 'g' && m.k === 'tempo') loopSync(t);
    else if (m.g === 'g' && (m.k === 'root' || m.k === 'scale')) motorSync(t);
    S.rev++;
  }
  // the whole patch was replaced in place (a preset): bring the audio side in line and start from unison
  function reload(now) { warmBars(P); motorSync(now); refresh(now); room(now); speedSync(now); loopWipe(now); loopSync(now); if (S.started) realign(now, true); S.rev++; }

  // Forecast the next moment every sounding voice is aligned, by running the scheduler's own arithmetic forward.
  function predictUnison(limit) {
    const ids = [];
    for (let i = 0; i < 4; i++) if (feeds(i)) ids.push(i);
    if (ids.length < 2) return null;
    if (B.on) return predictBreath(ids, limit || 7200);
    const D = noteLen(P), N = P.pattern.length, Ne = period(P.pattern), hold = P.holdRounds * N, eps = 0.03;
    const sim = ids.map((i) => ({ next: R[i].next, idx: R[i].idx, lead: R[i].lead, target: R[i].target, holdLeft: R[i].holdLeft, cur: R[i].cur, drift: P.voices[i].drift }));
    const a = sim[0], end = a.next + (limit || 7200);
    let inAt = -1, wasIn = true;
    while (a.next < end) {
      const T = a.next;
      let ok = true;
      for (let j = 1; j < sim.length; j++) {
        const s = sim[j];
        while (s.next <= T) { s.idx++; s.next += advance(s, s.drift, D, P.mode, hold); }
        let rel = (s.idx - 1 + (T - (s.next - s.cur)) / s.cur - a.idx) % Ne;
        if (rel < 0) rel += Ne;
        if (rel > eps && rel < Ne - eps) ok = false;
      }
      if (ok && !wasIn && inAt < 0) inAt = T;
      if (!ok) { if (inAt >= 0) return { start: inAt, mid: (inAt + T) / 2 }; wasIn = false; }
      a.idx++; a.next += advance(a, a.drift, D, P.mode, hold);
    }
    return inAt >= 0 ? { start: inAt, mid: inAt } : null;
  }

  // The same forecast with Breathe up: every voice that is on is run forward in score order through a copy of the warp.
  function predictBreath(ids, limit) {
    const D = noteLen(P), N = P.pattern.length, Ne = period(P.pattern), hold = P.holdRounds * N, eps = 0.03, amt = breathAmt();
    const b = { s: B.s, t: B.t, m: B.m, c: B.c }, sim = [];
    for (let i = 0; i < 4; i++) if (P.voices[i].on) sim.push({ i, sn: R[i].sn, idx: R[i].idx, lead: R[i].lead, target: R[i].target, holdLeft: R[i].holdLeft, cur: R[i].cur, drift: P.voices[i].drift, feed: ids.indexOf(i) >= 0 });
    const fed = sim.filter((s) => s.feed), a = fed[0], end = b.t + limit;
    const close = () => closeness(fed.map((s) => s.lead), Ne);
    let inAt = -1, wasIn = true;
    for (;;) {
      let e = sim[0];
      for (const s of sim) if (s.sn < e.sn) e = s;
      const T = e.sn, t = breathTo(b, T, close, amt);
      if (t >= end) break;
      if (e === a) {
        let ok = true;
        for (let j = 1; j < fed.length; j++) {
          const s = fed[j];
          let rel = ((s.sn <= T ? s.idx : s.idx - 1 + (T - (s.sn - s.cur)) / s.cur) - a.idx) % Ne;
          if (rel < 0) rel += Ne;
          if (rel > eps && rel < Ne - eps) ok = false;
        }
        if (ok && !wasIn && inAt < 0) inAt = t;
        if (!ok) { if (inAt >= 0) return { start: inAt, mid: (inAt + t) / 2 }; wasIn = false; }
      }
      e.idx++; e.sn += advance(e, e.drift, D, P.mode, hold);
    }
    return inAt >= 0 ? { start: inAt, mid: inAt } : null;
  }

  function audition(midi) { play(strips[0], ctx.currentTime + 0.01, midi + 12 * P.voices[0].oct, P.voices[0], 0); }
  function stats(now) { const red = comp.reduction; return { osc: oscAt(now), maxOsc: S.maxOsc, stolen: S.stolen, gr: typeof red === 'number' ? red : (red && red.value) || 0 }; }

  refresh(0, true);
  if (roomWanted()) roomBuild(0);
  warmBars(P);
  motorSync(0, true);
  loopSync(0, true);

  return { P, R, S, B, loop: () => LP, loopWipe, loopSec, stretch: () => (B.on ? B.m : 1), strips, nodes: { mix, pre, comp, trim, out: clip, outMeter, roomOut }, feeds, schedule, set, reload, realign, predictUnison, audition, stats,
    start(now) { realign(now, true); } };
}

window.PhaseDesk = { createEngine, closeness, breathTo, BREATH_MAX, BREATH_W, BREATH_TC, PRESETS, SCALES, STRIKES, MAX_OSC, TONE_MAX, clone, mutate, assign, period, advance, degToMidi, speedOf, noteLen,
  mallet: { BARS, MALLET, AIR, SPOTS, BAR_GRID, BAR_MODES, HAND, barShape, barRender, barNote, barTubeRate, handOf, malletOf, spotOf, isBar, hasMotor, isTine, tineRender, TINE, barKind, claveRender, stickOf, STICK, blockRender, blockShape, blockAt, blockOf, blockSpot, BLOCK_MODES },
  tape: { TAPE, LOOP_DEF, LOOP_MIN, LOOP_MAX, LOOP_OUT, LOOP_IN, LOOP_LAG, loopReady, tapeLoss, tapeKernel, tapeCurve, tapeHiss, tapeCeil } };
if (!document.getElementById('ring')) return;


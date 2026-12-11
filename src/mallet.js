/* ───────── mallets: a wooden bar, a mallet and a tube, modelled; each strike is worked out once and kept like a recording ───────── */

// Nothing here is sampled. The bar is an Euler-Bernoulli beam, free at both ends, with an arch cut underneath; the
// mallet is a mass on a Hertz spring; the tube is a quarter-wave pipe under the middle of the bar. Bar, loss law and
// hard mallet follow the xylophone model of Chaigne and Doutaut (JASA 101, 1997), with the constants printed in McAdams,
// Chaigne and Roussarie (JASA 115, 2004, Table II and Sec. VI): "cited" below. "fitted" means fitted on 2026-12-04 to
// 144 recorded notes of a real marimba (University of Iowa Musical Instrument Samples; see calibration/). "chosen" means
// a judgement (CLAUDE.md lists them).
const BARS = {
  marimba: {
    name: 'Marimba',
    E: 9.29e9, rho: 782, b: 0.04, h: 0.02, // wood: Young's modulus N/m², density kg/m³; bar width and uncut thickness m (cited)
    gammaB: 5.9, eta: 440e-9, // a partial dies at gammaB/2 + eta·ω²/2 per second (law cited; both numbers fitted: the cited 8 and at most 200 ns rang too short low down and too long high up)
    depth: 0.6, width: 0.524098, power: 3.173226, // the arch of the low bars: solved on this grid so the partials are 1 : 4 : 10
    // The arch is graduated as on the recorded marimba (calibration/partials.py, cuts.py): the third partial holds 10x up to about D4
    // and the second holds 4x up to D#5; above those each slides down in a straight line toward a plain bar's, as measured.
    // `cuts` is [depth, width] for each semitone from C3 (midi 48), solved for those targets; pitches outside take the nearest end.
    tune: { second: [4.0, 75.0, 0.0755], third: [10.0, 62.25, 0.1851], both: 82, floor: 2.8 }, // [ratio held, up to midi, then falling this much a semitone]; both partials solved up to midi `both`, then only the second; a thin bar cannot go below 2.76
    cutFrom: 48,
    cuts: [[0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.57215066, 0.48913061], [0.54768938, 0.45774054], [0.52936237, 0.43294158], [0.51444722, 0.41126958], [0.50185859, 0.39127118], [0.49102809, 0.37209786], [0.48166768, 0.35318865], [0.47366584, 0.33411738], [0.4670458, 0.3145087], [0.46196078, 0.29398781], [0.45871882, 0.27215407], [0.45788331, 0.24849397], [0.46041584, 0.22236188], [0.44661628, 0.21953274], [0.4325808, 0.21526404], [0.41835903, 0.20948748], [0.40450179, 0.20126036], [0.39164969, 0.18991818], [0.38149962, 0.17370351], [0.37716824, 0.15090459], [0.35548731, 0.15090459], [0.33161888, 0.15090459], [0.30513372, 0.15090459], [0.27546837, 0.15090459], [0.24186396, 0.15090459], [0.20326602, 0.15090459], [0.15815137, 0.15090459], [0.10420768, 0.15090459], [0.0454922, 0.15090459], [0.0454922, 0.15090459], [0.0454922, 0.15090459], [0.0454922, 0.15090459], [0.0454922, 0.15090459], [0.0454922, 0.15090459]],
    tubeR: 0.02, // m (chosen: as wide as the bar)
    gap: 0.53, // share of the air the bar moves over the mouth that goes into the tube (fitted)
    tubeQx: 28, // extra loss of a mouth with a bar hanging over it, as a Q beside the wall and radiation losses (fitted)
  },
  // Aluminium bars half an inch thick, over tubes as wide as the bars. Fitted on 2026-12-04 to 42 recorded notes of a real vibraphone,
  // C3 to F6, pedal down and motor off (University of Iowa Musical Instrument Samples; calibration/vibes.py, vibes_fit.py, vibes_bright.py).
  // A metal bar loses almost nothing inside itself, so its losses are of other kinds than wood's, and the recordings show three things
  // the wooden bar's laws cannot do: partials that die by a floor, a steep rise and a plateau; a tube tuned below its bar; and a
  // fundamental that is nearly all tube.
  vibraphone: {
    name: 'Vibraphone',
    E: 70e9, rho: 2700, b: 0.05, h: 0.0127, // aluminium alloy (handbook values); bar width and thickness m (chosen)
    // A partial above the fundamental dies at gammaB/2 + radK·u/(1+u) per second, u = (its frequency / radF)^radP: about 1.4 a second below 1 kHz,
    // rising steeply through 2 kHz to 29 a second (all four fitted, to 45 measured decays of second and third partials). The plateau is about
    // what a bar this thin loses by the sound it sends out. The fundamental, hung at its own nodes, loses gamma1/2 a second and what its tube draws (fitted).
    gammaB: 2.9, eta: 0, gamma1: 0.76, radK: 27.5, radF: 2500, radP: 6.4,
    depth: 0.6, width: 0.524098, power: 3.173226,
    // The arch, graduated as on the recorded instrument: the third partial holds 10x up to E4 and the second holds 4x up to G#5, then each slides down a line.
    tune: { second: [4.0, 79.75, 0.05], third: [10.0, 64.0, 0.1412], both: 89 }, // both partials solved for every bar, C3 to F6
    cutFrom: 48,
    cuts: [[0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.59999998, 0.5240977], [0.57178466, 0.48866802], [0.55250621, 0.46403137], [0.53729802, 0.44387052], [0.52458509, 0.42617576], [0.51356023, 0.40993429], [0.50392171, 0.39466502], [0.49526246, 0.37989591], [0.48757629, 0.3654227], [0.48065877, 0.35100552], [0.47456592, 0.33645906], [0.46924317, 0.32164261], [0.46479161, 0.30635153], [0.46125833, 0.29048384], [0.45888425, 0.2737287], [0.45785214, 0.25596849], [0.45581413, 0.24113862], [0.44633835, 0.23776513], [0.43679715, 0.23358945], [0.42726112, 0.2284953], [0.41793298, 0.22215066], [0.40901978, 0.21430383], [0.40084656, 0.20464696], [0.39397821, 0.192682], [0.38940539, 0.17765046], [0.3888518, 0.15864736]],
    tubeR: 0.025, // m (chosen: as wide as the bar)
    gap: 0.31, // fitted to how long the fundamentals ring, which holds it only loosely (0.15 to 0.4 fit nearly as well)
    tubeQx: 190, tubeEnd: 1.6, // the tube's own losses (fitted to how fast 29 tubes answer): an extra loss as a Q, and how much more its mouth sends out than a bare pipe end would (a mouth in a wall would be 2)
    // Cents the tube is tuned below its bar: tubeFlat at C4, more for the shorter tubes, as pitch to the power tubeFlatP: 23 at C3, 49 at C5
    // (fitted to 29 tubes, which scatter from 19 to 85). Off its bar a tube draws less, so the bar rings longer; its answer swells, overshoots and settles.
    tubeFlat: 33, tubeFlatP: 0.54,
    // The motor: a disc in each tube's mouth, all on one shaft. `disc` is the share of the mouth's passage a disc takes away when it lies flat; on edge it
    // takes none. The mouth passes sound in and out in proportion to what is left. Chosen, not measured: 0.4 makes the pulse about 9 dB deep on a tube
    // that follows at once, which is a guess at how a real one sounds (a first try at 0.7 pulsed 20 dB deep and took 7 dB off the whole note).
    disc: 0.4,
    dipole: 0.0138, // m: the path between the bar's two faces, which push the air opposite ways (fitted: with the bar's own width the bar's direct sound came out three times too strong beside its tube's)
  },
  // A kalimba: steel tines clamped at one end over a small wooden box, plucked by a thumb. Built 2026-12-06 and fitted the same day to 27 recorded
  // notes of a kalimba from Tanzania (Versilian Community Sample Library, CC0; calibration/kalimba.py, kalimba_fit.py). "fitted" below means to those.
  kalimba: {
    name: 'Kalimba', kind: 'tine',
    E: 200e9, rho: 7850, b: 0.006, h: 0.001, // spring steel (handbook); a strip 6 mm wide and 1 mm thick (chosen). Its length sets the pitch, as on the instrument
    tip: 0.094, // a weight at the tip, as a share of the tine's own (fitted: it puts the second partial at 6.5 times the note, where the recorded tines have it; a bare strip gives 6.27. Played ends are often flared)
    // a partial dies at gammaB/2 + radK·u/(1+u) per second, u = (its frequency / radF)^radP, the note itself included (fitted to 26 decays): a low note rings 6 s, one at 1 kHz 0.4 s
    gammaB: 2, eta: 0, radK: 38, radF: 1130, radP: 2.4,
    boardF: 340, boardQ: 2.6, // the box: one resonance, Hz and sharpness (fitted to how strong the second partial starts beside the note; below the box's resonance the note itself is weak, so the lowest tines clink more than they sing)
    pull: 0.0015, at: 0.96, // the thumb bends the tine down this far, m, at this share of its length, and lets go (chosen)
    tauSoft: 2e-3, tauHard: 2e-5, // how long the letting go takes, s: the soft pad of a thumb (guessed) down to a nail (fitted: the recorded plucks let go at once, as far as the fit can tell)
  },
  // Claves: two thick hardwood sticks, one struck by the other, and both ring. Built 2026-12-09 from 12 recorded hits of three pairs (Versilian
  // Community Sample Library, CC0). A stick is a plain round bar, free at both ends, thick enough that thin-bar theory is wrong.
  // The recordings were made in rooms that ring longer than the sticks do (one set has a reverb laid over it), so ring times cannot be read from their
  // envelopes. The first build did read them so and rang nearly three times too long. Since 2026-12-11 they are read from the width of each peak,
  // which a room does not change (calibration/roomlines.py, claves_room.py).
  claves: {
    name: 'Claves', kind: 'pair',
    E: 20e9, rho: 1000, d: 0.025, // a dense hardwood (chosen, in the range of rosewood and its kin); 25 mm across (chosen). Length follows from the pitch: 20 cm at 2.3 kHz, as real ones are
    shear: 9.8, // how much easier the wood shears than it stretches (E over the shear stiffness): fitted, it puts the second partial at 2.4 times the note at 2.3 kHz, where the recorded sticks have it (a thin bar: 2.76)
    gammaB: 96, eta: 455e-9, // a partial dies at gammaB/2 + eta·ω²/2 per second (fitted to the note and the partial above it of three recorded pairs: at 2.3 kHz the note rings 0.07 s and the partial 0.02 s; the six medians are met within a factor of 1.2. Most of the loss is the hand)
    striker: 0.92, grip: 2, // the striking stick: its pitch beside the struck one's (one recorded pair sits there) and how much faster it dies in a closed hand (chosen)
    at: 0.42, hit: 0.3, // where the blow lands on the struck stick and which point of the striker lands, as shares of each length (chosen: a little off both middles, so both sound their second partial)
    kSoft: 1e8, kHard: 5e9, // how stiff the wood-on-wood contact is, N/m^1.5, along the Tone knob (chosen)
  },
  // A woodblock: a block of maple with a slot sawn into one side, leaving a tongue of wood over it; a beater strikes the tongue. Built 2026-12-11
  // from ten recorded hits of one block (Versilian Community Sample Library, CC0; calibration/woodblock.py, woodblock_fit.py). The tongue is a thin
  // plate with the grain along its length, held along its back edge and free at the front and both ends.
  woodblock: {
    name: 'Woodblock', kind: 'block',
    // sugar maple (cited: USDA Wood Handbook, FPL-GTR-282, ch. 5): stiffness along the grain (bending value 12.6 GPa, raised a tenth as the handbook advises), density at 12 % moisture,
    // and beside the stiffness along the grain: stiffness across it (radial), shear stiffness in the plane of the tongue, and how much it narrows when stretched along the grain
    E: 13.9e9, rho: 705, eR: 0.132, gLR: 0.111, nu: 0.424,
    wide: 0.2424, // how far the tongue sticks out beside its length (fitted: it puts the second partial a middle blow sounds at 2.22 times the note, where the recorded block has it; an ordinary block's 4.3 cm by 18 cm is 0.24)
    thick: 0.23, // its thickness beside how far it sticks out (chosen: 1 cm thick at F6, where the recorded block sounds; this sets the block's size, not its partials)
    Q: 28, // every partial dies in the same number of turns: at omega / (2 Q) per second (fitted: the recorded note rings 39 ms and its second partial 22 ms, which are Q 25 and 31; 28 is their geometric mean)
    at: 0.8, // how far out from the root the beater lands, as a share of the way to the front edge (chosen)
    beater: 0.02, // kg (chosen: about what the business end of a stick or a small rubber mallet weighs)
    kSoft: 5e6, kHard: 5e8, // how stiff the beater's contact is, N/m^1.5, along the Tone knob: soft rubber to a hard stick (chosen; the hard end is about the cited xylophone mallet's)
  },
};
// The hard end is the cited xylophone mallet, 12 g and K = 4.2e8 N/m^1.5. The soft end is chosen: a 30 g yarn head that
// stays on a bar for about 4 ms. The force goes as the squeeze to a power: 1.5 for the hard ball (Hertz, as cited), rising in a straight line to pSoft for the
// softest head, because wound yarn stiffens faster than a ball as it is squeezed; K is the stiffness the head shows at a squeeze of dref.
// pSoft is fitted: of the powers 1.5, 2, 2.5 and 3, the recordings sit closest to 2 at the heads the recorded mallets match (calibration/fit3.py),
// and 2.25 at the soft end puts 2 there. The recorded yarn, cord and rubber marimba mallets sit at heads 3, 5 and 6 of the 16, and the recorded vibraphone's mallet at 7
// (calibration/vibes_bright.py; the mallets themselves were not refitted for metal). The mallet arrives at v0, and is lifted (its force faded) between lift0 and lift1.
const MALLET = { kSoft: 3e5, kHard: 4.2e8, mSoft: 0.03, mHard: 0.012, v0: 1.5, pSoft: 2.25, pHard: 1.5, dref: 8e-4, lift0: 0.008, lift1: 0.01, jRef: 0.06 };
const AIR = { c: 343, rho: 1.2, along: 0.25, up: 0.6 }; // the ear: 25 cm along the bar from its middle, 60 cm up
// No two strokes of a player are alike. With Strokes on Varied a channel plays these five in a shuffled order: [speed as a multiple of v0, metres along the bar from the aimed spot].
// The sizes are chosen, not measured. Each one is a full strike of its own, so a faster stroke is also shorter on the bar and brighter.
const HAND = [[1, 0], [1.07, 0.006], [0.93, -0.006], [1.04, -0.01], [0.96, 0.01]];
const SPOTS = { center: 0.5, off: 0.4, node: -1, edge: 0.04 }; // where the mallet lands, as a fraction of the length; -1 is the first mode's node
const BAR_GRID = 200, BAR_MODES = 12, BAR_RATE = 768000, BAR_MAXLEN = 3.2, BAR_KEEP = 160, BAR_TAPE_SEC = 240;

/* the bar's shape, solved once: frequencies and mode shapes in units that every pitch shares */
const barShapes = {};
const cutOf = (C, f1) => { const k = C.cuts && f1 ? C.cuts[Math.max(0, Math.min(C.cuts.length - 1, Math.round(69 + 12 * Math.log2(f1 / 440)) - C.cutFrom))] : null; return k ? { depth: k[0], width: k[1] } : { depth: C.depth, width: C.width }; };
// the shape of the bar that plays f1 (without f1: the low bars' shape)
function barShape(id, f1) {
  const C = BARS[id], cut = cutOf(C, f1), key = id + '|' + cut.depth + '|' + cut.width;
  if (barShapes[key]) return barShapes[key];
  const N = BAR_GRID, n = N + 1, h = 1 / N, p = BAR_MODES + 6;
  const t = new Float64Array(n), m = new Float64Array(n);
  let area = 0;
  for (let j = 0; j < n; j++) {
    const u = Math.abs(j / N - 0.5) / (cut.width / 2);
    t[j] = u < 1 ? 1 - cut.depth * (1 - Math.pow(u, C.power)) : 1;
    m[j] = t[j] * h * (j === 0 || j === N ? 0.5 : 1);
    area += m[j];
  }
  // Stiffness from the bending energy: curvature at each inner point, weighted by thickness cubed. Free ends need
  // nothing more. Divided through by the lumped mass it is a symmetric matrix with two bands either side.
  const a0 = new Float64Array(n), a1 = new Float64Array(n), a2 = new Float64Array(n);
  for (let j = 1; j < N; j++) {
    const e = (t[j] * t[j] * t[j]) / (h * h * h);
    a0[j - 1] += e; a0[j] += 4 * e; a0[j + 1] += e;
    a1[j - 1] -= 2 * e; a1[j] -= 2 * e;
    a2[j - 1] += e;
  }
  for (let j = 0; j < n; j++) {
    a0[j] /= m[j];
    if (j + 1 < n) a1[j] /= Math.sqrt(m[j] * m[j + 1]);
    if (j + 2 < n) a2[j] /= Math.sqrt(m[j] * m[j + 2]);
  }
  const mul = (x, y) => {
    for (let i = 0; i < n; i++) {
      let s = a0[i] * x[i];
      if (i > 0) s += a1[i - 1] * x[i - 1];
      if (i > 1) s += a2[i - 2] * x[i - 2];
      if (i + 1 < n) s += a1[i] * x[i + 1];
      if (i + 2 < n) s += a2[i] * x[i + 2];
      y[i] = s;
    }
  };
  // factor (A + 1) once, then find the lowest modes by inverse iteration on a block of vectors
  const d = new Float64Array(n), l1 = new Float64Array(n), l2 = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    d[i] = a0[i] + 1 - (i > 0 ? l1[i - 1] * l1[i - 1] * d[i - 1] : 0) - (i > 1 ? l2[i - 2] * l2[i - 2] * d[i - 2] : 0);
    if (i + 1 < n) l1[i] = (a1[i] - (i > 0 ? l2[i - 1] * l1[i - 1] * d[i - 1] : 0)) / d[i];
    if (i + 2 < n) l2[i] = a2[i] / d[i];
  }
  const solve = (x) => {
    for (let i = 0; i < n; i++) x[i] -= (i > 0 ? l1[i - 1] * x[i - 1] : 0) + (i > 1 ? l2[i - 2] * x[i - 2] : 0);
    for (let i = 0; i < n; i++) x[i] /= d[i];
    for (let i = n - 1; i >= 0; i--) x[i] -= (i + 1 < n ? l1[i] * x[i + 1] : 0) + (i + 2 < n ? l2[i] * x[i + 2] : 0);
  };
  let X = [];
  for (let k = 0; k < p; k++) { const v = new Float64Array(n); for (let j = 0; j < n; j++) v[j] = Math.cos((k * Math.PI * j) / N); X.push(v); }
  const AY = X.map(() => new Float64Array(n)), H = new Float64Array(p * p), Vv = new Float64Array(p * p), lam = new Float64Array(p);
  // each pass shrinks the error in the highest mode kept by about four, so 24 passes reach the rounding floor
  for (let it = 0; it < 24; it++) {
    for (const v of X) solve(v);
    for (let pass = 0; pass < 2; pass++) for (let k = 0; k < p; k++) {
      const v = X[k];
      for (let q = 0; q < k; q++) { let s = 0; const u = X[q]; for (let j = 0; j < n; j++) s += u[j] * v[j]; for (let j = 0; j < n; j++) v[j] -= s * u[j]; }
      let s = 0; for (let j = 0; j < n; j++) s += v[j] * v[j];
      s = 1 / Math.sqrt(s); for (let j = 0; j < n; j++) v[j] *= s;
    }
    for (let k = 0; k < p; k++) mul(X[k], AY[k]);
    for (let r = 0; r < p; r++) for (let c = r; c < p; c++) { let s = 0; for (let j = 0; j < n; j++) s += X[r][j] * AY[c][j]; H[r * p + c] = H[c * p + r] = s; }
    jacobi(H, Vv, p);
    const order = []; for (let k = 0; k < p; k++) order.push(k);
    order.sort((x, y) => H[x * p + x] - H[y * p + y]);
    const nx = [];
    for (let k = 0; k < p; k++) {
      const c = order[k], v = new Float64Array(n);
      lam[k] = H[c * p + c];
      for (let q = 0; q < p; q++) { const f = Vv[q * p + c], u = X[q]; for (let j = 0; j < n; j++) v[j] += f * u[j]; }
      nx.push(v);
    }
    X = nx;
  }
  const phi = [];
  for (let k = 2; k < 2 + BAR_MODES; k++) { const v = X[k]; for (let j = 0; j < n; j++) v[j] /= Math.sqrt(m[j]); phi.push(v); }
  // the bar can also move as a whole: up and down, and rocking about its middle
  const r1 = new Float64Array(n), r2 = new Float64Array(n);
  let iz = 0;
  for (let j = 0; j < n; j++) iz += m[j] * (j / N - 0.5) * (j / N - 0.5);
  for (let j = 0; j < n; j++) { r1[j] = 1 / Math.sqrt(area); r2[j] = (j / N - 0.5) / Math.sqrt(iz); }
  let node = 0.2;
  for (let j = 0; j < N / 2; j++) if (phi[0][j] * phi[0][j + 1] <= 0) { node = (j + phi[0][j] / (phi[0][j] - phi[0][j + 1])) / N; break; }
  return (barShapes[key] = { t, m, area, node, lam: lam.slice(2, 2 + BAR_MODES), phi, r1, r2 });
}
// eigenvalues and vectors of a small symmetric matrix by Jacobi rotations; H comes back diagonal, V holds the vectors in columns
function jacobi(H, V, p) {
  for (let i = 0; i < p * p; i++) V[i] = 0;
  for (let i = 0; i < p; i++) V[i * p + i] = 1;
  for (let sweep = 0; sweep < 60; sweep++) {
    let off = 0, diag = 0;
    for (let r = 0; r < p; r++) for (let c = 0; c < p; c++) { if (r === c) diag += H[r * p + c] * H[r * p + c]; else off += H[r * p + c] * H[r * p + c]; }
    if (off <= 1e-30 * diag) break;
    for (let r = 0; r < p - 1; r++) for (let c = r + 1; c < p; c++) {
      const hrc = H[r * p + c];
      if (hrc === 0) continue;
      const th = (H[c * p + c] - H[r * p + r]) / (2 * hrc), tt = Math.sign(th || 1) / (Math.abs(th) + Math.sqrt(th * th + 1));
      const cs = 1 / Math.sqrt(tt * tt + 1), sn = tt * cs;
      for (let k = 0; k < p; k++) { const x = H[k * p + r], y = H[k * p + c]; H[k * p + r] = cs * x - sn * y; H[k * p + c] = sn * x + cs * y; }
      for (let k = 0; k < p; k++) { const x = H[r * p + k], y = H[c * p + k]; H[r * p + k] = cs * x - sn * y; H[c * p + k] = sn * x + cs * y; }
      for (let k = 0; k < p; k++) { const x = V[k * p + r], y = V[k * p + c]; V[k * p + r] = cs * x - sn * y; V[k * p + c] = sn * x + cs * y; }
    }
  }
}
const barAt = (v, x) => { const u = clamp(x, 0, 1) * BAR_GRID, j = Math.min(BAR_GRID - 1, Math.floor(u)), a = u - j; return (1 - a) * v[j] + a * v[j + 1]; };
const spotOf = (id, spot, f1) => { const x = SPOTS[spot] == null ? SPOTS.off : SPOTS[spot]; return x < 0 ? barShape(id, f1).node : x; };
function malletOf(hard) {
  const M = MALLET, hd = clamp(hard, 0, 1);
  return { K: Math.exp(Math.log(M.kSoft) + hd * (Math.log(M.kHard) - Math.log(M.kSoft))), m: M.mSoft + hd * (M.mHard - M.mSoft), p: M.pSoft + hd * (M.pHard - M.pSoft) };
}
const malletLift = (t) => (t <= MALLET.lift0 ? 1 : t >= MALLET.lift1 ? 0 : 0.5 * (1 + Math.cos((Math.PI * (t - MALLET.lift0)) / (MALLET.lift1 - MALLET.lift0))));

// The tube, tuned to the bar: how fast it loses sound (walls, and radiation from its mouth), how strongly the bar
// drives it, and the two rates that result: the bar's ring with the tube drawing on it, and the tube's own.
function barTube(C, S, f1, sc, ab) {
  const a = C.tubeR, w = 2 * Math.PI * f1, ka = (w * a) / AIR.c, St = Math.PI * a * a;
  const Sc = C.b >= 2 * a ? St : 2 * ((C.b / 2) * Math.sqrt(a * a - (C.b * C.b) / 4) + a * a * Math.asin(C.b / (2 * a)));
  const Q = 1 / (((C.tubeEnd || 1) * (ka * ka)) / (Math.PI * (1 + ka * ka)) + (AIR.c * 3e-5) / (Math.PI * a * Math.sqrt(f1)) + 1 / C.tubeQx);
  const at = w / (2 * Q), Mrad = (AIR.rho * 0.61 * a) / St, Mtot = (AIR.rho * (AIR.c / (4 * f1))) / (2 * St);
  const phic = barAt(S.phi[0], 0.5) * sc, g = (C.gap * Sc * w * Mrad * Math.abs(phic)) / (2 * Math.sqrt(Mtot));
  if (C.tubeFlat) {
    // A tube tuned below its bar: bar and tube as two coupled rings, the tube's turning D rad/s slower. The pair's two rates are the roots of
    // (s - ab)(s - at - iD) + g² = 0. The slow one is the bar's ring with the tube drawing on it; the tube's answer builds as
    // (1 - exp(-dd·t)) / dd with dd = dr + i·di, twice the square root below: it swells, overshoots and settles, turning against the bar as it does.
    const flat = C.tubeFlat * Math.pow(f1 / (440 * Math.pow(2, -9 / 12)), C.tubeFlatP || 0); // cents below the bar: tubeFlat at C4
    const D = w * (1 - Math.pow(2, -flat / 1200)), hr = (at - ab) / 2, hi = D / 2;
    const zr = hr * hr - hi * hi - g * g, zi = 2 * hr * hi, mag = Math.hypot(zr, zi);
    const rr = Math.sqrt((mag + zr) / 2), ri = (zi < 0 ? -1 : 1) * Math.sqrt((mag - zr) / 2), as = (ab + at) / 2 - rr;
    return { Q, at, g, as, af: as + 2 * rr, dr: 2 * rr, di: 2 * ri, Sc, Mrad, Mtot, phic };
  }
  const half = (at - ab) / 2, disc = half * half - g * g, mean = (ab + at) / 2;
  const as = disc > 0 ? mean - Math.sqrt(disc) : mean, af = disc > 0 ? mean + Math.sqrt(disc) : mean;
  return { Q, at, g, as, af, Sc, Mrad, Mtot, phic };
}

// One strike, start to finish. While the mallet can still touch the bar (to lift1) the modes and the mallet are stepped
// together far above the audio rate; after that every mode rings freely and is written out in closed form.
// The sound is the bar's own radiation, mode by mode, plus the tube's: the first mode's motion, swelling in.
function barRender(id, f1, hard, x, sr, opt) {
  opt = opt || {};
  const C = BARS[id], S = barShape(id, f1), n = BAR_MODES, M = malletOf(hard);
  const w1 = 2 * Math.PI * f1, L = Math.pow((S.lam[0] * C.E * C.h * C.h) / (12 * C.rho), 0.25) / Math.sqrt(w1);
  const sc = 1 / Math.sqrt(C.rho * C.b * C.h * L);
  const w = new Float64Array(n), al = new Float64Array(n), wd = new Float64Array(n), ph = new Float64Array(n), D = new Float64Array(n);
  for (let i = 0; i < n; i++) { w[i] = w1 * Math.sqrt(S.lam[i] / S.lam[0]); al[i] = C.gammaB / 2 + (C.eta * w[i] * w[i]) / 2; }
  if (C.radK) {
    // a metal bar: above the fundamental the partials die by what they send into the air, which rises steeply with pitch and then levels off
    for (let i = 0; i < n; i++) { const u = Math.pow(w[i] / (2 * Math.PI * C.radF), C.radP); al[i] += (C.radK * u) / (1 + u); }
    al[0] = C.gamma1 / 2;
  }
  const T = barTube(C, S, f1, sc, al[0]);
  al[0] = T.as;
  if (opt.lossless) al.fill(0);
  const rg1 = barAt(S.r1, x) * sc, rg2 = barAt(S.r2, x) * sc;
  // what each mode sends to the ear: the bar as a line of small sources, with a dipole factor for its width
  for (let i = 0; i < n; i++) {
    wd[i] = Math.sqrt(w[i] * w[i] - al[i] * al[i]);
    ph[i] = barAt(S.phi[i], x) * sc;
    const k = w[i] / AIR.c, kd = k * (C.dipole || C.b);
    let re = 0, im = 0;
    for (let j = 0; j <= BAR_GRID; j++) {
      const xs = (j / BAR_GRID - 0.5) * L - AIR.along, r = Math.sqrt(xs * xs + AIR.up * AIR.up), hw = (j === 0 || j === BAR_GRID ? 0.5 : 1) / BAR_GRID;
      re += (S.phi[i][j] * Math.cos(k * r) * hw) / r; im -= (S.phi[i][j] * Math.sin(k * r) * hw) / r;
    }
    // its phase at the ear is rounded to with or against the mode's own motion, so that flipping a shape's sign changes nothing
    const r0 = Math.hypot(AIR.along, AIR.up), sg = re * Math.cos(k * r0) - im * Math.sin(k * r0) < 0 ? -1 : 1;
    D[i] = w[i] / (2 * Math.PI) < 0.45 * sr ? (sg * C.b * L * sc * Math.sqrt(re * re + im * im) * kd) / Math.sqrt(1 + kd * kd) : 0;
  }
  const os = Math.ceil(BAR_RATE / sr), dt = 1 / (sr * os), nc = Math.round(MALLET.lift1 * sr), Tc = nc / sr;
  const a11 = new Float64Array(n), a12 = new Float64Array(n), a21 = new Float64Array(n), a22 = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const e = Math.exp(-al[i] * dt), c = Math.cos(wd[i] * dt), s = Math.sin(wd[i] * dt);
    a11[i] = e * (c + (al[i] / wd[i]) * s); a12[i] = (e * s) / wd[i]; a21[i] = (-e * w[i] * w[i] * s) / wd[i]; a22[i] = e * (c - (al[i] / wd[i]) * s);
  }
  const ring = Math.min(BAR_MAXLEN, Math.log(2000) / (opt.lossless ? 4 : al[0]));
  const ntot = opt.len || Math.ceil((ring + Tc) * sr), out = new Float64Array(ntot), tube = opt.split ? new Float64Array(ntot) : null; // tube: the tube's share alone, for the motor
  const q = new Float64Array(n), p = new Float64Array(n);
  const vIn = opt.v || MALLET.v0;
  let b1 = 0, v1 = 0, b2 = 0, v2 = 0, y = 0, vy = vIn, sumF = 0, sumTF = 0, maxF = 0, tIn = -1, tOut = 0;
  const reach = (qq, r1, r2) => { let s = rg1 * r1 + rg2 * r2; for (let i = 0; i < n; i++) s += ph[i] * qq[i]; return s; };
  // a yarn head stiffens faster than a hard ball: force goes as squeeze to the power M.p; K keeps its meaning at a squeeze of dref
  const Kp = M.K * Math.pow(MALLET.dref, 1.5 - M.p);
  const push = (tt, dd) => (dd > 0 ? Kp * Math.pow(dd, M.p) * malletLift(tt) : 0);
  const qt = new Float64Array(n), pt = new Float64Array(n);
  let nb1 = 0, nb2 = 0, ny = 0;
  for (let k = 0; k < nc; k++) {
    for (let j = 0; j < os; j++) {
      const tt = (k * os + j) * dt, F0 = push(tt, y - reach(q, b1, b2));
      if (j === 0) { let s = 0; for (let i = 0; i < n; i++) s += D[i] * (ph[i] * F0 - 2 * al[i] * p[i] - w[i] * w[i] * q[i]); out[k] = s; }
      if (F0 > 0 || y + vy * dt > reach(q, b1, b2) - 1e-5) {
        // Near contact: look ahead with the force held, then redo the step twice with the force running in a straight
        // line to its value at the far end. Each mode's answer to such a force is exact, so the fast modes stay true.
        for (let i = 0; i < n; i++) { const qp = (ph[i] * F0) / (w[i] * w[i]); qt[i] = qp + a11[i] * (q[i] - qp) + a12[i] * p[i]; }
        let F1 = push(tt + dt, y + vy * dt - (0.5 * F0 * dt * dt) / M.m - reach(qt, b1 + v1 * dt + 0.5 * rg1 * F0 * dt * dt, b2 + v2 * dt + 0.5 * rg2 * F0 * dt * dt));
        for (let pass = 0; pass < 2; pass++) {
          const sl = (F1 - F0) / dt, hd = 0.5 * F0 * dt * dt + (sl * dt * dt * dt) / 6, im = 0.5 * (F0 + F1) * dt;
          for (let i = 0; i < n; i++) {
            const w2 = w[i] * w[i], vp = (ph[i] * sl) / w2, base = (ph[i] * F0) / w2 - (2 * al[i] * vp) / w2, dq = q[i] - base, dp = p[i] - vp;
            qt[i] = base + vp * dt + a11[i] * dq + a12[i] * dp; pt[i] = vp + a21[i] * dq + a22[i] * dp;
          }
          nb1 = b1 + v1 * dt + rg1 * hd; nb2 = b2 + v2 * dt + rg2 * hd; ny = y + vy * dt - hd / M.m;
          if (pass === 0) F1 = push(tt + dt, ny - reach(qt, nb1, nb2));
          else { v1 += rg1 * im; v2 += rg2 * im; vy -= im / M.m; }
        }
        q.set(qt); p.set(pt); b1 = nb1; b2 = nb2; y = ny;
      } else {
        for (let i = 0; i < n; i++) { const qi = q[i], pi = p[i]; q[i] = a11[i] * qi + a12[i] * pi; p[i] = a21[i] * qi + a22[i] * pi; }
        b1 += v1 * dt; b2 += v2 * dt; y += vy * dt;
      }
      if (F0 > 0) { sumF += F0 * dt; sumTF += tt * F0 * dt; if (tIn < 0) tIn = tt; tOut = tt; if (F0 > maxF) maxF = F0; }
    }
  }
  // free ringing from Tc on: each mode's acceleration as a turning, shrinking arrow
  const aT = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    aT[i] = -2 * al[i] * p[i] - w[i] * w[i] * q[i];
    if (!D[i]) continue;
    const jT = -2 * al[i] * aT[i] - w[i] * w[i] * p[i];
    let zr = D[i] * aT[i], zi = (-D[i] * (jT + al[i] * aT[i])) / wd[i];
    const e = Math.exp(-al[i] / sr), cr = e * Math.cos(wd[i] / sr), ci = e * Math.sin(wd[i] / sr);
    const stop = al[i] > 0 ? Math.min(ntot, nc + Math.ceil((16 / al[i]) * sr)) : ntot;
    for (let k = nc; k < stop; k++) { out[k] += zr; const t0 = zr * cr - zi * ci; zi = zr * ci + zi * cr; zr = t0; }
  }
  // the tube: the first mode's velocity (run both ways from Tc as if free), swelling in from the middle of the blow
  const tstar = sumF > 0 ? sumTF / sumF : 0, Gt = (C.gap * T.Sc * w1 * w1 * T.Mrad * T.phic) / (2 * T.Mtot * Math.hypot(AIR.along, AIR.up));
  const dd = T.af - T.as, k0 = Math.max(0, Math.ceil(tstar * sr - 1e-9));
  if (!opt.lossless && k0 < ntot) {
    const tau0 = k0 / sr - Tc, e0 = Math.exp(-al[0] * tau0), c0 = Math.cos(wd[0] * tau0), s0 = Math.sin(wd[0] * tau0), sv = (aT[0] + al[0] * p[0]) / wd[0];
    let zr = e0 * (p[0] * c0 + sv * s0), zi = e0 * (p[0] * s0 - sv * c0);
    const e = Math.exp(-al[0] / sr), cr = e * Math.cos(wd[0] / sr), ci = e * Math.sin(wd[0] / sr), ed = Math.exp(-dd / sr);
    let fall = Math.exp(-dd * (k0 / sr - tstar)), since = k0 / sr - tstar;
    if (T.di) {
      // a tube off its bar's pitch: the same law with a rate that also turns, so the tube's answer is an arrow of its own against the bar's
      const den = T.dr * T.dr + T.di * T.di, sr1 = ed * Math.cos(T.di / sr), si1 = -ed * Math.sin(T.di / sr);
      let fr = fall * Math.cos(T.di * since), fi = -fall * Math.sin(T.di * since);
      for (let k = k0; k < ntot; k++) {
        const nr = 1 - fr, ni = -fi, rr = (nr * T.dr + ni * T.di) / den, ri = (ni * T.dr - nr * T.di) / den;
        const tv = Gt * (zr * rr - zi * ri);
        out[k] += tv; if (tube) tube[k] = tv;
        const t0 = zr * cr - zi * ci; zi = zr * ci + zi * cr; zr = t0;
        const f0 = fr * sr1 - fi * si1; fi = fr * si1 + fi * sr1; fr = f0;
      }
    } else for (let k = k0; k < ntot; k++) {
      const tv = Gt * zr * (dd < 1e-9 ? since : (1 - fall) / dd);
      out[k] += tv; if (tube) tube[k] = tv;
      const t0 = zr * cr - zi * ci; zi = zr * ci + zi * cr; zr = t0;
      fall *= ed; since += 1 / sr;
    }
  }
  // level: a short blow of jRef newton seconds at the usual spot would put the tube's swell at 0.2 (for a tube off its bar's pitch: where the swell settles); a knock is held to 0.5
  const tm = dd < 1e-9 ? 1 / T.as : Math.log(T.af / T.as) / dd, hmax = T.di ? 1 / Math.hypot(T.dr, T.di) : dd < 1e-9 ? tm * Math.exp(-1) : Math.exp(-T.as * tm) / T.af;
  let peak = 0;
  for (let k = 0; k < ntot; k++) { const v = Math.abs(out[k]); if (v > peak) peak = v; }
  let gain = 0.2 / (Math.abs(Gt * barAt(S.phi[0], SPOTS.off) * sc) * MALLET.jRef * hmax);
  if (peak * gain > 0.5) gain = 0.5 / peak;
  let energy = 0.5 * (v1 * v1 + v2 * v2) + 0.5 * M.m * vy * vy;
  for (let i = 0; i < n; i++) energy += 0.5 * (p[i] * p[i] + w[i] * w[i] * q[i] * q[i]);
  return { out, tubeOut: tube, gain, peak, as: T.as, af: T.af, tube: T, L, w, al, D, Tc, tstar, contact: tIn < 0 ? 0 : tOut - tIn + dt, maxF, impulse: sumF, vOut: vy, energy, energy0: 0.5 * M.m * vIn * vIn, q, p };
}

/* a tine: a strip clamped at one end, bent at the tip and let go */
// A clamped strip's modes are known in closed form: frequencies go as the squares of the roots of cos(x)·cosh(x) = -1, which puts the partials at
// 1, 6.27 and 17.55 times the note for a bare strip. Each shape's own mass (the mean of shape² along the strip, plus the tip's weight) is kept beside it.
const TINE_MODES = 6;
const TINE = (() => {
  // with a weight mu at the tip the roots are those of 1 + cos·cosh + mu·x·(cos·sinh - sin·cosh) = 0, and a mode's mass gains mu·shape(tip)²
  const mu = BARS.kalimba.tip, g = (x) => 1 + Math.cos(x) * Math.cosh(x) + mu * x * (Math.cos(x) * Math.sinh(x) - Math.sin(x) * Math.cosh(x)), out = [];
  for (let n = 0; n < TINE_MODES; n++) {
    let a = n * Math.PI + 0.3, b = (n + 1) * Math.PI + 0.3;
    for (let it = 0; it < 80; it++) { const m = (a + b) / 2; if (g(a) * g(m) <= 0) b = m; else a = m; }
    const beta = (a + b) / 2;
    const sigma = (Math.cosh(beta) + Math.cos(beta)) / (Math.sinh(beta) + Math.sin(beta)), f = (xi) => { const u = beta * xi; return Math.cosh(u) - Math.cos(u) - sigma * (Math.sinh(u) - Math.sin(u)); };
    let m = 0; const N = 4000;
    for (let j = 0; j <= N; j++) { const v = f(j / N); m += v * v * (j === 0 || j === N ? 1 : j % 2 ? 4 : 2); }
    out.push({ beta, sigma, mass: m / (3 * N) + mu * f(1) * f(1) });
  }
  return out;
})();
const tinePhi = (n, xi) => { const m = TINE[n], u = m.beta * xi; return Math.cosh(u) - Math.cos(u) - m.sigma * (Math.sinh(u) - Math.sin(u)); };
// One pluck. The thumb holds the tine bent by a force at one point, then the force dies away as exp(-t/tau). Each mode starts at rest in its bent
// place and answers that in closed form. The sound is the push of the tine's root on the bridge, mode by mode, through the box's one resonance.
function tineRender(id, f1, hard, x, sr, opt) {
  opt = opt || {};
  const C = BARS[id], n = TINE_MODES, w1 = 2 * Math.PI * f1, b1 = TINE[0].beta;
  const L = (b1 * Math.pow((C.E * C.h * C.h) / (12 * C.rho), 0.25)) / Math.sqrt(w1), EI = (C.E * C.b * C.h * C.h * C.h) / 12;
  const tau = Math.exp(Math.log(C.tauSoft) + clamp(hard, 0, 1) * (Math.log(C.tauHard) - Math.log(C.tauSoft)));
  const F0 = ((3 * EI * C.pull) / Math.pow(x * L, 3)) * (opt.v || 1), mass = C.rho * C.b * C.h * L;
  const w = new Float64Array(n), al = new Float64Array(n), D = new Float64Array(n);
  const box = (f) => { const u = f / C.boardF; return (u * u) / Math.sqrt((1 - u * u) * (1 - u * u) + (u / C.boardQ) * (u / C.boardQ)); };
  for (let i = 0; i < n; i++) {
    w[i] = w1 * (TINE[i].beta / b1) * (TINE[i].beta / b1); const u = Math.pow(w[i] / (2 * Math.PI * C.radF), C.radP); al[i] = C.gammaB / 2 + (C.eta * w[i] * w[i]) / 2 + (C.radK * u) / (1 + u);
    D[i] = w[i] / (2 * Math.PI) < 0.45 * sr ? box(w[i] / (2 * Math.PI)) * 2 * TINE[i].sigma * Math.pow(TINE[i].beta, 3) : 0;   // push on the bridge for one unit of that mode, through the box
  }
  const ring = Math.min(BAR_MAXLEN, Math.log(2000) / al[0]), ntot = opt.len || Math.ceil(ring * sr), out = new Float64Array(ntot);
  for (let i = 0; i < n; i++) {
    if (!D[i]) continue;
    const G = (tinePhi(i, x) * F0) / (mass * TINE[i].mass), P = G / (1 / (tau * tau) - (2 * al[i]) / tau + w[i] * w[i]), A = G / (w[i] * w[i]) - P;
    const wd = Math.sqrt(w[i] * w[i] - al[i] * al[i]), B = (P / tau + al[i] * A) / wd, k = D[i] / w[i];
    const cc = -al[i] * A + wd * B, ss = -al[i] * B - wd * A, stop = Math.min(ntot, Math.ceil((16 / al[i]) * sr));
    for (let j = 0; j < ntot; j++) {
      const t = j / sr;
      out[j] += k * ((j < stop ? Math.exp(-al[i] * t) * (cc * Math.cos(wd * t) + ss * Math.sin(wd * t)) : 0) - (P / tau) * Math.exp(-t / tau));   // the mode's speed, over its frequency
    }
  }
  // level: a pluck let go at once at the usual place would put the note itself at 0.2; a note that would pass 0.5 is turned down whole
  let peak = 0;
  for (let j = 0; j < ntot; j++) { const v = Math.abs(out[j]); if (v > peak) peak = v; }
  let gain = 0.2 / Math.abs((D[0] * tinePhi(0, C.at) * 3 * EI * C.pull) / (Math.pow(C.at * L, 3) * mass * TINE[0].mass * w[0] * w[0]));
  if (peak * gain > 0.5) gain = 0.5 / peak;
  return { out, tubeOut: null, gain, peak, as: al[0], L, w, al, D, tau };
}
const isTine = (id) => BARS[id] && BARS[id].kind === 'tine';
const barKind = (id) => (BARS[id] && BARS[id].kind) || '';

/* claves: two thick sticks */
// A free bar's roots (cos·cosh = 1) and shapes are known. Thickness is allowed for by the usual first correction (the bar's own turning and
// shearing): each partial is lowered by 1/sqrt(1 + c·root²), c = (radius of gyration / length)²·(1 + shear). The shapes are left as a thin bar's.
const STICK_MODES = 4;
const STICK = (() => {
  const g = (x) => Math.cos(x) * Math.cosh(x) - 1, out = [];
  for (let n = 0; n < STICK_MODES; n++) {
    let a = (n + 1) * Math.PI + 0.5, b = (n + 2) * Math.PI;
    for (let it = 0; it < 80; it++) { const m = (a + b) / 2; if (g(a) * g(m) <= 0) b = m; else a = m; }
    const beta = (a + b) / 2;
    out.push({ beta, sigma: (Math.cosh(beta) - Math.cos(beta)) / (Math.sinh(beta) - Math.sin(beta)) });
  }
  return out;
})();
const stickPhi = (n, xi) => { const m = STICK[n], u = m.beta * xi; return Math.cosh(u) + Math.cos(u) - m.sigma * (Math.sinh(u) + Math.sin(u)); };
// one stick tuned to f1: its length, mass, and each partial's frequency and loss
function stickOf(C, f1, lossX) {
  const r = C.d / 4, c0 = Math.sqrt(C.E / C.rho), b1 = STICK[0].beta;
  const fOf = (L, n) => { const b = STICK[n].beta; return (b * b * r * c0) / (2 * Math.PI * L * L * Math.sqrt(1 + (r / L) * (r / L) * (1 + C.shear) * b * b)); };
  let lo = 0.005, hi = 5;
  for (let it = 0; it < 80; it++) { const m = (lo + hi) / 2; if (fOf(m, 0) > f1) lo = m; else hi = m; }
  const L = (lo + hi) / 2, w = [], al = [];
  for (let n = 0; n < STICK_MODES; n++) { w.push(2 * Math.PI * fOf(L, n)); al.push(lossX * (C.gammaB / 2 + (C.eta * w[n] * w[n]) / 2)); }
  return { L, M: (C.rho * Math.PI * C.d * C.d * L) / 4, w, al };
}
// One blow. The striker arrives at v; the two sticks meet through a Hertz spring at one point of each, and every partial of both, with each
// stick's own flight and turn, is stepped together through the contact (Runge-Kutta, far above the audio rate). After that both ring freely.
function claveRender(id, f1, hard, x, sr, opt) {
  opt = opt || {};
  const C = BARS[id], n = STICK_MODES, A = stickOf(C, f1, 1), B = stickOf(C, f1 * C.striker, C.grip), S2 = [A, B], xs = [x, C.hit];
  const K = Math.exp(Math.log(C.kSoft) + clamp(hard, 0, 1) * (Math.log(C.kHard) - Math.log(C.kSoft))), v0 = opt.v || MALLET.v0;
  const ph = S2.map((s, k) => STICK.map((_, i) => stickPhi(i, xs[k]))), rg = S2.map((s, k) => (1 + 12 * (xs[k] - 0.5) * (xs[k] - 0.5)) / s.M);
  const D = S2.map((s) => s.w.map((w) => { const kd = (w / AIR.c) * C.d; return w / (2 * Math.PI) < 0.45 * sr ? kd / Math.sqrt(1 + kd * kd) : 0; }));
  // state: for each stick, q and p of each partial, then the contact point's own flight z and its speed
  const N = 2 * (2 * n + 2), y = new Float64Array(N); y[2 * n + 2 + 2 * n + 1] = v0;   // the striker (second) comes in; the struck stick is the first and moves toward +
  const force = (s) => { let d = s[2 * n + 2 + 2 * n] - s[2 * n]; for (let i = 0; i < n; i++) d += ph[1][i] * s[2 * n + 2 + i] - ph[0][i] * s[i]; return d > 0 ? K * Math.pow(d, 1.5) : 0; };
  const rhs = (s, o) => {
    const F = force(s);
    for (let k = 0; k < 2; k++) {
      const off = k * (2 * n + 2), sg = k === 0 ? 1 : -1, st = S2[k];
      for (let i = 0; i < n; i++) { o[off + i] = s[off + n + i]; o[off + n + i] = (sg * ph[k][i] * F) / st.M - 2 * st.al[i] * s[off + n + i] - st.w[i] * st.w[i] * s[off + i]; }
      o[off + 2 * n] = s[off + 2 * n + 1]; o[off + 2 * n + 1] = sg * rg[k] * F;
    }
    return F;
  };
  const acc = (s, F) => { let a = 0; for (let k = 0; k < 2; k++) { const off = k * (2 * n + 2), sg = k === 0 ? 1 : -1, st = S2[k]; for (let i = 0; i < n; i++) a += D[k][i] * ((sg * ph[k][i] * F) / st.M - 2 * st.al[i] * s[off + n + i] - st.w[i] * st.w[i] * s[off + i]); } return a; };
  const os = Math.ceil(4e6 / sr), dt = 1 / (sr * os), nc = Math.round(0.004 * sr), Tc = nc / sr;   // long enough for the heaviest pair to part
  const ring = Math.min(BAR_MAXLEN, Math.log(2000) / A.al[0]), ntot = opt.len || Math.ceil((ring + Tc) * sr), out = new Float64Array(ntot);
  const k1 = new Float64Array(N), k2 = new Float64Array(N), k3 = new Float64Array(N), k4 = new Float64Array(N), tmp = new Float64Array(N);
  let contact = 0;
  for (let j = 0; j < nc; j++) {
    out[j] = acc(y, force(y));
    for (let q = 0; q < os; q++) {
      if (rhs(y, k1) > 0) contact += dt;
      for (let i = 0; i < N; i++) tmp[i] = y[i] + 0.5 * dt * k1[i]; rhs(tmp, k2);
      for (let i = 0; i < N; i++) tmp[i] = y[i] + 0.5 * dt * k2[i]; rhs(tmp, k3);
      for (let i = 0; i < N; i++) tmp[i] = y[i] + dt * k3[i]; rhs(tmp, k4);
      for (let i = 0; i < N; i++) y[i] += (dt / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]);
    }
  }
  for (let k = 0; k < 2; k++) {
    const off = k * (2 * n + 2), st = S2[k];
    for (let i = 0; i < n; i++) {
      if (!D[k][i]) continue;
      const w = st.w[i], a = st.al[i], wd = Math.sqrt(w * w - a * a), a0 = -2 * a * y[off + n + i] - w * w * y[off + i], j0 = -2 * a * a0 - w * w * y[off + n + i], sv = (j0 + a * a0) / wd;
      for (let j = nc; j < ntot; j++) { const tt = (j - nc) / sr; out[j] += D[k][i] * Math.exp(-a * tt) * (a0 * Math.cos(wd * tt) + sv * Math.sin(wd * tt)); }
    }
  }
  // level: a click is all peak, so the plain blow is set to peak at 0.4
  let peak = 0;
  for (let j = 0; j < ntot; j++) { const v = Math.abs(out[j]); if (v > peak) peak = v; }
  return { out, tubeOut: null, gain: 0.4 / peak, peak, as: A.al[0], L: A.L, w: A.w, wB: B.w, al: A.al, contact, still: force(y) };
}

/* a woodblock: a tongue of wood over a slot */
// The tongue's partials come from its bending energy as a plate that is far stiffer along the grain than across it (Rayleigh-Ritz: the shape is a sum of
// Legendre polynomials along the length times polynomials across that have no height and no slope at the root). With lengths counted in widths, r the
// width over the length, e the stiffness along over across, nu the narrowing and g the twisting stiffness beside the bending stiffness across:
//   K = e·r⁴·A2⊗B0 + A0⊗B2 + nu·r²·(A20⊗B02 + A02⊗B20) + 4·g·r²·A1⊗B1,  M = A0⊗B0,  ω² = λ·D/(ρ·h·b⁴)
// where A and B are the integrals of products of the shapes' 0th, 1st and 2nd derivatives along and across. A blow at the middle of the length sounds
// partials at 1, 2.22 and 6.2 to 6.7 times the note; a blow toward an end also sounds the tongue twisting, at 1.32 and 3.87 times.
const BLOCK_NX = 10, BLOCK_NY = 6, BLOCK_NQ = 16, BLOCK_MODES = 9, BLOCK_GX = 24, BLOCK_GY = 8;
const blockShapes = {};
// Legendre polynomials of u in 0..1 and their first two slopes: out[d][i]; with root, each is times u² (no height and no slope at u = 0)
function blockPoly(n, u, root) {
  const z = 2 * u - 1, P = [1, z], P1 = [0, 1], P2 = [0, 0], out = [[], [], []];
  for (let k = 2; k < n; k++) { P.push(((2 * k - 1) * z * P[k - 1] - (k - 1) * P[k - 2]) / k); P1.push(P1[k - 2] + (2 * k - 1) * P[k - 1]); P2.push(P2[k - 2] + (2 * k - 1) * P1[k - 1]); }
  for (let i = 0; i < n; i++) {
    const p = P[i], d1 = 2 * P1[i], d2 = 4 * P2[i];
    if (root) { out[0].push(u * u * p); out[1].push(2 * u * p + u * u * d1); out[2].push(2 * p + 4 * u * d1 + u * u * d2); } else { out[0].push(p); out[1].push(d1); out[2].push(d2); }
  }
  return out;
}
function blockShape(id) {
  if (blockShapes[id]) return blockShapes[id];
  const C = BARS[id], nx = BLOCK_NX, ny = BLOCK_NY, nq = BLOCK_NQ, N = nx * ny;
  // Gauss's points and weights on 0..1: the roots of the Legendre polynomial of degree nq, by Newton's steps
  const gu = [], gw = [];
  for (let i = 0; i < nq; i++) {
    let z = Math.cos((Math.PI * (i + 0.75)) / (nq + 0.5)), dp = 1;
    for (let it = 0; it < 60; it++) {
      let p0 = 1, p1 = z;
      for (let k = 2; k <= nq; k++) { const p2 = ((2 * k - 1) * z * p1 - (k - 1) * p0) / k; p0 = p1; p1 = p2; }
      dp = (nq * (z * p1 - p0)) / (z * z - 1);
      if (it === 59) break;
      z -= p1 / dp;
    }
    gu.push((z + 1) / 2); gw.push(1 / ((1 - z * z) * dp * dp));
  }
  const inner = (n, root) => {
    const v = gu.map((u) => blockPoly(n, u, root)), I = (a, b) => { const m = new Float64Array(n * n); for (let q = 0; q < nq; q++) for (let i = 0; i < n; i++) for (let k = 0; k < n; k++) m[i * n + k] += gw[q] * v[q][a][i] * v[q][b][k]; return m; };
    return [I(0, 0), I(1, 1), I(2, 2), I(2, 0)];
  };
  const [A0, A1, A2, A20] = inner(nx, false), [B0, B1, B2, B20] = inner(ny, true);
  const r = C.wide, r2 = r * r, e = 1 / C.eR, g = (C.gLR / C.eR) * (1 - C.nu * C.nu * C.eR);
  const K = new Float64Array(N * N), M = new Float64Array(N * N);
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) for (let k = 0; k < nx; k++) for (let l = 0; l < ny; l++) {
    const a = i * nx + k, at = k * nx + i, b = j * ny + l, bt = l * ny + j, row = (i * ny + j) * N + k * ny + l;
    K[row] = e * r2 * r2 * A2[a] * B0[b] + A0[a] * B2[b] + C.nu * r2 * (A20[a] * B20[bt] + A20[at] * B20[b]) + 4 * g * r2 * A1[a] * B1[b];
    M[row] = A0[a] * B0[b];
  }
  // M = G·Gᵀ (Cholesky), then the plain symmetric problem G⁻¹·K·G⁻ᵀ by Jacobi's rotations
  const G = new Float64Array(N * N);
  for (let i = 0; i < N; i++) for (let j = 0; j <= i; j++) {
    let s = M[i * N + j];
    for (let k = 0; k < j; k++) s -= G[i * N + k] * G[j * N + k];
    G[i * N + j] = i === j ? Math.sqrt(s) : s / G[j * N + j];
  }
  const H = new Float64Array(N * N), V = new Float64Array(N * N), col = new Float64Array(N);
  for (let c = 0; c < N; c++) {   // H = G⁻¹·K, a column at a time
    for (let i = 0; i < N; i++) { let s = K[i * N + c]; for (let k = 0; k < i; k++) s -= G[i * N + k] * col[k]; col[i] = s / G[i * N + i]; }
    for (let i = 0; i < N; i++) H[i * N + c] = col[i];
  }
  for (let rr = 0; rr < N; rr++) {   // H = H·G⁻ᵀ, a row at a time
    for (let i = 0; i < N; i++) { let s = H[rr * N + i]; for (let k = 0; k < i; k++) s -= G[i * N + k] * col[k]; col[i] = s / G[i * N + i]; }
    for (let i = 0; i < N; i++) H[rr * N + i] = col[i];
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < i; j++) H[i * N + j] = H[j * N + i] = 0.5 * (H[i * N + j] + H[j * N + i]);
  jacobi(H, V, N);
  const order = []; for (let k = 0; k < N; k++) order.push(k);
  order.sort((x, y) => H[x * N + x] - H[y * N + y]);
  const lam = [], coef = [];
  for (let k = 0; k < BLOCK_MODES; k++) {
    const c = order[k], v = new Float64Array(N);
    lam.push(H[c * N + c]);
    for (let i = N - 1; i >= 0; i--) { let s = V[i * N + c]; for (let q = i + 1; q < N; q++) s -= G[q * N + i] * v[q]; v[i] = s / G[i * N + i]; }   // back through Gᵀ
    coef.push(v);
  }
  const S = { lam, coef, grid: [], node: 0.23 };
  // each shape on the grid of small sources it is heard as, and where along the strike line the second sounding partial stands still
  const gx = [], gy = [];
  for (let i = 0; i < BLOCK_GX; i++) gx.push(blockPoly(nx, (i + 0.5) / BLOCK_GX, false)[0]);
  for (let j = 0; j < BLOCK_GY; j++) gy.push(blockPoly(ny, (j + 0.5) / BLOCK_GY, true)[0]);
  for (let k = 0; k < BLOCK_MODES; k++) {
    const v = new Float64Array(BLOCK_GX * BLOCK_GY);
    for (let a = 0; a < BLOCK_GX; a++) for (let b = 0; b < BLOCK_GY; b++) { let s = 0; for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) s += coef[k][i * ny + j] * gx[a][i] * gy[b][j]; v[b * BLOCK_GX + a] = s; }
    S.grid.push(v);
  }
  blockShapes[id] = S;
  let lo = 0.05, hi = 0.45;
  if (blockAt(id, 2, lo, C.at) * blockAt(id, 2, hi, C.at) < 0) { for (let it = 0; it < 60; it++) { const m = (lo + hi) / 2; if (blockAt(id, 2, lo, C.at) * blockAt(id, 2, m, C.at) <= 0) hi = m; else lo = m; } S.node = (lo + hi) / 2; }
  return S;
}
// the height of partial k at x along the length and y out from the root (both 0..1); the mean of its square over the tongue is 1
function blockAt(id, k, x, y) {
  const S = blockShape(id), X = blockPoly(BLOCK_NX, x, false)[0], Y = blockPoly(BLOCK_NY, y, true)[0], c = S.coef[k];
  let s = 0;
  for (let i = 0; i < BLOCK_NX; i++) for (let j = 0; j < BLOCK_NY; j++) s += c[i * BLOCK_NY + j] * X[i] * Y[j];
  return s;
}
// the tongue that sounds f1: how far it sticks out, its thickness, length and mass. Every block has the same proportions, so a lower one is larger all round.
function blockOf(C, S, f1) {
  const cy = Math.sqrt((C.E * C.eR) / (12 * C.rho * (1 - C.nu * C.nu * C.eR))), b = (Math.sqrt(S.lam[0]) * C.thick * cy) / (2 * Math.PI * f1), h = C.thick * b, L = b / C.wide;
  return { b, h, L, M: C.rho * h * L * b };
}
const blockSpot = (id, spot) => { const x = SPOTS[spot] == null ? SPOTS.center : SPOTS[spot]; return x < 0 ? blockShape(id).node : x; };
// One blow. The beater, a mass on a Hertz spring, arrives at v and meets the tongue at one point; the tongue's partials and the beater are stepped together
// through the contact (Runge-Kutta, far above the audio rate), then every partial rings freely. The sound is the tongue's surface as a grid of small
// sources set in a wall, each heard later the further it is from the ear.
function blockRender(id, f1, hard, x, sr, opt) {
  opt = opt || {};
  const C = BARS[id], S = blockShape(id), n = BLOCK_MODES, B = blockOf(C, S, f1), m = C.beater, v0 = opt.v || MALLET.v0;
  const K = Math.exp(Math.log(C.kSoft) + clamp(hard, 0, 1) * (Math.log(C.kHard) - Math.log(C.kSoft)));
  const w = new Float64Array(n), al = new Float64Array(n), ph = new Float64Array(n), D = new Float64Array(n), r0 = Math.hypot(AIR.along, AIR.up);
  for (let i = 0; i < n; i++) {
    w[i] = 2 * Math.PI * f1 * Math.sqrt(S.lam[i] / S.lam[0]); al[i] = w[i] / (2 * C.Q); ph[i] = blockAt(id, i, x, C.at);
    if (w[i] / (2 * Math.PI) >= 0.45 * sr) continue;
    const k = w[i] / AIR.c, g = S.grid[i];
    let re = 0, im = 0;
    for (let b = 0; b < BLOCK_GY; b++) for (let a = 0; a < BLOCK_GX; a++) {
      const dx = ((a + 0.5) / BLOCK_GX - 0.5) * B.L - AIR.along, dy = ((b + 0.5) / BLOCK_GY - 0.5) * B.b, r = Math.sqrt(dx * dx + dy * dy + AIR.up * AIR.up), v = g[b * BLOCK_GX + a];
      re += (v * Math.cos(k * r)) / r; im -= (v * Math.sin(k * r)) / r;
    }
    // as for a bar: its phase at the ear is rounded to with or against the partial's own motion, so that flipping a shape's sign changes nothing
    D[i] = ((re * Math.cos(k * r0) - im * Math.sin(k * r0) < 0 ? -1 : 1) * Math.hypot(re, im)) / (BLOCK_GX * BLOCK_GY);
  }
  // state: each partial's place and speed, then the beater's
  const N = 2 * n + 2, y = new Float64Array(N); y[2 * n + 1] = v0;
  const force = (s) => { let d = s[2 * n]; for (let i = 0; i < n; i++) d -= ph[i] * s[i]; return d > 0 ? K * Math.pow(d, 1.5) : 0; };
  const rhs = (s, o) => {
    const F = force(s);
    for (let i = 0; i < n; i++) { o[i] = s[n + i]; o[n + i] = (ph[i] * F) / B.M - 2 * al[i] * s[n + i] - w[i] * w[i] * s[i]; }
    o[2 * n] = s[2 * n + 1]; o[2 * n + 1] = -F / m;
    return F;
  };
  const acc = (s, F) => { let a = 0; for (let i = 0; i < n; i++) a += D[i] * ((ph[i] * F) / B.M - 2 * al[i] * s[n + i] - w[i] * w[i] * s[i]); return a; };
  const os = Math.ceil(4e6 / sr), dt = 1 / (sr * os), nc = Math.round(0.004 * sr), Tc = nc / sr;   // long enough for the softest beater to leave the largest block
  const ring = Math.min(BAR_MAXLEN, Math.log(2000) / al[0]), ntot = opt.len || Math.ceil((ring + Tc) * sr), out = new Float64Array(ntot);
  const k1 = new Float64Array(N), k2 = new Float64Array(N), k3 = new Float64Array(N), k4 = new Float64Array(N), tmp = new Float64Array(N);
  let contact = 0;
  for (let j = 0; j < nc && j < ntot; j++) {
    out[j] = acc(y, force(y));
    for (let q = 0; q < os; q++) {
      if (rhs(y, k1) > 0) contact += dt;
      for (let i = 0; i < N; i++) tmp[i] = y[i] + 0.5 * dt * k1[i]; rhs(tmp, k2);
      for (let i = 0; i < N; i++) tmp[i] = y[i] + 0.5 * dt * k2[i]; rhs(tmp, k3);
      for (let i = 0; i < N; i++) tmp[i] = y[i] + dt * k3[i]; rhs(tmp, k4);
      for (let i = 0; i < N; i++) y[i] += (dt / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]);
    }
  }
  for (let i = 0; i < n; i++) {
    if (!D[i]) continue;
    const a = al[i], wd = Math.sqrt(w[i] * w[i] - a * a), a0 = -2 * a * y[n + i] - w[i] * w[i] * y[i], j0 = -2 * a * a0 - w[i] * w[i] * y[n + i], sv = (j0 + a * a0) / wd;
    for (let j = nc; j < ntot; j++) { const tt = (j - nc) / sr; out[j] += D[i] * Math.exp(-a * tt) * (a0 * Math.cos(wd * tt) + sv * Math.sin(wd * tt)); }
  }
  // level: like the claves, a block's hit is all peak, so the plain blow is set to peak at 0.4
  let peak = 0;
  for (let j = 0; j < ntot; j++) { const v = Math.abs(out[j]); if (v > peak) peak = v; }
  return { out, tubeOut: null, gain: 0.4 / peak, peak, as: al[0], L: B.L, b: B.b, h: B.h, M: B.M, w, al, D, ph, contact, still: force(y), vOut: y[2 * n + 1] };
}

/* the tape library: every strike that has been asked for, at the level it will be played */
const barTape = new Map();
function barNote(id, midi, ti, spot, sr, hand, lean) {
  hand = hand | 0;
  const stem = id + '|' + midi + '|' + ti + '|' + spot + '|' + sr + '|', key = stem + hand;
  let rec = barTape.get(key);
  if (rec && (rec.data || lean)) { barTape.delete(key); barTape.set(key, rec); return rec; }
  const f1 = 440 * Math.pow(2, (midi - 69) / 12);
  const tine = isTine(id);
  const pair = barKind(id) === 'pair', block = barKind(id) === 'block';
  let x = tine || pair ? BARS[id].at : block ? blockSpot(id, spot) : spotOf(id, spot, f1), v = tine ? 1 : MALLET.v0, gain = 0;
  if (hand && tine) {
    // a varied pluck: a little deeper or shallower, a little further from the tip
    const base = barTape.get(stem + 0) || barNote(id, midi, ti, spot, sr, 0), h = HAND[hand];
    x = Math.min(1, Math.max(0.7, x + (0.3 * h[1]) / base.L)); v *= h[0]; gain = base.gain;
  } else if (hand) {
    // a varied stroke is set at the level of the plain one, so a harder stroke is louder as well as brighter
    const base = barTape.get(stem + 0) || barNote(id, midi, ti, spot, sr, 0), h = HAND[hand];
    x = Math.min(0.98, Math.max(0.02, x + h[1] / base.L)); v *= h[0]; gain = base.gain;
  }
  const split = !!BARS[id].disc, r = (tine ? tineRender : pair ? claveRender : block ? blockRender : barRender)(id, f1, ti / TONE_MAX, x, sr, { v, split }), n = r.out.length, data = new Float32Array(n), tube = split ? new Float32Array(n) : null;
  if (!hand) gain = r.gain;
  const fade = Math.min(n, Math.round(0.005 * sr));
  for (let k = 0; k < n; k++) { const e = gain * (k >= n - fade ? 0.5 * (1 - Math.cos((Math.PI * (n - k)) / fade)) : 1); data[k] = r.out[k] * e; if (tube) tube[k] = r.tubeOut[k] * e; }
  rec = { data, tube, as: r.as, dur: n / sr, key, gain, L: r.L, x, v };
  barTape.delete(key); barTape.set(key, rec);
  if (barTape.size > BAR_KEEP) barTape.delete(barTape.keys().next().value);
  return rec;
}
// which of the strokes a channel plays next: a fixed shuffle of the channel and the count, never the same stroke twice running
function handOf(ch, count, last) {
  let z = (Math.imul(ch + 1, 0x9e3779b1) ^ Math.imul(count + 1, 0x85ebca6b)) >>> 0;
  z = Math.imul(z ^ (z >>> 15), 0x2c1b3c6d); z = (z ^ (z >>> 12)) >>> 0;
  let h = z % HAND.length;
  if (h === last) h = (h + 1 + ((z >>> 8) % (HAND.length - 1))) % HAND.length;
  return h;
}
// how fast the tube under the bar that plays this note answers, per second: the motor's discs cannot move its sound faster than this
const tubeRates = {};
function barTubeRate(id, midi) {
  const key = id + '|' + midi;
  if (tubeRates[key] == null) {
    const C = BARS[id], f1 = 440 * Math.pow(2, (midi - 69) / 12), S = barShape(id, f1), L = Math.pow((S.lam[0] * C.E * C.h * C.h) / (12 * C.rho), 0.25) / Math.sqrt(2 * Math.PI * f1);
    const T = barTube(C, S, f1, 1 / Math.sqrt(C.rho * C.b * C.h * L), C.radK ? C.gamma1 / 2 : C.gammaB / 2 + (C.eta * 4 * Math.PI * Math.PI * f1 * f1) / 2);
    tubeRates[key] = T.af - T.as;
  }
  return tubeRates[key];
}
const hasMotor = (o) => !!(o && BARS[o.inst] && BARS[o.inst].disc && o.motor > 0);
const isBar = (o) => !!(o && o.inst && BARS[o.inst]);
// solving a bar's shape takes a few tens of milliseconds, so it is done when a patch first asks for the instrument, not on the first note
function warmBars(P) { for (const o of P.voices.concat([P.result])) if (isBar(o)) { if (!barKind(o.inst)) barShape(o.inst); else if (barKind(o.inst) === 'block') blockShape(o.inst); } }


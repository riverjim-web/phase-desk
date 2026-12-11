/* ───────── interface ───────── */

const $ = (id) => document.getElementById(id);
const patch = clone(PRESETS.classic);
let ctx = null, eng = null, timer = 0, running = false, started = false;
let sel = '0', selStep = -1, pred = null, predAt = 0;
const hist = { 0: [], 1: [], 2: [], 3: [], r: [] };
const syncs = [];
const KEYS = ['0', '1', '2', '3', 'r', 'm'];
const LABEL = { 0: 'one', 1: 'two', 2: 'three', 3: 'four', r: 'result', m: 'out' };
const ARIA = { 0: 'voice 1', 1: 'voice 2', 2: 'voice 3', 3: 'voice 4', r: 'resulting pattern', m: 'output' };
const COLOR = { 0: 'var(--v1)', 1: 'var(--v2)', 2: 'var(--v3)', 3: 'var(--v4)', r: 'var(--paper)', m: 'var(--red)' };
const NOTE = ['C', 'C♯', 'D', 'E♭', 'E', 'F', 'F♯', 'G', 'A♭', 'A', 'B♭', 'B'];
const midiName = (m) => NOTE[((m % 12) + 12) % 12] + (Math.floor(m / 12) - 1);
const objOf = (k) => (k === 'r' ? patch.result : k === 'm' ? patch.master : patch.voices[+k]);
const pathOf = (k, p) => (k === 'r' ? 'result.' + p : k === 'm' ? 'master.' + p : 'voices.' + k + '.' + p);
const fmt = (s) => { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); };
const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

function setParam(path, val) { if (eng) eng.set(path, val); else mutate(patch, path, val); predAt = 0; loopText(); }

/* the tick marks around every knob, as one mask so they take the color of the panel lettering */
(() => {
  let d = '';
  for (let i = 0; i <= 10; i++) {
    const a = ((-135 + 27 * i - 90) * Math.PI) / 180, r0 = i % 5 === 0 ? 26.5 : 28.5, r1 = 31.5;
    d += `M${(32 + r0 * Math.cos(a)).toFixed(1)} ${(32 + r0 * Math.sin(a)).toFixed(1)}L${(32 + r1 * Math.cos(a)).toFixed(1)} ${(32 + r1 * Math.sin(a)).toFixed(1)}`;
  }
  const url = 'url("data:image/svg+xml,' + encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><path d='${d}' stroke='black' stroke-width='1.7' fill='none'/></svg>`) + '")';
  const st = document.createElement('style');
  st.textContent = `.knob .ticks{-webkit-mask:${url} center/contain no-repeat;mask:${url} center/contain no-repeat}`;
  document.head.appendChild(st);
})();

/* faders and knobs: drag is relative to where the finger lands, double-tap resets, arrow keys step */
function bindFader(el, o) {
  const knob = el.classList.contains('knob');
  el.setAttribute('role', 'slider'); el.tabIndex = 0;
  el.innerHTML = knob ? '<div class="ticks"></div><div class="dial"></div>' : '<div class="slot"></div><div class="cap"></div>';
  let drag = null, lastTap = 0;
  function sync() {
    const v = o.get();
    if (v == null) return;
    const p = clamp(o.toPos(v), 0, 1), txt = o.text(v);
    el.style.setProperty('--p', p.toFixed(4));
    el.setAttribute('aria-valuemin', '0'); el.setAttribute('aria-valuemax', '100');
    el.setAttribute('aria-valuenow', String(Math.round(p * 100))); el.setAttribute('aria-valuetext', txt);
    if (o.out) o.out.textContent = txt;
  }
  function put(p) { o.set(o.fromPos(clamp(p, 0, 1))); sync(); if (o.after) o.after(); }
  el.addEventListener('pointerdown', (e) => {
    if (e.button) return;
    drag = { x: e.clientX, y: e.clientY, p: clamp(o.toPos(o.get()), 0, 1), moved: false, id: e.pointerId };
    try { el.setPointerCapture(e.pointerId); } catch (err) { /* capture is a nicety */ }
  });
  el.addEventListener('pointermove', (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = drag.y - e.clientY, d = knob && Math.abs(dx) > Math.abs(dy) ? dx : dy;
    if (!drag.moved) { if (Math.abs(d) < 4) return; drag.moved = true; }
    put(drag.p + d / (knob ? 150 : Math.max(40, el.getBoundingClientRect().height - 24)));
  });
  const end = (e) => {
    if (!drag) return;
    if (!drag.moved && e.type === 'pointerup') {
      const n = performance.now();
      if (n - lastTap < 340) { o.set(o.def()); sync(); if (o.after) o.after(); lastTap = 0; } else lastTap = n;
    }
    drag = null;
  };
  el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
  el.addEventListener('keydown', (e) => {
    const p = clamp(o.toPos(o.get()), 0, 1), s = o.kstep || 0.02;
    let q = null;
    if (e.key === 'ArrowUp' || e.key === 'ArrowRight') q = p + s;
    else if (e.key === 'ArrowDown' || e.key === 'ArrowLeft') q = p - s;
    else if (e.key === 'PageUp') q = p + 0.1; else if (e.key === 'PageDown') q = p - 0.1;
    else if (e.key === 'Home') q = 0; else if (e.key === 'End') q = 1;
    if (q !== null) { e.preventDefault(); put(q); }
  });
  syncs.push(sync);
  return sync;
}

const lin = (a, b, step) => ({ toPos: (v) => (v - a) / (b - a), fromPos: (p) => { const v = a + p * (b - a); return step ? Math.round(v / step) * step : v; } });
const log = (a, b, digits) => ({ toPos: (v) => Math.log(v / a) / Math.log(b / a), fromPos: (p) => +(a * Math.pow(b / a, p)).toFixed(digits) });
const LEVEL = {
  toPos: (db) => (db <= -59.5 ? 0 : Math.pow((db + 60) / 66, 1 / 0.6)),
  fromPos: (p) => (p <= 0.004 ? -60 : Math.round((-60 + 66 * Math.pow(p, 0.6)) * 10) / 10),
  text: (db) => (db <= -59.5 ? '−∞' : (db > 0.04 ? '+' : db < -0.04 ? '−' : '') + Math.abs(db).toFixed(1)),
};
const DRIFT = {
  toPos: (v) => (v ? 0.08 + 0.92 * (Math.log(v / 60) / Math.log(4 / 60)) : 0),
  fromPos: (p) => (p < 0.04 ? 0 : Math.round(60 * Math.pow(4 / 60, clamp((p - 0.08) / 0.92, 0, 1)))),
  text: (v) => (v ? '+1 / ' + v + ' s' : 'steady'),
};
const SPEED = {
  toPos: (s) => (s + 12) / 19,
  fromPos: (p) => { const s = Math.round((-12 + 19 * p) * 10) / 10; return Math.abs(s) < 0.25 ? 0 : s; },
  text: (s) => (s === 0 ? '0 st' : (s > 0 ? '+' : '−') + Math.abs(s).toFixed(1) + ' st'),
};

/* meter bridge: one needle per channel. A VU needle moves with voltage, so its angle is linear in amplitude. */
function vuSVG() {
  const ang = (vu) => -45 + (90 * Math.pow(10, vu / 20)) / 1.4125;
  const pt = (deg, r) => { const t = ((deg - 90) * Math.PI) / 180; return (30 + r * Math.cos(t)).toFixed(2) + ' ' + (47 + r * Math.sin(t)).toFixed(2); };
  let ticks = '';
  for (const v of [-20, -10, -7, -5, -3, -2, -1, 0, 1, 2, 3]) {
    ticks += `<path d="M${pt(ang(v), 34)}L${pt(ang(v), v === -20 || v === -10 || v === -5 || v === 0 || v === 3 ? 39 : 37)}" stroke="${v > 0 ? '#c2261c' : '#2a2622'}" stroke-width=".7"/>`;
  }
  return `<svg viewBox="0 0 60 36"><path d="M${pt(ang(-20), 34)}A34 34 0 0 1 ${pt(ang(0), 34)}" fill="none" stroke="#2a2622" stroke-width=".8"/>`
    + `<path d="M${pt(ang(0), 33.2)}A33.2 33.2 0 0 1 ${pt(ang(3), 33.2)}" fill="none" stroke="#c2261c" stroke-width="2.4"/>${ticks}`
    + `<text x="30" y="32" text-anchor="middle" font-size="5.2" font-family="Courier New, monospace" font-weight="700" fill="#2a2622">VU</text>`
    + `<path class="needle" d="M30 47L30 10" stroke="#1b1816" stroke-width="1.1" transform="rotate(-45 30 47)"/></svg>`;
}
$('bridge').innerHTML = KEYS.map((k) => `<div class="vu" id="vu-${k}">${vuSVG()}</div>`).join('');
const needles = {}, vu = {}, vuAng = {};
for (const k of KEYS) needles[k] = $('vu-' + k).querySelector('.needle');

/* channel strips */
$('strips').innerHTML = KEYS.map((k) => `
  <div class="strip" id="strip-${k}" style="--c:${COLOR[k]}">
    <button type="button" class="name" id="name-${k}" aria-pressed="false" aria-label="Show ${ARIA[k]} controls"><i></i>${LABEL[k]}</button>
    <div class="apart" id="apart-${k}">&nbsp;</div>
    <div class="fader v" id="lvl-${k}" aria-label="${ARIA[k]} level"></div>
    <output class="db" id="db-${k}" for="lvl-${k}"></output>
    ${k === 'm' ? '<div class="gr" id="gr">&nbsp;</div>'
      : `<button type="button" class="lampkey" id="mute-${k}" aria-pressed="false" aria-label="Mute ${ARIA[k]}">Mute</button>
    <button type="button" class="lampkey solo" id="solo-${k}" aria-pressed="false" aria-label="Solo ${ARIA[k]}">Solo</button>`}
    ${k === '1' || k === '2' || k === '3' ? `<button type="button" class="add" id="add-${k}" aria-label="Add ${ARIA[k]}"><b>+</b>add</button>` : ''}
  </div>`).join('');

for (const k of KEYS) {
  bindFader($('lvl-' + k), { get: () => objOf(k).level, set: (v) => setParam(pathOf(k, 'level'), v), toPos: LEVEL.toPos, fromPos: LEVEL.fromPos, text: LEVEL.text, def: () => 0, out: $('db-' + k), kstep: 0.02 });
  $('name-' + k).addEventListener('click', () => { sel = k; refreshStrips(); showDrawer(); });
  if (k !== 'm') for (const p of ['mute', 'solo']) $(p + '-' + k).addEventListener('click', () => { setParam(pathOf(k, p), !objOf(k)[p]); refreshStrips(); });
  if ($('add-' + k)) $('add-' + k).addEventListener('click', () => { setParam(pathOf(k, 'on'), true); hist[k].length = 0; sel = k; refreshStrips(); showDrawer(); });
}

function refreshStrips() {
  for (const k of KEYS) {
    const o = objOf(k), el = $('strip-' + k), off = k !== 'r' && k !== 'm' && !o.on;
    el.classList.toggle('sel', sel === k);
    el.classList.toggle('off', off);
    $('vu-' + k).classList.toggle('off', off);
    $('name-' + k).setAttribute('aria-pressed', String(sel === k));
    if (k !== 'm') { $('mute-' + k).setAttribute('aria-pressed', String(!!o.mute)); $('solo-' + k).setAttribute('aria-pressed', String(!!o.solo)); }
  }
  const dots = $('vd').children;
  for (let i = 0; i < 4; i++) dots[i].classList.toggle('on', patch.voices[i].on);
}

/* channel module: the selected strip's knobs */
const dparam = (p, extra) => Object.assign({ get: () => objOf(sel)[p], set: (v) => setParam(pathOf(sel, p), v) }, extra);
bindFader($('drift'), dparam('drift', { toPos: DRIFT.toPos, fromPos: DRIFT.fromPos, text: DRIFT.text, def: () => (sel === '0' ? 0 : 20), out: $('driftOut'), kstep: 0.03 }));
// on a mallet voice the Tone knob picks the mallets, soft yarn to hard, and Decay is a damper
const MALLET_DEF = 5 / TONE_MAX;   // where the recorded concert mallets sit
const toneText = (v) => { const t = Math.round(v * TONE_MAX); if (barKind(objOf(sel).inst) === 'pair' || barKind(objOf(sel).inst) === 'block') return (t < 5 ? 'soft ' : t < 11 ? 'firm ' : 'hard ') + t; if (isTine(objOf(sel).inst)) return (t < 6 ? 'pad ' : t < 11 ? 'tip ' : 'nail ') + t; if (isBar(objOf(sel))) return (t < 3 ? 'soft ' : t < 8 ? 'medium ' : 'hard ') + t; return t ? String(t) : 'pure'; };
bindFader($('tone'), dparam('tone', Object.assign(lin(0, 1, 1 / TONE_MAX), { text: toneText, def: () => (barKind(objOf(sel).inst) === 'block' ? 10 / TONE_MAX : isBar(objOf(sel)) ? MALLET_DEF : 0), out: $('toneOut'), kstep: 1 / TONE_MAX })));
bindFader($('decay'), dparam('decay', Object.assign(log(0.08, 3, 2), { text: (v) => v.toFixed(2) + ' s', def: () => 0.85, out: $('decayOut'), kstep: 0.03 })));
bindFader($('motor'), dparam('motor', Object.assign(lin(0, 13.5, 0.1), { text: (v) => (v < 0.05 ? 'off' : v.toFixed(1) + ' a second'), def: () => 0, out: $('motorOut'), kstep: 0.02 })));
bindFader($('pan'), dparam('pan', Object.assign(lin(-1, 1, 0.05), { text: (v) => { const n = Math.round(Math.abs(v) * 100); return n < 3 ? 'center' : (v < 0 ? 'L ' : 'R ') + n; }, def: () => 0, out: $('panOut'), kstep: 0.025 })));
bindFader($('send'), dparam('send', Object.assign(lin(0, 1, 0.01), { text: (v) => String(Math.round(v * 100)), def: () => 0, out: $('sendOut'), kstep: 0.05 })));
bindFader($('loopSend'), dparam('loop', Object.assign(lin(0, 1, 0.01), { get: () => objOf(sel).loop || 0, text: (v) => String(Math.round(v * 100)), def: () => 0, out: $('loopSendOut'), kstep: 0.05 })));
bindFader($('size'), { get: () => patch.master.roomSize, set: (v) => setParam('master.roomSize', v), ...log(0.6, 5, 1), text: (v) => v.toFixed(1) + ' s', def: () => 2.4, out: $('sizeOut'), kstep: 0.04 });
bindFader($('damp'), { get: () => patch.master.roomDamp, set: (v) => setParam('master.roomDamp', v), ...lin(0, 1, 0.05), text: (v) => Math.round(v * 100) + '%', def: () => 0.5, out: $('dampOut'), kstep: 0.05 });
bindFader($('tempo'), { get: () => patch.tempo, set: (v) => setParam('tempo', v), ...lin(80, 208, 1), text: (v) => '♩ = ' + v, def: () => 160, out: $('tempoOut'), kstep: 1 / 128 });
bindFader($('speed'), { get: () => patch.varispeed || 0, set: (v) => setParam('varispeed', v), toPos: SPEED.toPos, fromPos: SPEED.fromPos, text: SPEED.text, def: () => 0, out: $('speedOut'), kstep: 0.5 / 19 });
bindFader($('breathe'), { get: () => patch.breathe || 0, set: (v) => setParam('breathe', v), ...lin(0, BREATH_MAX, 0.01), text: (v) => (v < 0.005 ? 'off' : '−' + Math.round(v * 100) + '%'), def: () => 0, out: $('breatheOut'), kstep: 0.04 });

for (const el of document.querySelectorAll('input[name=strike]')) el.addEventListener('change', () => setParam(pathOf(sel, 'strike'), el.value));
for (const el of document.querySelectorAll('input[name=spot]')) el.addEventListener('change', () => setParam(pathOf(sel, 'spot'), el.value));
for (const el of document.querySelectorAll('input[name=strokes]')) el.addEventListener('change', () => setParam(pathOf(sel, 'strokes'), el.value));
// the knob means something else on each sound, so each keeps its own setting while the other plays
const toneKept = {};
for (const el of document.querySelectorAll('input[name=inst]')) el.addEventListener('change', () => {
  const o = objOf(sel), was = o.inst || 'tone';
  if (was === el.value) return;
  toneKept[sel + was] = o.tone;
  setParam(pathOf(sel, 'inst'), el.value);
  warmBars(patch);
  setParam(pathOf(sel, 'tone'), toneKept[sel + el.value] != null ? toneKept[sel + el.value] : el.value === 'tone' ? 0 : MALLET_DEF);
  showDrawer();
});
for (const el of document.querySelectorAll('input[name=pick]')) el.addEventListener('change', () => setParam('result.pick', el.value));
const octStep = (d) => { const v = clamp(objOf(sel).oct + d, -2, 2); setParam(pathOf(sel, 'oct'), v); $('octOut').textContent = (v > 0 ? '+' : '') + v; };
$('octDown').addEventListener('click', () => octStep(-1));
$('octUp').addEventListener('click', () => octStep(1));
$('remove').addEventListener('click', () => {
  if (sel === '0' || sel === 'r' || sel === 'm') return;
  setParam(pathOf(sel, 'on'), false); setParam(pathOf(sel, 'solo'), false); setParam(pathOf(sel, 'mute'), false);
  sel = '0'; refreshStrips(); showDrawer();
});

function showDrawer() {
  const kind = sel === 'm' ? 'm' : sel === 'r' ? 'r' : 'v', o = objOf(sel);
  for (const row of $('drawer').querySelectorAll('[data-for]')) row.hidden = !row.dataset.for.includes(kind);
  $('drawer').style.setProperty('--c', COLOR[sel]);
  $('dname').textContent = sel === 'm' ? 'Output' : sel === 'r' ? 'Resulting pattern' : 'Voice ' + (+sel + 1);
  $('remove').hidden = !(kind === 'v' && sel !== '0');
  if (kind !== 'm') {
    const bar = isBar(o), s = $('strike-' + o.strike), sp = $('spot-' + (o.spot || 'off')), ins = $('inst-' + (o.inst || 'tone'));
    for (const row of $('drawer').querySelectorAll('[data-inst]')) row.hidden = row.hidden || (row.dataset.inst === 'vibraphone' ? o.inst !== 'vibraphone' : row.dataset.inst === 'struck' ? !bar || (!!barKind(o.inst) && barKind(o.inst) !== 'block') : (row.dataset.inst === 'bar') !== bar);
    $('lg-tone').textContent = barKind(o.inst) === 'block' ? 'Beater' : barKind(o.inst) === 'pair' ? 'Stick' : isTine(o.inst) ? 'Thumb' : bar ? 'Mallet' : 'Tone';
    if (s) s.checked = true;
    if (sp) sp.checked = true;
    $('strokes-' + (o.strokes === 'same' ? 'same' : 'varied')).checked = true;
    if (ins) ins.checked = true;
    $('octOut').textContent = (o.oct > 0 ? '+' : '') + o.oct;
  }
  if (kind === 'r') $('pick-' + o.pick).checked = true;
  for (const s of syncs) s();
}

/* the loop */
$('key').innerHTML = NOTE.map((n, pc) => `<option value="${57 + ((pc + 3) % 12)}">${n}</option>`).join('');
$('scale').innerHTML = Object.keys(SCALES).map((k) => `<option value="${k}">${SCALES[k].name}</option>`).join('');
$('key').addEventListener('change', (e) => { setParam('root', +e.target.value); stepLabel(); });
$('scale').addEventListener('change', (e) => { setParam('scale', e.target.value); stepLabel(); });

function stepLabel() {
  const has = selStep >= 0 && selStep < patch.pattern.length, d = has ? patch.pattern[selStep] : null;
  $('stepOut').textContent = has ? 'Step ' + (selStep + 1) + ' · ' + (d == null ? 'rest' : midiName(degToMidi(patch, d))) : 'Tap a mark on the tape';
  $('stepDown').disabled = !has || d == null; $('stepUp').disabled = !has || d === MAX_DEG;
  $('stepRest').disabled = !has; $('stepRest').setAttribute('aria-pressed', String(has && d == null));
  $('lenOut').textContent = patch.pattern.length;
  $('lenDown').disabled = patch.pattern.length <= LEN_MIN; $('lenUp').disabled = patch.pattern.length >= LEN_MAX;
}
function preview(d) { if (d != null && eng && running) eng.audition(degToMidi(patch, d)); }
function setStep(k, d) { if (patch.pattern[k] === d) return; setParam('step.' + k, d); stepLabel(); preview(d); }
function selectStep(k) { selStep = k; stepLabel(); }
const moveSel = (d) => { const N = patch.pattern.length; selectStep(((selStep < 0 ? (d > 0 ? -1 : 0) : selStep) + d + N) % N); };
$('stepPrev').addEventListener('click', () => moveSel(-1));
$('stepNext').addEventListener('click', () => moveSel(1));
$('stepDown').addEventListener('click', () => { const d = patch.pattern[selStep]; if (d != null) setStep(selStep, d > 0 ? d - 1 : null); });
$('stepUp').addEventListener('click', () => { const d = patch.pattern[selStep]; setStep(selStep, d == null ? 0 : Math.min(MAX_DEG, d + 1)); });
$('stepRest').addEventListener('click', () => { if (selStep >= 0) setStep(selStep, patch.pattern[selStep] == null ? 0 : null); });
const lenStep = (d) => { setParam('length', patch.pattern.length + d); if (selStep >= patch.pattern.length) selStep = patch.pattern.length - 1; stepLabel(); };
$('lenDown').addEventListener('click', () => lenStep(-1));
$('lenUp').addEventListener('click', () => lenStep(1));

/* the long loop: two more decks */
const loopOf = () => patch.loop || LOOP_DEF;
bindFader($('loopLen'), { get: () => loopOf().len, set: (v) => setParam('loop.len', v), ...lin(1, 32, 0.5), text: (v) => v + (v === 1 ? ' note' : ' notes'), def: () => 8, out: $('loopLenOut'), kstep: 1 / 62 });
bindFader($('loopBack'), { get: () => loopOf().back, set: (v) => setParam('loop.back', v), ...lin(0, 1, 0.01), text: (v) => Math.round(v * 100) + '%', def: () => 0.5, out: $('loopBackOut'), kstep: 0.02 });
bindFader($('loopLevel'), { get: () => loopOf().level, set: (v) => setParam('loop.level', v), ...lin(-24, 6, 0.5), text: (v) => (v > 0 ? '+' : '') + v.toFixed(1) + ' dB', def: () => 0, out: $('loopLevelOut'), kstep: 1 / 60 });
function loopText() {
  const L = loopOf(), sec = clamp(L.len * noteLen(patch), LOOP_MIN, LOOP_MAX), cm = sec * (TAPE.speeds[L.speed] || TAPE.speeds[7.5]) * 100;
  const sending = patch.voices.some((v) => v.on && (v.loop || 0) > 0.001) || (patch.result.loop || 0) > 0.001;
  $('loopOn').setAttribute('aria-pressed', String(!!L.on)); $('loopHold').setAttribute('aria-pressed', String(!!L.hold)); $('loopHiss').setAttribute('aria-pressed', String(!!L.hiss));
  $('loopTape').textContent = sec.toFixed(2) + ' s · ' + (cm >= 100 ? (cm / 100).toFixed(2) + ' m' : Math.round(cm) + ' cm') + ' of tape';
  $('loopOut').textContent = !L.on ? 'Off. A second machine: what the channels send is recorded on one deck and played back by the other a loop\u2019s length later, and some of it goes round again.'
    : (L.hold ? 'Holding: nothing new is recorded, and what is on the tape goes round, wearing as it goes.' : sending ? 'Recording what the channels send, and playing it back ' + sec.toFixed(2) + ' s later.' : 'On, but no channel is sending to it. Open a channel and turn up Loop.');
  const sp = document.getElementById('loopSpeed-' + String(L.speed).replace('.', '')); if (sp) sp.checked = true;
}
$('loopOn').addEventListener('click', () => setParam('loop.on', !loopOf().on));
$('loopHold').addEventListener('click', () => setParam('loop.hold', !loopOf().hold));
$('loopHiss').addEventListener('click', () => setParam('loop.hiss', !loopOf().hiss));
$('loopWipe').addEventListener('click', () => { if (eng) eng.loopWipe(ctx.currentTime); });
for (const el of document.querySelectorAll('input[name=loopSpeed]')) el.addEventListener('change', () => setParam('loop.speed', +el.value));

/* presets and transport */
function tapeLamp() {
  $('tape').setAttribute('aria-pressed', String(!!patch.tape));
  $('tapeHint').textContent = patch.tape ? 'drift bends pitch' : 'drift leaves pitch alone';
}
$('tape').addEventListener('click', () => { setParam('tape', !patch.tape); tapeLamp(); });
function syncAll() {
  $('key').value = String(patch.root); $('scale').value = patch.scale;
  $('mode-' + patch.mode).checked = true;
  tapeLamp(); refreshStrips(); showDrawer(); stepLabel(); loopText();
  warmBars(patch);
}
for (const el of document.querySelectorAll('input[name=preset]')) el.addEventListener('change', () => {
  assign(patch, PRESETS[el.value]);
  for (const k in hist) hist[k].length = 0;
  for (const k in toneKept) delete toneKept[k];
  if (eng) eng.reload(ctx.currentTime);
  sel = '0'; selStep = -1; predAt = 0; syncAll();
});
for (const el of document.querySelectorAll('input[name=mode]')) el.addEventListener('change', () => setParam('mode', el.value));

const tick = () => eng.schedule(ctx.currentTime);
function playState(on, label) { running = on; if (!on) clearInterval(timer); $('playText').textContent = label; $('play').setAttribute('aria-pressed', String(on)); }
async function toggle() {
  try {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      ctx = new AC();
      try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) { /* optional: lets iOS play with the ringer switch off */ }
      eng = createEngine(ctx, ctx.destination, {
        patch, meters: true, look: () => (document.hidden ? 1.6 : 0.15),
        onNote: (n) => { const h = hist[n.v]; h.push(n); const cut = ctx.currentTime - 1.5; while (h.length > 3 && h[1].t < cut) h.shift(); },
      });
      ctx.addEventListener('statechange', () => { if (running && ctx.state !== 'running') playState(false, 'Resume'); });
    }
    if (!started) { await ctx.resume(); eng.start(ctx.currentTime); started = true; }
    if (running) { playState(false, 'Resume'); await ctx.suspend(); }
    else { await ctx.resume(); playState(true, 'Pause'); tick(); timer = setInterval(tick, 25); }
  } catch (e) {
    $('small').textContent = 'audio blocked';
  }
}
$('play').addEventListener('click', toggle);
$('reset').addEventListener('click', () => { if (eng && started) { for (const k in hist) hist[k].length = 0; eng.realign(ctx.currentTime, false); predAt = 0; } });

/* the reel */
const canvas = $('ring'), g = canvas.getContext('2d');
function size() {
  const dpr = window.devicePixelRatio || 1, w = canvas.clientWidth;
  canvas.width = Math.round(w * dpr); canvas.height = Math.round(w * dpr);
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
}
new ResizeObserver(size).observe(canvas); size();

function geom() {
  const w = canvas.clientWidth, Rr = w / 2;
  return { w, c: Rr, R: Rr, rLo: Rr * 0.67, rHi: Rr * 0.94, rRest: Rr * 0.622, tr: [0.56, 0.495, 0.43, 0.365].map((f) => f * Rr), nr: Math.max(4, Rr * 0.025) };
}
const stepAngle = (k, N) => -Math.PI / 2 + (2 * Math.PI * k) / N;
function nodeXY(k, G) {
  const N = patch.pattern.length, a = stepAngle(k, N), d = patch.pattern[k];
  const r = d == null ? G.rRest : G.rLo + ((G.rHi - G.rLo) * d) / MAX_DEG;
  return [G.c + r * Math.cos(a), G.c + r * Math.sin(a)];
}
function hitNode(x, y) {
  const b = canvas.getBoundingClientRect(), G = geom(), px = x - b.left, py = y - b.top;
  let best = -1, bd = 26 * 26;
  for (let k = 0; k < patch.pattern.length; k++) { const [nx, ny] = nodeXY(k, G), d = (nx - px) * (nx - px) + (ny - py) * (ny - py); if (d < bd) { bd = d; best = k; } }
  return best;
}
const radiusOf = (x, y) => { const b = canvas.getBoundingClientRect(), G = geom(); return Math.hypot(x - b.left - G.c, y - b.top - G.c); };

let down = null;
canvas.addEventListener('touchstart', (e) => {
  const t = e.touches[0];
  if (e.touches.length === 1 && selStep >= 0 && hitNode(t.clientX, t.clientY) === selStep) e.preventDefault();
}, { passive: false });
canvas.addEventListener('pointerdown', (e) => {
  if (e.button) return;
  const k = hitNode(e.clientX, e.clientY);
  down = { k, x: e.clientX, y: e.clientY, drag: false, moved: false, id: e.pointerId };
  if (k >= 0 && (e.pointerType === 'mouse' || k === selStep)) {
    if (k !== selStep) selectStep(k);
    down.drag = true; down.r0 = radiusOf(e.clientX, e.clientY); down.d0 = patch.pattern[k] == null ? -1 : patch.pattern[k];
    try { canvas.setPointerCapture(e.pointerId); } catch (err) { /* capture is a nicety */ }
  }
});
canvas.addEventListener('pointermove', (e) => {
  if (!down || e.pointerId !== down.id) return;
  if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > 8) down.moved = true;
  if (!down.drag || !down.moved) return;
  const G = geom(), per = Math.max(9, (G.rHi - G.rLo) / MAX_DEG);
  const d = clamp(Math.round(down.d0 + (radiusOf(e.clientX, e.clientY) - down.r0) / per), -1, MAX_DEG);
  setStep(down.k, d < 0 ? null : d);
});
canvas.addEventListener('pointerup', () => {
  if (down && !down.moved && down.k >= 0) { selectStep(down.k); preview(patch.pattern[down.k]); }
  down = null;
});
canvas.addEventListener('pointercancel', () => { down = null; });

function posOf(h, now, fallback) {
  if (!h.length) return 0;
  let j = -1;
  for (let q = h.length - 1; q >= 0; q--) { if (h[q].t <= now) { j = q; break; } }
  if (j < 0) return h[0].idx - (h[0].t - now) / fallback;
  const a = h[j], b = h[j + 1], span = b ? b.t - a.t : fallback;
  return a.idx + Math.min(1, (now - a.t) / span);
}

let colors = null, colorsAt = -1e9, lastTs = 0;
const lastText = {}, mbuf = new Float32Array(512);
function setText(id, t) { if (lastText[id] !== t) { lastText[id] = t; $(id).textContent = t; } }
function rmsOf(an) {
  if (!an) return 0;
  an.getFloatTimeDomainData(mbuf);
  let s = 0;
  for (let i = 0; i < mbuf.length; i++) s += mbuf[i] * mbuf[i];
  return Math.sqrt(s / mbuf.length);
}

function frame(ts) {
  const dt = Math.min(0.1, Math.max(0.001, (ts - lastTs) / 1000)); lastTs = ts;
  if (ts - colorsAt > 500) {
    const cs = getComputedStyle(document.documentElement), c = (n) => cs.getPropertyValue(n).trim();
    colors = { v: [c('--v1'), c('--v2'), c('--v3'), c('--v4')], paper: c('--paper'), oxide: c('--oxide'), plate: c('--plate'), alu: c('--alu') };
    colorsAt = ts;
  }
  const C = colors, G = geom(), N = patch.pattern.length, D = noteLen(patch), X = G.c;
  const audioNow = ctx ? ctx.currentTime : 0, now = ctx ? audioNow - (ctx.outputLatency || 0) : 0;
  const ang = (p) => stepAngle(((p % N) + N) % N, N);
  const disc = (r) => { g.beginPath(); g.arc(X, X, r, 0, 7); g.fill(); };
  const circ = (r) => { g.beginPath(); g.arc(X, X, r, 0, 7); g.stroke(); };
  g.clearRect(0, 0, G.w, G.w);

  const pos = [0, 0, 0, 0];
  if (started) {
    const br = eng.stretch();
    pos[0] = posOf(hist[0], now, eng.R[0].cur * br);
    for (let i = 1; i < 4; i++) pos[i] = patch.voices[i].on && hist[i].length ? posOf(hist[i], now, eng.R[i].cur * br) : pos[0];
  }

  // flange, then the tape wound on it
  g.globalAlpha = 1; g.fillStyle = C.alu; disc(G.R * 0.995);
  g.strokeStyle = 'rgba(0,0,0,0.3)'; g.lineWidth = 1; circ(G.R * 0.995 - 0.5);
  g.fillStyle = C.oxide; disc(G.R * 0.965);
  for (let r = 0.6, q = 0; r < 0.96; r += 0.024, q++) { g.strokeStyle = q % 2 ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.12)'; circ(G.R * r); }

  // selected step: a lighter wedge of tape, and a ladder of the pitches it can take
  if (selStep >= 0 && selStep < N) {
    const a = stepAngle(selStep, N), h = Math.PI / N;
    g.beginPath(); g.arc(X, X, G.R * 0.965, a - h, a + h); g.arc(X, X, G.R * 0.587, a + h, a - h, true); g.closePath();
    g.globalAlpha = 0.16; g.fillStyle = C.paper; g.fill(); g.globalAlpha = 0.7;
    for (let d = 0; d <= MAX_DEG; d++) { const r = G.rLo + ((G.rHi - G.rLo) * d) / MAX_DEG; g.beginPath(); g.arc(X + r * Math.cos(a), X + r * Math.sin(a), 1.3, 0, 7); g.fill(); }
    g.globalAlpha = 1;
  }

  // octave rings: where the key note sits
  const L = SCALES[patch.scale].iv.length;
  g.lineWidth = 1; g.strokeStyle = C.paper; g.globalAlpha = 0.3; g.setLineDash([2, 5]);
  for (let d = 0; d <= MAX_DEG; d += L) circ(G.rLo + ((G.rHi - G.rLo) * d) / MAX_DEG);
  g.setLineDash([]);

  // the melody as a closed line drawn on the tape
  g.beginPath();
  let first = true;
  for (let k = 0; k < N; k++) { if (patch.pattern[k] == null) continue; const [x, y] = nodeXY(k, G); if (first) { g.moveTo(x, y); first = false; } else g.lineTo(x, y); }
  g.closePath();
  g.globalAlpha = 0.5; g.lineWidth = 1.25; g.stroke(); g.globalAlpha = 1;

  // marks, lit by whichever voice just struck them
  const glow = new Array(N).fill(null);
  if (started && !reduce.matches) {
    for (let i = 0; i < 4; i++) for (const e of hist[i]) {
      const age = now - e.t;
      if (e.midi == null || e.k >= N || age < 0 || age >= 0.4) continue;
      const f = 1 - age / 0.4, [x, y] = nodeXY(e.k, G);
      g.globalAlpha = 0.9 * f; g.strokeStyle = C.v[i]; g.lineWidth = 0.5 + 2.5 * f;
      g.beginPath(); g.arc(x, y, G.nr + 3 + (1 - f) * 11, 0, 7); g.stroke();
      if (!glow[e.k] || f > glow[e.k].f) glow[e.k] = { f, c: C.v[i] };
    }
    for (const e of hist.r) {
      const age = now - e.t;
      if (e.k >= N || age < 0 || age >= 0.5) continue;
      const f = 1 - age / 0.5, [x, y] = nodeXY(e.k, G);
      g.globalAlpha = 0.9 * f; g.strokeStyle = C.paper; g.lineWidth = 1.5;
      g.beginPath(); g.arc(x, y, G.nr + 7 + (1 - f) * 16, 0, 7); g.stroke();
    }
    g.globalAlpha = 1;
  }
  for (let k = 0; k < N; k++) {
    const [x, y] = nodeXY(k, G), rest = patch.pattern[k] == null;
    g.beginPath(); g.arc(x, y, rest ? G.nr * 0.8 : G.nr, 0, 7);
    if (rest) { g.strokeStyle = C.paper; g.lineWidth = 1.25; g.globalAlpha = 0.75; g.stroke(); g.globalAlpha = 1; }
    else {
      g.fillStyle = C.paper; g.fill();
      if (glow[k]) { g.globalAlpha = Math.min(1, glow[k].f * 1.4); g.fillStyle = glow[k].c; g.fill(); g.globalAlpha = 1; }
    }
    if (k === selStep) { g.strokeStyle = C.paper; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, G.nr + 4.5, 0, 7); g.stroke(); }
  }

  // the plate inside the tape, where the playback heads ride
  g.fillStyle = C.plate; disc(G.R * 0.585);
  g.strokeStyle = 'rgba(255,255,255,0.14)'; g.lineWidth = 1; circ(G.R * 0.585 - 0.5);

  // voices: a groove each, a head pointing at the step being played, and a band showing how far ahead of voice 1 it is
  const vsolo = patch.voices.some((v) => v.on && v.solo), solo = vsolo || patch.result.solo;
  for (let i = 0; i < 4; i++) {
    const v = patch.voices[i];
    if (!v.on) continue;
    const r = G.tr[i], a = ang(pos[i]);
    g.globalAlpha = 0.5; g.lineWidth = 1; g.strokeStyle = C.v[i]; circ(r);
    if (i > 0) {
      const m = (((pos[i] - pos[0]) % N) + N) % N;
      if (m > 0.02 && m < N - 0.02) {
        const a0 = ang(pos[0]);
        g.globalAlpha = 0.34; g.lineWidth = G.R * 0.045;
        g.beginPath(); g.arc(X, X, r, a0, a0 + (2 * Math.PI * m) / N); g.stroke();
      }
    }
    g.globalAlpha = 0.55; g.lineWidth = 1;
    g.beginPath(); g.moveTo(X + r * Math.cos(a), X + r * Math.sin(a)); g.lineTo(X + G.R * 0.58 * Math.cos(a), X + G.R * 0.58 * Math.sin(a)); g.stroke();
    g.globalAlpha = 1;
    const heard = !v.mute && (!solo || v.solo), dr = Math.max(4.5, G.R * 0.027);
    g.beginPath(); g.arc(X + r * Math.cos(a), X + r * Math.sin(a), dr, 0, 7);
    if (heard) { g.fillStyle = C.v[i]; g.fill(); } else { g.fillStyle = C.plate; g.fill(); g.strokeStyle = C.v[i]; g.lineWidth = 1.5; g.stroke(); }
  }

  // hub: a metal ring that turns once per loop with voice 1, and a paper label for the counter
  g.fillStyle = C.alu; disc(G.R * 0.315);
  g.strokeStyle = 'rgba(0,0,0,0.35)'; g.lineWidth = 1; circ(G.R * 0.315);
  const turn = started && !reduce.matches ? (2 * Math.PI * pos[0]) / N : 0;
  g.fillStyle = C.plate;
  for (let j = 0; j < 3; j++) { const a = turn - Math.PI / 2 + (j * 2 * Math.PI) / 3; g.beginPath(); g.arc(X + G.R * 0.29 * Math.cos(a), X + G.R * 0.29 * Math.sin(a), G.R * 0.016, 0, 7); g.fill(); }
  g.fillStyle = C.paper; disc(G.R * 0.262);
  g.strokeStyle = 'rgba(0,0,0,0.3)'; circ(G.R * 0.262);

  // readouts
  const ids = [];
  for (let i = 0; i < 4; i++) { const v = patch.voices[i]; if (v.on && !v.mute && (!vsolo || v.solo)) ids.push(i); }
  const Ne = period(patch.pattern);
  let unison = ids.length >= 2;
  for (let q = 1; q < ids.length; q++) { const m = (((pos[ids[q]] - pos[ids[0]]) % Ne) + Ne) % Ne; if (m > 0.03 && m < Ne - 0.03) unison = false; }
  if (eng && running && ts - predAt > 700) { pred = eng.predictUnison(7200); predAt = ts; }
  let big = 'unison', small = 'ready';
  if (started) {
    if (ids.length < 2) { big = '–'; small = 'one voice'; }
    else if (unison) { big = 'unison'; small = running ? 'together' : 'paused'; }
    else if (pred && pred.start > audioNow) { big = fmt(pred.start - audioNow); small = running ? 'to unison' : 'paused'; }
    else if (pred) { big = '0:00'; small = running ? 'to unison' : 'paused'; }
    else { big = '∞'; small = running ? 'no shared unison' : 'paused'; }
  }
  setText('big', big); setText('small', small);

  for (let i = 0; i < 4; i++) {
    const v = patch.voices[i];
    let t = ' ';
    if (v.on) {
      if (i === 0) t = 'ref';
      else { const m = (((pos[i] - pos[0]) % N) + N) % N; t = !started || m < 0.05 || m > N - 0.05 ? '0.0' : '+' + m.toFixed(1); }
    }
    setText('apart-' + i, t);
  }
  if (eng) {
    const st = eng.stats(audioNow);
    setText('apart-m', st.osc + ' osc');
    setText('gr', 'GR\n' + Math.abs(st.gr).toFixed(1) + ' dB');
  }
  // needles: slow like the real thing, about 300 ms to settle
  for (const k of KEYS) {
    const an = eng ? (k === 'm' ? eng.nodes.outMeter : eng.strips[k].meter) : null;
    const target = running ? Math.min(1.5, rmsOf(an) / (k === 'm' ? 0.126 : 0.0794)) : 0;
    const prev = vu[k] || 0, cur = prev + (target - prev) * (1 - Math.exp(-dt / 0.08));
    vu[k] = cur;
    const a = -45 + (90 * Math.min(cur, 1.4125)) / 1.4125;
    if (vuAng[k] === undefined || Math.abs(a - vuAng[k]) > 0.15) { vuAng[k] = a; needles[k].setAttribute('transform', 'rotate(' + a.toFixed(2) + ' 30 47)'); }
  }
  if (sel !== 'r' && sel !== 'm') {
    const v = patch.voices[+sel], cur = started ? eng.R[+sel].cur * eng.stretch() : D / (1 + (v.drift ? D / v.drift : 0));
    setText('dsub', (v.drift ? 'drifting' : 'steady') + ' · M.M. ♩ = ' + (30 / cur).toFixed(1));
  } else if (sel === 'r') setText('dsub', patch.result.mute ? 'muted' : 'listening');
  else setText('dsub', 'compressor, ceiling, ' + MAX_OSC + ' oscillators');

  requestAnimationFrame(frame);
}

/* chart recorder */
let chartBusy = false, chartURL = null, chartFile = null;
function chartInfo(plan) {
  const P = plan.P, sp = P.varispeed || 0, pick = document.querySelector('input[name=preset]:checked');
  let title = 'custom patch';
  if (pick) title = pick.parentNode.textContent.trim() + (JSON.stringify(P) === JSON.stringify(clone(PRESETS[pick.value])) ? '' : ', edited');
  const line = ['♩ = ' + P.tempo, NOTE[((P.root % 12) + 12) % 12] + ' ' + SCALES[P.scale].name.toLowerCase(), P.pattern.length + ' steps', P.mode === 'step' ? 'step + hold' : 'gradual'];
  if (P.breathe > 0.005) line.push('breathe −' + Math.round(P.breathe * 100) + '%');
  if (sp) line.push('varispeed ' + SPEED.text(sp));
  if (P.tape) line.push('tape on');
  const legend = { r: 'result' + (isBar(P.result) ? ', ' + BARS[P.result.inst].name.toLowerCase() : ''), room: 'room', loop: 'back from the tape, ' + P.loop.len + ' notes on' }, seen = {};
  for (const k of plan.chans) {
    if (k === 'r' || k === 'room' || k === 'loop') continue;
    const v = P.voices[+k];
    legend[k] = LABEL[k] + (isBar(v) ? ', ' + BARS[v.inst].name.toLowerCase() : '') + ', ' + (v.drift ? 'gains a note every ' + v.drift + ' s' : 'steady');
    for (const d of P.pattern) if (d != null) seen[degToMidi(P, d) + 12 * v.oct] = 1;
  }
  const pitches = Object.keys(seen).map(Number).sort((a, b) => a - b).map((m) => { const f = 440 * Math.pow(2, (m - 69) / 12) * speedOf(P); return { f, name: sp ? Math.round(f) + ' Hz' : midiName(m) }; });
  return { title, line: line.join(' · '), legend, pitches, bars: plan.chans.some((k) => k !== 'room' && k !== 'loop' && isBar(k === 'r' ? P.result : P.voices[+k])), tines: plan.chans.some((k) => k !== 'room' && k !== 'loop' && isTine((k === 'r' ? P.result : P.voices[+k]).inst)), kinds: plan.chans.filter((k) => k !== 'room' && k !== 'loop').map((k) => (k === 'r' ? P.result : P.voices[+k])).filter(isBar).map((o) => barKind(o.inst) || 'bar') };
}
async function drawSpectrogram() {
  if (chartBusy) return;
  const say = (t) => { $('chartOut').textContent = t; };
  let plan = null;
  try { plan = chartPlan(patch, document.querySelector('input[name=chartView]:checked').value); } catch (e) { say('This browser cannot render sound off the air.'); return; }
  if (!plan) { say('Nothing to draw: no voice is sounding.'); return; }
  chartBusy = true; $('chartDraw').disabled = true; $('chartDraw').setAttribute('aria-pressed', 'true');
  try {
    say('rolling tape');
    const audio = await chartAudio(plan, (t) => say('rolling tape, ' + fmt(t) + ' of ' + fmt(plan.dur)));
    $('chartPaper').hidden = false; $('chartCv').hidden = false; $('chartImg').hidden = true; $('chartKeys').hidden = true;
    let last = performance.now();
    const step = async (msg) => { if (performance.now() - last < 8) return; say(msg); await new Promise((r) => setTimeout(r, 0)); last = performance.now(); };
    const info = chartInfo(plan);
    await chartDraw($('chartCv'), plan, audio, info, step);
    const blob = await new Promise((res) => $('chartCv').toBlob(res, 'image/png'));
    const name = 'phase-desk-' + info.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') + '.png';
    if (chartURL) URL.revokeObjectURL(chartURL);
    chartURL = URL.createObjectURL(blob);
    $('chartImg').alt = 'Spectrogram of ' + info.title + ', ' + info.line + ': ' + fmt(plan.dur) + ' from unison, one row for every ' + plan.V.rowSec + ' seconds, each voice in its own ink.';
    $('chartImg').src = chartURL; $('chartImg').hidden = false; $('chartCv').hidden = true;
    $('chartSave').href = chartURL; $('chartSave').download = name; $('chartKeys').hidden = false;
    chartFile = null;
    try { const f = new File([blob], name, { type: 'image/png' }); if (navigator.canShare && navigator.canShare({ files: [f] })) chartFile = f; } catch (e) { /* sharing is a nicety */ }
    $('chartShare').hidden = !chartFile;
    say(fmt(plan.dur) + ' from unison' + (plan.unison != null && plan.unison < plan.dur ? ', together again at ' + fmt(plan.unison) : '') + '. Long-press the picture or use the keys to keep it.');
  } catch (e) {
    say('The chart could not be drawn: ' + ((e && e.message) || e));
  }
  chartBusy = false; $('chartDraw').disabled = false; $('chartDraw').setAttribute('aria-pressed', 'false');
}
$('chartDraw').addEventListener('click', drawSpectrogram);
$('chartShare').addEventListener('click', () => { if (chartFile) navigator.share({ files: [chartFile], title: 'Phase Desk' }).catch(() => {}); });

/* keep the patch across a republish while the page is open */
const hot = window.claude && window.claude.hot;
function boot(data) {
  if (data && data.patch && Array.isArray(data.patch.voices)) { assign(patch, data.patch); for (const el of document.querySelectorAll('input[name=preset]')) el.checked = false; }
  syncAll();
  requestAnimationFrame(frame);
}
if (hot && hot.snapshot) hot.snapshot(() => ({ patch: clone(patch) }));
if (hot && hot.ready) hot.ready(boot); else boot((hot && hot.data) || {});
})();
</script>
</body>
</html>

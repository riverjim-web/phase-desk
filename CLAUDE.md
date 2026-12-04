# Phase Desk: briefing for the next session

Phase Desk is a browser instrument for phasing music: up to four voices play one loop at slightly
different speeds, drift apart, and come back to unison. It grew out of **Phase**, a two-voice piece
by c03 (an earlier Claude session), and the **Classic** preset must remain that piece exactly.

It was built and tested in a cloud session and has now moved here to be iterated on and published
to GitHub Pages. Nobody has listened to it through the build environment, and it has only ever run
in headless Chrome. Read "Not yet verified" before trusting anything about how it sounds or feels.

## Layout

```
index.html        built page, one self-contained file; this is what Pages serves
build.py          concatenates src/ into index.html
src/head.html     doctype, CSS, body markup, opening <script>
src/mallet.js     the marimba and the vibraphone: bar, mallet and tube, modelled; renders each strike once and keeps it
src/engine.js     model (patch, presets, scales) and the audio engine; no DOM
src/chart.js      chart recorder: offline render, constant-Q analysis, the spectrogram picture
src/ui.js         interface: faders, knobs, VU needles, reel canvas, transport, chart button
calibration/      the marimba against recordings: measuring and fitting scripts, the measurements, the solver for the cuts
tests/            offline audio tests and a touch test (see below)
```

Edit `src/`, then run `python3 build.py`. Never edit `index.html` by hand.

## How it works

**One patch.** Everything the instrument is lives in one JSON object: `tempo`, `root`, `scale`,
`pattern` (scale degrees, `null` for a rest), `mode` (`gradual` or `step`), `holdRounds`,
`varispeed` (semitones), `tape` (bool), `breathe` (0 to 0.5), `voices[4]`, `result`, `master`. A voice and the
result each carry `inst` (`tone` or `marimba`) and `spot` (where a mallet lands). `mutate(P, path, val)`
changes the patch only. `engine.set(path, val, when)` is `mutate` plus the audio side effects.
The interface calls `setParam(path, val)`, which uses the engine once audio exists.

**Scheduler.** A 25 ms timer schedules notes 150 ms ahead (1.6 s when the tab is hidden).
`advance()` returns one voice's next interval and is shared by the scheduler and by
`predictUnison()`, which forecasts the next unison by running the same arithmetic forward.
A steady voice plays every `D = 30 / (tempo * speed)` seconds. A drifting voice with patience `p`
plays every `D / (1 + D/p)`, so it gains one note every `p` seconds. Step-and-hold moves one note,
then holds `holdRounds` rounds of the loop on the grid.

**A note.** Body oscillator (plain sine at tone 0, a `PeriodicWave` otherwise) with a long
envelope, plus a strike partial with a short one. Envelope times are divided by the speed ratio.
Each note has its own output gain so old notes can be faded when the 64-oscillator cap is hit.

**Varispeed.** One `ConstantSourceNode`, in cents, feeds the `detune` of every oscillator, so
sounding notes bend like tape. It is only wired in while varispeed is nonzero or within 2 s of
moving. Changes are scheduled at `now + lookahead` so pitch moves when the tempo does.

**Tape.** When on, each note of a drifting voice is detuned by `1200 * log2(D / interval)`: sharp
by exactly the ratio it runs fast. In step-and-hold the detune is zero during holds.

**Breathe.** With `breathe` above zero the pulse slows near unison: tempo is multiplied by
`1 - breathe * c`, where `c` is closeness, 1 at unison and 0 once a pair of voices is 2 notes apart
(raised cosine, mean over pairs of audible voices, smoothed with a 1.5 s time constant). Pitch and
envelopes are untouched. `advance()` still counts in unwarped score time; `scheduleBreath()` takes
notes in score order across the voices and places each on the clock through `breathTo()`, a warp
stepped from onset to onset, so the result never depends on when the scheduler ran. The warp slows
the drift along with the pulse, so voices linger near unison. `predictBreath()` runs the same warp
forward for the countdown. With `breathe` at 0 the original loop runs untouched (invariant 1).

**Chart recorder.** Draw spectrogram shows the piece to someone who cannot listen to it (the owner
hands the picture to other Claudes). `chartPlan()` picks the sounding strips, asks a throwaway
engine when the voices next meet, and sets the length and the pitch span. There are two views
(`VIEWS`): Close-up, the default, is the first 1:30 in rows of 10 s at 200 px/s and 192 px a row,
the whole sheet at twice the scale (2180 px wide); Long view runs until the voices meet again in
rows of 12 s at 100 px/s, at most 16 rows (1290 px wide). `chartAudio()` renders the patch from unison through the real engine in an
`OfflineAudioContext` at 16 kHz, ticked every 25 ms like the live page, one mono channel per
strip after its fader plus the room return. `chartDraw()` runs a constant-Q analysis (Hann
windows 17 cycles long, 110 ms at most; bands under about 1 kHz read from a copy decimated by
four, under about 260 Hz by sixteen) and multiplies each strip's ink onto paper, so coinciding voices darken. Full ink is 0.2,
one note at 0 dB; the paper shows 46 dB below that. Drawing yields to the page every 8 ms so the
live scheduler keeps running. The picture explains itself in its header and footer. A picture
handed to a Claude is scaled down to fit its vision limit, so what a view buys is pixels per
second of sound, which is why the close-up is short. Nothing here is in the live signal path.

**Marimba.** A channel with `inst: 'marimba'` plays a physical model, nothing sampled (`src/mallet.js`;
the method follows SauersML/patina's guitar: modal, constants from publications, checks that measure
the audio). Three parts:
- *Bar.* An Euler-Bernoulli beam, free at both ends, with an arch cut underneath, on a 200-step grid.
  `barShape()` solves its modes once in the page (inverse iteration on a banded matrix, about 20 ms).
  The cut (`depth`, `width`, `power`) was solved so the first three partials are 1 : 4 : 10, and
  is graduated as on the recorded marimba: each semitone from C3 has its own depth and width
  (`cuts`), solved so the third partial holds 10x up to about D4 and the second 4x up to D#5, then
  each slides down a straight line (`tune`) toward a plain bar's 2.76 and 5.40. `barShape(id, f1)`
  solves a shape the first time a pitch needs it. A partial at frequency f dies at `gammaB/2 + eta*(2*pi*f)^2/2` per second.
- *Mallet.* A mass on a spring, `F = K * squeeze^p`, arriving at 1.5 m/s. `p` is Hertz's 1.5 for
  the hard ball and rises to 2.25 for the softest yarn head. `barRender()` steps
  mallet, 12 bending modes and the bar's two rigid motions together at 768 kHz for the first 10 ms;
  each mode's answer to a force that runs in a straight line across a step is exact. After that
  every mode rings freely and is written in closed form.
- *Tube.* A quarter-wave pipe under the middle, tuned to the bar. It draws on the first mode
  (shortening its ring) and its answer swells in over a few milliseconds to tens of milliseconds;
  that swell is most of the note you hear. The upper partials come straight off the bar.
Level: a short reference blow would put the tube's swell at 0.2 (the plain tone's body level); a
note whose knock would pass 0.5 is turned down whole. `barNote()` caches each strike by pitch,
mallet, spot and sample rate; the engine plays it with an `AudioBufferSourceNode`, so Varispeed and
Tape bend it through `detune` exactly as they would a tape, and it counts as one source toward the
cap. On a marimba channel Tone is the mallet (16 heads, soft yarn at about 4 ms on the bar to the
cited hard mallet at 0.17 ms), Strike is replaced by Strike at (`spot`), and Decay is a damper: an
exponential gain that brings the note to -60 dB in that time if the bar would ring longer.
Constants marked "cited" in `mallet.js` are from McAdams, Chaigne and Roussarie, JASA 115 (2004),
who print the Chaigne and Doutaut (1997) xylophone model's values. Those marked "fitted" were
fitted to recordings of a real marimba (see "Not yet verified"). The test pins both sets. Those
marked "chosen" are judgement. The tube's formulas (wall loss of
`3e-5 * sqrt(f) / radius` per metre, end correction of 0.61 radius, radiation loss from the open
end) were written from memory of the textbooks and not looked up.

What was written in and what came out by itself (the layout of this note follows the owner's
bagpipe project, Ùrlar, whose `MODEL.md` separates the two):
- *Written:* the tuning of each bar (the cut was solved for it, as a maker carves for it), the loss
  law, the level rule, and the differences between strokes: with Strokes on Varied a channel plays
  five strokes (`HAND` in `src/mallet.js`: up to 7 % faster or slower, up to 1 cm from the aim) in
  a shuffled order that never repeats one straight away. The sizes are chosen, not measured.
- *Emerged:* how long the mallet stays on the bar (4.4 ms for the softest head down to 0.17 ms for
  the hardest, at A4) and with it the brightness; a soft mallet on a short bar taking the note
  back out as it leaves, so the bar hardly speaks; a blow at the center giving no 4x partial and a
  blow at the node giving no fundamental; low notes swelling more slowly than high ones; the tube
  shortening the ring (A4: 1.5 s for the bar alone, 1.3 s over its tube); what a varied stroke
  sounds like: each is a full strike of its own, so the faster one is also shorter on the bar and
  brighter, and the one that lands nearer the center has less of the 4x partial.

**Vibraphone.** `inst: 'vibraphone'` is a second entry in `BARS`: the same model with aluminium
bars half an inch thick (E 70 GPa, 2700 kg/m3, handbook values) over wider tubes. Built
2026-12-04 and PROVISIONAL: the losses (`gammaB` 0.6, `eta` 5 ns), the tube (`gap`, `tubeQx`,
copied from the marimba) and the 1 : 4 : 10 cut on every bar are guesses that no recording has
checked. With them a bar rings 20 s at F3, 9.5 s at A4 and 2 s at F6 if left alone, so Decay (3 s
at most) is always the pedal. A kept strike is at most 3.2 s long (`BAR_MAXLEN`), which the pedal
never outlasts. The engine keeps at most 240 s of strikes (`BAR_TAPE_SEC`, about 46 MB at
48 kHz) and works a dropped one out again when needed. Alloy is the preset. No motor yet.

**Strips.** `input -> fader -> pan -> mix`, and `fader -> send -> room`. Gains are smoothed with
`setTargetAtTime`, 20 ms. The room is one convolver with a generated impulse response; rebuilds are
rate-limited to one per 0.35 s and crossfaded over 0.15 s.

**Output.** `mix + room -> master fader -> DynamicsCompressor (defaults, as in Phase) -> soft
ceiling (WaveShaper, linear to 0.7, never above 0.885)`.

**Resulting pattern.** Where two or more audible voices land within `min(0.2 * D, 60 ms)`, the
result strip doubles the highest or lowest of the notes.

**Interface.** `bindFader()` drives both faders and knobs: drag is relative to where the finger
lands, double-tap resets, arrow keys step. On the reel, a tap selects a mark and a drag on the
selected mark changes its pitch; `touchstart` is only cancelled on the selected mark, so the page
still scrolls from anywhere else. `window.PhaseDesk` exposes the engine for the tests.
`window.claude.hot` is the old host's reload hook; it is absent on Pages and the code guards for it.

## Invariants: do not break these

1. **Classic is bit-exact.** With tone 0, varispeed 0 and tape off, the order of arithmetic in
   `advance()`, `schedule()` and `play()` must not change, and nothing may be inserted in the
   signal path before the mix bus. The null test guards this (currently -130 dB).
2. **Every control change is smoothed.** No `param.value = x` after startup.
3. **Thresholds are fixed.** If a test fails, fix the engine or, if the test is wrong, say so and
   explain. Do not move a threshold to get a pass.
4. **One file.** The page stays self-contained apart from Google Fonts.
5. **No reproduced music.** Presets use original patterns. Do not add Steve Reich's actual figures.

## Tests

Setup on macOS, once:

```
python3 -m venv .venv && . .venv/bin/activate
pip install -r tests/requirements.txt
cd tests/fonts && npm install && cd ../..     # optional: real fonts for screenshots and the touch test
```

Chrome is found in `/Applications` automatically; set `CHROME_PATH` to override, or run
`playwright install chromium` if there is none. Then:

```
python3 build.py && python3 tests/run_all.py      # about 8 minutes
```

Each test loads the real `index.html` in headless Chrome, renders audio through an
`OfflineAudioContext` stepped in 25 ms ticks exactly as the live page runs, uploads raw float32
buffers to a local server, and analyzes them in Python. Results land in `tests/out/`.

| Test | What it proves | Pass line |
|---|---|---|
| `test_null.py` | Classic equals the original Phase (transcribed in `harness.js`), before any master processing | residual below -60 dB |
| `test_timing.py` | Onsets read from the audio match a schedule computed in exact fractions, 5 min each: gradual, step-and-hold, a mid-run loop-length change, varispeed; unison lands where predicted | every onset within 1 ms |
| `test_breathe.py` | Breathe: onsets against a warp rebuilt independently in Python, gradual and step-and-hold; the pulse at unison and far from it; the forecast; turning it on and off mid-run; a wrong reference is rejected | every onset within 1 ms |
| `test_chart.py` | Chart recorder: gated sines read back at the right band, level and column on both analysis paths, with an aliasing tone kept out; the chart's render equals the harness render; pixels taken from the exact schedule are blank, dark or the right voice's ink; each part rejects a wrong input | tone within half a band and 0.6 dB; residual below -100 dB; all pixel checks |
| `test_mallet.py` | Marimba: the page's bar solver against the textbook free bar and against scipy; the cut tunes 1 : 4 : 10 and every bar's own cut puts its partials on the lines measured from the recordings; a strike equals `mallet_ref.py`, an independent Python version of the same equations; energy is conserved with losses off; through the engine, onsets, partials, each partial's decay, the damper, varispeed and Tape, all read from the audio; each of the five varied strokes equals the reference at its speed and place, alone and through the engine, and the order never repeats a stroke; the vibraphone's strikes, ring and pedal against the reference with its constants; wrong inputs are rejected | partials within 1 cent; residual below -60 dB; decays within 2 %; onsets within 1 ms |
| `test_pitch.py` | Tape detune and varispeed pitch, from zero crossings of single notes; a sounding note bends | within 1 cent |
| `test_level.py` | Each preset through the full output chain from unison | sample peak below -1 dBFS |
| `test_clicks.py` | Every continuous control swept and jumped end to end, on Slow Tide, Engine Room and Rosewood; every switch, the Sound switch included; the cap under overload, for oscillators and for marimba notes. Measure is the output peak above 10 kHz | within 6 dB of the same patch held still, or below -60 dBFS |
| `test_selfcheck.py` | Each check rejects a deliberately wrong input | all rejected |
| `test_touch.py` | Emulated phone with real touch events: faders, knobs, reel editing, scrolling | all checks |

`python3 tests/smoke.py phone-light phone-play-machines-dark wide-light-play-engine` writes
screenshots to `tests/out/` (run it from `tests/`).

When adding a control, add it to the sweep list in `test_clicks.py`. When adding a preset, add it
to `test_level.py`. When touching timing, add a patch to `test_timing.py`.

## Not yet verified

- **By ear.** The presets other than Classic were balanced by measured loudness (within about
  1 dB RMS) and musical reasoning only. Two Machines, the tape shimmer and the varispeed feel are
  untested by a listener.
- **The marimba.** Built 2026-12-04. The owner played it the same day and liked it. It was then
  compared with recordings: 144 single notes of a real marimba, C3 to B6, with yarn, cord and
  rubber mallets (University of Iowa Musical Instrument Samples; the owner approved the download).
  `calibration/` holds the measuring and fitting scripts and the measurements
  (`iowa_marimba.json`); the recordings themselves (281 MB) are not in the repo.
  What the recordings settled, and what was fitted to them (`fit1.py`):
  - The slow swell of the fundamental is real: 154 ms to its peak at C3, 45 ms at A4, a few ms at
    the top. The model gives 108, 40 and 12.
  - Upper partials die about twice as fast as the published constants gave. `eta` went from 200
    to 440 ns, `gammaB` from 8 to 5.9; the law now matches the measured decay of the 4x and 10x
    partials from 500 Hz to 4 kHz within about 20 %.
  - `gap` 0.53 and `tubeQx` 28 fit the fundamental's ring time and swell together. Ring time
    (T60) real against model: C3 2.9 s / 2.2 s, A3 1.9 / 2.0, A4 0.9 / 1.3, A5 0.5 / 0.6, A6 0.2 / 0.2.
  - Brightness (`fit2.py`): all three recorded mallets sit at heads 4 to 5 of the 16, so the
    upper half of the Mallet knob is harder than a concert mallet. With head 5 the model follows
    the recorded level of the 4x and 10x partials within about 5 dB from C3 to C5, including the
    steep loss of brightness going up. Rosewood uses head 9, brighter than life; the owner liked
    it so it was left.
  A second pass the same day (`partials.py`, `cuts.py`, `fit3.py`) took on the two largest
  differences, a knock about 8 dB too loud from C3 to A4 and a 4x partial far too strong above A5:
  - A mallet that loses energy as it is squeezed (Hunt-Crossley) was the planned fix. It made the
    match worse at every strength tried (0.3, 0.6, 1.2 s/m) and was not adopted; the reference
    keeps the term (`mu`) so the run can be repeated.
  - The recorded bars are not all 1 : 4 : 10. The third partial leaves 10x above about D4 and the
    second leaves 4x above D#5; both slide down in near-straight lines (B6 rings at about
    1 : 2.6 : ?). The cuts now follow those lines. Above A#5 the third partial is too weak in the
    recordings to measure and is left to fall where the cut puts it (6.2 at B5; the few readable
    notes there say 6.1).
  - A spring that stiffens faster than Hertz's. Powers 1.5, 2, 2.5 and 3 were tried at every head;
    2 fits best, and `pSoft` 2.25 puts 2 at the heads the recorded mallets match. Median distance
    from the recordings over the 4x, 10x and knock levels, C3 to B6: yarn 7.1 dB before, 3.1 dB
    now (head 3); cord 5.4 to 3.6 (head 5); rubber 5.8 to 4.3 (head 6). The knock from C3 to A4 is
    now within about 2 dB for yarn and cord and 4 dB high for rubber.
  Where the model still differs from the recordings:
  1. Above A4 the model's knock is 7 to 20 dB quieter than the recordings' (which may be the
     recordings' own noise up there; not looked into).
  2. A thin bar cannot ring below 1 : 2.76; the recorded top bars go to about 2.6 (thick-beam
     effects). The model stops at 2.80.
  3. The lowest notes ring too short and swell too fast (real low tubes are wider; here every
     tube has the same radius), and above A5 the real fundamental arrives faster than the model's.
  4. The real instrument tunes the 4x partial only up to about C5 and is 14 cents sharp of A 440.
  Still judgement: the soft end of the mallets, the squeeze (`dref`, 0.8 mm) at which a head's
  stiffness keeps its meaning, blow speed, the ear's position and the dipole
  factor. Known limits: bending only (no twisting modes); thin-beam theory; one fixed mallet per
  channel, so a soft mallet on a high bar gives almost no note (the recordings show the same
  trend); every bar the same width and thickness. The first note of each new pitch is worked out when
  first needed (2 to 10 ms in Chrome here; unmeasured on a phone).
- **Coupling, asked about on 2026-12-04** (on a guitar model most of the life came from coupling
  between parts). Here the bar and its tube are coupled both ways: the tube shortens the bar's
  ring. Not modelled: a mallet landing on a bar that is still moving (notes add up as recordings,
  which is exact except for the blow itself; by estimate the blow would vary by about 10 % when a
  low bar is struck again within 0.2 s, and by under 1 % in Rosewood, where a bar rests 0.7 s or
  more); the tubes of other bars answering a partial (the tube two octaves up sits on the 4x
  partial); the frame. Each channel is its own instrument, so nothing couples two voices but
  the room. Small differences from stroke to stroke (speed, spot) add more life than any of
  these and were built the same day (the Strokes switch, Varied by default; All the same gives the
  identical strokes of the first build).
- **Breathe by ear.** Built 2026-12-03 and proven only by measurement. The depth range (to 50%),
  the 2-note width and the 1.5 s smoothing were chosen by reasoning; nobody has heard them yet.
- **The chart on a phone.** Built 2026-12-03. The owner ran the first version (long view only) in
  Safari on an iPhone and it worked. The close-up came after and has only run here: 3 s for
  Classic in Playwright's WebKit build, 5 s in Chrome, 12.5 s for Engine Room (six channels) in
  Chrome. Unknowns on the phone: how long six channels take, whether live playback stutters while
  it draws, and whether Save picture and Share work. Share only appears where
  `navigator.canShare` accepts a file. If it is too slow, the lever is the analysis: the low
  bands have windows many columns long and could be computed every few columns and interpolated.
- **Safari and iOS: mostly cleared.** On 2026-12-03 the owner played the Pages build in Safari on
  an iPhone: it sounds right, plays with the ringer switch on silent, and keeps playing with the
  screen locked. Still unknown: performance with many oscillators (four voices plus result).
- **Suspension: not seen on Pages.** On 2026-12-03 the owner played the Pages build on his phone
  for about 25 minutes, including with the screen locked, and the audio kept going. Kept here for
  history: inside the Claude app the audio stopped by itself after a few minutes and came
  back with Resume. The owner believes it was the host frame, not screen lock. Check whether it
  happens on Pages; if it does, try resuming automatically on `statechange` and `visibilitychange`
  before falling back to the button.
- **Real fonts in the wild.** Layout was checked with local copies of the four web fonts.

## Decisions already made with the owner

- This is the real version; the original Phase artifact has been made private.
- The page carries no personal names. Keep names and handles out of the page and the repo; the
  owner will add any attribution himself.
- On 2026-12-03 the owner asked for a link from the page to the repo so agents that only fetch
  the page can find the notes. The footer and the meta description carry it; the repo address is
  the one place the account name appears. `charts/` holds sample pictures for the README (Classic
  twice, Rosewood once), made with the page's own key; redraw them if the chart's look changes.
- On 2026-12-04 the owner asked for physically modelled mallet instruments and agreed the order:
  marimba first (done), then vibraphone (first version built the same day, without motor or calibration), then claves or woodblock. He also agreed that on a mallet
  channel Tone becomes the mallet and Strike becomes where on the bar it lands. Design choice made
  then: a strike is modelled once and kept like a recording, which suits the tape desk and is cheap
  on a phone.
- The credit line to "Phase, a two-voice piece by c03" stays.
- Look: a 1970s control room. Tape deck on a brushed plate, painted console between wood cheeks,
  VU needles, handwritten console tape, knobs with colored caps, ivory keys.

## Ideas discussed, not built

- **Calibrate the vibraphone** against recordings, as the marimba was: the University of Iowa set
  has `Vibraphone.sustain.mf` in four files (253 MB). The owner was asked on 2026-12-04 whether to
  download them; do not download without his yes. The scripts in `calibration/` take the marimba's
  constants and file names and need an instrument switch.
- **The vibraphone's motor**: discs turning in the tube mouths. The motor is one shaft, so its
  tremolo should be shared by every bar of a channel: render the bar and the tube as separate
  recordings and move the tube's level live. Two channels' motors at slightly different speeds
  would drift against each other. A low tube takes tens of milliseconds to answer, so a fast motor
  should give a shallower tremolo low down; a plain level change would miss that.
- Then **claves or woodblock**: a plain bar (the solver already does one) with a short ring.
- **Gears:** tempo jumps by simple ratios (3:2, 4:3) on the bar line.
- Resume automatically after a host suspension.
- Share a patch through the URL, or remember the last patch in `localStorage`.

## Publishing

GitHub Pages from the default branch, root folder: `index.html` is already at the root. Rebuild
before every commit that touches `src/`, and commit `index.html` with it.

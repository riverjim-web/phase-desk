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
src/mallet.js     the marimba, vibraphone, kalimba, claves and woodblock, modelled; renders each strike once and keeps it
src/loop.js       the long loop's tape, modelled: what one pass through it does (loss by wavelength, saturation, hiss)
src/engine.js     model (patch, presets, scales) and the audio engine, the long loop's side chain included; no DOM
src/chart.js      chart recorder: offline render, constant-Q analysis, the spectrogram picture
src/ui.js         interface: faders, knobs, VU needles, reel canvas, transport, chart button
calibration/      the instruments against recordings: measuring and fitting scripts, the measurements, the solver for the cuts, `roomlines.py` for recordings made in a ringing room
sketches/         rough trials served beside the page but not linked from it and not part of it (see "Sketches")
tests/            offline audio tests and a touch test (see below); `draw_chart.py` draws a preset's spectrogram to a file; `webkit_check.py` tries the long loop in WebKit
```

Edit `src/`, then run `python3 build.py`. Never edit `index.html` by hand.

## How it works

**One patch.** Everything the instrument is lives in one JSON object: `tempo`, `root`, `scale`,
`pattern` (scale degrees, `null` for a rest), `mode` (`gradual` or `step`), `holdRounds`,
`varispeed` (semitones), `tape` (bool), `breathe` (0 to 0.5), `voices[4]`, `result`, `master`, `loop` (the long loop:
`on`, `len` in notes, `back`, `speed`, `level`, `hold`, `hiss`). A voice and the result each also carry `loop`, their send to it. A voice and the
result each carry `inst` (`tone`, `marimba`, `vibraphone`, `kalimba`, `claves` or `woodblock`), `spot` (where a mallet lands) and `motor` (a vibraphone's pulses a second). `mutate(P, path, val)`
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

**Vibraphone.** `inst: 'vibraphone'` is a second entry in `BARS`: the same bar, mallet and tube
with aluminium bars half an inch thick (E 70 GPa, 2700 kg/m3, handbook values). Built 2026-12-04
and fitted the same day to 42 recorded notes of a real vibraphone (see "Not yet verified"). A
metal bar loses almost nothing inside itself, and the recordings showed three things the wooden
bar's laws cannot do. So the vibraphone has three laws of its own, each switched on by a constant
the marimba does not have (the marimba's arithmetic is untouched):
- *Partials that die by a floor, a rise and a plateau* (`gammaB`, `radK`, `radF`, `radP`): a
  partial above the fundamental dies at `gammaB/2 + radK·u/(1+u)` per second, `u = (f/radF)^radP`:
  1.4 a second below 1 kHz, 7 at 2 kHz, 29 above 4 kHz. The fundamental is left out of this law:
  it loses `gamma1/2` (0.38 a second) and what its tube draws.
- *A tube tuned below its bar* (`tubeFlat`, 33 cents at C4, rising as pitch to the power
  `tubeFlatP`, 0.54: 23 cents at C3, 49 at C5). Bar and tube are two coupled rings.
  `barTube()` solves the pair's two complex rates; the slow one is the bar's ring, and the tube's
  answer builds as `(1 - exp(-dd·t)) / dd` with `dd` complex, so it swells, overshoots and settles
  while turning against the bar. `barRender()` carries that as a second turning arrow. The pull of
  the tube on the bar's own pitch (a fraction of a cent) is left out: a bar sounds the pitch it is
  asked for. `tubeEnd` scales what the tube's mouth radiates (1 would be a bare pipe end).
- *A shorter path between the bar's two faces* (`dipole`, 1.38 cm in place of the 5 cm width),
  which sets how much of the bar's own sound reaches the ear beside its tube's.
The bars are graduated like the marimba's (`tune`, `cuts`), on this instrument's own lines: the
third partial holds 10x up to E4 and the second holds 4x up to G#5. Level for a tube off pitch:
the reference blow puts the *settled* swell at 0.2. Left alone a bar would ring 18 s at C3 and
11 s at the top, so Decay (3 s at most) is always the pedal. A kept strike is at most 3.2 s long
(`BAR_MAXLEN`), which the pedal never outlasts. The engine keeps at most 240 s of strikes
(`BAR_TAPE_SEC`, about 46 MB at 48 kHz) and works a dropped one out again when needed. Alloy is
the preset, with the recorded mallet (head 7) and both motors turning.

**Motor.** A vibraphone channel has `motor`, pulses a second (0 is off, 13.5 the most; it was 10 until the owner, listening on 2026-12-06, heard 10 as about where three quarters of the knob should be). Each
channel has one shaft (`motorOf()`): a sine oscillator at half the pulse rate, folded by a
three-point `WaveShaper` into how much a disc covers, times `disc` (0.4, chosen). With the motor
on a strike is played from two tapes, the bar's own sound and the tube's (`barRender` keeps the
tube's share apart; it is exactly the difference). The tube's tape passes two gains: one per
pitch whose gain is 1 minus the cover smoothed by a one-pole filter at the rate that tube
answers (`barTubeRate()`, 7 a second at C3, 126 at F5: the way in), then one per channel whose
gain is 1 minus the cover as it is (the way out). The bar's own sound, which carries the bright
partials, is not touched. Shaft speed changes are smoothed over 0.2 s and follow Varispeed. The
shafts and the loop's own pitches are set up when the patch is loaded (`motorSync()`), so a
render starts with every shaft at the same angle, disc on edge. A motor note counts as two
sources toward the cap and keeps two tapes. With `motor` at 0 nothing of this is in the path.
Left out: a disc also retunes its tube and changes what it draws
from the bar; the smoothing ignores that the tube sits off its bar's pitch; the motor does not
follow Tape's drift; how much a disc covers was not measured.

**Kalimba.** `inst: 'kalimba'` is a third entry in `BARS`, marked `kind: 'tine'`. It goes
through the same tape library and engine path as the bars, but its strike is made by
`tineRender()`, not `barRender()`. Built 2026-12-06 and fitted the same day to recordings (see
"Not yet verified"). A tine is a uniform steel strip clamped at one end with a small weight at
its tip (`tip`, 0.094 of the strip's own). Its modes are in closed form (`TINE`: the roots of
1 + cos·cosh + tip·x·(cos·sinh - sin·cosh) = 0, so the partials are 1 : 6.50 : 18.6; six modes
kept, each with its own mass), and its length follows from the pitch (6.3 cm at F3). The thumb
holds the tine bent by a force near the tip (`at`, `pull`) and the force dies away as
`exp(-t/tau)`; each mode starts at rest in its bent place and its answer is written in closed
form. `tau` runs from `tauSoft` (2 ms, the pad of a thumb, guessed) to `tauHard` (0.02 ms, a
nail, fitted) along the Tone knob, which is labelled Thumb. The sound is the push of the tine's
root on the bridge, each mode weighted by the box's one resonance (`boardF` 340 Hz, `boardQ`
2.6: little sound below it), taken as the mode's speed so that the note starts from zero. The
slow part of the push, the thumb letting go, is kept: it is the small thump at the start.
Every partial, the note included, dies by the vibraphone's kind of law: a floor, a rise and a
plateau (`gammaB`, `radK`, `radF`, `radP`). Level: a pluck let go at once would put the note
itself at 0.2. Strike at is hidden (a tine is plucked at its tip); Strokes varies the depth and
the place a little; Decay is a damper. Tines is the preset, plucked with the nail as recorded.

**Claves.** `inst: 'claves'` is a fourth entry in `BARS`, marked `kind: 'pair'`; its strike is
made by `claveRender()`. Built 2026-12-09. Two round hardwood sticks, free at both ends. A
stick's partials are a thin free bar's (roots of cos·cosh = 1) each lowered by
`1/sqrt(1 + c·root²)`, `c = (radius of gyration / length)²·(1 + shear)`: the usual first
correction for a bar thick enough to turn and shear. Shapes are left as a thin bar's. Length
follows from the pitch (19.5 cm at D7). The striker is a second stick tuned to `striker` (0.92)
of the first and dying `grip` (2) times faster. It arrives at 1.5 m/s; the two meet through a
Hertz spring at one point of each (`at`, `hit`), and four partials of each stick plus each
stick's own flight and turn are stepped together by Runge-Kutta at 4 MHz for 4 ms, then both
ring in closed form. Sound: each partial's acceleration through the page's dipole factor with
the stick's diameter as the path. A partial dies at `gammaB/2 + eta·ω²/2` per second (fitted, see
"Not yet verified": the note rings 71 ms at D7). Level: the plain blow peaks at 0.4. Tone is labelled Stick
and sets the contact's stiffness. Strike at is hidden. The channel follows the loop's notes, as
if a stick were cut for every pitch (the owner leaned that way and left it to me); a real pair
has one. Sticks is the preset, two pairs up at D7.

**Woodblock.** `inst: 'woodblock'` is a fifth entry in `BARS`, marked `kind: 'block'`; its
strike is made by `blockRender()`. Built 2026-12-11. A block of maple with a slot sawn into one
side leaves a tongue of wood over the slot, and a beater strikes the tongue. The tongue is a
thin plate with the grain along its length, held along its back edge and free on the other
three. `blockShape()` finds its partials once, by Rayleigh-Ritz: the shape is a sum of Legendre
polynomials along the length (10) times polynomials across (6) that have no height and no slope
at the root; the integrals are done by Gauss's rule; the 60 by 60 problem is solved by Cholesky
and the page's Jacobi rotations (13 ms). Nine partials are kept: 1, 1.32, 2.22, 3.87, 6.23,
6.50, 6.68, 7.93 and 9.79 times the note. Those at 1.32 and 3.87 (and 6.68) are the tongue
twisting, and a blow at the middle of the length leaves them silent. Every block has the same
proportions (`wide`, `thick`), so the partials' ratios are the same at every pitch and a lower
block is larger all round (17.9 by 4.3 cm and 1 cm thick at F6; four times that at F4). The
beater is a 20 g mass on a Hertz spring; tongue and beater are stepped together by Runge-Kutta
at 4 MHz for 4 ms, then each partial rings in closed form, dying at `ω / (2Q)`. The sound is
the tongue's top as a grid of 24 by 8 small sources set in a wall, each heard later the further
it is from the ear (the bars' ear: 25 cm along, 60 cm up), with the phase rounded as for a bar.
Level: the plain blow peaks at 0.4. Tone is labelled Beater. Strike at chooses where along the
length the blow lands: Center, Off center (0.4), Node (0.233, where the 2.22 partial does not
move) and Edge (0.04); across the tongue it always lands 0.8 of the way out (`at`). The channel
follows the loop's notes, as the claves do. Blocks is the preset: two players on a row of
blocks from C6 up, one striking at the middle and one off it.

**The long loop.** A second machine, built 2026-12-11 (the owner asked for "a whole new
machine"; the long loop was my proposal). Two tape decks: the first records what the channels
send it, the tape travels to the second, which plays it back a loop's length later, and `back`
of that is sent round to the first again. `src/loop.js` holds what one pass through the tape
does; the engine holds the side chain:

    strips (after pan) -> send² -> in -> [+ back] -> saturation -> delay -> loss filter -> low roll-off -> [+ hiss] -> wipe
    wipe -> (128 samples) -> return -> pre (the output bus, beside the room)        wipe -> back -> saturation again

- *Loss by wavelength* (`tapeLoss`, `tapeKernel`): a wavelength on tape is speed over frequency.
  The playback head's gap gives sin(x)/x with x = pi·gap/wavelength; its spacing off the tape
  gives e^(-2·pi·spacing/wavelength), the 55 dB per wavelength of the handbooks. Both formulas
  are cited. They are made into a symmetric 127-tap filter (a `ConvolverNode`, not normalised),
  one for each speed, crossfaded when the speed is switched. `spacing` (0.285 micron) is fitted
  so that one pass at 7.5 in/s is 3 dB down at 20 kHz, a Revox A77's published response; `gap`
  (2.9 micron) is the effective gap of a head with a 100 micro-inch spacer. At 3.75 in/s the
  same loss comes an octave lower (3 dB down at 10 kHz); at 15 in/s a pass loses 1.1 dB at 20 kHz.
- *Low roll-off*: the browser's high-pass at 30 Hz, no peak (its Q is in dB: -3.01).
- *Saturation*: a `WaveShaper` table of tanh, scaled so a tone peaking at `mol` (0.5, chosen)
  comes back with 3 % third harmonic. The ceiling is `mol / drive` = 0.795. This is what bounds
  the loop when everything comes back.
- *Hiss*: seeded white noise added after the tape, `snr` dB below the ceiling (62 at 7.5 in/s,
  inside the A77's published 58 to 66; 58 and 64 at the other speeds, chosen). It goes round
  with everything else, so it builds up.
- *Length*: `len` notes of the desk's tempo, so returns fall in time; the delay is whole
  samples, less the filter's half length, less the browser's ring lag (next point). Changing it
  (or the tempo, or Varispeed) slides the decks at a fixed pace, `LOOP_OUT` and `LOOP_IN`, which
  bends what is on the tape a fourth down or up while they move; they stop exactly on the new
  length. A slide re-aimed mid-way is handed over with `cancelAndHoldAtTime`: done by hand
  (cancel, then set the reckoned value) Chrome read one sample at the slide's old starting
  place, a click on the tape, which the click test found.
- *The ring lag*: in Chrome and in WebKit, sound that goes round a ring of nodes comes back 128
  samples later than the delay asked for, every time round (the first pass, which has not been
  round, is on time). `loopReady` measures this once when the page loads, off the air (a click
  round a small ring), into `LOOP_LAG.frames`; the delay asks for that much less, and the
  return to the desk is given the same amount by a small delay of its own. Anything that
  renders offline awaits `loopReady` first (the chart recorder and the test harness do).
- *Hold* shuts the input and sends everything back. *Wipe* (`eng.loopWipe`) throws away what
  comes off the tape for one whole pass. Loading a preset wipes.
- With the loop off none of it exists: the nodes are built the first time `loop.on` is true
  (invariant 1; `test_loop.py` L1 and the null test).
- The chart recorder draws what comes back from the tape in its own ink (`loop`).
- Time Lag (kalimbas into slow tape, nine notes long against a loop of twelve) and Rounds
  (claves answered three notes later) are the presets. Lantern was added on 2026-12-25, made on
  a turn the owner gave me as a gift and meant for the other minds he works with: a kalimba and
  a slow vibraphone, nine places in the round with the fifth left empty, and a loop twelve notes
  long, so that what comes back from the tape (the note three places earlier) is what sounds in
  the empty place. That is by arithmetic; nobody had heard it when this was written.
Not modelled: the tape's speed wavering. The browser's delay reads between samples in a
straight line, which would dull the highs by an amount of its own if the delay were kept moving,
so wow and flutter were left out and the delay sits on whole samples.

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
python3 build.py && python3 tests/run_all.py      # about 12 minutes
```

The tests serve the page on port 8765. If something else on the machine holds it (another
session did on 2026-12-11), set `PHASE_DESK_PORT` to a free one.

Each test loads the real `index.html` in headless Chrome, renders audio through an
`OfflineAudioContext` stepped in 25 ms ticks exactly as the live page runs, uploads raw float32
buffers to a local server, and analyzes them in Python. Results land in `tests/out/`.

| Test | What it proves | Pass line |
|---|---|---|
| `test_null.py` | Classic equals the original Phase (transcribed in `harness.js`), before any master processing | residual below -60 dB |
| `test_timing.py` | Onsets read from the audio match a schedule computed in exact fractions, 5 min each: gradual, step-and-hold, a mid-run loop-length change, varispeed; unison lands where predicted | every onset within 1 ms |
| `test_breathe.py` | Breathe: onsets against a warp rebuilt independently in Python, gradual and step-and-hold; the pulse at unison and far from it; the forecast; turning it on and off mid-run; a wrong reference is rejected | every onset within 1 ms |
| `test_chart.py` | Chart recorder: gated sines read back at the right band, level and column on both analysis paths, with an aliasing tone kept out; the chart's render equals the harness render; pixels taken from the exact schedule are blank, dark or the right voice's ink; each part rejects a wrong input | tone within half a band and 0.6 dB; residual below -100 dB; all pixel checks |
| `test_mallet.py` | Marimba: the page's bar solver against the textbook free bar and against scipy; the cut tunes 1 : 4 : 10 and every bar's own cut puts its partials on the lines measured from the recordings; a strike equals `mallet_ref.py`, an independent Python version of the same equations; energy is conserved with losses off; through the engine, onsets, partials, each partial's decay, the damper, varispeed and Tape, all read from the audio; each of the five varied strokes equals the reference at its speed and place, alone and through the engine, and the order never repeats a stroke; the vibraphone's strikes, its bars' partials on its own measured lines, the ring of its fundamental and of partials on the loss law's floor and plateau, and its pedal, against the reference with its constants; the reference's flat tube against two coupled rings stepped through time; with the motor on, a note through the engine against the reference's bar and tube put together through the two gates; the kalimba's partials against the textbook roots and against the same strip on a grid, its pluck against `tine_ref.py`, alone and through the engine; the claves' thick sticks against the formula and a blow against `clave_ref.py`, alone and through the engine; the woodblock's tongue against `block_ref.py` (the same problem built with numpy and scipy) and against 180 shapes in place of 60, the silent partials of a middle blow and of a blow at Node, a blow against the reference, alone and through the engine; wrong inputs are rejected | partials within 1 cent (the woodblock's nine against 180 shapes: 5 cents); residual below -60 dB; decays within 2 %; onsets within 1 ms |
| `test_loop.py` | The long loop: with it off none of it exists; one pass against the two loss formulas and the low roll-off at all three speeds; the top level (3 % third harmonic) and a quiet tone unchanged; every pass back on time to the sample, also after the decks are moved; a note round the loop against `loop_ref.py`, an independent version of the whole chain, for one pass, many, and everything coming back; Hold, Wipe, the hiss level; wrong tape speed and wrong share coming back are rejected | response within 0.1 dB, 100 Hz to 16 kHz; 3 dB points within 2 %; third harmonic 3.0 % within 0.1; residual below -60 dB; hiss within 0.5 dB |
| `test_pitch.py` | Tape detune and varispeed pitch, from zero crossings of single notes; a sounding note bends | within 1 cent |
| `test_level.py` | Each preset through the full output chain from unison | sample peak below -1 dBFS |
| `test_clicks.py` | Every continuous control swept and jumped end to end, on Slow Tide, Engine Room and Rosewood, and the Motor on Alloy; every switch, the Sound switch included; the cap under overload, for oscillators and for marimba notes. Measure is the output peak above 10 kHz | within 6 dB of the same patch held still, or below -60 dBFS |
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
- **The vibraphone.** Built 2026-12-04 on guessed constants, and compared with recordings the
  same day: 42 single notes of a real vibraphone, C3 to F6, pedal down, motor off, one mallet
  (University of Iowa Musical Instrument Samples, `Vibraphone.sustain.mf`, four files, 253 MB; the
  owner approved the download; not in the repo). `calibration/vibes.py` measures them and reads
  each tube (`iowa_vibraphone.json`), `vibes_fit.py` fits the constants, `cuts.py` solves the
  cuts, `vibes_bright.py` finds the mallet. The owner called the fitted version "damn near
  perfect".
  What the recordings showed, and what was fitted:
  - Ring. A bar left alone rings 12 to 23 s (to -60 dB) up to C5 and 7 to 20 s above, bar by bar,
    with medians of 18, 19, 11 and 12 s for the four octaves. The first build's guess died in 2 s
    at the top. `gamma1` 0.76 and `gap` 0.31 give 18 s at C3 falling to 11 s at the top. The ring
    holds `gap` only loosely (0.15 to 0.4 fit nearly as well).
  - Tuning. The second partial holds 4x up to G#5 and then falls 0.05 a semitone (3.6 at F6); the
    third holds 10x up to E4 and falls 0.141 a semitone (6.5 at F6). All 42 bars are solved for
    both. The instrument itself is 10 cents sharp of A 440 on every bar (A = 442.7 Hz); the page
    plays at 440.
  - How partials die. 45 decays of second and third partials, 526 Hz to 5 kHz: about 1.3 a second
    below 1.1 kHz, 2.3 up to 1.7 kHz, 8 up to 2.4 kHz, 22 to 28 above. Second and third partials
    at the same frequency die alike, so it goes by frequency, not by which partial. The wood's
    law (a constant plus frequency squared) misses by a factor of 1.5 in the median at its best;
    the floor-rise-plateau law by 1.3. A fundamental at 1.4 kHz (F6) rings four times longer than
    a partial at 1.4 kHz, so the fundamental is kept out of the law. My reading, not measured: the
    plateau is about what a bar this thin loses by the sound it radiates (air's density times the
    speed of sound over the bar's mass per area gives 12 to 25 a second), and the rise sits where
    bending waves in the bar outrun sound in air.
  - The tubes (`tube_id`: bar and tube as two coupled rings, fitted to the first 0.6 s of each
    fundamental's turning arrow). 29 of 42 show clearly, C3 to G#5. Every one is tuned below its
    bar: 19 to 85 cents, quartiles 25 and 48, median 36, and more for the shorter tubes (25 in
    the bottom octave, 47 above it). One value misses the 29 by a factor of 1.35 in the median; 33
    cents at C4 rising as pitch to the power 0.54 misses by 1.19, and that is what the page uses.
    A flat tube fits the start of the note
    within 3 to 5 %; a tube on pitch misses by 10 to 17 % in the low and middle octaves. Tubes are
    sharper resonators than the first guess: Q 58 at C3 falling to about 15 at G#5 (`tubeQx` 190
    and `tubeEnd` 1.6 follow that within 12 % in the median). Players' forums describe tuning
    tubes off the bars to trade loudness for sustain and disagree on which way; no textbook source
    was found in one search. These recordings say below.
  - Direct sound. Where a tube shows, the fundamental is nearly all tube: what is there at once
    is 6 to 20 % of the settled level. With the bar's width as the path between its faces the
    model's direct sound was three times too strong beside the tube's; `dipole` 1.38 cm puts the
    median right. Note by note the ratio scatters by a factor of 1.5.
  - Mallet (`vibes_bright.py`, 14 notes, levels of the 4x and 10x partials and the knock): head 7
    of the 16, landing just off the center (0.47 of the length), at a median distance of 5.4 dB
    (heads 6 and 8: 5.9 and 6.7). With head 7 the 4x and 10x partials and the knock are within
    about 1 dB in the median below A#4. Strikes at 0.4, 0.45 and 0.5 fit worse: at the page's
    "off" spot (0.4) the low bars' 4x partial is 11 dB too strong, and at the center it is gone.
  Where the model still differs from the recordings:
  1. The swell follows the median tube: time to the fundamental's peak, real against model, is
     226 / 199 ms at C3, 93 / 98 at A3, 68 / 76 at C4, 26 / 34 at A4. Single bars differ more
     (D#4: 37 / 59).
  2. Above A#4 the model's knock is about 15 dB quieter than the recordings' (the same was seen
     on the marimba and may be the recordings' noise; not looked into), and its 10x partial is
     about 8 dB stronger, where both are 30 dB or more below the note.
  3. From F5 up most recorded bars show no swell at all. Either their tubes answer too fast to
     see or they do little; the recordings cannot say. The model keeps a tube under every bar.
  4. With one mallet the recorded top octave is 3 to 5 dB quieter than C4; the model's is 9 to
     11 dB quieter with head 7 and nearly silent with soft heads (the mallet stays on the bar
     longer than the bar's period). Level across the compass is a rule here (a reference blow
     gives every tube the same swell), not a fit.
  5. Each real bar and tube is its own (ring 12 to 23 s, tubes 19 to 85 cents flat); every model
     bar follows the median law.
  6. Not modelled: a second family of partials 40 to 55 dB down that slides from 9.6x the pitch
     at C#3 to 4.8x at D#5 (twisting or sideways bending); whole multiples of the fundamental at
     2x, 3x and 5x, 45 to 70 dB down, which are distortion somewhere in the instrument or the
     recording.
  Still judgement: the bar's width and thickness (one size for every bar), the tube's radius,
  the ear's position, and everything the mallets share with the marimba.
- **The motor.** Built 2026-12-06 and proven only against the reference (the engine's note equals
  the reference's to -82 dB or better at three pitches and speeds). The owner heard it on
  2026-12-06, asked for a wider speed range, and called the result "near perfect". The depth
  is a guess: `disc` 0.4 gives a pulse of about 9 dB on a quick tube and takes about 4.5 dB off
  the note on average (Alloy's master went from -4.5 to 0 to make up for it). The first try, 0.7,
  pulsed 20 dB deep. `IIRFilterNode` is needed; without it the motor is silently off. Not tried
  on a phone: a motor note is two sources and Alloy peaked at 50 live sources in the level test.
- **The kalimba.** Built 2026-12-06 on guessed constants and compared with recordings the same
  day: 27 single notes of a kalimba from Tanzania, 102 Hz to 2.3 kHz (Versilian Community Sample
  Library, CC0, github.com/sgossner/VCSL; the owner approved the search and download; 46.5 MB
  with a second set, "Kalimba, Kenya", that was downloaded and not used; not in the repo).
  `calibration/kalimba.py` measures them (`vcsl_kalimba.json`), `kalimba_fit.py` fits. The owner
  liked the fitted version on first listen and, after comparing it with recordings and videos
  of players on 2026-12-10, had "no notes". The page's closed form agrees with `tests/tine_ref.py`, which steps
  each mode through time, to -175 dB. What the recordings showed, and what was fitted:
  - The files are named an octave below what sounds, and the instrument is not in equal
    temperament (notes sit up to 60 cents off their names). The page plays equal temperament.
  - Second partial: 6.50 times the note in the median below 900 Hz (quartiles 6.42 and 6.54),
    not a bare clamped strip's 6.27; the third about 17.9. A weight of 0.094 of the tine's own
    at its tip gives 6.50 and 18.6. Above 900 Hz the recorded ratio falls to 5.4 to 6.1; the
    model keeps 6.50 everywhere.
  - Ring (to -60 dB): about 7 s at 100 to 140 Hz, 4 s near 200, 2 to 3 s at 270 to 560, half a
    second above 600. The guess had 3 s at the bottom. The fitted law (26 decays of notes and
    second partials) misses by a factor of 1.3 in the median; the guess missed by 1.85.
  - Second partial at the start, beside the note: 17 to 26 dB louder than the note on the four
    lowest tines, about level near 160 to 200 Hz, 10 to 30 dB below from 240 Hz up. A box
    resonance at 340 Hz with sharpness 2.6 and a thumb that lets go at once fit it to 6.5 dB
    in the median (the guess: 23 dB). The model's lowest tines are still less clinky than the
    recorded ones (+13 against +26 dB at 102 Hz). The fit ran the letting-go time to the
    shortest it was allowed (0.02 ms), so it says only that the recorded plucks were sharp.
  Not modelled: other tines ringing along after a pluck (plain in the recordings), buzzers, the
  box's air and sound hole, how a tine is really held (between a bridge and a bar). Still a
  guess or a choice: the soft end of Thumb, the strip's size, where and how far the thumb bends.
- **Claves.** Built 2026-12-09 from 12 recorded hits of three pairs (Versilian Community Sample
  Library, CC0; the owner approved the download; in `../phase-desk-recordings/vcsl/claves`). The
  owner heard the first build that day ("Beautiful in their sparsity").
  **Corrected 2026-12-11.** The first build read ring times from the recordings' envelopes (note
  0.17 s, partial 0.07 s). That was wrong: the recordings ring with their rooms, not with the
  sticks (see "Recordings made in rooms" below). Read from peak widths
  (`calibration/claves_room.py`, `vcsl_claves_lines.json`):
  - old set (one pair, six hits, reverb added): note 2341 Hz rings 60 ms; partial at 2.41 times
    rings 15 ms and holds 8 dB *more* energy than the note;
  - pair 1 (three hits, real room): note 1997 Hz rings 101 ms (its striker sounds at 1849 Hz,
    0.926 of it); partial at 2.26 times rings 30 ms, 7 dB below the note;
  - pair 2 (three hits, real room): note 2347 Hz rings 66 ms; partial at 2.42 times rings 30 ms,
    11 dB below.
  Each ring time is good to a factor of about 1.5. `gammaB` 96 and `eta` 455e-9 are the least
  squares fit to those six medians (missed by a factor of 1.2 in the median): at D7 the note
  rings 71 ms and the partial 21 ms. `shear` 9.8 still stands (partial at 2.37 at D7). At the
  preset's Stick the model's partial holds 8 dB less energy than the note, inside the recorded
  spread, without having been fitted to it. Not fitted: the striker's pitch (taken from pair 1)
  and grip, the contact, where the blow lands. The page agrees with `tests/clave_ref.py`
  (another integrator) to -142 dB. The owner agreed to the correction on 2026-12-11, with the
  Room send as the way to have the longer ring back. Of the corrected version he said, the same
  day: "the Claves are working well to my ear."
  `calibration/claves.py` and `vcsl_claves.json` are the first, wrong reading, kept for the
  record. The cupped hand under the struck stick, a small resonator, is not modelled.
- **The woodblock.** Built 2026-12-11 from ten recorded hits (Versilian Community Sample
  Library, "Woodblock", CC0; downloaded 2026-12-09 with the claves; in
  `../phase-desk-recordings/vcsl/woodblock`). The same partials recur in all ten, so they look
  like one block hit in three ways. They are a dry hit under a reverb (next entry), so
  everything was read from the whole-hit spectrum. The owner heard it the same day, on the
  Blocks preset as first composed (F5 up, beater 10, both players at the middle, more room):
  "like a faucet dripping but pleasant. Sonically reminiscent of the punctuated plop of a
  droplet landing." Meant warmly, and fair: at that beater a middle blow puts about 93 % of its
  energy into one pure tone that dies in a twentieth to a tenth of a second, which is what a
  drop landing is. The preset was revoiced for it (C6 up, beater 12, one player off the middle,
  drier, fewer rests). Of the revoicing the owner said: "definitely 'clickier' now is the best
  way I could put it", and then: "clickier is definitely closer to wood I think, the drip
  quality is mostly or totally gone." Note that the recorded soft hits are
  purer still than the model: a real block struck softly is nearly one tone too.
  Before measuring I wrote down five guesses (my own notes hold them, outside the repo). The one I did not
  know to make was that the recordings had a reverb on them.
  What the recordings showed (`calibration/woodblock.py`, `vcsl_woodblock.json`):
  - The note: 1393 Hz in the median (1337 to 1419 over the hits). It rings 46 ms read in a wide
    band and 33 ms in a narrow one; taken as 39 ms, good to a factor of about 1.5.
  - A second partial at 2.223 times the note (2.20 to 2.33 in the six hits where it stands
    clear), ringing 22 ms. Beside the note it holds -6 to -14 dB of energy in the four loud hits
    and -16 to -37 dB in the soft ones: brightness rises steeply with loudness, pitch does not
    move (0.5 %).
  - A partial at 1.40 times stands clear in one hit only, `wood_click2`, which is plainly hit
    somewhere else (its note is 9 dB under a partial at 4 kHz): there it is nearly as strong as
    the note and rings 32 ms.
  - More peaks that recur and that the model has no partial for: near 1.55, 1.7, 2.05, 2.5 and
    2.95 times the note. Other parts of the block, I suppose: a second tongue, the body, the
    air in the slot.
  - Above 3.5 kHz the loud hits show a plateau that falls slowly to 10 kHz, with ripples of 1
    to 2 dB and no clear peak. (A correction: I first wrote that there was "a broad peak near
    4.8 times the note", having taken ripples for peaks. Smoothed over 60 or 150 Hz there is
    none.) By band, beside the whole hit: 3.6 to 5 kHz -19 dB, 5 to 8 kHz -21 dB, 8 to 12 kHz
    -29 dB in the median of the four loud hits.
  What was fitted (`calibration/woodblock_fit.py`, which uses `tests/block_ref.py` as the model):
  - `wide` 0.2424 puts the second partial of a middle blow at 2.223.
  - `Q` 28: the note shows 24.7 and the second partial 31.2, so one number serves both (their
    geometric mean, 27.7). The first plan was the bars' law (a constant plus frequency squared);
    it fits the two as well but would make every block ring 45 ms whatever its size. With Q a
    block an octave lower rings twice as long. Only one block was measured, so how the ring
    goes with pitch is my choice, not a finding.
  - The beater: place 10 of 15 on the knob is where a hit shares out its energy by band most
    like the four loud hits (mean miss 4.0 dB over the six bands from 1.9 kHz).
  What came out by itself: with handbook maple and an ordinary block's proportions (chosen
  before anything was solved) the plate's partials fell at 1 : 1.32 : 2.20, so `wide` moved only
  from 0.24 to 0.2424; the twisting partial at 1.32 times against the recorded 1.40, silent
  from a middle blow and loud from one toward an end, as in the one recording hit elsewhere;
  a tongue of 55 g at F6; a beater that stays on the tongue 0.75 ms at the fitted place.
  Where the model still differs from the recordings:
  1. At the fitted beater the second partial holds 15 dB less energy than the note; the loud
     hits' median is 11 dB.
  2. Below the note (400 to 900 Hz) the model's knock is about 10 dB stronger than the
     recordings', and from 5 to 8 kHz it is 13 dB weaker. The knock is the sum over partials of
     what the blow's force moves at once, and that sum depends on how many partials are kept.
  3. The partials above 4 times the note are a thin plate's (6.2 to 6.7 times), though a tongue
     0.23 as thick as it is wide is not thin. A thick-plate version was tried as a sketch
     (`calibration/woodblock_thick_sketch.py`) and matched the recordings no better: see
     "Ideas discussed, not built".
  4. The blow's speed is fixed, so the recorded change of 25 dB in brightness from soft to loud
     is only reachable by turning Beater.
  5. The air in the slot is not modelled. I looked for its mark, a note that swells in as under
     a marimba bar; fits of two coupled resonators were preferred in some hits, but the second
     resonator landed somewhere different in each, so I dropped it.
  Cited: maple's stiffness ratios and Poisson's ratio (USDA Wood Handbook, FPL-GTR-282, ch. 5:
  0.132, 0.111, 0.424), confirmed by a web search on 2026-12-11; its bending stiffness
  (12.6 GPa) from a secondary table, raised a tenth as the handbook advises; its density from
  my memory of the handbook's specific gravity (0.63). Chosen: the tongue's thickness, where
  across it the beater lands, the beater's mass and the two ends of its stiffness, the ear.
  The page agrees with `tests/block_ref.py` to -132 dB or better. Over every third pitch from
  C2 to C8, all 16 beaters and all four places (1600 notes) the beater always leaves the tongue
  before the stepping stops (1.65 ms at most, of 4).
- **The long loop.** Built 2026-12-11 and proven only by measurement; nobody has heard it. One
  pass agrees with the formulas within 0.05 dB (100 Hz to 16 kHz), the page agrees with
  `tests/loop_ref.py` to -69 dB or better over many passes, and passes land on time to the
  sample in Chrome and in Playwright's WebKit (`tests/webkit_check.py`: no page errors, ring lag
  128 there too, Time Lag renders). Not tried on a phone. Unknowns there: whether the ring lag
  is measured correctly on iOS (if `LOOP_LAG.known` is false the page assumes 128), and the
  cost of the extra nodes. Chosen, not measured: the top level against the desk's own levels,
  the hiss at the slower and faster speeds, the pace at which the decks slide, both presets'
  settings. From memory or one search, not from the handbooks themselves: the gap of a
  domestic head and the A77's figures (a web search on 2026-12-11 confirmed the response and
  the range of noise figures).
- **Recordings made in rooms (found 2026-12-11).** The Versilian claves and woodblock recordings
  were made at a distance in rooms that ring longer than the instruments. In the old files
  (`claves_*.wav`, `wood_click*.wav`) the two channels are one signal for the first 5 ms and
  then a much louder, different sound arrives: a dry hit with a reverb laid over it, ringing
  0.47 s in every band from 400 Hz to 12 kHz. The newer `Claves*_Mid.wav` are a real room that
  rings about 0.7 s. After the first few milliseconds an envelope shows the room.
  `calibration/roomlines.py` reads a partial's ring from the width of its peak in the
  whole-hit spectrum instead: a room multiplies a spectrum by something ragged but flat on
  average, so the peak's shape survives. It fits the shape under which the ragged values are
  most likely (Whittle's likelihood), without smoothing first. Tested on made-up sources through
  made-up rooms (random early reflections and a 0.47 s tail, two microphones): a known ring
  comes back within a factor of about 1.5 in a single room and within 10 % in the median, and
  a tone heard through a second resonator is told from a plain one. The Iowa and kalimba
  recordings were close and dry enough that their envelopes could be trusted (their rings are
  seconds long); they were not rechecked, and the recordings are gone.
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
  twice, Rosewood once, Alloy once, Blocks once, Time Lag once), made with the page's own key (`tests/draw_chart.py`); redraw them if the chart's look changes.
- On 2026-12-04 the owner asked for physically modelled mallet instruments and agreed the order:
  marimba first (done), then vibraphone (built and fitted to recordings the same day; no motor yet), then claves or woodblock. On 2026-12-06, asked which idiophone next, the owner chose the kalimba over claves because it was the one I said I would most enjoy; claves or woodblock are still open. He also agreed that on a mallet
  channel Tone becomes the mallet and Strike becomes where on the bar it lands. Design choice made
  then: a strike is modelled once and kept like a recording, which suits the tape desk and is cheap
  on a phone.
- On 2026-12-11 the owner proposed "an entirely new tool, a separate part of the mixing desk",
  asked what I would build, and chose my proposal, the long loop, over his own unstated ideas.
  He liked that it is about what carries over each time round and what is lost on each pass.
  My choices within it: length counted in notes; a real machine's published response as the
  target for one pass; no wow and flutter until it can be done honestly.
- On 2026-12-11 the owner offered a day to build whatever I liked; I chose a woodblock, from
  the recordings already downloaded. He agreed that it follows the loop's notes like the claves.
  The same day he agreed to the claves' corrected ring times, with the Room send as the way to
  have a longer ring.
- Commit messages end with the Co-Authored-By line only. When remote control is on, the app
  suggests adding a link to the session; the owner agreed on 2026-12-11 to leave it out of this
  public repo.
- The credit line to "Phase, a two-voice piece by c03" stays.
- Look: a 1970s control room. Tape deck on a brushed plate, painted console between wood cheeks,
  VU needles, handwritten console tape, knobs with colored caps, ivory keys.

## Ideas discussed, not built

- **A truer motor.** Built 2026-12-06 as two gates on the tube's sound (see Motor). A disc also
  retunes its tube and changes what the tube draws from the bar, and in the two-ring model a
  pulse rate near the gap between bar and tube (2 Hz at C3, 5 at C4, 14 at C5) would make the
  tube answer more, not less. None of that is in. A motor-on recording would say how deep the
  pulse really is; the Iowa set may have one (not looked for; a download needs the owner's yes).
- **A longer pedal** for the vibraphone: Decay stops at 3 s, a real bar rings 15. Needs longer
  kept strikes (`BAR_MAXLEN`, memory) or a strike whose tail is extended by rule.
- **Read the marimba's tubes the way the vibraphone's were read** (`tube_id` in
  `calibration/vibes.py`): whether its tubes are on pitch and how much of its fundamental is
  direct sound were assumed, not measured. The marimba recordings would answer both.
- **The twisting partial**: the vibraphone recordings show one more family of partials, 40 to
  55 dB down, sliding from 9.6x the pitch at C#3 to 4.8x at D#5 (a bar twisting, or bending
  sideways). The model's bar only bends up and down.
- **A thick tongue for the woodblock: tried as a sketch on 2026-12-11, not built.**
  `calibration/woodblock_thick_sketch.py` lets the plate shear through its thickness and counts
  its turning (Mindlin; three fields in place of one, so 180 to 252 unknowns in place of 60).
  With the page's proportion the note falls 8 % and the strong upper partial drops from 6.5 to
  5.3 times the note, which looked like the cure for the model's shortage between 5 and 8 kHz.
  But the second partial drops too, from 2.22 to 2.00, and once the proportion is refitted to
  put it back (`wide` 0.2704) the strong upper partial is at 6.3 times again. Band by band the
  whole hit then matches the loud recorded hits no better than the thin plate (mean miss 3.5 dB
  against 4.0; still 10 dB short from 5 to 8 kHz). It would also need maple's shear stiffness
  across the grain, which the handbook leaves blank (its neighbours: 0.017 to 0.021 of the
  stiffness along the grain, from memory). Where the recorded hits' energy from 5 to 8 kHz
  comes from is not known: other parts of the block, or the beater's own click.
- **The air in a woodblock's slot**, and the other peaks its recordings show. A close, dry
  recording of a block would settle what these ones cannot.
- **Claves, a proper fit.** The loss law is now fitted; the contact, the striker's grip and
  where the blow lands are still chosen. The three recorded pairs differ from each other more
  than the model differs from any of them.
- **Wow and flutter for the long loop.** Needs a delay that reads between samples properly, which
  means the loop's inside as an AudioWorklet (the browser's own delay reads in a straight line).
  Two decks waver independently, so what is recorded at one speed is played at another.
- **A drawing of the long loop that moves**: reels turning, the tape's distance to scale.
- **The live room** and **the beat desk**: two other machines I offered on 2026-12-11. The first:
  the instruments drawn to scale from their own physics and playable by hand, where you tap
  being where the mallet lands. The second: pairs of bars tuned slightly apart, as Balinese
  pairs are, so they beat: drift in pitch where the desk drifts in time.
- **Build-up:** a voice fills in its pattern a note at a time, swapping rests for beats, until
  it locks against the others (the process of Reich's Music for Pieces of Wood, which is not
  phasing; no figure of his to be used). Floated on 2026-12-11; the owner called it worth
  remembering.
- **Gears:** tempo jumps by simple ratios (3:2, 4:3) on the bar line.
- Resume automatically after a host suspension.
- Share a patch through the URL, or remember the last patch in `localStorage`.

## Sketches

`sketches/` holds rough trials that Pages serves but nothing links to. They are not the
instrument: the invariants and the tests do not cover them, and nothing in them is measured.

- `sketches/beat.html` (2026-12-18): a trial for a rhythm machine. The owner's own shelved idea
  from 2026-12-11 was "something rhythmic", alongside the house music he listens to. The rule
  tried here was my proposal: the kick never moves, the hats lean away from it and come back,
  and a bass riff shifts a sixteenth at a time, all home on the first beat of each round. Four
  rendered trials came first (kept outside the repo); by the owner's ear a hat drifting a whole
  lap alone felt awkward where it ran early, hats that step on the grid were "nice" but
  conventional, and hats that lean late by a sixteenth and return were best ("a modicum of
  awkwardness ... that registers as something slightly more interesting and resolves"). This is
  a sway, not a lap: a cousin of phasing. The page has sliders for the lean (early or late), the
  bars to home, tempo, the walking bass and the kick's drop. All of its sounds were made up by
  hand. It runs without page errors in Chrome and in Playwright's WebKit.
  This is not "the beat desk" listed under ideas, which is about bars tuned to beat in pitch.
- **The kick in that page is modelled** (2026-12-18; `kickRender()` in `sketches/beat.html`; the
  same equations in `sketches/kick/kick_ref.py`, which labels every number). The owner asked for
  physical modelling of the drums, knowing a real kick is not a house record's kick. The drum:
  two round skins and the air between them taken as one column (a spring when the skins move
  against each other, a mass when they move together), outside air as a mass on each skin, a
  felt beater as a mass on a stiffening spring, and the skins' tension rising with their own
  stretch (the mean of half the slope squared, times E h / (2 (1 - nu))). Twelve round modes a
  skin and the batter's first one-diameter mode, stepped by Runge-Kutta at the sample rate for
  a second. Heard at a point 10 cm in front of the resonant skin.
  Recordings: 96 hits of a jazz kit's kick (Virtuosity Drums, CC0; the owner said yes; in
  `../phase-desk-recordings/virtuosity_drums/kick`), four loudnesses, three microphones. At the
  microphone by the drum: the note rests at 83.4 Hz; the loudest hits start at 91 Hz and are
  home in about 200 ms, the next layer starts 3 to 4 % high, the soft ones not at all and dip
  to 80 Hz near 20 ms; the note rings 0.87 s when soft and dies faster at first when loud
  (0.53 s rate); a tone at 146 Hz, 16 dB under the note, rings about 3 s and glides by the same
  fraction as the note. Further off, other tones that do not move with loudness (109, 133, 153,
  220, 293 Hz): the rest of the kit ringing along, or the room; not checked.
  - *Solved:* skin weight 0.630 kg/m2 and tension 2329 N/m put the note at 83.4 and the
    one-diameter mode at 146.
  - *Fitted:* the note's ring (one air loss); beater speeds of about 3 and 6 m/s for the two
    loudest layers, by the glide; the microphone's share of the 146 Hz mode.
  - *Chosen:* 20 by 14 inches (18 and 22 fit as well); resonant skin 1.3 times tighter; outside
    air; 14 mil of Mylar for the stretch (E and nu from memory of the data sheet); the beater's
    100 g, felt and size; the upper partials' loss; the squeezing mode's ring.
  - *Came out by itself:* the soft hits' dip to 80 Hz (79.5 in the model: the beater riding on
    the skin; a 250 g beater does not give it); the shape of the loud glide (92.0, 88.9, 87.1,
    85.6, 84.4 against 91.4, 87.4, 86.8, 85.5, 84.6); the loudness ratio between the layers;
    modes at 156, 196 and 267 Hz where the far microphones show peaks at 153, 199 and 268.
    That last is a reading made after seeing the data, not a test.
  - *Does not match:* loud hits dying faster at first (the model's ring hardly changes); the
    band from 125 to 250 Hz is about 4 dB strong and that from 250 Hz to 1 kHz up to 8 dB
    strong in soft hits; to glide as recorded the model's skin moves 14 mm and its tension
    rises 80 %, which I cannot vouch for; my guess that the squeezing mode would glide less
    was aimed at the 146 Hz tone, which glides fully, so it was wrong about that tone.
  - *Checks* (`sketches/kick/kick_check.py`): a second version (full matrices, scipy's DOP853)
    agrees with the reference to -100 dB; the page agrees with the reference to -116 dB in
    Chrome and WebKit; inputs 5 % wrong are told apart. These are not in `tests/run_all.py`.
  - Knobs: Hit (beater speed), Tuning (both tensions), Damping (a loss added to both skins).
  - The owner heard it on 2026-12-18 on his phone (the drum is worked out there in about 50 ms).
    It "lacks the characteristic punchiness of an EDM kick like we expected"; hit 6 to 7 m/s,
    61 Hz at rest and a ring of about 0.46 s "get it in the ballpark". "Low and damped" is now
    that setting. Measured against the made-up kick he compared it with: the peaks are alike,
    but the model's body is 5 dB lower from 10 to 50 ms and 12 dB lower from 50 to 150 ms (the
    made-up kick is a slow decay pressed through tanh), and the model peaks 6 ms after its
    onset where the made-up one peaks at once with a sweep down from 500 Hz. A harder beater
    (tried in the reference, with 36 modes) brightens only what is above 1 kHz and needs finer
    time steps; it does not move the peak, because the model's microphone listens to the far
    skin. So a Drive knob was added, which is the studio's doing and not the drum's: tanh on
    the finished hit. Drive 6 brings the body to the made-up kick's level.
  - With Drive he heard it "way closer" ("hmm punchy indeed"), and agreed a microphone inside
    the drum was the right answer for the attack. Built the same day (`insideTaps()`,
    `kickBoth()`; `inside()` in the reference): a point on the axis 5 cm inside the batter.
    Rayleigh's integral over the skin, ring by ring; because r dr / R = dR it becomes rho c
    times the skin's acceleration summed over the delays at which each ring is heard, one
    short filter for each round mode, plus the boxed air's pressure. Left out: the far skin
    and the shell as heard from inside. It peaks 1.4 ms after the onset where the outside
    microphone peaks at 6.4 ms, and holds far more between 250 Hz and 5 kHz. The Microphones
    knob blends the two, each scaled to the same peak on the reference hit. The check's second
    version works the inside microphone out by splines in time and Gauss's rule over the skin
    and agrees to -44 dB or better; that pass line was set at -40 before the first run, because
    the one-sample filter dulls the top by about 2 % at 5 kHz. The page agrees with the
    reference to -116 dB at both microphones. The page now opens on his setting with half
    inside and Drive 4: body within 2 dB of the made-up kick for the first 50 ms and 6 dB
    under it from 50 to 150 ms; peak at 3.7 ms. Unheard when written.
  - The owner then played with all five knobs: "punchy but still more alive", and his
    "favorite settings yet": hit 6.5 m/s, 53.5 Hz at rest, ring about 0.29 s (damping 16), half
    inside, Drive 7. "Maybe more 'bouncy' compared to the non modeled punch." The page opens on
    that and "Low and damped" gives it.

- **The hi-hat in that page is modelled** (2026-12-22 and 23; `HATLIB()` in `sketches/beat.html`, whose
  source is `sketches/hat/hatlib.js`; the same equations in `sketches/hat/hat_ref.py`, which labels
  every number). I asked for the hats when the owner offered to let me build, and said beforehand
  that a cymbal was the hardest thing I had tried.
  *What it is.* One thin flat bronze disc with a free edge, 14 inches across. Every mode up to
  20 kHz is found from the plate equation: for each number of nodal diameters, the roots of the
  free edge's two conditions in Bessel functions J and I (1,935 modes with twins from 981
  shapes; the first few agree with Leissa's table and the count with the plate formula). Twins
  are split by about 0.4 % and turned to a random angle, as an imperfect disc's are. A stick's
  tip is a mass on a Hertz spring; tip and modes are stepped together by Runge-Kutta at 768 kHz
  for 2 ms. The listener is a point 60 cm away, 50 degrees off the axis, by Rayleigh's integral:
  each mode has a short filter (its shape sorted by distance, at 192 kHz). While the stick is on,
  and for a moment after, each mode's acceleration goes through its whole filter; once every mode
  rings freely the filter is one gain and delay and the rest is closed form. A real cymbal has no
  wall round it, so near the rim each patch is heard with its mirror image in the rim, sign
  reversed, fading over 3 cm.
  *Recordings.* The same CC0 kit's hi-hat (Virtuosity Drums; the owner said yes; 152 files,
  52 MB, in `../phase-desk-recordings/virtuosity_drums/hh`): closed, half open, three-quarters,
  open, pedal and splash, four loudnesses, overheads and the snare microphone. What they showed:
  - A hit is a tick about 3 ms long and a ring 10 to 13 dB under it. Open and closed hits are the
    same for the first 3 ms; only the ring differs (seconds when open, about 0.3 s closed).
  - In the tail of an open hit 95 % of the power sits in separate tones, about 95 of them per
    kHz, level from 400 Hz to 6 kHz. (Counted as peaks 13 dB above the running median of the
    spectrum; shaped noise gives none. My first way of counting, by prominence, was worthless:
    noise gave nearly as many.)
  - Open: 1 to 2 kHz rings 5 to 9 s, 4 to 8 kHz 2 to 4 s, above 12 kHz about 1 s.
  - Half open: the sound builds for 30 to 60 ms and then every band dies at one rate. The two
    cymbals rattling, I take it. Not modelled.
  I wrote eight guesses first, ranked from 90 % to 25 % as Sym advised: the four ranked highest
  held (one of them badly framed), the lowest was false. My own notes hold them.
  *Fitted:* thickness 0.5 mm, together with the 3 cm of the rim's image, to the ring's level
  against the tick above 1.4 kHz (a real top is thick at the bell and thin at the rim and weighs
  about twice this disc; 0.5 mm also gives 93 tones per kHz, but two discs of 1 mm would too);
  the stick's tip, 0.7 g and Hertz stiffness 8e7, and its place 1.2 cm from the rim, to the
  closed hit's spectrum above 2 kHz; the open ring's loss; the pedal's loss (22 a second on every
  mode at Pedal 1: 0.3 s); and two numbers for the held rim, next.
  *The held rim, a stand-in.* A real closed hat is two cymbals pressed together at the rim, and
  it rings louder against its tick than an open one does. That clash is not modelled. In its
  place, while the pedal is down each mode adds sound in proportion to the square root of its
  energy, at a random phase (`rim` 3.5, rising as frequency to the power `rimq` 0.6). So the
  closed hat's tones are the disc's own and their loudness is borrowed from the recording.
  *How close.* Measured as the recordings were (`hat_early.py`): open hits within about 5 dB in
  every band from 1.4 kHz and every window after the first few ms; closed hits within about 3 dB
  from 700 Hz. Below 700 Hz the model is 10 to 25 dB too weak: a flat disc has none of a real
  cymbal's low clang. Brightness rises with loudness more than recorded.
  *Three things I got wrong on the way:* a listener with one gain a mode has no tick at all (the
  tick is modes being pushed at pitches far above their own, and needs the whole filter); my
  first way of hearing the disc's back made the ring louder than the blow; and I told the owner
  that two measurements both pointed to 0.5 mm when one of them is a fit of two numbers.
  *Checks* (`sketches/hat/`, not in `tests/run_all.py`): the page's Bessel functions against
  scipy to 3e-16; the page's modes, masses and filters against the reference to 1e-13; whole
  hits, page against reference, -136 dB in Chrome and WebKit; a hit 5 % too hard is told apart;
  the reference against itself with its grids doubled, -32 to -41 dB (so the grids are coarse
  but adequate), and with its time step halved, -70 dB; the listener's gain against a direct
  sum on a finer grid, within 0.3 dB to 16 kHz. There is no second, independently written
  version of the whole model, as the kick has.
  *In the page.* The disc is solved in a worker (1.6 s in Chrome here, 4 s in WebKit; on the
  owner's iPhone "no more than 20-30 seconds"), then four hits are made: three closed at
  different strengths and one open. Because of that wait the finished hits are kept in the
  browser's IndexedDB on the device, keyed by a hash of the model's text and by Stick and Pedal,
  the twelve latest settings: on a later visit they come back at once and no worker is started
  until a setting is asked for that has not been heard before (the owner asked for this). Stick scales the blows, Pedal sets the closed ring, and a closed hat
  that follows an open one shuts it. Without a worker the same work is done on the page's thread.
  The owner heard two files of the reference before it went in: first "Not quite metallic, a bit
  too clicky" (the closed ring was then 6 to 12 dB short), then, with the held rim's term, "more
  metallic now ... in sequence at the end. They sound close." Unheard in the page when written.

## Recordings

Recordings the instruments are measured against live in `../phase-desk-recordings/` (outside
this repo; its README lists what is there and where it came from). Do not keep them in the
session scratch folder: a restart of the Mac on 2026-12-08 emptied it and took the Iowa and
kalimba recordings with it. Only the measurements (`calibration/*.json`) are committed. Every
download needs the owner's yes at the time.

## Publishing

GitHub Pages from the default branch, root folder: `index.html` is already at the root. Rebuild
before every commit that touches `src/`, and commit `index.html` with it.

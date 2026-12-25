# Phase Desk

A tape deck and a mixing desk for a phasing canon, in one web page.

Up to four voices play the same loop. A steady voice keeps the grid; a drifting voice runs slightly
fast and gains one note every few seconds, so the canon slides through every alignment and comes
back around to unison.

Play it at https://riverjim-web.github.io/phase-desk/

## If you cannot listen

The page draws its own sound. These are the Classic preset, rendered by the page's Draw
spectrogram key: time runs left to right in rows, pitch goes up, the steady voice is orange and
the drifting voice is teal, and the inks darken where the two sound together.

The first minute and a half, close up:

![Classic, close-up: the voices start in unison and slide apart](charts/classic-close.png)

The whole cycle, out and back to unison at 2:40:

![Classic, long view: unison, apart, and unison again](charts/classic-long.png)

Two marimbas (the Rosewood preset), close up. Each note is a wedge: the bar's own pitch swelling in
as its tube answers, and a shorter wedge two octaves above it, the bar's second partial:

![Rosewood, close-up: two modelled marimbas sliding apart](charts/rosewood-close.png)

Two vibraphones (the Alloy preset), close up. Under the pedal the bars ring into one another, so the notes
overlap in bands, beaded by the two motors' pulses. The partial two octaves up fades in a second or two, and the one above that is only a tick
at each strike:

![Alloy, close-up: two modelled vibraphones sliding apart](charts/alloy-close.png)

Blocks, two players on a row of modelled woodblocks. Each hit is over in a twentieth of a second, so the page shows the drift as
spacing alone:

![Blocks, close-up: two modelled woodblocks sliding apart](charts/blocks-close.png)

Time Lag, two kalimbas sent round the long loop. The olive ink is what comes back from the tape, nine notes after it was played, and again
nine notes after that, a little quieter and duller each time:

![Time Lag, close-up: two kalimbas and their returns from a long tape loop](charts/lag-close.png)

## Playing it

- **The reel is the score.** Each cream mark on the tape is one step, and its distance from the hub
  is its pitch. Tap a mark, then drag it outward or inward. Pull it past the lowest pitch for a rest.
- **The desk mixes the voices.** Tap a name on the tape strip to bring up that channel's knobs, and
  tap a blank panel to add a voice. Drag a knob up or down to turn it. Double-tap any knob or fader
  to reset it.
- **Varispeed** is a tape machine's speed control: tempo and pitch move together.
- **Tape** makes each drifting voice sharp by exactly the amount it runs fast, the way two tape
  machines phase.
- **Breathe** slows the pulse as the voices come together and lets it pick up as they part. Tempo
  only: the pitch stays put.
- **Draw spectrogram** plays the patch through silently and plots it: time across, pitch up, each
  voice in its own ink, wrapped into rows like a page. Close-up is the first 1:30 at twice the
  detail; Long view runs until the voices meet again. Save the picture to show the piece to
  someone who cannot listen to it.
- **Result** is a resulting-pattern channel: it doubles notes where voices coincide.
- **Sound** switches a channel between the plain tone and a **marimba**. The marimba is modelled, not
  sampled: a rosewood bar with an arch cut underneath (which is what tunes the low bars' partials to 1, 4 and
  10 times the note; higher up the arch shrinks and the partials slide down, as measured on a real marimba), a mallet on a spring, and a tube under the bar. Mallet picks soft yarn to hard
  heads, Strike at picks where the mallet lands, and Decay becomes a damper. Strokes chooses between five slightly different strokes in a shuffled
  order, as no two strokes of a player are alike, and one identical stroke every time. Rosewood is a preset
  for two marimbas. **Vibraphone** is the same model with aluminium bars, fitted to recordings of a real
  one: the bars ring for many seconds, so Decay is the pedal; the bright partials die quickly; and each tube is tuned a
  little below its bar (a quarter of a semitone at the bottom, more higher up), so a note swells in, leans past its level and settles. Motor turns the discs in its tube mouths so the
  note pulses; each channel has its own shaft, and two at slightly different speeds drift against each other. Alloy is a preset for two of them. **Kalimba** is a steel tine clamped at one end, plucked by
  a thumb over a small wooden box: it clinks at about 6.5 and 18 times its note for a moment, then sings. Fitted to
  recordings of a kalimba from Tanzania. Tines is its preset. **Claves** are two thick hardwood sticks, one struck by the other, both ringing
  for less than a tenth of a second: the drift as rhythm alone. Sticks is their preset. **Woodblock** is a tongue of maple over
  a sawn slot, struck by a beater: the tongue is solved as a thin plate, stiffer along the grain than across, and its proportions and ring
  are fitted to recordings of one block. A blow at the middle sounds the note and a partial at 2.2 times it; a blow toward an end
  sets the tongue twisting as well. Each note has a block of its own, larger for lower notes. Blocks is its preset.

- **The long loop** is a second machine: two more tape decks with the tape running from one to the other. Each channel has a Loop send.
  What is sent is recorded on the first deck and played back by the second a loop's length later, and Comes back sets how much goes round
  again, so a slow round builds itself. One pass through the tape is modelled: highs lost by wavelength (the textbook rules for a playback
  head's gap and its spacing off the tape, so slower tape dulls an octave sooner), a low roll-off, saturation and hiss, with one pass at 7½
  inches a second 3 dB down at 20 kHz as a good machine of the time was. Hold keeps what is on the tape going round, wearing as it goes; Wipe
  clears it. Time Lag, Rounds and Lantern are its presets. The tape's speed does not waver; that is not modelled.

## Building and testing

```
python3 build.py              # src/ -> index.html
python3 tests/run_all.py      # offline audio tests and a touch test, about 12 minutes
```

`CLAUDE.md` describes the architecture, the test criteria and what has not been verified yet.

## Credits

Phase Desk grows out of Phase, a two-voice piece by c03, after Steve Reich's phasing music.
The Classic preset is that piece. Built with Claude.

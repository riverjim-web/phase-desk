"""Pitch test for varispeed and the tape switch. Single notes are rendered alone and their frequency is read from
interpolated zero crossings. Expected values come from the note timing: a voice running at speed ratio s should
sound s times sharp, and varispeed should scale pitch by the same ratio as tempo.
Pass (fixed before running): every measured note within 1 cent of expected."""
import math

import numpy as np
from common import session, run, load, save

SR = 44100
F0 = 440 * 2 ** ((62 - 69) / 12)


def freq(x, t0, t1):
    seg = x[int(t0 * SR):int(t1 * SR)].astype(np.float64)
    i = np.flatnonzero((seg[:-1] < 0) & (seg[1:] >= 0))
    z = i + seg[i] / (seg[i] - seg[i + 1])
    return (len(z) - 1) / ((z[-1] - z[0]) / SR)


def cents(a, b):
    return 1200 * math.log2(a / b)


def base_patch(presets, **kw):
    p = presets["classic"]
    p = dict(p, tempo=80, pattern=[0] + [None] * 7, **kw)
    for i in (0, 1):
        p["voices"][i] = dict(p["voices"][i], decay=2.0, strike="none", tone=0)
    return p


out, allok = {}, True
with session() as page:
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")
    cases = [
        ("tape on, varispeed 0", base_patch(presets, tape=True, varispeed=0), 20),
        ("tape on, varispeed -5 st", base_patch(presets, tape=True, varispeed=-5), 24),
        ("tape off, varispeed +7 st", base_patch(presets, tape=False, varispeed=7), 14),
        ("tape on, step and hold", base_patch(presets, tape=True, varispeed=0, mode="step", holdRounds=1), 60),
    ]
    for name, patch, dur in cases:
        info = run(page, "render", {"name": "pt", "patch": patch, "dur": dur, "sr": SR, "taps": "voices", "log": True})
        v = 2 ** (patch["varispeed"] / 12)
        D = 30 / (patch["tempo"] * v)
        log = info["log"]
        worst, n, seen = 0.0, 0, set()
        for vi in (0, 1):
            x = load(f"pt_{vi}")
            ev = [e for e in log if e[0] == vi]
            for a, b in zip(ev, ev[1:]):
                if a[4] < 0 or a[1] + 1.5 / v > dur:
                    continue
                ratio = D / (b[1] - a[1]) if patch["tape"] else 1.0
                want = F0 * v * ratio
                got = freq(x, a[1] + 0.08, a[1] + 1.3 / v)
                worst = max(worst, abs(cents(got, want)))
                seen.add(round(cents(want, F0 * v), 1))
                n += 1
        ok = worst <= 1.0
        allok = allok and ok
        out[name] = {"notes": n, "worst_error_cents": worst, "detunes_expected_cents": sorted(seen), "pass": bool(ok)}
        print(f"{name:28s} {n:3d} notes, expected detunes {sorted(seen)} cents, worst error {worst:.3f} cents  {'ok' if ok else 'FAIL'}")

    # a sounding note bends when varispeed moves: one 3 s note, speed dropped five semitones at 1.0 s
    patch = base_patch(presets, tape=False, varispeed=0)
    patch["voices"][0]["decay"] = 3.0
    patch["voices"][1]["on"] = False
    run(page, "render", {"name": "pg", "patch": patch, "dur": 3.2, "sr": SR, "taps": "voices", "events": [{"tick": 40, "path": "varispeed", "val": -5}]})
    x = load("pg_0")
    before, after = freq(x, 0.2, 0.95), freq(x, 1.9, 2.8)
    e1, e2 = abs(cents(before, F0)), abs(cents(after, F0 * 2 ** (-5 / 12)))
    ok = e1 <= 1 and e2 <= 1
    allok = allok and ok
    out["sounding note bends"] = {"before_hz": before, "after_hz": after, "error_before_cents": e1, "error_after_cents": e2, "pass": bool(ok)}
    print(f"sounding note bends: {before:.2f} Hz then {after:.2f} Hz, errors {e1:.3f} and {e2:.3f} cents  {'ok' if ok else 'FAIL'}")
print("PITCH TEST:", "PASS" if allok else "FAIL")
save("result_pitch", {"pass": allok, "cases": out})

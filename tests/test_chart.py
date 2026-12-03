"""Chart recorder test. The spectrogram button renders the patch offline and draws it. Three things are checked.
1. The analysis: gated sines of known pitch, level and timing are read back at the right band, amplitude and column,
   through both the full-rate and the quarter-rate path; a tone that would alias into a band is kept out of it.
2. The audio: the chart's own render of Classic is the same signal as the test harness's render of the same patch.
3. The picture: at moments taken from the exact schedule, the paper is blank before the first note, dark where both
   voices strike together, and carries the right voice's ink where one voice sounds alone.
Each part also feeds its check something wrong, which must be rejected."""
from fractions import Fraction as F

import numpy as np
from common import session, run, load, db, save

out, ok = {}, True


def note(msg, good):
    global ok
    ok = ok and bool(good)
    print(f"  {msg}  {'ok' if good else 'FAIL'}")
    return bool(good)


with session() as page:
    # 1. analysis
    SR, PPS, NB, AMP = 16000, 100, 96, 0.2
    spec = {"sr": SR, "dur": 3.0, "fLo": 200, "fHi": 4000, "nb": NB, "pps": PPS, "tones": [
        {"f": 3560, "a": AMP, "t0": 0.2, "t1": 0.6},      # at a quarter of the rate this would fold onto 440 Hz
        {"f": 440, "a": AMP, "t0": 1.0, "t1": 1.5},
        {"f": 2500, "a": AMP / 2, "t0": 2.0, "t1": 2.05}]}
    r = run(page, "cq", spec)
    fr, low = np.array(r["freqs"]), np.array(r["low"])
    M = np.array(r["mags"]).reshape(r["cols"], NB)
    col = lambda t: int(t * PPS)
    step = float(fr[1] / fr[0])

    def read_tone(f, t, sel):
        k = int(np.argmax(np.where(sel, M[col(t)], 0)))
        return k, float(fr[k]), db(M[col(t), k])

    def tone_ok(f_expect, k, f_found, level, level_expect):
        return abs(np.log(f_found / f_expect)) <= np.log(step) * 0.51 and abs(level - level_expect) <= 0.6

    k1, f1, l1 = read_tone(440, 1.25, low)
    a = note(f"440 Hz at -14.0 dBFS, quarter-rate path: read at {f1:.1f} Hz, {l1:.2f} dBFS", tone_ok(440, k1, f1, l1, db(AMP)))
    on = (int(np.argmax(M[:, k1] >= AMP / 2)) + 0.5) / PPS
    b = note(f"its onset at 1.000 s: half amplitude at {on:.3f} s", abs(on - 1.0) <= 0.010)
    k2, f2, l2 = read_tone(2500, 2.025, ~low)
    c = note(f"2500 Hz, 50 ms long, at -20.0 dBFS, full-rate path: read at {f2:.1f} Hz, {l2:.2f} dBFS", tone_ok(2500, k2, f2, l2, db(AMP / 2)))
    al = db(M[col(0.4), k1]) - db(AMP)
    d = note(f"3560 Hz, which would alias onto 440 Hz: {al:.1f} dB in the 440 Hz band (limit -40)", al <= -40)
    kn = int(np.argmin(np.abs(np.log(fr / (440 * 2 ** (2 / 12))))))
    lk = db(M[col(1.25), kn]) - db(AMP)
    e = note(f"the band two semitones above a sounding note: {lk:.1f} dB (limit -18)", lk <= -18)
    rej = not tone_ok(466.16, k1, f1, l1, db(AMP))
    f = note(f"the same reading checked against a note one semitone higher: {'rejected' if rej else 'NOT rejected'}", rej)
    out["analysis"] = {"f440_hz": f1, "f440_dbfs": l1, "onset_s": on, "f2500_hz": f2, "f2500_dbfs": l2, "alias_db": al, "neighbour_db": lk, "rejects_wrong_pitch": rej, "pass": all((a, b, c, d, e, f))}

    # 3 needs points from the exact schedule of Classic: voice 1 every D, voice 2 every D/(1 + D/20), both from 0.1 s
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")
    P = presets["classic"]
    iv = [0, 2, 4, 7, 9]
    midi = [P["root"] + 12 * (dg // 5) + iv[dg % 5] for dg in P["pattern"]]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    D = F(30, P["tempo"])
    x2 = D / (1 + D / P["voices"][1]["drift"])
    on1 = [(float(F(1, 10) + k * D), midi[k % 8]) for k in range(1000)]
    on2 = [(float(F(1, 10) + k * x2), midi[k % 8]) for k in range(1000)]

    def alone(mine, other):
        """A note of one voice with no note of the same pitch from the other voice for 0.6 s before it or 60 ms after.
        A Classic note falls 66 dB in 0.85 s and the chart shows 46 dB, so after 0.6 s an older note has left the paper.
        Around 90 s the voices are four and a half notes apart, which is the only kind of place such notes exist."""
        for t, m in mine:
            if 88 < t < 92 and not any(m == mo and -0.6 < to - t < 0.06 for to, mo in other):
                return t, m
        raise SystemExit("no isolated note found")

    t1, m1 = alone(on1, on2)
    t2, m2 = alone(on2, on1)
    pts = [[0.04, hz(midi[0])], [0.13, hz(midi[0])], [t1 + 0.03, hz(m1)], [t2 + 0.03, hz(m2)]]
    r = run(page, "chart", {"name": "ch", "preset": "classic", "points": pts})
    plan, CH = r["plan"], r["chart"]

    # 2. audio: the chart's render against the harness's render of the same patch, same rate, same length
    run(page, "render", {"name": "chref", "preset": "classic", "dur": plan["dur"], "sr": plan["sr"], "taps": "voices"})
    res = {}
    for i in (0, 1):
        ref, new = load(f"chref_{i}").astype(np.float64), load(f"ch_{i}").astype(np.float64)
        n = min(len(ref), len(new))
        res[i] = db(np.max(np.abs(new[:n] - ref[:n])) / np.max(np.abs(ref)))
    g1 = note(f"chart audio against the harness render, {plan['dur']:.0f} s at {plan['sr']} Hz: residual {res[0]:.1f} and {res[1]:.1f} dB (limit -100)", max(res.values()) <= -100)
    ref, new = load("chref_0").astype(np.float64), load("ch_1").astype(np.float64)
    n = min(len(ref), len(new))
    cross = db(np.max(np.abs(new[:n] - ref[:n])) / np.max(np.abs(ref)))
    g2 = note(f"voice 2 compared with voice 1 instead: residual {cross:.1f} dB -> {'rejected' if cross > -100 else 'NOT rejected'}", cross > -100)
    out["audio"] = {"residual_db": res, "wrong_voice_residual_db": cross, "pass": g1 and g2}

    # 3. picture
    cols = round(CH["pps"] * CH["rowSec"])
    want = [CH["ml"] + cols + CH["mr"], CH["head"] + plan["rows"] * (CH["rowH"] + CH["gap"]) + CH["foot"]]
    h1 = note(f"picture is {r['size'][0]} x {r['size'][1]} for {plan['rows']} rows of {CH['rowSec']} s; unison forecast {plan['unison']:.2f} s", r["size"] == want and r["geo"] == want and abs(plan["unison"] - 160.1) < 0.3)
    blank, both, v1, v2 = r["px"]
    paper = r["paper"]
    h2 = note(f"40 ms in, before the first note: {blank} against paper {paper}", blank == paper)
    h3 = note(f"30 ms into the first note, both voices together: {both}", sum(both) < 0.5 * sum(paper))
    orange = lambda p: p[0] - p[2] > 25 and sum(p) < 0.9 * sum(paper)
    teal = lambda p: p[2] - p[0] > 25 and sum(p) < 0.9 * sum(paper)
    h4 = note(f"voice 1 alone at {t1:.3f} s: {v1} reads as orange ink", orange(v1))
    h5 = note(f"voice 2 alone at {t2:.3f} s: {v2} reads as teal ink", teal(v2))
    rej = not teal(v1) and not orange(v2)
    h6 = note(f"the same two pixels tested as the other voice: {'rejected' if rej else 'NOT rejected'}", rej)
    out["picture"] = {"size": r["size"], "blank": blank, "unison": both, "voice1": v1, "voice2": v2, "rejects_swapped_voices": rej, "pass": all((h1, h2, h3, h4, h5, h6))}

print("CHART TEST:", "PASS" if ok else "FAIL")
save("result_chart", {"pass": bool(ok), **out})

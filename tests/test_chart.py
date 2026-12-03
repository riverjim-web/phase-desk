"""Chart recorder test. The spectrogram button renders the patch offline and draws it. Three things are checked.
1. The analysis: gated sines of known pitch, level and timing are read back at the right band, amplitude and column,
   through each of its three paths (full rate, a quarter, a sixteenth); tones that would alias into a band at the
   lower rates are kept out of it.
2. The audio: the chart's own render of Classic is the same signal as the test harness's render of the same patch.
3. The picture, in both views: at moments taken from the exact schedule, the paper is blank before the first note,
   dark where both voices strike together, and carries the right voice's ink where one voice sounds alone.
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
    spec = {"sr": SR, "dur": 4.0, "fLo": 150, "fHi": 4000, "nb": NB, "pps": PPS, "tones": [
        {"f": 3560, "a": AMP, "t0": 0.2, "t1": 0.6},      # at a quarter of the rate this would fold onto 440 Hz
        {"f": 780, "a": AMP, "t0": 0.2, "t1": 0.6},       # at a sixteenth of the rate this would fold onto 220 Hz
        {"f": 440, "a": AMP, "t0": 1.0, "t1": 1.5},
        {"f": 220, "a": AMP, "t0": 2.0, "t1": 2.6},
        {"f": 2500, "a": AMP / 2, "t0": 3.0, "t1": 3.05}]}
    r = run(page, "cq", spec)
    fr, tier = np.array(r["freqs"]), np.array(r["tier"])
    M = np.array(r["mags"]).reshape(r["cols"], NB)
    col = lambda t: int(t * PPS)
    step = float(fr[1] / fr[0])
    PATH = {0: "full rate", 1: "a quarter of the rate", 2: "a sixteenth of the rate"}

    def read_tone(t, near):
        sel = np.abs(np.log(fr / near)) < np.log(1.5)
        k = int(np.argmax(np.where(sel, M[col(t)], 0)))
        return k, float(fr[k]), db(M[col(t), k])

    def tone_ok(f_expect, f_found, level, level_expect):
        return abs(np.log(f_found / f_expect)) <= np.log(step) * 0.51 and abs(level - level_expect) <= 0.6

    res, good = {}, []
    for f_t, t_mid, t_on, lvl, want_tier in ((440, 1.25, 1.0, AMP, 1), (220, 2.3, 2.0, AMP, 2), (2500, 3.025, None, AMP / 2, 0)):
        k, f_found, level = read_tone(t_mid, f_t)
        g = note(f"{f_t} Hz at {db(lvl):.1f} dBFS, read at {PATH[int(tier[k])]}: {f_found:.1f} Hz, {level:.2f} dBFS",
                 tone_ok(f_t, f_found, level, db(lvl)) and int(tier[k]) == want_tier)
        good.append(g)
        res[f_t] = {"hz": f_found, "dbfs": level, "tier": int(tier[k]), "k": k}
        if t_on is not None:
            on = (int(np.argmax(M[:, k] >= lvl / 2)) + 0.5) / PPS
            good.append(note(f"its onset at {t_on:.3f} s: half amplitude at {on:.3f} s", abs(on - t_on) <= 0.010))
            res[f_t]["onset_s"] = on
    for f_alias, f_band in ((3560, 440), (780, 220)):
        al = db(M[col(0.4), res[f_band]["k"]]) - db(AMP)
        good.append(note(f"{f_alias} Hz, which would alias onto {f_band} Hz: {al:.1f} dB in the {f_band} Hz band (limit -40)", al <= -40))
        res[f"alias_{f_alias}_db"] = al
    # the first band a full two semitones up, not the nearest one: the nearest can sit a third of a semitone closer, where a
    # window 17 cycles long is still on its skirt, so which band the grid happens to offer would decide the reading
    kn = int(np.argmax(fr >= 440 * 2 ** (2 / 12)))
    lk = db(M[col(1.25), kn]) - db(AMP)
    good.append(note(f"the first band two semitones or more above a sounding note ({fr[kn]:.1f} Hz): {lk:.1f} dB (limit -18)", lk <= -18))
    rej = not tone_ok(466.16, res[440]["hz"], res[440]["dbfs"], db(AMP))
    good.append(note(f"the 440 Hz reading checked against a note one semitone higher: {'rejected' if rej else 'NOT rejected'}", rej))
    out["analysis"] = {"tones": {str(k): v for k, v in res.items()}, "neighbour_db": lk, "rejects_wrong_pitch": rej, "pass": all(good)}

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
        Around 88 s the voices are almost four and a half notes apart, which is the only kind of place such notes exist."""
        for t, m in mine:
            if 86 < t < 89.5 and not any(m == mo and -0.6 < to - t < 0.06 for to, mo in other):
                return t, m
        raise SystemExit("no isolated note found")

    t1, m1 = alone(on1, on2)
    t2, m2 = alone(on2, on1)
    pts = [[0.04, hz(midi[0])], [0.13, hz(midi[0])], [t1 + 0.03, hz(m1)], [t2 + 0.03, hz(m2)]]
    orange = lambda p: p[0] - p[2] > 25 and sum(p) < 0.9 * sum(paper)
    teal = lambda p: p[2] - p[0] > 25 and sum(p) < 0.9 * sum(paper)
    out["picture"] = {}
    shots = {}
    for view, rows_want, uni_want in (("close", 9, None), ("long", 14, 160.1)):
        r = run(page, "chart", {"name": "ch_" + view, "preset": "classic", "view": view, "points": pts})
        plan, CH, paper = r["plan"], r["chart"], r["paper"]
        shots[view] = plan
        z = CH["z"]
        want = [(CH["ml"] + CH["pps"] * CH["rowSec"] / z + CH["mr"]) * z, (CH["head"] + plan["rows"] * (CH["rowH"] / z + CH["gap"]) + CH["foot"]) * z]
        uni_ok = plan["unison"] is None if uni_want is None else abs(plan["unison"] - uni_want) < 0.3
        uni = "none in sight" if plan["unison"] is None else f"{plan['unison']:.2f} s"
        h = [note(f"{view}: picture is {r['size'][0]} x {r['size'][1]}, {plan['rows']} rows of {CH['rowSec']} s at {CH['pps']} px/s; next unison {uni}",
                  r["size"] == want and r["geo"] == want and plan["rows"] == rows_want and uni_ok)]
        blank, both, v1, v2 = r["px"]
        h.append(note(f"{view}: 40 ms in, before the first note: {blank} against paper {paper}", blank == paper))
        h.append(note(f"{view}: 30 ms into the first note, both voices together: {both}", sum(both) < 0.5 * sum(paper)))
        h.append(note(f"{view}: voice 1 alone at {t1:.3f} s: {v1} reads as orange ink", orange(v1)))
        h.append(note(f"{view}: voice 2 alone at {t2:.3f} s: {v2} reads as teal ink", teal(v2)))
        rej = not teal(v1) and not orange(v2)
        h.append(note(f"{view}: the same two pixels tested as the other voice: {'rejected' if rej else 'NOT rejected'}", rej))
        out["picture"][view] = {"size": r["size"], "rows": plan["rows"], "blank": blank, "unison": both, "voice1": v1, "voice2": v2, "rejects_swapped_voices": rej, "pass": all(h)}

    # 2. audio: the chart's render against the harness's render of the same patch, same rate, same length
    plan = shots["long"]
    run(page, "render", {"name": "chref", "preset": "classic", "dur": plan["dur"], "sr": plan["sr"], "taps": "voices"})
    res = {}
    for i in (0, 1):
        ref, new = load(f"chref_{i}").astype(np.float64), load(f"ch_long_{i}").astype(np.float64)
        n = min(len(ref), len(new))
        res[i] = db(np.max(np.abs(new[:n] - ref[:n])) / np.max(np.abs(ref)))
    g1 = note(f"chart audio against the harness render, {plan['dur']:.0f} s at {plan['sr']} Hz: residual {res[0]:.1f} and {res[1]:.1f} dB (limit -100)", max(res.values()) <= -100)
    ref, new = load("chref_0").astype(np.float64), load("ch_long_1").astype(np.float64)
    n = min(len(ref), len(new))
    cross = db(np.max(np.abs(new[:n] - ref[:n])) / np.max(np.abs(ref)))
    g2 = note(f"voice 2 compared with voice 1 instead: residual {cross:.1f} dB -> {'rejected' if cross > -100 else 'NOT rejected'}", cross > -100)
    out["audio"] = {"residual_db": res, "wrong_voice_residual_db": cross, "pass": g1 and g2}

print("CHART TEST:", "PASS" if ok else "FAIL")
save("result_chart", {"pass": bool(ok), **out})

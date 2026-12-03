"""Breathe test. With Breathe up, the scheduler places notes through a warp from score time to clock time.
This file rebuilds that warp on its own: score onsets and leads in exact fractions from the phasing formulas,
then the warp in floats, stepped from onset to onset. Onsets read from the audio and the engine's log are
compared with it.
Pass: every onset within 1 ms; the pulse is D/(1-amount) at unison and D when the voices are far apart; the
unison forecast lands on the warped unison; a reference built with the wrong amount is rejected; switching
Breathe on and off mid-run loses no notes and keeps every interval inside the range the knob allows."""
import math
from fractions import Fraction as F

import numpy as np
from common import session, run, load, save

SR = 22050
T0 = 0.1
EPS = F(1, 10**9)
W, TC = 2.0, 1.5        # as in engine.js: BREATH_W, BREATH_TC

SHORT = [{"path": f"voices.{i}.{k}", "val": v} for i in range(4) for k, v in (("decay", 0.04), ("strike", "none"))]
SHORT.append({"path": "result.mute", "val": True})


def score_events(D, drift, mode, hold_notes, smax):
    """One voice: (score onset, lead held while waiting for that onset), exact."""
    out, s, k = [], F(0), 0
    if not drift:
        while s < smax:
            out.append((s, F(0)))
            s += D
        return out
    r = D / F(drift)
    g = r / (1 + r)
    if mode == "gradual":
        x = D / (1 + r)
        while s < smax:
            out.append((s, k * g))
            s += x
            k += 1
        return out
    m = math.ceil((1 - EPS) / g)
    cyc = [(D, F(0))] * hold_notes + [(D * (1 - g), j * g) for j in range(m - 1)] + [(D * (m - 1) * g, (m - 1) * g)]
    while s < smax:
        dx, dl = cyc[k % len(cyc)]
        out.append((s, k // len(cyc) + dl))
        s += dx
        k += 1
    return out


def period(pat):
    n = len(pat)
    for d in range(1, n):
        if n % d == 0 and all(pat[k] == pat[(k + d) % n] for k in range(n)):
            return d
    return n


def closeness(leads, Ne):
    n = len(leads)
    if n < 2:
        return 0.0
    w = min(W, Ne / 2)
    tot = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            d = (leads[j] - leads[i]) % Ne
            d = min(d, Ne - d)
            if d < w:
                tot += 0.5 * (1 + math.cos(math.pi * d / w))
    return tot / (n * (n - 1) / 2)


def reference(P, amt, smax):
    """Clock onsets per voice, and the warp as (score, clock, stretch) knots."""
    D = F(30) / F(P["tempo"])
    Ne = period(P["pattern"])
    ids = [i for i in range(4) if P["voices"][i]["on"]]
    ev = {i: score_events(D, P["voices"][i]["drift"], P["mode"], P["holdRounds"] * len(P["pattern"]), smax) for i in ids}
    merged = sorted((s, i, k) for i in ids for k, (s, _) in enumerate(ev[i]))
    ptr = {i: 0 for i in ids}
    lead = lambda: [float(ev[i][min(ptr[i], len(ev[i]) - 1)][1]) for i in ids]
    c = closeness(lead(), Ne)
    bs, bt, bm = 0.0, T0, 1 / (1 - amt * c)
    times, knots = {i: [] for i in ids}, [(0.0, T0, bm)]
    for s, i, k in merged:
        ds = float(s) - bs
        if ds > 0:
            bt += ds * bm
            bs = float(s)
            c += (closeness(lead(), Ne) - c) * (1 - math.exp(-ds / TC))
            bm = 1 / (1 - amt * c)
            knots.append((bs, bt, bm))
        times[i].append(bt)
        ptr[i] += 1
    return {i: np.array(v) for i, v in times.items()}, np.array(knots), float(D)


def audio_onsets(x):
    nz = np.flatnonzero(np.abs(x) > 1e-7)
    if len(nz) == 0:
        return np.array([])
    starts = np.concatenate(([0], np.flatnonzero(np.diff(nz) > int(0.010 * SR)) + 1))
    return nz[starts] / SR


def compare(name, spec, ref, dur):
    """Engine log and audio against a reference schedule. Returns per-voice worst errors."""
    P, rep, ok_all = spec["patch"], {}, True
    log = np.array(spec["_info"]["log"], dtype=np.float64)
    for i, ex in ref.items():
        lg = log[log[:, 0] == i]
        n = min(len(lg), len(ex))
        d_log = float(np.max(np.abs(lg[:n, 1] - ex[:n])))
        pat = P["pattern"]
        sounding = np.array([ex[k] for k in range(n) if pat[k % len(pat)] is not None and ex[k] < dur - 0.2])
        au = audio_onsets(load(f"{spec['name']}_{i}"))
        au = au[au < dur - 0.2]
        count_ok = len(au) == len(sounding)
        d_au = float(np.max(np.abs(au - sounding))) if count_ok else float("nan")
        ok = d_log <= 1e-3 and count_ok and d_au <= 1e-3
        ok_all = ok_all and ok
        rep[i] = {"onsets": int(len(sounding)), "audio_onsets": int(len(au)), "max_err_log_ms": d_log * 1e3, "max_err_audio_ms": d_au * 1e3, "pass": bool(ok)}
        if name:
            print(f"  {name} voice {i + 1}: {len(sounding)} sounding onsets, audio found {len(au)}, "
                  f"max error vs reference: log {d_log * 1e6:.3f} us, audio {d_au * 1e3:.4f} ms  {'ok' if ok else 'FAIL'}")
    return rep, ok_all


results = {}
with session() as page:
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")

    # B1: Classic breathing 30 percent. Unison returns after 8 x 20 = 160 s of score time, later on the clock.
    DUR1, A1 = 300, 0.3
    p1 = dict(presets["classic"], breathe=A1)
    PRED = 4000
    s1 = {"name": "b1", "patch": p1, "dur": DUR1, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT,
          "events": [{"tick": PRED, "op": "predict", "val": 400}]}
    s1["_info"] = run(page, "render", {k: v for k, v in s1.items() if k != "_info"})
    ref1, knots, D = reference(p1, A1, DUR1 + 5)
    rep, ok = compare("B1 classic, breathe 30%", s1, ref1, DUR1)
    r1 = {"voices": rep, "pass": ok}

    # the pulse: slowest at unison, untouched when the voices are four notes apart
    iv = np.diff(ref1[0])
    lg = np.array(s1["_info"]["log"]); a = lg[lg[:, 0] == 0][:, 1]; eiv = np.diff(a)
    k_far = int(np.argmin(np.abs(knots[:, 0] - 80.0)))
    t_far, t_uni = knots[k_far, 1], float(np.interp(160.0, knots[:, 0], knots[:, 1]))
    e_first, e_far = eiv[0], eiv[int(np.argmin(np.abs(a - t_far)))]
    e_uni = eiv[int(np.argmin(np.abs(a - t_uni)))]
    pulse_ok = abs(e_first - D / (1 - A1)) < 1e-6 and abs(e_far - D) < 1e-6 and abs(e_uni / (D / (1 - A1)) - 1) < 0.02 and float(np.max(eiv)) <= D / (1 - A1) + 1e-9 and float(np.min(eiv)) >= D - 1e-9
    print(f"  pulse of voice 1: first interval {e_first * 1e3:.3f} ms (D/(1-a) = {D / (1 - A1) * 1e3:.3f}), four notes apart {e_far * 1e3:.3f} ms (D = {D * 1e3:.3f}), "
          f"at the returning unison {e_uni * 1e3:.3f} ms  {'ok' if pulse_ok else 'FAIL'}")
    r1["pulse"] = {"first_ms": e_first * 1e3, "far_ms": e_far * 1e3, "unison_ms": e_uni * 1e3, "pass": bool(pulse_ok)}

    # the forecast, asked at 100 s, against the warped unison
    pred = s1["_info"]["preds"][str(PRED)]
    pred_ok = pred is not None and abs(pred["mid"] - t_uni) <= D / (1 - A1) and pred["start"] <= t_uni
    print(f"  forecast at {PRED * 0.025:.0f} s: window opens {pred['start']:.3f} s, centre {pred['mid']:.3f} s; warped unison {t_uni:.3f} s (unwarped it would be {T0 + 160:.1f})  {'ok' if pred_ok else 'FAIL'}")
    r1["forecast"] = {"forecast": pred, "warped_unison_s": t_uni, "pass": bool(pred_ok)}

    # can this fail? the same audio against a reference breathing 29 percent
    wrong, _, _ = reference(p1, 0.29, DUR1 + 5)
    _, wrong_ok = compare("", s1, wrong, DUR1)
    print(f"  reference built with 29% instead of 30%: {'NOT rejected' if wrong_ok else 'rejected'}")
    r1["rejects_wrong_amount"] = bool(not wrong_ok)
    r1["pass"] = bool(ok and pulse_ok and pred_ok and not wrong_ok)
    results["B1 classic, breathe 30%"] = r1

    # B2: three voices, step and hold, twelve steps with rests, breathing at the limit
    DUR2, A2 = 200, 0.5
    p2 = presets["stair"]
    p2["tempo"] = 132
    p2["voices"][2]["drift"] = 30
    p2["breathe"] = A2
    s2 = {"name": "b2", "patch": p2, "dur": DUR2, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT}
    s2["_info"] = run(page, "render", {k: v for k, v in s2.items() if k != "_info"})
    ref2, _, _ = reference(p2, A2, DUR2 + 5)
    rep, ok = compare("B2 step and hold, breathe 50%", s2, ref2, DUR2)
    results["B2 3 voices, step and hold, breathe 50%"] = {"voices": rep, "pass": ok}

    # B3: Classic, Breathe turned up at 20 s and back to zero at 120 s. No closed form here: the audio must match the
    # engine's log, the voices must lose no notes, and every interval must stay inside what the knob allows.
    DUR3, A3 = 180, 0.4
    p3 = dict(presets["classic"])
    ev = [{"tick": 800 + k, "path": "breathe", "val": round(A3 * (k + 1) / 40, 2)} for k in range(40)] + [{"tick": 4800, "path": "breathe", "val": 0}]
    s3 = {"name": "b3", "patch": p3, "dur": DUR3, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT, "events": ev}
    info = run(page, "render", s3)
    lg = np.array(info["log"])
    ok3, rep3 = True, {}
    for i in (0, 1):
        a = lg[lg[:, 0] == i]
        t, idx = a[:, 1], a[:, 2]
        d = np.diff(t)
        base = D if i == 0 else D / (1 + D / 20)
        au = audio_onsets(load(f"b3_{i}")); au = au[au < DUR3 - 0.2]
        tt = t[t < DUR3 - 0.2]
        same = len(au) == len(tt)
        err = float(np.max(np.abs(au - tt))) if same else float("nan")
        seq = bool(np.all(np.diff(idx) == 1))
        bounds = float(np.min(d)) >= base - 1e-9 and float(np.max(d)) <= base / (1 - A3) + 1e-9
        tail = bool(np.all(np.abs(d[t[:-1] > 125] - base) < 1e-9))
        good = same and err <= 1e-3 and seq and bounds and tail
        ok3 = ok3 and good
        rep3[i] = {"onsets": int(len(tt)), "audio_onsets": int(len(au)), "max_err_audio_ms": err * 1e3, "no_note_lost": seq, "intervals_in_range": bool(bounds), "plain_after_off": tail, "pass": bool(good)}
        print(f"  B3 on and off, voice {i + 1}: {len(tt)} onsets, audio found {len(au)}, audio vs log {err * 1e3:.4f} ms, no note lost {seq}, "
              f"intervals {np.min(d) * 1e3:.3f} to {np.max(d) * 1e3:.3f} ms in range {bounds}, plain tempo after off {tail}  {'ok' if good else 'FAIL'}")
    results["B3 breathe turned up at 20 s, off at 120 s"] = {"voices": rep3, "pass": ok3}

allok = all(r["pass"] for r in results.values())
print("BREATHE TEST:", "PASS" if allok else "FAIL")
save("result_breathe", {"pass": allok, "patches": results})

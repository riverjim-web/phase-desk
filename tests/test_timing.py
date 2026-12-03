"""Timing test. Each voice is rendered alone for 5 minutes with very short notes, onsets are read off the audio
(first non-silent sample after silence), and compared with a schedule computed here in exact rational arithmetic
from the phasing formulas. The engine's own onset log is compared too.
Pass: every onset within 1 ms; after a pattern-length change, unison lands where predicted."""
import math
from fractions import Fraction as F

import numpy as np
from common import session, run, load, save

SR = 22050
DUR = 300
LOOK = F(3, 20)
T0 = F(1, 10)
EPS = F(1, 10**9)

SHORT = [{"path": f"voices.{i}.{k}", "val": v} for i in range(4) for k, v in (("decay", 0.04), ("strike", "none"))]
SHORT.append({"path": "result.mute", "val": True})


def exact_onsets(tempo, drift, mode, hold_notes, tmax, D=None):
    """Closed-form onset times for one voice, as exact fractions."""
    D = D or F(30, tempo)
    out = []
    if not drift:
        k = 0
        while T0 + k * D < tmax:
            out.append(T0 + k * D)
            k += 1
        return out
    p = F(drift)
    r = D / p
    g = r / (1 + r)                       # notes gained per note played
    if mode == "gradual":
        x = D / (1 + r)
        k = 0
        while T0 + k * x < tmax:
            out.append(T0 + k * x)
            k += 1
        return out
    # step and hold: hold H notes on the grid, then m notes that together gain exactly one note
    m = math.ceil((1 - EPS) / g)
    cycle = [D] * hold_notes + [D * (1 - g)] * (m - 1) + [D * (m - 1) * g]
    t, i = T0, 0
    while t < tmax:
        out.append(t)
        t += cycle[i % len(cycle)]
        i += 1
    return out


def audio_onsets(x):
    nz = np.flatnonzero(np.abs(x) > 1e-7)
    if len(nz) == 0:
        return np.array([])
    starts = np.concatenate(([0], np.flatnonzero(np.diff(nz) > int(0.010 * SR)) + 1))
    return nz[starts] / SR


def check(name, spec, pattern_of):
    with session() as page:
        info = run(page, "render", spec)
    P = spec["patch"]
    tempo, mode = P["tempo"], P["mode"]
    report = {"voices": {}, "pass": True}
    log = np.array(info["log"], dtype=np.float64)
    for i in range(4):
        if not P["voices"][i]["on"]:
            continue
        n0 = len(P["pattern"])
        Dv = F(30 / (tempo * 2 ** (P["varispeed"] / 12))) if P.get("varispeed") else None   # varispeed: note length divided by the speed ratio
        ex = exact_onsets(tempo, P["voices"][i]["drift"], mode, P["holdRounds"] * n0, F(DUR) + 1, Dv)
        exf = np.array([float(t) for t in ex])
        # 1. engine log against the exact schedule
        lg = log[log[:, 0] == i]
        n = min(len(lg), len(exf))
        d_log = float(np.max(np.abs(lg[:n, 1] - exf[:n])))
        # 2. steps and rests are what the pattern says at that moment
        steps_ok = True
        sounding = []
        for k in range(n):
            pat = pattern_of(ex[k], info)
            st = k % len(pat)
            if int(lg[k, 3]) != st or (pat[st] is None) != (lg[k, 4] < 0):
                steps_ok = False
            if pat[st] is not None and exf[k] < DUR - 0.2:
                sounding.append(exf[k])
        sounding = np.array(sounding)
        # 3. onsets read from the audio against the exact schedule
        au = audio_onsets(load(f"{spec['name']}_{i}"))
        au = au[au < DUR - 0.2]
        count_ok = len(au) == len(sounding)
        d_au = float(np.max(np.abs(au - sounding))) if count_ok else float("nan")
        ok = d_log <= 1e-3 and steps_ok and count_ok and d_au <= 1e-3
        report["voices"][i] = {"onsets": int(len(sounding)), "audio_onsets": int(len(au)), "max_err_log_ms": d_log * 1e3,
                               "max_err_audio_ms": d_au * 1e3, "steps_ok": steps_ok, "pass": bool(ok)}
        report["pass"] = report["pass"] and bool(ok)
        print(f"  {name} voice {i + 1}: {len(sounding)} sounding onsets, audio found {len(au)}, "
              f"max error vs exact: log {d_log * 1e6:.3f} us, audio {d_au * 1e3:.4f} ms  {'ok' if ok else 'FAIL'}")
    report["info"] = {k: info[k] for k in ("nows", "preds", "maxOsc", "ms")}
    return report, info


results = {}

# P1: the Classic preset
from_js = None
with session() as page:
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")

p1 = presets["classic"]
r1, _ = check("P1 classic", {"name": "t1", "patch": p1, "dur": DUR, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT},
              lambda t, info: p1["pattern"])
results["P1 classic, 2 voices, gradual"] = r1

# P2: three voices, step and hold, twelve steps with rests; drift 30 s makes one step an exact whole number of notes
p2 = presets["stair"]
p2["tempo"] = 132
p2["voices"][2]["drift"] = 30
r2, _ = check("P2 step", {"name": "t2", "patch": p2, "dur": DUR, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT},
              lambda t, info: p2["pattern"])
results["P2 3 voices, step and hold, 12 steps"] = r2

# P3: four voices, gradual, with the pattern cut from 8 steps to 6 mid-run
p3 = presets["engine"]
p3["tempo"] = 176
p3["pattern"] = [0, 4, 2, None, 5, 3, 6, 1]
for i, d in enumerate([0, 8, 16, 32]):
    p3["voices"][i]["drift"] = d
    p3["voices"][i]["oct"] = 0
CH = 3892
spec3 = {"name": "t3", "patch": p3, "dur": DUR, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT,
         "events": [{"tick": CH, "path": "length", "val": 6}, {"tick": CH, "op": "predict", "val": 400}]}
pat8, pat6 = p3["pattern"], p3["pattern"][:6]


def pat3(t, info):
    switch = F(info["nows"][str(CH)][0]).limit_denominator(10**9) + LOOK
    return pat6 if t >= switch else pat8


r3, info3 = check("P3 length change", spec3, pat3)

# unison after the change: with 6 steps and drifts of 8, 16 and 32 s per note, every lead is a multiple of 6 at 6 x 32 = 192 s
D = F(30, 176)
TU = T0 + 192
pred = info3["preds"][str(CH)]
ex = [exact_onsets(176, d, "gradual", 0, F(DUR)) for d in (0, 8, 16, 32)]
ka = min(range(len(ex[0])), key=lambda k: abs(ex[0][k] - TU))
ta = ex[0][ka]
u_ok = True
detail = []
for i, d in enumerate((8, 16, 32), start=1):
    kb = min(range(len(ex[i])), key=lambda k: abs(ex[i][k] - ta))
    off = abs(ex[i][kb] - ta)
    inc = D * (D / d) / (1 + D / d)       # how far this voice slides per note
    same = (kb - ka) % 6 == 0
    au = audio_onsets(load(f"t3_{i}"))
    au0 = audio_onsets(load("t3_0"))
    a_ref = au0[np.argmin(np.abs(au0 - float(TU)))]
    a_off = float(np.min(np.abs(au - a_ref)))
    good = off <= inc and same and a_off <= float(inc) + 1e-4
    u_ok = u_ok and good
    detail.append({"voice": i + 1, "exact_offset_ms": float(off) * 1e3, "audio_offset_ms": a_off * 1e3, "slide_per_note_ms": float(inc) * 1e3, "same_step": same})
    print(f"  unison at {float(TU):.1f} s, voice {i + 1}: exact offset {float(off) * 1e3:.3f} ms, audio offset {a_off * 1e3:.3f} ms, "
          f"limit {float(inc) * 1e3:.3f} ms, same step {same}  {'ok' if good else 'FAIL'}")
pred_ok = pred is not None and abs(pred["mid"] - float(TU)) <= float(D) and pred["start"] <= float(TU)
print(f"  engine forecast after the change: window opens {pred['start']:.3f} s, centre {pred['mid']:.3f} s; closed form {float(TU):.3f} s  {'ok' if pred_ok else 'FAIL'}")
r3["unison"] = {"closed_form_s": float(TU), "forecast": pred, "voices": detail, "pass": bool(u_ok and pred_ok)}
r3["pass"] = r3["pass"] and bool(u_ok and pred_ok)
results["P3 4 voices, gradual, 8 to 6 steps at 97.3 s"] = r3

# P4: Classic on a tape running five semitones slow, with tape pitch on
p4 = presets["classic"]
p4 = dict(p4, varispeed=-5, tape=True)
r4, _ = check("P4 varispeed", {"name": "t4", "patch": p4, "dur": DUR, "sr": SR, "taps": "voices", "log": True, "overrides": SHORT},
              lambda t, info: p4["pattern"])
results["P4 classic at varispeed -5 st, tape on"] = r4

allok = all(r["pass"] for r in results.values())
print("TIMING TEST:", "PASS" if allok else "FAIL")
save("result_timing", {"pass": allok, "patches": results})

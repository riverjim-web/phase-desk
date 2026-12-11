"""The long loop: two tape decks and the tape between them (src/loop.js, and the engine's side chain).

 L1 off      With the loop off, an engine has none of it: no nodes exist, for every preset that leaves it off.
 L2 loss     One pass through the tape, measured with a click put straight onto its input: the response against the two
             textbook formulas (gap and spacing, by wavelength) and the low roll-off, at all three speeds, worked here
             from the constants alone. 3 dB down at 10, 20 kHz for 3¾ and 7½ inches a second, and at 30 Hz.
 L3 level    A tone at the tape's stated top level comes back with 3 % third harmonic; a quiet tone comes back unchanged.
 L4 time     The click comes back after exactly the loop's length, and again after each further pass.
 L5 passes   A marimba note sent round several times equals `loop_ref.py`, an independent version of the whole chain
             (residual below -60 dB), for one pass and for many; and not with the wrong tape speed or the wrong share
             coming back.
 L6 hold     With Hold on, what the voices play no longer reaches the tape: muting the voice changes nothing that comes
             back. What is on the tape stays within the tape's ceiling however long it goes round.
 L7 wipe     After Wipe nothing recorded before it comes back.
 L8 hiss     With nothing sent, what comes back is hiss at the stated level, the same every time.
 L9 moving   After the loop's length is changed the decks slide to the new distance and stop exactly there: a click sent
             afterwards comes back on time at the new length, pass after pass.
Pass lines (fixed before running): response within 0.1 dB of the formulas from 100 Hz to 16 kHz; 3 dB points within 2 %;
third harmonic 3.0 % within 0.1; return times to the sample; residuals below -60 dB; hiss within 0.5 dB.
"""
import math

import numpy as np
from common import session, run, load, save
import loop_ref as LR

SR = 48000
allok = True
out = {}


def check(name, ok, text):
    global allok
    allok = allok and bool(ok)
    print(f"{name:34s} {text}  {'ok' if ok else 'FAIL'}")
    return bool(ok)


def db(x):
    return 20 * math.log10(max(float(x), 1e-30))


def resid_db(a, b):
    n = min(len(a), len(b))
    return db(np.sqrt(np.mean((a[:n] - b[:n]) ** 2)) / max(np.sqrt(np.mean(b[:n] ** 2)), 1e-30))


with session() as page:
    info = page.evaluate("() => { const PD = window.PhaseDesk; return JSON.parse(JSON.stringify({ TAPE: PD.tape.TAPE, DEF: PD.tape.LOOP_DEF, ceil: PD.tape.tapeCeil(), presets: PD.PRESETS })); }")
    T = info["TAPE"]; presets = info["presets"]
    LAG = page.evaluate("async () => { await window.PhaseDesk.tape.loopReady; return window.PhaseDesk.tape.LOOP_LAG.frames; }")
    WANT = dict(gap=2.9e-6, spacing=0.285e-6, low=30, mol=0.5, drive=0.62879, taps=127)   # gap cited, spacing fitted to the cited response, low cited, level chosen
    ok0 = check("L0 tape constants", all(T[k] == v for k, v in WANT.items()) and T["speeds"] == {"3.75": 0.09525, "7.5": 0.1905, "15": 0.381} and T["snr"] == {"3.75": 58, "7.5": 62, "15": 64}, "gap as cited, spacing as fitted, top level and hiss as chosen")

    # ---- L1: off means absent
    absent = page.evaluate("""() => { const PD = window.PhaseDesk, bad = []; for (const k in PD.PRESETS) { if (PD.PRESETS[k].loop && PD.PRESETS[k].loop.on) continue; const ctx = new OfflineAudioContext(2, 256, 44100), eng = PD.createEngine(ctx, ctx.createGain(), { patch: PD.clone(PD.PRESETS[k]) }); if (eng.loop() !== null || eng.strips[0].loop) bad.push(k); } return bad; }""")
    out["L1"] = {"pass": check("L1 off means absent", absent == [], f"presets with the loop off that still built it: {absent}")}

    # ---- L2: one pass against the formulas
    rows = []; ok2 = True
    for speed in ("3.75", "7.5", "15"):
        r = run(page, "loopProbe", {"name": "lp", "sr": SR, "dur": 1.2, "signal": "impulse", "amp": 0.01, "at": 0.01, "loop": {"len": 1, "back": 0, "speed": float(speed), "hiss": False}})
        x = load("lp_in").astype(np.float64); y = load("lp_ret").astype(np.float64); N = len(x)
        H = np.fft.rfft(y) / np.fft.rfft(x); f = np.fft.rfftfreq(N, 1 / SR); mag = np.abs(H)
        v = T["speeds"][speed]; w0 = 2 * math.pi * f / SR
        b, a = LR.highpass(SR, T["low"], 20 * math.log10(math.sqrt(0.5))); z = np.exp(-1j * w0); hp = np.abs((b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z))
        want = LR.loss(T, f, v) * hp; m = (f >= 100) & (f <= 16000); err = np.max(np.abs(20 * np.log10(mag[m] / want[m])))
        def edge(lo, hi):
            mm = (f >= lo) & (f <= hi); k = np.flatnonzero(mm)[np.argmin(np.abs(20 * np.log10(mag[mm]) + 3.0103))]; return f[k]
        top = {"3.75": 10000.0, "7.5": 20000.0}.get(speed); e_top = edge(3000, 23000) if top else None; e_low = edge(5, 200)
        okk = err <= 0.1 and (top is None or abs(e_top / top - 1) <= 0.02) and abs(e_low / T["low"] - 1) <= 0.02
        ok2 = bool(ok2 and okk); rows.append({"speed": speed, "worst_db": float(err), "edge_hz": None if e_top is None else float(e_top), "low_hz": float(e_low), "pass": bool(okk)})
        check(f"L2 one pass at {speed} in/s", okk, f"worst {err:.3f} dB off the formulas, 100 Hz to 16 kHz; 3 dB down at {e_low:.1f} Hz" + (f" and {e_top:.0f} Hz" if top else f"; at 20 kHz {20 * math.log10(np.interp(20000, f, mag)):.2f} dB") + f"; loop {r['sec']:.4f} s")
    out["L2"] = {"rows": rows, "pass": ok2}

    # ---- L3: the top level, and a quiet tone
    def tone(amp):
        run(page, "loopProbe", {"name": "lt", "sr": SR, "dur": 1.6, "signal": "sine", "freq": 1000, "amp": amp, "at": 0.01, "len": 1.0, "loop": {"len": 1, "back": 0, "speed": 15, "hiss": False}})
        x = load("lt_in").astype(np.float64); y = load("lt_ret").astype(np.float64); d = int(round(30 / 160 * SR)); a0 = int(0.3 * SR); n = int(0.5 * SR)
        seg = y[a0 + d:a0 + d + n] * np.hanning(n); ref = x[a0:a0 + n] * np.hanning(n); t = np.arange(n) / SR
        amp_at = lambda s, fq: abs(np.sum(s * np.exp(-2j * math.pi * fq * t)))
        return amp_at(seg, 3000) / amp_at(seg, 1000), amp_at(seg, 1000) / amp_at(ref, 1000)
    hd, g_loud = tone(T["mol"]); _, g_quiet = tone(0.005)
    # what a quiet tone at 1 kHz should come back at: the loss filter's own response there (L2 holds that to the formulas; this check is about the tape being a straight line at low level)
    hk = LR.kernel(T, SR, T["speeds"]["15"]); Mk = (T["taps"] - 1) // 2; unity = float(abs(np.sum(hk * np.exp(-2j * math.pi * 1000 * (np.arange(len(hk)) - Mk) / SR))))
    ok3 = check("L3 top level", abs(hd * 100 - 3.0) <= 0.1 and abs(db(g_quiet / unity)) <= 0.01, f"a tone at {T['mol']} comes back with {hd * 100:.2f} % third harmonic (and {db(g_loud):.2f} dB quieter); a tone at 0.005 comes back {db(g_quiet / unity):+.4f} dB off what the tape's loss alone gives")
    out["L3"] = {"hd3": float(hd), "pass": ok3}

    # ---- L4: when it comes back
    r = run(page, "loopProbe", {"name": "lk", "sr": SR, "dur": 2.2, "signal": "impulse", "amp": 0.01, "at": 0.01, "loop": {"len": 2.5, "back": 0.8, "speed": 15, "hiss": False}})
    y = load("lk_ret").astype(np.float64); i0 = int(round(0.01 * SR)); L = int(round(r["sec"] * SR)); late = []
    for k in (1, 2, 3, 4):
        seg = np.abs(y[i0 + k * L - 400:i0 + k * L + 400]); late.append(int(np.argmax(seg)) - 400)
    ok4 = check("L4 when it comes back", all(v == 0 for v in late) and abs(r["sec"] - 2.5 * 30 / 160) < 1e-9, f"loop of {r['sec']:.5f} s ({L} samples): passes 1 to 4 arrive {late} samples off (this browser adds {r['lag']['frames']} samples each time round a ring; measured: {r['lag']['known']})")
    out["L4"] = {"late": late, "pass": ok4}

    # ---- L5: a note round the loop against the reference
    def patch(**loop):
        p = dict(presets["classic"], tempo=80, root=65, pattern=[0] + [None] * 15)
        p["voices"] = [dict(v) for v in p["voices"]]
        p["voices"][0] = dict(p["voices"][0], inst="marimba", tone=0.6, spot="off", strokes="same", decay=3.0, pan=-0.4, loop=1.0)
        p["voices"][1] = dict(p["voices"][1], on=False)
        p["loop"] = dict(info["DEF"], on=True, hiss=False, **loop)
        return p
    def around(name, loop, dur, events=None):
        run(page, "render", {"name": name, "patch": patch(**loop), "dur": dur, "sr": SR, "taps": "loop", "events": events or []})
        return [load(f"{name}_{c}").astype(np.float64) for c in range(4)]
    rows5 = []
    for label, loop, dur in (("one pass", dict(len=1, back=0, speed=7.5), 3.0), ("many passes", dict(len=1, back=0.7, speed=3.75), 5.0), ("everything back", dict(len=0.5, back=1.0, speed=15, level=-6), 4.0)):
        xl, xr, yl, yr = around("la", loop, dur); sec = loop["len"] * 30 / 80
        res = [resid_db(y, LR.run(T, x, SR, sec, loop["speed"], back=loop["back"], ret=10 ** (loop.get("level", 0) / 20), lag=LAG)) for x, y in ((xl, yl), (xr, yr))]
        okk = max(res) <= -60; rows5.append({"case": label, "residual_db": res, "pass": bool(okk)})
        check(f"L5 {label}", okk, f"residual {res[0]:.1f} and {res[1]:.1f} dB over {dur:.0f} s (the two tracks); return peaks {np.max(np.abs(yl)):.3f}")
        if label == "many passes":
            bad_speed = resid_db(yl, LR.run(T, xl, SR, sec, 7.5, back=loop["back"], lag=LAG)); bad_back = resid_db(yl, LR.run(T, xl, SR, sec, loop["speed"], back=0.75, lag=LAG))
    ok5b = check("L5 rejects the wrong tape", bad_speed > -60 and bad_back > -60, f"at 7½ in/s for 3¾: residual {bad_speed:.1f} dB; with 0.75 coming back for 0.7: {bad_back:.1f} dB")
    out["L5"] = {"rows": rows5, "wrong_speed_db": bad_speed, "wrong_back_db": bad_back, "pass": bool(all(q["pass"] for q in rows5) and ok5b)}

    # ---- L6: hold
    tick = lambda t: int(round(t / 0.025))
    hold_ev = [{"tick": tick(1.0), "path": "loop.hold", "val": True}]
    a = around("lh", dict(len=1, back=0.5, speed=7.5), 9.0, hold_ev)
    b = around("lh", dict(len=1, back=0.5, speed=7.5), 9.0, hold_ev + [{"tick": tick(1.5), "path": "voices.0.mute", "val": True}])
    same = resid_db(a[2][int(1.6 * SR):], b[2][int(1.6 * SR):]); sent = np.sqrt(np.mean(a[0][int(5.5 * SR):] ** 2)); kept = [np.sqrt(np.mean(a[2][int((2 + k) * SR):int((3 + k) * SR)] ** 2)) for k in range(6)]
    ceil = info["ceil"]
    c = around("lh", dict(len=0.5, back=1.0, speed=15), 12.0, [{"tick": tick(0.4), "path": "voices.0.level", "val": 12}, {"tick": tick(0.4), "path": "voices.0.tone", "val": 1}])
    ok6 = check("L6 hold", same <= -60 and sent > 1e-4 and db(kept[-1] / kept[0]) > -6 and np.max(np.abs(c[2])) <= 1.1 * ceil,
                f"after Hold, muting the voice changes what comes back by {same:.1f} dB (the voice still sends {db(sent):.0f} dB); six seconds on the tape is {db(kept[-1] / kept[0]):+.1f} dB quieter; a loud note with everything coming back peaks at {np.max(np.abs(c[2])):.3f} (ceiling {ceil:.3f})")
    out["L6"] = {"same_db": same, "pass": ok6}

    # ---- L7: wipe
    w = around("lw", dict(len=1, back=0.95, speed=15), 6.0, [{"tick": tick(2.0), "op": "wipe"}]); sec = 30 / 80
    before = np.sqrt(np.mean(w[2][int(1.5 * SR):int(2.0 * SR)] ** 2)); after = np.sqrt(np.mean(w[2][int((2.05) * SR):int(5.9 * SR)] ** 2))
    ok7 = check("L7 wipe", before > 1e-3 and db(after / before) <= -60, f"what comes back falls {db(after / before):.1f} dB and stays there (before: {db(before):.1f} dB)")
    out["L7"] = {"drop_db": db(after / before), "pass": ok7}

    # ---- L8: hiss
    def hiss(speed):
        run(page, "loopProbe", {"name": "ls", "sr": SR, "dur": 3.0, "signal": "impulse", "amp": 0.0, "at": 0.01, "loop": {"len": 4, "back": 0, "speed": speed, "hiss": True}})
        return load("ls_ret").astype(np.float64)
    h1 = hiss(7.5); h2 = hiss(7.5); lev = np.sqrt(np.mean(h1[int(0.5 * SR):] ** 2)); want = info["ceil"] * 10 ** (-T["snr"]["7.5"] / 20)
    ok8 = check("L8 hiss", abs(db(lev / want)) <= 0.5 and np.array_equal(h1, h2), f"{db(lev / info['ceil']):.2f} dB below the tape's ceiling (stated {-T['snr']['7.5']}); two runs {'identical' if np.array_equal(h1, h2) else 'DIFFER'}")
    out["L8"] = {"level_db": db(lev / info["ceil"]), "pass": ok8}
    out["L0"] = {"pass": ok0, "lag_frames": LAG}

    # ---- L9: after the decks have been moved
    r = run(page, "loopProbe", {"name": "lm", "sr": SR, "dur": 4.6, "signal": "impulse", "amp": 0.01, "at": 2.4, "loop": {"len": 2, "back": 0.8, "speed": 15, "hiss": False},
                                "events": [{"at": 0.3, "path": "loop.len", "val": 4}, {"at": 0.5, "path": "loop.len", "val": 3.5}]})
    y = load("lm_ret").astype(np.float64); i0 = int(round(2.4 * SR)); L = int(round(3.5 * 30 / 160 * SR)); late = []
    for k in (1, 2, 3):
        seg = np.abs(y[i0 + k * L - 400:i0 + k * L + 400]); late.append(int(np.argmax(seg)) - 400)
    ok9 = check("L9 after the decks are moved", all(v == 0 for v in late) and abs(r["sec"] - 3.5 * 30 / 160) < 1e-9, f"2 notes, then 4, then 3.5 while still sliding: a click sent after they stop comes back {late} samples off over three passes of {L} samples")
    out["L9"] = {"late": late, "pass": ok9}

print("LOOP TEST:", "PASS" if allok else "FAIL")
save("result_loop", {"pass": allok, "parts": out})

"""Click test. Every continuous control is swept across its full range and back in 2 s each way, then jumped
end to end, while a preset plays. A click is broadband, so the measure is the peak of the output above 10 kHz.
Pass (fixed before building): that peak stays within 6 dB of the same patch played with the control held still
at its extremes and default, or under -60 dBFS, whichever is higher.
Also run: a burst of every switch-type action (the Sound switch and the strike point among them), and the cap on
live sources under deliberate overload, for oscillators and for the marimba's recordings."""
import sys

import numpy as np
from common import session, run, load, db, hp_peak, save

SR = 44100
FLOOR = 1e-3
TICK = 0.025


def level(p):
    return -60.0 if p <= 0.004 else round(-60 + 66 * p ** 0.6, 1)


def drift(p):
    return 0 if p < 0.04 else round(60 * (4 / 60) ** min(1, max(0, (p - 0.08) / 0.92)))


CONTROLS = {
    "level": level,
    "pan": lambda p: round(-1 + 2 * p, 2),
    "tone": lambda p: round(p * 15) / 15,
    "decay": lambda p: round(0.08 * (3 / 0.08) ** p, 2),
    "send": lambda p: round(p, 2),
    "drift": drift,
}
MASTER = {
    "master.level": level,
    "master.roomSize": lambda p: round(0.6 * (5 / 0.6) ** p, 1),
    "master.roomDamp": lambda p: round(p * 20) / 20,
    "tempo": lambda p: round(80 + 128 * p),
    "varispeed": lambda p: 0 if abs(-12 + 19 * p) < 0.25 else round(-12 + 19 * p, 1),
    "breathe": lambda p: round(0.5 * p, 2),
}


def sweep_events(path, f, default):
    ev = []
    for k in range(40, 121):
        ev.append({"tick": k, "path": path, "val": f((k - 40) / 80)})
    for k in range(121, 201):
        ev.append({"tick": k, "path": path, "val": f(1 - (k - 120) / 80)})
    ev += [{"tick": 216, "path": path, "val": f(1)}, {"tick": 236, "path": path, "val": f(0)}, {"tick": 256, "path": path, "val": default}]
    return ev


def peak_of(name, sr=SR):
    return max(hp_peak(load(f"{name}_{c}"), sr) for c in range(2))


def get(patch, path):
    o = patch
    for part in path.split("."):
        o = o[int(part)] if isinstance(o, list) else o[part]
    return o


results = {"sweeps": {}, "actions": {}, "cap": {}}
allok = True
with session() as page:
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")
    only = [a for a in sys.argv[1:] if a != "actions"] or ([] if "actions" in sys.argv else ["tide", "engine", "rosewood", "alloy", "lag"])
    for key in only:
        patch = presets[key]
        paths = {}
        v = 0 if key == "tide" else 1
        for c, f in CONTROLS.items():
            paths[f"voices.{1 if c == 'drift' and v == 0 else v}.{c}"] = f
        for c in ("level", "pan", "tone", "decay", "send"):
            paths[f"result.{c}"] = CONTROLS[c]
        paths.update(MASTER)
        if key == "alloy":   # the vibraphone's own control: the motor, on a voice and on the result
            paths = {"voices.0.motor": lambda p: 13.5 * p, "result.motor": lambda p: 13.5 * p}
        if key == "lag":   # the long loop's own controls, and the tempo, which its length follows
            paths = {"loop.len": lambda p: round((1 + 31 * p) * 2) / 2, "loop.back": lambda p: round(p, 2), "loop.level": lambda p: round((-24 + 30 * p) * 2) / 2, "voices.0.loop": lambda p: round(p, 2), "tempo": MASTER["tempo"]}
        for path, f in paths.items():
            default = get(patch, path)
            tag = f"{key}_{path.replace('.', '-')}"
            statics = []
            for label, val in (("min", f(0)), ("max", f(1)), ("def", default)):
                run(page, "render", {"name": "st", "preset": key, "dur": 4, "sr": SR, "taps": "out", "overrides": [{"path": path, "val": val}]})
                statics.append(peak_of("st"))
            run(page, "render", {"name": "sw", "preset": key, "dur": 7.5, "sr": SR, "taps": "out", "events": sweep_events(path, f, default)})
            x, s = peak_of("sw"), max(statics)
            limit = max(2 * s, FLOOR)
            ok = x <= limit
            allok = allok and ok
            results["sweeps"][tag] = {"sweep_hf_peak_dbfs": db(x), "still_hf_peak_dbfs": db(s), "limit_dbfs": db(limit), "pass": bool(ok)}
            print(f"{key:7s} {path:18s} sweep {db(x):7.1f} dBFS  held still {db(s):7.1f}  limit {db(limit):7.1f}  {'ok' if ok else 'FAIL'}")

    # every switch-type action in one take
    def tk(sec):
        return round(sec / TICK)

    for a, b in (("tide", "engine"), ("engine", "classic")):
        acts = [
            (1.0, {"path": "voices.1.mute", "val": True}), (1.3, {"path": "voices.1.mute", "val": False}),
            (1.6, {"path": "voices.0.solo", "val": True}), (1.9, {"path": "voices.0.solo", "val": False}),
            (2.2, {"path": "result.mute", "val": True}), (2.5, {"path": "result.mute", "val": False}),
            (2.8, {"path": "voices.2.on", "val": True}), (3.4, {"path": "voices.2.on", "val": False}), (3.6, {"path": "voices.2.on", "val": True}),
            (3.0, {"path": "tape", "val": True}),
            (3.8, {"path": "mode", "val": "step"}), (4.2, {"path": "mode", "val": "gradual"}),
            (4.5, {"op": "realign"}),
            (4.8, {"path": "step.2", "val": 7}), (5.0, {"path": "step.1", "val": None}), (5.2, {"path": "length", "val": 5}), (5.4, {"path": "length", "val": 12}),
            (5.7, {"path": "voices.0.oct", "val": 1}), (5.9, {"path": "voices.0.strike", "val": "bell"}),
            (5.8, {"path": "voices.1.inst", "val": "marimba"}), (6.0, {"path": "voices.1.spot", "val": "edge"}), (6.1, {"path": "voices.1.strokes", "val": "same"}), (6.2, {"path": "result.inst", "val": "marimba"}), (6.25, {"path": "voices.1.inst", "val": "vibraphone"}), (6.3, {"path": "voices.1.motor", "val": 6}), (6.42, {"path": "voices.0.inst", "val": "kalimba"}), (6.46, {"path": "voices.2.inst", "val": "claves"}), (6.5, {"path": "voices.2.inst", "val": "woodblock"}), (6.52, {"path": "voices.2.spot", "val": "node"}), (6.35, {"path": "voices.1.motor", "val": 0}), (6.38, {"path": "voices.1.motor", "val": 9}),
            (6.1, {"path": "root", "val": 60}), (6.1, {"path": "scale", "val": "whole"}),
            (6.3, {"path": "varispeed", "val": 7}),
            (6.4, {"path": "master.roomSize", "val": 0.6}), (6.9, {"path": "master.roomSize", "val": 5}),
            (7.4, {"op": "preset", "val": b}), (8.2, {"op": "preset", "val": a}),
        ]
        events = [dict(e, tick=tk(t)) for t, e in acts]

        def state(until):
            return [dict(e) for t, e in acts if "path" in e and 2.8 <= t < until and e["path"] != "mode" and not (e["path"] == "voices.2.on" and e["val"] is False)]

        run(page, "render", {"name": "act", "preset": a, "dur": 9.5, "sr": SR, "taps": "out", "events": events})
        take = [load(f"act_{c}") for c in range(2)]
        # judged in three stretches, each against the patch held still in the states that stretch passes through
        refs, seg_ok, segs = [], True, {}
        stretches = (("mutes, solos, voices, mode, pattern", 0, 5.65, [{"preset": a}, {"preset": a, "overrides": state(5.65)}]),
                     ("octave, strike, sound, key, scale, room", 5.65, 7.35, [{"preset": a, "overrides": state(7.0)}]),
                     # the preset arrives while the tape is still gliding down from +7 st, so that state is a reference too
                     ("preset changes", 7.35, 9.5, [{"preset": b}, {"preset": b, "overrides": [{"path": "varispeed", "val": 7}]}]))
        for label, lo, hi, specs in stretches:
            for spec in specs:
                run(page, "render", dict(spec, name="st", dur=4, sr=SR, taps="out"))
                refs.append(peak_of("st"))
            x = max(hp_peak(c, SR, lo, hi) for c in take)
            s_ = max(refs)
            limit = max(2 * s_, FLOOR)
            ok = x <= limit
            seg_ok = seg_ok and ok
            segs[label] = {"hf_peak_dbfs": db(x), "still_hf_peak_dbfs": db(s_), "limit_dbfs": db(limit), "pass": bool(ok)}
            print(f"{a:7s} {label:38s} {db(x):7.1f} dBFS  held still {db(s_):7.1f}  limit {db(limit):7.1f}  {'ok' if ok else 'FAIL'}")
        allok = allok and seg_ok
        results["actions"][a] = segs

    # the long loop's switches in one take: Hold, Hiss, the three tape speeds, Wipe, the machine off and on, a send shut and opened
    if not sys.argv[1:] or "actions" in sys.argv or "lag" in sys.argv:
        lacts = [(1.0, {"path": "loop.hold", "val": True}), (1.6, {"path": "loop.hold", "val": False}), (2.0, {"path": "loop.hiss", "val": False}), (2.3, {"path": "loop.hiss", "val": True}),
                 (2.6, {"path": "loop.speed", "val": 15}), (3.0, {"path": "loop.speed", "val": 3.75}), (3.4, {"path": "loop.speed", "val": 7.5}), (3.8, {"op": "wipe"}),
                 (4.6, {"path": "loop.on", "val": False}), (5.2, {"path": "loop.on", "val": True}), (5.6, {"path": "voices.0.loop", "val": 0}), (5.9, {"path": "voices.0.loop", "val": 0.8})]
        run(page, "render", {"name": "act", "preset": "lag", "dur": 7.0, "sr": SR, "taps": "out", "events": [dict(e, tick=tk(t)) for t, e in lacts]})
        x = peak_of("act"); refs = []
        for ov in ([], [{"path": "loop.speed", "val": 15}], [{"path": "loop.speed", "val": 7.5}]):
            run(page, "render", {"name": "st", "preset": "lag", "dur": 4, "sr": SR, "taps": "out", "overrides": ov}); refs.append(peak_of("st"))
        limit = max(2 * max(refs), FLOOR); ok = x <= limit; allok = allok and ok
        results["actions"]["lag"] = {"hf_peak_dbfs": db(x), "still_hf_peak_dbfs": db(max(refs)), "limit_dbfs": db(limit), "pass": bool(ok)}
        print(f"{'lag':7s} {'hold, hiss, tape speed, wipe, off and on':38s} {db(x):7.1f} dBFS  held still {db(max(refs)):7.1f}  limit {db(limit):7.1f}  {'ok' if ok else 'FAIL'}")

    # oscillator cap: four voices and the result strip, 3 s decays, fastest tempo. Compared with the same patch uncapped.
    over = presets["engine"]
    over["tempo"] = 208
    for i in range(4):
        over["voices"][i].update(decay=3.0, strike="bell")
    over["result"].update(decay=3.0)
    capped = run(page, "render", {"name": "cap", "patch": over, "dur": 12, "sr": SR, "taps": "out"})
    xc = peak_of("cap")
    free = run(page, "render", {"name": "free", "patch": over, "dur": 12, "sr": SR, "taps": "out", "maxOsc": 100000})
    xf = peak_of("free")
    limit = max(2 * xf, FLOOR)
    ok = capped["maxOsc"] <= 64 and capped["stolen"] > 0 and xc <= limit
    allok = allok and ok
    results["cap"] = {"max_live_osc_capped": capped["maxOsc"], "notes_faded_early": capped["stolen"], "max_live_osc_uncapped": free["maxOsc"],
                      "hf_peak_dbfs_capped": db(xc), "hf_peak_dbfs_uncapped": db(xf), "render_s_capped": capped["ms"] / 1000, "render_s_uncapped": free["ms"] / 1000, "pass": bool(ok)}
    print(f"cap: live oscillators peak {capped['maxOsc']} (uncapped {free['maxOsc']}), {capped['stolen']} notes faded early, "
          f"HF peak {db(xc):.1f} vs uncapped {db(xf):.1f} dBFS, render {capped['ms'] / 1000:.1f}s vs {free['ms'] / 1000:.1f}s  {'ok' if ok else 'FAIL'}")

    # the same cap on the marimba's recordings: four marimbas and the result at the fastest tempo, held to 8 live notes
    wood = presets["rosewood"]
    wood["tempo"] = 208
    for i in range(4):
        wood["voices"][i].update(on=True, decay=3.0)
    capped = run(page, "render", {"name": "cap", "patch": wood, "dur": 10, "sr": SR, "taps": "out", "maxOsc": 8})
    xc = peak_of("cap")
    free = run(page, "render", {"name": "free", "patch": wood, "dur": 10, "sr": SR, "taps": "out", "maxOsc": 100000})
    xf = peak_of("free")
    limit = max(2 * xf, FLOOR)
    ok = capped["maxOsc"] <= 8 and capped["stolen"] > 0 and free["stolen"] == 0 and xc <= limit
    allok = allok and ok
    results["cap_marimba"] = {"max_live_capped": capped["maxOsc"], "notes_faded_early": capped["stolen"], "max_live_uncapped": free["maxOsc"],
                              "hf_peak_dbfs_capped": db(xc), "hf_peak_dbfs_uncapped": db(xf), "pass": bool(ok)}
    print(f"cap, marimba: live notes peak {capped['maxOsc']} (uncapped {free['maxOsc']}), {capped['stolen']} faded early, "
          f"HF peak {db(xc):.1f} vs uncapped {db(xf):.1f} dBFS  {'ok' if ok else 'FAIL'}")

print("CLICK TEST:", "PASS" if allok else "FAIL")
save("result_clicks", {"pass": allok, "floor_dbfs": -60, **results})

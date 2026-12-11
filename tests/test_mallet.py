"""The marimba: a bar, a mallet and a tube, modelled in the page (src/mallet.js).

What is checked, and the pass lines (fixed before running):
 M1 bar      The page's mode solver on a plain bar gives the textbook partials of a free bar (roots of
             cos x cosh x = 1): first four within 2 cents. On the marimba's cut bar it agrees with scipy on the
             same grid within 0.001 cent, and the cut tunes the partials to 1 : 4 : 10 within 0.1 cent. The cut is
             graduated: every bar from E2 to E7 has its second and third partials within 0.1 cent of the lines
             measured from the recordings (above A#5 only the second is set), and equals scipy within 0.001 cent.
 M2 strike   One strike rendered by the page equals mallet_ref.py, an independent Python version of the same
             equations (adaptive high-order integrator instead of the page's fixed steps): residual below -60 dB,
             at 48 kHz and at the chart's 16 kHz. Peak force within 0.5 %, the impulse delivered and the level
             within 0.1 %, contact time within 3 microseconds. (The first run asked for contact time within
             0.5 %. Neither side can read it that finely: both see the force on a grid of a microsecond or
             two, which is more than 0.5 % of the shortest blow. The impulse is the measure that can be held
             tight, so it was added and the contact time is held to the grid instead.)
             With losses off, the energy the mallet brings equals what is left in bar and mallet within 0.01 %.
             Harder mallets always leave sooner; a blow at the center leaves the 4x partial at least 100 dB down.
 M3 engine   Notes played by the real engine, read from the audio: the first note equals the reference at the
             page's level (residual below -60 dB); onsets within 1 ms of the schedule; partials within 1 cent
             of 1, 4 and 10 times the pitch; each partial's decay within 2 % of the loss law; Decay as a damper
             brings the note to -60 dB in the set time (rate within 2 %); varispeed and Tape bend pitch within
             1 cent and scale the decay with the speed within 2 %.
 M4 strokes  With Strokes on Varied a channel plays five strokes that differ in speed and in where they land.
             Each one, rendered by the page, equals the reference struck at that speed and place and set at the
             plain stroke's level (residual below -60 dB), and is told apart from the plain stroke. The order
             uses all five about equally (each between 15 and 25 % of 5000 strokes) and never repeats one
             straight away. Through the engine, every note of a run equals the reference for the stroke the
             log says it was (residual below -60 dB), and at least three different strokes are heard.
 M5 vibes    The vibraphone is the same bar model in aluminium with three laws of its own, fitted to recordings:
             partials that die by a floor, a steep rise and a plateau; a tube tuned below its bar; a weaker direct
             sound. The same lines apply: a strike equals the reference with the vibraphone's constants (residual
             below -60 dB, level within 0.1 %) and not the marimba's, nor the same vibraphone with its tube on
             pitch; every bar's partials sit on the lines measured from the recordings (0.1 cent); in a kept note
             the fundamental, a second partial on the law's floor and a third on its plateau die at the rates the
             law and the tube give (within 2 %); the reference's flat tube (its two rates and the way its answer
             swells and turns) agrees with two coupled rings stepped through time (1 part in 100000); through
             the engine the first note equals the reference and the damper brings it to -60 dB in the set time.
 M6 motor    With Motor up, a disc turns in each tube's mouth and the tube's share of the note is multiplied by the
             opening twice: as it is, and smoothed at the rate that tube answers. Through the engine the first
             note equals the reference's bar and tube put together that way (residual below -60 dB), and not
             the same note with the wrong shaft speed or with a tube that follows at once.
 M7 kalimba  A tine is a strip clamped at one end, bent at the tip and let go. Its partials are the clamped strip's
             with a small weight at its tip
             (1 : 6.50 : 18.6, against the roots of its frequency equation to 0.01 cent and against the same strip on a grid to 1 cent). A pluck equals `tine_ref.py`, where each mode is stepped through time as a differential
             equation while the page writes it in closed form (residual below -60 dB, level within 0.1 %), and not
             a thumb that lets go 5 % slower. Through the engine the first note equals the reference with the damper on.
 M8 claves   Two thick sticks meeting through a Hertz spring, both ringing. A stick's length and partials follow
             the thick-bar correction (the second partial at 2.37 times the note at D7, against the formula worked
             independently, 0.01 cent). A blow equals `clave_ref.py`, which steps the same two sticks with a
             different integrator and integrates the ring where the page writes it in closed form (residual below
             -60 dB), and not a thin bar's. Through the engine the first note equals the reference.
 M9 woodblock A tongue of maple over a slot: a thin plate, stiffer along the grain than across, held along one long
             edge. Its partials are found by Rayleigh-Ritz (1 : 1.32 : 2.22 ...; against `block_ref.py`, which
             builds and solves the same problem with numpy and scipy, 0.01 cent; against a far larger set of
             shapes, 5 cents; and not a plate as stiff across as along). A middle blow leaves the twisting
             partials silent and a blow at Node leaves the second partial silent. A blow equals the reference,
             which steps the whole note with another integrator (residual below -60 dB), and not a beater a
             tenth heavier. Through the engine the first note equals the reference.
 The constants the model cites are compared with the published values, so they cannot drift unnoticed.
 Each part includes a wrong input that has to fail.
"""
import math

import numpy as np
from scipy.optimize import brentq

from common import session, run, load, save, db
import mallet_ref as R

CITED = dict(E=9.29e9, rho=782, b=0.04, h=0.02, kHard=4.2e8, mHard=0.012)   # McAdams, Chaigne, Roussarie 2004 (gammaB was 8 there; it is fitted to recordings now)
FITTED = dict(gammaB=5.9, eta=440e-9, gap=0.53, tubeQx=28, pSoft=2.25, pHard=1.5, dref=8e-4)   # calibration/fit1.py and fit3.py on the Iowa recordings (pHard is Hertz's 1.5, as cited)
SR = 44100
out, allok = {}, True


def check(name, ok, text):
    global allok
    allok = allok and bool(ok)
    print(f"{name:34s} {text}  {'ok' if ok else 'FAIL'}")
    return bool(ok)


def cents(a, b):
    return 1200 * math.log2(a / b)


def resid_db(a, b):
    n = min(len(a), len(b))
    return db(np.sqrt(np.mean((a[:n] - b[:n]) ** 2)) / np.sqrt(np.mean(b[:n] ** 2)))


def partial(x, sr, f, t0, t1, win):
    """one partial's frequency (Hz) and decay rate (1/s) between t0 and t1, by heterodyning and a Hann low-pass"""
    n0, n1 = int((t0 - win) * sr), int((t1 + win) * sr)
    t = np.arange(n0, n1) / sr
    z = x[n0:n1].astype(np.float64) * np.exp(-2j * np.pi * f * t)
    w = np.hanning(int(win * sr) | 1); w /= w.sum()
    z = np.convolve(z, w, mode="valid")
    tt = t[len(w) // 2: len(w) // 2 + len(z)]
    keep = (tt >= t0) & (tt <= t1)
    ph = np.unwrap(np.angle(z[keep]))
    df = np.polyfit(tt[keep], ph, 1)[0] / (2 * np.pi)
    al = -np.polyfit(tt[keep], np.log(np.abs(z[keep])), 1)[0]
    return f + df, al


JS_M = "() => { const M = window.PhaseDesk.mallet; return JSON.parse(JSON.stringify({BARS: M.BARS, MALLET: M.MALLET, AIR: M.AIR, SPOTS: M.SPOTS, HAND: M.HAND, BAR_MODES: M.BAR_MODES, BAR_GRID: M.BAR_GRID})); }"
JS_SHAPE = "(a) => { const s = Array.isArray(a) ? window.PhaseDesk.mallet.barShape(a[0], a[1]) : window.PhaseDesk.mallet.barShape(a); return { lam: Array.from(s.lam), node: s.node, area: s.area }; }"
JS_NOTE = """([f, h, x, sr, lossless, id]) => { const r = window.PhaseDesk.mallet.barRender(id || 'marimba', f, h, x, sr, { lossless });
  return { out: Array.from(r.out), gain: r.gain, contact: r.contact, maxF: r.maxF, impulse: r.impulse, as: r.as, energy: r.energy, energy0: r.energy0,
    m1: Math.hypot(r.p[0], r.w[0] * r.q[0]), m2: Math.hypot(r.p[1], r.w[1] * r.q[1]) }; }"""

with session() as page:
    m = page.evaluate(JS_M)
    C = R.from_page(m)
    assert m["BAR_GRID"] == R.GRID
    S = R.shape(C)
    shapes = {}

    def shp(f1):
        """the reference's shape of the bar that plays f1"""
        Cc = R.cut(C, f1); key = (Cc["depth"], Cc["width"])
        if key not in shapes:
            shapes[key] = R.shape(Cc)
        return shapes[key]

    # the cited constants are the published ones
    ok = all(abs(C[k] / v - 1) < 1e-12 for k, v in list(CITED.items()) + list(FITTED.items()))
    out["cited"] = check("cited and fitted constants", ok, "wood and the hard mallet as published; losses and tube as fitted")

    # ---- M1: the bar
    roots = [brentq(lambda x: math.cos(x) * math.cosh(x) - 1, a, b) for a, b in ((4, 5), (7, 8.5), (10.5, 11.5), (13.5, 14.5))]
    page.evaluate("() => { const B = window.PhaseDesk.mallet.BARS; B.plain = Object.assign({}, B.marimba, { depth: 0 }); B.wrong = Object.assign({}, B.marimba, { depth: 0.58 }); }")
    lam = np.array(page.evaluate(JS_SHAPE, "plain")["lam"])
    err = [cents(math.sqrt(lam[i] / lam[0]), (roots[i] / roots[0]) ** 2) for i in range(4)]
    ok1 = check("M1 plain bar", max(abs(e) for e in err) <= 2, f"partials {np.round(np.sqrt(lam[:4] / lam[0]), 4)} against {np.round([(r / roots[0]) ** 2 for r in roots], 4)}, worst {max(abs(e) for e in err):.3f} cents")
    js = page.evaluate(JS_SHAPE, "marimba")
    lam = np.array(js["lam"])
    e_ref = max(abs(cents(math.sqrt(a), math.sqrt(b))) for a, b in zip(lam, S["lam"]))
    tune = [cents(math.sqrt(lam[1] / lam[0]), 4), cents(math.sqrt(lam[2] / lam[0]), 10)]
    ok2 = check("M1 cut bar against scipy", e_ref <= 0.001 and abs(js["node"] - R.node_of_first(S)) < 1e-6, f"12 modes, worst {e_ref:.2e} cents")
    ok3 = check("M1 tuning 1 : 4 : 10", max(abs(t) for t in tune) <= 0.1, f"4x off by {tune[0]:+.5f} cents, 10x by {tune[1]:+.5f}")
    lw = np.array(page.evaluate(JS_SHAPE, "wrong")["lam"])
    bad = max(abs(cents(math.sqrt(lw[1] / lw[0]), 4)), abs(cents(math.sqrt(lw[2] / lw[0]), 10)))
    ok4 = check("M1 rejects a shallower cut", bad > 0.1, f"depth 0.58 is {bad:.1f} cents out")
    # the graduated cuts: every bar's partials sit on the lines measured from the recordings
    TUNE = dict(second=[4.0, 75.0, 0.0755], third=[10.0, 62.25, 0.1851], both=82, floor=2.8)   # calibration/cuts.py on the Iowa recordings
    okt = check("M1 the measured tuning lines", m["BARS"]["marimba"]["tune"] == TUNE and m["BARS"]["marimba"]["cutFrom"] == 48 and len(m["BARS"]["marimba"]["cuts"]) == 49, str(m["BARS"]["marimba"]["tune"]))

    def want(key, midi):
        top, knee, fall = TUNE[key]; mm = min(96, max(48, midi))
        return max(TUNE["floor"], top if mm <= knee else top - fall * (mm - knee))

    worst_g, worst_s, table = 0.0, 0.0, []
    for midi in range(40, 101):
        f1 = 440 * 2 ** ((midi - 69) / 12)
        lam = np.array(page.evaluate(JS_SHAPE, ["marimba", f1])["lam"])
        r2, r3 = math.sqrt(lam[1] / lam[0]), math.sqrt(lam[2] / lam[0])
        worst_g = max(worst_g, abs(cents(r2, want("second", midi))), abs(cents(r3, want("third", midi))) if midi <= TUNE["both"] else 0)
        worst_s = max(worst_s, max(abs(cents(math.sqrt(a), math.sqrt(b))) for a, b in zip(lam, shp(f1)["lam"])))
        table.append([midi, r2, r3])
    ok5 = check("M1 graduated cuts", worst_g <= 0.1 and worst_s <= 0.001, f"61 bars: partials within {worst_g:.4f} cents of the measured lines, page against scipy {worst_s:.1e} cents; B6 rings at 1 : {table[55][1]:.2f} : {table[55][2]:.2f}")
    lam = np.array(page.evaluate(JS_SHAPE, ["marimba", 440 * 2 ** ((84 - 69) / 12)])["lam"])
    badg = abs(cents(math.sqrt(lam[1] / lam[0]), want("second", 85)))
    ok6 = check("M1 rejects the next bar's tuning", badg > 0.1, f"C6 against C#6's line: {badg:.1f} cents out")
    out["M1"] = {"plain_bar_cents": err, "cut_vs_scipy_cents": e_ref, "tuning_cents": tune, "wrong_cut_cents": bad, "graduated_worst_cents": worst_g, "ratios_by_midi": table,
                 "pass": ok1 and ok2 and ok3 and ok4 and okt and ok5 and ok6}

    # ---- M2: one strike against the reference
    cases = [(440.0, 0.5, "off", 48000), (220.0, 1.0, "center", 48000), (880.0, 0.0, "edge", 48000), (1760.0, 0.25, "off", 48000),
             (110.0, 0.5, "off", 48000), (349.2, 0.6, "node", 48000), (523.25, 0.6, "off", 16000), (261.63, 0.8, "center", 16000)]
    worst, rows = -999.0, []
    for f1, hard, spot, sr in cases:
        S = shp(f1)
        x = R.spot(C, S, spot)
        r = page.evaluate(JS_NOTE, [f1, hard, x, sr, False])
        y, I = R.note(C, S, f1, hard, x, sr)
        res = resid_db(np.array(r["out"]), y)
        fine = np.arange(0, C["lift1"], 1e-6)
        Ff = np.array([I["Cn"]["force"](t, I["Cn"]["sol"].sol(t)) for t in fine])
        on = np.nonzero(Ff > 0)[0]
        ct = fine[on[-1]] - fine[on[0]] + 1e-6
        imp = float(np.sum(Ff) * 1e-6)
        g = R.level(C, S, y, I)
        okc = (res <= -60 and len(r["out"]) == len(y) and abs(r["contact"] - ct) <= 3e-6 and abs(r["maxF"] / Ff.max() - 1) < 0.005
               and abs(r["impulse"] / imp - 1) < 0.001 and abs(r["gain"] / g - 1) < 0.001 and abs(r["as"] / I["T"]["a_s"] - 1) < 1e-6)
        if not okc:
            print("   parts:", res <= -60, len(r["out"]) == len(y), abs(r["contact"] - ct), r["maxF"] / Ff.max() - 1, r["impulse"] / imp - 1, r["gain"] / g - 1, r["as"] / I["T"]["a_s"] - 1)
        worst = max(worst, res)
        rows.append({"f": f1, "hard": hard, "spot": spot, "sr": sr, "residual_db": res, "contact_ms": r["contact"] * 1000, "peak_force_N": r["maxF"], "pass": bool(okc)})
        check(f"M2 {f1:6.1f} Hz mallet {hard:.2f} {spot:6s} {sr // 1000}k", okc, f"residual {res:7.1f} dB, contact {r['contact'] * 1000:.3f} ms (ref {ct * 1000:.3f}), impulse off {abs(r['impulse'] / imp - 1) * 100:.4f} %")
    # a reference with a mallet 2 % stiffer has to be told apart
    Cw = dict(C, kHard=C["kHard"] * 1.02, kSoft=C["kSoft"] * 1.02)
    f1, hard, spot, sr = cases[0]
    S = shp(f1)
    yw, _ = R.note(Cw, S, f1, hard, R.spot(C, S, spot), sr)
    bad = resid_db(np.array(page.evaluate(JS_NOTE, [f1, hard, R.spot(C, S, spot), sr, False])["out"]), yw)
    okr = check("M2 rejects a 2 % stiffer mallet", bad > -60, f"residual {bad:.1f} dB")
    eworst = 0.0
    for f1, hard, spot in ((440.0, 0.5, "off"), (1760.0, 1.0, "edge"), (110.0, 0.0, "center"), (880.0, 0.3, "node")):
        r = page.evaluate(JS_NOTE, [f1, hard, R.spot(C, shp(f1), spot), 48000, True])
        eworst = max(eworst, abs(r["energy"] / r["energy0"] - 1))
    oke = check("M2 energy, losses off", eworst <= 1e-4, f"worst change {eworst * 100:.5f} %")
    ct = [page.evaluate(JS_NOTE, [440.0, ti / 15, 0.4, 48000, False])["contact"] for ti in range(16)]
    okm = check("M2 harder mallets leave sooner", all(a > b for a, b in zip(ct, ct[1:])), f"{ct[0] * 1000:.2f} ms down to {ct[-1] * 1000:.2f} ms over the 16 mallets")
    r = page.evaluate(JS_NOTE, [440.0, 0.6, 0.5, 48000, False])
    okn = check("M2 center kills the 4x partial", db(r["m2"] / r["m1"]) <= -100, f"{db(r['m2'] / r['m1']):.0f} dB")
    r2 = page.evaluate(JS_NOTE, [440.0, 0.6, 0.4, 48000, False])
    okn2 = check("M2 ... and off center does not", db(r2["m2"] / r2["m1"]) > -100, f"{db(r2['m2'] / r2['m1']):.0f} dB")
    out["M2"] = {"cases": rows, "worst_residual_db": worst, "stiffer_mallet_residual_db": bad, "energy_worst": eworst, "contact_ms_by_mallet": [c * 1000 for c in ct],
                 "pass": all(q["pass"] for q in rows) and okr and oke and okm and okn and okn2}

    # ---- M3: through the engine
    presets = page.evaluate("() => window.PhaseDesk.clone(window.PhaseDesk.PRESETS)")

    def patch(**kw):
        p = dict(presets["classic"], tempo=80, root=65, pattern=[0] + [None] * 15)
        p.update({k: v for k, v in kw.items() if k not in ("v0", "v1")})
        p["voices"] = [dict(v) for v in p["voices"]]
        for i, extra in ((0, kw.get("v0", {})), (1, kw.get("v1", {}))):
            p["voices"][i] = dict(dict(p["voices"][i], inst="marimba", tone=0.6, spot="off", strokes="same", decay=3.0), **extra)
        return p

    F0 = 440 * 2 ** ((65 - 69) / 12)
    S = shp(F0)
    RAT = (1, want("second", 65), want("third", 65))   # F4: the second partial at 4x, the third already below 10x
    B = R.bar(C, S, F0); T = R.tube(C, S, B, F0)
    law = [T["a_s"], B["al"][1], B["al"][2]]
    m3 = {}

    # the first note, sample for sample, and the plain measurements
    info = run(page, "render", {"name": "ml", "patch": patch(v1={"on": False}), "dur": 13, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0")
    ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]
    y, I = R.note(C, S, F0, 0.6, 0.4, SR)
    y = y * R.level(C, S, y, I)
    n0 = int(round(ev[0][1] * SR))
    res = resid_db(x[n0:n0 + int(0.5 * SR)].astype(np.float64), y[:int(0.5 * SR)])
    ok_a = check("M3 first note equals reference", res <= -60, f"residual {res:.1f} dB over 0.5 s")
    late = []
    for e in ev:
        k = int(round(e[1] * SR))
        first = np.nonzero(np.abs(x[k - 200:k + 2000]) > 1e-5)[0][0] - 200
        late.append(first / SR * 1000)
    ok_b = check("M3 onsets", all(0 <= v <= 1 for v in late), f"{len(late)} notes, first sound {min(late):.3f} to {max(late):.3f} ms after the schedule")
    t0 = ev[0][1]
    meas = [partial(x, SR, F0, t0 + 0.15, t0 + 0.7, 0.03), partial(x, SR, RAT[1] * F0, t0 + 0.03, t0 + 0.25, 0.01), partial(x, SR, RAT[2] * F0, t0 + 0.012, t0 + 0.04, 0.004)]   # read early: with the fitted losses this partial is 60 dB down after 65 ms
    pc = [cents(meas[i][0], F0 * RAT[i]) for i in range(3)]
    dc = [meas[i][1] / law[i] - 1 for i in range(3)]
    ok_c = check(f"M3 partials 1, {RAT[1]:.0f}, {RAT[2]:.2f}", max(abs(v) for v in pc) <= 1, f"off by {pc[0]:+.3f}, {pc[1]:+.3f}, {pc[2]:+.3f} cents")
    ok_d = check("M3 decay of each partial", max(abs(v) for v in dc) <= 0.02, f"{meas[0][1]:.2f}, {meas[1][1]:.2f}, {meas[2][1]:.1f} per second; law {law[0]:.2f}, {law[1]:.2f}, {law[2]:.1f}")
    wrong = abs(meas[0][1] / B["al"][0] - 1)
    ok_e = check("M3 rejects the bar without its tube", wrong > 0.02, f"the bare bar's rate is {wrong * 100:.0f} % out")
    m3["plain"] = {"residual_db": res, "onset_ms": late, "partial_cents": pc, "decay_error": dc}

    # Decay as a damper
    run(page, "render", {"name": "ml", "patch": patch(v0={"decay": 0.3}, v1={"on": False}), "dur": 7, "sr": SR, "taps": "voices"})
    x = load("ml_0")
    f, al = partial(x, SR, F0, t0 + 0.08, t0 + 0.26, 0.03)
    want = math.log(1000) / 0.3
    tail = float(np.max(np.abs(x[int((t0 + 0.33) * SR):int((t0 + 5) * SR)])))
    ok_f = check("M3 damper at 0.30 s", abs(al / want - 1) <= 0.02 and tail == 0, f"rate {al:.2f} per second, want {want:.2f}; silent after 0.33 s: {tail == 0}")
    m3["damper"] = {"rate": al, "want": want}

    # varispeed: pitch and decay both follow the tape
    v = 2 ** (-5 / 12)
    info = run(page, "render", {"name": "ml", "patch": patch(varispeed=-5, v1={"on": False}), "dur": 9, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0"); t0v = [e for e in info["log"] if e[0] == 0 and e[4] >= 0][0][1]
    f, al = partial(x, SR, F0 * v, t0v + 0.2, t0v + 0.9, 0.04)
    ok_g = check("M3 varispeed -5 st", abs(cents(f, F0 * v)) <= 1 and abs(al / (law[0] * v) - 1) <= 0.02, f"pitch off {cents(f, F0 * v):+.3f} cents, decay {al:.3f} per second, want {law[0] * v:.3f}")
    m3["varispeed"] = {"cents": cents(f, F0 * v), "rate": al, "want": law[0] * v}

    # Tape: a drifting voice plays sharp by the ratio it runs fast
    p = patch(tape=True)
    info = run(page, "render", {"name": "ml", "patch": p, "dur": 20, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_1"); ev = [e for e in info["log"] if e[0] == 1]
    D = 30 / 80
    worst_t, seen = 0.0, 0
    for a, b in zip(ev, ev[1:]):
        if a[4] < 0 or a[1] + 1.2 > 20:
            continue
        ratio = D / (b[1] - a[1])
        f, _ = partial(x, SR, F0 * ratio, a[1] + 0.15, a[1] + 0.7, 0.03)
        worst_t = max(worst_t, abs(cents(f, F0 * ratio))); seen += 1
        sharp = cents(ratio, 1)
    ok_h = check("M3 Tape on a drifting voice", seen >= 2 and worst_t <= 1 and sharp > 20, f"{seen} notes, {sharp:.1f} cents sharp as expected, worst error {worst_t:.3f} cents")
    m3["tape"] = {"notes": seen, "sharp_cents": sharp, "worst_error_cents": worst_t}
    m3["pass"] = ok_a and ok_b and ok_c and ok_d and ok_e and ok_f and ok_g and ok_h
    out["M3"] = m3

    # ---- M4: strokes that differ
    HAND = m["HAND"]
    okh0 = check("M4 the five strokes", HAND == [[1, 0], [1.07, 0.006], [0.93, -0.006], [1.04, -0.01], [0.96, 0.01]], str(HAND))

    def stroke_ref(midi, hard, spot, sr, hand, g=None):
        f1 = 440 * 2 ** ((midi - 69) / 12)
        S = shp(f1)
        x0 = R.spot(C, S, spot); L = R.bar(C, S, f1)["L"]
        if g is None:
            y0, I0 = R.note(C, S, f1, hard, x0, sr); g = R.level(C, S, y0, I0)
        y, _ = R.note(dict(C, v0=C["v0"] * HAND[hand][0]), S, f1, hard, min(0.98, max(0.02, x0 + HAND[hand][1] / L)), sr)
        return y * g, g

    JS_BN = "([midi, ti, spot, sr, hand]) => Array.from(window.PhaseDesk.mallet.barNote('marimba', midi, ti, spot, sr, hand).data)"
    worst4, apart, rows4 = -999.0, 999.0, []
    for midi, ti, spot in ((65, 9, "off"), (48, 5, "center"), (84, 12, "edge")):
        g = None
        for hand in range(5):
            y, g = stroke_ref(midi, ti / 15, spot, 48000, hand, g)
            d = np.array(page.evaluate(JS_BN, [midi, ti, spot, 48000, hand]))
            nn = min(len(d), len(y), 24000) - 300
            res = resid_db(d[:nn], y[:nn])
            worst4 = max(worst4, res)
            if hand == 0:
                plain = d
            else:
                apart = min(apart, resid_db(d[:nn], plain[:nn]))
            rows4.append({"midi": midi, "mallet": ti, "spot": spot, "stroke": hand, "residual_db": res, "peak": float(np.max(np.abs(d)))})
    okh1 = check("M4 each stroke equals the reference", worst4 <= -60, f"worst residual {worst4:.1f} dB over {len(rows4)} strokes")
    okh2 = check("M4 ... and is not the plain stroke", apart > -60, f"closest to the plain one: {apart:.1f} dB")
    seq = page.evaluate("() => { const M = window.PhaseDesk.mallet, o = []; for (let ch = 0; ch < 5; ch++) { let last = -1; const s = []; for (let n = 0; n < 5000; n++) { last = M.handOf(ch, n, last); s.push(last); } o.push(s); } return o; }")
    share = [[s.count(h) / len(s) for h in range(5)] for s in seq]
    rep = sum(1 for s in seq for a, b in zip(s, s[1:]) if a == b)
    lo, hi = min(min(r) for r in share), max(max(r) for r in share)
    okh3 = check("M4 the order", rep == 0 and lo >= 0.15 and hi <= 0.25 and seq[0] != seq[1], f"each stroke {lo * 100:.1f} to {hi * 100:.1f} % of the time, {rep} repeats")
    p = patch(pattern=[0] + [None] * 7, v0={"strokes": "varied"}, v1={"on": False})
    info = run(page, "render", {"name": "ml", "patch": p, "dur": 40, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0")
    ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0 and e[1] + 0.6 < 40]
    refs, g = {}, None
    for hand in range(5):
        refs[hand], g = stroke_ref(65, 0.6, "off", SR, hand, g)
    worst5, wrong5, used = -999.0, 999.0, []
    for e in ev:
        n0 = int(round(e[1] * SR)); hand = int(e[5]); used.append(hand)
        seg = x[n0:n0 + int(0.5 * SR)].astype(np.float64)
        worst5 = max(worst5, resid_db(seg, refs[hand][:len(seg)]))
        wrong5 = min(wrong5, resid_db(seg, refs[(hand + 1) % 5][:len(seg)]))
    okh4 = check("M4 through the engine", len(ev) >= 10 and worst5 <= -60 and len(set(used)) >= 3 and all(a != b for a, b in zip(used, used[1:])),
                 f"{len(ev)} notes, strokes {''.join(str(h) for h in used)}, worst residual {worst5:.1f} dB")
    okh5 = check("M4 rejects the wrong stroke", wrong5 > -60, f"against the next stroke along: {wrong5:.1f} dB at best")
    info = run(page, "render", {"name": "ml", "patch": patch(pattern=[0] + [None] * 7, v1={"on": False}), "dur": 12, "sr": SR, "taps": "voices", "log": True})
    same = [int(e[5]) for e in info["log"] if e[0] == 0 and e[4] >= 0]
    okh6 = check("M4 All the same plays only the plain stroke", len(same) >= 3 and not any(same), f"{len(same)} notes")
    out["M4"] = {"strokes": rows4, "worst_residual_db": worst4, "closest_to_plain_db": apart, "share": share, "engine_strokes": used, "engine_worst_db": worst5, "wrong_stroke_db": wrong5,
                 "pass": okh0 and okh1 and okh2 and okh3 and okh4 and okh5 and okh6}

    # ---- M5: the vibraphone
    Cv = R.from_page(m, "vibraphone")
    # aluminium from the handbook, bar size chosen; everything else fitted to the Iowa vibraphone recordings (calibration/vibes_fit.py)
    VIBE = dict(E=70e9, rho=2700, b=0.05, h=0.0127, gammaB=2.9, eta=0, gamma1=0.76, radK=27.5, radF=2500, radP=6.4, tubeR=0.025, gap=0.31, tubeQx=190, tubeEnd=1.6, tubeFlat=33, tubeFlatP=0.54, dipole=0.0138)
    okv0 = check("M5 vibraphone constants", all(Cv[k] == v for k, v in VIBE.items()), "aluminium from the handbook; losses, tube and direct sound as fitted")
    vshapes = {}

    def vshp(f1):
        Cc = R.cut(Cv, f1); key = (Cc["depth"], Cc["width"])
        if key not in vshapes:
            vshapes[key] = R.shape(Cc)
        return vshapes[key]

    # its bars' partials sit on its own measured lines
    VTUNE = dict(second=[4.0, 79.75, 0.05], third=[10.0, 64.0, 0.1412], both=89)   # calibration/vibes.py and cuts.py on the Iowa recordings
    okvt = check("M5 the measured tuning lines", m["BARS"]["vibraphone"]["tune"] == VTUNE and m["BARS"]["vibraphone"]["cutFrom"] == 48 and len(m["BARS"]["vibraphone"]["cuts"]) == 42, str(m["BARS"]["vibraphone"]["tune"]))

    def vwant(key, midi):
        top, knee, fall = VTUNE[key]; mm = min(89, max(48, midi))
        return top if mm <= knee else top - fall * (mm - knee)

    worst_v, worst_vs, vtable = 0.0, 0.0, []
    for midi in range(44, 94):
        f1 = 440 * 2 ** ((midi - 69) / 12)
        lam = np.array(page.evaluate(JS_SHAPE, ["vibraphone", f1])["lam"])
        r2, r3 = math.sqrt(lam[1] / lam[0]), math.sqrt(lam[2] / lam[0])
        worst_v = max(worst_v, abs(cents(r2, vwant("second", midi))), abs(cents(r3, vwant("third", midi))))
        worst_vs = max(worst_vs, max(abs(cents(math.sqrt(a), math.sqrt(b))) for a, b in zip(lam, vshp(f1)["lam"])))
        vtable.append([midi, r2, r3])
    okvc = check("M5 graduated cuts", worst_v <= 0.1 and worst_vs <= 0.001, f"50 bars: partials within {worst_v:.4f} cents of the measured lines, page against scipy {worst_vs:.1e} cents; F6 rings at 1 : {vtable[45][1]:.2f} : {vtable[45][2]:.2f}")
    lam = np.array(page.evaluate(JS_SHAPE, ["vibraphone", 440 * 2 ** ((84 - 69) / 12)])["lam"])
    badvc = abs(cents(math.sqrt(lam[1] / lam[0]), vwant("second", 85)))
    okvd = check("M5 rejects the next bar's tuning", badvc > 0.1, f"C6 against C#6's line: {badvc:.1f} cents out")

    # the flat tube: the reference's closed form against two coupled rings stepped through time.
    # In the frame turning with the bar: A' = -ab A + i g B (bar), B' = -(at + i D) B + i g A (tube, D rad/s slower), from A = 1, B = 0.
    from scipy.integrate import solve_ivp
    f1 = 440 * 2 ** ((60 - 69) / 12); Sv = vshp(f1); Bv = R.bar(Cv, Sv, f1); Tv = R.tube(Cv, Sv, Bv, f1)
    ab, at_, g = Bv["al"][0], Tv["at"], Tv["g"]; D = 2 * np.pi * f1 * (1 - 2 ** (-33 / 1200))     # C4's tube: 33 cents below its bar

    def rings(Dq):
        sol = solve_ivp(lambda t, u: [-ab * u[0] + 1j * g * u[1], -(at_ + 1j * Dq) * u[1] + 1j * g * u[0]], [0, 0.6], [1 + 0j, 0j], method="DOP853", rtol=1e-12, atol=1e-14, dense_output=True)
        tt = np.linspace(0.002, 0.6, 600); A, Bq = sol.sol(tt)
        slow = (ab + at_ + 1j * D) / 2 - Tv["dd"] / 2; fast = slow + Tv["dd"]      # the pair's two roots, as the reference has them
        tube = 1j * g * np.exp(-slow * tt) * R.a_rise(Tv, tt)                      # the tube's answer to a bar set ringing
        bar_ = ((fast - ab) * np.exp(-slow * tt) - (slow - ab) * np.exp(-fast * tt)) / Tv["dd"]   # and the bar itself
        return float(max(np.max(np.abs(Bq - tube)) / np.max(np.abs(Bq)), np.max(np.abs(A - bar_)))), float(np.max(np.abs(Bq)) / np.abs(Bq[-1]))

    miss_t, over_t = rings(D)
    slow_rate = float(((ab + at_ + 1j * D) / 2 - Tv["dd"] / 2).real)
    okvr = check("M5 the flat tube against two coupled rings", miss_t <= 1e-5 and abs(slow_rate / Tv["a_s"] - 1) <= 1e-12 and over_t > 1.05,
                 f"bar and tube within {miss_t:.1e} of the two roots' closed form; the bar dies at {Tv['a_s']:.5f} per second; the swell peaks {(over_t - 1) * 100:.0f} % above where it stands at 0.6 s")
    miss_w, _ = rings(0.0)
    okvw = check("M5 rejects a tube on pitch", miss_w > 1e-5, f"with the tube on the bar's pitch the answers differ by {miss_w:.2f}")

    worst6, rows6 = -999.0, []
    for midi, hard, spot in ((53, 0.4, "off"), (69, 0.6, "center"), (84, 0.8, "off")):
        f1 = 440 * 2 ** ((midi - 69) / 12); Sv = vshp(f1); x = R.spot(Cv, Sv, spot)
        r = page.evaluate(JS_NOTE, [f1, hard, x, 48000, False, "vibraphone"])
        y, I = R.note(Cv, Sv, f1, hard, x, 48000)
        res = resid_db(np.array(r["out"]), y); g = R.level(Cv, Sv, y, I)
        okc = res <= -60 and len(r["out"]) == len(y) and abs(r["gain"] / g - 1) < 0.001
        worst6 = max(worst6, res)
        rows6.append({"midi": midi, "hard": hard, "spot": spot, "residual_db": res, "pass": bool(okc)})
        check(f"M5 midi {midi} mallet {hard:.2f} {spot:6s}", okc, f"residual {res:7.1f} dB over {len(y) / 48000:.2f} s, contact {r['contact'] * 1000:.3f} ms")
        if midi == 69:
            ym, _ = R.note(C, shp(f1), f1, hard, R.spot(C, shp(f1), spot), 48000)
            nn = min(len(ym), len(r["out"]))
            badv = resid_db(np.array(r["out"])[:nn], ym[:nn])
    okv1 = check("M5 rejects the marimba's bar", badv > -60, f"residual {badv:.1f} dB")
    # the same strike with the tube put on its bar's pitch is a different sound
    f1 = 440.0; Sv = vshp(f1)
    r = page.evaluate(JS_NOTE, [f1, 0.6, 0.4, 48000, False, "vibraphone"])
    Con = dict(Cv); Con.pop("tubeFlat"); yo, _ = R.note(Con, Sv, f1, 0.6, 0.4, 48000)
    bado = resid_db(np.array(r["out"]), yo)
    okv1b = check("M5 rejects a tube on pitch (the strike)", bado > -60, f"residual {bado:.1f} dB")
    # the rates in kept notes: the fundamental and a second partial on the law's floor (A3), a third partial on its plateau (C4)
    f1 = 220.0; Sv = vshp(f1); Bv = R.bar(Cv, Sv, f1); Tv = R.tube(Cv, Sv, Bv, f1)
    d = np.array(page.evaluate("([midi, ti, spot, sr, hand]) => Array.from(window.PhaseDesk.mallet.barNote('vibraphone', midi, ti, spot, sr, hand).data)", [57, 9, "off", 48000, 0]))
    f_a, al_a = partial(d, 48000, f1, 0.5, 3.0, 0.05)
    f_b, al_b = partial(d, 48000, 4 * f1, 0.1, 2.5, 0.02)
    f1c = 440 * 2 ** ((60 - 69) / 12); Bc = R.bar(Cv, vshp(f1c), f1c)
    dc = np.array(page.evaluate("([midi, ti, spot, sr, hand]) => Array.from(window.PhaseDesk.mallet.barNote('vibraphone', midi, ti, spot, sr, hand).data)", [60, 9, "off", 48000, 0]))
    f_c, al_c = partial(dc, 48000, 10 * f1c, 0.03, 0.3, 0.01)
    okv2 = check("M5 ring of the fundamental and two partials", abs(al_a / Tv["a_s"] - 1) <= 0.02 and abs(al_b / Bv["al"][1] - 1) <= 0.02 and abs(al_c / Bc["al"][2] - 1) <= 0.02
                 and abs(cents(f_a, f1)) <= 1 and abs(cents(f_b, 4 * f1)) <= 1 and abs(cents(f_c, 10 * f1c)) <= 1,
                 f"{al_a:.4f}, {al_b:.4f} and {al_c:.3f} per second; tube and law give {Tv['a_s']:.4f}, {Bv['al'][1]:.4f} and {Bc['al'][2]:.3f} (a ring of {6.908 / Tv['a_s']:.1f} s)")
    okv3 = check("M5 rejects the bar without its tube", abs(al_a / Bv["al"][0] - 1) > 0.02, f"the bare bar's rate is {abs(al_a / Bv['al'][0] - 1) * 100:.0f} % out")
    wood = Cv["gammaB"] / 2 + 440e-9 * (2 * np.pi * 10 * f1c) ** 2 / 2
    okv3b = check("M5 rejects the wooden bar's loss law", abs(al_c / wood - 1) > 0.02, f"wood's law would give {wood:.1f} per second at {10 * f1c:.0f} Hz")
    f1 = 440.0; Sv = vshp(f1); Bv = R.bar(Cv, Sv, f1); Tv = R.tube(Cv, Sv, Bv, f1)
    # through the engine
    pv = patch(root=69, v0={"inst": "vibraphone", "decay": 2.4}, v1={"on": False})
    info = run(page, "render", {"name": "ml", "patch": pv, "dur": 13, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0")
    ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]
    t0 = ev[0][1]; n0 = int(round(t0 * SR))
    y, I = R.note(Cv, Sv, f1, 0.6, 0.4, SR)
    y = y * R.level(Cv, Sv, y, I)
    extra = math.log(1000) / 2.4 - Tv["a_s"]
    tt = np.arange(len(y)) / SR
    y = y * np.exp(-extra * np.minimum(tt, 2.4))
    seg = x[n0:n0 + int(2.3 * SR)].astype(np.float64)
    res = resid_db(seg, y[:len(seg)])
    okv4 = check("M5 first note with the pedal at 2.4 s", res <= -60, f"residual {res:.1f} dB over 2.3 s")
    fd, ald = partial(x, SR, f1, t0 + 0.3, t0 + 2.2, 0.05)
    want_d = math.log(1000) / 2.4
    tail = float(np.max(np.abs(x[int((t0 + 2.45) * SR):int((t0 + 5) * SR)])))
    okv5 = check("M5 the pedal sets the ring", abs(ald / want_d - 1) <= 0.02 and tail == 0, f"rate {ald:.3f} per second, want {want_d:.3f}; silent after 2.45 s: {tail == 0}")
    out["M5"] = {"strikes": rows6, "worst_residual_db": worst6, "marimba_residual_db": badv, "on_pitch_residual_db": bado, "rates": [al_a, al_b, al_c], "engine_residual_db": res, "pedal_rate": ald,
                 "graduated_worst_cents": worst_v, "ratios_by_midi": vtable, "tube_vs_rings": miss_t, "tube_overshoot": over_t,
                 "pass": okv0 and okvt and okvc and okvd and okvr and okvw and all(q["pass"] for q in rows6) and okv1 and okv1b and okv2 and okv3 and okv3b and okv4 and okv5}

    # ---- M6: the motor
    from scipy.signal import lfilter
    disc = m["BARS"]["vibraphone"]["disc"]
    okm0 = check("M6 the disc", disc == 0.4, f"takes {disc} of the mouth's passage when flat (chosen)")
    rows7, worst7 = [], -999.0
    for root, motor in ((57, 4.0), (48, 7.0), (77, 3.0)):
        f1 = 440 * 2 ** ((root - 69) / 12); Sv = vshp(f1); Bv = R.bar(Cv, Sv, f1); Tv = R.tube(Cv, Sv, Bv, f1)
        pm = patch(root=root, v0={"inst": "vibraphone", "decay": 2.4, "motor": motor}, v1={"on": False})
        info = run(page, "render", {"name": "ml", "patch": pm, "dur": 8, "sr": SR, "taps": "voices", "log": True})
        x = load("ml_0"); ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]; t0 = ev[0][1]; n0 = int(round(t0 * SR))
        y, I = R.note(Cv, Sv, f1, 0.6, 0.4, SR); lv = R.level(Cv, Sv, y, I)
        tt = np.arange(len(y)) / SR; damp = np.exp(-(math.log(1000) / 2.4 - Tv["a_s"]) * np.minimum(tt, 2.4))
        nn = int(2.3 * SR); seg = x[n0:n0 + nn].astype(np.float64)

        def turned(speed, lag=True):
            cover = disc * np.abs(np.sin(2 * np.pi * (speed / 2) * np.arange(n0 + nn) / SR))     # how much of the mouth the disc covers, from the shaft's start
            r = math.exp(-(Tv["a_f"] - Tv["a_s"]) / SR)
            way_in = 1 - (lfilter([1 - r], [1, -r], cover) if lag else cover)
            gate = ((1 - cover) * way_in)[n0:]
            return ((y[:nn] - I["tube"][:nn]) + I["tube"][:nn] * gate) * lv * damp[:nn]

        res = resid_db(seg, turned(motor)); worst7 = max(worst7, res)
        bad_speed = resid_db(seg, turned(motor * 1.02)); bad_lag = resid_db(seg, turned(motor, False))
        okr = res <= -60 and bad_speed > -60 and bad_lag > -60
        rows7.append({"midi": root, "motor": motor, "residual_db": res, "wrong_speed_db": bad_speed, "no_lag_db": bad_lag, "pass": bool(okr)})
        check(f"M6 midi {root} at {motor:.0f} pulses a second", okr, f"residual {res:.1f} dB over 2.3 s; a shaft 2 % fast {bad_speed:.1f} dB, a tube that follows at once {bad_lag:.1f} dB; tube answers at {Tv['a_f'] - Tv['a_s']:.0f} a second")
    out["M6"] = {"notes": rows7, "worst_residual_db": worst7, "pass": okm0 and all(q["pass"] for q in rows7)}

    # ---- M7: the kalimba
    import tine_ref as TR
    Ck = m["BARS"]["kalimba"]
    KAL = dict(E=200e9, rho=7850, b=0.006, h=0.001, tip=0.094, gammaB=2, eta=0, radK=38, radF=1130, radP=2.4, boardF=340, boardQ=2.6, pull=0.0015, at=0.96, tauSoft=2e-3, tauHard=2e-5)   # steel from the handbook, size chosen; tip, losses, box and the nail fitted (calibration/kalimba_fit.py)
    okk0 = check("M7 kalimba constants", all(Ck[k] == v for k, v in KAL.items()), "steel from the handbook; size chosen; tip weight, losses, box and nail as fitted")
    TR.setup(Ck["tip"])
    JS_TINE = """([f, h, x, sr]) => { const r = window.PhaseDesk.mallet.tineRender('kalimba', f, h, x, sr, {}); return { out: Array.from(r.out), gain: r.gain, w: Array.from(r.w), L: r.L }; }"""
    r = page.evaluate(JS_TINE, [440.0, 0.5, 0.96, 48000])
    rat = [r["w"][k] / r["w"][0] for k in range(3)]; book = [(TR.ROOTS[k] / TR.ROOTS[0]) ** 2 for k in range(3)]; grid = TR.grid_ratios()
    e_book = max(abs(cents(a, b)) for a, b in zip(rat, book)); e_grid = max(abs(cents(a, b)) for a, b in zip(rat, grid))
    okk1 = check("M7 a clamped strip's partials", e_book <= 0.01 and e_grid <= 1, f"1 : {rat[1]:.3f} : {rat[2]:.2f} with the fitted weight at the tip; the frequency equation's roots within {e_book:.1e} cents, the strip on a grid within {e_grid:.2f}")
    okk1b = check("M7 rejects a bare strip's partials", abs(cents(rat[1], 6.267)) > 1, f"without the weight the second partial would be at 6.27, {abs(cents(rat[1], 6.267)):.0f} cents away")
    rows8, worst8 = [], -999.0
    for midi, hard, xk in ((53, 0.2, 0.96), (69, 0.6, 0.96), (84, 0.9, 0.9)):
        f1 = 440 * 2 ** ((midi - 69) / 12)
        r = page.evaluate(JS_TINE, [f1, hard, xk, 48000]); y, g, I = TR.note(Ck, f1, hard, xk, 48000)
        res = resid_db(np.array(r["out"]), y); okc = res <= -60 and len(r["out"]) == len(y) and abs(r["gain"] / g - 1) < 0.001
        worst8 = max(worst8, res); rows8.append({"midi": midi, "hard": hard, "residual_db": res, "pass": bool(okc)})
        check(f"M7 midi {midi} thumb {hard:.1f}", okc, f"residual {res:7.1f} dB over {len(y) / 48000:.2f} s; tine {I['L'] * 100:.1f} cm, let go in {I['tau'] * 1000:.2f} ms")
        if midi == 69:
            slow = dict(Ck, tauSoft=Ck["tauSoft"] * 1.05, tauHard=Ck["tauHard"] * 1.05); yb, _, _ = TR.note(slow, f1, hard, xk, 48000); badk = resid_db(np.array(r["out"]), yb)
    okk2 = check("M7 rejects a slower thumb", badk > -60, f"letting go 5 % slower: residual {badk:.1f} dB")
    pk = patch(root=69, v0={"inst": "kalimba", "decay": 1.0}, v1={"on": False})
    info = run(page, "render", {"name": "ml", "patch": pk, "dur": 6, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0"); ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]; n0 = int(round(ev[0][1] * SR))
    y, g, I = TR.note(Ck, 440.0, 0.6, 0.96, SR); tt = np.arange(len(y)) / SR
    y = y * g * np.exp(-(math.log(1000) / 1.0 - I["a1"]) * np.minimum(tt, 1.0))
    seg = x[n0:n0 + int(0.95 * SR)].astype(np.float64); res = resid_db(seg, y[:len(seg)])
    okk3 = check("M7 first note through the engine", res <= -60, f"residual {res:.1f} dB over 0.95 s with the damper at 1 s")
    out["M7"] = {"plucks": rows8, "worst_residual_db": worst8, "ratios": rat, "book_cents": e_book, "grid_cents": e_grid, "slow_thumb_db": badk, "engine_residual_db": res,
                 "pass": okk0 and okk1 and okk1b and all(q["pass"] for q in rows8) and okk2 and okk3}

    # ---- M8: claves
    import clave_ref as CR
    Cc = m["BARS"]["claves"]
    CLV = dict(E=20e9, rho=1000, d=0.025, shear=9.8, gammaB=96, eta=455e-9, striker=0.92, grip=2, at=0.42, hit=0.3, kSoft=1e8, kHard=5e9)   # wood, size, striker and contact chosen; shear and the two losses fitted to the VCSL claves
    okc0 = check("M8 claves constants", all(Cc[k] == v for k, v in CLV.items()), "wood, size, striker and contact chosen; shear and losses as fitted")
    JS_CLV = """([f, h, x, sr]) => { const r = window.PhaseDesk.mallet.claveRender('claves', f, h, x, sr, {}); return { out: Array.from(r.out), gain: r.gain, w: Array.from(r.w), wB: Array.from(r.wB), L: r.L, still: r.still, contact: r.contact }; }"""
    fD7 = 440 * 2 ** ((98 - 69) / 12); r = page.evaluate(JS_CLV, [fD7, 0.6, 0.42, 48000]); st = CR.stick(Cc, fD7, 1.0)
    e_w = max(abs(cents(a, b)) for a, b in zip(r["w"], st["w"])); thin = (CR.ROOTS[1] / CR.ROOTS[0]) ** 2
    okc1 = check("M8 a thick stick", e_w <= 0.01 and abs(r["L"] / st["L"] - 1) < 1e-9, f"D7: {st['L'] * 100:.1f} cm long, partials 1 : {r['w'][1] / r['w'][0]:.3f} : {r['w'][2] / r['w'][0]:.2f}; against the formula {e_w:.1e} cents")
    okc1b = check("M8 rejects a thin bar", abs(cents(r["w"][1] / r["w"][0], thin)) > 1, f"a thin bar would ring at {thin:.2f}, {abs(cents(r['w'][1] / r['w'][0], thin)):.0f} cents away")
    rows9, worst9 = [], -999.0
    for midi, hard, xk in ((98, 0.6, 0.42), (86, 0.2, 0.42), (103, 0.9, 0.36)):
        f1 = 440 * 2 ** ((midi - 69) / 12); r = page.evaluate(JS_CLV, [f1, hard, xk, 48000])
        y, I = CR.note(Cc, m["AIR"]["c"], m["MALLET"]["v0"], f1, hard, xk, 48000, len(r["out"]) / 48000)
        res = resid_db(np.array(r["out"]), y); okq = res <= -60 and r["still"] == 0
        worst9 = max(worst9, res); rows9.append({"midi": midi, "hard": hard, "residual_db": res, "pass": bool(okq)})
        check(f"M8 midi {midi} stick {hard:.1f}", okq, f"residual {res:7.1f} dB over {len(y) / 48000:.2f} s; the sticks touch for {r['contact'] * 1000:.2f} ms")
        if midi == 98:
            yb, _ = CR.note(dict(Cc, shear=0.0), m["AIR"]["c"], m["MALLET"]["v0"], f1, hard, xk, 48000, len(r["out"]) / 48000); badc = resid_db(np.array(r["out"]), yb)
    okc2 = check("M8 rejects sticks that do not shear", badc > -60, f"residual {badc:.1f} dB")
    pc = patch(root=98, v0={"inst": "claves", "decay": 3.0}, v1={"on": False})
    info = run(page, "render", {"name": "ml", "patch": pc, "dur": 4, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0"); ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]; n0 = int(round(ev[0][1] * SR))
    rr = page.evaluate(JS_CLV, [fD7, 0.6, 0.42, SR]); y, _ = CR.note(Cc, m["AIR"]["c"], m["MALLET"]["v0"], fD7, 0.6, 0.42, SR, len(rr["out"]) / SR)
    y = y * (0.4 / np.max(np.abs(y))); seg = x[n0:n0 + len(y) - int(0.006 * SR)].astype(np.float64); res = resid_db(seg, y[:len(seg)])
    okc3 = check("M8 first note through the engine", res <= -60, f"residual {res:.1f} dB over {len(seg) / SR:.2f} s, peak {np.max(np.abs(seg)):.3f}")
    out["M8"] = {"blows": rows9, "worst_residual_db": worst9, "no_shear_db": badc, "engine_residual_db": res, "pass": okc0 and okc1 and okc1b and all(q["pass"] for q in rows9) and okc2 and okc3}

    # ---- M9: woodblock
    import block_ref as BR
    Cb = m["BARS"]["woodblock"]
    BLK = dict(E=13.9e9, rho=705, eR=0.132, gLR=0.111, nu=0.424, wide=0.2424, thick=0.23, Q=28, at=0.8, beater=0.02, kSoft=5e6, kHard=5e8)   # maple cited (USDA Wood Handbook); wide and Q fitted to the VCSL woodblock; thick, at, beater and contact chosen
    okb0 = check("M9 woodblock constants", all(Cb[k] == v for k, v in BLK.items()), "maple as cited; proportion and ring as fitted; size, beater and contact chosen")
    JS_BLK = """([f, h, x, sr]) => { const M = window.PhaseDesk.mallet, r = M.blockRender('woodblock', f, h, x, sr, {}), S = M.blockShape('woodblock'); return { out: Array.from(r.out), gain: r.gain, w: Array.from(r.w), al: Array.from(r.al), ph: Array.from(r.ph), L: r.L, b: r.b, h: r.h, M: r.M, still: r.still, contact: r.contact, lam: Array.from(S.lam), node: S.node }; }"""
    fF6 = 440 * 2 ** ((89 - 69) / 12); r = page.evaluate(JS_BLK, [fF6, 0.6, 0.5, 48000]); nb = len(r["lam"])
    lam_same, shape_b = BR.modes(Cb); lam_big, _ = BR.modes(Cb, 18, 10, 24); Bb = BR.block(Cb, fF6, lam_same[0])
    e_same = max(abs(cents(math.sqrt(a), math.sqrt(b))) for a, b in zip(r["lam"], lam_same[:nb])); e_big = max(abs(cents(math.sqrt(a / r["lam"][0]), math.sqrt(b / lam_big[0]))) for a, b in zip(r["lam"], lam_big[:nb]))
    ratb = [math.sqrt(v / r["lam"][0]) for v in r["lam"]]
    okb1 = check("M9 a tongue of maple", nb == BR.MODES and e_same <= 0.01 and e_big <= 5 and abs(r["L"] / Bb["L"] - 1) < 1e-9 and abs(r["M"] / Bb["M"] - 1) < 1e-9,
                 f"F6: {r['L'] * 100:.1f} x {r['b'] * 100:.1f} cm, {r['h'] * 1000:.1f} mm thick, {r['M'] * 1000:.0f} g; partials 1 : {ratb[1]:.3f} : {ratb[2]:.3f} : {ratb[3]:.2f}; against the reference {e_same:.1e} cents, against 180 shapes {e_big:.2f} cents")
    okb1a = check("M9 the fitted proportion", abs(ratb[2] - 2.223) <= 0.005, f"second partial of a middle blow at {ratb[2]:.4f} times the note (measured 2.223)")
    lam_iso, _ = BR.modes(dict(Cb, eR=1.0, gLR=1 / (2 * (1 + Cb["nu"])))); iso = math.sqrt(lam_iso[2] / lam_iso[0])
    okb1b = check("M9 rejects wood without grain", abs(cents(ratb[2], iso)) > 1, f"a plate as stiff across as along would ring at {iso:.2f}, {abs(cents(ratb[2], iso)):.0f} cents away")
    xs_n = np.linspace(0.05, 0.45, 4001); vn = shape_b(2, xs_n, np.full_like(xs_n, Cb["at"])); i0 = int(np.flatnonzero(vn[:-1] * vn[1:] < 0)[0]); node_ref = xs_n[i0] + (xs_n[i0 + 1] - xs_n[i0]) * vn[i0] / (vn[i0] - vn[i0 + 1])
    rn = page.evaluate(JS_BLK, [fF6, 0.6, r["node"], 48000])
    okb1c = check("M9 middle and node", abs(r["ph"][1]) <= 1e-9 and abs(r["ph"][3]) <= 1e-9 and abs(rn["ph"][2]) <= 1e-6 and abs(r["node"] - node_ref) <= 1e-6 and abs(r["ph"][2]) > 1,
                  f"a middle blow moves the twisting partials by {max(abs(r['ph'][1]), abs(r['ph'][3])):.1e}; a blow at {r['node']:.4f} of the length moves the second partial by {abs(rn['ph'][2]):.1e} (at the middle {abs(r['ph'][2]):.2f})")
    rows10, worst10 = [], -999.0
    for midi, hard, xk in ((89, 0.6, 0.5), (77, 0.2, 0.4), (96, 1.0, 0.04)):
        f1 = 440 * 2 ** ((midi - 69) / 12); r = page.evaluate(JS_BLK, [f1, hard, xk, 48000])
        y, _ = BR.note(Cb, m["AIR"], Cb["beater"], m["MALLET"]["v0"], f1, hard, xk, 48000, len(r["out"]) / 48000)
        res = resid_db(np.array(r["out"]), y); okq = res <= -60 and r["still"] == 0
        worst10 = max(worst10, res); rows10.append({"midi": midi, "hard": hard, "at": xk, "residual_db": res, "pass": bool(okq)})
        check(f"M9 midi {midi} beater {hard:.1f} at {xk:.2f}", okq, f"residual {res:7.1f} dB over {len(y) / 48000:.3f} s; the beater touches for {r['contact'] * 1000:.2f} ms")
        if midi == 89:
            yb, _ = BR.note(Cb, m["AIR"], 1.1 * Cb["beater"], m["MALLET"]["v0"], f1, hard, xk, 48000, len(r["out"]) / 48000); badb = resid_db(np.array(r["out"]), yb)
    okb2 = check("M9 rejects a heavier beater", badb > -60, f"residual {badb:.1f} dB")
    pb = patch(root=89, v0={"inst": "woodblock", "spot": "center", "decay": 3.0}, v1={"on": False})
    info = run(page, "render", {"name": "ml", "patch": pb, "dur": 4, "sr": SR, "taps": "voices", "log": True})
    x = load("ml_0"); ev = [e for e in info["log"] if e[0] == 0 and e[4] >= 0]; n0 = int(round(ev[0][1] * SR))
    rr = page.evaluate(JS_BLK, [fF6, 0.6, 0.5, SR]); y, _ = BR.note(Cb, m["AIR"], Cb["beater"], m["MALLET"]["v0"], fF6, 0.6, 0.5, SR, len(rr["out"]) / SR)
    y = y * (0.4 / np.max(np.abs(y))); seg = x[n0:n0 + len(y) - int(0.006 * SR)].astype(np.float64); res = resid_db(seg, y[:len(seg)])
    okb3 = check("M9 first note through the engine", res <= -60, f"residual {res:.1f} dB over {len(seg) / SR:.3f} s, peak {np.max(np.abs(seg)):.3f}")
    out["M9"] = {"blows": rows10, "worst_residual_db": worst10, "ratios": ratb, "same_basis_cents": e_same, "large_basis_cents": e_big, "heavier_beater_db": badb, "engine_residual_db": res,
                 "pass": okb0 and okb1 and okb1a and okb1b and okb1c and all(q["pass"] for q in rows10) and okb2 and okb3}

print("MALLET TEST:", "PASS" if allok else "FAIL")
save("result_mallet", {"pass": allok, "parts": out})

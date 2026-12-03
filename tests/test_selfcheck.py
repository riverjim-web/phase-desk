"""Can the tests fail? Each check is fed something wrong on purpose and must reject it."""
from fractions import Fraction as F
import numpy as np
from common import session, run, load, db, hp_peak, save
import importlib, sys

out = {}
with session() as page:
    # 1. null test with one strike partial changed from 3.01x to 4x
    run(page, "nullTest", {"dur": 20, "overrides": [{"path": "voices.1.strike", "val": "soft"}]})
    ref, new = load("null_ref_L"), load("null_new_L")
    d = new.astype(np.float64) - ref
    r = db(np.max(np.abs(d)) / np.max(np.abs(ref)))
    out["null_rejects_wrong_partial"] = {"residual_db": r, "rejected": bool(r > -60)}
    print(f"null test, one partial wrong: residual {r:.1f} dB -> {'rejected' if r > -60 else 'NOT rejected'}")
    # 3. click measure on real output: a hard cut must exceed the limit, a 20 ms fade must not
    run(page, "render", {"name": "sc", "preset": "tide", "dur": 6, "sr": 44100, "taps": "out"})
x = load("sc_0").astype(np.float64)
base = hp_peak(x, 44100)
limit = max(2 * base, 1e-3)
n = int(3.0 * 44100) + int(np.argmax(np.abs(x[int(3.0 * 44100):int(3.2 * 44100)])))
hard = x.copy(); hard[n:] = 0
t = np.arange(len(x) - n) / 44100
soft = x.copy(); soft[n:] *= np.exp(-t / 0.02)
ph, ps = hp_peak(hard, 44100), hp_peak(soft, 44100)
out["click_measure"] = {"limit_dbfs": db(limit), "hard_cut_dbfs": db(ph), "smoothed_cut_dbfs": db(ps), "hard_rejected": bool(ph > limit), "smoothed_accepted": bool(ps <= limit)}
print(f"click measure: limit {db(limit):.1f} dBFS, hard cut {db(ph):.1f} -> {'rejected' if ph > limit else 'NOT rejected'}, 20 ms fade {db(ps):.1f} -> {'accepted' if ps <= limit else 'NOT accepted'}")

# 2. timing: the Classic audio against a schedule 0.03 percent fast
SR = 22050
x = load("t1_1")
nz = np.flatnonzero(np.abs(x) > 1e-7)
starts = np.concatenate(([0], np.flatnonzero(np.diff(nz) > int(0.010 * SR)) + 1))
au = nz[starts] / SR
D = F(30 * 10000, 160 * 10000 + 480)
xi = D / (1 + D / 20)
ex = np.array([float(F(1, 10) + k * xi) for k in range(len(au))])
err = float(np.max(np.abs(au - ex)))
out["timing_rejects_wrong_tempo"] = {"max_err_ms": err * 1e3, "rejected": bool(err > 1e-3)}
print(f"timing, schedule 0.03% fast: max error {err * 1e3:.1f} ms -> {'rejected' if err > 1e-3 else 'NOT rejected'}")
ok = out["null_rejects_wrong_partial"]["rejected"] and out["click_measure"]["hard_rejected"] and out["click_measure"]["smoothed_accepted"] and out["timing_rejects_wrong_tempo"]["rejected"]
print("SELF CHECK:", "PASS" if ok else "FAIL")
save("result_selfcheck", {"pass": bool(ok), **out})

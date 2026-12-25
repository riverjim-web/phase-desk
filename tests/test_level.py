"""Level test: each preset rendered through the full output chain for two minutes from unison (the loudest alignment).
Pass: sample peak under -1 dBFS. Also reported: 4x oversampled peak, the level before the ceiling, RMS, oscillator count."""
import sys

import numpy as np
from scipy import signal
from common import session, run, load, db, save

DUR = 120
SR = 44100
LIMIT = 10 ** (-1 / 20)
names = {"classic": "Classic", "tide": "Slow Tide", "stair": "Stair Trio", "engine": "Engine Room", "machines": "Two Machines", "rosewood": "Rosewood", "alloy": "Alloy", "tines": "Tines", "sticks": "Sticks", "blocks": "Blocks", "lag": "Time Lag", "rounds": "Rounds", "lantern": "Lantern"}
out = {}
allok = True
with session() as page:
    for key in (sys.argv[1:] or names):
        info = run(page, "render", {"name": "lvl_" + key, "preset": key, "dur": DUR, "sr": SR, "taps": "outpre"})
        ch = [load(f"lvl_{key}_{c}") for c in range(4)]
        fin = np.stack(ch[:2])
        prec = np.stack(ch[2:])
        peak = float(np.max(np.abs(fin)))
        tp = float(max(np.max(np.abs(signal.resample_poly(c.astype(np.float64), 4, 1))) for c in ch[:2]))
        pre = float(np.max(np.abs(prec)))
        rms = float(np.sqrt(np.mean(fin.astype(np.float64) ** 2)))
        over = float(np.mean(np.abs(prec) > 0.7))
        ok = peak < LIMIT
        allok = allok and ok
        out[key] = {"peak_dbfs": db(peak), "true_peak_dbfs": db(tp), "pre_ceiling_peak_dbfs": db(pre), "rms_dbfs": db(rms),
                    "share_of_samples_in_knee": over, "max_live_osc": info["maxOsc"], "stolen": info["stolen"], "render_s": info["ms"] / 1000, "pass": bool(ok)}
        print(f"{names[key]:12s} peak {db(peak):6.2f} dBFS  4x peak {db(tp):6.2f}  before ceiling {db(pre):6.2f}  rms {db(rms):6.2f}  "
              f"in knee {over * 100:.3f}%  osc max {info['maxOsc']}  stolen {info['stolen']}  render {info['ms'] / 1000:.1f}s  {'ok' if ok else 'FAIL'}")
print("LEVEL TEST:", "PASS" if allok else "FAIL")
save("result_level", {"pass": allok, "limit_dbfs": -1.0, "presets": out})

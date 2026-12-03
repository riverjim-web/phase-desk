"""Null test: the Classic preset against the original Phase, both tapped before any master processing.
Pass: residual below -60 dB relative to the original (peak and RMS), over one full phase cycle."""
import numpy as np
from common import session, run, load, db, save

DUR = 170  # one full cycle is 8 notes x 20 s = 160 s

with session() as page:
    info = run(page, "nullTest", DUR)

res = {}
worst = -400.0
for ch in "LR":
    ref, new = load(f"null_ref_{ch}"), load(f"null_new_{ch}")
    d = new.astype(np.float64) - ref.astype(np.float64)
    pk = db(np.max(np.abs(d)) / np.max(np.abs(ref)))
    rms = db(np.sqrt(np.mean(d * d)) / np.sqrt(np.mean(ref.astype(np.float64) ** 2)))
    res[ch] = {"ref_peak": float(np.max(np.abs(ref))), "new_peak": float(np.max(np.abs(new))), "resid_peak_db": pk, "resid_rms_db": rms,
               "identical_samples": int(np.sum(new == ref)), "samples": int(len(ref))}
    worst = max(worst, pk, rms)
    print(f"{ch}: ref peak {np.max(np.abs(ref)):.4f}  new peak {np.max(np.abs(new)):.4f}  residual peak {pk:.1f} dB  rms {rms:.1f} dB  bit-identical {np.sum(new == ref)}/{len(ref)}")
ok = worst < -60
print(f"NULL TEST: {'PASS' if ok else 'FAIL'}  worst residual {worst:.1f} dB (limit -60), render {info['ms']/1000:.1f} s for {DUR} s of audio")
save("result_null", {"pass": bool(ok), "worst_db": worst, "channels": res, "dur": DUR})

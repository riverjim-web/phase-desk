"""Brightness: the model's 4x, 10x and knock levels across pitch for each mallet, against the three recorded mallets."""
import sys, json, os, pickle
import numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mallet_ref as R
from measure import note
real = json.load(open(sys.argv[2])); over = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
tag = sys.argv[4] if len(sys.argv) > 4 else 'a'
C = dict(E=9.29e9, rho=782.0, b=0.04, h=0.02, gammaB=5.87, eta=436e-9, depth=0.6, width=0.524098, power=3.173226, tubeR=0.02, gap=0.53, tubeQx=28.0,
         kSoft=3e5, kHard=4.2e8, mSoft=0.03, mHard=0.012, v0=1.5, lift0=0.008, lift1=0.01, jRef=0.06, c=343.0, air=1.2, earAlong=0.25, earUp=0.6, modes=12, spots=dict(center=0.5, off=0.4, node=-1, edge=0.04))
C.update(over); x = over.get('x', 0.4)
S = R.shape(C); sr = 48000
midis = list(range(48, 88, 3)); cache = f"{os.path.dirname(sys.argv[2])}/model_{tag}.pkl"
if os.path.exists(cache): M = pickle.load(open(cache, 'rb'))
else:
    M = {}
    for ti in range(16):
        for m in midis:
            f1 = real[f"yarn.mf.{m}"]['f1']
            y, I = R.note(C, S, f1, ti / 15, x, sr)
            y = np.concatenate([np.zeros(int(0.05 * sr)), y, np.zeros(int(1.3 * sr))])
            M[(ti, m)] = note(y, sr, 0.05, f1)
    pickle.dump(M, open(cache, 'wb'))
def vec(d):
    g = lambda p: d[p]['level_db'] if d.get(p) else np.nan
    return np.array([max(g('p2'), -50), max(g('p3'), -50), max(d.get('knock_db', np.nan), -50)])
print('constants override:', over)
for mal in ('yarn.mf', 'cord.mf', 'rubber.mf'):
    errs = []
    for ti in range(16):
        e = [vec(M[(ti, m)]) - vec(real[f"{mal}.{m}"]) for m in midis]
        errs.append(np.nanmedian(np.abs(np.array(e))))
    ti = int(np.argmin(errs))
    print(f"\n{mal}: best mallet {ti}/15 (median abs error {errs[ti]:.1f} dB; neighbours {np.round(errs[max(0,ti-2):ti+3],1)})")
    print("  midi   4x real/model    10x real/model    knock real/model    peak ms real/model")
    for m in midis:
        a, b = vec(real[f"{mal}.{m}"]), vec(M[(ti, m)])
        print(f"  {m:3d}   {a[0]:+6.1f} / {b[0]:+6.1f}   {a[1]:+6.1f} / {b[1]:+6.1f}   {a[2]:+6.1f} / {b[2]:+6.1f}     {real[f'{mal}.{m}']['rise_ms']:6.1f} / {M[(ti, m)]['rise_ms']:6.1f}")

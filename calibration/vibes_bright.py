"""Which mallet the recorded vibraphone was played with: the model's 4x, 10x and knock levels for every head, measured like the
recordings (calibration/vibes.py), against the recorded notes. Also how the fundamental starts: time to its peak and how much is there early.
usage: vibes_bright.py <tests dir> <iowa_vibraphone.json> <cuts.json> <cache dir> [json of constants to change] [strike spot, default 0.47]"""
import sys, json, os, pickle, hashlib, warnings
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mallet_ref as R
from vibes import vnote
warnings.simplefilter('ignore')
real = json.load(open(sys.argv[2])); CUTS = json.load(open(sys.argv[3])); over = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}; X = float(sys.argv[6]) if len(sys.argv) > 6 else 0.47   # just off the center, where the recordings are matched best (0.4, 0.45, 0.47 and 0.5 were tried)
C0 = dict(E=70e9, rho=2700.0, b=0.05, h=0.0127, gammaB=2.9, eta=0.0, gamma1=0.76, radK=27.5, radF=2500.0, radP=6.4, depth=0.6, width=0.524098, power=3.173226, cuts=CUTS['cuts'], cutFrom=CUTS['from'],
          tubeR=0.025, gap=0.31, tubeQx=190.0, tubeEnd=1.6, tubeFlat=33.0, tubeFlatP=0.54, dipole=0.0138, kSoft=3e5, kHard=4.2e8, mSoft=0.03, mHard=0.012, v0=1.5, pSoft=2.25, pHard=1.5, dref=8e-4, lift0=0.008, lift1=0.01, jRef=0.06,
          c=343.0, air=1.2, earAlong=0.25, earUp=0.6, modes=12, spots=dict(center=0.5, off=0.4, node=-1, edge=0.04))
C0.update(over)
midis = list(range(48, 90, 3)); heads = list(range(1, 16)); sr = 48000
def one(a):
    ti, m = a; f1 = real[str(m)]['f1']; C = R.cut(C0, 440 * 2 ** ((m - 69) / 12)); S = R.shape(C)
    y, I = R.note(C, S, f1, ti / 15, X, sr, dur=2.6)
    return a, vnote(np.concatenate([np.zeros(int(0.1 * sr)), y]), sr, 0.1, m, 2.6, fguess=f1)
def vec(d):
    g = lambda p: d[p]['level_db'] if d.get(p) else np.nan
    return np.array([max(g('second'), -50), max(g('third'), -50), max(d.get('knock_db', np.nan), -50)])
if __name__ == '__main__':
    tag = hashlib.md5(json.dumps([C0, X], sort_keys=True).encode()).hexdigest()[:10]; cache = f"{sys.argv[4]}/vibes_{tag}.pkl"
    if os.path.exists(cache): M = pickle.load(open(cache, 'rb'))
    else:
        with Pool(8) as p: M = dict(p.map(one, [(ti, m) for ti in heads for m in midis]))
        pickle.dump(M, open(cache, 'wb'))
    print('constants changed:', over, ' strike at', X)
    errs = [np.nanmedian(np.abs(np.array([vec(M[(ti, m)]) - vec(real[str(m)]) for m in midis]))) for ti in heads]
    ti = heads[int(np.argmin(errs))]
    print('median distance from the recording by head (dB):', ' '.join(f"{h}:{e:.1f}" for h, e in zip(heads, errs)))
    for h in sorted(set([ti - 1, ti, ti + 1]) & set(heads)):
        E = np.array([vec(M[(h, m)]) - vec(real[str(m)]) for m in midis]); lo = np.array([m < 70 for m in midis])
        print(f"head {h}{' (closest)' if h == ti else ''}: model minus recording, median below A#4 / above: 4x {np.nanmedian(E[lo, 0]):+5.1f} / {np.nanmedian(E[~lo, 0]):+5.1f};  10x {np.nanmedian(E[lo, 1]):+5.1f} / {np.nanmedian(E[~lo, 1]):+5.1f};  knock {np.nanmedian(E[lo, 2]):+5.1f} / {np.nanmedian(E[~lo, 2]):+5.1f}")
    print(f"\nhead {ti}, note by note (recording / model):\nnote    4x dB           10x dB          knock dB        peak at ms      there early, dB")
    for m in midis:
        a, b = vec(real[str(m)]), vec(M[(ti, m)]); r, q = real[str(m)], M[(ti, m)]
        print(f"{m:3d}   {a[0]:+6.1f} / {b[0]:+6.1f}  {a[1]:+6.1f} / {b[1]:+6.1f}  {a[2]:+6.1f} / {b[2]:+6.1f}   {r['rise_ms']:5.0f} / {q['rise_ms']:5.0f}    {r['early_db']:+5.1f} / {q['early_db']:+5.1f}")

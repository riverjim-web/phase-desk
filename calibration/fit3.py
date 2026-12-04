"""A mallet that loses energy: the model's 4x, 10x and knock levels for several loss values mu, against the three recorded mallets.
Also tries a spring that stiffens faster than Hertz's (force as squeeze to the power p), and the graduated cuts.
usage: fit3.py <tests dir> <iowa_marimba.json> <cache dir> <mu:p,mu:p,...> [cuts.json or -] [json of other constants]"""
import sys, json, os, pickle
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mallet_ref as R
from measure import note
real = json.load(open(sys.argv[2])); mus = [tuple(float(q) for q in v.split(':')) for v in sys.argv[4].split(',')]; over = json.loads(sys.argv[6]) if len(sys.argv) > 6 else {}
CUTS = json.load(open(sys.argv[5])) if len(sys.argv) > 5 and sys.argv[5] != '-' else None
C0 = dict(E=9.29e9, rho=782.0, b=0.04, h=0.02, gammaB=5.9, eta=440e-9, depth=0.6, width=0.524098, power=3.173226, tubeR=0.02, gap=0.53, tubeQx=28.0,
          kSoft=3e5, kHard=4.2e8, mSoft=0.03, mHard=0.012, v0=1.5, lift0=0.008, lift1=0.01, jRef=0.06, c=343.0, air=1.2, earAlong=0.25, earUp=0.6, modes=12, spots=dict(center=0.5, off=0.4, node=-1, edge=0.04))
C0.update(over)
midis = list(range(48, 96, 3)); heads = list(range(1, 13)); sr = 48000
def one(a):
    mu, ti, m = a
    f1 = real[f"yarn.mf.{m}"]['f1']
    C = dict(C0, mu=mu[0])
    if mu[1]: C['pexp'] = mu[1]   # 0 leaves the exponent to pSoft and pHard
    if CUTS: C = R.cut(dict(C, cuts=CUTS['cuts'], cutFrom=CUTS['from']), 440 * 2 ** ((m - 69) / 12))
    S = R.shape(C)
    y, I = R.note(C, S, f1, ti / 15, 0.4, sr)
    y = np.concatenate([np.zeros(int(0.05 * sr)), y, np.zeros(int(1.3 * sr))])
    return a, note(y, sr, 0.05, f1)
def vec(d):
    g = lambda p: d[p]['level_db'] if d.get(p) else np.nan
    return np.array([max(g('p2'), -50), max(g('p3'), -50), max(d.get('knock_db', np.nan), -50)])
if __name__ == '__main__':
    for mu in mus:
        cache = f"{sys.argv[3]}/v2_{mu[0]}_{mu[1]}_{'cuts' if CUTS else 'flat'}_{len(json.dumps(over, sort_keys=True))}.pkl"
        if os.path.exists(cache): M = pickle.load(open(cache, 'rb'))
        else:
            with Pool(8) as p: M = dict(p.map(one, [(mu, ti, m) for ti in heads for m in midis]))
            pickle.dump(M, open(cache, 'wb'))
        print(f"\n=== loss {mu[0]} s/m, exponent {mu[1]}, {'graduated cuts' if CUTS else 'one cut'}")
        for mal in ('yarn.mf', 'cord.mf', 'rubber.mf'):
            errs = [np.nanmedian(np.abs(np.array([vec(M[(mu, ti, m)]) - vec(real[f"{mal}.{m}"]) for m in midis if f"{mal}.{m}" in real]))) for ti in heads]
            ti = heads[int(np.argmin(errs))]
            E = np.array([vec(M[(mu, ti, m)]) - vec(real[f"{mal}.{m}"]) for m in midis if f"{mal}.{m}" in real])
            lo = np.array([m < 70 for m in midis if f"{mal}.{m}" in real])
            print(f"{mal:9s} best head {ti:2d}, median abs error {min(errs):.1f} dB | model minus real, median: 4x {np.nanmedian(E[lo,0]):+5.1f} low {np.nanmedian(E[~lo,0]):+5.1f} high; 10x {np.nanmedian(E[lo,1]):+5.1f} / {np.nanmedian(E[~lo,1]):+5.1f}; knock {np.nanmedian(E[lo,2]):+5.1f} / {np.nanmedian(E[~lo,2]):+5.1f} | by head {np.round(errs,1)}")

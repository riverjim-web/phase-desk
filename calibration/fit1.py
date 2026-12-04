"""Fit the loss constants and the tube to the recordings: ring time of the fundamental, time to its peak, decay of the 4x and 10x partials."""
import sys, json, os
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, sys.argv[1])
import mallet_ref as R
real = json.load(open(sys.argv[2]))
C0 = dict(E=9.29e9, rho=782.0, b=0.04, h=0.02, gammaB=8.0, eta=200e-9, depth=0.6, width=0.524098, power=3.173226, tubeR=0.02, gap=1.0, tubeQx=30.0,
          kSoft=3e5, kHard=4.2e8, mSoft=0.03, mHard=0.012, v0=1.5, lift0=0.008, lift1=0.01, jRef=0.06, c=343.0, air=1.2, earAlong=0.25, earUp=0.6, modes=12, spots=dict(center=0.5, off=0.4, node=-1, edge=0.04))
S = R.shape(C0)
midis = list(range(48, 96))
obs = {}
for m in midis:
    rows = [real[k] for k in (f"yarn.mf.{m}", f"cord.mf.{m}", f"rubber.mf.{m}") if k in real]
    f1 = np.median([r['f1'] for r in rows])
    d1 = np.median([r['decay1'] for r in rows if r['decay1']])
    tp = np.median([r['rise_ms'] for r in rows]) / 1000
    part = []
    for r in rows:
        for p, mult in (('p2', 4), ('p3', 10)):
            q = r.get(p)
            if q and q['decay'] and 3 < q['decay'] < 250 and q['level_db'] > -32 and abs(q['ratio'] / mult - 1) < 0.03: part.append((f1 * q['ratio'], q['decay']))
    obs[m] = dict(f1=f1, d1=d1, tp=tp, part=part)
def model(C, f1):
    B = R.bar(C, S, f1); T = R.tube(C, S, B, f1)
    d = T['a_f'] - T['a_s']; tm = np.log(T['a_f'] / T['a_s']) / d if d > 1e-9 else 1 / T['a_s']
    return T['a_s'], tm, T
def resid(p, show=False):
    C = dict(C0, gammaB=p[0], eta=p[1] * 1e-9, gap=p[2], tubeQx=p[3])
    r = []
    for m in midis:
        o = obs[m]; a_s, tm, T = model(C, o['f1'])
        r.append(np.log(a_s / o['d1']))
        if o['tp'] > 0.012: r.append(0.7 * np.log(tm / o['tp']))     # below 12 ms the measurement's own window sets the number
        for f, d in o['part']: r.append(0.4 * np.log((p[0] / 2 + p[1] * 1e-9 * (2 * np.pi * f) ** 2 / 2) / d))
    return np.array(r)
best = None
for x0 in ([4, 400, 1, 30], [2, 500, 0.6, 60], [6, 300, 1.5, 20], [1, 450, 0.8, 1000]):
    s = least_squares(resid, x0, bounds=([0.2, 50, 0.1, 5], [16, 2000, 3, 1e4]))
    if best is None or s.cost < best.cost: best = s
    print('start', x0, '->', np.round(s.x, 3), 'cost', round(s.cost, 3))
p = best.x; C = dict(C0, gammaB=p[0], eta=p[1] * 1e-9, gap=p[2], tubeQx=p[3])
print('\nfit: gammaB %.2f /s, eta %.0f ns, gap %.2f, tubeQx %.0f   (was 8, 200, 1, 30: cost %.2f -> %.2f)' % (p[0], p[1], p[2], p[3], 0.5 * np.sum(resid([8, 200, 1, 30]) ** 2), best.cost))
print('midi   f1    T60 real/fit/old    peak ms real/fit/old   tubeQ')
for m in midis[::3]:
    o = obs[m]; a, tm, T = model(C, o['f1']); a0, tm0, _ = model(C0, o['f1'])
    print(f"{m:3d} {o['f1']:7.1f}   {6.908/o['d1']:.2f} / {6.908/a:.2f} / {6.908/a0:.2f}      {o['tp']*1000:5.1f} / {tm*1000:5.1f} / {tm0*1000:5.1f}    {T['Q']:.0f}")
pr = np.array([(f, d) for m in midis for f, d in obs[m]['part']])
for lo, hi in ((500, 1000), (1000, 1600), (1600, 2500), (2500, 4000), (4000, 8000)):
    q = pr[(pr[:, 0] >= lo) & (pr[:, 0] < hi)]
    if len(q): fm = np.median(q[:, 0]); print(f"partials {lo}-{hi} Hz: {len(q):3d}, median decay {np.median(q[:,1]):6.1f}/s; law fit {p[0]/2 + p[1]*1e-9*(2*np.pi*fm)**2/2:6.1f}, old {4 + 200e-9*(2*np.pi*fm)**2/2:6.1f}")

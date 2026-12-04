"""Fit the vibraphone's constants to the recordings (calibration/vibes.py measures them).
 1. how fast the second and third partials die, against their frequency: a floor, a steep rise, a plateau
 2. the tube: how far below its bar it sits, and how fast it answers across pitch (walls, open end, extra loss)
 3. the fundamental: its own loss, what the tube draws from it (the coupling), and how much of it is heard straight from the bar
usage: vibes_fit.py <tests dir> <iowa_vibraphone.json> <cuts.json> [json of constants to hold instead of fitting]
cuts.json is what cuts.py prints after the word TABLE on its last line."""
import sys, json, os, warnings
import numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mallet_ref as R
warnings.simplefilter('ignore')
res = json.load(open(sys.argv[2])); CUTS = json.load(open(sys.argv[3])); hold = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
from vibes import tube_seen
C0 = dict(E=70e9, rho=2700.0, b=0.05, h=0.0127, gammaB=2.9, eta=0.0, gamma1=0.8, radK=23.5, radF=2390.0, radP=6.65, depth=0.6, width=0.524098, power=3.173226, cuts=CUTS['cuts'], cutFrom=CUTS['from'],
          tubeR=0.025, gap=0.2, tubeQx=190.0, tubeEnd=1.6, tubeFlat=33.0, tubeFlatP=0.54, kSoft=3e5, kHard=4.2e8, mSoft=0.03, mHard=0.012, v0=1.5, pSoft=2.25, pHard=1.5, dref=8e-4, lift0=0.008, lift1=0.01, jRef=0.06,
          c=343.0, air=1.2, earAlong=0.25, earUp=0.6, modes=12, spots=dict(center=0.5, off=0.4, node=-1, edge=0.04))
midis = sorted(int(k) for k in res); SH = {}
def shape(m):
    c = R.cut(C0, 440 * 2 ** ((m - 69) / 12)); k = (c['depth'], c['width'])
    if k not in SH: SH[k] = R.shape(c)
    return SH[k]

# 1. the partials. A tuned partial sits on a whole multiple of the pitch, where the recording's own distortion of the fundamental
#    also falls (it shows at 2x, 3x and 5x, 45 to 70 dB down), so a weak partial there, or within the smoothing's reach of one, is left out.
pts = []
for m in midis:
    r = res[str(m)]
    for name in ('second', 'third'):
        p = r.get(name)
        if not p or not p['decay'] or p['level_db'] < -45 or p['fit_s'] < 0.04: continue
        if p['level_db'] < -32 and min(abs(p['ratio'] - h) for h in range(3, 12)) * r['f1'] < 500: continue
        pts.append((p['ratio'] * r['f1'], p['decay']))
P = np.array(sorted(pts))
def law(p, f): u = (f / p[2]) ** p[3]; return p[0] / 2 + p[1] * u / (1 + u)
s1 = least_squares(lambda p: np.log(law(p, P[:, 0]) / P[:, 1]), [2.0, 25, 2400, 5], bounds=([0.1, 5, 800, 1.5], [6, 80, 6000, 12]), loss='soft_l1', f_scale=0.3)
gB, rK, rF, rP = s1.x; r1 = np.log(law(s1.x, P[:, 0]) / P[:, 1])
old = least_squares(lambda p: np.log((p[0] / 2 + p[1] * 1e-9 * (2 * np.pi * P[:, 0]) ** 2 / 2) / P[:, 1]), [1.0, 50], bounds=([0.01, 0.1], [10, 1e4]), loss='soft_l1', f_scale=0.3)
ro = np.log((old.x[0] / 2 + old.x[1] * 1e-9 * (2 * np.pi * P[:, 0]) ** 2 / 2) / P[:, 1])
print(f"1. partials: {len(P)} decays from {P[0, 0]:.0f} to {P[-1, 0]:.0f} Hz")
print(f"   rate = gammaB/2 + radK u/(1+u), u = (f/radF)^radP:  gammaB {gB:.2f}, radK {rK:.1f} /s, radF {rF:.0f} Hz, radP {rP:.2f};  median miss x{np.exp(np.median(np.abs(r1))):.2f}, rms x{np.exp(np.sqrt(np.mean(r1 ** 2))):.2f}")
print(f"   the wood's law gammaB/2 + eta w^2/2 at its best (gammaB {old.x[0]:.2f}, eta {old.x[1]:.0f} ns): median miss x{np.exp(np.median(np.abs(ro))):.2f}, rms x{np.exp(np.sqrt(np.mean(ro ** 2))):.2f}")
for lo, hi in ((500, 1100), (1100, 1700), (1700, 2400), (2400, 3300), (3300, 5000), (5000, 9500)):
    q = P[(P[:, 0] >= lo) & (P[:, 0] < hi)]
    if len(q): print(f"     {lo:5d}-{hi:5d} Hz: {len(q):2d} partials, median {np.median(q[:, 1]):5.1f} /s; law at the middle {law(s1.x, np.sqrt(lo * hi)):5.1f}")
C1 = dict(C0, gammaB=round(gB, 1), radK=round(rK, 1), radF=round(rF, -1), radP=round(rP, 1)); C1.update({k: v for k, v in hold.items() if k in ('gammaB', 'radK', 'radF', 'radP')})

# 2. the tube
seen = [m for m in midis if tube_seen(res[str(m)])]
cents = np.array([res[str(m)]['tube']['cents'] for m in seen]); flat = float(np.median(cents)); C4 = 440 * 2 ** (-9 / 12)
f = np.array([res[str(m)]['tube']['f1'] for m in seen]); d = np.array([res[str(m)]['tube']['rate'] + res[str(m)]['decay1'] for m in seen])
def tube_rate(p, a=C0['tubeR']):
    ka = 2 * np.pi * f * a / 343; return np.pi * f * (1 / p[0] + p[1] * ka * ka / (np.pi * (1 + ka * ka)) + (343 * 3e-5) / (np.pi * a * np.sqrt(f)))
s2 = least_squares(lambda q: np.log(tube_rate(np.exp(q)) / d), np.log([100, 1.5]), loss='soft_l1', f_scale=0.3); Qx, end = np.exp(s2.x); r2 = np.log(tube_rate([Qx, end]) / d)
s2b = least_squares(lambda q: np.log(tube_rate([np.exp(q[0]), 1.0]) / d), np.log([100]), loss='soft_l1', f_scale=0.3); r2b = np.log(tube_rate([np.exp(s2b.x[0]), 1.0]) / d)
print(f"2. tubes: {len(seen)} of {len(midis)} seen clearly (notes {seen[0]} to {seen[-1]})")
fc = np.array([res[str(m)]['tube']['f1'] for m in seen])
sf = least_squares(lambda p: np.log(p[0] * (fc / C4) ** p[1] / cents), [36, 0.5], loss='soft_l1', f_scale=0.3); rf = np.log(sf.x[0] * (fc / C4) ** sf.x[1] / cents)
print(f"   below their bars by {flat:.1f} cents (median; quartiles {np.percentile(cents, 25):.0f} and {np.percentile(cents, 75):.0f}); one value misses by x{np.exp(np.median(np.abs(np.log(flat / cents)))):.2f} in the median")
print(f"   more for the shorter tubes: tubeFlat {sf.x[0]:.1f} cents at C4, rising as pitch to the power tubeFlatP {sf.x[1]:.2f}; median miss x{np.exp(np.median(np.abs(rf))):.2f}")
print(f"   answering rate = pi f (1/tubeQx + tubeEnd x open end + walls): tubeQx {Qx:.0f}, tubeEnd {end:.2f}; median miss x{np.exp(np.median(np.abs(r2))):.2f}  (with a bare pipe end, tubeEnd 1: tubeQx {np.exp(s2b.x[0]):.0f}, miss x{np.exp(np.median(np.abs(r2b))):.2f})")
C2 = dict(C1, tubeFlat=round(sf.x[0]), tubeFlatP=round(sf.x[1], 2), tubeQx=round(Qx, -1), tubeEnd=round(end, 1)); C2.update({k: v for k, v in hold.items() if k in ('tubeFlat', 'tubeFlatP', 'tubeQx', 'tubeEnd')})

# 3. the fundamental: ring of all notes; share of direct sound where the tube is seen
def parts(C, m):
    S = shape(m); f1 = res[str(m)]['f1']; B = R.bar(C, S, f1); T = R.tube(C, S, B, f1); D = R.weights(C, S, B); w = B['w'][0]
    Gt = T['gap'] * T['Sc'] * w ** 2 * T['Mrad'] * T['phic'] / (2 * T['Mtot'] * np.hypot(C['earAlong'], C['earUp']))
    return T, abs(Gt / T['dd']) / abs(D[0] * w), B
ring = lambda p: [np.log(parts(dict(C2, gamma1=p[0], gap=p[1]), m)[0]['a_s'] / res[str(m)]['decay1']) for m in midis]
print("3. the fundamental's ring against the coupling (gap): its own loss refitted for each")
for gap in (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.53):
    s = least_squares(lambda p: ring([p[0], gap]), [0.8], loss='soft_l1', f_scale=0.3); r = np.array(ring([s.x[0], gap]))
    print(f"     gap {gap:.2f}: gamma1 {s.x[0]:.2f}; median miss x{np.exp(np.median(np.abs(r))):.2f}; model/real by octave " + ' '.join(f"{np.exp(np.median(r[a:b])):.2f}" for a, b in ((0, 12), (12, 24), (24, 36), (36, 42))))
s3 = least_squares(ring, [0.8, 0.2], bounds=([0.05, 0.02], [3, 2]), loss='soft_l1', f_scale=0.3); g1, gap = s3.x
if 'gap' in hold: gap = hold['gap']; g1 = least_squares(lambda p: ring([p[0], gap]), [0.8], loss='soft_l1', f_scale=0.3).x[0]
r3 = np.array(ring([g1, gap])); print(f"   fitted together: gamma1 {g1:.2f}, gap {gap:.2f} (the ring alone holds gap loosely); median miss x{np.exp(np.median(np.abs(r3))):.2f}")
C3 = dict(C2, gamma1=round(g1, 2), gap=round(gap, 2)); C3.update({k: v for k, v in hold.items() if k in ('gamma1', 'gap')})
real = np.array([res[str(m)]['tube']['tube'] / res[str(m)]['tube']['direct'] for m in seen])
def share(dip): return np.log(np.array([parts(dict(C3, dipole=dip), m)[1] for m in seen]) / real)
s4 = least_squares(lambda q: share(np.exp(q[0])), [np.log(0.02)], loss='soft_l1', f_scale=0.5); dip = float(np.exp(s4.x[0])); r4 = share(dip); r40 = share(C3['b'])
print(f"   tube against direct sound, {len(seen)} notes: with the bar's width as the path between its faces the model's tube is x{np.exp(np.median(r40)):.2f} of the real one beside the direct sound")
print(f"   a path of {dip * 100:.2f} cm puts the median right (median miss x{np.exp(np.median(np.abs(r4))):.2f}; the notes scatter widely)")
C4 = dict(C3, dipole=round(dip, 4)); C4.update({k: v for k, v in hold.items() if k == 'dipole'})
print("\nnote    ring s: real / model      tube answers /s: real / model    turning Hz: real / model    tube over direct: real / model")
for m in midis[::3]:
    T, ratio, B = parts(C4, m); r = res[str(m)]; q = r['tube']; ok = tube_seen(r)
    print(f"{m:3d}     {6.908 / r['decay1']:5.1f} / {6.908 / T['a_s']:5.1f}            " + (f"{q['rate']:6.1f} / {T['dd'].real:6.1f}             {q['below_hz']:5.2f} / {T['dd'].imag / (2 * np.pi):5.2f}             {q['tube'] / q['direct']:5.1f} / {ratio:5.1f}" if ok else f"     - / {T['dd'].real:6.1f}                 - / {T['dd'].imag / (2 * np.pi):5.2f}                 - / {ratio:5.1f}"))
print("\nCONSTANTS", json.dumps({k: C4[k] for k in ('gammaB', 'gamma1', 'radK', 'radF', 'radP', 'tubeFlat', 'tubeFlatP', 'tubeQx', 'tubeEnd', 'gap', 'dipole')}))

"""The cut under each bar, graduated as on the recorded marimba. The recordings (partials.py) show the third partial tuned to 10x
only up to about C4 and the second to 4x only up to about E5; above those the partials slide down toward a plain bar's.
This fits straight lines to the measured slides and solves a cut for every pitch that puts the partials there: up to A#5 the
arch's depth and width are solved for both partials; above that the arch keeps its width, its depth follows the second partial
and the third falls where it falls (it is too weak in the recordings to measure). A thin bar cannot go below 2.76, so 2.80 is the floor.
usage: cuts.py <tests dir> <iowa_partials.json> [pair]
For another instrument whose lines are already fitted (the vibraphone: calibration/vibes.py), give them instead of the file:
       cuts.py <tests dir> lines:4,79.75,0.05,10,64,0.1412:48:89     (second: held, knee, slope; third: the same; first and last midi note)
Both partials are then solved for every pitch that can be; where the pair cannot be reached the arch keeps its width and follows the second."""
import sys, json
import numpy as np
from scipy.optimize import fsolve, brentq
sys.path.insert(0, sys.argv[1])
import mallet_ref as R
GIVEN = sys.argv[2].split(':') if sys.argv[2].startswith('lines:') else None
P = None if GIVEN else json.load(open(sys.argv[2])); pair = sys.argv[3] if len(sys.argv) > 3 else 'depth,width'
def agreed(midi, key):
    v = [P[f"{mal}.{midi}"][key][0] for mal in ('yarn', 'cord', 'rubber') if key in P[f"{mal}.{midi}"]]
    v = sorted(v)
    return v[1] if len(v) == 3 and (v[1] - v[0] < 0.02 * v[1] or v[2] - v[1] < 0.02 * v[1]) else None   # two mallets agree within 2 %
def line(key, top, lo, hi):
    pts = [(m, agreed(m, key)) for m in range(lo, hi + 1)]; pts = [(m, r) for m, r in pts if r and r < top * 0.99]
    best = None
    for knee in np.arange(lo - 6, lo + 12, 0.25):
        x = np.array([m - knee for m, r in pts]); y = np.array([top - r for m, r in pts]); ok = x > 0
        s = float(np.sum(x[ok] * y[ok]) / np.sum(x[ok] ** 2)); e = float(np.median(np.abs(y[ok] - s * x[ok])))
        if best is None or e < best[0]: best = (e, knee, s, int(ok.sum()))
    return best
FIRST, LAST, BOTH = 48, 96, 82
if GIVEN:
    _, k2, s2, _, k3, s3 = [float(v) for v in GIVEN[1].split(',')]; FIRST, LAST = int(GIVEN[2]), int(GIVEN[3]); BOTH = LAST
else:
    e2, k2, s2, n2 = line('second', 4.0, 76, 95); e3, k3, s3, n3 = line('third', 10.0, 60, 84)
    print(f"second partial: 4 up to midi {k2:.2f}, then falling {s2:.4f} a semitone ({n2} notes, median miss {e2:.3f})")
    print(f"third partial: 10 up to midi {k3:.2f}, then falling {s3:.4f} a semitone ({n3} notes, median miss {e3:.3f})")
    k2, s2, k3, s3 = round(k2, 2), round(s2, 4), round(k3, 2), round(s3, 4)   # the page carries these rounded, so the cuts are solved for the rounded lines
r2 = lambda m: 4.0 if m <= k2 else 4.0 - s2 * (m - k2)
r3 = lambda m: 10.0 if m <= k3 else 10.0 - s3 * (m - k3)
C0 = dict(depth=0.6, width=0.524098, power=3.173226, modes=3)
def ratios(c):
    lam = R.shape(c)['lam']; return np.sqrt(lam[1] / lam[0]), np.sqrt(lam[2] / lam[0])
names = pair.split(','); c = dict(C0); rows = {}
solved_to = None
for m in range(FIRST, LAST + 1):
    ok = 0
    if m <= BOTH and (solved_to is None or solved_to == m - 1 or not GIVEN):
        def f(v):
            cc = dict(c, **dict(zip(names, v)))
            if not (0 < cc['depth'] < 0.95 and 0.05 < cc['width'] <= 1 and 0.3 < cc['power'] < 12): return [9, 9]
            a, b = ratios(cc); return [a - r2(m), b - r3(m)]
        v = fsolve(f, [c[n] for n in names], xtol=1e-11)
        ok = 1 if max(abs(q) for q in f(v)) < 1e-6 else 0
        if ok: c = dict(c, **dict(zip(names, v))); solved_to = m
    if not ok and GIVEN:
        want = max(r2(m), 2.80)
        g = lambda d: ratios(dict(c, depth=d))[0] - want
        if g(c['depth']) > 1e-9: c = dict(c, depth=brentq(g, 0.0, c['depth'], xtol=1e-12))
        ok = 2
    elif m > BOTH:
        want = max(r2(m), 2.80)
        g = lambda d: ratios(dict(c, depth=d))[0] - want
        if g(c['depth']) > 1e-9: c = dict(c, depth=brentq(g, 0.0, c['depth'], xtol=1e-12))
        ok = 1
    a, b = ratios(c); rows[m] = [round(c['depth'], 8), round(c['width'], 8), round(c['power'], 6)]
    print(f"{m:3d} want {r2(m):.3f} {r3(m) if m <= BOTH else float('nan'):6.3f}  got {a:.4f} {b:.4f}  depth {c['depth']:.4f} width {c['width']:.4f} power {c['power']:.4f} {'' if ok == 1 else 'second only' if ok == 2 else 'NOT SOLVED'}")
print('TABLE', json.dumps({'from': FIRST, 'second': [4.0, round(k2, 2), round(s2, 4)], 'third': [10.0, round(k3, 2), round(s3, 4)], 'both': solved_to if GIVEN else BOTH, 'cuts': [rows[m][:2] for m in range(FIRST, LAST + 1)]}))

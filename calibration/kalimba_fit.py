"""Fit the kalimba to the measured notes (calibration/kalimba.py).
 1. the weight at the tine's tip that puts the second partial where the recordings have it
 2. how fast the note and its second partial die, against frequency: a floor, a rise and a plateau
 3. the box and the thumb, from how strong the second partial starts beside the note
usage: kalimba_fit.py <kalimba json>"""
import sys, json, math
import numpy as np
from scipy.optimize import brentq, least_squares
res = json.load(open(sys.argv[1])); R = sorted(res.values(), key=lambda r: r['f1'])
def roots(mu, n=3): return [brentq(lambda x: 1 + math.cos(x) * math.cosh(x) + mu * x * (math.cos(x) * math.sinh(x) - math.sin(x) * math.cosh(x)), k * math.pi + 0.3, (k + 1) * math.pi + 0.3) for k in range(n)]
# 1
r2 = np.array([r['parts'][0]['ratio'] for r in R if r['parts'][0] and r['f1'] < 900]); r3 = np.array([r['parts'][1]['ratio'] for r in R if r['parts'][1] and r['f1'] < 420])
med2 = float(np.median(r2)); mu = brentq(lambda m: (roots(m)[1] / roots(m)[0]) ** 2 - med2, 0, 0.5); b = roots(mu)
print(f"1. second partial: median {med2:.2f} times the note below 900 Hz (quartiles {np.percentile(r2, 25):.2f}, {np.percentile(r2, 75):.2f}; a bare clamped strip gives 6.27); third {np.median(r3):.1f} below 420 Hz")
print(f"   a weight of {mu:.4f} of the tine's own at its tip gives 1 : {(b[1] / b[0]) ** 2:.2f} : {(b[2] / b[0]) ** 2:.2f}")
# 2
pts = [(r['f1'], r['decay1']) for r in R if r['decay1'] and r['fit1_s'] > 0.15] + [(p['f'], p['decay']) for r in R for p in r['parts'][:1] if p and p['decay'] and p['fit_s'] > 0.04 and p['level_db'] > -25]
P = np.array(sorted(pts)); law = lambda p, f: p[0] / 2 + p[1] * (f / p[2]) ** p[3] / (1 + (f / p[2]) ** p[3])
s = least_squares(lambda p: np.log(law(p, P[:, 0]) / P[:, 1]), [2, 30, 800, 3], bounds=([0.2, 5, 200, 1], [8, 100, 4000, 10]), loss='soft_l1', f_scale=0.4); q = np.log(law(s.x, P[:, 0]) / P[:, 1])
old = lambda f: 2 + 290e-9 * (2 * np.pi * f) ** 2 / 2; qo = np.log(old(P[:, 0]) / P[:, 1])
print(f"2. {len(P)} decays, {P[0, 0]:.0f} to {P[-1, 0]:.0f} Hz: rate = gammaB/2 + radK u/(1+u), u = (f/radF)^radP: gammaB {s.x[0]:.2f}, radK {s.x[1]:.1f}, radF {s.x[2]:.0f}, radP {s.x[3]:.2f}; median miss x{np.exp(np.median(np.abs(q))):.2f} (the guess: x{np.exp(np.median(np.abs(qo))):.2f})")
for f in (110, 200, 400, 700, 1000, 1500, 3000): print(f"     {f:5d} Hz: rings {6.908 / law(s.x, f):5.2f} s")
# 3: the second partial beside the note at the start, as the model has it
def phi(beta, xi): sg = (math.cosh(beta) + math.cos(beta)) / (math.sinh(beta) + math.sin(beta)); u = beta * xi; return math.cosh(u) - math.cos(u) - sg * (math.sinh(u) - math.sin(u)), sg
xs = np.linspace(0, 1, 4001)
def modal(beta): v = np.array([phi(beta, x)[0] for x in xs]); return float(np.trapezoid(v * v, xs)) + mu * phi(beta, 1)[0] ** 2
M = [modal(x) for x in b[:2]]
def level(f1, bf, bq, tau, at=0.96):
    out = []
    for k in range(2):
        f = f1 * (b[k] / b[0]) ** 2; w = 2 * np.pi * f; a = law(s.x, f); u = f / bf; box = u * u / math.sqrt((1 - u * u) ** 2 + (u / bq) ** 2)
        p, sg = phi(b[k], at); G = p / M[k]; A = G / w ** 2 - G / (1 / tau ** 2 - 2 * a / tau + w ** 2)
        out.append(abs(box * 2 * sg * b[k] ** 3 * A))
    return 20 * math.log10(out[1] / out[0])
L = [(r['f1'], max(r['parts'][0]['level_db'], -35)) for r in R if r['parts'][0] and r['f1'] < 1000]
def miss(p): return [max(level(f, p[0], p[1], math.exp(p[2])), -35) - d for f, d in L]
best = min((least_squares(miss, [bf, 6, math.log(t)], bounds=([80, 1.5, math.log(2e-5)], [900, 30, math.log(5e-3)]), loss='soft_l1', f_scale=6) for bf in (150, 250, 400, 600) for t in (1e-4, 5e-4)), key=lambda z: z.cost)
bf, bq, tau = best.x[0], best.x[1], math.exp(best.x[2]); m = np.array(miss(best.x)); m0 = np.array(miss([250, 6, math.log(2.2e-4)]))
print(f"3. second partial at the start, {len(L)} notes below 1 kHz: box at {bf:.0f} Hz, sharpness {bq:.1f}, thumb lets go in {tau * 1000:.2f} ms: median miss {np.median(np.abs(m)):.1f} dB (the guess, head 9: {np.median(np.abs(m0)):.1f} dB)")
print("   note Hz: recorded / model dB   " + '  '.join(f"{f:.0f}: {d:+.0f}/{level(f, bf, bq, tau):+.0f}" for f, d in L[::2]))
print("CONSTANTS", json.dumps(dict(tip=round(mu, 4), gammaB=round(s.x[0], 2), radK=round(s.x[1], 1), radF=round(s.x[2], -1), radP=round(s.x[3], 1), boardF=round(bf, -1), boardQ=round(bq, 1), tau_ms=round(tau * 1000, 3))))

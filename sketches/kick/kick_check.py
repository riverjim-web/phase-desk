"""The same drum written a second way: full matrices for the air's mass and spring, scipy's own integrator (DOP853)
in place of fixed Runge-Kutta steps. The inside microphone is worked out by splines in time and Gauss's rule over the
skin, where the reference uses one short filter a mode; that filter averages over a sample, which dulls the top a
little (about 2 % at 5 kHz), so its pass line was set at -40 dB before the first run, not -60. Compares with kick_ref.render, writes reference hits for the page's check, and
shows that a wrong input is told apart. usage: python -I kick_check.py [out.json]"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kick_ref as kr
from scipy.integrate import solve_ivp
from scipy.special import jn_zeros, j0, j1
np.seterr(all='ignore')
def second(P):
    P = dict(kr.DEFAULT, **P); a, L, N, sig = P['a'], P['L'], P['N'], P['sigma']; A = np.pi * a * a; j = jn_zeros(0, N); j11 = jn_zeros(1, 1)[0]
    Nn = np.pi * a * a * j1(j) ** 2; Vn = 2 * np.pi * a * a * j1(j) / j; k2 = (j / a) ** 2; N11 = np.pi * a * a / 2 * j0(j11) ** 2; k211 = (j11 / a) ** 2
    disc = lambda k: 2 * j1(k * P['bB']) / (k * P['bB']); cn = j0(j / a * P['r0']) * disc(j / a); c11 = j1(j11 / a * P['r0']) * disc(j11 / a)
    n = 2 * N + 1; vb = np.zeros(n); vr = np.zeros(n); vb[:N] = Vn; vr[N:2 * N] = Vn
    M = np.diag(np.concatenate([sig * Nn, sig * Nn, [sig * N11]])) + kr.RHO * L / A * (np.outer(vb, vb) / 3 + np.outer(vr, vr) / 3 + np.outer(vb, vr) / 6 + np.outer(vr, vb) / 6) + P['kext'] * kr.RHO * a ** 3 / A ** 2 * (np.outer(vb, vb) + np.outer(vr, vr))
    Kair = kr.RHO * kr.C ** 2 / (A * L) * np.outer(vr - vb, vr - vb); Db = np.zeros(n); Dr = np.zeros(n); Db[:N] = k2 * Nn; Db[2 * N] = k211 * N11; Dr[N:2 * N] = k2 * Nn
    wb2 = k2 * P['Tb'] / sig; g = np.concatenate([P['gam'] + P['damp'] + P['eta'] * wb2, P['gam'] + P['damp'] + P['eta'] * wb2 * P['tau'], [P['gam'] + P['damp'] + P['eta'] * k211 * P['Tb'] / sig]])
    Cm = np.diag(2 * g * np.concatenate([sig * Nn, sig * Nn, [sig * N11]])) + P['Rmono'] * np.outer(vr - vb, vr - vb) + P['Rdip'] * np.outer(vr + vb, vr + vb)
    cw = np.zeros(n); cw[:N] = cn; cw[2 * N] = c11; Mi = np.linalg.inv(M); Tb0 = P['tune'] * P['Tb']; Tr0 = Tb0 * P['tau']
    def rhs(t, y):
        q, xB, v, vB = y[:n], y[n], y[n + 1:2 * n + 1], y[2 * n + 1]
        Tb = Tb0 + P['G'] * (Db * q * q).sum() / (2 * A); Tr = Tr0 + P['G'] * (Dr * q * q).sum() / (2 * A)
        comp = xB - cw @ q; F = P['KB'] * comp ** P['pB'] if comp > 0 else 0.0
        acc = Mi @ (-(Tb * Db + Tr * Dr) * q - Kair @ q - Cm @ v + F * cw)
        return np.concatenate([v, [vB], acc, [-F / P['mB']]])
    y0 = np.zeros(2 * n + 2); y0[-1] = P['v0']; t = np.arange(int(P['dur'] * P['sr'])) / P['sr']
    sol = solve_ivp(rhs, (0, t[-1]), y0, method='DOP853', t_eval=t, rtol=1e-10, atol=1e-13, max_step=1e-4)
    acc = np.array([rhs(0, sol.y[:, i])[n + 1:2 * n + 1] for i in range(len(t))]); Ab = acc @ vb; Ar = acc @ vr; db = P['d'] + L + a; lag = int(round((db - P['d']) / kr.C * P['sr']))
    out = kr.RHO / (4 * np.pi) * (Ar / P['d'] - np.concatenate([np.zeros(lag), Ab[:len(Ab) - lag]]) / db) + P['w11'] * acc[:, 2 * N]
    # the inside microphone by another route: splines through each mode's acceleration in time, and Gauss's rule along R
    from scipy.interpolate import CubicSpline
    z = P['zin']; Rmax = np.sqrt(a * a + z * z); gx, gw = np.polynomial.legendre.leggauss(600); R = z + (gx + 1) / 2 * (Rmax - z); wR = gw * (Rmax - z) / 2
    J = j0(np.outer(j / a, np.sqrt(np.maximum(R * R - z * z, 0)))); tau = (R - z) / kr.C; pin = np.zeros(len(t))
    for m in range(N):
        cs = CubicSpline(np.concatenate([[-1.0, -1e-9], t]), np.concatenate([[0.0, 0.0], acc[:, m]]))
        pin += kr.RHO * (cs(t[:, None] - tau[None, :]) * (J[m] * wR)[None, :]).sum(axis=1)
    return out, pin + kr.RHO * kr.C ** 2 / (A * L) * (sol.y[:n].T @ (vb - vr))
db = lambda x, ref: 20 * np.log10(np.sqrt(((x - ref) ** 2).mean() / (ref ** 2).mean()) + 1e-30)
CASES = [('as recorded, medium', dict(v0=3.0)), ('as recorded, hard', dict(v0=6.0)), ('low and damped, hard', dict(v0=6.0, tune=0.42, damp=20.0)), ('soft', dict(v0=0.3))]
out = {}; ok = True
for name, P in CASES:
    P = dict(P, dur=0.5); a, st = kr.render(P, True); b, bin_ = second(P); r = db(a, b); ri = db(st['pin'], bin_); ok &= r < -60 and ri < -40
    out[name] = dict(P=P, peak=float(np.abs(a).max()), x=[float('%.6g' % v) for v in a], xin=[float('%.6g' % v) for v in st['pin']])
    print('%-24s the two versions differ by %.1f dB outside (pass line -60) and %.1f dB inside (pass line -40)' % (name, r, ri))
wrong = db(kr.render(dict(v0=6.0, dur=0.5, G=kr.DEFAULT['G'] * 1.05)), second(dict(v0=6.0, dur=0.5))[0]); print('a stretch stiffness 5 %% off is told apart: %.1f dB (must be above -60)' % wrong); ok &= wrong > -60
wrong = db(kr.render(dict(v0=3.0, dur=0.5, mB=0.105)), second(dict(v0=3.0, dur=0.5))[0]); print('a beater 5 %% heavier is told apart: %.1f dB (must be above -60)' % wrong); ok &= wrong > -60
wrong = db(kr.render(dict(v0=3.0, dur=0.5, zin=0.06), True)[1]['pin'], second(dict(v0=3.0, dur=0.5))[1]); print('an inside microphone 1 cm further off is told apart: %.1f dB (must be above -40)' % wrong); ok &= wrong > -40
print('PASS' if ok else 'FAIL')
if len(sys.argv) > 1: json.dump(out, open(sys.argv[1], 'w'))

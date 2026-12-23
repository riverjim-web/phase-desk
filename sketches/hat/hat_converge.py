"""Does the reference hold still when its own grids are made finer? And is the listener's gain for a ringing mode what a
direct sum of Rayleigh's integral gives? usage: python -I hat_converge.py"""
import sys, os, warnings, numpy as np
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr
db = lambda x, ref: 20 * np.log10(np.sqrt(((x - ref) ** 2).mean() / (ref ** 2).mean()) + 1e-30)
B = hr.build({}); base = {k: hr.strike(B, pedal=p, dur=0.25)[0] for k, p in (('closed', 1.0), ('open', 0.0))}
print('%d modes, %d taps' % (len(B['f']), B['ntap']))
for lab, over, sover in (('radius points 128 -> 256', dict(nr=256), {}), ('steps round 256 -> 512', dict(nth=512), {}), ('time step 768 -> 1536 kHz', {}, dict(step=1536000)), ('filter taps 255 -> 511', {}, dict(fir=511))):
    B2 = hr.build(over) if over else B
    print('%-28s closed %.1f dB, open %.1f dB' % (lab, db(hr.strike(B2, pedal=1.0, dur=0.25, **sover)[0], base['closed']), db(hr.strike(B2, pedal=0.0, dur=0.25, **sover)[0], base['open'])))
# the listener's gain for a freely ringing mode, by a direct sum over a much finer grid, against the filter's answer
P = B['P']; a = P['a']; gx, gw = np.polynomial.legendre.leggauss(600); x = (gx + 1) / 2; wx = gw / 2; nth = 1024; th = np.arange(nth) * 2 * np.pi / nth; psi = np.radians(P['psi'])
L = np.array([P['R0'] * np.sin(psi) * np.cos(P['thL']), P['R0'] * np.sin(psi) * np.sin(P['thL']), P['R0'] * np.cos(psi)])
def dist(xx): return np.sqrt((np.outer(xx, np.cos(th)) * a - L[0]) ** 2 + (np.outer(xx, np.sin(th)) * a - L[1]) ** 2 + L[2] ** 2)
Rd = dist(x); Ri = dist(2 - x); dA = np.outer(x * wx, np.full(nth, 2 * np.pi / nth)) * a * a; kap, modes = hr.disc_modes(P)
# the reference's own Rmin, from its own grid
gx2, gw2 = np.polynomial.legendre.leggauss(P['nr']); x2 = (gx2 + 1) / 2; th2 = np.arange(P['nth']) * 2 * np.pi / P['nth']
def dist2(xx): return np.sqrt((np.outer(xx, np.cos(th2)) * a - L[0]) ** 2 + (np.outer(xx, np.sin(th2)) * a - L[1]) ** 2 + L[2] ** 2)
Rmin = min(dist2(x2).min(), dist2(2 - x2).min()); worst = 0; rows = []
w = 2 * np.pi * B['f']; gam = hr.loss(P, B['f']); s = -gam + 1j * np.sqrt(w * w - gam * gam); G = (B['H'] * np.exp(-np.outer(s, np.arange(B['ntap']) / P['mid']))).sum(axis=1)
for i in (0, 40, 400, 900, 1500, len(modes) - 1):       # round shapes (no twins) are easiest to pair up: pick modes with m = 0
    pass
m0 = [(j, lam, c) for j, (m, lam, f0, c) in enumerate(modes) if m == 0]; idx0 = [k for k in range(len(B['m'])) if B['m'][k] == 0]
for (j, lam, c), k in list(zip(m0, idx0))[::3]:
    Rr = hr.shape(0, lam, c, x); val = hr.RHO_AIR / (2 * np.pi) * ((Rr[:, None] * (np.exp(-s[k] * (Rd - Rmin) / hr.C_AIR) / Rd - P['back'] * np.exp(-(1 - x) * a / P['backl'])[:, None] * np.exp(-s[k] * (Ri - Rmin) / hr.C_AIR) / Ri)) * dA).sum()
    rows.append((B['f'][k], 20 * np.log10(abs(G[k]) / abs(val)), np.degrees(np.angle(G[k] / val))))
print('round modes: the filter\'s gain against a direct sum on a finer grid (Hz: dB, degrees): ' + '  '.join('%.0f: %+.2f, %+.1f' % r for r in rows))

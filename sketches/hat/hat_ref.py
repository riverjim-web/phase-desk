"""A cymbal, modelled: a thin flat bronze disc with a free edge, struck by a wooden stick. Reference version (numpy, scipy).

Every mode of the disc up to fmax is found from the plate equation (Bessel functions, the free edge's two conditions).
Real cymbals are not perfectly round, so each pair of twin modes (cos and sin of the same number of diameters) is split a
little and turned to a random angle. The stick is a mass on a Hertz spring; stick and modes are stepped together while
they touch, then every mode rings freely.

The listener: Rayleigh's integral for a disc set in a wall. Every patch of the disc is heard a little later the further
it is from the listener, so each mode has a short filter (its shape sorted by distance). While the stick is on the disc,
and for a moment after, each mode's acceleration is passed through its filter in full: that is where the tick of the
blow comes from, since a mode pushed at pitches far above its own radiates much better than when it rings. Once every
mode is ringing freely its filter is a single gain and delay at its own pitch, and the rest is written in closed form.
See DEFAULT for where each number comes from."""
import numpy as np
from scipy.special import jv, jvp, ive
from scipy.optimize import brentq
C_AIR, RHO_AIR = 343.0, 1.2
DEFAULT = dict(
    a=0.1778, h=0.5e-3,          # 14 inches across (chosen: the usual size); 0.5 mm thick (fitted, with backl below, to the ring's level against the blow; a real top is thicker at the bell and weighs about twice this disc)
    E=1.05e11, rho=8700.0, nu=0.34,   # bell bronze, from memory of handbooks; not looked up
    fmax=20000.0,
    split=0.004, seed=1,         # twins split by about this fraction, turned at random: chosen
    ms=0.0007, K=8e7, v0=3.0,    # stick: only its tip counts in so short a touch, 0.7 g, and its Hertz stiffness: both fitted to the closed hit's spectrum above 2 kHz; speed m/s
    rs=0.93,                     # where the stick lands, as a fraction of the radius: 1.2 cm in from the rim (fitted to the blow's spectrum)
    g0=1.0, g1=0.30,             # ring: each mode dies at g0 + g1 * (f / 1 kHz) per second: fitted to the open hat
    pedal=0.0, p0=22.0, p1=0.0, pf=5000.0,     # the pedal adds pedal * p0 per second to every mode: fitted to the closed hat's ring (about 0.3 s)
    rim=3.5, rimq=0.6,           # both fitted to the closed hit's ring, band by band (rimq: the share rises as (f / 5 kHz) to this power). Closed, the rim is pressed on a second cymbal and what each mode loses there is partly heard: a mode adds sound in proportion to the square root of its energy times rim * sqrt(pedal), at a random phase. A fitted stand-in for the clash of two cymbals, which is not modelled
    R0=0.6, psi=50.0, thL=0.6,   # listener: 60 cm from the centre, 50 degrees off the axis, 0.6 rad round from the stick: chosen
    back=1.0, backl=0.03,        # no wall round a real cymbal: near the rim each patch is heard with its mirror image in the rim, sign reversed, fading over backl metres from the rim (back 0: a disc set in a wall)
    sr=48000, dur=1.0, step=768000, contact=0.002, mid=192000,   # mid: the rate the blow's sound is worked at before it is brought down to sr
    nr=128, nth=256, fir=255)    # Gauss points along the radius and steps round the disc for every integral; taps of the filter that brings mid down to sr
def _edge(m, lam, nu):
    """The free edge's two conditions for J_m(k r) and for I_m(k r) e^(-k a), at r = a = 1 (so k = lam)."""
    J = jv(m, lam); Jp = jvp(m, lam); I = ive(m, lam); Ip = 0.5 * (ive(m - 1, lam) + ive(m + 1, lam))
    def MV(u, up, s):
        M = s * lam * lam * u - (1 - nu) * (lam * up - m * m * u)
        V = s * lam ** 3 * up - (1 - nu) * m * m * (lam * up - u)
        return M, V
    MJ, VJ = MV(J, Jp, -1.0); MI, VI = MV(I, Ip, 1.0)
    return MJ * VI - MI * VJ, -MJ / MI
def disc_modes(P):
    """Every (m, n) below fmax: lam = k a, frequency, edge coefficient c (shape J_m(k r) + c I_m(k r) e^(-k a))."""
    kap = np.sqrt(P['E'] * P['h'] ** 2 / (12 * P['rho'] * (1 - P['nu'] ** 2))); lmax = P['a'] * np.sqrt(2 * np.pi * P['fmax'] / kap); out = []
    for m in range(0, 400):
        xs = np.arange(max(0.3, m * 0.5), lmax + 0.02, 0.02); g = np.array([_edge(m, x, P['nu'])[0] for x in xs]); found = 0
        for i in np.where(np.sign(g[:-1]) != np.sign(g[1:]))[0]:
            lam = brentq(lambda x: _edge(m, x, P['nu'])[0], xs[i], xs[i + 1], xtol=1e-12)
            if lam < 1.0 and m < 2: continue            # the disc moving or tilting as a whole
            if lam > lmax: continue                     # above fmax (the scan runs a little past it so that nothing just below is missed)
            out.append((m, lam, kap * lam * lam / (2 * np.pi * P['a'] ** 2), _edge(m, lam, P['nu'])[1])); found += 1
        if not found and m > 2: break
    return kap, out
def shape(m, lam, c, x):
    """Radial shape at x = r / a."""
    return jv(m, lam * x) + c * ive(m, lam * x) * np.exp(lam * (x - 1.0))
def lcg(seed):
    """A small random number generator that the page can repeat exactly: uniform in [0, 1)."""
    st = [seed & 0xFFFFFFFF]
    def u(): st[0] = (st[0] * 1664525 + 1013904223) & 0xFFFFFFFF; return st[0] / 4294967296.0
    return u
def fir_down(P):
    """Low-pass for bringing the blow from mid down to sr: a sinc cut at 0.47 of sr under a Blackman window, unit gain at zero."""
    L = P['fir']; k = np.arange(L) - (L - 1) / 2; fc = 0.47 * P['sr'] / P['mid']
    h = 2 * fc * np.sinc(2 * fc * k) * (0.42 + 0.5 * np.cos(2 * np.pi * k / (L - 1)) + 0.08 * np.cos(4 * np.pi * k / (L - 1)))
    return h / h.sum()
def build(P):
    """Modes with twins: frequency, mass, pull of the stick's point, and the listener's complex gain for each."""
    P = dict(DEFAULT, **P); a = P['a']; kap, modes = disc_modes(P); rnd = lcg(P['seed']); rnd2 = lcg(P['seed'] + 7)
    gx, gw = np.polynomial.legendre.leggauss(P['nr']); x = (gx + 1) / 2; wx = gw / 2       # r / a from 0 to 1
    nth = P['nth']; th = np.arange(nth) * 2 * np.pi / nth
    X = np.outer(x, np.cos(th)) * a; Y = np.outer(x, np.sin(th)) * a; psi = np.radians(P['psi'])
    L = np.array([P['R0'] * np.sin(psi) * np.cos(P['thL']), P['R0'] * np.sin(psi) * np.sin(P['thL']), P['R0'] * np.cos(psi)])
    Rd = np.sqrt((X - L[0]) ** 2 + (Y - L[1]) ** 2 + L[2] ** 2); dA = np.outer(x * wx, np.full(nth, 2 * np.pi / nth)) * a * a
    Xi = np.outer(2 - x, np.cos(th)) * a; Yi = np.outer(2 - x, np.sin(th)) * a; Ri = np.sqrt((Xi - L[0]) ** 2 + (Yi - L[1]) ** 2 + L[2] ** 2); Rmin = min(Rd.min(), Ri.min())   # each patch's mirror image in the rim
    d = (Rd - Rmin) / C_AIR * P['mid']; k0 = np.floor(d).astype(int).ravel(); fr = (d - np.floor(d)).ravel(); wgt = (RHO_AIR / (2 * np.pi) * dA / Rd).ravel()
    db = (Ri - Rmin) / C_AIR * P['mid']; kb = np.floor(db).astype(int).ravel(); fb = (db - np.floor(db)).ravel(); ntap = max(kb.max(), k0.max()) + 2
    wim = (RHO_AIR / (2 * np.pi) * dA / Ri * np.outer(np.exp(-(1 - x) * a / P['backl']), np.ones(nth))).ravel() * P['back']
    f, M, phi, H, mm, rph = [], [], [], [], [], []
    for m, lam, f0, c in modes:
        Rr = shape(m, lam, c, x); Rs = shape(m, lam, c, P['rs']); I2 = (Rr * Rr * x * wx).sum() * a * a
        if m == 0: parts = [(f0, 2 * np.pi * I2, Rs, np.ones(nth))]
        else:
            al = rnd() * 2 * np.pi; u1 = max(rnd(), 1e-12); u2 = rnd(); eps = abs(np.sqrt(-2 * np.log(u1)) * np.cos(2 * np.pi * u2) * P['split'])
            parts = [(f0 * (1 - eps / 2), np.pi * I2, Rs * np.cos(m * al), np.cos(m * (th - al))), (f0 * (1 + eps / 2), np.pi * I2, -Rs * np.sin(m * al), np.sin(m * (th - al)))]
        for fi, Ii, ph, ang in parts:
            v = (np.outer(Rr, ang)).ravel() * wgt     # each patch's share, put at its delay (shared between the two nearest taps)
            u = (np.outer(Rr, ang)).ravel() * wim
            h = np.bincount(k0, v * (1 - fr), ntap) + np.bincount(k0 + 1, v * fr, ntap) - np.bincount(kb, u * (1 - fb), ntap) - np.bincount(kb + 1, u * fb, ntap)
            f.append(fi); M.append(P['rho'] * P['h'] * Ii); phi.append(ph); H.append(h); mm.append(m); rph.append(rnd2())
    return dict(P=P, kap=kap, f=np.array(f), M=np.array(M), phi=np.array(phi), H=np.array(H), m=np.array(mm), rph=np.array(rph), ntap=ntap)   # in the order found: by diameters, then circles, twins together
def loss(P, f): return P['g0'] + P['g1'] * f / 1000.0 + P['pedal'] * (P['p0'] + P['p1'] * np.minimum(1.0, f / P['pf']))
def strike(B, **over):
    """One hit. Returns the sound at the listener (sr) and a few facts about the blow."""
    P = dict(B['P'], **over); f, M, phi, H = B['f'], B['M'], B['phi'], B['H']; w = 2 * np.pi * f; gam = loss(P, f); n = len(f); ntap = H.shape[1]
    dt = 1.0 / P['step']; ns = int(P['contact'] * P['step']); dec = P['step'] // P['mid']; q = np.zeros(n); v = np.zeros(n); xs = 0.0; vs = P['v0']
    w2 = w * w; wd = np.sqrt(np.maximum(w2 - gam * gam, 1e-9)); s = -gam + 1j * wd; Fs = np.zeros(ns); nm = ns // dec; tail = ntap + 64
    acc = np.zeros((n, nm + tail))
    def force(q, xs): d = xs - (phi * q).sum(); return P['K'] * d ** 1.5 if d > 0 else 0.0
    def deriv(q, v, xs, vs): F = force(q, xs); return v, -w2 * q - 2 * gam * v + F * phi / M, vs, -F / P['ms'], F
    for i in range(ns):
        k1 = deriv(q, v, xs, vs); Fs[i] = k1[4]
        if i % dec == 0: acc[:, i // dec] = k1[1]
        k2 = deriv(q + .5 * dt * k1[0], v + .5 * dt * k1[1], xs + .5 * dt * k1[2], vs + .5 * dt * k1[3])
        k3 = deriv(q + .5 * dt * k2[0], v + .5 * dt * k2[1], xs + .5 * dt * k2[2], vs + .5 * dt * k2[3])
        k4 = deriv(q + dt * k3[0], v + dt * k3[1], xs + dt * k3[2], vs + dt * k3[3])
        q = q + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]); v = v + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        xs += dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]); vs += dt / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3])
    A = (q - 1j * (v + gam * q) / wd) * s * s                      # each mode's acceleration from here on is Re(A e^(s t))
    tm = np.arange(tail) / P['mid']; acc[:, nm:] = (A[:, None] * np.exp(np.outer(s, tm))).real
    nf = 1 << int(np.ceil(np.log2(nm + tail + ntap))); early = np.fft.irfft((np.fft.rfft(acc, nf, axis=1) * np.fft.rfft(H, nf, axis=1)).sum(axis=0), nf)[:nm + tail]
    G = (H * np.exp(-np.outer(s, np.arange(ntap) / P['mid']))).sum(axis=1)   # the filter's answer to a mode ringing freely
    Gr = P['rim'] * np.sqrt(max(P['pedal'], 0.0)) * np.sqrt(M) / w * (f / 5000.0) ** P['rimq'] * np.exp(2j * np.pi * B['rph'])   # the held rim's share
    r = P['mid'] // P['sr']; j1 = (nm + ntap + 8) // r + 1                    # the first output sample left to the closed form
    out = np.zeros(int(P['dur'] * P['sr'])); t = np.arange(len(out)) / P['sr'] - nm / P['mid']; late = np.zeros(len(out)); blk = 64
    for j in range(0, n, blk): late[j1 - 8:] += ((G * A)[j:j + blk, None] * np.exp(np.outer(s[j:j + blk], t[j1 - 8:]))).real.sum(axis=0)
    rimsnd = np.zeros(len(out)); i0 = int(np.ceil(nm / r))                    # the rim's sound, from the moment the stick has left, eased in over a millisecond
    if P['rim'] > 0 and P['pedal'] > 0:
        for j in range(0, n, blk): rimsnd[i0:] += ((Gr * A)[j:j + blk, None] * np.exp(np.outer(s[j:j + blk], t[i0:]))).real.sum(axis=0)
        k = int(0.001 * P['sr']); rimsnd[i0:i0 + k] *= np.linspace(0, 1, k)
    hf = fir_down(P); half = (P['fir'] - 1) // 2; ep = np.concatenate([np.zeros(half), early, np.zeros(half + r)])   # the blow, brought down to sr
    e48 = np.array([(hf * ep[j * r:j * r + P['fir']]).sum() for j in range(j1)])
    out[:j1 - 8] = e48[:j1 - 8]; x = np.linspace(0, 1, 8); out[j1 - 8:j1] = (1 - x) * e48[j1 - 8:j1] + x * late[j1 - 8:j1]; out[j1:] = late[j1:]; out += rimsnd
    touching = Fs > 0
    return out, dict(force=Fs.max(), contact_ms=1000 * touching.sum() / P['step'], still_touching=bool(touching[-1]), stick_leaves=vs, energy=0.5 * (M * (v * v + w2 * q * q)).sum(),
                     seam=float(np.abs(e48[j1 - 8:j1] - late[j1 - 8:j1]).max() / (np.abs(late[j1:j1 + 480]).max() + 1e-30)))
if __name__ == '__main__':
    import time; t0 = time.time(); kap, modes = disc_modes(DEFAULT)
    lam2 = {(m, sum(1 for mm, l, _, _ in modes if mm == m and l < lam)): lam * lam for m, lam, _, _ in modes}
    print('lam^2 of the first modes, (diameters, circles): (2,0) %.3f  (0,1) %.3f  (3,0) %.3f  (1,1) %.3f   [Leissa, nu 0.33: 5.253, 9.084, 12.23, 20.52]' % (lam2[(2, 0)], lam2[(0, 0)], lam2[(3, 0)], lam2[(1, 0)]))
    B = build({}); f = B['f']; print('%d shapes, %d modes with twins, below %.0f Hz; found in %.1f s' % (len(modes), len(f), DEFAULT['fmax'], time.time() - t0))
    A = np.pi * DEFAULT['a'] ** 2; cl = np.sqrt(DEFAULT['E'] / (DEFAULT['rho'] * (1 - DEFAULT['nu'] ** 2)))
    print('modes in each 2 kHz: counted %s ; the plate formula A sqrt(3) / (h c_L) gives %.1f' % (' '.join('%d' % ((f >= lo) & (f < lo + 2000)).sum() for lo in range(0, 20000, 2000)), 2000 * A * np.sqrt(3) / (DEFAULT['h'] * cl)))
    print('lowest: ' + ' '.join('%.0f' % v for v in np.sort(f)[:12]) + ' Hz ; disc weighs %.2f kg' % (DEFAULT['rho'] * DEFAULT['h'] * A))
    t0 = time.time(); p, st = strike(B, dur=0.3); print('a hit at 3 m/s: %s ; %.1f s ; %d taps' % (st, time.time() - t0, B['H'].shape[1]))

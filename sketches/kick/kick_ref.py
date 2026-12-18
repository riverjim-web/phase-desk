"""A kick drum, modelled: two skins, the air between them as one column, a felt beater, and the batter skin stretching.
Reference version (numpy). render(P) returns the sound at the microphone, 48 kHz. See DEFAULT for every number."""
import numpy as np
from scipy.special import jn_zeros, j0, j1
RHO, C = 1.2, 343.0
DEFAULT = dict(
    a=0.254, L=0.3556,          # 20 by 14 inches: chosen (18 and 22 fit the two pitches equally well)
    sigma=0.630, Tb=2329.0,     # solved: the note at 83.4 Hz and the batter's one-diameter mode at 146 Hz
    tau=1.3,                    # resonant skin tighter than the batter by this factor: chosen (jazz practice), see notes
    kext=1.3,                   # outside air carried by each skin, as kext*rho*a^3: chosen between a free disc and a baffled one
    G=3.8e9 * 3.56e-4 / (2 * (1 - 0.38)),   # stretch stiffness E h / (2 (1 - nu)): Mylar's E and nu from memory of its data sheet; 14 mil chosen (two plies), near the solved weight
    N=12,                       # round modes kept on each skin (10 against 14 differ at -54 dB)
    gam=2.3,                    # skins' own loss, 1/s on amplitude: the 146 Hz mode rings about 3 s
    eta=2.0e-6,                 # skins' loss rising with frequency squared: chosen, to bring the band from 250 Hz to 1 kHz near the recorded level
    Rdip=34.14, Rmono=232.83,   # air losses, from losses(): the note rings 0.87 s (fitted); the squeezing mode 0.2 s (chosen)
    tune=1.0, damp=0.0,         # knobs: both skins' tension times tune; damp added to both skins' loss, 1/s
    mB=0.10, KB=2.0e9, pB=2.5,  # beater: 100 g (chosen; the soft hits' dip to 80 Hz agrees with it and not with 250 g), felt stiffness and power chosen
    bB=0.025, r0=0.03,          # beater's contact radius and its distance from the centre: chosen
    v0=3.0,                     # beater speed m/s
    zin=0.05,                   # the inside microphone: on the axis, this far from the batter skin (chosen)
    d=0.10, w11=0.0095,         # microphone: 10 cm in front of the resonant skin (chosen); share of the one-diameter mode (fitted: 16 dB under the note)
    sr=48000, over=1, dur=1.0)  # steps at 48 kHz differ from 192 kHz at -101 dB
def setup(P):
    a, L, N = P['a'], P['L'], P['N']; A = np.pi * a * a; j = jn_zeros(0, N); j11 = jn_zeros(1, 1)[0]
    S = dict(A=A, j=j)
    S['Nn'] = np.pi * a * a * j1(j) ** 2; S['Vn'] = 2 * np.pi * a * a * j1(j) / j; S['k2'] = (j / a) ** 2
    S['N11'] = np.pi * a * a / 2 * j0(j11) ** 2; S['k211'] = (j11 / a) ** 2
    kb = j / a * P['bB']; disc = 2 * j1(kb) / kb; S['cn'] = j0(j / a * P['r0']) * disc
    kb1 = j11 / a * P['bB']; S['c11'] = j1(j11 / a * P['r0']) * 2 * j1(kb1) / kb1
    S['ka'] = RHO * C * C / (A * L); S['a1'] = RHO * L / A / 3 + P['kext'] * RHO * a ** 3 / A ** 2; S['a2'] = RHO * L / A / 6
    w = np.sqrt(S['k2'] * P['Tb'] / P['sigma']); S['gb'] = P['gam'] + P['damp'] + P['eta'] * w ** 2; S['gr'] = P['gam'] + P['damp'] + P['eta'] * w ** 2 * P['tau']
    S['g11'] = P['gam'] + P['damp'] + P['eta'] * S['k211'] * P['Tb'] / P['sigma']
    return S
def render(P, want_state=False):
    P = dict(DEFAULT, **P); S = setup(P); N = P['N']; sig = P['sigma']; Nn, Vn, k2 = S['Nn'], S['Vn'], S['k2']
    dt = 1.0 / (P['sr'] * P['over']); steps = int(P['dur'] * P['sr'] * P['over'])
    D = sig * Nn; gbD = (Vn ** 2 / D).sum(); a1, a2, ka = S['a1'], S['a2'], S['ka']
    det = (1 + gbD * a1) ** 2 - (gbD * a2) ** 2; Tb0 = P['tune'] * P['Tb']; Tr0 = P['tune'] * P['tau'] * P['Tb']; G = P['G']; A = S['A']
    mB, KB, pB = P['mB'], P['KB'], P['pB']; cn, c11 = S['cn'], S['c11']; N11, k211 = S['N11'], S['k211']
    def acc(y):
        qb, qr, q1, xB = y[0:N], y[N:2 * N], y[2 * N], y[2 * N + 1]; vb, vr, v1, vB = y[2 * N + 2:3 * N + 2], y[3 * N + 2:4 * N + 2], y[4 * N + 2], y[4 * N + 3]
        Sb = ((k2 * Nn * qb * qb).sum() + k211 * N11 * q1 * q1) / (2 * A); Sr = (k2 * Nn * qr * qr).sum() / (2 * A)
        Tb = Tb0 + G * Sb; Tr = Tr0 + G * Sr
        comp = xB - (cn * qb).sum() - c11 * q1; F = KB * comp ** pB if comp > 0 else 0.0
        Ub, Ur = (Vn * qb).sum(), (Vn * qr).sum(); dUb, dUr = (Vn * vb).sum(), (Vn * vr).sum()
        pc = ka * (Ur - Ub)                                  # the air squeezed: pushes the batter back and the resonant skin out
        rb = -Tb * k2 * Nn * qb - 2 * S['gb'] * D * vb + Vn * (pc + P['Rmono'] * (dUr - dUb) - P['Rdip'] * (dUr + dUb)) + F * cn
        rr = -Tr * k2 * Nn * qr - 2 * S['gr'] * D * vr - Vn * (pc + P['Rmono'] * (dUr - dUb) + P['Rdip'] * (dUr + dUb))
        sb, sr_ = (Vn * rb / D).sum(), (Vn * rr / D).sum()   # the air's mass: a 2 by 2 solve
        m11, m12 = 1 + gbD * a1, gbD * a2; Ab = (m11 * sb - m12 * sr_) / det; Ar = (m11 * sr_ - m12 * sb) / det
        ab = (rb - Vn * (a1 * Ab + a2 * Ar)) / D; ar = (rr - Vn * (a1 * Ar + a2 * Ab)) / D
        a11 = (-Tb * k211 * N11 * q1 - 2 * S['g11'] * sig * N11 * v1 + F * c11) / (sig * N11)
        return ab, ar, a11, -F / mB, Ab, Ar, F, Tb
    y = np.zeros(4 * N + 4); y[4 * N + 3] = P['v0']; n = 2 * N + 2
    out = np.zeros(steps // P['over']); st = dict(T=[], F=[], w=[], Ab=[], Ar=[], a11=[])
    def f(y):
        r = acc(y); dy = np.empty_like(y); dy[:n] = y[n:]; dy[n:n + N] = r[0]; dy[n + N:n + 2 * N] = r[1]; dy[n + 2 * N] = r[2]; dy[n + 2 * N + 1] = r[3]; return dy, r
    AB = np.zeros((steps // P['over'], N)); Us = np.zeros(steps // P['over'])
    Abs = np.zeros(steps // P['over']); Ars = np.zeros_like(Abs); A11 = np.zeros_like(Abs); Ts = np.zeros_like(Abs); Fs = np.zeros_like(Abs); Ws = np.zeros_like(Abs)
    for i in range(steps):
        k1, r = f(y)
        if i % P['over'] == 0:
            m = i // P['over']
            if m < len(Abs): Abs[m], Ars[m], A11[m], Ts[m], Fs[m], Ws[m] = r[4], r[5], r[2], r[7], r[6], (cn * y[:N]).sum() + c11 * y[2 * N]; AB[m] = r[0]; Us[m] = (Vn * (y[:N] - y[N:2 * N])).sum()
        k2_, _ = f(y + 0.5 * dt * k1); k3, _ = f(y + 0.5 * dt * k2_); k4, _ = f(y + dt * k3)
        y = y + dt / 6 * (k1 + 2 * k2_ + 2 * k3 + k4)
    db = P['d'] + P['L'] + P['a']; lag = int(round((db - P['d']) / C * P['sr']))
    p = RHO / (4 * np.pi) * (Ars / P['d'] - np.concatenate([np.zeros(lag), Abs[:len(Abs) - lag]]) / db) + P['w11'] * A11
    if not want_state: return p
    return p, dict(T=Ts, F=Fs, w=Ws, Ab=Abs, Ar=Ars, a11=A11, pin=inside(P, S, AB, Us))
def inside_taps(P, S):
    """The batter heard from a point on its axis inside the drum. Rayleigh's integral over the skin, ring by ring: a ring
    at radius r is R = sqrt(r^2 + z^2) away, and r dr / R = dR, so the pressure is rho c times the skin's acceleration
    summed over the delays at which each ring is heard. One short filter for each round mode; the travel time z / c is dropped."""
    z, a, sr = P['zin'], P['a'], P['sr']; step = C / sr; M = int(np.ceil((np.sqrt(a * a + z * z) - z) / step + 0.5)) + 1; H = np.zeros((P['N'], M)); sub = 16
    for m in range(M):
        R = z + (m - 0.5 + (np.arange(sub) + 0.5) / sub) * step; ok = (R >= z) & (R <= np.sqrt(a * a + z * z))
        if ok.any(): H[:, m] = RHO * C / sr * (j0(np.outer(S['j'] / a, np.sqrt(np.maximum(R[ok] ** 2 - z * z, 0)))).sum(axis=1) / sub)
    return H
def inside(P, S, AB, Us):
    H = inside_taps(P, S); out = np.zeros(len(AB))
    for n in range(P['N']): out += np.convolve(AB[:, n], H[n])[:len(AB)]
    return out + S['ka'] * Us            # and the boxed air, squeezed when the skins close on each other
def losses(P, t_note=0.87, t_breath=0.40):
    """Set the two air losses so the note rings t_note and the squeezing mode t_breath (to -60 dB), by a small search on the linear system."""
    from scipy.optimize import fsolve
    def rates(Rd, Rm):
        Q = dict(DEFAULT, **P); S = setup(Q); N = Q['N']; D = Q['sigma'] * S['Nn']; Vn = S['Vn']; n = 2 * N
        M = np.diag(np.concatenate([D, D])); vb = np.concatenate([Vn, 0 * Vn]); vr = np.concatenate([0 * Vn, Vn])
        M += S['a1'] * (np.outer(vb, vb) + np.outer(vr, vr)) + S['a2'] * (np.outer(vb, vr) + np.outer(vr, vb))
        K = np.diag(np.concatenate([Q['tune'] * Q['Tb'] * S['k2'] * S['Nn'], Q['tune'] * Q['tau'] * Q['Tb'] * S['k2'] * S['Nn']])) + S['ka'] * np.outer(vr - vb, vr - vb)
        Cm = np.diag(np.concatenate([2 * S['gb'] * D, 2 * S['gr'] * D])) + Rm * np.outer(vr - vb, vr - vb) + Rd * np.outer(vr + vb, vr + vb)
        Z = np.zeros((n, n)); Mi = np.linalg.inv(M); ev = np.linalg.eigvals(np.block([[Z, np.eye(n)], [-Mi @ K, -Mi @ Cm]]))
        ev = ev[ev.imag > 0]; ev = ev[np.argsort(ev.imag)]; return ev
    if t_note is None: return dict(Rdip=DEFAULT['Rdip'], Rmono=DEFAULT['Rmono']), rates(dict(DEFAULT, **P)['Rdip'], dict(DEFAULT, **P)['Rmono'])
    def eq(x): ev = rates(abs(x[0]), abs(x[1])); return [-ev[0].real - 6.908 / t_note, -ev[1].real - 6.908 / t_breath]
    x = fsolve(eq, [50.0, 200.0]); ev = rates(abs(x[0]), abs(x[1]))
    return dict(Rdip=abs(x[0]), Rmono=abs(x[1])), ev
if __name__ == '__main__':
    np.seterr(all='ignore')
    print('tune -> note Hz, ring s (damp 0):')
    for tu in (0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.2):
        R, ev = losses(dict(tune=tu), None); print('  %.2f  %.1f Hz  %.2f s   squeezing mode %.0f Hz' % (tu, ev[0].imag / 2 / np.pi, 6.908 / -ev[0].real, ev[1].imag / 2 / np.pi))
    p, st = render(dict(v0=6.0, dur=0.5), True)
    print('hit at 6 m/s: mic peak %.1f; force %.0f N; contact %.1f ms; batter moves %.1f mm; tension rises %.0f %%' % (np.abs(p).max(), st['F'].max(), 1000 * (st['F'] > 0).sum() / 48000, 1000 * np.abs(st['w']).max(), 100 * (st['T'].max() / DEFAULT['Tb'] - 1)))

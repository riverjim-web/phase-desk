"""An independent reference for the page's marimba: the same equations, written again in Python.

Bar: Euler-Bernoulli, free at both ends, rectangular section with an arch cut underneath, on an
energy-consistent grid (stiffness from the discrete curvature, lumped mass). Losses, mallet and wood
constants follow the Chaigne and Doutaut xylophone model as given in McAdams, Chaigne and Roussarie,
JASA 115 (2004): decay rate = gammaB/2 + eta*omega^2/2, Hertz contact F = K*delta^1.5.
"""
import numpy as np
from scipy.linalg import eigh
from scipy.integrate import solve_ivp

GRID = 200


def from_page(m, inst="marimba"):
    """the page's constants, under the names used here (the equations below are this file's own)"""
    B, M, A = m["BARS"][inst], m["MALLET"], m["AIR"]
    C = {k: B[k] for k in ("E", "rho", "b", "h", "gammaB", "eta", "depth", "width", "power", "tubeR", "gap", "tubeQx")}
    C["cuts"], C["cutFrom"] = B.get("cuts"), B.get("cutFrom", 0)
    C.update({k: B[k] for k in ("gamma1", "radK", "radF", "radP", "tubeFlat", "tubeFlatP", "tubeEnd", "dipole") if k in B})   # a metal bar's extra constants
    C.update({k: M[k] for k in ("kSoft", "kHard", "mSoft", "mHard", "v0", "pSoft", "pHard", "dref", "lift0", "lift1", "jRef")})
    C.update(c=A["c"], air=A["rho"], earAlong=A["along"], earUp=A["up"], modes=m["BAR_MODES"], spots=m["SPOTS"])
    if "ear" in B: C.update(earAlong=B["ear"][0], earUp=B["ear"][1])
    return C


def profile(C):
    xi = np.linspace(0, 1, GRID + 1)
    u = np.abs(xi - 0.5) / (C['width'] / 2)
    t = np.ones_like(xi)
    i = u < 1
    t[i] = 1 - C['depth'] * (1 - u[i] ** C['power'])
    return xi, t

def cut(C, f1):
    """the constants of the bar that plays f1: its own arch from the table"""
    if not C.get('cuts'): return C
    k = int(np.floor(69 + 12 * np.log2(f1 / 440) + 0.5)) - C['cutFrom']
    d, w = C['cuts'][max(0, min(len(C['cuts']) - 1, k))]
    return dict(C, depth=d, width=w)

def shape(C):
    """dimensionless modes: lam (omega^2 in units of E h^2 / (12 rho L^4)), phi (mass-normalised), rigid pair"""
    xi, t = profile(C)
    N = GRID; h = 1.0 / N
    m = t * h; m[0] *= 0.5; m[-1] *= 0.5
    D2 = np.zeros((N - 1, N + 1))
    for j in range(N - 1):
        D2[j, j:j + 3] = [1, -2, 1]
    D2 /= h * h
    K = D2.T @ ((t[1:-1] ** 3 * h)[:, None] * D2)
    with np.errstate(all='ignore'):
        w2, v = eigh(K, np.diag(m))
    k = C['modes']
    return dict(xi=xi, t=t, m=m, lam=w2[2:2 + k], phi=v[:, 2:2 + k], rigid=v[:, :2], area=float(np.sum(m)))

def node_of_first(S):
    p = S['phi'][:, 0]
    j = np.nonzero(np.sign(p[:-1]) != np.sign(p[1:]))[0][0]
    return float(S['xi'][j] + (S['xi'][j + 1] - S['xi'][j]) * p[j] / (p[j] - p[j + 1]))

def at(S, x):
    """rows of phi and rigid at position x (fraction of the length), linear between grid points"""
    u = x * GRID; j = min(GRID - 1, int(np.floor(u))); a = u - j
    return (1 - a) * S['phi'][j] + a * S['phi'][j + 1], (1 - a) * S['rigid'][j] + a * S['rigid'][j + 1]

def bar(C, S, f1):
    w1 = 2 * np.pi * f1
    L = (S['lam'][0] * C['E'] * C['h'] ** 2 / (12 * C['rho'])) ** 0.25 / np.sqrt(w1)
    w = w1 * np.sqrt(S['lam'] / S['lam'][0])
    al = C['gammaB'] / 2 + C['eta'] * w * w / 2
    if C.get('radK'):
        # a metal bar loses little inside itself: above the fundamental its partials die by what they send into the air, which
        # rises steeply with pitch and then levels off; the fundamental, hung at its own nodes, keeps a small loss of its own
        u = (w / (2 * np.pi * C['radF'])) ** C['radP']
        al = al + C['radK'] * u / (1 + u)
        al[0] = C['gamma1'] / 2
    sc = 1 / np.sqrt(C['rho'] * C['b'] * C['h'] * L)
    return dict(L=L, w=w, al=al, sc=sc, mass=C['rho'] * C['b'] * C['h'] * L * S['area'])

def tube(C, S, B, f1):
    """quarter-wave tube under the middle of the bar, tuned to it: its loss rate, the coupling rate, the two decay rates"""
    a, c, ra = C['tubeR'], C['c'], C['air']
    w = 2 * np.pi * f1; ka = w * a / c
    St = np.pi * a * a
    b = C['b']
    Sc = St if b >= 2 * a else 2 * ((b / 2) * np.sqrt(a * a - b * b / 4) + a * a * np.arcsin(b / (2 * a)))
    Qrad = np.pi * (1 + ka * ka) / (ka * ka)
    Qwall = np.pi * a * np.sqrt(f1) / (c * 3e-5)
    Q = 1 / (C.get('tubeEnd', 1) / Qrad + 1 / Qwall + 1 / C['tubeQx'])   # tubeEnd: a mouth among other tubes sends out more than a bare pipe end
    at_ = w / (2 * Q)
    Leff = c / (4 * f1)
    Mrad = ra * 0.61 * a / St
    Mtot = ra * Leff / (2 * St)
    phic = at(S, 0.5)[0][0] * B['sc']
    gap = C['gap']
    g = gap * Sc * w * Mrad * abs(phic) / (2 * np.sqrt(Mtot))
    ab = B['al'][0]
    if C.get('tubeFlat'):
        # a tube tuned below its bar: bar and tube as two coupled rings, the tube's turning D rad/s slower. The pair's two rates are the
        # roots of (s - ab)(s - at - iD) + g^2 = 0: the slow one is the bar's ring with the tube drawing on it, and the tube's answer
        # builds as (1 - exp(-dd t)) / dd with dd complex: it swells, overshoots and settles, turning against the bar as it does
        flat = C['tubeFlat'] * (f1 / (440 * 2 ** (-9 / 12))) ** C.get('tubeFlatP', 0)     # cents below the bar: tubeFlat at C4, more for shorter tubes
        D = w * (1 - 2 ** (-flat / 1200))
        r = np.sqrt(((at_ - ab + 1j * D) / 2) ** 2 - g * g)
        if r.real < 0: r = -r
        slow = (ab + at_ + 1j * D) / 2 - r
        return dict(Q=Q, at=at_, g=g, a_s=float(slow.real), a_f=float(slow.real + 2 * r.real), dd=2 * r, gap=gap, Sc=Sc, Mrad=Mrad, Mtot=Mtot, phic=phic)
    half = (at_ - ab) / 2
    disc = half * half - g * g
    if disc > 0:
        r = np.sqrt(disc); a_s = (ab + at_) / 2 - r; a_f = (ab + at_) / 2 + r
    else:                       # too strongly coupled for the two rates to separate: both take the mean
        a_s = a_f = (ab + at_) / 2
    return dict(Q=Q, at=at_, g=g, a_s=a_s, a_f=a_f, gap=gap, Sc=Sc, Mrad=Mrad, Mtot=Mtot, phic=phic)

def mallet(C, hard):
    K = np.exp(np.log(C['kSoft']) + hard * (np.log(C['kHard']) - np.log(C['kSoft'])))
    m = C['mSoft'] + hard * (C['mHard'] - C['mSoft'])
    return K, m

def lift(C, t):
    """the player lifts the mallet: the contact force fades between lift0 and lift1"""
    if t <= C['lift0']: return 1.0
    if t >= C['lift1']: return 0.0
    return 0.5 * (1 + np.cos(np.pi * (t - C['lift0']) / (C['lift1'] - C['lift0'])))

def contact(C, S, B, T, hard, x, lossless=False):
    """mallet against bar until lift1; returns the dense solution and the pieces needed to read it"""
    K, mm = mallet(C, hard)
    ph, rg = at(S, x)
    ph = ph * B['sc']; rg = rg * B['sc']
    n = len(ph)
    w = B['w']; al = B['al'].copy(); al[0] = T['a_s']
    if lossless: al = np.zeros(n)
    mu = C.get('mu', 0.0)   # a head that loses energy as it is squeezed (Hunt and Crossley); tried against the recordings in calibration/fit3.py and not adopted
    if lossless: mu = 0.0
    # the spring's exponent runs from pSoft to pHard with the head; K keeps its meaning at a squeeze of dref
    pexp = C['pexp'] if 'pexp' in C else C.get('pSoft', 1.5) + hard * (C.get('pHard', 1.5) - C.get('pSoft', 1.5))
    Kp = K * C.get('dref', 8e-4) ** (1.5 - pexp)
    def force(t, s):
        d = s[-2] - (ph @ s[2:2 + n] + rg @ s[0:2])
        if d <= 0: return 0.0
        # Hunt and Crossley: the head pushes back harder while it is being squeezed than while it springs out
        dv = s[-1] - (ph @ s[4 + n:4 + 2 * n] + rg @ s[2 + n:4 + n])
        return max(0.0, Kp * d ** pexp * (1 + mu * dv) * lift(C, t))
    def rhs(t, s):
        F = force(t, s)
        q = s[0:2 + n]; p = s[2 + n:4 + 2 * n]
        dq = p
        dp = np.empty(2 + n)
        dp[0:2] = rg * F
        dp[2:] = ph * F - 2 * al * p[2:] - w * w * q[2:]
        return np.concatenate([dq, dp, [s[-1], -F / mm]])
    s0 = np.zeros(2 * (2 + n) + 2); s0[-1] = C['v0']
    sol = solve_ivp(rhs, [0, C['lift1']], s0, method='DOP853', rtol=1e-11, atol=1e-16, dense_output=True, max_step=2e-6)
    return dict(sol=sol, force=force, ph=ph, rg=rg, n=n, w=w, al=al, K=K, mm=mm)

def weights(C, S, B):
    """direct sound of each mode at the ear: the bar as a line of small sources, with a dipole factor for its width"""
    k = B['w'] / C['c']
    xs = (S['xi'] - 0.5) * B['L']
    r = np.sqrt((xs - C['earAlong']) ** 2 + C['earUp'] ** 2)
    hgrid = np.full(GRID + 1, 1.0 / GRID); hgrid[0] *= 0.5; hgrid[-1] *= 0.5
    D = np.empty(len(k))
    for i in range(len(k)):
        s = np.sum(S['phi'][:, i] * np.exp(-1j * k[i] * r) / r * hgrid)
        kd = k[i] * C.get('dipole', C['b'])   # the path between a bar's two faces, which push the air opposite ways: its width, unless fitted
        sg = -1.0 if (s * np.exp(1j * k[i] * np.hypot(C['earAlong'], C['earUp']))).real < 0 else 1.0   # with or against the mode's motion
        D[i] = sg * C['b'] * B['L'] * B['sc'] * abs(s) * kd / np.sqrt(1 + kd * kd)
    return D

def note(C, S, f1, hard, x, sr, dur=None, lossless=False):
    """the sound of one strike, before level normalisation; also what was measured on the way"""
    B = bar(C, S, f1); T = tube(C, S, B, f1)
    Cn = contact(C, S, B, T, hard, x, lossless)
    D = weights(C, S, B)
    n, w, al = Cn['n'], Cn['w'], Cn['al']
    keep = (w / (2 * np.pi)) < 0.45 * sr
    Tc = C['lift1']
    nc = int(round(Tc * sr))
    Tc = nc / sr
    if dur is None: dur = min(3.2, np.log(2000) / (4.0 if lossless else al[0])) + Tc
    ntot = int(np.ceil(dur * sr))
    out = np.zeros(ntot)
    # the contact window, from the solution itself
    tt = np.arange(nc) / sr
    ss = Cn['sol'].sol(tt)
    Fs = np.array([Cn['force'](t, ss[:, i]) for i, t in enumerate(tt)])
    q = ss[2:2 + n]; p = ss[4 + n:4 + 2 * n]
    acc = Cn['ph'][:, None] * Fs[None, :] - 2 * al[:, None] * p - (w * w)[:, None] * q
    out[:nc] = (D[keep, None] * acc[keep]).sum(axis=0)
    # after it, every mode rings freely
    sT = Cn['sol'].sol(Tc)
    qT = sT[2:2 + n]; pT = sT[4 + n:4 + 2 * n]
    wd = np.sqrt(w * w - al * al)
    tau = np.arange(ntot - nc) / sr
    aT = -2 * al * pT - w * w * qT                      # acceleration and its rate at Tc (no force any more)
    jT = -2 * al * aT - w * w * pT
    for i in range(n):
        if not keep[i]: continue
        out[nc:] += D[i] * np.exp(-al[i] * tau) * (aT[i] * np.cos(wd[i] * tau) + (jT[i] + al[i] * aT[i]) / wd[i] * np.sin(wd[i] * tau))
    # the tube: the first mode's velocity, swelling in from the middle of the blow
    fine = np.linspace(0, C['lift1'], 4001)
    Ff = np.array([Cn['force'](t, Cn['sol'].sol(t)) for t in fine])
    tstar = float(np.sum(fine * Ff) / np.sum(Ff))
    Gt = T['gap'] * T['Sc'] * w[0] ** 2 * T['Mrad'] * T['phic'] / (2 * T['Mtot'] * np.hypot(C['earAlong'], C['earUp']))
    tall = np.arange(ntot) / sr
    tq = tall - Tc
    v1 = np.exp(-al[0] * tq) * (pT[0] * np.cos(wd[0] * tq) + (aT[0] + al[0] * pT[0]) / wd[0] * np.sin(wd[0] * tq))   # free velocity, run both ways from Tc
    rise = a_rise(T, tall - tstar)
    if 'dd' in T:
        # the same velocity as a turning arrow, so that the tube's answer can lag and turn against it
        arrow = np.exp((-al[0] + 1j * wd[0]) * tq) * (pT[0] - 1j * (aT[0] + al[0] * pT[0]) / wd[0])
        tube_out = Gt * (arrow * rise).real
    else:
        tube_out = Gt * v1 * rise
    if not lossless:
        out += np.where(tall >= tstar, tube_out, 0.0)
    tube_part = np.zeros(ntot) if lossless else np.where(tall >= tstar, tube_out, 0.0)   # the tube's share alone: what the motor's discs work on
    info = dict(tube=tube_part, B=B, T=T, D=D, keep=keep, Tc=Tc, tstar=tstar, F=Ff, fine=fine, qT=qT, pT=pT, wd=wd, al=al, w=w, Cn=Cn, Gt=Gt)
    return out, info

def a_rise(T, tau):
    """how the tube's answer builds on the bar's ring: (1 - exp(-(a_f - a_s) tau)) / (a_f - a_s), or tau when the rates meet"""
    tau = np.maximum(tau, 0)
    if 'dd' in T: return (1 - np.exp(-T['dd'] * tau)) / T['dd']      # a tube off its bar's pitch: the same law with a complex rate
    d = T['a_f'] - T['a_s']
    return tau if d < 1e-9 else (1 - np.exp(-d * tau)) / d


def level(C, S, y, I):
    """the page's level rule: a short blow of jRef at the usual spot would put the tube's swell at 0.2; a knock is held to 0.5"""
    T = I['T']; d = T['a_f'] - T['a_s']
    hmax = np.exp(-1) / T['a_s'] if d < 1e-9 else np.exp(-T['a_s'] * np.log(T['a_f'] / T['a_s']) / d) / T['a_f']
    if 'dd' in T: hmax = 1 / abs(T['dd'])     # a tube off its bar's pitch: where its swell settles
    g = 0.2 / (abs(I['Gt'] * at(S, C['spots']['off'])[0][0] * I['B']['sc']) * C['jRef'] * hmax)
    pk = float(np.max(np.abs(y)))
    return 0.5 / pk if pk * g > 0.5 else g


def spot(C, S, name):
    x = C['spots'][name]
    return node_of_first(S) if x < 0 else x

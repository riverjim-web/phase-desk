"""An independent reference for the page's kalimba tine: the same physics, worked a different way.

The page writes each mode's answer to the thumb letting go in closed form. Here each mode is an ordinary differential
equation, q'' + 2 a q' + w^2 q = G exp(-t / tau), started at rest in its bent place and stepped through time.
A strip clamped at one end: Euler-Bernoulli, roots of cos(x) cosh(x) = -1, shapes with mean square 1.
"""
import math
import numpy as np
from scipy.optimize import brentq
from scipy.integrate import solve_ivp
from scipy.linalg import eigh

MODES = 6
TIP = 0.0          # a weight at the tip, as a share of the strip's own; set by setup()
ROOTS, MASS = [], []


def setup(tip):
    """roots and modal masses for a strip with this weight at its tip: 1 + cos cosh + tip x (cos sinh - sin cosh) = 0"""
    global TIP
    TIP = tip
    ROOTS[:] = [brentq(lambda x: 1 + math.cos(x) * math.cosh(x) + tip * x * (math.cos(x) * math.sinh(x) - math.sin(x) * math.cosh(x)), k * math.pi + 0.3, (k + 1) * math.pi + 0.3) for k in range(MODES)]
    xs = np.linspace(0, 1, 20001)
    MASS[:] = [float(np.trapezoid(np.array([phi(k, x)[0] for x in xs]) ** 2, xs)) + tip * phi(k, 1.0)[0] ** 2 for k in range(MODES)]


def phi(k, xi):
    b = ROOTS[k]; s = (math.cosh(b) + math.cos(b)) / (math.sinh(b) + math.sin(b)); u = b * xi
    return math.cosh(u) - math.cos(u) - s * (math.sinh(u) - math.sin(u)), s


def grid_ratios(N=600):
    """the same strip on a grid, clamped at 0 and free at 1, with no closed form in sight: partials as multiples of the first"""
    h = 1.0 / N; n = N                                   # unknowns w_1..w_N; w_0 = 0, and the slope there is 0 (w_-1 = w_1)
    K = np.zeros((n, n)); m = np.full(n, h); m[-1] = h / 2 + TIP
    def curv(j):                                          # curvature at grid point j as a row over the unknowns
        r = np.zeros(n)
        for idx, c in ((j - 1, 1), (j, -2), (j + 1, 1)):
            if idx == -1: idx = 1                         # mirror for the clamp
            if 1 <= idx <= N: r[idx - 1] += c
        return r / (h * h)
    for j in range(0, N):                                 # the free tip carries no bending
        r = curv(j); K += np.outer(r, r) * (h / 2 if j == 0 else h)
    lam = eigh(K, np.diag(m), eigvals_only=True, subset_by_index=[0, 2])
    return np.sqrt(lam / lam[0])


def loss(C, w):
    u = (w / (2 * math.pi * C["radF"])) ** C["radP"]
    return C["gammaB"] / 2 + C["eta"] * w * w / 2 + C["radK"] * u / (1 + u)


def note(C, f1, hard, x, sr, v=1.0):
    w1 = 2 * math.pi * f1
    L = ROOTS[0] * (C["E"] * C["h"] ** 2 / (12 * C["rho"])) ** 0.25 / math.sqrt(w1)
    EI = C["E"] * C["b"] * C["h"] ** 3 / 12; mass = C["rho"] * C["b"] * C["h"] * L
    tau = math.exp(math.log(C["tauSoft"]) + hard * (math.log(C["tauHard"]) - math.log(C["tauSoft"])))
    F0 = 3 * EI * C["pull"] / (x * L) ** 3 * v
    def box(f):
        u = f / C["boardF"]; return u * u / math.sqrt((1 - u * u) ** 2 + (u / C["boardQ"]) ** 2)
    a1 = loss(C, w1)
    ntot = int(math.ceil(min(3.2, math.log(2000) / a1) * sr)); out = np.zeros(ntot); D0 = None
    for k in range(MODES):
        w = w1 * (ROOTS[k] / ROOTS[0]) ** 2; a = loss(C, w)
        if w / (2 * math.pi) >= 0.45 * sr: continue
        p, s = phi(k, x); D = box(w / (2 * math.pi)) * 2 * s * ROOTS[k] ** 3; G = p * F0 / (mass * MASS[k])
        if k == 0: D0 = D
        stop = min(ntot, int(math.ceil(16 / a * sr))); t = np.arange(stop) / sr
        sol = solve_ivp(lambda tt, y: [y[1], G * math.exp(-tt / tau) - 2 * a * y[1] - w * w * y[0]], [0, t[-1] + 1e-9], [G / (w * w), 0.0], method="DOP853", rtol=1e-11, atol=1e-18 + abs(G) / (w * w) * 1e-13, t_eval=t, max_step=0.2 / (w / (2 * math.pi)))
        out[:stop] += D / w * sol.y[1]
    p0, _ = phi(0, C["at"])
    gain = 0.2 / abs(D0 * p0 * 3 * EI * C["pull"] / ((C["at"] * L) ** 3 * mass * MASS[0] * w1 * w1))
    pk = float(np.max(np.abs(out)))
    if pk * gain > 0.5: gain = 0.5 / pk
    return out, gain, dict(L=L, tau=tau, a1=a1)

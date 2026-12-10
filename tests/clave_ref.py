"""An independent reference for the page's claves: the same physics, stepped by a different integrator.

Two thick free bars meet through a Hertz spring. The page steps them with a fixed-step Runge-Kutta; here scipy's
adaptive DOP853 does it, and the free ring afterwards is also integrated, not written in closed form.
Thick-bar correction: each partial of a thin free bar is lowered by 1/sqrt(1 + c root^2), c = (r/L)^2 (1 + shear).
"""
import math
import numpy as np
from scipy.optimize import brentq
from scipy.integrate import solve_ivp

MODES = 4
ROOTS = [brentq(lambda x: math.cos(x) * math.cosh(x) - 1, (k + 1) * math.pi + 0.5, (k + 2) * math.pi) for k in range(MODES)]


def phi(k, xi):
    b = ROOTS[k]; s = (math.cosh(b) - math.cos(b)) / (math.sinh(b) - math.sin(b)); u = b * xi
    return math.cosh(u) + math.cos(u) - s * (math.sinh(u) + math.sin(u))


def stick(C, f1, lossx):
    r = C["d"] / 4; c0 = math.sqrt(C["E"] / C["rho"])
    f = lambda L, k: ROOTS[k] ** 2 * r * c0 / (2 * math.pi * L * L * math.sqrt(1 + (r / L) ** 2 * (1 + C["shear"]) * ROOTS[k] ** 2))
    L = brentq(lambda L: f(L, 0) - f1, 0.005, 5, xtol=1e-15)
    w = np.array([2 * math.pi * f(L, k) for k in range(MODES)])
    return dict(L=L, M=C["rho"] * math.pi * C["d"] ** 2 * L / 4, w=w, al=lossx * (C["gammaB"] / 2 + C["eta"] * w * w / 2))


def note(C, air_c, v0, f1, hard, x, sr, dur):
    A, B = stick(C, f1, 1.0), stick(C, f1 * C["striker"], C["grip"]); S = (A, B); xs = (x, C["hit"]); n = MODES
    K = math.exp(math.log(C["kSoft"]) + hard * (math.log(C["kHard"]) - math.log(C["kSoft"])))
    ph = [np.array([phi(i, xs[k]) for i in range(n)]) for k in range(2)]; rg = [(1 + 12 * (xs[k] - 0.5) ** 2) / S[k]["M"] for k in range(2)]
    D = []
    for st in S:
        kd = st["w"] / air_c * C["d"]; D.append(np.where(st["w"] / (2 * math.pi) < 0.45 * sr, kd / np.sqrt(1 + kd * kd), 0.0))
    o = 2 * n + 2
    def force(s):
        d = s[o + 2 * n] - s[2 * n] + ph[1] @ s[o:o + n] - ph[0] @ s[0:n]
        return K * d ** 1.5 if d > 0 else 0.0
    def parts(s):
        F = force(s); a = []
        for k, sg in ((0, 1.0), (1, -1.0)):
            st = S[k]; a.append(sg * ph[k] * F / st["M"] - 2 * st["al"] * s[k * o + n:k * o + 2 * n] - st["w"] ** 2 * s[k * o:k * o + n])
        return F, a
    def rhs(t, s):
        F, a = parts(s); out = np.empty_like(s)
        for k, sg in ((0, 1.0), (1, -1.0)):
            out[k * o:k * o + n] = s[k * o + n:k * o + 2 * n]; out[k * o + n:k * o + 2 * n] = a[k]; out[k * o + 2 * n] = s[k * o + 2 * n + 1]; out[k * o + 2 * n + 1] = sg * rg[k] * F
        return out
    s0 = np.zeros(2 * o); s0[o + 2 * n + 1] = v0
    ntot = int(math.ceil(dur * sr)); t = np.arange(ntot) / sr
    sol = solve_ivp(rhs, [0, t[-1] + 1e-9], s0, method="DOP853", rtol=1e-11, atol=1e-16, t_eval=t, max_step=2e-6)
    y = np.array([sum(D[k] @ parts(sol.y[:, j])[1][k] for k in range(2)) for j in range(ntot)])
    return y, dict(A=A, B=B)

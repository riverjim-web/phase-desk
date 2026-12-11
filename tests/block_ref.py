"""An independent reference for the page's woodblock: the same physics in other code.

The tongue of a woodblock: a thin plate of wood with the grain along its length, held along one long edge over the
slot and free on the other three. Its partials are found by Rayleigh-Ritz on Legendre polynomials (here with numpy's
polynomial classes and scipy's eigensolver; the page writes its own recurrences, Cholesky and Jacobi). A beater, a
mass on a Hertz spring, meets it at one point. Here the whole note, the ring included, is stepped by scipy's adaptive
DOP853; the page steps the contact with a fixed Runge-Kutta and writes the ring in closed form.

Bending energy of an orthotropic plate (x along the grain, y out from the root):
  U = 1/2 int [ Dx w_xx^2 + Dy w_yy^2 + 2 D1 w_xx w_yy + 4 Dk w_xy^2 ],  D1 = nu Dy,  Dk = G h^3 / 12
With lengths in units of the width b (the way the tongue sticks out) and r = b / L:
  K = e r^4 A2 x B0 + A0 x B2 + nu r^2 (A20 x B02 + A02 x B20) + 4 g r^2 A1 x B1,   M = A0 x B0
  e = Ex / Ey,  g = Dk / Dy = (G / Ey)(1 - nu^2 Ey / Ex),  omega^2 = lam Dy / (rho h b^4)
"""
import math
import numpy as np
from numpy.polynomial import legendre as Lg
from scipy.linalg import eigh
from scipy.integrate import solve_ivp

NX, NY, NQ, MODES = 10, 6, 16, 9
GX, GY = 24, 8      # the grid of small sources the tongue is heard as


def _basis(n, clamp):
    ps = [Lg.Legendre.basis(i, domain=[0, 1]) for i in range(n)]

    def ev(u, d):
        u = np.asarray(u, float); out = []
        for p in ps:
            if clamp:      # times u^2: no height and no slope at the root
                out.append([u * u * p(u), 2 * u * p(u) + u * u * p.deriv(1)(u), 2 * p(u) + 4 * u * p.deriv(1)(u) + u * u * p.deriv(2)(u)][d])
            else:
                out.append(p(u) if d == 0 else p.deriv(d)(u))
        return np.array(out)
    return ev


def modes(C, nx=NX, ny=NY, nq=NQ):
    """lam ascending and shape(k, x, y), x along the length and y out from the root, both 0..1; the mean of shape^2 over the tongue is 1."""
    r = C["wide"]; e = 1 / C["eR"]; nu = C["nu"]; g = (C["gLR"] / C["eR"]) * (1 - nu * nu * C["eR"])
    X = _basis(nx, False); Y = _basis(ny, True)
    u, w = Lg.leggauss(nq); u = (u + 1) / 2; w = w / 2

    def mats(B):
        v = [B(u, d) for d in range(3)]
        I = lambda a, b: (v[a] * w) @ v[b].T
        return I(0, 0), I(1, 1), I(2, 2), I(2, 0)
    with np.errstate(all="ignore"):
        A0, A1, A2, A20 = mats(X); B0, B1, B2, B20 = mats(Y)
        K = e * r ** 4 * np.kron(A2, B0) + np.kron(A0, B2) + nu * r * r * (np.kron(A20, B20.T) + np.kron(A20.T, B20)) + 4 * g * r * r * np.kron(A1, B1)
        M = np.kron(A0, B0)
    lam, V = eigh(K, M)

    def shape(k, x, y):
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
        return np.einsum("ip,jp,ij->p", X(x, 0), Y(y, 0), V[:, k].reshape(nx, ny))
    return lam, shape


def block(C, f1, lam0):
    """The tongue that sounds f1: width (out from the root), thickness, length, mass."""
    cy = math.sqrt(C["E"] * C["eR"] / (12 * C["rho"] * (1 - C["nu"] ** 2 * C["eR"])))
    b = math.sqrt(lam0) * C["thick"] * cy / (2 * math.pi * f1); h = C["thick"] * b; L = b / C["wide"]
    return dict(b=b, h=h, L=L, M=C["rho"] * h * L * b)


def hears(C, air, B, shape, k, wk):
    """What one partial sends to the ear: the tongue as a grid of small sources set in a wall, each heard later the further it is; the sign as the page rounds it."""
    xs = (np.arange(GX) + 0.5) / GX; ys = (np.arange(GY) + 0.5) / GY; kk = wk / air["c"]; tot = 0j
    for y in ys:
        r = np.sqrt(((xs - 0.5) * B["L"] - air["along"]) ** 2 + ((y - 0.5) * B["b"]) ** 2 + air["up"] ** 2)
        tot += np.sum(shape(k, xs, np.full(GX, y)) * np.exp(-1j * kk * r) / r)
    tot /= GX * GY; r0 = math.hypot(air["along"], air["up"])
    sg = -1.0 if (tot * np.exp(1j * kk * r0)).real < 0 else 1.0
    return sg * abs(tot)


def setup(C, air, f1, x, sr):
    lam, shape = modes(C); B = block(C, f1, lam[0]); n = MODES
    w = 2 * math.pi * f1 * np.sqrt(lam[:n] / lam[0]); al = w / (2 * C["Q"])
    ph = np.array([shape(k, x, C["at"])[0] for k in range(n)])
    D = np.array([hears(C, air, B, shape, k, w[k]) if w[k] / (2 * math.pi) < 0.45 * sr else 0.0 for k in range(n)])
    return dict(lam=lam, shape=shape, B=B, w=w, al=al, ph=ph, D=D)


def note(C, air, beater, v0, f1, hard, x, sr, dur):
    S = setup(C, air, f1, x, sr); n = MODES; w, al, ph, D, Mt = S["w"], S["al"], S["ph"], S["D"], S["B"]["M"]
    K = math.exp(math.log(C["kSoft"]) + hard * (math.log(C["kHard"]) - math.log(C["kSoft"]))); m = beater

    def force(s):
        d = s[2 * n] - ph @ s[:n]
        return K * d ** 1.5 if d > 0 else 0.0

    def acc(s):
        return ph * force(s) / Mt - 2 * al * s[n:2 * n] - w * w * s[:n]

    def rhs(t, s):
        F = force(s); o = np.empty_like(s); o[:n] = s[n:2 * n]; o[n:2 * n] = ph * F / Mt - 2 * al * s[n:2 * n] - w * w * s[:n]; o[2 * n] = s[2 * n + 1]; o[2 * n + 1] = -F / m
        return o
    s0 = np.zeros(2 * n + 2); s0[2 * n + 1] = v0
    ntot = int(math.ceil(dur * sr)); t = np.arange(ntot) / sr
    sol = solve_ivp(rhs, [0, t[-1] + 1e-9], s0, method="DOP853", rtol=1e-11, atol=1e-16, t_eval=t, max_step=2e-6)
    y = np.array([D @ acc(sol.y[:, j]) for j in range(ntot)])
    return y, S

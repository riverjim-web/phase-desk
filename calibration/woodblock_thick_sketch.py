"""A SKETCH, not used by the page: the woodblock's tongue as a thick plate (Mindlin), kept so the trial of 2026-12-11 can be repeated.

The page's tongue is a thin plate, though it is 0.23 as thick as it is wide and wood shears easily across the grain. This lets a line through
the thickness tilt on its own and counts its turning. What the trial found, with maple's shear stiffness through the thickness taken as
0.063 (along the grain, cited) and 0.02 (across it; the handbook leaves maple's blank and gives its neighbours 0.017 to 0.021) of the
stiffness along the grain:
  - with the page's proportion (wide 0.2424) the note falls 8 %, the second partial drops from 2.22 to 2.00 times the note and the strong
    upper partial from 6.5 to 5.3 times;
  - refitted so the second partial is back at 2.223 (wide 0.2704; a tongue 14.8 by 4.0 cm, 9.2 mm thick at 1393 Hz) the partials are
    1 : 1.30 : 2.22 : 3.94 : 4.52 : 4.85 : 5.75 : 6.29 ..., so the strong upper partial is back near 6.3 times;
  - band by band the whole hit then matches the recorded loud hits no better than the thin plate does (mean miss 3.5 dB against 4.0),
    and from 5 to 8 kHz it is still 10 dB short.
So it was not built into the page. Run it to see the partials for a few values of the shear stiffness across the grain.
"""
import math, sys
import numpy as np
from numpy.polynomial import legendre as Lg
from scipy.linalg import eigh

def basis(n, root):
    ps = [Lg.Legendre.basis(i, domain=[0, 1]) for i in range(n)]
    def ev(u, d):
        u = np.asarray(u, float)
        if root: return np.array([(u * p(u)) if d == 0 else (p(u) + u * p.deriv(1)(u)) for p in ps])
        return np.array([p(u) if d == 0 else p.deriv(1)(u) for p in ps])
    return ev

def solve(C, nx=10, ny=6, nq=24):
    r = C['wide']; t = C['thick']; e = 1 / C['eR']; nu = C['nu']; q = 1 - nu * nu * C['eR']; g = (C['gLR'] / C['eR']) * q
    kap = 5 / 6; sx = 12 * kap * (C['gLT'] / C['eR']) * q / t ** 2; sy = 12 * kap * (C['gRT'] / C['eR']) * q / t ** 2; rot = t * t / 12
    X = basis(nx, False); Y = basis(ny, True); u, w = Lg.leggauss(nq); u = (u + 1) / 2; w = w / 2
    x0, x1 = X(u, 0), X(u, 1); y0, y1 = Y(u, 0), Y(u, 1)
    I = lambda a, b: (a * w) @ b.T
    np.seterr(all='ignore')
    A00, A11, A10 = I(x0, x0), I(x1, x1), I(x1, x0); B00, B11, B10 = I(y0, y0), I(y1, y1), I(y1, y0)
    k = np.kron; n = nx * ny; Z = np.zeros((n, n))
    Kww = sx * r * r * k(A11, B00) + sy * k(A00, B11)
    Kxx = e * r * r * k(A11, B00) + g * k(A00, B11) + sx * k(A00, B00)
    Kyy = k(A00, B11) + g * r * r * k(A11, B00) + sy * k(A00, B00)
    Kxy = nu * r * k(A10, B10.T) + g * r * k(A10.T, B10)          # <dx tx, dy ty> and <dy tx, dx ty>
    Kwx = -sx * r * k(A10, B00)                                   # <dx W, tx>
    Kwy = -sy * k(A00, B10)                                       # <dy W, ty>
    K = np.block([[Kww, Kwx, Kwy], [Kwx.T, Kxx, Kxy], [Kwy.T, Kxy.T, Kyy]]); M0 = k(A00, B00); M = np.block([[M0, Z, Z], [Z, rot * M0, Z], [Z, Z, rot * M0]])
    lam, V = eigh(K, M)
    def shape(kk, x, y):
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); return np.einsum('ip,jp,ij->p', X(x, 0), Y(y, 0), V[:n, kk].reshape(nx, ny))
    return lam, shape

if __name__ == '__main__':
    C = dict(E=13.9e9, rho=705, eR=0.132, gLR=0.111, gLT=0.063, gRT=0.02, nu=0.424, wide=0.2424, thick=0.23)
    import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests')); import block_ref as BR
    thin = BR.modes(C)[0]; print('thin plate:            lam0 %.3f | ' % thin[0] + ' '.join(f"{math.sqrt(v / thin[0]):.3f}" for v in thin[:12]))
    big = dict(C, gLT=1e4, gRT=1e4, thick=0.01); lam, _ = solve(big); print('thick model made thin: lam0 %.3f | ' % lam[0] + ' '.join(f"{math.sqrt(v / lam[0]):.3f}" for v in lam[:12]))
    for grt in (0.01, 0.015, 0.02, 0.03, 0.05):
        lam, shape = solve(dict(C, gRT=grt)); line = f"gRT {grt:.3f}: lam0 {lam[0]:6.3f} (note falls {100 * (1 - math.sqrt(lam[0] / thin[0])):4.1f} %) |"
        for kk in range(12):
            a = shape(kk, 0.3, 0.8)[0]; b = shape(kk, 0.7, 0.8)[0]; c = shape(kk, 0.5, 0.8)[0]; line += f" {math.sqrt(lam[kk] / lam[0]):.3f}{'S' if a * b > 0 else 'A'}({abs(c):.2f})"
        print(line)
    for nxy in ((10, 6), (12, 7), (16, 9)):
        lam, _ = solve(dict(C, gRT=0.02), *nxy); print(nxy, ' '.join(f"{math.sqrt(v / lam[0]):.4f}" for v in lam[:12]), 'lam0 %.5f' % lam[0])

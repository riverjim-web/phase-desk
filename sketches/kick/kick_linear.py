"""Two heads and the air between them as one column: which head weight and tension put the note at 83.4 Hz and the
first one-diameter mode at 146 Hz, and where do the other round modes then fall?"""
import numpy as np
from scipy.special import jn_zeros, j1
from scipy.linalg import eigh
from scipy.optimize import fsolve
RHO, C = 1.2, 343.0
def modes(a, L, sig_b, sig_r, Tb, Tr, kext, N=8):
    j = jn_zeros(0, N); A = np.pi * a * a
    Nn = np.pi * a * a * j1(j) ** 2; Vn = 2 * np.pi * a * a * j1(j) / j; k2 = (j / a) ** 2
    M = np.zeros((2 * N, 2 * N)); K = np.zeros((2 * N, 2 * N))
    M[:N, :N] = np.diag(sig_b * Nn); M[N:, N:] = np.diag(sig_r * Nn); K[:N, :N] = np.diag(Tb * k2 * Nn); K[N:, N:] = np.diag(Tr * k2 * Nn)
    vb = np.concatenate([Vn, 0 * Vn]); vr = np.concatenate([0 * Vn, Vn])
    K += RHO * C * C / (A * L) * np.outer(vr - vb, vr - vb)
    M += RHO * L / A / 3 * (np.outer(vb, vb) + np.outer(vr, vr) + 0.5 * np.outer(vb, vr) + 0.5 * np.outer(vr, vb))
    M += kext * RHO * a ** 3 / A ** 2 * (np.outer(vb, vb) + np.outer(vr, vr))
    w2, X = eigh(K, M); f = np.sqrt(w2) / 2 / np.pi
    share = [(X[:N, i] @ M[:N, :N] @ X[:N, i]) / ((X[:N, i] @ M[:N, :N] @ X[:N, i]) + (X[N:, i] @ M[N:, N:] @ X[N:, i])) for i in range(2 * N)]
    vol = [(vr - vb) @ X[:, i] / np.sqrt(abs(vb @ X[:, i]) ** 2 + abs(vr @ X[:, i]) ** 2 + 1e-30) for i in range(2 * N)]
    return f, np.array(share), np.array(vol)
j11 = jn_zeros(1, 1)[0]; j21 = jn_zeros(2, 1)[0]
print('inch  kext  Tr/Tb |  head kg/m2  Tb N/m |  round modes Hz (batter share of the skins energy; squeeze: 0 together, 1.4 against) | (2,1) (1,2)')
for inch in (18, 20, 22):
    a = inch * 0.0254 / 2; L = 14 * 0.0254
    for kext in (1.3, 2.7):
        for tau in (1.0, 1.3, 0.75):
            def eq(p):
                sig, Tb = np.exp(p); f, _, _ = modes(a, L, sig, sig, Tb, tau * Tb, kext)
                return [f[0] - 83.4, j11 / (2 * np.pi * a) * np.sqrt(Tb / sig) - 146.0]
            p = fsolve(eq, np.log([0.5, 1500.0])); sig, Tb = np.exp(p); f, sh, vol = modes(a, L, sig, sig, Tb, tau * Tb, kext)
            ok = abs(eq(p)[0]) < 0.01 and abs(eq(p)[1]) < 0.01
            print('%2d    %.1f   %.2f  |  %.3f       %5.0f  |  ' % (inch, kext, tau, sig, Tb) + '  '.join('%.0f(%.2f;%.1f)' % (f[i], sh[i], abs(vol[i])) for i in range(6)) + ' | %.0f %.0f %s' % (146 * j21 / j11, 146 * jn_zeros(1, 2)[1] / j11, '' if ok else 'NO SOLUTION'))

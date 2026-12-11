"""Read a struck thing's own partials from a recording made in a live room.

Why this exists. The claves and woodblock recordings (Versilian Community Sample Library) were made at a distance in rooms
that ring for about half a second, longer than the instruments do. After the first few milliseconds what the microphones
hear is the room, so a decay read from the envelope is the room's, not the instrument's. (Found 2026-12-11: every band of
a recording, from 400 Hz to 12 kHz, dies at the same rate.)

What survives a room. A recording's spectrum is the source's spectrum times the room's transfer function. The room's is
ragged from one hertz to the next but flat on average, so the *shape* of a peak in the whole-recording power spectrum is
still the source's: a partial that dies at alpha per second is a peak alpha/pi hertz wide (full width at half power).
A wide peak means a short ring. The fit below does not smooth the ragged spectrum first; it finds the smooth shape under
which the ragged values are most likely (each value is the shape times an exponentially distributed number: Whittle's
likelihood).

Three shapes are offered for a peak:
  one   a single partial struck at once:      g / ((f-f1)^2 + w1^2)
  pair  two resonators, heard through the second (it swells first): g / (((f-f1)^2 + w1^2) ((f-f2)^2 + w2^2))
  two   two separate partials:                g1 / ((f-f1)^2 + w1^2) + g2 / ((f-f2)^2 + w2^2)
each on a flat floor c. w is half the width at half power in Hz; alpha = 2 pi w per second; T60 = 6.908 / alpha.
"""
import numpy as np
from scipy.optimize import minimize


def spectrum(x, sr, on, dur=0.7, pre=0.002, nfft=None):
    """Power spectrum of each channel from just before the onset to dur after it. x is (n, channels)."""
    a = max(on - int(pre * sr), 0); b = min(len(x), on + int(dur * sr)); seg = x[a:b].astype(float).copy()
    fade = int(0.02 * sr); seg[-fade:] *= np.hanning(2 * fade)[fade:, None]
    nfft = nfft or len(seg)                       # no zero padding by default: neighbouring values stay nearly independent
    P = np.abs(np.fft.rfft(seg, nfft, axis=0)) ** 2
    return np.fft.rfftfreq(nfft, 1 / sr), P


def shape(kind, p, f):
    if kind == 'one':
        f1, w1, c = p; return 1 / ((f - f1) ** 2 + w1 ** 2) * w1 ** 2 + c
    if kind == 'pair':
        f1, w1, f2, w2, c = p; return (w1 * w2) ** 2 / (((f - f1) ** 2 + w1 ** 2) * ((f - f2) ** 2 + w2 ** 2)) + c
    if kind == 'two':
        f1, w1, f2, w2, r, c = p; return w1 ** 2 / ((f - f1) ** 2 + w1 ** 2) + r * w2 ** 2 / ((f - f2) ** 2 + w2 ** 2) + c
    raise ValueError(kind)


def fit(kind, f, P, lo, hi, f0=None):
    """Fit one shape to the channels' spectra between lo and hi Hz. P is (n, channels); each channel has its own gain.
    Returns the parameters, and the cost (minus log likelihood per value; lower is better)."""
    m = (f >= lo) & (f <= hi); ff = f[m]; PP = P[m] / P[m].mean(axis=0)
    f0 = f0 or ff[np.argmax(PP.sum(axis=1))]

    def unpack(q):
        if kind == 'one': return [q[0], np.exp(q[1]), np.exp(q[2])]
        if kind == 'pair': return [q[0], np.exp(q[1]), q[2], np.exp(q[3]), np.exp(q[4])]
        return [q[0], np.exp(q[1]), q[2], np.exp(q[3]), np.exp(q[4]), np.exp(q[5])]

    def cost(q):
        p = unpack(q)
        if any(not (lo - 50 < v < hi + 50) for v in ([p[0]] if kind == 'one' else [p[0], p[2]])): return 1e9
        M = shape(kind, p, ff); tot = 0.0
        for c in range(PP.shape[1]):
            g = np.mean(PP[:, c] / M)             # the gain that is most likely for this channel, given the shape
            tot += np.mean(np.log(g * M) + PP[:, c] / (g * M))
        return tot / PP.shape[1]

    best = None
    for w in (10.0, 30.0, 80.0):
        for d in (15.0, 50.0, 120.0):
            for c in (1e-3, 1e-1):
                if kind == 'one': q0 = [f0, np.log(w), np.log(c)]
                elif kind == 'pair': q0 = [f0 - d / 2, np.log(w), f0 + d / 2, np.log(w), np.log(c)]
                else: q0 = [f0 - d / 2, np.log(w), f0 + d / 2, np.log(w), 0.0, np.log(c)]
                r = minimize(cost, q0, method='Nelder-Mead', options=dict(xatol=1e-3, fatol=1e-7, maxiter=6000, maxfev=6000))
                if best is None or r.fun < best.fun: best = r
                if kind == 'one' and d > 15: break
    return unpack(best.x), best.fun


def t60(w):
    return 6.908 / (2 * np.pi * w)

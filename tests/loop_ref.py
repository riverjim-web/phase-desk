"""An independent reference for the page's long loop: one pass through the tape, and the loop of passes, in numpy.

One pass: saturation (the page's table, read as the browser reads it: straight lines between points), the tape's travel
(a delay; the browser reads between two samples in a straight line when the delay is not whole), the tape's loss by
wavelength (the two textbook formulas, made into a short symmetric filter by the page's recipe, written again here),
and the roll-off in the lows (the browser's standard high-pass, from its published formula).
"""
import math
import numpy as np
from scipy.signal import lfilter, lfilter_zi


def loss(T, f, v):
    """What one pass keeps at f Hz with the tape at v m/s: the head's gap and its spacing off the tape."""
    x = math.pi * T["gap"] * np.asarray(f, float) / v
    return np.abs(np.sinc(x / math.pi)) * np.exp(-2 * math.pi * T["spacing"] * np.asarray(f, float) / v)


def kernel(T, sr, v):
    N = T["taps"]; M = (N - 1) // 2; K = T["grid"]
    A = loss(T, (np.arange(K) + 0.5) * sr / (2 * K), v); m = np.arange(M + 1)
    half = (A[None, :] * np.cos(math.pi * np.outer(m, np.arange(K) + 0.5) / K)).sum(axis=1) / K
    half *= 0.42 + 0.5 * np.cos(math.pi * m / (M + 1)) + 0.08 * np.cos(2 * math.pi * m / (M + 1))
    h = np.concatenate([half[:0:-1], half]); return (h / h.sum()).astype(np.float32).astype(np.float64)


def saturate(T, x):
    """The page's curve read as a WaveShaper reads it."""
    n = T["curveN"]; S = T["mol"] / T["drive"]
    c = (S * np.tanh((np.arange(n) / (n - 1) * 2 - 1) * T["span"] / S)).astype(np.float32).astype(np.float64)
    u = np.clip(np.asarray(x, float) * np.float32(1 / T["span"]), -1, 1); v = 0.5 * (u + 1) * (n - 1); k = np.minimum(np.floor(v).astype(int), n - 2); f = v - k
    return (1 - f) * c[k] + f * c[k + 1]


def highpass(sr, f0, q_db):
    """The Web Audio high-pass (its Q is in dB)."""
    w0 = 2 * math.pi * f0 / sr; al = math.sin(w0) / (2 * 10 ** (q_db / 20)); c = math.cos(w0)
    b = np.array([(1 + c) / 2, -(1 + c), (1 + c) / 2]); a = np.array([1 + al, -2 * c, 1 - al]); return b / a[0], a / a[0]


def run(T, x, sr, sec, speed, back=0.0, ret=1.0, lag=128):
    """Put x (one track) round the loop and return what comes back to the desk.
    lag: the samples this browser adds each time round a ring of nodes (the page measures it and takes it off the delay it asks for;
    what goes to the desk without having been round is delayed by the same amount, through a delay of its own)."""
    v = T["speeds"][str(speed)] if str(speed) in T["speeds"] else T["speeds"][f"{float(speed):g}"]
    h = kernel(T, sr, v); b, a = highpass(sr, T["low"], 20 * math.log10(math.sqrt(0.5))); M = (T["taps"] - 1) // 2
    d = float(np.float32(max(256, round(sec * sr) - M - lag) / sr)) * sr; di = int(math.floor(d)); fr = d - di     # the delay as the browser holds it: a 32-bit number of seconds
    n = len(x); s = np.zeros(n + 1); y = np.zeros(n); zi = np.zeros(2); x = np.asarray(x, float)
    B = max(1, di - 2 * M - 4); pos = 0     # a block shorter than the delay, so each block needs only what is already known
    while pos < n:
        e = min(n, pos + B)
        # the saturated signal, delayed, at these times and the 2M samples before them; then the loss filter (the browser's convolver
        # delays by nothing, so its output at n uses inputs n-2M..n) and the low roll-off
        j = np.arange(pos - 2 * M, e); t0 = j - di
        dl = np.where(t0 >= 0, (1 - fr) * s[np.clip(t0, 0, n)], 0.0) + np.where(t0 - 1 >= 0, fr * s[np.clip(t0 - 1, 0, n)], 0.0)
        yb, zi = lfilter(b, a, np.convolve(dl, h, mode="valid"), zi=zi)
        y[pos:e] = yb
        k = np.arange(pos, e) - lag; back_in = np.where(k >= 0, y[np.clip(k, 0, n - 1)], 0.0) if lag else yb
        s[pos:e] = saturate(T, x[pos:e] + back * back_in)
        pos = e
    if lag:
        d2 = float(np.float32(lag / sr)) * sr; i2 = int(math.floor(d2)); f2 = d2 - i2; yy = np.concatenate([np.zeros(i2 + 1), y])
        y = (1 - f2) * yy[1:n + 1] + f2 * yy[0:n]
    return ret * y

"""Measure single marimba notes the same way whether they are recordings or the model."""
import aifc, sys, json
import numpy as np

def read_aif(path):
    f = aifc.open(path, 'rb'); n, ch, w, sr = f.getnframes(), f.getnchannels(), f.getsampwidth(), f.getframerate()
    raw = f.readframes(n); f.close()
    if w == 3:
        a = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        x = (a[:, 0] << 16) | (a[:, 1] << 8) | a[:, 2]; x = np.where(x >= 1 << 23, x - (1 << 24), x) / float(1 << 23)
    else:
        x = np.frombuffer(raw, dtype='>i2').astype(np.float64) / 32768
    return x.reshape(-1, ch).mean(axis=1), sr

def onsets(x, sr, want=12):
    """note starts: the `want` most prominent peaks of a 10 ms envelope at least 1.2 s apart, each walked back to where it rose"""
    from scipy.signal import find_peaks
    h = int(0.01 * sr); d = 8; xs = x[: len(x) // d * d].reshape(-1, d)
    env = np.sqrt(np.convolve((xs * xs).mean(axis=1), np.ones(h // d) / (h // d), mode='same')); sd = sr / d
    pk, pr = find_peaks(env, distance=int(1.2 * sd), prominence=env.max() * 0.02)
    keep = np.sort(pk[np.argsort(pr['prominences'])[-want:]])
    out = []
    for k in keep:
        j = k
        while j > 0 and env[j] > 0.1 * env[k]: j -= 1
        # refine on the raw signal: first sample over 3 % of the local peak within 30 ms around
        a0 = max(0, int(j * d - 0.03 * sr)); b0 = int(k * d + 0.01 * sr); seg = np.abs(x[a0:b0]); out.append(a0 + int(np.argmax(seg > 0.03 * seg.max())))
    return out

def env_of(x, sr, f, t0, t1, win):
    n0 = max(0, int((t0 - win) * sr)); n1 = min(len(x), int((t1 + win) * sr)); t = np.arange(n0, n1) / sr
    z = x[n0:n1] * np.exp(-2j * np.pi * f * t); w = np.hanning(int(win * sr) | 1); w /= w.sum()
    z = 2 * np.convolve(z, w, mode='same'); return t, z

def peak_freq(x, sr, f, t0, dur, span=0.06):
    n0 = int(t0 * sr); seg = x[n0:n0 + int(dur * sr)]; seg = seg * np.hanning(len(seg)); N = 1 << 18
    sp = np.abs(np.fft.rfft(seg, N)); fr = np.fft.rfftfreq(N, 1 / sr); m = (fr > f * (1 - span)) & (fr < f * (1 + span))
    if not m.any(): return None, 0
    k = np.argmax(sp * m); return fr[k], sp[k]

def note(x, sr, t0, fguess):
    """t0: onset time. returns measurements of the fundamental and the partials near 4x and 10x"""
    f1, a1 = peak_freq(x, sr, fguess, t0 + 0.03, 0.5, 0.04)
    out = {'f1': f1}
    win = max(0.008, 4 / f1)
    t, z = env_of(x, sr, f1, t0 - 0.02, t0 + 1.2, win); e = np.abs(z); k = np.argmax(e)
    out['peak1'] = float(e[k]); out['rise_ms'] = float((t[k] - t0) * 1000)
    # time for the fundamental to go from 10 % to 90 % of its peak
    pre = e[:k + 1]; i10 = np.argmax(pre > 0.1 * e[k]); i90 = np.argmax(pre > 0.9 * e[k]); out['rise1090_ms'] = float((t[i90] - t[i10]) * 1000)
    # decay: fit from 20 ms after the peak until 30 dB down or 1 s
    m = (t > t[k] + 0.03) & (t < t[k] + 1.0) & (e > e[k] * 0.03)
    out['decay1'] = float(-np.polyfit(t[m], np.log(e[m]), 1)[0]) if m.sum() > 20 else None
    for name, r in (('p2', 4.0), ('p3', 10.0)):
        if f1 * r * 1.1 > sr / 2: out[name] = None; continue
        fp, _ = peak_freq(x, sr, f1 * r, t0 + 0.002, 0.08 if r == 4 else 0.04, 0.09)
        wn = 0.004
        tt, zz = env_of(x, sr, fp, t0 - 0.01, t0 + 0.4, wn); ee = np.abs(zz); kk = np.argmax(ee)
        mm = (tt > tt[kk] + 0.006) & (tt < tt[kk] + 0.3) & (ee > ee[kk] * 0.05)
        dec = float(-np.polyfit(tt[mm], np.log(ee[mm]), 1)[0]) if mm.sum() > 20 else None
        out[name] = {'ratio': float(fp / f1), 'level_db': float(20 * np.log10(ee[kk] / e[k] + 1e-12)), 'decay': dec}
    # the knock: peak of everything above 12 x f1 against the fundamental's peak
    from scipy import signal
    if 12 * f1 < 0.45 * sr:
        sos = signal.butter(4, 12 * f1, 'hp', fs=sr, output='sos'); y = signal.sosfilt(sos, x[int((t0 - 0.01) * sr):int((t0 + 0.05) * sr)])
        out['knock_db'] = float(20 * np.log10(np.max(np.abs(y)) / e[k] + 1e-12))
    return out

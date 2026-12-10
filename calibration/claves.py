"""Measure clave hits: the pitches that sound (both sticks ring), the next partial of each, and how fast each dies.
The recordings are the Versilian Community Sample Library's "Claves" (CC0; github.com/sgossner/VCSL).
usage: claves.py <folder of wav files> <out.json>"""
import sys, json, os, warnings
import numpy as np
from scipy.io import wavfile
from scipy import signal
warnings.simplefilter('ignore')
def one(path):
    sr, x = wavfile.read(path); x = x.astype(float); x = x.mean(axis=1) if x.ndim > 1 else x; x /= np.abs(x).max(); on = int(np.argmax(np.abs(x) > 0.05)); t = np.arange(len(x)) / sr
    seg = x[on:on + int(0.25 * sr)]; seg = seg * np.hanning(len(seg)) ** 0.5; N = 1 << 18; sp = np.abs(np.fft.rfft(seg, N)); fr = np.fft.rfftfreq(N, 1 / sr)
    pk, _ = signal.find_peaks(sp * ((fr > 800) & (fr < 16000)), distance=int(40 / (fr[1] - fr[0])), prominence=sp.max() * 0.02); pk = pk[np.argsort(sp[pk])[::-1][:8]]
    out = []
    for q in sorted(pk):
        f = float(fr[q]); w = np.hanning(int(0.006 * sr) | 1); w /= w.sum(); e = np.abs(np.convolve(x * np.exp(-2j * np.pi * f * t), w, mode='same')); k = on + int(np.argmax(e[on:on + int(0.02 * sr)]))
        m = (t > t[k] + 0.005) & (e > e[k] * 0.05); m &= np.cumprod(m | (t <= t[k] + 0.005)).astype(bool)
        out.append(dict(f=f, level_db=float(20 * np.log10(e[k])), rate=float(-np.polyfit(t[m], np.log(e[m]), 1)[0]) if m.sum() > 30 else None))
    top = max(o['level_db'] for o in out)
    for o in out: o['level_db'] -= top
    return out
if __name__ == '__main__':
    res = {n: one(os.path.join(sys.argv[1], n)) for n in sorted(os.listdir(sys.argv[1])) if n.lower().endswith('.wav')}
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    for n, ps in res.items(): print(f"{n[:27]:27s} " + '  '.join(f"{p['f']:.0f} Hz {p['level_db']:+.0f} dB {6.908 / p['rate'] if p['rate'] else float('nan'):.2f}s" for p in ps))

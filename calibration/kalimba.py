"""Measure single kalimba notes: pitch, where the overtones sit, how fast each part dies and how strong it starts.
The recordings are the Versilian Community Sample Library's "Kalimba, Tanzania" and "Kalimba, Kenya" (CC0; github.com/sgossner/VCSL).
The files are named an octave below what sounds (A#2 sounds at 239 Hz), so the note is looked for an octave above its name. Other tines
ring along after a pluck, so the note is read from the first half second and the overtones from the first 60 ms.
usage: kalimba.py <folder of wav files> <out.json> [octaves to add to the name, default 1]"""
import sys, json, os, re, warnings
import numpy as np
from scipy.io import wavfile
from scipy import signal
warnings.simplefilter('ignore')
OCT = int(sys.argv[3]) if len(sys.argv) > 3 else 1
NAMES = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())}
def env(x, sr, f, t0, t1, win):
    n0 = max(0, int((t0 - win) * sr)); n1 = min(len(x), int((t1 + win) * sr)); t = np.arange(n0, n1) / sr
    w = np.hanning(int(win * sr) | 1); w /= w.sum(); return t, np.abs(2 * np.convolve(x[n0:n1] * np.exp(-2j * np.pi * f * t), w, mode='same'))
def rate(t, e, a, b, floor):
    m = (t >= a) & (t <= b) & (e > floor); m &= np.cumprod(m | (t < a)).astype(bool)
    return (float(-np.polyfit(t[m], np.log(e[m]), 1)[0]), float(t[m][-1] - t[m][0])) if m.sum() > 30 and t[m][-1] - t[m][0] > 0.03 else (None, 0.0)
def one(path):
    sr, d = wavfile.read(path); x = d.astype(np.float64); x = x.mean(axis=1) if x.ndim > 1 else x; x /= np.max(np.abs(x))
    m = re.search(r'_([A-G]#?)(\d)_', os.path.basename(path)); midi = 12 * (int(m.group(2)) + 1 + OCT) + NAMES[m.group(1)]; fg = 440 * 2 ** ((midi - 69) / 12)
    on = int(np.argmax(np.abs(x) > 0.05)); t0 = on / sr; dur = len(x) / sr - t0
    seg = x[on + int(0.02 * sr):on + int(min(0.5, dur - 0.05) * sr)]; N = 1 << 19; sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), N)); fr = np.fft.rfftfreq(N, 1 / sr)
    # the note: the strongest peak within a tone and a half of what the file's name says
    b = (fr > fg * 2 ** (-3 / 12)) & (fr < fg * 2 ** (3 / 12)); f1 = float(fr[np.argmax(sp * b)])
    out = dict(midi=midi, named=fg, f1=f1, cents=float(1200 * np.log2(f1 / fg)), dur=dur)
    win = max(0.01, 6 / f1); t, e = env(x, sr, f1, t0, t0 + dur - 0.05, win); k = int(np.argmax(e * (t < t0 + 0.3))); out['peak1'] = float(e[k])
    r, span = rate(t, e, t[k] + 0.05, t0 + dur - 0.1, e[k] * 0.03); out['decay1'] = r; out['fit1_s'] = span
    # overtones: the strongest peak of the first 60 ms in each band where a clamped strip's second and third partials could be
    s0 = x[on:on + int(0.06 * sr)]; s0 = s0 * np.hanning(len(s0)); sp0 = np.abs(np.fft.rfft(s0, 1 << 17)); f0 = np.fft.rfftfreq(1 << 17, 1 / sr)
    parts = []
    for lo, hi in ((5.2, 8.0), (14.5, 21.5)):
        b2 = (f0 > lo * f1) & (f0 < min(hi * f1, 0.45 * sr))
        if not b2.any(): parts.append(None); continue
        fp = float(f0[np.argmax(sp0 * b2)]); tt, ee = env(x, sr, fp, t0, t0 + min(dur - 0.05, 1.5), max(0.003, 8 / fp)); kk = int(np.argmax(ee * (tt < t0 + 0.1)))
        rr, sp_ = rate(tt, ee, tt[kk] + 0.004, t0 + min(dur - 0.05, 1.5), ee[kk] * 0.05)
        parts.append(dict(ratio=fp / f1, f=fp, level_db=float(20 * np.log10(ee[kk] / e[k])), decay=rr, fit_s=sp_))
    out['parts'] = parts
    return out
if __name__ == '__main__':
    res = {}
    for name in sorted(os.listdir(sys.argv[1])):
        if name.lower().endswith('.wav'): res[name] = one(os.path.join(sys.argv[1], name))
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    print("note  named Hz   found Hz  cents   rings s (T60)   second partial: ratio, dB at start, T60 s     third partial")
    for name, r in sorted(res.items(), key=lambda q: q[1]['f1']):
        f = lambda p: f"{p['ratio']:5.2f} {p['level_db']:+6.1f} {6.908 / p['decay'] if p['decay'] else float('nan'):5.2f}" if p else "    -            "
        print(f"{r['midi']:3d}  {r['named']:7.1f}  {r['f1']:8.1f}  {r['cents']:+5.0f}   {6.908 / r['decay1'] if r['decay1'] else float('nan'):6.2f}          {f(r['parts'][0])}          {f(r['parts'][1])}")

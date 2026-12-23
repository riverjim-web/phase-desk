"""Closed against open in the first milliseconds: level by band in short windows after the hit. usage: python -I hh_early.py <wav folder>"""
import sys, os, glob, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
warnings.simplefilter('ignore'); W = sys.argv[1]
B = [(300, 700), (700, 1400), (1400, 2800), (2800, 5600), (5600, 11000), (11000, 20000)]
WIN = [(0, 3), (3, 10), (10, 30), (30, 80), (80, 200)]
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return sr, (x if x.ndim == 1 else x.mean(axis=1))
print('bands: ' + ' '.join('%d-%d' % b for b in B) + ' ; each cell: dB re full scale rms in that window; windows ms: ' + ' '.join('%d-%d' % w for w in WIN))
for mic in ('oh', 'snaremic'):
    for vl in (2, 3, 4):
        for art in ('closed', 'half', 'open'):
            acc = np.zeros((len(WIN), len(B))); fs = sorted(glob.glob(os.path.join(W, mic, '%s_hh_%s_vl%d_rr*.wav' % (mic, art, vl))))
            for p in fs:
                sr, m = load(p); e = np.abs(m); on = int(np.argmax(e > 0.1 * e.max()))
                for j, (lo, hi) in enumerate(B):
                    y = sosfilt(butter(4, [lo, min(hi, sr / 2 * .98)], btype='band', fs=sr, output='sos'), m)     # causal, so nothing leaks backwards in time
                    for i, (a, b) in enumerate(WIN): acc[i, j] += (y[on + int(a * sr / 1000):on + int(b * sr / 1000)] ** 2).mean() / len(fs)
            d = 10 * np.log10(acc + 1e-20)
            for i, w in enumerate(WIN): print('%-8s vl%d %-6s %3d-%-3d ms: ' % (mic, vl, art, w[0], w[1]) + ' '.join('%6.1f' % v for v in d[i]))
        print()

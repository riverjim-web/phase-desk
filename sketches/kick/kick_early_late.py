import sys, os, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import find_peaks
warnings.simplefilter('ignore')
W = sys.argv[1]
def load(p): sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31; return sr, (x if x.ndim == 1 else x.mean(axis=1))
for mic in ('kickmic', 'oh'):
  for vl in (1, 3, 4):
    for lab, t0, t1 in (('first 150 ms', 0.0, 0.15), ('150-400 ms', 0.15, 0.4), ('500-1300 ms', 0.5, 1.3)):
        acc = 0
        for rr in (1, 2, 3, 4):
            sr, m = load(os.path.join(W, mic, '%s_kick_snoff_vl%d_rr%d.wav' % (mic, vl, rr))); e = np.abs(m); on = int(np.argmax(e > 0.05 * e.max()))
            s = m[on + int(t0 * sr):on + int(t1 * sr)]; s = s * np.hanning(len(s)); n = 1 << 18; acc = acc + np.abs(np.fft.rfft(s, n)) ** 2
            if rr == 1 and lab == 'first 150 ms': ref = None
        f = np.fft.rfftfreq(n, 1 / sr); k = (f > 30) & (f < 620); d = 10 * np.log10(acc[k] + 1e-30); fk = f[k]
        if lab == 'first 150 ms': top = d.max()
        p, _ = find_peaks(d, prominence=5, distance=int(8 / (f[1] - f[0])))
        print('%-7s vl%d %-12s ' % (mic, vl, lab) + '  '.join('%.0f(%.0f)' % (fk[i], d[i] - top) for i in p if d[i] - top > -62))
    print()

"""First look at the Virtuosity Drums kick. usage: python -I kick_look.py <wav folder>"""
import sys, os, glob, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float)
    if x.ndim == 1: x = x[:, None]
    return sr, x / 2 ** 31 if np.abs(x).max() > 2 ** 23 else x / 2 ** 23
def onset(x, sr):
    e = np.abs(x).max(axis=1); return int(np.argmax(e > 0.05 * e.max()))
def band(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), x)
W = sys.argv[1]
for mic in ('kickmic', 'oh', 'room'):
    print('\n=====', mic)
    for sn in ('snoff',):
        for vl in (1, 2, 3, 4):
            rows = []
            for rr in (1, 2, 3, 4):
                p = os.path.join(W, mic, '%s_kick_%s_vl%d_rr%d.wav' % (mic, sn, vl, rr))
                sr, x = load(p); ch = x.shape[1]; m = x.mean(axis=1); on = onset(x, sr)
                seg = m[on:on + int(1.5 * sr)]; n = 1 << 18
                P = np.abs(np.fft.rfft(seg * np.hanning(2 * len(seg))[len(seg):], n)) ** 2; f = np.fft.rfftfreq(n, 1 / sr)
                lowm = (f > 25) & (f < 400); pk = []
                Pl = P.copy(); 
                for _ in range(5):
                    i = np.argmax(np.where(lowm, Pl, 0)); pk.append((f[i], 10 * np.log10(Pl[i] / P[lowm].max()))); Pl[(f > f[i] * 0.88) & (f < f[i] * 1.12)] = 0
                hi = band(m, sr, 1000, 12000)[on:on + int(0.3 * sr)]; tot = (seg[:int(0.3 * sr)] ** 2).sum()
                rows.append((np.abs(m).max(), len(m) / sr, ch, pk, 10 * np.log10((hi ** 2).sum() / tot)))
            pkm = rows[0][3]
            print('vl%d  peak %s  len %.2fs ch%d  >1kHz %s dB' % (vl, ' '.join('%.3f' % r[0] for r in rows), rows[0][1], rows[0][2], ' '.join('%.0f' % r[4] for r in rows)))
            for r in rows[:2]: print('      low peaks: ' + '  '.join('%.1f Hz (%.0f)' % q for q in sorted(r[3])))

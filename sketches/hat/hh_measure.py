"""Hi-hat recordings: level by band, ring by band, brightness. usage: python -I hh_measure.py <wav folder>"""
import sys, os, glob, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert
warnings.simplefilter('ignore')
W = sys.argv[1]
BANDS = [(100, 300), (300, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000), (12000, 20000)]
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return sr, (x if x.ndim == 1 else x.mean(axis=1))
def bp(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, min(hi, sr / 2 * 0.98)], btype='band', fs=sr, output='sos'), x)
def onset(m): e = np.abs(m); return int(np.argmax(e > 0.1 * e.max()))
def t60(env, sr, d0=-5, d1=-25):
    pk = np.argmax(env); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12); i0 = np.argmax(db < d0); i1 = np.argmax(db < d1)
    if i1 <= i0 + 20: return np.nan
    return -60 / np.polyfit(np.arange(i0, i1) / sr, db[i0:i1], 1)[0]
def smooth(env, sr, ms=3): k = max(1, int(ms * sr / 1000)); return np.convolve(env, np.ones(k) / k, mode='same')
def measure(m, sr, span):
    on = onset(m); s = m[max(on - 48, 0):on + int(span * sr)]; tot = (s ** 2).sum(); out = {}
    out['bands'] = [10 * np.log10((bp(m, sr, lo, hi)[max(on - 48, 0):on + int(span * sr)] ** 2).sum() / tot + 1e-15) for lo, hi in BANDS]
    out['t60'] = [t60(smooth(np.abs(hilbert(bp(m, sr, lo, hi)))[max(on - 48, 0):], sr), sr) for lo, hi in BANDS]
    P = np.abs(np.fft.rfft(s * np.hanning(2 * len(s))[len(s):])) ** 2; f = np.fft.rfftfreq(len(s), 1 / sr); k = (f > 200) & (f < 20000)
    out['centroid'] = (f[k] * P[k]).sum() / P[k].sum()
    edges = 2 ** np.arange(np.log2(500), np.log2(20000), 1 / 3); third = [P[(f >= a) & (f < a * 2 ** (1 / 3))].mean() for a in edges]; out['peak3'] = edges[int(np.argmax(third))] * 2 ** (1 / 6)
    out['peak'] = np.abs(m).max(); out['len'] = len(m) / sr; out['rise'] = (np.argmax(np.abs(m)) - on) / sr * 1000
    return out
if __name__ == '__main__':
    for mic in ('snaremic', 'oh'):
        print('\n===== %s   bands: %s' % (mic, ' '.join('%d-%d' % b for b in BANDS)))
        for art, span in (('closed', 0.4), ('half', 1.0), ('34', 1.5), ('open', 2.5), ('pedal', 0.4)):
            for vl in (1, 2, 3, 4):
                fs = sorted(glob.glob(os.path.join(W, mic, '%s_hh_%s_vl%d_rr*.wav' % (mic, art, vl))))
                if not fs: continue
                R = [measure(*reversed(load(p)), span) for p in fs]
                med = lambda key: np.nanmedian(np.array([r[key] for r in R], dtype=float), axis=0)
                print('%-6s vl%d n%d  peak %.3f len %.1fs rise %.1fms centroid %5.0f Hz  third-octave peak %5.0f Hz' % (art, vl, len(fs), med('peak'), med('len'), med('rise'), med('centroid'), med('peak3')))
                print('          level dB ' + ' '.join('%6.1f' % v for v in med('bands')) + '\n          T60 s    ' + ' '.join('%6.3f' % v for v in med('t60')))

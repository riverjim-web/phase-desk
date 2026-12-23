"""The model measured as the recordings are. usage: HAT_WAV=<folder of WAV copies> python -I hat_compare.py ["dict of overrides"]"""
import sys, os, glob, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr
W = os.environ.get('HAT_WAV', ''); SR = 48000
EDGES = 2 ** np.arange(np.log2(250), np.log2(20000), 1 / 3)
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return x if x.ndim == 1 else x.mean(axis=1)
def bp(x, lo, hi): return sosfiltfilt(butter(4, [lo, min(hi, SR / 2 * 0.98)], btype='band', fs=SR, output='sos'), x)
def onset(m): e = np.abs(m); return int(np.argmax(e > 0.1 * e.max()))
def third(m, a, b):
    on = onset(m); s = m[on + int(a * SR):on + int(b * SR)]; n = 1 << 17; P = np.abs(np.fft.rfft(s * np.hanning(len(s)), n)) ** 2; f = np.fft.rfftfreq(n, 1 / SR)
    return np.array([P[(f >= e) & (f < e * 2 ** (1 / 3))].mean() for e in EDGES])
def facts(m, a, b):
    on = onset(m); s = m[on + int(a * SR):on + int(b * SR)]; P = np.abs(np.fft.rfft(s)) ** 2; f = np.fft.rfftfreq(len(s), 1 / SR); k = (f > 1000) & (f < 20000)
    env = np.abs(hilbert(bp(m, 4000, 8000)))[max(on - 24, 0):]; kk = int(.002 * SR); env = np.convolve(env, np.ones(kk) / kk, mode='same'); pk = np.argmax(env[:int(.05 * SR)]); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12)
    t60 = []
    for lo, hi in ((1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000), (12000, 20000)):
        e2 = np.abs(hilbert(bp(m, lo, hi)))[max(on - 24, 0):]; e2 = np.convolve(e2, np.ones(kk * 3) / (kk * 3), mode='same'); p2 = np.argmax(e2); d2 = 20 * np.log10(e2[p2:] / e2[p2] + 1e-12); i0 = np.argmax(d2 < -5); i1 = np.argmax(d2 < -25)
        t60.append(-60 / np.polyfit(np.arange(i0, i1) / SR, d2[i0:i1], 1)[0] if i1 > i0 + 20 else np.nan)
    return (f[k] * P[k]).sum() / P[k].sum(), np.argmax(db < -20) / SR * 1000, t60, np.abs(m).max()
def show(lab, T, F):
    d = 10 * np.log10(T + 1e-30); d -= d[9:].max()      # re the strongest third octave from 2 kHz up
    print('%-26s' % lab + ' '.join('%4.0f' % v for v in d) + ' | cen %5.0f | -20 dB %4.0f ms | T60 ' % (F[0], F[1]) + ' '.join('%5.2f' % v for v in F[2]) + ' | pk %.3g' % F[3])
if __name__ == '__main__':
    over = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
    print('third octaves (energy per Hz, dB re the strongest above 2 kHz): ' + ' '.join('%.0f' % (e * 2 ** (1 / 6)) for e in EDGES) + ' | centroid above 1 kHz | 4-8 kHz band falls 20 dB | T60 s in 1-2k 2-4k 4-8k 8-12k 12-20k')
    for art, a, b in (('closed', 0, .25), ('open', .02, 1.5)):
        for mic in ('oh', 'snaremic'):
            for vl in (1, 2, 3, 4):
                fs = sorted(glob.glob(os.path.join(W, mic, '%s_hh_%s_vl%d_rr*.wav' % (mic, art, vl))))
                if not fs: continue
                M = [load(p) for p in fs]; T = np.mean([third(m, a, b) / (m ** 2).sum() for m in M], axis=0); Fz = [facts(m, a, b) for m in M]
                show('rec %s %s vl%d' % (mic, art, vl), T, (np.median([z[0] for z in Fz]), np.median([z[1] for z in Fz]), np.nanmedian([z[2] for z in Fz], axis=0), np.median([z[3] for z in Fz])))
        B = hr.build(over)
        for v0 in (0.5, 1.5, 3.0, 6.0):
            p, st = hr.strike(B, v0=v0, pedal=1.0 if art == 'closed' else 0.0, dur=0.6 if art == 'closed' else 3.0); p = np.concatenate([np.zeros(240), p])
            show('MODEL %s v0 %.1f' % (art, v0), third(p, a, b), facts(p, a, b)); print('      force %.0f N, contact %.2f ms' % (st['force'], st['contact_ms']))

"""Measure the model exactly as the recordings were measured, side by side."""
import sys, os, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert
warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # my own scripts only; the recordings live elsewhere
import kick_ref as km
W = os.environ.get('KICK_WAV', '')   # folder of the recordings as WAV: kickmic/, oh/, room/ (see the recordings README)
WINS = [(5, 15), (15, 30), (30, 60), (60, 100), (100, 160), (160, 260)]
def bp(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), x)
def measure(m, sr):
    m = np.concatenate([np.zeros(2400), m]); e = np.abs(m); on = int(np.argmax(e > 0.05 * e.max()))
    a = hilbert(bp(m, sr, 55, 125)); fi = np.diff(np.unwrap(np.angle(a))) * sr / 2 / np.pi; env = np.abs(a)
    gl = [np.median(fi[on + int(w0 * sr / 1000):on + int(w1 * sr / 1000)]) for w0, w1 in WINS]
    pk = on + np.argmax(env[on:on + int(0.1 * sr)]); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12); t = np.arange(len(db)) / sr
    i0 = np.argmax(db < -3); i1 = np.argmax(db < -20); t60 = -60 / np.polyfit(t[i0:i1], db[i0:i1], 1)[0] if i1 > i0 + 50 else np.nan
    s = m[on:on + int(0.3 * sr)]; tot = (s ** 2).sum(); bands = [10 * np.log10((bp(m, sr, lo, hi)[on:on + int(0.3 * sr)] ** 2).sum() / tot) for lo, hi in ((125, 250), (250, 1000), (1000, 3000), (3000, 8000))]
    seg = m[on:on + int(0.15 * sr)]; n = 1 << 18; Pw = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n)) ** 2; f = np.fft.rfftfreq(n, 1 / sr)
    pkdb = lambda lo, hi: 10 * np.log10(Pw[(f > lo) & (f < hi)].max() / Pw[(f > 60) & (f < 110)].max())
    return gl, t60, bands, [pkdb(138, 162), pkdb(205, 235)], np.abs(m).max()
def rec(vl):
    R = []
    for rr in (1, 2, 3, 4):
        sr, x = wavfile.read(os.path.join(W, 'kickmic', 'kickmic_kick_snoff_vl%d_rr%d.wav' % (vl, rr))); x = x.astype(float) / 2 ** 31
        g, t, b, p, pk = measure(x, sr); R.append(g + [t] + b + p + [pk])
    return np.median(np.array(R), axis=0)
def show(lab, r): print('%-22s' % lab + ' '.join('%5.1f' % v for v in r[:6]) + ' | %.2f | ' % r[6] + ' '.join('%4.0f' % v for v in r[7:11]) + ' | %4.0f %4.0f | %.3g' % (r[11], r[12], r[13]))
if __name__ == '__main__':
    print('                      Hz at ' + ' '.join('%d-%d' % w for w in WINS) + ' ms | T60 | bands 125-250 250-1k 1-3k 3-8k dB | 146 and 220 peaks dB | peak')
    for vl in (1, 2, 3, 4): show('recorded vl%d' % vl, rec(vl))
    R = {}
    over = eval(sys.argv[1]) if len(sys.argv) > 1 else {}
    for v0 in (0.11, 0.37, 1.0, 3.0):
        p = km.render(dict(R, v0=v0, dur=1.0, **over)); g, t, b, pk2, pk = measure(p, 48000); show('model v0 %.2f m/s' % v0, np.array(g + [t] + b + pk2 + [pk]))

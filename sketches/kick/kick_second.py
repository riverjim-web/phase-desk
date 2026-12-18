import sys, os, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert
warnings.simplefilter('ignore')
W = sys.argv[1]
def load(p): sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31; return sr, (x if x.ndim == 1 else x.mean(axis=1))
def bp(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), x)
wins = [(5, 15), (15, 30), (30, 60), (60, 100), (100, 160), (160, 260)]
for lo, hi, lab in ((55, 125, 'note'), (125, 185, 'second')):
    print(lab, '(band %d-%d Hz): Hz in windows ' % (lo, hi) + ' '.join('%d-%d' % w for w in wins) + ' ms | level of band at its peak beside the note band (dB) | T60 s')
    for vl in (1, 2, 3, 4):
        R = []
        for rr in (1, 2, 3, 4):
            sr, m = load(os.path.join(W, 'kickmic', 'kickmic_kick_snoff_vl%d_rr%d.wav' % (vl, rr))); e = np.abs(m); on = int(np.argmax(e > 0.05 * e.max()))
            a = hilbert(bp(m, sr, lo, hi)); fi = np.diff(np.unwrap(np.angle(a))) * sr / 2 / np.pi; env = np.abs(a)
            ref = np.abs(hilbert(bp(m, sr, 55, 125)))[on:on + int(.1 * sr)].max()
            pk = on + np.argmax(env[on:on + int(0.1 * sr)]); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12); t = np.arange(len(db)) / sr
            i0 = np.argmax(db < -3); i1 = np.argmax(db < -25); t60 = -60 / np.polyfit(t[i0:i1], db[i0:i1], 1)[0]
            R.append([np.median(fi[on + int(w0 * sr / 1000):on + int(w1 * sr / 1000)]) for w0, w1 in wins] + [20 * np.log10(env[pk] / ref), t60])
        R = np.median(np.array(R), axis=0)
        print('  vl%d  ' % vl + ' '.join('%6.1f' % v for v in R[:6]) + '   | %5.1f | %.2f' % (R[6], R[7]))

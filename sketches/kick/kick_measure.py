"""Kick: pitch against time, ring, peaks by microphone. usage: python -I kick_measure.py <wav folder>"""
import sys, os, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert, find_peaks
warnings.simplefilter('ignore')
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return sr, (x[:, None] if x.ndim == 1 else x)
def onset(m): e = np.abs(m); return int(np.argmax(e > 0.05 * e.max()))
def bp(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), x)
W = sys.argv[1]; name = lambda mic, sn, vl, rr: os.path.join(W, mic, '%s_kick_%s_vl%d_rr%d.wav' % (mic, sn, vl, rr))
print('--- kick microphone: the note against time (Hz, from the turning of the 55-125 Hz band), and its ring')
wins = [(5, 15), (15, 30), (30, 60), (60, 100), (100, 160), (160, 260), (260, 400)]
print('      ' + ' '.join('%7s' % ('%d-%d' % w) for w in wins) + ' ms |  T60 early  late (s) | zero-cross Hz: first three periods, then at 100 ms')
for sn in ('snoff', 'snon'):
  for vl in (1, 2, 3, 4):
    for rr in (1, 2):
        sr, x = load(name('kickmic', sn, vl, rr)); m = x.mean(axis=1); on = onset(m)
        a = hilbert(bp(m, sr, 55, 125)); ph = np.unwrap(np.angle(a)); fi = np.diff(ph) * sr / 2 / np.pi; env = np.abs(a)
        row = [np.median(fi[on + int(w0 * sr / 1000):on + int(w1 * sr / 1000)]) for w0, w1 in wins]
        pk = on + np.argmax(env[on:on + int(0.1 * sr)]); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12); t = np.arange(len(db)) / sr
        def t60(d0, d1):
            i0 = np.argmax(db < d0); i1 = np.argmax(db < d1)
            return -60 / np.polyfit(t[i0:i1], db[i0:i1], 1)[0] if i1 > i0 + 50 else np.nan
        lp = sosfiltfilt(butter(4, 250, fs=sr, output='sos'), m); z = np.where((lp[:-1] < 0) & (lp[1:] >= 0))[0]; z = z[z > on - 50]
        zt = z + lp[z] / (lp[z] - lp[z + 1]); per = np.diff(zt) / sr; zf = 1 / per; k100 = np.argmin(np.abs(zt[:-1] / sr - on / sr - 0.1))
        print('%s vl%d rr%d ' % (sn[2:], vl, rr) + ' '.join('%7.1f' % v for v in row) + '    |  %.2f  %.2f  | %s ... %.1f' % (t60(-3, -20), t60(-20, -40), ' '.join('%.1f' % v for v in zf[:3]), zf[k100]))
print('\n--- peaks below 700 Hz, by microphone (mean power over the four takes; dB under the strongest; first 0.6 s)')
for mic in ('kickmic', 'oh', 'room'):
    for vl in (1, 4):
        acc = 0
        for rr in (1, 2, 3, 4):
            sr, x = load(name(mic, 'snoff', vl, rr)); m = x.mean(axis=1); on = onset(m); seg = m[on:on + int(0.6 * sr)] * np.hanning(2 * int(0.6 * sr))[int(0.6 * sr):][:len(m[on:on + int(0.6 * sr)])]
            n = 1 << 18; acc = acc + np.abs(np.fft.rfft(seg, n)) ** 2
        f = np.fft.rfftfreq(n, 1 / sr); k = f < 700; d = 10 * np.log10(acc[k] / acc[k].max())
        p, pr = find_peaks(d, prominence=4, distance=int(6 / (f[1] - f[0])))
        print('%-7s vl%d: ' % (mic, vl) + '  '.join('%.0f(%.0f)' % (f[i], d[i]) for i in p if d[i] > -40 and f[i] > 30))
print('\n--- the click: energy by band beside the whole hit, kick microphone and overhead (dB), and peak sample level of the overhead takes')
for mic in ('kickmic', 'oh'):
    for vl in (1, 2, 3, 4):
        out = []
        for lo, hi in ((250, 1000), (1000, 3000), (3000, 8000), (8000, 16000)):
            v = []
            for rr in (1, 2, 3, 4):
                sr, x = load(name(mic, 'snoff', vl, rr)); m = x.mean(axis=1); on = onset(m); s = m[on:on + int(0.3 * sr)]
                v.append(10 * np.log10((bp(m, sr, lo, hi)[on:on + int(0.3 * sr)] ** 2).sum() / (s ** 2).sum()))
            out.append(np.median(v))
        print('%-7s vl%d  250-1k %.0f  1-3k %.0f  3-8k %.0f  8-16k %.0f' % ((mic, vl) + tuple(out)))
sr, x = load(name('oh', 'snoff', 1, 1)); print('oh vl1 rr1: channels', x.shape, 'peak at %.3f s of %.2f s, value %.3f; rms first 0.3 s %.4f; rms 0.3-0.6 %.4f' % (np.argmax(np.abs(x).max(axis=1)) / sr, len(x) / sr, np.abs(x).max(), np.sqrt((x[:int(.3 * sr)] ** 2).mean()), np.sqrt((x[int(.3 * sr):int(.6 * sr)] ** 2).mean())))
sr, x = load(name('oh', 'snoff', 2, 1)); print('oh vl2 rr1: peak %.3f rms first 0.3 s %.4f' % (np.abs(x).max(), np.sqrt((x[:int(.3 * sr)] ** 2).mean())))

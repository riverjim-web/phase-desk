"""Open hi-hat: are single partials resolved in the tail, how many per kHz, and do low partials glide? usage: python -I hh_lines.py <wav folder>"""
import sys, os, glob, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import find_peaks, medfilt
warnings.simplefilter('ignore'); W = sys.argv[1]; rng = np.random.default_rng(5)
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return sr, (x if x.ndim == 1 else x.mean(axis=1))
def onset(m): e = np.abs(m); return int(np.argmax(e > 0.1 * e.max()))
BANDS = [(400, 1000), (1000, 2000), (2000, 3000), (3000, 4000), (4000, 6000), (6000, 8000), (8000, 12000)]
def lines(sig, sr, over=13.0):
    """Peaks standing `over` dB above the running median of the power spectrum. For noise a bin does that about once in a million."""
    n = len(sig); P = np.abs(np.fft.rfft(sig * np.hanning(n))) ** 2; f = np.fft.rfftfreq(n, 1 / sr); d = 10 * np.log10(P + 1e-30)
    w = int(300 / (f[1] - f[0])) | 1; base = 10 * np.log10(medfilt(P, w) + 1e-30); pk, _ = find_peaks(d - base, height=over, distance=3)
    top = np.sort(P)[::-1]; out = []
    for lo, hi in BANDS:
        k = (f >= lo) & (f < hi); q = np.sort(P[k])[::-1]; out.append((np.sum((f[pk] >= lo) & (f[pk] < hi)) / ((hi - lo) / 1000), q[:max(1, len(q) // 20)].sum() / q.sum()))
    return out, f[pk]
print('bands Hz: ' + ' '.join('%d-%d' % b for b in BANDS))
print('lines per kHz standing 13 dB above the running median, and (share of the power in the strongest 5 % of bins; noise gives 0.20)')
for mic in ('snaremic', 'oh'):
    for vl in (1, 2, 3, 4):
        for p in sorted(glob.glob(os.path.join(W, mic, '%s_hh_open_vl%d_rr*.wav' % (mic, vl))))[:2]:
            sr, m = load(p); on = onset(m)
            for t0, T in ((0.5, 2.0),):
                s = m[on + int(t0 * sr):on + int((t0 + T) * sr)]; r, fl = lines(s, sr)
                S = np.fft.rfft(s); nz = np.fft.irfft(np.convolve(np.abs(S), np.ones(400) / 400, mode='same') * np.exp(2j * np.pi * rng.random(len(S))), len(s)); rn, _ = lines(nz, sr)
                print('  %-8s open vl%d %s %.1f-%.1fs: ' % (mic, vl, os.path.basename(p)[-7:-4], t0, t0 + T) + ' '.join('%3.0f(%.2f)' % v for v in r) + '   | noise: ' + ' '.join('%2.0f' % v[0] for v in rn))
print('\nthe same on a closed hit (0.02 to 0.22 s) and a half-open one (0.2 to 1.2 s), snare microphone')
for art, t0, T in (('closed', .02, .2), ('half', .2, 1.0), ('34', .5, 2.0)):
    p = sorted(glob.glob(os.path.join(W, 'snaremic', 'snaremic_hh_%s_vl3_rr*.wav' % art)))[0]; sr, m = load(p); on = onset(m); r, _ = lines(m[on + int(t0 * sr):on + int((t0 + T) * sr)], sr)
    print('  %-6s vl3: ' % art + ' '.join('%3.0f(%.2f)' % v for v in r))
print('\nlow partials of open hits against time (Hz in windows of 0.4 s; snare microphone): does the pitch move?')
for vl in (1, 4):
    p = sorted(glob.glob(os.path.join(W, 'snaremic', 'snaremic_hh_open_vl%d_rr*.wav' % vl)))[0]; sr, m = load(p); on = onset(m)
    s = m[on + int(1.0 * sr):on + int(3.0 * sr)]; n = 1 << 19; P = np.abs(np.fft.rfft(s * np.hanning(len(s)), n)) ** 2; f = np.fft.rfftfreq(n, 1 / sr); k = (f > 380) & (f < 1500)
    pk, _ = find_peaks(10 * np.log10(P[k]), prominence=15, distance=int(6 / (f[1] - f[0]))); cand = sorted(pk, key=lambda i: -P[k][i])[:6]; fk = f[k]
    for i in sorted(cand):
        f0 = fk[i]; row = []
        for t0 in (0.03, 0.2, 0.5, 1.0, 2.0, 3.5):
            seg = m[on + int(t0 * sr):on + int((t0 + 0.4) * sr)]; n2 = 1 << 20; Q = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n2)) ** 2; g = np.fft.rfftfreq(n2, 1 / sr); kk = (g > f0 * 0.985) & (g < f0 * 1.015); j = np.argmax(Q[kk])
            row.append(g[kk][j])
        print('  open vl%d  %.1f Hz late: ' % (vl, f0) + ' '.join('%.1f' % v for v in row) + '   early minus late %.2f %%' % (100 * (row[0] / row[-1] - 1)))

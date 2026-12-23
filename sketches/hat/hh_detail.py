"""Hi-hat recordings, the particular checks. usage: python -I hh_detail.py <wav folder>"""
import sys, os, glob, warnings, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfiltfilt, hilbert, find_peaks
warnings.simplefilter('ignore'); W = sys.argv[1]; rng = np.random.default_rng(3)
def load(p):
    sr, x = wavfile.read(p); x = x.astype(float) / 2 ** 31
    return sr, (x if x.ndim == 1 else x.mean(axis=1))
def bp(x, sr, lo, hi): return sosfiltfilt(butter(4, [lo, min(hi, sr / 2 * 0.98)], btype='band', fs=sr, output='sos'), x)
def onset(m): e = np.abs(m); return int(np.argmax(e > 0.1 * e.max()))
files = lambda mic, art, vl: sorted(glob.glob(os.path.join(W, mic, '%s_hh_%s_vl%d_rr*.wav' % (mic, art, vl))))
print('--- 1. is the low band the hat or the room? energy 100-300 Hz and 4-8 kHz: 0.3 s from the hit, and the last 0.15 s of the file (dB re full scale rms)')
for mic in ('snaremic', 'oh'):
    for vl in (1, 4):
        r = []
        for p in files(mic, 'closed', vl):
            sr, m = load(p); on = onset(m); lvl = lambda x: 10 * np.log10((x ** 2).mean() + 1e-20)
            lo = bp(m, sr, 100, 300); hi = bp(m, sr, 4000, 8000); r.append([lvl(lo[on:on + int(.3 * sr)]), lvl(lo[-int(.15 * sr):]), lvl(hi[on:on + int(.3 * sr)]), lvl(hi[-int(.15 * sr):])])
        r = np.median(r, axis=0); print('  %-8s closed vl%d  100-300: hit %.0f, end of file %.0f | 4-8k: hit %.0f, end of file %.0f' % (mic, vl, *r))
print('--- 2. closed: early ring (from -2 to -14 dB) by band, snare microphone and overhead, s to -60 dB; and time for the 4-8 kHz band to fall 20 dB')
B = [(300, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 12000), (12000, 20000)]
for mic in ('snaremic', 'oh'):
    for art in ('closed', 'pedal'):
        for vl in (1, 2, 3, 4):
            fs = files(mic, art, vl); rows = []; t20 = []
            if not fs: continue
            for p in fs:
                sr, m = load(p); on = onset(m); row = []
                for lo, hi in B:
                    env = np.abs(hilbert(bp(m, sr, lo, hi)))[max(on - 24, 0):]; k = int(.002 * sr); env = np.convolve(env, np.ones(k) / k, mode='same'); pk = np.argmax(env[:int(.05 * sr)]); db = 20 * np.log10(env[pk:] / env[pk] + 1e-12)
                    i0 = np.argmax(db < -2); i1 = np.argmax(db < -14); row.append(-60 / np.polyfit(np.arange(i0, i1) / sr, db[i0:i1], 1)[0] if i1 > i0 + 8 else np.nan)
                    if (lo, hi) == (4000, 8000): t20.append(np.argmax(db < -20) / sr * 1000)
                rows.append(row)
            print('  %-8s %-6s vl%d  ' % (mic, art, vl) + ' '.join('%5.3f' % v for v in np.nanmedian(rows, axis=0)) + '   | -20 dB in %.0f ms' % np.median(t20))
print('--- 3. spectrum by third octave, energy per Hz, dB re the strongest (first 0.25 s closed; 0.05 to 1.5 s open)')
edges = 2 ** np.arange(np.log2(250), np.log2(20000), 1 / 3)
print('       ' + ' '.join('%5.0f' % (e * 2 ** (1 / 6)) for e in edges))
for mic in ('snaremic', 'oh'):
    for art, a, b in (('closed', 0, .25), ('open', .05, 1.5), ('half', .05, 1.0)):
        for vl in (1, 2, 3, 4):
            acc = 0
            for p in files(mic, art, vl):
                sr, m = load(p); on = onset(m); s = m[on + int(a * sr):on + int(b * sr)]; n = 1 << 17; P = np.abs(np.fft.rfft(s * np.hanning(len(s)), n)) ** 2 / (s ** 2).sum(); f = np.fft.rfftfreq(n, 1 / sr)
                acc = acc + np.array([P[(f >= e) & (f < e * 2 ** (1 / 3))].mean() for e in edges])
            d = 10 * np.log10(acc); print('  %-8s %-6s vl%d ' % (mic, art, vl) + ' '.join('%5.0f' % v for v in d - d.max()))
print('--- 4. separate peaks in the tail of an open hit (snare microphone, one second from 0.4 s; peaks 10 dB above their surroundings), per kHz; and the same count for noise shaped like it')
for vl in (2, 3, 4):
    for p in files('snaremic', 'open', vl)[:2]:
        sr, m = load(p); on = onset(m); s = m[on + int(.4 * sr):on + int(1.4 * sr)]; n = len(s)
        def count(sig):
            P = 10 * np.log10(np.abs(np.fft.rfft(sig * np.hanning(n))) ** 2 + 1e-30); f = np.fft.rfftfreq(n, 1 / sr); out = []
            for lo, hi in ((1000, 2000), (2000, 4000), (4000, 6000), (6000, 10000)):
                k = (f >= lo) & (f < hi); pk, _ = find_peaks(P[k], prominence=10, distance=3); out.append(len(pk) / ((hi - lo) / 1000))
            return out
        S = np.fft.rfft(s); noise = np.fft.irfft(np.abs(np.convolve(np.abs(S), np.ones(200) / 200, mode='same')) * np.exp(2j * np.pi * rng.random(len(S))), n)
        print('  open vl%d %s  per kHz in 1-2k, 2-4k, 4-6k, 6-10k: ' % (vl, os.path.basename(p)[-7:-4]) + ' '.join('%4.0f' % v for v in count(s)) + '   | shaped noise: ' + ' '.join('%4.0f' % v for v in count(noise)))
print('--- 5. low tones: the strongest peaks from 250 to 1500 Hz, snare microphone (Hz, dB above the median of the band around them), closed and open')
for art, a, b in (('closed', 0, .3), ('open', .1, 2.0)):
    for vl in (2, 4):
        acc = 0
        for p in files('snaremic', art, vl):
            sr, m = load(p); on = onset(m); s = m[on + int(a * sr):on + int(b * sr)]; n = 1 << 18; acc = acc + np.abs(np.fft.rfft(s * np.hanning(len(s)), n)) ** 2
        f = np.fft.rfftfreq(n, 1 / sr); k = (f > 250) & (f < 1500); d = 10 * np.log10(acc[k]); fk = f[k]; base = np.median(d); pk, pr = find_peaks(d, prominence=8, distance=int(8 / (f[1] - f[0]))); top = sorted(pk, key=lambda i: -d[i])[:8]
        print('  %-6s vl%d: ' % (art, vl) + '  '.join('%.0f(+%.0f)' % (fk[i], d[i] - base) for i in sorted(top)))

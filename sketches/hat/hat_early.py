"""The model's first milliseconds, band by band, beside the recorded open and closed hits (overhead microphone, third loudness layer).
Levels are rms in each window, dB re the 5.6-11 kHz band in the first 3 ms. usage: python -I hat_early.py "[(label, overrides), ...]" """
import sys, os, warnings, numpy as np
from scipy.signal import butter, sosfilt
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr
B = [(300, 700), (700, 1400), (1400, 2800), (2800, 5600), (5600, 11000), (11000, 20000)]; WIN = [(0, 3), (3, 10), (10, 30), (30, 80), (80, 200)]; SR = 48000
REC = {'open': [[-24.8, -17.2, -15.2, -2.9, 0, 0.9], [-16.7, -12.1, -18.6, -12.2, -10.5, -10.1], [-15.3, -8.5, -21.9, -17.7, -13.2, -12.6], [-16.1, -14.0, -23.2, -17.8, -16.0, -16.1], [-18.1, -16.2, -21.0, -17.1, -18.9, -20.3]],
       'closed': [[-20.4, -14.6, -12.7, -2.6, 0, 2.4], [-10.6, -14.3, -14.9, -11.4, -10.0, -10.3], [-19.5, -18.2, -20.2, -13.6, -11.5, -12.6], [-23.9, -26.9, -27.2, -18.9, -17.3, -19.4], [-33.7, -40.4, -39.3, -30.5, -29.7, -37.0]]}
def table(m):
    e = np.abs(m); on = int(np.argmax(e > 0.1 * e.max())); acc = np.zeros((len(WIN), len(B)))
    for j, (lo, hi) in enumerate(B):
        y = sosfilt(butter(4, [lo, min(hi, SR / 2 * .98)], btype='band', fs=SR, output='sos'), m)
        for i, (a, b) in enumerate(WIN): acc[i, j] = (y[on + int(a * SR / 1000):on + int(b * SR / 1000)] ** 2).mean()
    d = 10 * np.log10(acc + 1e-30); return d - d[0, 4]
def show(lab, T, R):
    print(lab); miss = []
    for i, w in enumerate(WIN):
        print('   %3d-%-3d ms  model ' % w + ' '.join('%6.1f' % v for v in T[i]) + '   | recorded ' + ' '.join('%6.1f' % v for v in R[i]) + '   | model minus recorded ' + ' '.join('%+5.0f' % v for v in (T[i] - np.array(R[i]))))
        miss += list(np.abs(T[i] - np.array(R[i]))[1:])
    print('   mean miss over the bands from 700 Hz: %.1f dB' % np.mean(miss)); return np.mean(miss)
EXTRA = eval(sys.argv[2]) if len(sys.argv) > 2 else {}
if __name__ == '__main__':
    print('bands: ' + ' '.join('%d-%d' % b for b in B))
    for lab, over in eval(sys.argv[1]):
        Bd = hr.build(over); tot = 0
        for art, ped in (('open', 0.0), ('closed', 1.0)):
            p, st = hr.strike(Bd, pedal=ped, dur=0.4, **(EXTRA if art == 'closed' else {})); p = np.concatenate([np.zeros(480), p]); tot += show('%s | %s | contact %.2f ms, force %.0f N' % (lab, art, st['contact_ms'], st['force']), table(p), REC[art])
        print('   ==> %s: both together %.1f dB\n' % (lab, tot / 2))

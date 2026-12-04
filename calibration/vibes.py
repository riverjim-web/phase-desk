"""Measure single vibraphone notes the same way whether they are recordings or the model.

The recordings are the University of Iowa Musical Instrument Samples, Vibraphone.sustain.mf (four files, C3 to F6, pedal
down, motor off). The notes ring into one another, so each is found by its pitch: the moment the band around its semitone jumps.
usage: vibes.py <folder of recordings> <out.json>"""
import sys, json, os
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import read_aif, env_of

FILES = (('C3B3', 48, 12), ('C4B4', 60, 12), ('C5B5', 72, 12), ('C6F6', 84, 6))
# where this instrument's partials sit (fitted below by `lines`, written here so recordings and model are searched in the same place)
TUNE = dict(second=(4.0, 79.75, 0.05), third=(10.0, 64.0, 0.1412))
def want(name, midi):
    top, knee, slope = TUNE[name]; return top if midi <= knee else top - slope * (midi - knee)

def find(x, sr, midis):
    """onset of each note: the biggest jump of the band a quarter tone either side of its pitch, then walked back on the knock above 2.5 x"""
    out = []
    for midi in midis:
        f = 440 * 2 ** ((midi - 69) / 12)
        y = signal.sosfiltfilt(signal.butter(3, [f * 2 ** (-0.5 / 12), f * 2 ** (0.5 / 12)], 'bp', fs=sr, output='sos'), x)
        h = int(0.02 * sr); e = np.sqrt((y[: len(y) // h * h].reshape(-1, h) ** 2).mean(axis=1)); tj = int(np.argmax(e[3:] - e[:-3])) * h / sr
        a0 = max(0, int((tj - 0.15) * sr)); b0 = int((tj + 0.25) * sr)
        ah = np.abs(signal.sosfiltfilt(signal.butter(4, 2.5 * f, 'hp', fs=sr, output='sos'), x[a0:b0])); kp = int(np.argmax(ah)); lo = max(0, kp - int(0.03 * sr))
        out.append((a0 + lo + int(np.argmax(ah[lo:kp + 1] > 0.1 * ah[kp]))) / sr)
    return out

def peaks(x, sr, t0, f1, lo, hi, dur=0.4):
    """clear spectral peaks between lo and hi times the pitch in the first `dur` seconds: (ratio, dB re the fundamental), strongest first.
    A peak must stand four times above the same band just before the note."""
    def spec(a):
        seg = x[max(0, int(a * sr)):max(0, int(a * sr)) + int(dur * sr)]; seg = seg * np.hanning(len(seg)); return np.abs(np.fft.rfft(seg, 1 << 18))
    sp, sn = spec(t0), spec(t0 - dur - 0.05); fr = np.fft.rfftfreq(1 << 18, 1 / sr)
    k1 = np.argmax(sp * ((fr > f1 * 0.97) & (fr < f1 * 1.03)))
    idx = np.nonzero((fr > lo * f1) & (fr < min(hi * f1, 0.45 * sr)))[0]
    if not len(idx): return []
    pk, _ = signal.find_peaks(sp[idx], distance=int(0.02 * f1 / (fr[1] - fr[0])) + 1); pk = idx[pk]
    pk = pk[(sp[pk] > 4 * sn[pk]) & (sp[pk] > sp[k1] * 10 ** (-70 / 20))]; pk = pk[np.argsort(sp[pk])[::-1]]
    return [(float(fr[k] / f1), float(20 * np.log10(sp[k] / sp[k1]))) for k in pk]

def vnote(x, sr, t0, midi, tail, fguess=None):
    """one note starting at t0 with `tail` seconds of it to look at"""
    f = fguess or 440 * 2 ** ((midi - 69) / 12)
    n0 = int((t0 + 0.1) * sr); seg = x[n0:n0 + int(min(2.0, tail - 0.15) * sr)]; seg = seg * np.hanning(len(seg)); N = 1 << 20
    sp = np.abs(np.fft.rfft(seg, N)); fr = np.fft.rfftfreq(N, 1 / sr); f1 = float(fr[np.argmax(sp * ((fr > f * 0.96) & (fr < f * 1.04)))])
    out = {'f1': f1}; win = max(0.01, 6 / f1)
    t, z = env_of(x, sr, f1, t0 - 0.05, t0 + tail, win); e = np.abs(z); k = int(np.argmax(e * (t < t0 + 1.5)))
    out['peak1'] = float(e[k]); out['rise_ms'] = float((t[k] - t0) * 1000); out['win_ms'] = win * 1000
    out['early_db'] = float(20 * np.log10(e[np.argmin(np.abs(t - t0 - 1.5 * win))] / e[k] + 1e-12))   # how much of the peak is there once the window is clear of the strike
    def rate(a, b):
        m = (t > t0 + a) & (t < t0 + b); return float(-np.polyfit(t[m], np.log(e[m] + 1e-12), 1)[0]) if b <= tail and m.sum() > 50 else None
    out['decay1'] = rate(0.5, 4.0); out['decay_late'] = rate(4.0, 10.0)
    for name in ('second', 'third'):
        r = want(name, midi)
        if f1 * r * 1.05 > 0.45 * sr: out[name] = None; continue
        sg = x[int(t0 * sr):int((t0 + 0.15) * sr)]; sg = sg * np.hanning(len(sg)); s2 = np.abs(np.fft.rfft(sg, 1 << 18)); f2 = np.fft.rfftfreq(1 << 18, 1 / sr)
        fp = float(f2[np.argmax(s2 * ((f2 > f1 * r * 0.97) & (f2 < f1 * r * 1.03)))])
        wn = max(0.004, 8 / fp); tt, zz = env_of(x, sr, fp, t0 - 0.02, t0 + min(tail, 2.5), wn); ee = np.abs(zz); kk = int(np.argmax(ee * (tt < t0 + 0.3)))
        m = (tt > tt[kk] + wn) & (ee > ee[kk] * 0.05); m &= np.cumprod(m | (tt <= tt[kk] + wn)).astype(bool)   # from the peak until it first falls 26 dB
        dec = float(-np.polyfit(tt[m], np.log(ee[m]), 1)[0]) if m.sum() > 30 and tt[m][-1] - tt[m][0] > 0.05 else None
        out[name] = {'ratio': fp / f1, 'level_db': float(20 * np.log10(ee[kk] / e[k] + 1e-12)), 'decay': dec, 'fit_s': float(tt[m][-1] - tt[m][0]) if m.sum() > 1 else 0.0}
    if 12 * f1 < 0.45 * sr:
        y = signal.sosfilt(signal.butter(4, 12 * f1, 'hp', fs=sr, output='sos'), x[max(0, int((t0 - 0.01) * sr)):int((t0 + 0.05) * sr)])
        out['knock_db'] = float(20 * np.log10(np.max(np.abs(y)) / e[k] + 1e-12))
    return out

def tube_id(x, sr, t0, f1, a_s):
    """The tube, read from how the fundamental starts. Bar and tube as two coupled rings give
        z(t) = exp(-a_s t) [ A_direct + A_tube (1 - exp(-(d + iD) t)) ]
    for the fundamental's turning arrow: A_direct is there at once, A_tube swells in at the rate d and, if the tube sits D rad/s
    below the bar, overshoots and settles while turning. Fitted to the measured arrow (three periods of smoothing, the model smoothed alike)."""
    from scipy.optimize import minimize
    n0 = int((t0 - 0.1) * sr); n1 = int((t0 + 2.2) * sr); t = np.arange(n0, n1) / sr - t0
    w = np.hanning(int(3 / f1 * sr) | 1); w /= w.sum()
    het = lambda f: 2 * np.convolve(x[n0:n1] * np.exp(-2j * np.pi * f * t), w, mode='same')
    z = het(f1); m = (t > 0.6) & (t < 2.0); f1 = f1 + np.polyfit(t[m], np.unwrap(np.angle(z[m])), 1)[0] / (2 * np.pi); z = het(f1)   # so that the settled arrow stands still
    dec = 8; sel = (t > -0.03) & (t < 0.6); tf = t[sel]; zs = z[sel][::dec]
    def cost(p, full=False):
        d, D, shift = np.exp(p[0]), p[1], p[2]
        tt = np.maximum(tf - shift, 0); e = np.exp(-a_s * tt) * (tf >= shift)
        Bm = np.stack([np.convolve(e, w, mode='same')[::dec], np.convolve(e * (1 - np.exp(-(d + 1j * D) * tt)), w, mode='same')[::dec]], axis=1)
        with np.errstate(all='ignore'): A, *_ = np.linalg.lstsq(Bm, zs, rcond=None); c = float(np.sum(np.abs(zs - Bm @ A) ** 2) / np.sum(np.abs(zs) ** 2))
        return (c, A, d, D) if full else c
    best = min((minimize(cost, [np.log(d0), D0, 0.0], method='Nelder-Mead', options=dict(xatol=1e-3, fatol=1e-9, maxiter=600)) for d0 in (10, 30, 100) for D0 in (-60, -20, 0, 20, 60)), key=lambda q: q.fun)
    on = min((minimize(lambda p: cost([p[0], 0.0, p[1]]), [np.log(d0), 0.0], method='Nelder-Mead') for d0 in (10, 30, 100)), key=lambda q: q.fun)
    c, A, d, D = cost(best.x, True); settled = abs(A[0] + A[1])
    return dict(f1=float(f1), rate=float(d), below_hz=float(D / (2 * np.pi)), cents=float(1200 * np.log2(1 / (1 - D / (2 * np.pi * f1)))) if D < 2 * np.pi * f1 else None,
                direct=float(abs(A[0]) / settled), tube=float(abs(A[1]) / settled), miss=float(np.sqrt(c)), miss_on_pitch=float(np.sqrt(on.fun)))
def tube_seen(r):
    """a tube that shows clearly: the swell is most of the note and the fit is close"""
    q = r['tube']; return q['tube'] > 0.6 and q['direct'] < 0.45 and q['miss'] < 0.12

def lines(res):
    """straight lines through where the partials were found (vnote looks within 3 % of TUNE): held at 4 and 10 up to a knee, then falling.
    Run, copy the result into TUNE, run again: it has settled when the lines come back unchanged."""
    rows = {}
    for name, top in (('second', 4.0), ('third', 10.0)):
        pts = [(int(k), r[name]['ratio']) for k, r in sorted(res.items(), key=lambda q: int(q[0])) if r.get(name) and r[name]['level_db'] > -52]
        best = None
        for knee in np.arange(58, 86, 0.25):
            q = [(m - knee, top - r) for m, r in pts if m > knee]
            if len(q) < 5: continue
            xx = np.array([a for a, b in q]); yy = np.array([b for a, b in q]); s = float(np.sum(xx * yy) / np.sum(xx * xx))
            e = float(np.mean([abs(top - r - (s * (m - knee) if m > knee else 0)) for m, r in pts]))   # every note counts: those below the knee should sit at the top value
            if best is None or e < best[0]: best = (e, float(knee), s, len(pts))
        rows[name] = best, pts
    return rows

if __name__ == '__main__':
    data, res = sys.argv[1], {}
    for tag, first, cnt in FILES:
        x, sr = read_aif(f"{data}/Vibraphone.sustain.mf.{tag}.aif"); midis = list(range(first, first + cnt)); on = find(x, sr, midis)
        for i, (midi, t0) in enumerate(zip(midis, on)):
            tail = (on[i + 1] if i + 1 < len(on) else len(x) / sr) - t0 - 0.3
            r = vnote(x, sr, t0, midi, tail); r['t0'] = t0; r['tail'] = tail
            r['peaks'] = peaks(x, sr, t0, r['f1'], 1.5, 22)[:8]
            r['tube'] = tube_id(x, sr, t0, r['f1'], r['decay1'])
            res[str(midi)] = r
    json.dump(res, open(sys.argv[2], 'w'), indent=1)
    names = "C C# D D# E F F# G G# A A# B".split()
    print("note      Hz    cents  peak ms  early dB  ring s (T60)   4x: ratio dB T60   10x: ratio dB T60   knock dB")
    for midi in sorted(int(k) for k in res):
        r = res[str(midi)]; p = lambda q: "%5.2f %+6.1f %5s" % (q['ratio'], q['level_db'], ('%.1f' % (6.908 / q['decay'])) if q['decay'] else '-') if q else "      -           "
        print(f"{names[midi % 12]:2s}{midi // 12 - 1} {r['f1']:8.2f} {1200 * np.log2(r['f1'] / (440 * 2 ** ((midi - 69) / 12))):+5.1f}  {r['rise_ms']:6.0f}  {r['early_db']:+6.1f}    {6.908 / r['decay1']:5.1f}       {p(r['second'])}   {p(r['third'])}   {r.get('knock_db', float('nan')):+6.1f}")
    for name, (best, pts) in lines(res).items():
        print(f"{name} partial: {len(pts)} notes; held up to midi {best[1]:.2f}, then falling {best[2]:.4f} a semitone (mean miss {best[0]:.3f}); TUNE has {TUNE[name]}")
        print("   ", " ".join(f"{m}:{r:.2f}" for m, r in pts))
    print("\nthe tube, from the start of each fundamental (a tube 'seen' swells clearly; the others start at once):")
    print("note   answers at /s    Q    below its bar: Hz  cents   direct  tube   miss %  (a tube on pitch would miss by)")
    for midi in sorted(int(k) for k in res):
        r = res[str(midi)]; q = r['tube']
        print(f"{names[midi % 12]:2s}{midi // 12 - 1}   {q['rate']:7.1f}   {np.pi * q['f1'] / (q['rate'] + r['decay1']):6.1f}      {q['below_hz']:+6.2f}  {q['cents'] if q['cents'] is not None else float('nan'):+5.0f}    {q['direct']:4.2f}   {q['tube']:4.2f}   {100 * q['miss']:4.1f}   {100 * q['miss_on_pitch']:4.1f}   {'seen' if tube_seen(r) else ''}")
    seen = [res[str(m)] for m in sorted(int(k) for k in res) if tube_seen(res[str(m)])]
    print(f"{len(seen)} tubes seen; below their bars by a median of {np.median([r['tube']['cents'] for r in seen]):.1f} cents (quartiles {np.percentile([r['tube']['cents'] for r in seen], 25):.1f}, {np.percentile([r['tube']['cents'] for r in seen], 75):.1f})")

"""Claves, read through the room (see roomlines.py for why). Replaces the rough reading of 2026-12-09 in claves.py.

For each recorded hit: the note (the strongest peak between 1.7 and 2.6 kHz; pair 1 shows two, struck stick and striker), the
partial near 2.4 times it, each one's width (so its ring) and the energy the partial holds beside the note.
usage: claves_room.py <folder of wav files> <out.json>
"""
import sys, os, json, warnings
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # this folder, so the script also runs with python -I
import roomlines as RL
warnings.simplefilter('ignore')


def one_file(path):
    sr, x = wavfile.read(path); x = x.astype(float); x /= np.abs(x).max()
    if x.ndim == 1: x = x[:, None]
    on = min(int(np.argmax(np.abs(x[:, c]) > 0.03 * np.abs(x[:, c]).max())) for c in range(x.shape[1]))
    f, P = RL.spectrum(x, sr, on); tot = P.sum(axis=1); sm = gaussian_filter1d(tot, 15 / f[1])
    band = (f > 1700) & (f < 2600); f0 = f[band][np.argmax(sm[band])]
    (fn, wn, _), _ = RL.fit('one', f, P, f0 - 130, f0 + 130, f0=f0)
    band = (f > 2.25 * fn) & (f < 2.55 * fn); fp0 = f[band][np.argmax(sm[band])]
    (fp, wp, _), _ = RL.fit('one', f, P, fp0 - 300, fp0 + 300, f0=fp0)
    en = tot[(f > fn - 3 * wn - 15) & (f < fn + 3 * wn + 15)].sum(); ep = tot[(f > fp - 3 * wp - 15) & (f < fp + 3 * wp + 15)].sum()
    return dict(note_hz=float(fn), note_halfwidth_hz=float(wn), note_t60=float(RL.t60(wn)), partial_hz=float(fp), partial_halfwidth_hz=float(wp), partial_t60=float(RL.t60(wp)), ratio=float(fp / fn), partial_db=float(10 * np.log10(ep / en)))


if __name__ == '__main__':
    d = sys.argv[1]; res = {n: one_file(os.path.join(d, n)) for n in sorted(os.listdir(d)) if n.lower().endswith('.wav')}
    for n, r in res.items(): print(f"{n[:26]:26s} note {r['note_hz']:6.0f} Hz rings {r['note_t60']*1000:5.0f} ms | partial {r['partial_hz']:6.0f} Hz ({r['ratio']:.2f}x) rings {r['partial_t60']*1000:5.0f} ms, {r['partial_db']:+5.1f} dB beside the note")
    groups = {'old set (one pair, reverb added)': [k for k in res if k.startswith('claves_')], 'pair 1 (real room)': [k for k in res if k.startswith('Claves1')], 'pair 2 (real room)': [k for k in res if k.startswith('Claves2')]}
    summary = {}
    for g, ks in groups.items():
        med = lambda key: float(np.median([res[k][key] for k in ks]))
        summary[g] = dict(hits=len(ks), note_hz=med('note_hz'), note_t60=med('note_t60'), partial_ratio=med('ratio'), partial_t60=med('partial_t60'), partial_db=med('partial_db'))
        print(f"{g:34s} {len(ks)} hits: note {summary[g]['note_hz']:.0f} Hz rings {summary[g]['note_t60']*1000:.0f} ms; partial at {summary[g]['partial_ratio']:.2f}x rings {summary[g]['partial_t60']*1000:.0f} ms, {summary[g]['partial_db']:+.0f} dB")
    # the page's loss law, a partial dies at gammaB/2 + eta*(2 pi f)^2/2 per second, fitted to the six medians (a note and a partial from each group), by least squares on the logarithm
    from scipy.optimize import least_squares
    pts = [(v['note_hz'], 6.908 / v['note_t60']) for v in summary.values()] + [(v['note_hz'] * v['partial_ratio'], 6.908 / v['partial_t60']) for v in summary.values()]
    law = lambda q, f: q[0] / 2 + q[1] * 1e-9 * (2 * np.pi * f) ** 2 / 2
    r = least_squares(lambda q: [np.log(law(q, f) / a) for f, a in pts], [100, 400], bounds=([0, 0], [1e4, 1e5]))
    miss = np.exp(np.median(np.abs(r.fun)))
    print(f"loss law fitted to the six medians: gammaB {r.x[0]:.1f}, eta {r.x[1]:.0f}e-9 (misses by a factor of {miss:.2f} in the median)")
    for f, a in pts: print(f"   {f:6.0f} Hz: measured ring {6.908/a*1000:5.0f} ms, law {6.908/law(r.x, f)*1000:5.0f} ms")
    json.dump(dict(hits=res, medians=summary, law=dict(gammaB=float(r.x[0]), eta=float(r.x[1] * 1e-9))), open(sys.argv[2], 'w'), indent=1)

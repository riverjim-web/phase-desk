"""A woodblock, read through the reverb on its recordings (see roomlines.py for why and how).

The recordings: ten hits named wood_click*.wav in the Versilian Community Sample Library (CC0). All ten look like one block
(the same partials recur) hit in three ways. For each hit: the main tone, the strongest partial above it (near 2.26 times),
a weaker one near 1.4 times, each one's width (so its ring) and the energy it holds beside the main tone.
usage: woodblock.py <folder of wav files> <out.json>
"""
import sys, os, json, warnings
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # this folder, so the script also runs with python -I
import roomlines as RL
warnings.simplefilter('ignore')


BANDS = [(400, 900), (900, 1900), (1900, 2600), (2600, 3600), (3600, 5000), (5000, 8000), (8000, 12000), (12000, 18000)]


def one_file(path):
    sr, x = wavfile.read(path); x = x.astype(float); x /= np.abs(x).max()
    on = min(int(np.argmax(np.abs(x[:, c]) > 0.03 * np.abs(x[:, c]).max())) for c in range(x.shape[1]))
    noise = float(np.sqrt(np.mean(x[:max(on - int(0.003 * sr), 50)] ** 2)))
    f, P = RL.spectrum(x, sr, on); tot = P.sum(axis=1); sm = gaussian_filter1d(tot, 15 / f[1])
    floor = np.median(tot[(f > 15000) & (f < 20000)])                       # the recording's own hiss, per value
    band = (f > 1200) & (f < 1500); f0 = f[band][np.argmax(sm[band])]
    out = {}
    def peak(name, lo, hi, half):
        b = (f > lo) & (f < hi); fp0 = f[b][np.argmax(sm[b])]
        (fp, wp, _), _ = RL.fit('one', f, P, fp0 - half, fp0 + half, f0=fp0)
        sel = (f > fp - 3 * wp - 15) & (f < fp + 3 * wp + 15); e = tot[sel].sum() - floor * sel.sum()
        # clear: the fit stayed inside the place it was looked for, the peak stands 5 dB above what surrounds it, and 10 dB above the hiss
        around = (f > 0.8 * fp0) & (f < 1.2 * fp0) & (np.abs(f - fp0) > 3 * wp + 30); stands = sm[b].max() / np.median(sm[around])
        out[name] = dict(hz=float(fp), halfwidth_hz=float(wp), t60=float(RL.t60(wp)), energy=float(max(e, 0.0)), stands_db=float(10 * np.log10(stands)),
                         clear=bool(lo <= fp <= hi and stands > 10 ** 0.5 and sm[b].max() > 10 * floor))
        return fp
    fm = peak('main', f0 - 60, f0 + 60, 250)                                # a wide band, as in the made-up-room test
    peak('main_narrow', f0 - 60, f0 + 60, 110)
    peak('twist', 1.3 * fm, 1.47 * fm, 110)
    peak('second', 2.15 * fm, 2.38 * fm, 220)
    for k in ('twist', 'second'): out[k]['ratio'] = out[k]['hz'] / out['main']['hz']; out[k]['db'] = float(10 * np.log10(max(out[k]['energy'], 1e-30) / out['main']['energy']))
    # how the whole hit shares out its energy by band: a reverb keeps this, on average
    out['bands_db'] = [float(10 * np.log10(tot[(f >= lo) & (f < hi)].sum() / tot[(f >= BANDS[0][0]) & (f < BANDS[-1][1])].sum())) for lo, hi in BANDS]
    out['noise_db'] = float(20 * np.log10(noise + 1e-12))
    return out


if __name__ == '__main__':
    d = sys.argv[1]; res = {n: one_file(os.path.join(d, n)) for n in sorted(os.listdir(d)) if n.lower().endswith('.wav')}
    for n, r in res.items():
        print(f"{n[:-4]:20s} main {r['main']['hz']:6.0f} Hz rings {r['main']['t60']*1000:4.0f} ms (narrow band: {r['main_narrow']['t60']*1000:4.0f}) | "
              + ' | '.join(f"{k} {r[k]['hz']:6.0f} Hz ({r[k]['ratio']:.2f}x) rings {r[k]['t60']*1000:4.0f} ms, {r[k]['db']:+5.1f} dB{'' if r[k]['clear'] else ' (not clear)'}" for k in ('twist', 'second')))
    usual = [k for k in res if not k.startswith('wood_click2')]             # wood_click2 is hit somewhere else: its main tone is 9 dB under its 4 kHz partial
    med = lambda f, ks=usual: float(np.median([f(res[k]) for k in ks]))
    loud = [k for k in usual if res[k]['second']['clear']]; twisty = [k for k in usual if res[k]['twist']['clear']]
    t_main = float(np.sqrt(med(lambda r: r['main']['t60']) * med(lambda r: r['main_narrow']['t60'])))
    summary = dict(main_hz=med(lambda r: r['main']['hz']), main_t60=t_main, main_t60_wide=med(lambda r: r['main']['t60']), main_t60_narrow=med(lambda r: r['main_narrow']['t60']),
                   second_ratio=med(lambda r: r['second']['ratio'], loud), second_t60=med(lambda r: r['second']['t60'], loud), second_db={k: res[k]['second']['db'] for k in usual},
                   twist_ratio=med(lambda r: r['twist']['ratio'], twisty) if twisty else None, twist_t60=med(lambda r: r['twist']['t60'], twisty) if twisty else None, twist_db={k: res[k]['twist']['db'] for k in usual}, hits_with_a_clear_second=loud, hits_with_a_clear_twist=twisty)
    print(f"\nmain tone {summary['main_hz']:.0f} Hz; rings {summary['main_t60_wide']*1000:.0f} ms read in a wide band and {summary['main_t60_narrow']*1000:.0f} ms in a narrow one; taken as {t_main*1000:.0f} ms")
    print(f"second partial at {summary['second_ratio']:.3f} times, rings {summary['second_t60']*1000:.0f} ms ({len(loud)} hits where it stands clear of the hiss)")
    w2 = res.get('wood_click2_mp.wav')
    if twisty: print(f"a weaker partial at {summary['twist_ratio']:.3f} times, rings {summary['twist_t60']*1000:.0f} ms ({len(twisty)} hits where it stands clear)")
    else: print("a partial near 1.4 times the note stands clear in none of those nine hits" + (f"; in wood_click2, hit somewhere else, one at {w2['twist']['ratio']:.2f} times holds {w2['twist']['db']:+.0f} dB beside the note and rings {w2['twist']['t60']*1000:.0f} ms" if w2 and w2['twist']['clear'] else ''))
    q1 = np.pi * summary['main_hz'] * t_main / 6.908; q2 = np.pi * summary['main_hz'] * summary['second_ratio'] * summary['second_t60'] / 6.908
    summary['q_note'] = float(q1); summary['q_second'] = float(q2)
    print(f"as a number of turns: the note's Q is {q1:.1f}, the second partial's {q2:.1f}")
    summary['bands_hz'] = BANDS
    json.dump(dict(hits=res, summary=summary), open(sys.argv[2], 'w'), indent=1)

"""Make a file to listen to: recorded hits, then the model's. usage: HAT_WAV=<folder> python -I hat_listen.py out.wav"""
import sys, os, glob, wave, warnings, numpy as np
from scipy.io import wavfile
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr
W = os.environ['HAT_WAV']; SR = 48000
def rec(art, vl, rr=1, dur=1.0):
    sr, x = wavfile.read(os.path.join(W, 'oh', 'oh_hh_%s_vl%d_rr%d.wav' % (art, vl, rr))); x = x.astype(float) / 2 ** 31; x = x[:int(dur * sr)].copy(); x[-2400:] *= np.linspace(1, 0, 2400)[:, None]; return x
def gap(t): return np.zeros((int(t * SR), 2))
B = hr.build({}); f = B['f']; print('%d modes; per kHz from 2 to 6 kHz: %.0f' % (len(f), ((f > 2000) & (f < 6000)).sum() / 4))
def mod(v0, pedal, dur):
    p, st = hr.strike(B, v0=v0, pedal=pedal, dur=dur); p[-2400:] *= np.linspace(1, 0, 2400); return np.stack([p, p], 1), st
parts = []; recs = [rec('closed', v, dur=0.6) for v in (2, 3, 4)]; g = 0.5 / max(np.abs(r).max() for r in recs)
for r in recs + recs[-1:]: parts += [r * g, gap(0.25)]
parts.append(gap(0.6)); mods = [mod(v, 1.0, 0.6) for v in (1.0, 2.5, 6.0)]; gm = 0.5 / max(np.abs(m[0]).max() for m in mods)
for m, st in mods + mods[-1:]: parts += [m * gm, gap(0.25)]
print('model closed peaks', [float('%.3g' % np.abs(m[0]).max()) for m in mods], 'forces N', [round(st['force']) for m, st in mods], 'contact ms', [round(st['contact_ms'], 2) for m, st in mods])
parts.append(gap(1.0)); r = rec('open', 3, dur=3.0); parts += [r * 0.5 / np.abs(r).max(), gap(0.6)]; m, st = mod(2.5, 0.0, 3.0); parts += [m * 0.5 / np.abs(m).max(), gap(0.6)]
parts.append(gap(0.6))
# a bar of closed hats with one open, recorded then modelled, so the two can be heard in use
def bar(closed, opened):
    step = int(0.119 * SR); out = np.zeros((step * 16 + SR, 2))
    for k in range(16):
        x = opened if k == 14 else closed; g2 = (0.55 if k % 4 == 2 else 0.3); out[k * step:k * step + len(x)] *= (0.0 if False else 1.0); out[k * step:k * step + len(x)] += x[:len(out) - k * step] * g2
    return out
rc = rec('closed', 3, dur=0.5); ro = rec('open', 3, dur=1.0); parts += [bar(rc / np.abs(rc).max(), ro / np.abs(ro).max()), gap(0.4)]
mc, _ = mod(2.5, 1.0, 0.5); mo, _ = mod(2.5, 0.0, 1.0); parts += [bar(mc / np.abs(mc).max(), mo / np.abs(mo).max())]
y = np.concatenate(parts); y = np.clip(y, -1, 1); print('%.1f s' % (len(y) / SR))
with wave.open(sys.argv[1], 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype('<i2').tobytes())

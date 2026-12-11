"""Fit the woodblock's three fitted numbers to what woodblock.py measured (vcsl_woodblock.json).

  wide   how far the tongue sticks out beside its length: solved so that the second partial a middle blow sounds sits where the recorded one does
  Q      every partial dies at omega / (2 Q): the geometric mean of the Q the recorded note shows and the Q its second partial shows
  beater where on the Tone knob the recorded loud hits sit: the position whose hit shares out its energy by band most like theirs
The model is tests/block_ref.py, the independent reference the page is tested against. Everything else about the block is cited or chosen.
usage: woodblock_fit.py vcsl_woodblock.json
"""
import sys, os, json, math
import numpy as np
from scipy.optimize import brentq
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tests'))
import block_ref as BR

C = dict(E=13.9e9, rho=705, eR=0.132, gLR=0.111, nu=0.424, wide=0.2424, thick=0.23, Q=28, at=0.8, beater=0.02, kSoft=5e6, kHard=5e8)   # as in the page
AIR = dict(c=343, along=0.25, up=0.6); V0 = 1.5; SR = 48000; TONE_MAX = 15

if __name__ == '__main__':
    m = json.load(open(sys.argv[1])); s = m['summary']
    ratio = lambda r: math.sqrt(BR.modes(dict(C, wide=r))[0][2] / BR.modes(dict(C, wide=r))[0][0])
    wide = brentq(lambda r: ratio(r) - s['second_ratio'], 0.15, 0.35, xtol=1e-9)
    lam = BR.modes(dict(C, wide=round(wide, 4)))[0]
    print(f"wide: {wide:.4f} puts the second partial at {s['second_ratio']:.3f} times the note (the page has {C['wide']}); the twisting partial then falls at {math.sqrt(lam[1]/lam[0]):.3f} times")
    q1 = math.pi * s['main_hz'] * s['main_t60'] / 6.908; q2 = math.pi * s['main_hz'] * s['second_ratio'] * s['second_t60'] / 6.908
    print(f"Q: the note shows {q1:.1f}, the second partial {q2:.1f}; geometric mean {math.sqrt(q1*q2):.1f} (the page has {C['Q']}): the note then rings {2.199*C['Q']/s['main_hz']*1000:.0f} ms (measured {s['main_t60']*1000:.0f}) and the partial {2.199*C['Q']/(s['main_hz']*s['second_ratio'])*1000:.0f} ms (measured {s['second_t60']*1000:.0f})")
    # the beater: the loud hits' energy by band (the six bands from 1.9 kHz up; below that is the note itself) against the model's at each place on the knob
    loud = ['wood_click_ff.wav', 'wood_click_f_rr1.wav', 'wood_click_f_rr2.wav', 'wood_click3_vl1.wav']; bands = s['bands_hz']
    target = np.median([m['hits'][k]['bands_db'] for k in loud], axis=0); t2 = float(np.median([s['second_db'][k] for k in loud]))
    print('loud hits, energy by band (median of four), dB:  ' + ' '.join(f"{v:6.1f}" for v in target) + f"   | second partial beside the note {t2:+.1f} dB")
    rows = []
    for ti in range(TONE_MAX + 1):
        y, S = BR.note(C, AIR, C['beater'], V0, s['main_hz'], ti / TONE_MAX, 0.5, SR, 0.12); N = 1 << 18; P = np.abs(np.fft.rfft(y, N)) ** 2; fr = np.fft.rfftfreq(N, 1 / SR)
        tot = P[(fr >= bands[0][0]) & (fr < bands[-1][1])].sum(); sh = np.array([10 * math.log10(P[(fr >= lo) & (fr < hi)].sum() / tot + 1e-30) for lo, hi in bands])
        band = lambda k: P[(fr > S['w'][k] / 2 / math.pi * 0.93) & (fr < S['w'][k] / 2 / math.pi * 1.07)].sum()
        miss = float(np.mean(np.abs(sh[2:] - target[2:]))); rows.append(miss)
        print(f"   beater {ti:2d}:                                    " + ' '.join(f"{v:6.1f}" for v in sh) + f"   | second partial {10 * math.log10(band(2) / band(0)):+6.1f} dB | mean miss {miss:4.1f} dB")
    best = int(np.argmin(rows)); print(f"least mean miss over the six bands from 1.9 kHz: beater {best} of {TONE_MAX} (tone {best / TONE_MAX:.3f}), {rows[best]:.1f} dB")

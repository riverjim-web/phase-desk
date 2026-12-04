"""Where the second and third partials of the recorded bars really are: the strongest peak between 2.2 and 6 times the
pitch and between 6 and 14 times, in the first 60 ms, for every recorded note. usage: partials.py <folder of recordings> <out.json>"""
import sys, json, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import read_aif, onsets
data, res = sys.argv[1], {}
names = "C C# D D# E F F# G G# A A# B".split()
for mal in ('yarn', 'cord', 'rubber'):
    for o in (3, 4, 5, 6):
        x, sr = read_aif(f"{data}/Marimba.{mal}.mf.C{o}B{o}.aif"); on = onsets(x, sr)
        for k, i in enumerate(on):
            midi = 12 * (o + 1) + k; fg = 440 * 2 ** ((midi - 69) / 12)
            seg = x[i:i + int(0.06 * sr)]; seg = seg * np.hanning(len(seg)); N = 1 << 18
            sp = np.abs(np.fft.rfft(seg, N)); fr = np.fft.rfftfreq(N, 1 / sr)
            m1 = (fr > fg * 0.94) & (fr < fg * 1.06); k1 = np.argmax(sp * m1); f1 = fr[k1]
            row = {'f1': float(f1)}
            for name, lo, hi in (('second', 2.2, 6.0), ('third', 6.0, 14.0)):
                m = (fr > f1 * lo) & (fr < min(f1 * hi, 0.45 * sr))
                if not m.any(): continue
                kk = np.argmax(sp * m); row[name] = [float(fr[kk] / f1), float(20 * np.log10(sp[kk] / sp[k1]))]
            res[f"{mal}.{midi}"] = row
json.dump(res, open(sys.argv[2], 'w'), indent=1)
print("midi note   second partial (ratio, dB re fundamental) yarn | cord | rubber      third partial")
for midi in range(48, 96):
    f = lambda mal, p: "%5.2f %+6.1f" % tuple(res[f"{mal}.{midi}"][p]) if p in res[f"{mal}.{midi}"] else "     -      "
    print(f"{midi:3d} {names[midi % 12]:2s}{midi // 12 - 1}   " + " | ".join(f(mal, 'second') for mal in ('yarn', 'cord', 'rubber')) + "     " + " | ".join(f(mal, 'third') for mal in ('yarn', 'cord', 'rubber')))

import sys, json, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import *
data, res = sys.argv[1], {}
for mal, dyn in (('yarn', 'mf'), ('cord', 'mf'), ('rubber', 'mf'), ('yarn', 'ff')):
    for o in (3, 4, 5, 6):
        p = f"{data}/Marimba.{mal}.{dyn}.C{o}B{o}.aif"
        if not os.path.exists(p): continue
        x, sr = read_aif(p); on = onsets(x, sr)
        print(f"{mal} {dyn} octave {o}: {len(x)/sr:.1f} s, sr {sr}, {len(on)} onsets", file=sys.stderr)
        if len(on) != 12: print("   onsets at", [round(i / sr, 2) for i in on], file=sys.stderr); continue
        for k, i in enumerate(on):
            midi = 12 * (o + 1) + k
            try: res[f"{mal}.{dyn}.{midi}"] = note(x, sr, i / sr, 440 * 2 ** ((midi - 69) / 12))
            except Exception as e: print("  fail", midi, e, file=sys.stderr)
json.dump(res, open(sys.argv[2], 'w'), indent=1)

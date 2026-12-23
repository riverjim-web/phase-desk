"""Write reference hits for the page's check, and the table of modes it should find. usage: python -I hat_cases.py out.json"""
import sys, os, json, warnings, numpy as np
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr
B = hr.build({}); out = dict(n=int(len(B['f'])), ntap=int(B['ntap']), f=[float(v) for v in B['f']], M=[float(v) for v in B['M']], phi=[float(v) for v in B['phi']], rph=[float(v) for v in B['rph']],
           Hsum=[float(v) for v in B['H'].sum(axis=1)], Habs=[float(v) for v in np.abs(B['H']).sum(axis=1)], cases={})
for name, o in (('closed soft', dict(v0=0.8, pedal=1.0, dur=0.3)), ('closed hard', dict(v0=1.7, pedal=1.0, dur=0.3)), ('open', dict(v0=3.0, pedal=0.0, dur=0.3)), ('tight', dict(v0=1.3, pedal=3.0, dur=0.3))):
    p, st = hr.strike(B, **o); out['cases'][name] = dict(o=o, peak=float(np.abs(p).max()), force=float(st['force']), contact_ms=float(st['contact_ms']), x=[float('%.7g' % v) for v in p])
    print('%-12s peak %.4g, force %.1f N, contact %.3f ms' % (name, np.abs(p).max(), st['force'], st['contact_ms']))
json.dump(out, open(sys.argv[1], 'w'))

import sys, os, warnings, numpy as np
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr, hat_early as he
B = hr.build({}); R = np.array(he.REC['closed'])
print('rim, pedal | closed: model minus recorded by band (300-700 ... 11-20k) in windows 0-3, 3-10, 10-30, 30-80, 80-200 ms | mean miss from 1.4 kHz, after the blow')
for rim in eval(sys.argv[1]):
    for ped in eval(sys.argv[2]):
        p, st = hr.strike(B, pedal=1.0, rim=rim, rimq=ped, dur=0.4); T = he.table(np.concatenate([np.zeros(480), p])); D = T - R
        print('%7.0f %4.1f | ' % (rim, ped) + ' | '.join(' '.join('%+4.0f' % v for v in D[i]) for i in range(5)) + ' | %.1f' % np.abs(D[1:, 2:]).mean())

"""Scan the stick's tip weight and stiffness against the recorded closed hit's spectrum above 2 kHz (overhead, third layer). One build, many blows."""
import sys, os, warnings, numpy as np
warnings.simplefilter('ignore'); np.seterr(all='ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hat_ref as hr, hat_compare as hc, hat_early as he
REC = np.array([-7, -6, -2, 0, -1, -2, -4, -6, -10, -13.0])       # third octaves 2245 ... 17959 Hz, closed, overhead, third layer
REC_CEN = (9501, 9312, 9630)                                      # centroid above 1 kHz, layers 2 to 4
B = hr.build(eval(sys.argv[1]) if len(sys.argv) > 1 else {})
print('tip g   K      | contact ms at 1, 3, 6 m/s | third octaves 2.2k to 18k, model minus recorded (mean taken out) | rms | centroid at 1, 3, 6 m/s (recorded %d %d %d) | early table miss' % REC_CEN)
for ms in (0.0007, 0.0012, 0.002):
    for K in (2.5e8, 6e7, 1.5e7, 4e6):
        row = []; cen = []; ct = []
        for v0 in (1.0, 3.0, 6.0):
            p, st = hr.strike(B, ms=ms, K=K, v0=v0, pedal=1.0, dur=0.4); p = np.concatenate([np.zeros(240), p]); ct.append(st['contact_ms'])
            if v0 == 3.0:
                d = 10 * np.log10(hc.third(p, 0, .25))[9:]; diff = d - REC; diff -= diff.mean(); T = he.table(np.concatenate([np.zeros(240), p]))
                miss = np.mean([abs(T[i][j] - he.REC['closed'][i][j]) for i in (0, 2, 3) for j in range(2, 6)])
            cen.append(hc.facts(p, 0, .25)[0])
        print('%.1f   %.1e | %.2f %.2f %.2f | ' % (ms * 1000, K, *ct) + ' '.join('%+4.0f' % v for v in diff) + ' | %.1f | %5.0f %5.0f %5.0f | %.1f' % (np.sqrt((diff ** 2).mean()), *cen, miss))

import os
import json, sys, numpy as np
from playwright.sync_api import sync_playwright
cases = json.load(open(sys.argv[1])); ok = True
db = lambda x, ref: 20 * np.log10(np.sqrt(((x - ref) ** 2).mean() / (ref ** 2).mean()) + 1e-30)
with sync_playwright() as p:
    for name in ('chromium', 'webkit'):
        b = getattr(p, name).launch(); page = b.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto("file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beat.html")); page.wait_for_function("window.BeatSketch")
        bz = page.evaluate("[BeatSketch.bessel(0, 2.404825557695773), BeatSketch.bessel(1, 3.8317059702075125), BeatSketch.bessel(0, 1), BeatSketch.bessel(1, 36.9)]")
        print(name, 'errors', errs, '| Bessel: J0 at its first zero %.1e, J1 at its first zero %.1e, J0(1) %.12f (0.765197686558), J1(36.9) %.9f' % tuple(bz))
        for k, c in cases.items():
            P = c['P']; o = dict(v0=P['v0'], tune=P.get('tune', 1.0), damp=P.get('damp', 0.0), dur=P['dur'])
            r = page.evaluate("(o) => { const t0 = performance.now(), b = BeatSketch.kickBoth(o, 48000); return [Array.from(b.out), performance.now() - t0, Array.from(b.inn)]; }", o)
            x = np.array(r[0]); ref = np.array(c['x']); d = db(x, ref); di = db(np.array(r[2]), np.array(c['xin'])); ok &= d < -60 and di < -60
            print('   %-24s page against the reference: outside %.1f dB, inside %.1f dB (pass line -60 for both); %d ms for %.1f s' % (k, d, di, r[1], P['dur']))
        x = np.array(page.evaluate("(o) => Array.from(BeatSketch.kickRender(o, 48000))", dict(v0=6.3, tune=1.0, damp=0.0, dur=0.5))); d = db(x, np.array(cases['as recorded, hard']['x'])); ok &= d > -60
        print('   a hit 5 %% too hard is told apart: %.1f dB (must be above -60)' % d); b.close()
print('PASS' if ok else 'FAIL')

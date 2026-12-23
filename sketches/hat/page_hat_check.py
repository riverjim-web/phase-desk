"""The page's cymbal against the reference: Bessel functions against scipy, the modes it finds, and whole hits.
usage: python page_hat_check.py cases.json   (cases.json from hat_cases.py)"""
import json, sys, os, numpy as np
from scipy.special import jv, ive
from playwright.sync_api import sync_playwright
ref = json.load(open(sys.argv[1])); ok = True
db = lambda x, r: 20 * np.log10(np.sqrt(((x - r) ** 2).mean() / (r ** 2).mean()) + 1e-30)
url = "file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beat.html")
with sync_playwright() as p:
    for name in sys.argv[2:] or ['chromium', 'webkit']:
        b = getattr(p, name).launch(); page = b.new_page(); errs = []; page.on("pageerror", lambda e: errs.append(str(e))); page.goto(url); page.wait_for_function("window.BeatSketch")
        worst = 0
        for N, x in ((0, 0.01), (5, 0.3), (40, 12.5), (90, 86.0), (91, 3.0), (20, 55.5)):
            got = page.evaluate("([N, x]) => { const L = HATLIB(), J = new Float64Array(N + 1), I = new Float64Array(N + 1); L.besJ(N, x, J); L.besI(N, x, I); return [Array.from(J), Array.from(I)]; }", [N, x])
            k = np.arange(N + 1); ej = np.abs(np.array(got[0]) - jv(k, x)).max(); ei = np.abs(np.array(got[1]) - ive(k, x)).max(); worst = max(worst, ej, ei)
        print(name, 'errors', errs, '| Bessel against scipy, worst absolute error %.1e (pass line 1e-12)' % worst); ok &= worst < 1e-12
        r = page.evaluate("""() => { const t0 = performance.now(), L = HATLIB(), B = L.build({}), t1 = performance.now(); window.__B = B; window.__L = L;
            const Hs = [], Ha = []; for (let i = 0; i < B.n; i++) { let s = 0, a = 0; for (let k = 0; k < B.ntap; k++) { s += B.H[i * B.ntap + k]; a += Math.abs(B.H[i * B.ntap + k]); } Hs.push(s); Ha.push(a); }
            return { n: B.n, ntap: B.ntap, f: Array.from(B.f), M: Array.from(B.M), phi: Array.from(B.phi), rph: Array.from(B.rph), Hs, Ha, ms: t1 - t0 }; }""")
        same = r['n'] == ref['n'] and r['ntap'] == ref['ntap']; ok &= same
        rel = lambda a, c: float(np.max(np.abs(np.array(a) - np.array(c)) / (np.abs(np.array(c)) + 1e-300))) if same else float('nan')
        relH = float(np.max(np.abs(np.array(r['Hs']) - np.array(ref['Hsum'])) / np.array(ref['Habs']))) if same else float('nan')
        print('   %d modes, %d taps (reference %d, %d); built in %d ms; worst relative difference: frequency %.1e, mass %.1e, stick pull %.1e, rim phase %.1e, filter sum %.1e (pass line 1e-8)' % (r['n'], r['ntap'], ref['n'], ref['ntap'], r['ms'], rel(r['f'], ref['f']), rel(r['M'], ref['M']), float(np.max(np.abs(np.array(r['phi']) - np.array(ref['phi'])))) if same else float('nan'), rel(r['rph'], ref['rph']), relH))
        if same: ok &= rel(r['f'], ref['f']) < 1e-8 and rel(r['M'], ref['M']) < 1e-8 and relH < 1e-8
        for k, c in ref['cases'].items():
            got = page.evaluate("(o) => { const t0 = performance.now(), s = window.__L.strike(window.__B, o); return [Array.from(s.out), s.force, s.contact_ms, performance.now() - t0]; }", c['o'])
            x = np.array(got[0]); d = db(x, np.array(c['x'])); ok &= d < -60
            print('   %-12s page against the reference: %.1f dB (pass line -60); force %.2f N (%.2f); contact %.3f ms (%.3f); %d ms' % (k, d, got[1], c['force'], got[2], c['contact_ms'], got[3]))
        x = np.array(page.evaluate("(o) => Array.from(window.__L.strike(window.__B, o).out)", dict(ref['cases']['open']['o'], v0=3.15))); d = db(x, np.array(ref['cases']['open']['x'])); ok &= d > -60
        print('   a hit 5 %% too hard is told apart: %.1f dB (must be above -60)' % d); b.close()
print('PASS' if ok else 'FAIL')

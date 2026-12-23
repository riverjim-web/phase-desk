"""The hats in the page as played: do they get worked out (in a worker), are they the reference's hits, does the page play and
shut an open hat. usage: python page_hat_play.py cases.json [chromium webkit]"""
import json, sys, os, numpy as np
from playwright.sync_api import sync_playwright
ref = json.load(open(sys.argv[1])); ok = True
db = lambda x, r: 20 * np.log10(np.sqrt(((x - r) ** 2).mean() / (r ** 2).mean()) + 1e-30)
url = "file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beat.html")
with sync_playwright() as p:
    for name in sys.argv[2:] or ['chromium', 'webkit']:
        b = getattr(p, name).launch(**({"args": ["--autoplay-policy=no-user-gesture-required"]} if name == 'chromium' else {})); page = b.new_page(viewport={"width": 390, "height": 844}); errs = []
        page.on("pageerror", lambda e: errs.append(str(e))); page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(url); page.wait_for_function("window.BeatSketch"); page.evaluate("BeatSketch.hatForget()"); page.reload()     # start with nothing remembered
        page.wait_for_function("window.BeatSketch && BeatSketch.HATS.ready", timeout=120000)
        info = page.evaluate("() => ({ worker: !!BeatSketch.HATS.worker, tones: BeatSketch.HATS.tones, say: document.getElementById('hatRead').textContent, len: BeatSketch.HATS.bufs.map(b => b.length), peak: BeatSketch.HATS.bufs.map(b => { let m = 0; for (const v of b.getChannelData(0)) m = Math.max(m, Math.abs(v)); return m; }), open: Array.from(BeatSketch.HATS.bufs[2].getChannelData(0).slice(0, 14400)), g: BeatSketch.HATG })")
        d = db(np.array(info['open']) / info['g'], np.array(ref['cases']['open']['x'])); ok &= d < -60 and info['tones'] == ref['n']
        print(name, b.version, '| errors', errs, '| in a worker:', info['worker'], '|', info['say'], '| lengths', info['len'], '| peaks', [round(v, 3) for v in info['peak']], '| the open hat against the reference: %.1f dB (pass line -60)' % d)
        page.click('#play'); page.wait_for_timeout(2500); st = page.evaluate("BeatSketch.state()"); pk = page.evaluate("BeatSketch.peak()")
        page.check('#hsolo'); page.wait_for_timeout(600); peaks = []
        for i in range(10): page.wait_for_timeout(120); peaks.append(page.evaluate("BeatSketch.peak()"))
        page.fill('#pedal', '3'); page.dispatch_event('#pedal', 'input'); page.dispatch_event('#pedal', 'change'); page.wait_for_function("BeatSketch.HATS.ready && BeatSketch.HATS.next.every(v => !v) && document.getElementById('hatRead').textContent.indexOf('tones') > 0", timeout=60000)
        info2 = page.evaluate("() => ({ say: document.getElementById('hatRead').textContent, lab: document.getElementById('pedalV').textContent, len: BeatSketch.HATS.bufs.map(b => b.length) })")
        page.click('#play'); page.wait_for_timeout(600)
        # a second visit: the default hits should come back from the store, the same to the sample, with no worker started
        first = page.evaluate("BeatSketch.HATS.remembered"); page.reload(); t0 = __import__('time').time(); page.wait_for_function("window.BeatSketch && BeatSketch.HATS.ready", timeout=120000); wait = __import__('time').time() - t0
        again = page.evaluate("() => ({ remembered: BeatSketch.HATS.remembered, worker: !!BeatSketch.HATS.worker, say: document.getElementById('hatRead').textContent, open: Array.from(BeatSketch.HATS.bufs[2].getChannelData(0).slice(0, 14400)), len: BeatSketch.HATS.bufs.map(b => b.length) })")
        same = float(np.abs(np.array(again['open']) - np.array(info['open'])).max()); kept = again['remembered'] and not again['worker'] and same == 0.0
        print('   second visit: remembered %s, worker started %s, ready in %.2f s, differs from the first by %.1e | %s' % (again['remembered'], again['worker'], wait, same, again['say']))
        if not kept: print('   (nothing was remembered in this browser from a file address; the page worked the hats out again, which is the fallback)')
        page.fill('#pedal', '3'); page.dispatch_event('#pedal', 'input'); page.dispatch_event('#pedal', 'change'); page.wait_for_function("BeatSketch.HATS.ready && document.getElementById('hatRead').textContent.indexOf('tones') > 0 && BeatSketch.hatKey() === BeatSketch.HATS.key && BeatSketch.HATS.next.every(v => !v)", timeout=120000)
        third = page.evaluate("() => ({ remembered: BeatSketch.HATS.remembered, say: document.getElementById('hatRead').textContent, len: BeatSketch.HATS.bufs.map(b => b.length) })"); print('   Pedal 3 again on the second visit: remembered %s, lengths %s | %s' % (third['remembered'], third['len'], third['say']))
        ok &= not errs and st['playing'] and max(peaks) > 0.01
        print('   playing:', st['playing'], '| peak with all three %.3f | hats alone, peak %.3f |' % (pk, max(peaks)), 'after Pedal 3:', info2['lab'], '|', info2['say'], '| lengths', info2['len']); b.close()
print('PASS' if ok else 'FAIL')

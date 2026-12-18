import os
import sys, json, numpy as np, warnings
from scipy.signal import butter, sosfiltfilt, hilbert
from playwright.sync_api import sync_playwright
warnings.simplefilter('ignore'); sr = 48000
def bp(x, lo, hi): return sosfiltfilt(butter(4, [lo, hi], btype='band', fs=sr, output='sos'), x)
def lp(x, hi): return sosfiltfilt(butter(4, hi, fs=sr, output='sos'), x)
def describe(lab, x):
    x = np.tanh(0.85 * x * 0.9) * 0.92           # as the page plays it: the kick's fader, then the soft ceiling
    m = np.concatenate([np.zeros(480), x, np.zeros(4800)]); e = np.abs(m); on = int(np.argmax(e > 0.02 * e.max()))
    rms = lambda a, b: 20 * np.log10(np.sqrt((m[on + int(a * sr):on + int(b * sr)] ** 2).mean()) + 1e-9)
    tot = (m ** 2).sum(); bands = [10 * np.log10(((f(m)) ** 2).sum() / tot + 1e-12) for f in (lambda v: lp(v, 100), lambda v: bp(v, 100, 250), lambda v: bp(v, 250, 1000), lambda v: bp(v, 1000, 5000), lambda v: bp(v, 5000, 16000))]
    z = np.where((m[:-1] < 0) & (m[1:] >= 0) | (m[:-1] > 0) & (m[1:] <= 0))[0]; z = z[z >= on]; half = np.diff(z) / sr; t = (z[:-1] - on) / sr * 1000
    early = ' '.join('%.0f@%.0fms' % (0.5 / h, tt) for h, tt in list(zip(half, t))[:6])
    tp = (np.argmax(e) - on) / sr * 1000
    print('%-26s peak %.2f at %4.1f ms | level dB: first 10 ms %5.1f, 10-50 %5.1f, 50-150 %5.1f, 150-400 %5.1f | bands dB <100 %4.0f, 100-250 %4.0f, 250-1k %4.0f, 1-5k %4.0f, 5-16k %4.0f' % ((lab, e.max(), tp, rms(0, .01), rms(.01, .05), rms(.05, .15), rms(.15, .4)) + tuple(bands)))
    print('%-26s pitch from half periods: %s' % ('', early))
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_page(); page.goto("file://" + os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beat.html")); page.wait_for_function("window.BeatSketch")
    describe('made-up kick', np.array(page.evaluate("Array.from(makeKick(48000))")))
    for lab, K in json.loads(sys.argv[1]):
        describe(lab, np.array(page.evaluate("(K) => Array.from(makeModelKick(48000, K))", K)))
    b.close()

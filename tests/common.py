"""Shared helpers: browser session against the local server, buffer loading, analysis primitives."""
import json
import os
from contextlib import contextmanager

import numpy as np
from playwright.sync_api import sync_playwright
from scipy import signal

from browser import chrome_args
from server import serve

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
PORT = int(os.environ.get("PHASE_DESK_PORT", "8765"))   # set PHASE_DESK_PORT when something else on the machine holds 8765


@contextmanager
def session():
    serve(PORT)
    with sync_playwright() as p:
        b = p.chromium.launch(**chrome_args())
        page = b.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(f"http://127.0.0.1:{PORT}/")
        page.add_script_tag(url="/harness.js")
        page.wait_for_function("window.T && window.PhaseDesk")
        page.set_default_timeout(0)
        try:
            yield page
        finally:
            if errs:
                print("PAGE ERRORS:", errs)
            b.close()


def run(page, fn, arg):
    return page.evaluate(f"(a) => window.T.{fn}(a)", arg)


def load(name):
    return np.fromfile(os.path.join(OUT, name + ".f32"), dtype=np.float32)


def db(x):
    return 20 * np.log10(max(float(x), 1e-30))


_sos = {}


def hp_peak(x, sr, lo=0, hi=None, fc=10000):
    """Peak of the signal above 10 kHz: a click is broadband, the instrument's own sound up there is small."""
    if sr not in _sos:
        _sos[sr] = signal.butter(4, fc, "hp", fs=sr, output="sos")
    y = signal.sosfilt(_sos[sr], x.astype(np.float64))
    a = int(lo * sr)
    b = len(y) if hi is None else int(hi * sr)
    return float(np.max(np.abs(y[a:b]))) if b > a else 0.0


def save(name, obj):
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(obj, f, indent=1)

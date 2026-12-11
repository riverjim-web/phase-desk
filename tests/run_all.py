"""Run every test in order and print one line each. Exit code 1 if any fails."""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
order = ["null", "timing", "breathe", "chart", "mallet", "loop", "pitch", "level", "clicks", "selfcheck", "touch"]   # selfcheck reuses buffers from timing
bad = False
for t in order:
    r = subprocess.run([sys.executable, "-u", f"test_{t}.py"], cwd=here, capture_output=True, text=True)
    lines = [l for l in r.stdout.strip().splitlines() if l.strip()]
    last = lines[-1] if lines else "(no output)"
    ok = r.returncode == 0 and "PASS" in last and "FAIL" not in r.stdout
    bad = bad or not ok
    print(("ok    " if ok else "FAIL  ") + last, flush=True)
    if not ok:
        print("\n".join(lines[-15:]), r.stderr[-1500:], sep="\n")
sys.exit(1 if bad else 0)

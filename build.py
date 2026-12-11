"""Assemble index.html from src/. The page ships as one self-contained file; edit src/, never index.html."""
import os

here = os.path.dirname(os.path.abspath(__file__))
parts = ["head.html", "mallet.js", "loop.js", "engine.js", "chart.js", "ui.js"]
out = "".join(open(os.path.join(here, "src", p), encoding="utf-8").read() for p in parts)
with open(os.path.join(here, "index.html"), "w", encoding="utf-8") as f:
    f.write(out)
print("built index.html,", out.count("\n"), "lines")

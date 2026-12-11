"""Draw a preset's spectrogram with the page's own chart recorder and save the picture.

usage (from tests/): python draw_chart.py <preset id> <close|long> <out.png>
The picture is the one the Draw spectrogram button makes. Kept in the repo because the first copy of this script lived in a scratch
folder and was lost with it.
"""
import sys, base64
from common import session

PICK = """([preset, view]) => {
  const p = document.getElementById('preset-' + preset); p.checked = true; p.dispatchEvent(new Event('change', { bubbles: true }));
  document.querySelector('input[name=chartView][value=' + view + ']').checked = true;
  document.getElementById('chartOut').textContent = '';
  document.getElementById('chartDraw').click();
}"""
DONE = "() => /from unison|could not|Nothing to draw|cannot render/.test(document.getElementById('chartOut').textContent)"
READ = "() => ({ png: document.getElementById('chartCv').toDataURL('image/png'), say: document.getElementById('chartOut').textContent, alt: document.getElementById('chartImg').alt })"

if __name__ == "__main__":
    preset, view, out = sys.argv[1], sys.argv[2], sys.argv[3]
    with session() as page:
        page.set_default_timeout(600000)
        page.evaluate(PICK, [preset, view]); page.wait_for_function(DONE, timeout=600000); r = page.evaluate(READ)
        open(out, "wb").write(base64.b64decode(r["png"].split(",", 1)[1]))
        print(r["say"]); print(r["alt"])

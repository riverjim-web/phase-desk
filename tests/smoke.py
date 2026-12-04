"""Load the page in headless Chrome, report console errors, take phone and desktop screenshots in both themes."""
import sys
from playwright.sync_api import sync_playwright
from browser import chrome_args
from server import serve

serve(8766)
shots = sys.argv[1:] or ["phone-light", "phone-dark", "wide-light"]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"], **chrome_args())
    for name in shots:
        phone = name.startswith("phone")
        ctx = b.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1280, "height": 900},
                            device_scale_factor=2, color_scheme="dark" if name.endswith("dark") else "light",
                            has_touch=phone, is_mobile=phone)
        page = ctx.new_page()
        errs = []
        page.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
        page.goto("http://127.0.0.1:8766/")
        page.add_style_tag(content="".join(
            f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(/fonts/{slug}-latin-{w}-normal.woff2) format('woff2')}}"
            for fam, slug, ws in (("Michroma", "michroma", (400,)), ("Reenie Beanie", "reenie-beanie", (400,)),
                                  ("Courier Prime", "courier-prime", (400, 700)), ("Instrument Sans", "instrument-sans", (400, 500)))
            for w in ws))
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(900)
        if "play" in name:
            page.click("#play")
            page.wait_for_timeout(2500)
        if "engine" in name:
            page.click("label:has(#preset-engine)")
            page.wait_for_timeout(1500)
            page.click("#name-r")
            page.wait_for_timeout(300)
        if "machines" in name:
            page.click("label:has(#preset-machines)")
            page.wait_for_timeout(2500)
            page.click("#name-1")
            page.wait_for_timeout(300)
        if "rosewood" in name:
            page.click("label:has(#preset-rosewood)")
            page.wait_for_timeout(2500)
        if "step" in name:
            page.click("#stepNext")
            page.click("#stepNext")
            page.wait_for_timeout(300)
        page.screenshot(path=f"out/{name}.png", full_page=True)
        print(name, "errors:", errs)
        ctx.close()
    b.close()

"""Interaction check on an emulated phone, with real touch events: faders, double-tap reset, ring editing, scrolling."""
import math
from playwright.sync_api import sync_playwright
from browser import chrome_args
from server import serve

serve(8766)
fails = []


def expect(cond, label):
    print(("ok   " if cond else "FAIL ") + label)
    if not cond:
        fails.append(label)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"], **chrome_args())
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto("http://127.0.0.1:8766/")
    page.add_style_tag(content="".join(
        f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(/fonts/{slug}-latin-{w}-normal.woff2) format('woff2')}}"
        for fam, slug, ws in (("Michroma", "michroma", (400,)), ("Reenie Beanie", "reenie-beanie", (400,)),
                              ("Courier Prime", "courier-prime", (400, 700)), ("Instrument Sans", "instrument-sans", (400, 500)))
        for w in ws))
    page.wait_for_timeout(900)
    cdp = ctx.new_cdp_session(page)

    def touch(kind, x=None, y=None):
        pts = [] if kind == "touchEnd" else [{"x": x, "y": y}]
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": pts})

    def drag(x0, y0, x1, y1, steps=8):
        touch("touchStart", x0, y0)
        for i in range(1, steps + 1):
            touch("touchMove", x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
            page.wait_for_timeout(16)
        touch("touchEnd")
        page.wait_for_timeout(60)

    def tap(x, y):
        touch("touchStart", x, y)
        touch("touchEnd")
        page.wait_for_timeout(60)

    def centre(sel):
        page.locator(sel).scroll_into_view_if_needed()
        r = page.locator(sel).bounding_box()
        return r["x"] + r["width"] / 2, r["y"] + r["height"] / 2

    txt = lambda sel: page.locator(sel).text_content().strip()

    page.locator("#play").tap()
    page.wait_for_timeout(700)
    expect(txt("#playText") == "Pause" and page.locator("#play").get_attribute("aria-pressed") == "true", "Play starts playback and lights its lamp")
    expect(txt("#small").lower() in ("together", "to unison"), "ring readout is live: " + txt("#small").lower())

    # vertical level fader: relative drag, then double-tap reset
    x, y = centre("#lvl-0")
    before = txt("#db-0")
    tap(x, y + 40)
    expect(txt("#db-0") == before, "touching a fader away from its cap does not move it")
    page.wait_for_timeout(400)
    drag(x, y + 40, x, y + 90)
    low = txt("#db-0")
    expect(low != before and low.startswith("−"), f"dragging down lowers the level ({before} to {low})")
    tap(x, y); tap(x, y)
    expect(txt("#db-0") == "0.0", "double-tap resets the level to 0.0")

    # knobs: drag up to turn, sideways works too, double-tap resets
    x, y = centre("#tempo")
    t0 = txt("#tempoOut")
    drag(x, y, x, y - 40)
    t1 = txt("#tempoOut")
    expect(t1 != t0 and int(t1.split("=")[1]) > 160, f"dragging the tempo knob up raises tempo ({t0} to {t1})")
    drag(x, y, x - 45, y + 3)
    expect(int(txt("#tempoOut").split("=")[1]) < int(t1.split("=")[1]), "dragging a knob sideways turns it too: " + txt("#tempoOut"))
    tap(x, y); tap(x, y)
    expect(txt("#tempoOut").endswith("160"), "double-tap resets tempo to 160")
    x, y = centre("#speed")
    drag(x, y, x, y + 40)
    sp = txt("#speedOut")
    expect(sp.startswith("−"), "dragging varispeed down slows the tape: " + sp)
    page.wait_for_timeout(500)
    tap(x, y); tap(x, y)
    expect(txt("#speedOut") == "0 st", "double-tap returns varispeed to 0")
    x, y = centre("#breathe")
    expect(txt("#breatheOut") == "off", "Breathe starts off")
    drag(x, y, x, y - 40)
    br = txt("#breatheOut")
    expect(br.startswith("−") and br.endswith("%"), "dragging Breathe up dials in a slow-down: " + br)
    page.wait_for_timeout(500)
    tap(x, y); tap(x, y)
    expect(txt("#breatheOut") == "off", "double-tap turns Breathe off")
    page.locator("#chartDraw").tap()
    page.wait_for_selector("#chartImg:not([hidden])", timeout=120000)
    page.wait_for_function("document.getElementById('chartImg').naturalWidth > 0")
    cw = page.evaluate("[chartImg.naturalWidth, chartImg.naturalHeight, chartImg.clientWidth]")
    expect(cw[0] == 2180 and cw[1] > 1200 and 0 < cw[2] <= 390, f"Draw spectrogram puts a close-up on the page: {cw[0]} x {cw[1]}, shown {cw[2]} wide")
    expect("from unison" in txt("#chartOut"), "the chart says how long it runs: " + txt("#chartOut"))
    expect(page.locator("#chartSave").get_attribute("href").startswith("blob:") and page.locator("#chartSave").get_attribute("download").endswith(".png"), "the Save key carries the picture")
    first = page.locator("#chartSave").get_attribute("href")
    page.locator("label:has(#view-long)").tap()
    page.locator("#chartDraw").tap()
    page.wait_for_function("(u) => !chartImg.hidden && chartSave.getAttribute('href') !== u && chartImg.naturalWidth === 1290", arg=first, timeout=120000)
    expect("together again" in txt("#chartOut"), "Long view draws the smaller sheet and runs to the next unison: " + txt("#chartOut"))
    page.locator("#tape").tap()
    expect(page.locator("#tape").get_attribute("aria-pressed") == "true" and "bends" in txt("#tapeHint"), "Tape key lights and says what it does: " + txt("#tapeHint"))
    page.locator("#tape").tap()
    rest = 'rotate(-45'
    moved = [k for k in "01m" if not page.locator(f"#vu-{k} .needle").get_attribute("transform").startswith(rest)]
    expect(len(moved) == 3, "VU needles for voices 1, 2 and out are off their rest stops: " + ",".join(moved))
    expect(page.locator("#vu-2 .needle").get_attribute("transform").startswith(rest), "the needle of an empty channel stays at rest")
    s0 = page.evaluate("scrollY")
    x, y = centre("#stepOut")
    drag(x + 120, y, x + 122, y - 140, steps=12)
    expect(page.evaluate("scrollY") > s0, "swiping on the deck plate scrolls the page")

    # ring: tap selects, drag on the selected note edits, drag on an unselected note scrolls
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(100)
    box = page.locator("#ring").bounding_box()
    R = box["width"] / 2

    def node(k, deg, n=8):
        a = -math.pi / 2 + 2 * math.pi * k / n
        r = R * 0.67 + (R * 0.94 - R * 0.67) * deg / 11
        return box["x"] + R + r * math.cos(a), box["y"] + R + r * math.sin(a), math.cos(a), math.sin(a)

    x, y, cx, cy = node(2, 5)      # step 3 of Classic is degree 5 (D5)
    tap(x, y)
    expect(txt("#stepOut").startswith("Step 3 · D5"), "tapping a note selects it: " + txt("#stepOut"))
    s0 = page.evaluate("scrollY")
    drag(x, y, x + cx * 30, y + cy * 30)
    expect(txt("#stepOut").startswith("Step 3") and "D5" not in txt("#stepOut"), "dragging the selected note outward raises it: " + txt("#stepOut"))
    expect(page.evaluate("scrollY") == s0, "the page stays put while a note is dragged")
    x, y, cx, cy = node(4, 4)      # bottom of the ring, not selected
    drag(x, y, x, y - 120, steps=12)
    expect(page.evaluate("scrollY") > s0 and txt("#stepOut").startswith("Step 3"), "swiping from an unselected note scrolls the page and edits nothing")

    # pull a note inside the lowest pitch: it becomes a rest
    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(100)
    box = page.locator("#ring").bounding_box()
    x, y, cx, cy = node(0, 0)
    tap(x, y)
    drag(x, y, x - cx * 30, y - cy * 30)
    expect("rest" in txt("#stepOut"), "pulling a note inward past the lowest pitch makes a rest: " + txt("#stepOut"))

    # add a voice, solo it, remove it; switch preset
    page.locator("#add-2").tap()
    expect(txt("#dname") == "Voice 3", "adding a voice opens its knobs")
    page.locator("#solo-2").tap()
    page.wait_for_timeout(200)
    page.locator("#remove").scroll_into_view_if_needed()
    page.locator("#remove").tap()
    expect(txt("#dname") == "Voice 1", "removing a voice returns to voice 1")
    page.locator("label:has(#preset-stair)").tap()
    page.wait_for_timeout(600)
    expect(page.locator("#mode-step").is_checked() and txt("#lenOut") == "12", "loading Stair Trio sets step-and-hold and 12 steps")
    # the marimba: the Sound switch swaps what the knobs mean, and each sound keeps its own setting
    page.locator("#name-0").tap()
    expect(txt("#lg-tone") == "Tone" and page.locator("#inst-tone").is_checked() and page.locator("#spot-off").is_hidden(), "a tone voice shows Tone and Strike")
    before = txt("#toneOut")
    page.locator("label:has(#inst-marimba)").scroll_into_view_if_needed()
    page.locator("label:has(#inst-marimba)").tap()
    page.wait_for_timeout(700)
    expect(txt("#lg-tone") == "Mallet" and txt("#toneOut") == "medium 5", "Marimba turns Tone into Mallet at a medium head: " + txt("#toneOut"))
    expect(page.locator("#spot-off").is_checked() and page.locator("label:has(#spot-edge)").is_visible() and page.locator("label:has(#strike-soft)").is_hidden(), "and Strike into where the mallet lands")
    page.locator("label:has(#spot-edge)").tap()
    expect(page.locator("#strokes-varied").is_checked() and page.locator("label:has(#strokes-same)").is_visible(), "a marimba's strokes start out varied")
    page.locator("label:has(#strokes-same)").tap()
    x, y = centre("#tone")
    drag(x, y, x, y - 60)
    hard = txt("#toneOut")
    expect(hard.startswith("hard"), "dragging Mallet up picks harder heads: " + hard)
    page.wait_for_timeout(500)
    page.locator("label:has(#inst-tone)").tap()
    expect(txt("#lg-tone") == "Tone" and txt("#toneOut") == before, "back on Tone the knob is where it was: " + txt("#toneOut"))
    page.locator("label:has(#inst-marimba)").tap()
    expect(txt("#toneOut") == hard and page.locator("#spot-edge").is_checked() and page.locator("#strokes-same").is_checked(), "and the marimba kept its mallet, its spot and its strokes")
    page.wait_for_timeout(700)
    moved = [k for k in "0m" if not page.locator(f"#vu-{k} .needle").get_attribute("transform").startswith(rest)]
    expect(len(moved) == 2, "the marimba voice moves its needle: " + ",".join(moved))
    page.locator("label:has(#preset-rosewood)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-rosewood)").tap()
    page.wait_for_timeout(900)
    expect(txt("#lg-tone") == "Mallet" and txt("#toneOut") == "hard 9" and page.locator("#inst-marimba").is_checked() and txt("#lenOut") == "12", "Rosewood loads two marimbas: mallet " + txt("#toneOut"))
    page.locator("label:has(#preset-alloy)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-alloy)").tap()
    page.wait_for_timeout(900)
    expect(txt("#lg-tone") == "Mallet" and txt("#toneOut") == "medium 7" and page.locator("#inst-vibraphone").is_checked() and txt("#lenOut") == "10", "Alloy loads two vibraphones: mallet " + txt("#toneOut"))
    page.locator("label:has(#preset-tines)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-tines)").tap()
    page.wait_for_timeout(900)
    expect(txt("#lg-tone") == "Thumb" and txt("#toneOut") == "nail 15" and page.locator("#inst-kalimba").is_checked() and not page.locator("#spot-center").is_visible() and page.locator("#strokes-varied").is_visible(), "Tines loads two kalimbas: thumb " + txt("#toneOut") + ", no Strike at")
    page.locator("label:has(#preset-sticks)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-sticks)").tap()
    page.wait_for_timeout(900)
    expect(txt("#lg-tone") == "Stick" and txt("#toneOut") == "firm 9" and page.locator("#inst-claves").is_checked() and not page.locator("#spot-center").is_visible(), "Sticks loads two pairs of claves: stick " + txt("#toneOut"))
    page.locator("label:has(#preset-blocks)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-blocks)").tap()
    page.wait_for_timeout(900)
    expect(txt("#lg-tone") == "Beater" and txt("#toneOut") == "hard 12" and page.locator("#inst-woodblock").is_checked() and page.locator("#spot-center").is_visible() and page.locator("#spot-center").is_checked(), "Blocks loads two woodblocks: beater " + txt("#toneOut") + ", struck at the middle")
    page.locator("label:has(#preset-lag)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-lag)").tap()
    page.wait_for_timeout(900)
    pressed = lambda q: page.locator(q).get_attribute("aria-pressed") == "true"
    expect(pressed("#loopOn") and not pressed("#loopHold") and pressed("#loopHiss") and txt("#loopLenOut") == "9 notes" and txt("#loopBackOut") == "75%" and page.locator("#loopSpeed-375").is_checked() and txt("#loopOut").startswith("Recording") and txt("#loopSendOut") == "80" and "of tape" in txt("#loopTape"),
           "Time Lag switches the long loop on: " + txt("#loopLenOut") + ", " + txt("#loopBackOut") + " comes back, " + txt("#loopTape") + "; voice 1 sends " + txt("#loopSendOut"))
    page.locator("#loopHold").scroll_into_view_if_needed()
    page.locator("#loopHold").tap()
    page.wait_for_timeout(200)
    held = pressed("#loopHold") and txt("#loopOut").startswith("Holding")
    page.locator("#loopHold").tap()
    page.locator("#loopWipe").tap()
    page.locator("label:has(#loopSpeed-15)").tap()
    page.locator("#loopOn").tap()
    page.wait_for_timeout(200)
    expect(held and not pressed("#loopHold") and not pressed("#loopOn") and txt("#loopOut").startswith("Off") and page.locator("#loopSpeed-15").is_checked(), "Hold, Wipe, tape speed and the loop's own switch answer to a tap")
    page.locator("label:has(#preset-alloy)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-alloy)").tap()
    page.wait_for_timeout(900)
    expect(page.locator("#motor").is_visible() and txt("#motorOut") == "4.3 a second", "a vibraphone has a Motor knob: " + txt("#motorOut"))
    page.locator("label:has(#preset-rosewood)").scroll_into_view_if_needed()
    page.locator("label:has(#preset-rosewood)").tap()
    page.wait_for_timeout(900)
    expect(not page.locator("#motor").is_visible(), "a marimba has no Motor knob")
    page.locator("#name-m").tap()
    page.wait_for_timeout(1200)
    expect("osc" in txt("#apart-m") and "dB" in txt("#gr"), "output strip shows oscillator count and gain reduction: " + txt("#apart-m"))
    page.locator("#play").tap()
    page.wait_for_timeout(300)
    expect(txt("#playText") == "Resume", "Pause suspends playback")
    expect(not errs, "no page errors " + str(errs))
    b.close()
print("TOUCH TEST:", "PASS" if not fails else "FAIL " + str(fails))

"""The lighting wipe must be discoverable, touch-draggable and synchronized across both photos."""

from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1330, "height": 920}, offline=True, has_touch=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri())
    p.locator("#wardrobeJump").click()
    p.locator("#lookSplit").click()
    plates = p.locator("#picks .plates")
    assert plates.count() == 2
    for k in range(2):
        handle = plates.nth(k).evaluate("e=>getComputedStyle(e,'::before').content")
        assert handle not in ("none", "normal", '""'), "Need a visible grip on the lighting wipe"
    for w in (1330, 360):
        p.set_viewport_size({"width": w, "height": 920})
        for k, r in enumerate((0.17, 0.73)):
            plate = plates.nth(k)
            plate.scroll_into_view_if_needed()
            box = plate.bounding_box()
            x = lambda t: box["x"] + box["width"] * t
            y = box["y"] + box["height"] * 0.68
            p.mouse.move(x(0.46), y)
            p.mouse.down()
            p.mouse.move(x(r), y, steps=6)
            p.mouse.up()
            pct = float(p.locator("#splitLight").input_value())
            assert abs(pct - 100 * r) < 2.0
            for image in ("Mira", "Theo"):
                clip = p.locator("#look" + image + "HDR").evaluate("e=>getComputedStyle(e).clipPath")
                assert f"{100 - int(pct)}%" in clip, clip
            p.touchscreen.tap(x(0.34), y)
            assert abs(float(p.locator("#splitLight").input_value()) - 34) < 2.0
        p.locator("#lookLumen").click()
        expect(p.locator("#lookLumen")).to_have_attribute("aria-pressed", "true")
        assert plates.first.evaluate("e=>getComputedStyle(e,'::before').display") == "none"
    assert not errors, errors
    browser.close()
print("PASS: labeled light wipe, drag either image, touch selection and shared reveal percentage")

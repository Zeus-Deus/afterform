"""Zoom a single Studio view with a working comparison slider, preserving the selected look.
A phone should still allow inspecting individual hair fibres and water droplets, with no network.
"""

from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright, expect

site = Path(sys.argv[1]).resolve()
out = Path(__file__).resolve().parents[1] / "Saved/Lab/GuideQA"
assert 'id="studyZoom"' in site.read_text(), "No close inspection of a single paired photograph"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1270, "height": 840}, offline=True, has_touch=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#studio")
    for key, who, side in [
        ("hairDetail", "Mira", "Strands"),
        ("waterDetail", "Theo", "Wet"),
        ("looks button:first-child", "Mira", "Lumen"),
    ]:
        p.locator("#" + key).click()
        for width in (1270, 355, 810):
            p.set_viewport_size({"width": width, "height": 820})
            btn = p.locator("#expand" + who)
            btn.click()
            dialog = p.locator("#studyZoom")
            expect(dialog).to_be_visible()
            expect(dialog).to_contain_text(who)
            expect(dialog).to_contain_text(side)
            assert dialog.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
            frame = p.locator("#zoomPlates")
            r = frame.bounding_box()
            assert r["width"] > p.locator("#look" + who + "HDR").bounding_box()["width"] * 1.12
            for i, tag in enumerate(("Lumen", "HDR")):
                assert frame.locator("img").nth(i).evaluate(
                    "async e=>{await e.decode();return e.src}"
                ) == p.locator("#look" + who + tag).evaluate("e=>e.src")
            p.touchscreen.tap(r["x"] + 0.32 * r["width"], r["y"] + 0.45 * r["height"])
            assert abs(float(p.locator("#zoomLight").input_value()) - 32) < 2
            p.locator("#zoomLight").focus()
            p.keyboard.press("End")
            expect(p.locator("#zoomLight")).to_have_value("100")
            p.keyboard.press("Home")
            expect(p.locator("#zoomLight")).to_have_value("0")
            p.keyboard.press("ArrowRight")
            expect(p.locator("#zoomLight")).to_have_value("1")
            p.locator("#zoomHalf").click()
            expect(p.locator("#zoomLight")).to_have_value("50")
            if key == "waterDetail":
                p.screenshot(path=str(out / f"zoomStudy{width}.png"))
            if width == 355:
                p.locator("#endStudy").click()
            else:
                p.keyboard.press("Escape")
            expect(dialog).to_be_hidden()
            expect(btn).to_be_focused()
            expect(p.locator("#splitLight")).to_have_value("50")
            assert not errors, errors
    browser.close()
print("PASS: enlarged athlete at chosen look, wipe, keyboard, touch and restored focus at three widths")

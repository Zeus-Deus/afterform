"""The offline replay must show the exact still at a chosen instant without losing its selected sample."""

from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
assert 'id="stillWrap"' in site.read_text(), "Provide an enlarged contact view at the selected sample"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1270, "height": 920}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")
    p.locator("#events button").nth(3).click()
    for id in ("reset", "showDepth", "showRepeat"):
        p.locator("#" + id).click()
        p.locator("#toPeak").click()
        for width in (360, 1270):
            p.set_viewport_size({"width": width, "height": 850})
            still = p.locator("#still")
            src = still.evaluate("async e=>{await e.decode();return e.src}")
            val = p.locator("#scrub").input_value()
            p.locator("#stillWrap").focus()
            p.keyboard.press("Enter")
            expect(p.locator("#lightbox")).to_be_visible()
            large = p.locator("#bigShot")
            assert large.evaluate("async e=>{await e.decode();return e.src}") == src
            assert large.bounding_box()["width"] > still.bounding_box()["width"] * 1.7
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            p.keyboard.press("Escape")
            expect(p.locator("#lightbox")).to_be_hidden()
            assert p.locator("#scrub").input_value() == val
    p.locator("#replay").click()
    p.locator("#stillWrap").click()
    assert p.locator("#replay").get_attribute("aria-pressed") == "false"
    p.locator("#closeBox").click()
    p.locator("#guideTab").click()
    p.locator("#enlarge").click()
    assert p.locator("#bigShot").get_attribute("src") == p.locator("#window").get_attribute("src")
    assert p.locator("#bigShot").bounding_box()["width"] >= 1250
    assert not errors, errors
    browser.close()
print("PASS: all three examples expand at the right time, pause during inspection and restore controls")

"""Step across actual video frames in the enlarged contact viewer, not arbitrary 120 Hz ticks."""

from pathlib import Path
import sys, shutil, re
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
assert 'id="advanceShot"' in site.read_text(), "No step-by-step inspection while enlarged"
out = root / "Saved/Lab/GuideQA"
out.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1200, "height": 845}, offline=True, has_touch=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")

    def shot():
        n = int(re.search(r"frame (\d+)", p.locator("#photoTitle").inner_text())[1])
        assert p.locator("#frameLabel").inner_text() == p.locator("#photoTitle").inner_text()
        assert p.locator("#still").get_attribute("src") == p.locator("#bigShot").get_attribute("src")
        assert p.locator("#stamp").inner_text() in p.locator("#frameDatum").inner_text()
        assert p.locator("#current").inner_text().split()[0] in p.locator("#frameDatum").inner_text()
        return n

    for view in ("reset", "showDepth", "showRepeat"):
        p.locator("#" + view).click()
        if view == "reset":
            p.locator("#events button").nth(3).click()
        p.locator("#toPeak").click()
        p.locator("#stillWrap").click()
        before = shot()
        p.keyboard.press("ArrowRight")
        assert shot() == before + 1
        p.keyboard.press("ArrowLeft")
        assert shot() == before
        for width, height in [(320, 640), (490, 750), (790, 355), (1200, 850)]:
            p.set_viewport_size({"width": width, "height": height})
            p.locator("#advanceShot").tap()
            assert shot() == before + 1
            p.locator("#previousShot").tap()
            assert shot() == before
            for key in ("advanceShot", "previousShot", "closeBox"):
                box = p.locator("#" + key).bounding_box()
                assert box["x"] >= -1 and box["x"] + box["width"] < width + 1 and box["height"] >= 40, (
                    width,
                    key,
                    box,
                )
                assert box["y"] >= -1 and box["y"] + box["height"] <= height + 1, (width, key, box)
            if view == "reset":
                p.screenshot(path=str(out / f"step{width}.png"))
        p.locator("#advanceShot").click()
        assert p.evaluate("cursor===frameEnds[visibleFrame]")
        pos = p.locator("#scrub").input_value()
        p.keyboard.press("Escape")
        expect(p.locator("#scrub")).to_have_value(pos)
        p.locator("#scrub").focus()
        p.keyboard.press("End")
        p.locator("#stillWrap").click()
        expect(p.locator("#advanceShot")).to_be_disabled()
        end = shot()
        p.keyboard.press("ArrowRight")
        assert shot() == end
        p.locator("#closeBox").click()
        p.locator("#scrub").focus()
        p.keyboard.press("Home")
        p.locator("#stillWrap").click()
        expect(p.locator("#previousShot")).to_be_disabled()
        start = shot()
        p.keyboard.press("ArrowLeft")
        assert shot() == start
        p.locator("#closeBox").click()
    p.locator("#guideTab").click()
    p.locator("#enlarge").click()
    expect(p.locator("#advanceShot")).to_be_hidden()
    assert not errors, errors
    browser.close()
print(
    "PASS: synchronized next/previous captured image, timestamp and value, both endpoints and narrow layouts"
)

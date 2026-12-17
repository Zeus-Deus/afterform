"""Make the outfit finish and pupil comparisons real pairs, consistent in the gallery and in zoom."""

from pathlib import Path
import sys, shutil, io, base64, hashlib
from PIL import Image, ImageStat, ImageChops
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
takes = Path(sys.argv[2]) if len(sys.argv) > 2 else None
qa = root / "Saved/Lab/GuideQA"
qa.mkdir(exist_ok=True, parents=True)
assert 'id="compareVariant"' in site.read_text(), "No recorded dry/wet comparisons on each outfit"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1360, "height": 920}, offline=True, has_touch=True)
    errors = []
    seen = set()
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#studio")

    def image(selector):
        data = p.locator("#" + selector).evaluate("async e=>{await e.decode();return e.src}")
        return base64.b64decode(data.split(",", 1)[1], validate=True)

    for i in range(5):
        p.locator("#looks button").nth(i).click()
        secondary = p.locator("#compareVariant")
        lights = p.locator("#compareLighting")
        expect(secondary).to_have_text("Finish" if i < 4 else "Pupils")
        if i in (0, 4):
            secondary.click()
        expect(secondary).to_have_attribute("aria-pressed", "true")
        edges = ("Dry", "Wet") if i < 4 else ("Shade", "Bright")
        expect(p.locator("#lookHDR")).to_have_text(edges[0])
        expect(p.locator("#lookLumen")).to_have_text(edges[1])
        expect(p.locator("#splitLight")).to_have_value("50")
        for k, who in enumerate(("Mira", "Theo")):
            for j, mode in enumerate(("HDR", "Lumen")):
                key = "look" + who + mode
                raw = image(key)
                seen.add(hashlib.sha256(raw).digest())
                assert edges[j] in p.locator("#" + key).get_attribute("alt")
                a = Image.open(io.BytesIO(raw)).convert("RGB")
                assert min(a.size) >= 480
                if takes:
                    src = ("KitsWetLumen" if j else "KitsCleanLumen") if i < 4 else who + edges[j]
                    n = 25 + 45 * (i + 4 * k) if i < 4 else 20
                    box = (640, 8, 1280, 1051) if i < 4 else (1023, 275, 1557, 809)
                    b = (
                        Image.open(takes / src / f"frame{n:05d}.png")
                        .convert("RGB")
                        .crop(box)
                        .resize(a.size, Image.Resampling.LANCZOS)
                    )
                    assert max(ImageStat.Stat(ImageChops.difference(a, b)).mean) < 5.0, (who, i, j)
        who = "Mira" if i % 2 == 0 else "Theo"
        p.locator("#expand" + who).click()
        expect(p.locator("#zoomRight")).to_have_text(edges[1])
        p.locator("#zoomRight").click()
        expect(p.locator("#zoomLight")).to_have_value("0")
        p.locator("#zoomHalf").click()
        p.keyboard.press("Escape")
        expect(p.locator("#splitLight")).to_have_value("50")
        if i in (1, 4):
            p.screenshot(path=str(qa / f"compare{i}.png"), full_page=True)
    assert len(seen) == 20
    lights.click()
    expect(p.locator("#lookLumen")).to_have_text("Lumen")
    for key in ("hairDetail", "waterDetail"):
        p.locator("#" + key).click()
        expect(secondary).to_be_hidden()
    for width in (320, 390, 590, 758, 840, 1070, 1410):
        p.set_viewport_size({"width": width, "height": 848})
        p.locator("#looks button").nth(1).tap()
        secondary.tap()
        expect(secondary).to_have_attribute("aria-pressed", "true")
        assert secondary.bounding_box()["height"] >= 44
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
        if width == 390:
            p.screenshot(path=str(qa / "comparePhone.png"), full_page=True)
        lights.tap()
        expect(lights).to_have_attribute("aria-pressed", "true")
    assert not errors, errors
    browser.close()
print(
    "PASS: eight dry/wet wardrobe pairs and two pupil pairs; verified crop, zoom, touch and keyboard at seven widths"
)

"""Check every outfit against the source take and compare both lighting modes without network access."""

from pathlib import Path
import sys, shutil, hashlib, io, base64
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
takes = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
qa = R / "Saved/Lab/GuideQA"
qa.mkdir(parents=True, exist_ok=True)
assert 'id="studioTab"' in site.read_text(), "No recorded wardrobe and light comparison"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1340, "height": 910}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#studio")
    expect(p.locator("#studio")).to_be_visible()
    expect(p.locator("#guide")).to_be_hidden()
    choices = p.locator("#looks button")
    assert choices.count() == 5
    seen = set()
    for i, (a, b, place) in enumerate(
        [
            ("Training", "Training", "Track"),
            ("Shorts", "Shorts", "Daylight"),
            ("One-piece", "Jammers", "Pool deck"),
            ("Two-piece", "Briefs", "Portrait"),
            ("Mira", "Theo", "Daylight"),
        ]
    ):
        choices.nth(i).click()
        expect(choices.nth(i)).to_have_attribute("aria-pressed", "true")
        expect(p.locator("#roomLabel")).to_contain_text(place)
        for k, who in enumerate(("Mira", "Theo")):
            expect(p.locator("#caption" + who)).to_contain_text((a, b)[k])
            for mode in ("HDR", "Lumen"):
                el = p.locator("#look" + who + mode)
                data = el.evaluate("async e=>{await e.decode();return e.src}")
                assert data.startswith("data:image/webp;base64,")
                raw = base64.b64decode(data.split(",", 1)[1], validate=True)
                im = Image.open(io.BytesIO(raw)).convert("RGB")
                assert im.width >= 480 and im.height >= 500
                seen.add(hashlib.sha256(raw).digest())
                if takes:
                    take = "KitsClean" + mode if i < 4 else who + "Face" + mode
                    frame = 25 + 45 * (i + 4 * k) if i < 4 else 52
                    region = (640, 8, 1280, 1051) if i < 4 else (469, 82, 1451, 1064)
                    orig = (
                        Image.open(takes / take / f"frame{frame:05d}.png")
                        .convert("RGB")
                        .crop(region)
                        .resize(im.size, Image.Resampling.LANCZOS)
                    )
                    err = ImageStat.Stat(ImageChops.difference(orig, im)).mean
                    assert max(err) < 5.0, (i, who, mode, err)
        for mode, percent in (("HDR", "100"), ("Lumen", "0"), ("Split", "50")):
            p.locator("#look" + mode).click()
            expect(p.locator("#splitLight")).to_have_value(percent)
        slider = p.locator("#splitLight")
        slider.focus()
        p.keyboard.press("ArrowRight")
        assert slider.input_value() == "51"
        if i in (0, 2, 4):
            p.screenshot(path=str(qa / f"looks{i}.png"), full_page=True)
    assert len(seen) == 20
    for w in [320, 360, 470, 555, 590, 700, 822, 1070, 1410]:
        p.set_viewport_size({"width": w, "height": 850})
        choices.nth(1).click()
        for tab in ("guide", "inspect", "studio"):
            p.locator("#" + tab + "Tab").click()
            p.wait_for_timeout(35)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (w, tab)
        for b in (p.locator("#lookSplit"), p.locator("#studioTab"), choices.nth(1)):
            assert b.bounding_box()["height"] >= 42
        assert p.locator("#lookMiraHDR").bounding_box()["height"] > 192
        if w in (360, 700):
            p.screenshot(path=str(qa / f"looksNarrow{w}.png"), full_page=True)
    p.locator("#inspectTab").click()
    p.locator("#replay").click()
    p.locator("#studioTab").click()
    p.locator("#inspectTab").click()
    expect(p.locator("#replay")).to_have_attribute("aria-pressed", "false")
    assert not errors, errors
    browser.close()
print(
    "PASS: 20 distinct game crops, both athletes, all kits, portraits, HDR / Lumen slider and narrow-screen layout"
)

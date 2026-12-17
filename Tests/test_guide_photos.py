"""Compare room / alternate lighting at one measured instant using the installed offline gallery."""

from pathlib import Path
import sys, io, base64, hashlib, shutil
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
takes = Path(sys.argv[2]) if len(sys.argv) > 2 else None
qa = root / "Saved/Lab/GuideQA"
qa.mkdir(exist_ok=True, parents=True)
assert 'id="photoDetail"' in site.read_text(), "No recorded lighting comparison for F6"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1360, "height": 910}, offline=True, has_touch=True)
    failures = []
    seen = set()
    p.on("pageerror", lambda e: failures.append(str(e)))
    p.on("request", lambda r: failures.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#studio")
    p.locator("#photoDetail").tap()
    expect(p.locator("#photoDetail")).to_have_attribute("aria-pressed", "true")
    expect(p.locator("#comparisonMode")).to_be_hidden()
    for i, tag in enumerate(["Window", "Dusk", "Rim"]):
        btn = p.locator("#photoBank button").nth(i)
        expect(btn).to_have_text(tag)
        btn.click()
        expect(btn).to_have_attribute("aria-pressed", "true")
        expect(p.locator("#lookHDR")).to_have_text("Room")
        expect(p.locator("#lookLumen")).to_have_text(tag)
        expect(p.locator("#lookNote")).to_contain_text("F6")
        p.locator("#lookSplit").click()
        expect(p.locator("#splitLight")).to_have_value("50")
        for who in ("Mira", "Theo"):
            for k, src in (("HDR", "Studio"), ("Lumen", tag)):
                main = p.locator("#look" + who + k)
                data = main.evaluate("async el=>{await el.decode();return el.src}")
                assert ("Room" if k == "HDR" else tag) in main.get_attribute("alt")
                raw = base64.b64decode(data.split(",", 1)[1], validate=True)
                seen.add(hashlib.sha256(raw).digest())
                img = Image.open(io.BytesIO(raw)).convert("RGB")
                assert img.size == (884, 884)
                if takes:
                    ref = (
                        Image.open(takes / (who + src) / "frame00020.png")
                        .convert("RGB")
                        .crop((784, 77, 1776, 1069))
                    )
                    ref.thumbnail(img.size, Image.Resampling.LANCZOS)
                    assert max(ImageStat.Stat(ImageChops.difference(img, ref)).mean) < 4.0, (tag, who, k)
            p.locator("#expand" + who).click()
            expect(p.locator("#zoomLeft")).to_have_text("Room")
            expect(p.locator("#zoomRight")).to_have_text(tag)
            p.locator("#zoomRight").click()
            expect(p.locator("#zoomLight")).to_have_value("0")
            p.keyboard.press("Escape")
            expect(p.locator("#splitLight")).to_have_value("0")
        p.locator("#lookSplit").click()
    for width in (320, 390, 668, 860, 926, 1070, 1410):
        p.set_viewport_size({"width": width, "height": 911})
        p.locator("#photoDetail").scroll_into_view_if_needed()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
        for b in p.locator("#photoBank button,#detailTabs button").all():
            assert b.bounding_box()["height"] >= 43 and b.evaluate("el=>el.scrollWidth<=el.clientWidth+1"), (
                b.inner_text(),
                width,
            )
        if width in (390, 1410):
            p.screenshot(path=str(qa / f"PhotoLights{width}.png"), full_page=True)
    p.locator("#hairDetail").tap()
    expect(p.locator("#photoBank")).to_be_hidden()
    p.locator("#photoDetail").tap()
    expect(p.locator("#lookLumen")).to_have_text("Rim")
    p.locator("#looks button").nth(0).tap()
    expect(p.locator("#photoBank")).to_be_hidden()
    expect(p.locator("#lookHDR")).to_have_text("HDR")
    expect(p.locator("#lookLumen")).to_have_text("Lumen")
    assert len(seen) == 8 and not failures, (len(seen), failures)
    browser.close()
print("PASS: eight original F6 portraits, comparison and zoom labels, keyboard, touch and responsive layout")

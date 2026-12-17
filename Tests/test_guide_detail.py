"""Check that Studio compares two real, matched captures for each of the additional material switches."""

from pathlib import Path
import sys, shutil, hashlib, io, base64, json
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
takes = Path(sys.argv[2]) if len(sys.argv) > 2 else None
qa = root / "Saved/Lab/GuideQA"
qa.mkdir(exist_ok=True, parents=True)
assert 'id="detailTabs"' in site.read_text(), "No recorded details for F4 or wet finishes"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1330, "height": 930}, offline=True)
    errors = []
    seen = set()
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#studio")
    for key in ("hair", "water"):
        p.locator("#" + key + "Detail").click()
        left, right = ("Fitted", "Strands") if key == "hair" else ("Dry", "Wet")
        expect(p.locator("#lookHDR")).to_have_text(left)
        expect(p.locator("#lookLumen")).to_have_text(right)
        expect(p.locator("#lookSplit")).to_have_attribute("aria-pressed", "true")
        expect(p.locator("#splitLight")).to_have_value("50")
        expect(p.locator("#roomLabel")).to_contain_text("Daylight" if key == "hair" else "Pool deck")
        for who in ("Mira", "Theo"):
            for k, mode in enumerate(("HDR", "Lumen")):
                img = p.locator("#look" + who + mode)
                data = img.evaluate("async e=>{await e.decode();return e.src}")
                assert img.get_attribute("alt").find([left, right][k]) >= 0
                raw = base64.b64decode(data.split(",", 1)[1], validate=True)
                seen.add(hashlib.sha256(raw).digest())
                a = Image.open(io.BytesIO(raw)).convert("RGB")
                assert min(a.size) >= 680
                if takes:
                    if key == "hair":
                        shot = who + ("Light7Lite" if not k else "Light7")
                        rect = (839, 8, 1721, 890)
                        frame = 20
                    else:
                        shot = who + ("PoolDry" if not k else "PoolWet")
                        rect = (518, 80, 1402, 964)
                        frame = 19
                    b = (
                        Image.open(takes / shot / f"frame{frame:05d}.png")
                        .convert("RGB")
                        .crop(rect)
                        .resize(a.size, Image.Resampling.LANCZOS)
                    )
                    assert max(ImageStat.Stat(ImageChops.difference(a, b)).mean) < 5.0, (who, mode, key)
        p.locator("#lookHDR").click()
        expect(p.locator("#splitLight")).to_have_value("100")
        assert left in p.locator("#splitLight").get_attribute("aria-valuetext")
        p.locator("#lookLumen").click()
        expect(p.locator("#splitLight")).to_have_value("0")
        p.locator("#lookSplit").click()
        p.screenshot(path=str(qa / (key + "Split.png")), full_page=True)
        for width in (320, 390, 696, 820, 1080, 1330):
            p.set_viewport_size({"width": width, "height": 860})
            p.wait_for_timeout(36)
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (key, width)
            assert p.locator("#" + key + "Detail").bounding_box()["height"] >= 42
            if width == 390:
                p.screenshot(path=str(qa / (key + "Narrow.png")), full_page=True)
    p.locator("#looks button").nth(0).click()
    expect(p.locator("#lookHDR")).to_have_text("HDR")
    expect(p.locator("#lookLumen")).to_have_text("Lumen")
    expect(p.locator("#waterDetail")).to_have_attribute("aria-pressed", "false")
    p.locator("#guideTab").click()
    for k in ("F4", "Wet", "8"):
        assert k in p.locator("#guide").inner_text()
    assert len(seen) == 8 and not errors, (len(seen), errors)
    browser.close()
print(
    "PASS: eight matched crops, F4 and wet wipes, accessible labels, switch back to wardrobe, mobile and desktop"
)

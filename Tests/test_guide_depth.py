"""Check the full side-on depth replay and accurate return to the five contact demo."""

from pathlib import Path
import sys, shutil, csv
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
root = R / "Saved/Lab/GuideQA"
root.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1315, "height": 920}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(path.as_uri() + "#inspect")
    expect(p.locator("#inspect")).to_be_visible()
    assert p.locator("#showDepth").count() == 1, "No signed two-way example"
    p.locator("#showDepth").click()
    assert p.locator("#events button").count() == 1
    p.locator("#whole").click()
    assert p.locator("#scrub").get_attribute("max") == "719"
    take = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Docs/Examples/DepthSide.csv"
    trace = list(csv.DictReader(take.open()))
    assert len(trace) == 720
    assert p.locator("#depthSample").text_content().strip() == take.read_text().strip()
    for n in (68, 109, 169):
        idx = n * 4 + 3
        v = float(trace[idx]["surface_mm"])
        x = p.locator("#scrub")
        x.fill(str(idx))
        x.dispatch_event("input")
        expect(p.locator("#frameLabel")).to_contain_text(f"frame {n + 1} / 180")
        assert abs(float(p.locator("#current").inner_text().split()[0]) - v) < 0.050001
        assert p.locator("#still").evaluate("async e=>{await e.decode();return e.naturalWidth>210}")
        if n == 109:
            p.screenshot(path=str(root / "reverse.png"), full_page=True)
    p.locator("#replay").click()
    p.wait_for_timeout(145)
    assert p.locator("#replay").get_attribute("aria-pressed") == "true"
    p.locator("#reset").click()
    assert p.locator("#events button").count() == 5
    expect(p.locator("#frameLabel")).to_contain_text("/ 475")
    assert p.locator("#replay").get_attribute("aria-pressed") == "false"
    for w in (320, 375, 590, 768, 1024, 1330):
        p.set_viewport_size({"width": w, "height": 860})
        p.locator("#showDepth").click()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), w
        p.locator("#reset").click()
    assert not errors, errors
    browser.close()
print(
    "PASS: 180 real side-view frames, depth reversal, release, returning to 475-frame demo; offline and responsive"
)

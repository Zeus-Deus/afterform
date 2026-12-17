"""Prove the two-pass comparison works in an offline browser with a captured or imported trace."""

from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import csv, shutil, sys

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
take = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Docs/Examples/Repeat.csv"
rows = list(csv.DictReader(take.open()))
peaks = [max(float(r["distance_cm"]) for r in rows if r["contact_id"] == str(i)) * 10 for i in [1, 2]]
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1290, "height": 942}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")
    assert p.locator("#showRepeat").count() == 1, "No matched-input replay"
    p.locator("#showRepeat").click()
    ev = p.locator("#events button")
    assert ev.count() == 2
    for j in [0, 1]:
        ev.nth(j).click()
        assert abs(float(p.locator("#peak").inner_text().split()[0]) - peaks[j]) <= 0.0501
        expect(p.locator("#frameLabel")).to_contain_text("/ 191")
        assert p.locator("#still").evaluate("async e=>{await e.decode();return e.naturalWidth>210}")
    ref = p.locator("#retest")
    expect(ref).to_be_visible()
    for value in peaks:
        expect(ref).to_contain_text(f"{value:.1f}")
    expect(ref).to_contain_text("First")
    expect(ref).to_contain_text("Repeat")
    expect(p.locator("#settings")).to_contain_text("Firmness 91")
    p.screenshot(path=str(R / "Saved/Lab/GuideQA/repeat.png"), full_page=True)
    for width in [320, 360, 470, 610, 811, 998, 1452]:
        p.set_viewport_size({"width": width, "height": 905})
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
        assert p.locator("#events").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    p.locator("#whole").click()
    assert p.locator("#scrub").get_attribute("max") == "763"
    p.locator("#file").set_input_files(str(take))
    expect(p.locator("#recordName")).to_have_text(take.name)
    ev.nth(1).click()
    expect(ref).to_be_visible()
    assert p.locator("#sampleShot").is_hidden()
    p.locator("#reset").click()
    expect(ref).to_be_hidden()
    assert ev.count() == 5
    assert not errors, errors
    browser.close()
print("PASS: paired pushes, different response, import and replay resets without network requests")

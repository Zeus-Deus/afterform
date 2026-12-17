"""Switch the two captured hand views without changing time, channel or solver data."""

from pathlib import Path
import sys, shutil
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
with sync_playwright() as pw:
    b = pw.chromium.launch(headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"])
    p = b.new_page(viewport={"width": 1312, "height": 897}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri())
    assert "F3" in p.locator("#guide").inner_text(), "Explain how to switch pointer modes"
    p.locator("#openExample").click()
    btn = p.locator("#gloveView")
    assert btn.count() == 1, "The motion viewer needs aligned 3D and compact frames"

    def state():
        return p.evaluate(
            "[...['peak','current','lateral','frameLabel'].map(s=>document.getElementById(s).textContent),document.getElementById('scrub').value]"
        )

    def image():
        return p.locator("#still").evaluate("async e=>{await e.decode();return e.src}")

    for i in [3, 0, 1, 2, 4]:
        p.locator("#events button").nth(i).click()
        p.locator("#toPeak").click()
        expect(btn).to_be_visible()
        st = state()
        on = image()
        assert btn.get_attribute("aria-pressed") == "true"
        btn.click()
        off = image()
        assert state() == st and on != off
        assert btn.get_attribute("aria-pressed") == "false"
        btn.click()
        assert image() == on and state() == st
        print(i, st)
    p.locator("#events button").nth(3).click()
    p.screenshot(path=str(R / "Saved/Lab/GuideQA/glove.png"), full_page=True)
    for width in [320, 360, 485, 600, 820, 910, 1210]:
        p.set_viewport_size({"width": width, "height": 905})
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), width
        assert btn.bounding_box()["height"] >= 35
    for id in ("showRepeat", "showDepth"):
        p.locator("#" + id).click()
        expect(btn).to_be_hidden()
    p.locator("#reset").click()
    expect(btn).to_be_visible()
    p.locator("#file").set_input_files(str(R / "Docs/Examples/Contact.csv"))
    expect(p.locator("#recordName")).to_have_text("Contact.csv")
    expect(btn).to_be_hidden()
    assert not errors, errors
    b.close()
print("PASS: offline per-frame glove / compact switch at all five peaks; absent on other recordings")

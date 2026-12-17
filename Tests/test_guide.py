"""QA on a local Chromium instance, not the user's browser. No network access allowed."""

from pathlib import Path
import sys, shutil, csv
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
assert path.exists(), "A portable controls guide and measurement inspector are required"
QA = R / "Saved/Lab/GuideQA"
QA.mkdir(parents=True, exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    pg = browser.new_page(viewport={"width": 1380, "height": 930}, offline=True)
    errors = []
    external = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    pg.on("request", lambda r: external.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    pg.goto(path.as_uri())
    pg.wait_for_load_state("load")
    pg.evaluate("document.fonts.ready")
    assert pg.title().startswith("Afterform")
    assert pg.locator("#guide").is_visible()
    assert pg.locator("#guide").get_by_text("Grab", exact=True).count() > 0
    pg.screenshot(path=str(QA / "guide.png"), full_page=True)
    pg.locator("#inspectTab").click()
    assert pg.locator("#inspect").is_visible()
    q = pg.locator("#events button")
    assert q.count() == 5
    print("default records", q.all_text_contents())
    raw = list(csv.DictReader((R / "Docs/Examples/Contact.csv").open()))
    ordered = ["tap", "slap", "push", "grab", "punch"]
    peaks = [
        format(max(float(r["distance_cm"]) * 10 for r in raw if r["tool"] == kind), ".1f") for kind in ordered
    ]
    for i, peak in enumerate(peaks):
        assert ordered[i] in q.nth(i).inner_text().lower()
        q.nth(i).click()
        assert peak in pg.locator("#peak").inner_text(), (i, pg.locator("#peak").inner_text())
        assert pg.locator("#wave").bounding_box()["height"] > 130
    q.nth(1).click()
    pg.screenshot(path=str(QA / "plot.png"), full_page=True)
    init = pg.locator("#scrub").input_value()
    pg.locator("#scrub").focus()
    pg.keyboard.press("ArrowRight")
    assert pg.locator("#scrub").input_value() != init
    frame = pg.locator("#still").get_attribute("src")
    pg.keyboard.press("End")
    assert pg.locator("#still").get_attribute("src") != frame
    pg.locator("#replay").click()
    pg.wait_for_timeout(225)
    assert pg.locator("#replay").get_attribute("aria-pressed") == "true"
    pg.locator("#replay").click()
    assert pg.locator("#replay").get_attribute("aria-pressed") == "false"
    pg.locator("#toPeak").click()
    assert pg.locator("#scrub").input_value() == init
    pg.locator("#file").set_input_files(
        {"name": "bad.csv", "mimeType": "text/csv", "buffer": b"Bad,file\n<script>,NaN\n"}
    )
    expect(pg.locator("#warn")).not_to_be_empty()
    assert q.count() == 5

    def open_record(src):
        pg.locator("#file").set_input_files(str(src))
        expect(pg.locator("#recordName")).to_have_text(src.name, timeout=2000)
        assert not pg.locator("#warn").inner_text()

    for original in ["LegacyMotion", "Movement"]:
        src = R / f"Docs/Examples/{original}.csv"
        open_record(src)
        assert "No contacts" in pg.locator("#events").inner_text()
        pg.locator("#channel").select_option("abdomen_z_mm")
        pg.screenshot(path=str(QA / ("motion" + original + ".png")), full_page=True)
        if original == "LegacyMotion":
            assert pg.locator("#channel option[value=distance_cm]").is_disabled()
    pg.locator("#reset").click()
    assert q.count() == 5
    open_record(R / "Docs/Examples/Contact.csv")
    assert q.count() == 5
    pg.locator("#guideTab").click()
    assert pg.locator("#tools button[aria-pressed=true]").inner_text().startswith("Grab")
    pg.locator("#enlarge").click()
    expect(pg.locator("#lightbox")).to_be_visible()
    expect(pg.locator("#studyZoom")).to_be_hidden()
    expect(pg.locator("dialog[open]")).to_have_count(1)
    pg.keyboard.press("Escape")
    expect(pg.locator("#lightbox")).to_be_hidden()
    expect(pg.locator("dialog[open]")).to_have_count(0)
    pg.locator("#openExample").click()
    assert peaks[3] in pg.locator("#peak").inner_text()
    pg.locator("#whole").click()
    assert pg.locator("#scrub").get_attribute("min") == "0"
    pg.locator("#whole").click()
    assert peaks[0] in pg.locator("#peak").inner_text()
    pg.locator("#reset").click()
    q.nth(3).click()
    for width in [320, 360, 465, 690, 820, 1280]:
        pg.set_viewport_size({"width": width, "height": 870})
        pg.wait_for_timeout(120)
        pg.locator("#inspectTab").click()
        assert pg.locator("#events").evaluate("(e)=>e.scrollWidth<=e.clientWidth+1"), (
            width,
            "events cut off",
        )
        for tab in ["inspect", "guide"]:
            pg.locator("#" + tab + "Tab").click()
            pg.wait_for_timeout(65)
            assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), (width, tab)
            assert pg.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)")
            if width in (360, 690):
                pg.screenshot(path=str(QA / f"{tab}{width}.png"), full_page=True)
    print("page errors:", errors, "network requests:", external)
    assert not errors and not external
    browser.close()
    print("PASS: offline controls, 5 peaks, time scrub, custom CSV, error handling, responsive layouts")

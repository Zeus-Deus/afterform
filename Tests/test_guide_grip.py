"""Load a real depth-gesture export, including two rapid contacts at the same point."""

import csv
import shutil
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
record = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Docs/Examples/Depth.csv"
rows = list(csv.DictReader(record.open()))
ids = sorted({int(x["contact_id"]) for x in rows if x["tool"] != "none"})
assert len(ids) == 4
assert any(
    a["tool"] == b["tool"] == "slap" and a["contact_id"] != b["contact_id"] for a, b in zip(rows, rows[1:])
)
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1024, "height": 845}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(path.as_uri())
    p.locator("#inspectTab").click()
    p.locator("#file").set_input_files(str(record))
    expect(p.locator("#recordName")).to_have_text(record.name)
    buttons = p.locator("#events button")
    print("Events:", buttons.all_text_contents())
    assert buttons.count() == len(ids)
    for i, ident in enumerate(ids):
        buttons.nth(i).click()
        now = [x for x in rows if int(x["contact_id"]) == ident]
        ref = max(float(x["distance_cm"]) * 10 for x in now)
        peak = float(p.locator("#peak").inner_text().split()[0])
        assert abs(peak - ref) < 0.050001, (peak, ref)
        assert now[0]["tool"] in buttons.nth(i).inner_text().lower()
        assert p.locator("#sampleShot").is_hidden()
    buttons.nth(0).click()
    for direction, op in [("pull", max), ("press", min)]:
        marker = op(
            [i for i, x in enumerate(rows) if x["tool"] == "grab"], key=lambda i: float(rows[i]["surface_mm"])
        )
        scrub = p.locator("#scrub")
        scrub.fill(str(marker))
        scrub.dispatch_event("input")
        assert direction in p.locator("#settings").inner_text().lower()
        assert (
            abs(float(p.locator("#current").inner_text().split()[0]) - float(rows[marker]["surface_mm"]))
            < 0.050001
        )
    p.locator("#reset").click()
    assert buttons.count() == 5 and not errors, errors
    browser.close()
print("PASS: distinguish repeated taps on the same spot, signed pull / press and per-contact travel")

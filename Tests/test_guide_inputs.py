"""Drop and reload the actual desktop traces into the inspector, not just the samples it ships with."""

from pathlib import Path
import sys, shutil, csv, math
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
examples = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Docs/Examples"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1270, "height": 920}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")
    count = 0
    for stem in (
        "MouseInput",
        "Depth",
        "Orbit",
        "GripRepeat",
        "Impulses",
        "Live",
        "Light",
        "Movement",
        "SoloNeural",
        "SoloSpring",
        "SoloBare",
    ):
        f = examples / (stem + ".csv")
        assert f.is_file(), f
        seq = list(csv.DictReader(f.open()))
        assert len(seq) > 100
        if stem == "MouseInput":
            p.locator("#guideTab").click()
            transfer = p.evaluate_handle(
                """s=>{const t=new DataTransfer();t.items.add(new File([s],'MouseInput.csv',{type:'text/csv'}));return t}""",
                f.read_text(),
            )
            p.locator("#guide").dispatch_event("drop", {"dataTransfer": transfer})
            transfer.dispose()
        else:
            p.locator("#file").set_input_files(str(f))
        expect(p.locator("#recordName")).to_have_text(f.name)
        expect(p.locator("#warn")).to_be_empty()
        expect(p.locator("#sampleShot")).to_be_hidden()
        btn = p.locator("#events button")
        groups = []
        prev = 0
        for row in seq:
            id = int(row["contact_id"])
            if id > 0:
                if prev != id:
                    groups.append([])
                groups[-1].append(row)
            prev = id
        assert btn.count() == len(groups), (stem, btn.count(), len(groups))
        for k, group in enumerate(groups):
            btn.nth(k).click()
            truth = max(float(x["distance_cm"]) for x in group) * 10
            reading = float(p.locator("#peak").inner_text().split()[0])
            assert abs(reading - truth) < 0.0501, (f, k, reading, truth)
            if group[0]["repeat_of"] != "0" and any(r["contact_id"] == group[0]["repeat_of"] for r in seq):
                expect(p.locator("#retest")).to_be_visible()
            count += 1
        print(stem, len(seq), "rows,", len(groups), "unique contact segments")
    assert count > 12
    assert not errors, errors
    browser.close()
print("PASS: user exports round-trip via file picker and drop. Peak values checked:", count)

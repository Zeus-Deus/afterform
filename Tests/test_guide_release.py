"""Locate release and the final sustained sub-millimetre interval, never the first zero crossing."""

from pathlib import Path
import sys, shutil, csv, io
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
examples = R / "Docs/Examples"
assert 'id="toRelease"' in site.read_text(), "No direct view of the release and rebound"
checks = 0
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1270, "height": 920}, offline=True, has_touch=True)
    err = []
    p.on("pageerror", lambda e: err.append(str(e)))
    p.on("request", lambda r: err.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")
    out = R / "Saved/Lab/GuideQA"
    out.mkdir(parents=True, exist_ok=True)
    release = p.locator("#toRelease")
    quiet = p.locator("#toQuiet")
    bar = p.locator("#rebound")

    def events(data):
        groups = []
        for k, r in enumerate(data):
            if r["tool"] == "none":
                continue
            if k == 0 or data[k - 1]["contact_id"] != r["contact_id"]:
                groups.append([])
            groups[-1].append(k)
        return groups

    for view, stem in (
        ("reset", "Contact"),
        ("showDepth", "DepthSide"),
        ("showRepeat", "Repeat"),
        ("", "Impulses"),
        ("", "Depth"),
        ("", "GripRepeat"),
        ("", "Live"),
    ):
        f = examples / (stem + ".csv")
        seq = list(csv.DictReader(f.open()))
        if view:
            p.locator("#" + view).click()
        else:
            p.locator("#file").set_input_files(str(f))
            expect(p.locator("#recordName")).to_have_text(f.name)
        for j, g in enumerate(events(seq)):
            p.locator("#events button").nth(j).click()
            start = next((k for k in g[1:] if seq[k - 1]["held"] == "1" and seq[k]["held"] == "0"), None)
            if start is None:
                expect(bar).to_be_hidden()
                continue
            expect(release).to_be_visible()
            p.locator("#replay").click()
            release.click()
            assert p.locator("#replay").get_attribute("aria-pressed") == "false"
            assert int(p.locator("#scrub").input_value()) == start
            expect(p.locator("#settings")).to_contain_text("Released")
            end = g[-1]
            after = next(
                (
                    k
                    for k in range(start, end + 1)
                    if all(float(seq[n]["distance_cm"]) < 0.1 for n in range(k, end + 1))
                ),
                None,
            )
            if end + 1 >= len(seq) or seq[end + 1]["tool"] != "none" or after is None or end - after + 1 < 12:
                expect(quiet).to_be_hidden()
                continue
            elapsed = round(1000 * (float(seq[after]["seconds"]) - float(seq[start]["seconds"])))
            expect(quiet).to_be_visible()
            expect(quiet).to_contain_text(f"{elapsed} ms")
            quiet.click()
            assert int(p.locator("#scrub").input_value()) == after
            assert abs(float(p.locator("#current").inner_text().split()[0])) <= 1.01
            assert p.locator("#sampleShot").is_visible() == bool(view)
            checks += 1
        p.locator("#whole").click()
        expect(bar).to_be_hidden()
    assert checks >= 8
    p.locator("#showRepeat").click()
    p.locator("#events button").nth(1).click()
    expect(p.locator("#plotGuide")).to_contain_text("orange curve")
    p.locator("#channel").select_option("abdomen_z_mm")
    expect(bar).to_be_hidden()
    expect(p.locator("#plotGuide")).to_contain_text("regional offset")
    p.locator("#channel").select_option("distance_cm")
    expect(bar).to_be_visible()
    expect(p.locator("#plotGuide")).to_contain_text("total local travel")
    expect(p.locator("#plotGuide")).not_to_contain_text("orange curve")
    widths = (320, 390, 686, 811, 961, 1280)
    for width in widths:
        p.set_viewport_size({"width": width, "height": 935})
        release.tap()
        quiet.tap()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
        for target in (release, quiet):
            b = target.bounding_box()
            assert b["height"] >= 42 and b["x"] >= -1 and b["x"] + b["width"] <= width + 1, (b, width)
        if width in (320, 1280):
            p.screenshot(path=str(out / f"release{width}.png"), full_page=True)
    # Truncate genuine recordings before and after the button is released, or remove the optional hold marker.
    data = (examples / "DepthSide.csv").read_text().splitlines()
    seq = list(csv.DictReader(data))
    (g,) = events(seq)
    start = next(k for k in g if seq[k]["held"] == "0")

    def send(label, lines):
        p.locator("#file").set_input_files(
            {"name": label + ".csv", "mimeType": "text/csv", "buffer": "\n".join(lines).encode()}
        )
        expect(p.locator("#recordName")).to_have_text(label + ".csv")
        expect(p.locator("#warn")).to_be_empty()

    send("holding", data[: start + 1])
    expect(bar).to_be_hidden()
    send("partial", data[: g[-1] + 1])
    expect(release).to_be_visible()
    expect(quiet).to_be_hidden()
    send("no-start", [data[0], *data[start + 1 :]])
    expect(bar).to_be_hidden()
    col = data[0].split(",").index("held")
    send("old", [",".join(c for k, c in enumerate(l.split(",")) if k != col) for l in data])
    expect(bar).to_be_hidden()
    assert not err, err
    browser.close()
print(
    "PASS: release and sustained return below 1 mm,",
    checks,
    "complete contacts; no estimate on interrupted or partial traces",
)

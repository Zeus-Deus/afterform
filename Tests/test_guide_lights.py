"""Check that new controls are actually explained and lighting metadata is visible on import."""

from pathlib import Path
import sys, shutil, csv
from playwright.sync_api import sync_playwright, expect

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
take = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Docs/Examples/Light.csv"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1270, "height": 920}, offline=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri())
    guide = p.locator("#guide")
    for key in [
        "F2",
        "F3",
        "F4",
        "F5",
        "F6",
        "Ctrl",
        "F8",
        "F9",
        "Enter",
        "7",
        "8",
        "--stills",
        "--measurements",
        "0.6.0",
    ]:
        assert key in guide.inner_text(), key
    p.locator("#inspectTab").click()
    p.locator("#file").set_input_files(str(take))
    expect(p.locator("#recordName")).to_have_text(take.name)
    trace = list(csv.DictReader(take.open()))
    assert len(trace) == 720
    for k in (64, 96, 175):
        idx = k * 4 + 3
        a = trace[idx]
        x = p.locator("#scrub")
        x.fill(str(idx))
        x.dispatch_event("input")
        summary = p.locator("#illumination").inner_text()
        print(summary)
        for val in (
            f"{float(a['light_yaw']):.0f}°",
            f"{float(a['key_gain']):.2f}×",
            "Lumen" if a["lumen"] == "1" else "HDR",
        ):
            assert val in summary, (val, summary)
        assert p.locator("#sampleShot").is_hidden()
    p.locator("#file").set_input_files(str(R / "Docs/Examples/LegacyMotion.csv"))
    expect(p.locator("#illumination")).to_be_hidden()
    assert not errors, errors
    browser.close()
print("PASS: offline launch, grip, lighting, still capture and legacy trace compatibility")

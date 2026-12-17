"""Compare travel and time to settle on both built-in and local gestures, hiding partial results."""

from pathlib import Path
import sys, csv, io, shutil
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Docs/Start.html"
assert "pairTiming" in site.read_text(), "No paired return times beside the peaks"
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(viewport={"width": 1360, "height": 910}, offline=True, has_touch=True)
    failures = []
    p.on("pageerror", lambda e: failures.append(str(e)))
    p.on("request", lambda r: failures.append(r.url) if r.url.startswith("http") else None)
    p.goto(site.as_uri() + "#inspect")
    p.locator("#showRepeat").click()
    b = p.locator("#events button")
    e = p.locator("#pairTiming")
    b.nth(1).click()
    expect(e).to_have_text("Below 1 mm: 175 ms first, 117 ms on repeat.")
    for w in [320, 360, 439, 812, 964, 1360]:
        p.set_viewport_size({"width": w, "height": 916})
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1") and e.evaluate(
            "el=>el.scrollWidth <= el.clientWidth+1"
        )
    b.nth(0).click()
    expect(e).to_be_hidden()
    f = root / "Docs/Examples/Live.csv"
    p.locator("#file").set_input_files(str(f))
    expect(p.locator("#recordName")).to_have_text("Live.csv")
    b.nth(1).click()
    rows = list(csv.DictReader(f.open()))

    def duration(cid):
        inds = [i for i, r in enumerate(rows) if r["contact_id"] == cid and r["held"] == "0"]
        last = max(i for i in inds if float(rows[i]["distance_cm"]) >= 0.1)
        return round(1000 * (last + 1 - inds[0]) / 120)

    first, second = [
        duration(q) for q in sorted({r["contact_id"] for r in rows if r["tool"] != "none"}, key=int)
    ]
    expect(e).to_have_text(f"Below 1 mm: {first} ms first, {second} ms on repeat.")
    p.screenshot(path=str(root / "Saved/Lab/GuideQA/pairTiming.png"), full_page=True)
    end = max(k for k, r in enumerate(rows) if r["tool"] != "none")
    trimmed = io.StringIO()
    writer = csv.DictWriter(trimmed, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows[: end + 1])
    p.locator("#file").set_input_files(
        dict(name="Interrupted.csv", mimeType="text/csv", buffer=trimmed.getvalue().encode())
    )
    expect(p.locator("#recordName")).to_have_text("Interrupted.csv")
    b.nth(1).click()
    expect(e).to_be_hidden()
    expect(p.locator("#retest")).to_contain_text("Partial repeat")
    assert not failures, failures
    browser.close()
print("PASS: paired timing and peak comparison, interrupted repeat withheld; no network")

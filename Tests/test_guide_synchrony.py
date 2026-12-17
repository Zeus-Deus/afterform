"""Both pictures and both measurements must refer to the SAME submitted game frame."""

import csv
from pathlib import Path
import shutil, sys
from playwright.sync_api import sync_playwright, expect

project = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else project / "Docs/Start.html"
out = project / "Saved/Lab/GuideQA"
out.mkdir(parents=True, exist_ok=True)
assert 'id="pairedView"' in site.read_text(), "No synchronized side-by-side replay"
rows = list(csv.DictReader((project / "Docs/Examples/Repeat.csv").open()))
ids = sorted({int(row["contact_id"]) for row in rows if row["tool"] != "none"})
starts, releases, peaks, returns = [], [], [], []
for cid in ids:
    group = [i for i, row in enumerate(rows) if int(row["contact_id"]) == cid]
    starts.append(group[0])
    releases.append(next(i for i in group if rows[i]["held"] == "0"))
    peaks.append(max(10 * float(rows[i]["distance_cm"]) for i in group))
    quiet = 1 + max(i for i in group if float(rows[i]["distance_cm"]) >= 0.1)
    returns.append(round((quiet - releases[-1]) * 1000 / 120))
assert (
    len(ids) == 2 and (starts[1] - starts[0]) % 4 == 0 and releases[0] - starts[0] == releases[1] - starts[1]
)

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"), headless=True, args=["--disable-gpu"]
    )
    page = browser.new_page(viewport={"width": 1360, "height": 910}, offline=True, has_touch=True)
    page.set_default_timeout(3700)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
    page.on("request", lambda r: errors.append(r.url[:66]) if r.url.startswith("http") else None)
    page.goto(site.as_uri() + "#inspect")
    el = lambda name: page.locator("#" + name)
    start, box, slider = el("pairOpen"), el("pairedView"), el("pairTime")
    expect(start).to_be_hidden()
    el("showDepth").click()
    expect(start).to_be_hidden()
    el("showRepeat").click()
    expect(start).to_be_visible()
    el("replay").click()
    start.click()
    expect(box).to_be_visible()
    expect(el("replay")).to_have_attribute("aria-pressed", "false")
    assert box.get_attribute("aria-labelledby") and box.evaluate('d=>d.matches(":modal")')

    def read_pair():
        pics = box.locator("img").evaluate_all(
            """async a=>Promise.all(a.map(async img=>{await img.decode();return [repeatFilm.indexOf(img.src),img.naturalWidth,img.alt]}))"""
        )
        assert len(pics) == 2 and all(t[0] >= 0 and t[1] >= 512 and len(t[2]) > 8 for t in pics)
        offsets = [4 * a[0] + 3 - s for a, s in zip(pics, starts)]
        assert offsets[0] == offsets[1], (pics, offsets)
        for k, card in enumerate(["firstRun", "nextRun"]):
            v = el(card).inner_text().lower()
            r = rows[pics[k][0] * 4 + 3]
            assert f"{peaks[k]:.1f} mm" in v and f"{returns[k]} ms" in v and "firmness" in v
            travel = float(r["distance_cm"]) * 10
            assert f"{travel:.1f} mm" == el(card).locator("output").inner_text(), (k, r["distance_cm"], v)
            bar = el(card).locator("meter")
            assert bar.count() == 1, "Add a common scale for current travel"
            assert abs(float(bar.get_attribute("value")) - travel) < 0.00001
            assert abs(float(bar.get_attribute("max")) - max(peaks)) < 0.00001
            assert "settled" in v and "stays below 1 mm" in el("pairHelp").inner_text()
        dt = offsets[0] - (releases[0] - starts[0])
        stamp = el("pairStamp").inner_text()
        assert f"{round(abs(dt) * 1000 / 120)} ms" in stamp and ("before" if dt < 0 else "after") in stamp, (
            dt,
            stamp,
        )
        return pics[0][0]

    el("pairContact").click()
    assert read_pair() == starts[0] // 4
    el("pairRelease").click()
    at = read_pair()
    assert at == releases[0] // 4
    page.keyboard.press("ArrowLeft")
    assert read_pair() == at - 1
    page.keyboard.press("ArrowRight")
    assert read_pair() == at
    slider.focus()
    page.keyboard.press("Home")
    first = read_pair()
    assert first < starts[0] // 4
    expect(el("pairPrev")).to_be_disabled()
    page.keyboard.press("End")
    last = read_pair()
    expect(el("pairNext")).to_be_disabled()
    assert last * 4 > releases[0] + returns[0] * 0.12 + 7
    for k in range(first, last + 1):
        slider.evaluate('(s,n)=>{s.value=n;s.dispatchEvent(new Event("input"))}', k - first)
        assert read_pair() == k
    # Use a locator rather than wait_for_function: the offline CSP forbids eval.
    import re

    el("pairPlay").click()
    expect(slider).to_have_value(re.compile(r"^(?:[2-9]|1[0-3])$"))
    el("pairPlay").click()
    paused = read_pair()
    page.wait_for_timeout(190)
    assert read_pair() == paused
    el("pairRelease").click()
    for w, h in [(1360, 910), (1280, 720), (920, 650), (670, 710), (390, 844), (320, 620), (844, 390)]:
        page.set_viewport_size({"width": w, "height": h})
        assert box.evaluate("e=>e.scrollWidth<=e.clientWidth+1") and page.evaluate(
            "document.documentElement.scrollWidth<=innerWidth+1"
        )
        assert box.evaluate(
            'e=>[...e.querySelectorAll("button")].every(b=>b.offsetHeight>=42&&b.scrollWidth<=b.clientWidth+1)'
        )
        if h >= 620:
            assert box.evaluate("e=>e.scrollHeight<=e.clientHeight+1"), (w, h)
        if w in (1360, 390, 320, 844):
            page.screenshot(path=str(out / f"Twin{w}.png"))
        el("pairPrev").tap()
        assert read_pair() == at - 1
        el("pairNext").tap()
        assert read_pair() == at
    el("pairPlay").click()
    page.keyboard.press("Escape")
    expect(box).to_be_hidden()
    expect(start).to_be_focused()
    expect(el("pairPlay")).to_have_attribute("aria-pressed", "false")
    page.set_viewport_size({"width": 1280, "height": 720})
    el("events").locator("button").first.click()
    start.click()
    expect(box).to_be_visible()
    el("pairClose").click()
    el("file").set_input_files(str(project / "Docs/Examples/Repeat.csv"))
    expect(el("recordName")).to_have_text("Repeat.csv")
    expect(start).to_be_hidden()
    expect(el("sampleShot")).to_be_hidden()
    el("reset").click()
    expect(start).to_be_hidden()
    assert not errors, errors
    browser.close()
print(
    f"PASS: {last - first + 1} aligned frame pairs, both exact measurements, keyboard, touch, replay, no fabricated imported frames"
)

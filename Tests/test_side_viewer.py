"""Exercise the portable inspection view offline, comparing every displayed frame to its original F9 PNG."""

import base64
import csv
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright, expect

project = Path(__file__).resolve().parents[1]
site, data = [Path(p).resolve() for p in sys.argv[1:3]]
assert site.is_file(), "No offline frame-by-frame side view"
assert site.stat().st_size < 16 * 1024**2
shots = json.loads((data / "Side.json").read_bytes())["stills"]
rows = list(csv.DictReader((data / "Trace.csv").open()))
release = next(i for i, t in enumerate(rows) if t["held"] == "0" and i > shots[0]["row"])
quiet = 1 + max(i for i, t in enumerate(rows) if i >= release and float(t["distance_cm"]) >= 0.1)
assert len(shots) == 25 and quiet > release
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True, executable_path=shutil.which("chromium"), args=["--disable-gpu"]
    )
    p = browser.new_page(
        viewport={"width": 1360, "height": 865}, offline=True, has_touch=True, accept_downloads=True
    )
    p.set_default_timeout(3900)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
    p.on("request", lambda r: errors.append(r.url[:70]) if r.url.startswith(("http:", "https:")) else None)
    p.goto(site.as_uri())
    el = lambda name: p.locator("#" + name)
    expect(el("scene")).to_be_visible()
    assert "recorded" in p.locator("body").inner_text().lower()
    assert f"{round(1000 * (quiet - release) / 120)} ms" in el("result").inner_text()
    assert el("scrub").get_attribute("max") == "24"
    assert el("scrub").input_value() == "0"
    frames = []
    for i, shot in enumerate(shots):
        if i:
            p.keyboard.press("ArrowRight")
        assert el("scrub").input_value() == str(i)
        line = rows[shot["row"]]
        distance = float(line["surface_mm"])
        fmt = "0.0" if abs(distance) < 0.05 else f"{distance:+.1f}"
        assert el("offset").inner_text().replace("−", "-").strip() == fmt
        assert el("grip").inner_text().lower() == ("held" if line["held"] == "1" else "released")
        time_ms = round(abs(shot["row"] - release) * 1000 / 120)
        assert f"{time_ms} ms" in el("clock").inner_text()
        assert ("before" if shot["row"] < release else "after") in el("clock").inner_text().lower()
        assert int(el("dot").get_attribute("data-row")) == shot["row"]
        coords = el("dot").evaluate('e=>[+e.getAttribute("cx"),+e.getAttribute("cy")]')
        assert abs(coords[0] - 1000 * i / 24) < 0.1 and abs(coords[1] - (110 - distance * 2.35)) < 0.1
        img = el("scene").evaluate("async e=>{await e.decode();return e.src}")
        assert img.startswith("data:image/webp;base64,")
        with (
            Image.open(data / f"Side-{i:02d}.png") as original,
            Image.open(io.BytesIO(base64.b64decode(img.split(",")[1]))) as actual,
        ):
            original = original.convert("RGB").crop((382, 62, 994, 674))
            assert (
                actual.size == (612, 612)
                and ImageChops.difference(original, actual.convert("RGB")).getbbox() is None
            )
        frames.append(img)
    assert len(set(frames)) >= 18
    for name, i in [("pull", 0), ("press", 12), ("bounce", 14), ("rest", 24)]:
        el(name).tap()
        assert el("scrub").input_value() == str(i) and el("scene").get_attribute("src") == frames[i]
    el("back").click()
    assert el("scrub").input_value() == "23"
    el("next").click()
    assert el("scrub").input_value() == "24"
    el("pull").click()
    box = el("scene").bounding_box()
    aim = (box["x"] + box["width"] * 0.25, box["y"] + box["height"] * 0.5)
    p.mouse.move(*aim)
    p.mouse.down()
    p.mouse.move(aim[0] + box["width"] * 0.50, aim[1], steps=12)
    p.mouse.up()
    assert el("scrub").input_value() == "12", "Moving across the picture does not scrub the frames"
    el("pull").click()
    clean = Image.open(io.BytesIO(el("screen").screenshot())).convert("RGB")
    el("outline").click()
    expect(el("edge")).to_be_visible()
    marked = Image.open(io.BytesIO(el("screen").screenshot())).convert("RGB")
    import numpy as np

    height, width = clean.height, clean.width
    delta = (np.array(marked).astype(int) - np.array(clean))[
        int(height * 0.36) : int(height * 0.55), int(width * 0.52) : int(width * 0.60)
    ]
    assert (delta.min(2) > 55).sum() > 25 and (delta.max(2) < -25).sum() > 25, (
        "Use a light dash and dark border for the reference edge"
    )
    el("outline").click()
    expect(el("edge")).to_be_hidden()
    el("detail").click()
    assert el("detail").get_attribute("aria-pressed") == "true"
    el("detail").click()
    el("speed").select_option("1")
    # Observe the real frame changes. A retrying locator can miss a whole 1/30 s frame.
    p.evaluate("""() => {
      const target = document.querySelector('#scrub');
      window.changes=[];
      const observer=new MutationObserver(() => window.changes.push([+target.value,performance.now()]));
      observer.observe(target,{attributes:true,attributeFilter:['aria-valuetext']});
    }""")
    el("play").click()
    expect(el("scrub")).to_have_value("24")
    expect(el("play")).to_have_attribute("aria-pressed", "false")
    changes = p.evaluate("window.changes")
    assert [r[0] for r in changes] == list(range(1, 25)), changes
    assert 530 < changes[-1][1] - changes[0][1] < 2100
    el("speed").select_option("0.1")
    el("play").click()
    expect(el("play")).to_have_attribute("aria-pressed", "true")
    expect(el("scrub")).not_to_have_value("0")
    el("play").click()
    slow = p.evaluate("window.changes.slice(24)")
    assert [r[0] for r in slow][:2] == [0, 1] and slow[1][1] - slow[0][1] > 270, slow
    assert el("play").get_attribute("aria-pressed") == "false"
    el("scrub").focus()
    p.keyboard.press("Home")
    p.keyboard.press("ArrowRight")
    assert el("scrub").input_value() == "1"
    p.keyboard.press("End")
    assert el("scrub").input_value() == "24"
    el("info").evaluate("e=>e.open=true")
    with p.expect_download() as grab:
        el("file").click()
    assert Path(grab.value.path()).read_bytes() == (data / "Trace.csv").read_bytes()
    el("info").evaluate("e=>e.open=false")
    for w, h in [(1360, 840), (1060, 730), (844, 900), (600, 880), (390, 844), (320, 725)]:
        p.set_viewport_size({"width": w, "height": h})
        el("press").tap()
        el("bounce").tap()
        el("pull").tap()
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1"), w
        assert p.evaluate(
            'Array.from(document.querySelectorAll("button, select")).every(b=>b.getBoundingClientRect().height >= 43 && b.scrollWidth <= b.clientWidth+1)'
        ), w
        el("graph").scroll_into_view_if_needed()
        rect = el("graph").bounding_box()
        p.mouse.click(rect["x"] + rect["width"] * 0.50, rect["y"] + rect["height"] * 0.5)
        assert el("scrub").input_value() == "12"
        if len(sys.argv) > 3:
            here = Path(sys.argv[3])
            here.mkdir(parents=True, exist_ok=True)
            if w in (1360, 844, 390, 320):
                p.evaluate("window.scrollTo(0,0)")
                p.screenshot(path=str(here / f"Grip-{w}.png"), full_page=True)
    assert not errors, errors
    browser.close()
print(
    "PASS: 25 lossless PNG crops and 25 exact offsets, trace, frame time, speed, keyboard, touch, 6 widths, no network"
)

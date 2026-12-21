"""Exercise the local experiment in an isolated Chromium profile. No remote browser or network."""

import argparse
import base64
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import socket
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--page", type=Path, required=True)
parser.add_argument("--proof", type=Path, help="Optional proof.json from test_ue.py --case both")
parser.add_argument("--shots", type=Path, required=True)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
if any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "NODE_OPTIONS")):
    parser.error("Unset all display variables and NODE_OPTIONS before testing")
assert {name for _, name in socket.if_nameindex()} == {"lo"}, "Use a network namespace"
assert args.page.is_file(), "Missing offline river bench"
text = args.page.read_text()
binary = base64.b64decode(re.search(r"const binary='([a-zA-Z0-9+/=]+)'", text)[1], validate=True)
assert binary == args.page.with_name("Harbour.wasm").read_bytes() and "WASI SDK 35.0" in text
args.shots.mkdir(mode=0o700)
expected = []
if args.proof:
    report = json.loads(args.proof.read_bytes())
    assert report["case"] == "both" and not report["install_only"]
    expected = report["runs"]["current"]["readings"]
    assert len(expected) == 10
faults = []


def state(p):
    return p.locator("body").evaluate("node=>({...node.dataset})")


def snap(p, name):
    f = args.shots / (name + ".png")
    p.screenshot(path=f, full_page=True)
    with Image.open(f) as im:
        assert im.width == p.viewport_size["width"] and im.height < 1720, (name, im.size)
    spill = p.evaluate("""() => [...document.querySelectorAll('button,input,output,canvas,svg')].filter(e => {
      let b=e.getBoundingClientRect();return b.width && (b.left< -1 || b.right>innerWidth+1);
    }).map(e=>e.id)""")
    assert not spill, spill
    assert p.evaluate("() => document.documentElement.scrollWidth <= innerWidth+1")
    assert p.locator("button").evaluate_all("es=>es.every(e=>e.hidden||e.getBoundingClientRect().height>=42)")


def map_image(p):
    im = Image.open(io.BytesIO(p.locator("#stream").screenshot())).convert("RGB")
    assert min(ImageStat.Stat(im).stddev) > 14
    return im


def track(p, touch):
    el = p.locator("#stream")
    el.scroll_into_view_if_needed()
    box = el.bounding_box()
    x, y = box["x"], box["y"] + box["height"] * 0.5
    width = box["width"]
    if touch:
        cdp = p.context.new_cdp_session(p)
        for i, t in enumerate((0.5, 0.61, 0.74, 0.83, 0.905)):
            cdp.send(
                "Input.dispatchTouchEvent",
                {
                    "type": "touchStart" if i == 0 else "touchMove",
                    "touchPoints": [{"x": x + width * t, "y": y}],
                },
            )
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        cdp.detach()
    else:
        p.mouse.move(x + width * 0.50, y)
        p.mouse.down()
        p.mouse.move(x + width * 0.91, y + 10, steps=8)
        p.mouse.up()
    expect(p.locator("body")).to_have_attribute("data-zone", "bank")
    expect(p.locator("#height")).to_be_disabled()
    assert float(state(p)["immersion"]) == float(state(p)["drag"]) == 0


def check_download(p):
    with p.expect_download(timeout=6000) as ev:
        p.locator("#save").click()
    doc = ev.value
    assert doc.suggested_filename == "Harbour.csv" and doc.failure() is None
    rows = list(csv.DictReader(doc.path().open(newline="")))
    assert [int(r["tick"]) for r in rows] == list(range(301))
    for i, row in enumerate(rows):
        assert all(math.isfinite(float(x)) for x in row.values())
        assert abs(float(row["time_s"]) - i / 60) < 0.000001
        if i:
            assert float(row["immersed"]) == (1 if i <= 120 else 0)
        wet = min(2, i / 60)
        dry = i / 60 - wet
        assert abs(float(row["cotton"]) - (1 - math.exp(-wet * 5.4)) * math.exp(-dry * 0.087)) < 2e-5
        assert abs(float(row["shell"]) - (1 - math.exp(-wet * 3.8)) * math.exp(-dry * 1.02)) < 2e-5
    for n, *values in expected:
        for name, value in zip(("cotton", "shell", "cotton_load", "shell_load"), values, strict=True):
            assert abs(float(rows[n][name]) - value) < 0.000002, (n, name)
    return hashlib.sha256(doc.path().read_bytes()).hexdigest()


with (
    sync_playwright() as pw,
    tempfile.TemporaryDirectory(prefix="Harbour bench ", dir=os.getenv("TMPDIR")) as td,
):
    dest = Path(td) / "A river by itself.html"
    shutil.copyfile(args.page, dest)
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"),
        headless=True,
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu"],
    )
    exports = set()
    for w, h in ((1360, 854), (735, 830), (390, 844), (330, 710)):
        touch = w <= 390
        page = browser.new_page(
            offline=True,
            viewport={"width": w, "height": h},
            has_touch=touch,
            reduced_motion="reduce",
            accept_downloads=True,
        )
        page.on("pageerror", lambda e: faults.append(str(e)[:200]))
        page.on("console", lambda m: faults.append(m.text[:240]) if m.type == "error" else None)
        page.on(
            "request", lambda r: faults.append(r.url[:75]) if r.url.startswith(("http:", "https:")) else None
        )
        page.set_default_timeout(10000)
        page.goto(dest.as_uri())
        body = page.locator("body")
        expect(body).to_have_attribute("data-ready", "yes")
        initial = state(page)
        assert initial["tick"] == "0" and initial["zone"] == "water" and initial["playing"] == "false"
        assert abs(float(initial["drag"]) - 8.3074) < 0.0001 and float(initial["immersion"]) == 0.5
        assert "8.31" in page.locator("#drag").inner_text()
        if w <= 390:
            assert page.locator("#shell").bounding_box()["y"] + 30 < h, "First view hides the second sample"
        snap(page, f"{w}-fresh")
        still = map_image(page)
        assert not ImageChops.difference(still, map_image(page)).getbbox()
        page.locator("#reverse").click()
        assert abs(float(state(page)["drag"]) + 8.3074) < 0.0001 and state(page)["tick"] == "0"
        assert "−8.31" in page.locator("#drag").inner_text()
        page.locator("#step").click()
        assert state(page)["tick"] == "1" and float(state(page)["cotton"]) > 0
        track(page, touch)
        assert ImageChops.difference(still, map_image(page)).getbbox()
        page.locator("#stream").focus()
        page.keyboard.press("Home")
        assert state(page)["zone"] == "bank" and float(state(page)["across"]) < 0
        page.keyboard.press("0")
        expect(body).to_have_attribute("data-across", "0")
        expect(page.locator("#height")).to_be_enabled()
        page.locator("#height").focus()
        page.keyboard.press("End")
        assert float(state(page)["immersion"]) == 0
        page.keyboard.press("Home")
        assert float(state(page)["immersion"]) == 1
        page.locator("#air").focus()
        page.keyboard.press("Home")
        assert float(state(page)["wind"]) == 0
        page.locator("#play").click()
        expect(body).to_have_attribute("data-tick", re.compile(r"^[1-9]\d+$"))
        page.keyboard.press("Escape")
        assert state(page)["playing"] == "false"
        paused = state(page)["tick"]
        page.locator("#step").click()
        assert int(state(page)["tick"]) == int(paused) + 1
        page.locator("#reset").click()
        assert state(page) == initial
        page.locator("#cycle").click()
        expect(body).to_have_attribute("data-playing", "true")
        expect(body).to_have_attribute("data-tick", "300", timeout=18000)
        end = state(page)
        assert end["playing"] == "false" and end["zone"] == "bank"
        assert abs(float(end["cotton"]) - 0.770268) < 2e-5 and abs(float(end["shell"]) - 0.046864) < 2e-5
        assert (
            page.locator("#cotton").inner_text() == "77.0%" and page.locator("#shell").inner_text() == "4.7%"
        )
        snap(page, f"{w}-dried")
        exports.add(check_download(page))
        page.locator("#step").click()
        expect(body).to_have_attribute("data-tick", "301")
        page.locator("#reset").click()
        assert state(page) == initial and not faults, faults
        print(
            "PASS",
            w,
            "touch" if touch else "pointer",
            "reverse, bank, immersion, step, reset, full 300-tick cycle, CSV",
            flush=True,
        )
        page.close()
    browser.close()
    assert len(exports) == 1 and not faults, (exports, faults)
    print("PASS exact offline file; no remote requests or page errors. CSV SHA-256", exports.pop())

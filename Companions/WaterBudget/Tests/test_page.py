"""A budget page must be honest about what ran, remain reversible, and work offline."""

import argparse
import csv
import hashlib
import html
import io
import json
import math
import os
import shutil
import socket
import statistics
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("page", type=Path)
parser.add_argument("web", type=Path)
parser.add_argument("out", type=Path)
args = parser.parse_args()
if (
    not __debug__
    or {n for _, n in socket.if_nameindex()} != {"lo"}
    or any(key in os.environ for key in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "NODE_OPTIONS"))
):
    parser.error("Use an isolated network namespace and a headless environment, with assertions enabled")
assert args.page.is_file(), "Missing offline budget comparison"
args.out.mkdir(mode=0o700)
standalone = args.out / "Water budget offline.html"
shutil.copyfile(args.page, standalone)
raw = standalone.read_bytes()
assert (args.web / "AfterformWater.mjs").read_bytes() in raw
assert html.escape((args.web / "WaterRuntime.txt").read_text(), quote=False).encode() in raw
assert b"connect-src 'none'" in raw
faults = []
summary = []


def img(chart):
    return Image.open(io.BytesIO(chart.screenshot())).convert("RGB")


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=shutil.which("chromium"),
        headless=True,
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu"],
    )
    for w, h in ((1330, 865), (708, 851), (390, 844), (320, 744)):
        touch = w <= 390
        page = browser.new_page(
            viewport={"width": w, "height": h}, has_touch=touch, offline=True, accept_downloads=True
        )
        page.on("pageerror", lambda e: faults.append(str(e)))
        page.on("console", lambda m: faults.append(m.text[:100]) if m.type == "error" else None)
        page.on(
            "request", lambda r: faults.append(r.url[:65]) if r.url.startswith(("http:", "https:")) else None
        )
        page.goto(standalone.resolve().as_uri())
        body = page.locator("body")
        expect(body).to_have_attribute("data-state", "ready")
        assert len(page.workers) == 0
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        run = page.locator("#run")
        save = page.locator("#save")
        expect(save).to_be_disabled()
        chart = page.locator("#trace")
        before = img(chart)
        if w in (1330, 390):
            page.screenshot(path=args.out / f"{w}-start.png", full_page=True)
        click = run.tap if touch else run.click
        click()
        expect(body).to_have_attribute("data-state", "running")
        click()
        expect(body).to_have_attribute("data-state", "cancelled")
        expect(save).to_be_disabled()
        assert body.get_attribute("data-choice") == ""
        click()
        expect(body).to_have_attribute("data-state", "done", timeout=90000)
        expect(save).to_be_enabled()
        assert not faults, faults
        expect(page.locator("#progress")).to_have_attribute("value", "180")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        after = img(chart)
        assert ImageChops.difference(before.resize(after.size), after).getbbox() is not None
        colors = after.getcolors(maxcolors=after.width * after.height)
        for rgb in [(0, 103, 92), (16, 98, 133), (164, 59, 20)]:
            assert (
                sum(n for n, c in colors if max(abs(x - y) for x, y in zip(c, rgb, strict=True)) < 22) > 8
            ), rgb
        assert "CSV" in save.inner_text() and save.is_visible(), "Missing visible CSV label"
        assert page.locator("[data-row]").count() == 3
        with page.expect_download() as info:
            if touch:
                save.tap()
            else:
                save.click()
        data = info.value.path().read_bytes()
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        assert len(rows) == 180
        values = {}
        traces = []
        for detail in ("low", "medium", "high"):
            group = [r for r in rows if r["detail"] == detail]
            assert [int(r["end_tick"]) for r in group] == list(range(128, 601, 8))
            ms = sorted(float(r["ms_per_step"]) for r in group)
            assert all(math.isfinite(x) and x > 0 for x in ms)
            values[detail] = ms[56]
            response = [
                [float(r[k]) for k in ("marker_m", "total_vertical_n", "sum_surface_m")] for r in group
            ]
            assert all(math.isfinite(x) for r in response for x in r)
            assert min(r[0] for r in response) < -0.06 and max(r[0] for r in response) > 0.06
            traces.append(response)
            line = page.locator(f'[data-row="{detail}"]')
            for k, expected in [("median", statistics.median(ms)), ("tail", ms[56]), ("max", ms[-1])]:
                assert abs(float(line.locator("." + k).inner_text()) - expected) <= 0.00501
        slider = page.locator("#budget")
        slider.focus()
        for key in ["Home", "End", "ArrowLeft", "Home", "ArrowRight"]:
            slider.press(key)
            limit = float(slider.input_value())
            choice = next((k for k in ("high", "medium", "low") if values[k] <= limit), "none")
            expect(body).to_have_attribute("data-choice", choice)
            if choice != "none":
                assert (
                    page.locator(".best .tail").inner_text() + " ms" in page.locator("#status").inner_text()
                )
                expect(page.locator(".best")).to_have_attribute("data-row", choice)
        page.locator("#reset").click()
        assert slider.input_value() == "2"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=args.out / f"{w}-result.png", full_page=True)
        report = dict(width=w, touch=touch, p95=values, response=traces, csv=hashlib.sha256(data).hexdigest())
        if summary:
            assert report["response"] == summary[0]["response"], "Control signals changed with viewport"
        summary.append(report)
        if w == 1330:
            (args.out / "Observed.csv").write_bytes(data)
            click()
            expect(save).to_be_disabled()
            page.keyboard.press("Escape")
            expect(body).to_have_attribute("data-state", "cancelled")
        print("PASS", w, "network-isolated workload, traces, buttons, slider, CSV, cancellation", flush=True)
        page.close()
    browser.close()
assert not faults, faults
(args.out / "Summary.json").write_text(json.dumps(summary, indent=2) + "\n")

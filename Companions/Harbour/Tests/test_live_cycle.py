"""SwiftShader and ordinary CPU paths must finish a five-second live run without a giant startup stall."""

import argparse
import csv
import os
import shutil
import socket
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("page", type=Path)
args = parser.parse_args()
if not __debug__ or {n for i, n in socket.if_nameindex()} != {"lo"}:
    parser.error("Assertions and isolated Linux networking required")
if any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY")):
    parser.error("Use isolated headless Chromium")
if not args.page.is_file():
    parser.error("Missing standalone page")

with sync_playwright() as pw:
    for path, opts in (
        ("SwiftShader", ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]),
        ("CPU", ["--disable-gpu"]),
    ):
        browser = pw.chromium.launch(
            headless=True,
            executable_path=shutil.which("chromium"),
            args=[
                "--disable-background-networking",
                "--disable-extensions",
                "--disable-dev-shm-usage",
                *opts,
            ],
        )
        try:
            page = browser.new_page(offline=True, viewport={"width": 1366, "height": 856})
            faults = []
            page.on("pageerror", lambda e, issues=faults: issues.append(str(e)[:160]))
            page.on(
                "request",
                lambda r, issues=faults: (
                    issues.append(r.url[:65]) if r.url.startswith(("http:", "https:")) else None
                ),
            )
            before = time.monotonic()
            page.goto(args.page.resolve().as_uri())
            body = page.locator("body")
            expect(body).to_have_attribute("data-ready", "yes")
            page.locator("#reverse").click(timeout=7000)
            assert float(body.get_attribute("data-drag")) < 0
            page.locator("#step").click(timeout=7000)
            expect(body).to_have_attribute("data-tick", "1")
            begin = time.monotonic()
            page.locator("#cycle").click(timeout=7000)
            expect(body).to_have_attribute("data-tick", "300", timeout=14000)
            end = time.monotonic()
            expect(body).to_have_attribute("data-playing", "false")
            assert not faults, faults
            assert begin - before < 8 and 4.8 < end - begin < 14, (path, begin - before, end - begin)
            with page.expect_download() as save:
                page.locator("#save").click()
            doc = save.value
            assert doc.suggested_filename == "Harbour.csv" and doc.failure() is None
            with doc.path().open(newline="") as csvfile:
                rows = list(csv.DictReader(csvfile))
            assert [int(r["tick"]) for r in rows] == list(range(301))
            assert abs(float(rows[-1]["cotton"]) - 0.770268) < 0.000002
            assert abs(float(rows[-1]["shell"]) - 0.046864) < 0.000002
            print(
                f"PASS {path} controls ready {begin - before:.2f} s, wet/dry run {end - begin:.2f} s; 300 steps"
            )
        finally:
            browser.close()

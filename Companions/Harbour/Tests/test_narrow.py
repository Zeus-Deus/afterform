"""A collapsed parent frame must not invalidate the next live exposure."""

import argparse
import os
import shutil
import socket
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("page", type=Path)
args = parser.parse_args()
if not __debug__ or {n for i, n in socket.if_nameindex()} != {"lo"}:
    parser.error("Assertions and isolated Linux networking required")
if any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY")):
    parser.error("Use isolated headless Chromium")
source = args.page.read_text(encoding="utf-8")
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=shutil.which("chromium"),
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu"],
    )
    try:
        page = browser.new_page(offline=True, viewport={"width": 1180, "height": 870})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:150]))
        page.on(
            "request", lambda r: errors.append(r.url[:80]) if r.url.startswith(("http:", "https:")) else None
        )
        # Give the embed a real file parent, just like a local game's fieldbook.
        with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as td:
            parent = Path(td) / "Local player.html"
            parent.write_text(
                '<!doctype html><meta charset="utf-8"><iframe id="demo" sandbox="allow-scripts allow-downloads" width="1060" height="724"></iframe>',
                encoding="utf-8",
            )
            page.goto(parent.as_uri())
        box = page.locator("#demo")
        box.evaluate("(e,src)=>{ e.srcdoc=src; }", source)
        fr = page.frame_locator("#demo")
        body = fr.locator("body")
        expect(body).to_have_attribute("data-ready", "yes")
        fr.locator("#step").click()
        expect(body).to_have_attribute("data-tick", "1")
        for width in [32, 1, 0, 40, 390, 1060]:
            box.evaluate("(e,w)=>e.style.width=w+'px'", width)
            # Measure two painted frames, not a synchronous width setter.
            measured = body.evaluate(
                """async e=>{await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                    return [innerWidth,document.querySelector('#stream').getBoundingClientRect().width];}"""
            )
            assert measured[0] == width and not errors, (width, measured, errors)
            expect(body).to_have_attribute("data-tick", "1")
        stream = fr.locator("#stream")
        assert stream.evaluate(
            "e=>e.width>350 && e.height>180 && e.getContext('2d').getImageData(20,20,1,1).data[3]===255"
        )
        fr.locator("#step").click()
        expect(body).to_have_attribute("data-tick", "2")
        assert not errors, errors
        print("PASS collapsed iframe, restored river pixels, same paused sample and one next tick")
    finally:
        browser.close()

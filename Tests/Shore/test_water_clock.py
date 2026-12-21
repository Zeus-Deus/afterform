"""Deliver controlled rAF timestamps to both real offline clients. No wall-clock speed assumptions."""

import argparse
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", type=Path)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
# Test only the interactive sample clocks. Never replace the simulation or inject an expected result.
DRIVER = """let callbacks = [];
window.requestAnimationFrame = fn => callbacks.push(fn);
window.frameAt = stamp => {
    const queue=callbacks; callbacks=[];
    for (const fn of queue) fn(stamp);
    const d=document.body.dataset;
    return Number(d.t ?? d.step);
};"""
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        headless=True,
        executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu", "--no-first-run"],
    )
    failures = []
    errors = []
    for client in ("Ballast", "Station"):
        page = browser.new_page(offline=True, reduced_motion="reduce", viewport={"width": 460, "height": 700})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text[:90]) if m.type == "error" else None)
        page.on(
            "request",
            lambda r: errors.append("remote request") if r.url.startswith(("https:", "http:")) else None,
        )
        page.add_init_script(DRIVER)
        page.goto((args.root / (client + ".html")).resolve().as_uri() + "#canvas")
        page.wait_for_selector("body[data-t],body[data-step]", state="attached", timeout=8000)
        for fps, start in ((30, 6766.766666666666), (60, 0), (24, 12850.1), (120, 1250.3)):
            marks = page.evaluate(
                """([rate,origin])=>{
                const toggle=()=>document.getElementById('play').click();
                const d=document.body.dataset,before=Number(d.t ?? d.step);
                const prior=d.playing;
                toggle(); const first=frameAt(origin),playing=d.playing,ticks=[];
                for(let i=1;i<=24;i++)ticks.push(frameAt(origin+1000*i/rate)-first);
                const late=origin+24000/rate+5500;
                const cap=frameAt(late),same=frameAt(late);
                toggle(); const paused=frameAt(late+9999);
                return [ticks,cap-first-ticks.at(-1),same-cap,paused-cap,before,first,paused,
                        prior,playing,d.playing];
            }""",
                [fps, start],
            )
            assert not errors, errors[:2]
            ticks, limited, same, paused, before, first, final, *states = marks
            assert states == ["false", "true", "false"], (client, fps, states)
            assert first == before, (client, fps, "step on resume", before, first)
            assert final == before + 24 * 60 // fps + 6, (client, fps, "wrong final tick", before, final)
            expected = [i * 60 // fps for i in range(1, 25)]
            if ticks != expected or (limited, same, paused) != (6, 0, 0):
                failures.append((client, fps, ticks[:9], expected[:9], limited, same, paused))
        page.close()
    browser.close()
    assert not failures, ("client clock drift after resume", failures)
print(
    "PASS: Ballast + Station at 24/30/60/120 Hz, exact resume, zero timestamp, repeated frames, cap and pause"
)

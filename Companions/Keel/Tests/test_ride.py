"""Drive the real offline tender, not a harness with a substitute update loop."""

import argparse
import os
import re
import shutil
import socket
import subprocess as sp
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("page", type=Path)
p.add_argument("evidence", type=Path)
p.add_argument("--gl", action="store_true")
a = p.parse_args()
if (
    not __debug__
    or {n for i, n in socket.if_nameindex()} != {"lo"}
    or any(k in os.environ for k in ("DISPLAY", "WAYLAND_DISPLAY", "NODE_OPTIONS", "XAUTHORITY"))
):
    p.error("Use isolated, offline Chromium with assertions enabled")
assert a.page.is_file(), "Missing self-contained ferry experiment"
source = a.page.resolve().read_text(encoding="utf-8")
assert "connect-src 'none'" in source
assert "WebAssembly.compile" in source and "function makeTender" in source
assert "script src=" not in source and "onload=" not in source
bundle = source.split('<script type="module">')[1].split("</script>")[0]
sp.run(["node", "--check", "--input-type=module"], input=bundle, text=True, check=True)
out = a.evidence.resolve()
out.mkdir(mode=0o700)
err = []


def press(page, name):
    page.locator("#" + name).click()


def touch(page, start, end):
    session = page.context.new_cdp_session(page)
    for i in range(10):
        x, y = [u + (v - u) * i / 9 for u, v in zip(start, end, strict=True)]
        session.send(
            "Input.dispatchTouchEvent",
            {"type": "touchMove" if i else "touchStart", "touchPoints": [{"x": x, "y": y, "id": 0}]},
        )
    session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    session.detach()


def read(page):
    return page.locator("body").evaluate("e=>({...e.dataset})")


def check(page, width):
    body = page.locator("body")
    expect(body).to_have_attribute("data-ready", "yes")
    expect(body).to_have_attribute("data-tick", "0")
    expect(body).to_have_attribute("data-running", "false")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    scene = page.locator("#scene")
    assert scene.evaluate("c=>c.width>=268 && c.height>=190")
    assert scene.evaluate("""c=>{const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
        let hi=0,lo=255;for(let i=0;i<a.length;i+=92){hi=Math.max(hi,a[i]);lo=Math.min(lo,a[i]);}return hi-lo>130}""")
    for name in [
        "play",
        "step",
        "reset",
        "left",
        "right",
        "middle",
        "rail",
        "basin",
        "swell",
        "off",
        "rings",
        "grid",
        "wash",
        "cargo",
    ]:
        loc = page.locator("#" + name)
        loc.scroll_into_view_if_needed()
        assert (
            loc.evaluate("""e=>{const b=e.getBoundingClientRect(), h=document.elementFromPoint(b.x+b.width*.5,b.y+b.height*.5);
        return b.x>=-1 && b.right<=innerWidth+1 && b.width>=40 && b.height>=40 && (e===h||e.contains(h));}""")
        ), (width, name)
    scene.scroll_into_view_if_needed()
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=out / f"{width}-basin.png", full_page=True)
    token = page.locator("#cargo")
    token.scroll_into_view_if_needed()
    box = token.bounding_box()
    assert box
    start = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    end = (start[0] + scene.bounding_box()["width"] * 0.45, start[1])
    if width < 600:
        touch(page, start, end)
    else:
        page.mouse.move(*start)
        page.mouse.down()
        page.mouse.move(*end, steps=9)
        page.mouse.up()
    v = read(page)
    assert float(v["goal"]) > 0.87 and float(v["offset"]) == 0 and v["tick"] == "0", v
    press(page, "step")
    expect(body).to_have_attribute("data-tick", "1")
    assert float(read(page)["offset"]) > 0
    press(page, "play")
    expect(body).to_have_attribute("data-running", "true")
    expect(body).to_have_attribute("data-tick", re.compile("^(?:9[0-9]|[1-9]\\d{2,})$"), timeout=20000)
    press(page, "play")
    v = read(page)
    assert (
        v["running"] == "false" and float(v["angle"]) > 0.075 and float(v["right"]) > float(v["left"]) + 500
    ), v
    page.screenshot(path=out / f"{width}-heel.png", full_page=True)
    now = v["tick"]
    press(page, "swell")
    assert read(page)["tick"] == now and read(page)["sea"] == "swell"
    press(page, "wash")
    assert read(page)["active"] == "true"
    press(page, "grid")
    assert read(page)["method"] == "rings"
    assert page.locator("#discard").is_visible()
    press(page, "keep")
    assert read(page)["active"] == "true"
    press(page, "grid")
    press(page, "discard")
    v = read(page)
    assert v["method"] == "grid" and v["active"] == "false" and v["tick"] == now
    press(page, "wash")
    press(page, "step")
    assert read(page)["active"] == "true"
    assert int(read(page)["tick"]) == int(now) + 1
    press(page, "clear")
    press(page, "off")
    assert read(page)["method"] == "off" and page.locator("#wash").is_disabled()
    press(page, "rings")
    press(page, "basin")
    press(page, "middle")
    assert float(read(page)["goal"]) == 0
    press(page, "left")
    assert float(read(page)["goal"]) < -0.85
    rail = page.locator("#rail")
    rail.focus()
    page.keyboard.press("End")
    assert float(read(page)["goal"]) == 1
    page.keyboard.press("ArrowLeft")
    assert float(read(page)["goal"]) < 1
    press(page, "reset")
    expect(body).to_have_attribute("data-tick", "0")
    assert float(read(page)["offset"]) == 0
    press(page, "swell")
    press(page, "play")
    expect(body).to_have_attribute("data-tick", re.compile("^[1-9]\\d+$"), timeout=10000)
    page.keyboard.press("Escape")
    expect(body).to_have_attribute("data-running", "false")
    assert read(page)["sea"] == "swell"
    page.screenshot(path=out / f"{width}-swell.png", full_page=True)
    before = read(page)
    raw = scene.evaluate("c=>c.toDataURL()")
    page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
    assert before == read(page) and raw == scene.evaluate("c=>c.toDataURL()")
    press(page, "step")
    assert raw != scene.evaluate("c=>c.toDataURL()")
    assert not err, err[:2]
    print(
        "PASS",
        width,
        "touch" if width < 600 else "pointer",
        "held while paused, loads, switch, source, step, reset, keyboard, pixels",
        flush=True,
    )


with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as where, sync_playwright() as pw:
    copy = Path(where) / "Ferry offline test.html"
    copy.write_bytes(a.page.read_bytes())
    browser = pw.chromium.launch(
        headless=True,
        executable_path=shutil.which("chromium"),
        args=[
            "--disable-background-networking",
            "--disable-extensions",
            *(
                ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
                if a.gl
                else ["--disable-gpu"]
            ),
        ],
    )
    try:
        for width, height in [(1366, 820), (900, 760), (707, 829), (390, 844), (320, 710)]:
            page = browser.new_page(
                viewport={"width": width, "height": height},
                offline=True,
                device_scale_factor=1,
                has_touch=width < 600,
                reduced_motion="reduce",
            )
            page.set_default_timeout(6000)
            page.on("pageerror", lambda e: err.append(str(e)[:160]))
            page.on("console", lambda m: err.append(m.text[:160]) if m.type == "error" else None)
            page.on(
                "request", lambda r: err.append(r.url[:65]) if r.url.startswith(("http:", "https:")) else None
            )
            page.goto(copy.as_uri())
            check(page, width)
            page.close()
    finally:
        browser.close()
assert not err, err

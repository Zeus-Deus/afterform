"""Exercise the independent JS caller with an offline browser, not a screenshot replay."""

import argparse
import io
import math
import os
import re
import shutil
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", type=Path)
parser.add_argument("--shots", type=Path)
a = parser.parse_args()
page = a.root / "Ballast.html"
if not __debug__:
    parser.error("Assertions must be enabled")
assert page.is_file(), "Missing game-owned Ballast example"
html = page.read_text()
module = (a.root / "AfterformWater.mjs").read_text()
assert module in html and "WebAssembly.compile" in module, "Not running the module delivered to the game"
assert html.count("WebAssembly.compile") == 1 and "@@GAME@@" not in html
errors = []
if a.shots:
    a.shots.mkdir(exist_ok=True, parents=True)


def check(p):
    v = p.evaluate("""() => ({...document.body.dataset,wide:document.documentElement.scrollWidth>innerWidth+1,
      clipped:[...document.querySelectorAll('button,input,output')].filter(el=>{let b=el.getBoundingClientRect();return b.left < -1 || b.right>innerWidth+1 || b.width<1;}).map(el=>el.id),
      tiny:[...document.querySelectorAll('button,input')].filter(el=>el.getBoundingClientRect().height<43).map(el=>el.id)})""")
    assert not v["wide"] and not v["clipped"] and not v["tiny"], v
    assert all(
        math.isfinite(float(v[key])) for key in ("t", "z", "immersed", "density", "fz", "bed", "height")
    )
    assert 0 <= float(v["immersed"]) <= 1 and not errors, (v, errors[:2])
    return v


def snap(p, name):
    if a.shots:
        p.screenshot(path=a.shots / (name + ".png"), full_page=True)
    im = Image.open(io.BytesIO(p.locator("#harbour").screenshot())).convert("RGB")
    assert all(hi - lo > 95 for lo, hi in im.getextrema()), "blank canvas"
    return im


def settle(p, threshold):
    expect(p.locator("body")).to_have_attribute("data-settled", "yes", timeout=17000)
    v = check(p)
    assert abs(float(v["immersed"]) - threshold) < 0.018, v
    return v


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
        headless=True,
        args=["--disable-background-networking", "--disable-extensions", "--disable-gpu", "--no-first-run"],
    )
    for tag, width, height in [
        ("wide", 1360, 820),
        ("phone", 385, 782),
        ("small", 320, 596),
        ("short", 914, 460),
        ("fractional", 621, 780),
    ]:
        p = browser.new_page(
            offline=True,
            has_touch=True,
            reduced_motion="reduce",
            viewport={"width": width, "height": height},
        )
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "request",
            lambda r: errors.append(r.url[:70]) if r.url.startswith(("http:", "https:")) else None,
        )
        p.on("console", lambda msg: errors.append(msg.text[:170]) if msg.type == "error" else None)
        p.goto(page.resolve().as_uri())
        expect(p.locator("body")).to_have_attribute("data-ready", "yes", timeout=9000)
        s = check(p)
        assert s["playing"] == "false" and int(s["t"]) == 0 and s["sea"] == "calm", s
        assert p.locator("#state").inner_text() == "PAUSED", "A frozen clock is not an external holding force"
        assert float(s["support"]) == 0
        first = snap(p, tag + "-opening")
        # Compare actual backing pixels. The compositor can rerasterize three edge
        # pixels of the separate HTML status dot when keyboard focus changes.
        canvas = p.locator("#harbour")
        baseline = canvas.evaluate("node=>node.toDataURL()")
        forces = p.locator("#forces")
        assert forces.count() == 1, "No visual comparison of gravity with the water load"
        forces.click()
        shown = check(p)
        assert shown["vectors"] == "true" and shown["t"] == s["t"] and shown["fz"] == s["fz"]
        assert abs(float(shown["weight"]) - float(s["mass"]) * 9.80665) < 1e-4
        overlay = snap(p, tag + "-loads")
        delta = ImageChops.difference(first, overlay)
        assert sum(count for count, value in delta.convert("L").getcolors() if value > 30) > 250
        p.keyboard.press("f")
        restored = snap(p, tag + "-without")
        assert baseline == canvas.evaluate("node=>node.toDataURL()"), (
            "overlay changed the paused illustration"
        )
        safe = (0, 0, first.width, int(first.height * 0.9))
        assert not ImageChops.difference(first, restored).crop(safe).getbbox()
        for mark in (0, 0.5, 1):
            yy = round(first.height * (0.459 + 0.363 * mark))
            ruler = (first.width - (53 if first.width < 570 else 78), yy - 8, first.width, yy + 8)
            assert not delta.crop(ruler).getbbox(), (tag, "force label obscures ruler", mark)
        assert check(p)["vectors"] == "false"
        p.locator("#advance").click()
        s = check(p)
        assert int(s["t"]) == 1 and s["playing"] == "false"
        p.keyboard.press("Space")
        assert int(check(p)["t"]) == 2
        assert p.locator("#grip").count() == 1, "No direct control of the floating body"
        grip = p.locator("#grip")
        grip.scroll_into_view_if_needed()
        g = grip.bounding_box()
        field = p.locator("#harbour").bounding_box()
        assert min(g["width"], g["height"]) >= 44
        cx = g["x"] + g["width"] / 2
        cy = g["y"] + g["height"] / 2
        if tag == "phone":
            cdp = p.context.new_cdp_session(p)

            def drag(phase, x, y, cdp=cdp):
                cdp.send(
                    "Input.dispatchTouchEvent",
                    {
                        "type": "touch" + phase,
                        "touchPoints": [] if phase in ("End", "Cancel") else [{"x": x, "y": y}],
                    },
                )

            drag("Start", cx, cy)
            drag("Move", cx, cy + 0.21 * field["height"])
            expect(p.locator("body")).to_have_attribute("data-grip", "true")
            drag("End", 0, 0)
        else:
            p.mouse.move(cx, cy)
            p.mouse.down()
            p.mouse.move(cx, cy + 0.21 * field["height"], steps=7)
            assert check(p)["grip"] == "true"
            p.mouse.up()
        held = check(p)
        assert (
            held["playing"] == "false"
            and held["grip"] == "false"
            and int(held["t"]) == 2
            and float(held["z"]) < -0.36
        ), held
        # No synthetic click, impact or integration during a drag on a paused study.
        assert held["impacts"] == "0" and float(held["immersed"]) > 0.98 and float(held["fz"]) > 300
        grip.focus()
        p.keyboard.press("Home")
        grounded = check(p)
        assert abs(float(grounded["z"]) - float(grounded["bed"]) - 0.21) < 0.001
        p.keyboard.press("End")
        assert float(check(p)["z"]) >= 0.53 and float(check(p)["fz"]) == 0
        assert p.evaluate("""() => {
          const box = document.querySelector('#grip').getBoundingClientRect();
          const hint = document.querySelector('.title p').getBoundingClientRect();
          return hint.right < box.left || hint.bottom < box.top || !hint.width;
        }"""), (tag, "dragged buoy blocks instructions")
        p.keyboard.press("ArrowDown")
        assert 0.44 < float(check(p)["z"]) < 0.53
        p.locator("#reset").click()
        expect(p.locator("body")).to_have_attribute("data-t", "0")
        if tag in ("small", "short", "fractional"):
            p.close()
            continue
        p.locator("#play").click()
        light = settle(p, 0.45)
        assert abs(float(light["fz"]) - float(light["mass"]) * 9.80665) < 4
        if tag in ("wide", "phone"):
            # Escape and native cancellation restore a paused body. A real release resumes.
            touch = tag == "phone"
            for finish in ("Cancel", "Escape", "End") if touch else ("Escape", "End"):
                g = grip.bounding_box()
                cx, cy = g["x"] + g["width"] / 2, g["y"] + g["height"] / 2
                if touch:
                    drag("Start", cx, cy)
                else:
                    p.mouse.move(cx, cy)
                    p.mouse.down()
                grab = check(p)
                assert grab["grip"] == "true" and grab["playing"] == "false", grab
                target = cy + 0.18 * field["height"]
                if touch:
                    drag("Move", cx, target)
                else:
                    p.mouse.move(cx, target)
                moved = check(p)
                assert moved["t"] == grab["t"] and float(moved["z"]) < -0.3, moved
                if finish == "Escape":
                    p.keyboard.press("Escape")
                if touch:
                    drag("Cancel" if finish == "Cancel" else "End", 0, 0)
                else:
                    p.mouse.up()
                released = check(p)
                assert released["grip"] == "false" and released["impacts"] == grab["impacts"]
                if finish != "End":
                    assert (
                        released["playing"] == "false"
                        and released["z"] == grab["z"]
                        and released["t"] == grab["t"]
                    ), (tag, finish, "drag failed to restore", released)
                    p.locator("#play").click()
                else:
                    assert released["playing"] == "true", released
                expect(p.locator("body")).not_to_have_attribute("data-t", grab["t"])
            light = settle(p, 0.45)
        reference = snap(p, tag + "-float")
        p.locator("#density").focus()
        p.keyboard.press("End")
        s = check(p)
        assert int(s["density"]) == 1250 and s["settled"] == "no"
        full = settle(p, 1)
        assert abs(float(full["z"]) - float(full["bed"]) - 0.21) < 0.008
        assert float(full["fz"]) < float(full["mass"]) * 9.80665
        sunk = snap(p, tag + "-sunk")
        p.keyboard.press("Escape")
        forces.click()
        bottom = check(p)
        assert bottom["t"] == check(p)["t"] and float(bottom["weight"]) > float(bottom["fz"]) + 90
        assert 90 < float(bottom["support"]) < 99
        assert abs(float(bottom["support"]) + float(bottom["fz"]) - float(bottom["weight"])) < 0.001
        assert "Bed" in p.locator("#motion").inner_text() and "95 N" in p.locator("#motion").inner_text()
        snap(p, tag + "-grounded")
        forces.click()
        p.locator("#play").click()
        # The buoy, not just a label, should have descended. Exclude the sun and scenery.
        region = (int(first.width * 0.42), 0, int(first.width * 0.65), first.height)
        mov = ImageChops.difference(sunk, reference).crop(region)
        assert max(hi for lo, hi in mov.getextrema()) > 60
        p.locator("#density").focus()
        p.keyboard.press("Home")
        s = settle(p, 0.2)
        assert float(s["z"]) > float(light["z"]) + 0.04 and float(s["support"]) == 0
        p.locator("#drop").tap()
        s = check(p)
        assert float(s["z"]) > 0.17 and s["settled"] == "no"
        expect(p.locator("body")).to_have_attribute("data-impacts", re.compile("^[1-9]"), timeout=8000)
        p.keyboard.press("Escape")
        s = check(p)
        assert s["playing"] == "false"
        im = snap(p, tag + "-held")
        assert not ImageChops.difference(im, snap(p, tag + "-held2")).getbbox()
        p.locator("#swell").click()
        expect(p.locator("body")).to_have_attribute("data-sea", "coast", timeout=5000)
        check(p)
        p.locator("#play").click()
        expect(p.locator("body")).to_have_attribute("data-t", re.compile("^[1-9]\\d{2,}$"), timeout=8000)
        p.keyboard.press("Escape")
        s = check(p)
        assert s["playing"] == "false" and s["sea"] == "coast"
        snap(p, tag + "-swell")
        p.locator("#reset").click()
        expect(p.locator("body")).to_have_attribute("data-sea", "calm")
        s = check(p)
        assert s["density"] == "450" and int(s["t"]) == 0 and s["impacts"] == "0" and not errors
        print(
            "PASS",
            tag,
            "float / bottom stop / resurfaced / drop / swell / reset",
            light["immersed"],
            full["z"],
            flush=True,
        )
        p.close()
    browser.close()
print(
    "PASS: offline Ballast, unmodified module, desktop + mobile layouts, private CPU plot and exact stepping"
)

"""Waterline input regression for Tests/Desktop.py's private display. No display discovery here."""

import csv, time, sys, subprocess
from pathlib import Path
from Xlib import X, XK
from Xlib.ext import xtest


def exercise(d, window, game, dest, w, h, snap, mouse, click, key, layout):
    measurements = dest / "instance/Saved/Measurements"

    def symbol(i):
        return XK.keysym_to_string(d.keycode_to_keysym(i, 0))

    assert [symbol(i) for i in [25, 38, 39, 40]] == list("zqsd" if layout == "be" else "wasd")
    assert game.poll() is None and window.get_attributes().map_state == X.IsViewable

    def tap(k):
        key(k, 0.095)
        time.sleep(0.115)

    def latest(label):
        n = len(list(measurements.glob("Waterline_*.csv")))
        tap("e")
        for _ in range(90):
            assert game.poll() is None, "game stopped during export"
            files = sorted(measurements.glob("Waterline_*.csv"))
            if len(files) > n and files[-1].stat().st_size > 330:
                break
            time.sleep(0.025)
        assert len(files) == n + 1, (label, "no new CSV", n, measurements)
        with files[-1].open() as f:
            rows = list(csv.DictReader(f))
            row = rows[-1]
        print(
            label,
            "rows",
            len(rows),
            "last",
            *(
                k + ":" + row[k]
                for k in ("mode", "quality", "closure", "closed", "driver", "lens", "athlete", "reference")
            ),
            flush=True,
        )
        return row

    def point(r, name):
        return float(r[name + "_x"]) * 1600 / w, float(r[name + "_y"]) * 900 / h

    def move(a, b, label, seconds=0.62, rest=0.3):
        print(label, "from", a, "to", b, flush=True)
        mouse(*a)
        time.sleep(0.12)
        xtest.fake_input(d, X.ButtonPress, 1)
        d.sync()
        time.sleep(0.12)
        for i in range(1, 25):
            mouse(*(x + (y - x) * i / 24 for x, y in zip(a, b)))
            time.sleep(seconds / 24)
        time.sleep(rest)
        snap(label + "Held")
        held = latest(label + "Held")
        xtest.fake_input(d, X.ButtonRelease, 1)
        d.sync()
        time.sleep(0.32)
        assert int(held["driver"]) > 0, label
        return held

    # Enter the new study from the existing editor/player, via the actual on-screen shortcut.
    click(259, 668)
    time.sleep(0.8)
    snap("Fit")
    z = latest("zip")
    assert z["closure"] == "0" and z["mode"] == "1"
    a, b = point(z, "latch"), point(z, "end")
    move(a, (b[0], b[1] + 35), "Open")
    z = latest("open")
    assert z["closed"] == "0"
    a, b = point(z, "latch"), point(z, "top")
    move(a, (b[0], b[1] - 62), "Close")
    z = latest("close")
    assert z["closed"] == "29"
    tap("k")
    time.sleep(0.91)
    tap("p")
    z = latest("tie")
    a = point(z, "cord_a")
    t = move(a, (a[0] + 185, a[1] - 69), "Untie")
    assert t["tail_side"] in ("0", "1") and t["closed"] == "0"
    # The free aglet can move more than its pick radius between exporting E and clicking.
    # Pause the lab clock to pick the *other* end; taking hold resumes live motion.
    other = "1" if t["tail_side"] == "0" else "0"
    time.sleep(0.65)
    tap("p")
    z = latest("freed")
    a = point(z, "cord_b" if other == "1" else "cord_a")
    t = move(a, (a[0] - 119, a[1] + 22), "LooseEnd")
    assert t["closed"] == "0" and t["tail_side"] == other and t["driver"] == "3"
    tap("p")
    z = latest("fabric")
    a = point(z, "patch")
    r = move(a, (a[0] + 93, a[1] - 54), "Fabric")
    assert r["driver"] == "1"
    tap("BackSpace")
    assert latest("repaired")["closed"] == "29"
    tap("u")
    time.sleep(0.38)
    z = latest("tear")
    a = point(z, "top")
    r = move(a, (a[0] + 102, a[1] + 11), "Tear", 0.52, 2.4)
    assert r["closed"] == "0"
    tap("F2")
    assert latest("low")["quality"] == "1"
    tap("F2")
    assert latest("balanced")["quality"] == "2"
    tap("BackSpace")
    assert latest("reset")["closed"] == "29"
    tap("c")
    time.sleep(0.35)
    assert latest("import")["closed"] == "19"
    tap("k")
    time.sleep(0.52)
    tap("p")
    z = latest("cape")
    a = point(z, "cord_b")
    r = move(a, (a[0] - 200, a[1] + 24), "Cape", 0.65, 0.42)
    assert r["driver"] == "3" and r["closed"] == "0"
    tap("BackSpace")
    assert latest("cape reset")["closed"] == "19"
    tap("c")
    tap("j")
    time.sleep(0.27)
    assert latest("back to vest")["closed"] == "29"
    click(93, 165)
    time.sleep(0.45)
    z = latest("exit")
    assert z["mode"] == "0"
    tap("p")
    z = latest("paused")
    tap("F5")
    r = latest("step")
    assert abs(float(r["time_s"]) - float(z["time_s"]) - 4 / 120) < 0.00001
    click(1515, 362)
    time.sleep(0.15)
    tap("p")
    time.sleep(0.43)
    r = latest("surface")
    assert r["lens"] == "6"
    snap("Surface")
    tap("b")
    r = latest("reference")
    assert r["reference"] == "1"
    tap("b")
    r = latest("live")
    assert r["reference"] == "0"
    tap("Tab")
    time.sleep(0.42)
    assert latest("Theo")["athlete"] == "1"
    time.sleep(0.15)
    tap("Tab")
    time.sleep(0.26)
    click(89, 208)
    time.sleep(0.54)
    snap("Hair")
    tap("g")
    time.sleep(0.65)
    snap("Guides")
    tap("g")
    assert latest("guides")["mode"] == "2"
    click(207, 208)
    time.sleep(0.36)
    tap("Return")
    time.sleep(1.05)
    snap("Pressure")
    assert latest("contact")["mode"] == "3"
    click(90, 248)
    time.sleep(0.38)
    assert latest("stride")["mode"] == "4"
    snap("Stride")
    tap("h")
    time.sleep(0.18)
    snap("Clean")
    tap("h")
    time.sleep(0.28)
    click(141, 620)
    time.sleep(0.45)
    snap("RestoredLab")
    subprocess.run(
        [sys.executable, str(Path(__file__).with_name("test_input_trace.py")), str(measurements)], check=True
    )
    tap("F10")
    time.sleep(0.4)
    assert latest("shortcuts")["mode"] == "1"
    tap("Escape")
    time.sleep(0.35)
    print(
        "PASS mouse/keyboard, zip both ways, loose cords, panel hold, progressive failure, repair, quality, clock, camera, guides and lab return",
        layout,
        flush=True,
    )

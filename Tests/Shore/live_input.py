"""One direct cord release and a separate hem pull. Only runs from Desktop.py's own Xvfb."""

import csv
import hashlib
import json
import os
import subprocess as sp
import time
from Xlib import X
from Xlib.ext import xtest
from PIL import Image


def record(d, win, game, dest, server, screen, launcher, mouse, key):
    g = win.get_geometry()
    w, h = g.width, g.height
    assert (w, h) == (1440, 810) and win.get_wm_name().startswith("Afterform")
    assert win.get_attributes().map_state == X.IsViewable
    assert server.poll() is None and server.args[1] == screen and "-auth" in server.args
    assert os.environ["DISPLAY"] == screen and os.environ["XAUTHORITY"] == str(dest / "local.auth")
    measurements = dest / "instance/Saved/Measurements"
    assert not list(measurements.glob("*.csv")) and not (dest / "window.mkv").exists()
    root = launcher.parent
    assets = [launcher]
    if launcher.name == "Play.sh":
        assets += [
            root / "Afterform.sh",
            root / "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
            *sorted((root / "Afterform/Content/Paks").glob("*")),
        ]
        assert len(assets) >= 6
    build = {}
    for path in assets:
        with path.open("rb") as f:
            build[str(path.relative_to(root))] = hashlib.file_digest(f, "sha256").hexdigest()

    def tap(k):
        key(k, 0.095)
        time.sleep(0.13)

    def export():
        n = len(list(measurements.glob("Waterline_*.csv")))
        tap("e")
        for _ in range(90):
            assert game.poll() is None
            files = sorted(measurements.glob("Waterline_*.csv"))
            if len(files) > n and files[-1].stat().st_size > 330:
                break
            time.sleep(0.025)
        assert len(files) == n + 1, "No new measurement"
        with files[-1].open() as f:
            return list(csv.DictReader(f))[-1]

    def point(row, name):
        return (float(row[name + "_x"]), float(row[name + "_y"]))

    tap("F10")
    time.sleep(0.6)
    tap("k")
    time.sleep(0.95)
    tap("p")
    row = export()
    assert row["closure"] == "1" and row["closed"] == "29"
    startpos = point(row, "cord_a")
    assert min(startpos) > 0
    mouse(1190, 713)
    time.sleep(0.17)
    clock = time.perf_counter
    events = []
    snaps = {}
    images = {}

    def cursor(x, y):
        mouse(1600 * x / w, 900 * y / h)

    def log(kind, label):
        stamp = clock() - start
        pos = win.query_pointer()
        events.append({"t": stamp, "kind": kind, "label": label, "x": pos.win_x, "y": pos.win_y})

    def still(label):
        a = clock()
        image = win.get_image(0, 0, w, h, X.ZPixmap, 0xFFFFFFFF)
        b = clock()
        assert len(image.data) == w * h * 4 and b - a < 0.125
        snaps[label] = 0.5 * (a + b) - start
        images[label] = image.data

    def until(t):
        remaining = start + t - clock()
        if remaining > 0:
            time.sleep(remaining)
        assert clock() - start - t < 0.105, "Input missed its deadline: retake"

    def button(down, label):
        xtest.fake_input(d, X.ButtonPress if down else X.ButtonRelease, 1)
        d.sync()
        log("down" if down else "up", label)

    def drag(a, b, label, duration):
        pos = win.query_pointer()
        x, y = pos.win_x, pos.win_y
        t = clock() - start
        for i in range(1, 23):
            until(t + 0.47 * i / 22)
            u = i / 22
            u = u * u * (3 - 2 * u)
            cursor(x + u * (a[0] - x), y + u * (a[1] - y))
            log("move", label)
        until(t + 0.68)
        still(label + "Start")
        until(t + 0.84)
        button(True, label)
        for i in range(1, 57):
            until(t + 1 + duration * i / 56)
            u = i / 56
            u = u * u * (3 - 2 * u)
            cursor(a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1]))
            log("move", label)
            if i == 32:
                still(label + "Mid")
        until(t + 1.32 + duration)
        still(label + "Hold")
        until(t + 1.55 + duration)
        button(False, label)
        until(t + 2.06 + duration)
        still(label + "Free")

    with (dest / "capture.log").open("wb") as out:
        rec = sp.Popen(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "warning",
                "-nostats",
                "-n",
                "-f",
                "x11grab",
                "-draw_mouse",
                "1",
                "-framerate",
                "30",
                "-video_size",
                f"{w}x{h}",
                "-window_id",
                str(win.id),
                "-probesize",
                "64",
                "-i",
                screen,
                "-an",
                "-c:v",
                "libx264rgb",
                "-crf",
                "0",
                "-preset",
                "ultrafast",
                "-threads",
                "3",
                "-fps_mode",
                "cfr",
                str(dest / "window.mkv"),
            ],
            stdin=sp.PIPE,
            stdout=out,
            stderr=out,
        )
        start = clock()
        try:
            until(0.55)
            assert rec.poll() is None
            a = startpos
            drag(a, (a[0] + 174, a[1] - 66), "cord", 1.22)
            time.sleep(0.36)
            tap("p")
            row = export()
            assert row["closed"] == "0" and row["driver"] == "0"
            a = point(row, "patch")
            assert min(a) > 0
            drag(a, (a[0] + 106, a[1] - 74), "fabric", 1.11)
            time.sleep(0.85)
            still("settled")
            time.sleep(0.38)
        finally:
            if rec.poll() is None:
                rec.stdin.write(b"q\n")
                rec.stdin.flush()
                rec.wait(12)
        assert rec.returncode == 0
    row = export()
    assert row["driver"] == "0" and row["closed"] == "0"
    for label, raw in images.items():
        Image.frombytes("RGB", (w, h), raw, "raw", "BGRX").save(dest / (label + ".png"))
    (dest / "live.json").write_text(
        json.dumps({"size": [w, h], "events": events, "snaps": snaps, "build": build}, indent=2)
    )
    print(
        "PASS window capture, event times, held cord and separate fabric grab",
        len(snaps),
        "independent images",
    )
    tap("Escape")

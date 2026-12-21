"""A 15 s, normal-speed path through the shipped controls. Only use Desktop.py's private X server."""

import hashlib
import json
import math
import os
import subprocess as sp
import time

from PIL import Image
from Xlib import X
from Xlib.ext import xtest


def record(d, win, game, dest, server, screen, launcher, mouse, key):
    g = win.get_geometry()
    w, h = g.width, g.height
    assert (w, h) == (1440, 810) and win.get_wm_name().startswith("Afterform")
    assert win.get_attributes().map_state == X.IsViewable
    assert server.poll() is None and server.args[1] == screen and "-auth" in server.args
    assert os.environ["DISPLAY"] == screen and os.environ["XAUTHORITY"] == str(dest / "local.auth")
    assert launcher.name == "Play.sh" and not (dest / "window.mkv").exists()
    root = launcher.parent
    assets = [
        launcher,
        root / "Afterform.sh",
        root / "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
        *sorted((root / "Afterform/Content/Paks").glob("*")),
    ]
    build = {}
    for path in assets:
        with path.open("rb") as f:
            build[str(path.relative_to(root))] = hashlib.file_digest(f, "sha256").hexdigest()
    mouse(595, 456)
    key("F7", 0.14)
    time.sleep(1.7)
    clock = time.perf_counter
    images = {}
    marks = {}
    events = []

    def until(t):
        delay = start + t - clock()
        if delay > 0:
            time.sleep(delay)
        assert game.poll() is None and server.poll() is None and rec.poll() is None
        assert clock() - start - t < 0.105, "Input missed its deadline: retake"

    def log(kind, name):
        point = win.query_pointer()
        events.append(
            {"name": name, "t": clock() - start, "kind": kind, "x": point.win_x, "y": point.win_y}
        )

    def snap(t, name):
        until(t)
        a = clock()
        image = win.get_image(0, 0, w, h, X.ZPixmap, 0xFFFFFFFF)
        b = clock()
        assert len(image.data) == w * h * 4 and b - a < 0.125
        marks[name] = (a + b) * 0.5 - start
        images[name] = image.data

    def to(t, x, y, name, span=0.36):
        p = win.query_pointer()
        u = 1600 * p.win_x / w
        v = 900 * p.win_y / h
        for i in range(1, 19):
            until(t - span + span * i / 18)
            s = 0.5 - 0.5 * math.cos(math.pi * i / 18)
            mouse(u + (x - u) * s, v + (y - v) * s)
        log("move", name)

    def press(t, name, on):
        until(t)
        xtest.fake_input(d, X.ButtonPress if on else X.ButtonRelease, 1)
        d.sync()
        log("down" if on else "up", name)

    def click(t, x, y, name):
        to(t - 0.09, x, y, name)
        press(t, name, True)
        press(t + 0.1, name, False)

    def tap(t, k, name):
        until(t)
        log("key", name)
        key(k, 0.094)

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
                dest / "window.mkv",
            ],
            stdin=sp.PIPE,
            stdout=out,
            stderr=out,
        )
        start = clock()
        try:
            snap(0.59, "Coast")
            click(1.22, 295, 850, "Float")
            snap(1.9, "Float")
            click(2.42, 649, 541, "Splash")
            click(3.43, 363, 850, "Aerial")
            tap(3.93, "b", "Still")
            snap(4.38, "Aerial")
            to(4.96, 571, 504, "Trace")
            press(5.05, "Trace", True)
            for i in range(1, 51):
                until(5.05 + i * 0.029)
                s = i / 50
                mouse(571 + 460 * s, 504 - 150 * s + 53 * math.sin(2 * math.pi * s))
                if i % 5 == 0:
                    log("move", "Trace")
            press(6.56, "Trace", False)
            snap(6.68, "Painting")
            click(7.46, 499, 850, "Impact")
            tap(7.81, "r", "Reset")
            snap(8.15, "Impact")
            click(8.71, 800, 575, "Hit")
            snap(9.68, "After")
            click(10.47, 431, 850, "Drift")
            tap(10.78, "b", "Swell")
            tap(11.04, "m", "Empty")
            snap(11.55, "Drift")
            tap(11.98, "l", "Dawn")
            snap(12.54, "Dawn")
            tap(12.78, "h", "Clean")
            snap(13.71, "Clean")
            until(15.33)
        finally:
            if rec.poll() is None:
                rec.stdin.write(b"q\n")
                rec.stdin.flush()
                try:
                    rec.wait(15)
                except sp.TimeoutExpired:
                    rec.terminate()
                    rec.wait(5)
                    raise
        assert rec.returncode == 0
    for name, pixels in images.items():
        Image.frombytes("RGB", (w, h), pixels, "raw", "BGRX").save(dest / (name + ".png"))
    (dest / "route.json").write_text(
        json.dumps({"size": [w, h], "build": build, "events": events, "snaps": marks}, indent=2)
    )
    key("Escape", 0.14)
    time.sleep(0.63)
    print("Recorded Shoal:", len(marks), "window checks and", len(events), "input events", flush=True)

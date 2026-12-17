"""One host-clock input demonstration. Use only via the private-display harness in Desktop.py."""

import hashlib
import json
import os
import subprocess
import time

from Xlib import X, XK
from Xlib.ext import xtest


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def record(dest, launcher, xvfb, screen, window, connection, mouse, key, click, snap):
    # Never accept a display from the caller's environment in lieu of our own Xvfb.
    if xvfb.poll() is not None or xvfb.args[1] != screen or "-auth" not in xvfb.args:
        raise RuntimeError("Private Xvfb required")
    if str(dest / "local.auth") != os.environ.get("XAUTHORITY") or screen != os.environ.get("DISPLAY"):
        raise RuntimeError("Wrong display")
    g = window.get_geometry()
    if (g.width, g.height) != (1440, 810) or not window.get_wm_name().startswith("Afterform"):
        raise RuntimeError("No matching player window")
    source = dest / "Window.mkv"
    if source.exists() or list((dest / "instance/Saved/Measurements").glob("*.csv")):
        raise RuntimeError("Choose a new AF_QA name for a fresh recording")
    exe = launcher.parent
    assets = [
        exe / "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
        exe / "Afterform.sh",
        *sorted((exe / "Afterform/Content/Paks").glob("*")),
    ]
    build = {str(f.relative_to(exe)): digest(f) for f in assets}
    assert len(build) == 7

    def button(which, down):
        xtest.fake_input(connection, X.ButtonPress if down else X.ButtonRelease, which)
        connection.sync()

    def ctrl(down):
        code = connection.keysym_to_keycode(XK.string_to_keysym("Control_L"))
        xtest.fake_input(connection, X.KeyPress if down else X.KeyRelease, code)
        connection.sync()

    def wheel(which, steps):
        for _ in range(steps):
            button(which, True)
            button(which, False)
            time.sleep(0.095)
        time.sleep(0.32)

    def pan(a, b, y, steps, dt):
        for j in range(steps):
            u = (j + 1) / steps
            mouse(a + (b - a) * u * u * (3 - 2 * u), y)
            time.sleep(dt)

    # Unmodified portable application. No automated capture flags are used in this run.
    key("4")
    key("1")
    key("g")
    click(159, 505)
    mouse(1110, 386)
    time.sleep(0.8)
    marks, photos = [], {}

    def mark(name):
        marks.append((round(time.perf_counter() - start, 5), name))

    def still(name):
        photos[name] = round(time.perf_counter() - start, 5)
        snap(name)

    with (dest / "capture.log").open("wb") as log:
        rec = subprocess.Popen(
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
                "1440x810",
                "-window_id",
                str(window.id),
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
                str(source),
            ],
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=log,
        )
        start = time.perf_counter()
        try:
            mark("Grab")
            time.sleep(0.32)
            if rec.poll() is not None:
                raise RuntimeError("Recording did not start; see capture.log")
            pan(1110, 870, 386, 26, 0.017)
            time.sleep(0.39)
            still("Hover")
            button(1, True)
            time.sleep(0.31)
            mark("Focus")
            key("x", 0.13)
            time.sleep(0.83)
            still("Focus")
            mark("Pull")
            wheel(4, 4)
            still("BeforeTurn")
            time.sleep(0.28)
            mark("Orbit")
            button(3, True)
            time.sleep(0.13)
            pan(870, 628, 386, 34, 0.025)
            button(3, False)
            time.sleep(0.38)
            still("AfterTurn")
            mark("Press")
            wheel(5, 8)
            still("Pressed")
            time.sleep(0.21)
            mark("Clear view")
            ctrl(True)
            time.sleep(0.24)
            wheel(4, 8)
            still("Peak")
            mark("Pause")
            key("p", 0.16)
            time.sleep(0.33)
            button(1, False)
            mouse(1110, 345)
            time.sleep(0.51)
            still("Frozen")
            mark("Step")
            for i in range(9):
                key("F5", 0.105)
                time.sleep(0.34 if i < 3 else 0.067)
                if i in (0, 1, 8):
                    still("Step" + str(i + 1))
            time.sleep(0.28)
            ctrl(False)
            key("p", 0.14)
            time.sleep(0.41)
            mark("Firmness")
            # Keep the pointer over the slider on replay: it cannot supply the hit location.
            mouse(160, 505)
            time.sleep(0.16)
            button(1, True)
            time.sleep(0.11)
            pan(160, 288, 505, 25, 0.024)
            button(1, False)
            time.sleep(0.5)
            still("Firmer")
            mark("Repeat")
            key("Return", 0.12)
            duration = next(t for t, k in marks if k == "Pause") - photos["Hover"]
            time.sleep(2.07)
            still("Repeated")
            time.sleep(max(0.2, duration - 2.0))
            mark("Return")
            time.sleep(0.66)
            still("End")
            key("x", 0.14)
            time.sleep(0.92)
        finally:
            elapsed = time.perf_counter() - start
            if rec.poll() is None:
                try:
                    rec.communicate(input=b"q\n", timeout=12)
                except subprocess.TimeoutExpired:
                    rec.terminate()
                    rec.wait(timeout=8)
            if rec.returncode:
                raise RuntimeError("Window capture error: see capture.log")
    key("e", 0.13)
    time.sleep(0.51)
    info = dict(
        source="Private X11 application window",
        fps=30,
        elapsed=elapsed,
        build=build,
        markers=marks,
        photos=photos,
        capture=digest(source),
    )
    (dest / "Events.json").write_text(json.dumps(info, indent=2) + "\n")
    print("Recorded application output", len(photos), "window samples", round(elapsed, 3), "seconds")

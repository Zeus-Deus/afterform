"""Collect a clean, stepped grip from an installed player's normal input path, without capture flags."""

import csv
import json
import os
import shutil
import time
from Xlib import X, XK
from Xlib.ext import xtest
from LiveProof import digest


def record(dest, launcher, server, screen, window, connection, mouse, key, snap):
    if server.poll() is not None or server.args[1] != screen or "-auth" not in server.args:
        raise RuntimeError("Private Xvfb required")
    if str(dest / "local.auth") != os.getenv("XAUTHORITY") or screen != os.getenv("DISPLAY"):
        raise RuntimeError("Wrong display")
    g = window.get_geometry()
    if (g.width, g.height) != (1440, 810) or not window.get_wm_name().startswith("Afterform"):
        raise RuntimeError("No matching player window")
    origin = launcher.parent
    assets = [
        origin / "Afterform.sh",
        origin / "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
        *sorted((origin / "Afterform/Content/Paks").glob("*")),
    ]
    build = {str(f.relative_to(origin)): digest(f) for f in assets}
    assert len(build) == 7
    state = dest / "instance/Saved"
    exports = state / "Measurements"
    photos = state / "Stills"
    assert not list(exports.glob("*.csv")) and not list(photos.glob("*.png"))
    out = dest / "Study"
    out.mkdir()
    shots = []
    prior = b""

    def button(code, down):
        xtest.fake_input(connection, X.ButtonPress if down else X.ButtonRelease, code)
        connection.sync()

    def roll(button_id, count):
        for _ in range(count):
            button(button_id, True)
            button(button_id, False)
            time.sleep(0.102)

    def changed(directory, pattern, old):
        end = time.monotonic() + 4
        while time.monotonic() < end:
            items = set(directory.glob(pattern)) - old
            if len(items) == 1:
                file = items.pop()
                if file.stat().st_size > 0:
                    time.sleep(0.12)
                    return file
            time.sleep(0.05)
        raise RuntimeError("Missing unique output: " + pattern)

    def capture(index):
        nonlocal prior
        old_images, old_csvs = set(photos.glob("*.png")), set(exports.glob("*.csv"))
        key("F9", 0.13)
        photo = changed(photos, "*.png", old_images)
        key("e", 0.13)
        sample = changed(exports, "*.csv", old_csvs)
        data = sample.read_bytes()
        assert data.startswith(prior), "Previously exported measurements changed"
        rows = list(csv.DictReader(sample.open()))
        if shots:
            assert len(rows) - 1 == shots[-1]["row"] + 4, "One F5 step must be exactly four samples"
        dst = out / f"Side-{index:02d}.png"
        shutil.copyfile(photo, dst)
        assert digest(dst) == digest(photo)
        shots.append(dict(tick=4 * index, row=len(rows) - 1, image=digest(dst), export=digest(sample)))
        prior = data
        print("Step", index, "sample", len(rows) - 1, rows[-1]["held"], rows[-1]["surface_mm"], flush=True)

    key("4")
    key("1")
    key("g")
    mouse(870, 386)
    time.sleep(0.36)
    button(1, True)
    time.sleep(0.28)
    key("x", 0.17)
    time.sleep(0.87)
    roll(4, 5)
    time.sleep(0.41)
    button(3, True)
    time.sleep(0.16)
    for i in range(34):
        u = (i + 1) / 34
        mouse(870 - 244 * u * u * (3 - 2 * u), 386)
        time.sleep(0.027)
    button(3, False)
    time.sleep(0.82)
    key("p", 0.16)
    time.sleep(0.32)
    snap("Held")
    ctrl = connection.keysym_to_keycode(XK.string_to_keysym("Control_L"))
    xtest.fake_input(connection, X.KeyPress, ctrl)
    connection.sync()
    time.sleep(0.54)
    capture(0)
    # The wheel updates the request while paused; it cannot advance the solver.
    roll(5, 10)
    time.sleep(0.29)
    for i in range(1, 25):
        if i == 13:
            button(1, False)
            mouse(1110, 345)
            time.sleep(0.33)
        key("F5", 0.126)
        time.sleep(0.31)
        capture(i)
    xtest.fake_input(connection, X.KeyRelease, ctrl)
    connection.sync()
    time.sleep(0.25)
    snap("Settled")
    (out / "Trace.csv").write_bytes(prior)
    for file in assets:
        assert digest(file) == build[str(file.relative_to(origin))]
    report = dict(build=build, series=digest(out / "Trace.csv"), stills=shots)
    (out / "Side.json").write_text(json.dumps(report, indent=2) + "\n")

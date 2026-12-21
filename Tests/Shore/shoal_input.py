"""Private-window Shoal QA for either an Editor -game run or the unpacked Linux player."""

import os
import time

import numpy as np
from PIL import Image
from Xlib import X
from Xlib.ext import xtest


def water_ready(image):
    # A cold editor can present the default checkerboard with clickable controls
    # before the six material shaders complete. It is not a valid daylight reference.
    centre = image[210:621, 238:1199].astype(np.int16)
    return (np.ptp(centre, axis=2) < 9).mean() < 0.36 and (
        (centre[..., 2] - centre[..., 0]) > 31
    ).mean() > 0.18


def movement_lab_ready(image):
    # The Track room and coast are both blue. Detect the actual stacked controls
    # and rendered room instead of using the inverse of the cold-shader check.
    panel = image[35:630, 33:262].astype(np.int16)
    r, g, b = panel.transpose(2, 0, 1)
    mint = (g > 175) & (b > 145) & (g > r + 45)
    room = image[155:570, 284:1120]
    return (panel.max(2) < 72).mean() > 0.72 and mint.sum() > 400 and room.mean() > 59 and room.std() > 24


def warning_pixels(image):
    # The daylight sky above the cove contains no amber text. UE runtime warnings
    # can be visible in the actual window but excluded from a saved photo.
    r, g, b = image[:185].astype(np.int16).transpose(2, 0, 1)
    return int(((b < 60) & (g > 75) & (r > 105) & (r > g + 18) & (g > b + 76)).sum())


def trail(still, dragged):
    # Compare along the whole stroke, not just the bright spot under the cursor.
    y, x = np.mgrid[0:810, 0:1440]
    px, py = x - 0.9 * 640, y - 0.9 * 515
    along = (px * 21 - py * 9) / (0.9 * (21**2 + 9**2) * 18)
    width = np.abs(px * 9 + py * 21) / np.hypot(21, 9)
    moved = np.abs(dragged - still).mean(2) > 17
    bins = [moved[(width < 39) & (along >= i / 8) & (along < (i + 1) / 8)].mean() for i in range(8)]
    far = moved[(width > 95) & (width < 125) & (along > 0.3) & (along < 0.95)].mean()
    print("Stroke coverage", np.round(bins, 3), "outside", round(far, 3), flush=True)
    assert np.mean(bins[:4]) > 0.14 and np.mean(bins[4:]) > 0.26, "fading stroke lost its tail"
    assert max(bins) < 0.96 and far < 0.08, "wake obscures bed or changes the background"


def exercise(d, window, game, dest, server, screen, snap, mouse, click, key):
    g = window.get_geometry()
    assert (g.width, g.height) == (1440, 810) and window.get_attributes().map_state == X.IsViewable
    assert server.poll() is None and server.args[1] == screen and "-auth" in server.args
    assert os.environ["DISPLAY"] == screen and os.environ["XAUTHORITY"] == str(dest / "local.auth")
    stills = dest / "instance/Saved/Stills"
    assert not list(stills.glob("*.png")), "Requires a fresh profile"

    def press(k, margin=0.25):
        assert game.poll() is None and server.poll() is None
        key(k, 0.122)
        time.sleep(margin)

    def photo(label):
        assert game.poll() is None and server.poll() is None
        d.sync()
        return np.asarray(snap(label).convert("RGB")).astype("int16")

    def change(a, b):
        return float(np.abs(a[:690, 100:-100] - b[:690, 100:-100]).mean())

    def marker(a):
        r, g, b = a[107:654, 350:1080].transpose(2, 0, 1)
        return int(((r > 120) & (r > g * 1.6) & (g > b * 0.91) & (r > b * 1.8)).sum())

    def mint(a):
        r, g, b = a[731:779, 156:1283].transpose(2, 0, 1)
        return int(((r < 168) & (g > 180) & (b > 163) & (g > r + 55)).sum())

    def pointer(button, down):
        xtest.fake_input(d, X.ButtonPress if down else X.ButtonRelease, button)
        d.sync()

    mouse(595, 456)
    direct = os.getenv("AF_TEST") == "shoal_entry"
    if not direct:
        press("F7", 0.32)
    # Loading a cold shader map can keep the *previous* scene on screen. Reject
    # any checkerboard once the Shoal controls appear, never wait it out.
    for i in range(70):
        panel = photo("Opening")
        if mint(panel) > 495:
            assert water_ready(panel), "first visible Shoal frame used the default material"
            break
        time.sleep(0.16)
    else:
        raise AssertionError("water did not open")
    time.sleep(0.96)
    before = photo("Coast")
    assert mint(before) > 495, "No active Shoal camera button"
    assert water_ready(before), "default checkerboard or missing water shader"
    assert warning_pixels(before) < 70, "in-game warning over the coast"
    if os.getenv("AF_POINTER_TEST"):
        # Lab -> Shoal at 1440x810, coordinates below are the 1600x900 design units.
        # Use the same Impact camera, held calm sea and single step in all three pictures.
        assert not direct
        press("space")
        press("b")
        click(499, 850)
        press("r")
        mouse(800, 450)
        press("F5", .52)
        clean = photo("FocusClean")
        press("r")
        click(800, 810)  # readout inside the panel, not a button
        mouse(800, 450)
        press("F5", .52)
        block = photo("FocusReadout")
        press("r")
        click(800, 450)  # positive control through actual water
        press("F5", .52)
        disturbed = photo("FocusHit")
        strip = np.s_[712:741, 383:766]
        err, signal = (np.abs(view[strip] - clean[strip]).mean() for view in (block, disturbed))
        print("Held wake readout: panel vs open water", float(err), float(signal), flush=True)
        mouse(800, 450)
        pointer(1, True)
        try:
            time.sleep(.15)
            mouse(300, 850)  # over the Lab Exit control, but still physically held in Shoal
            time.sleep(.15)
            press("F7", .85)
            assert game.poll() is None, "held coast stroke clicked Exit on lab return"
            room = photo("FocusHeld")
            assert movement_lab_ready(room), "held coast stroke did not return to the lab"
        finally:
            pointer(1, False)
        assert signal > .42 and err < .27 * signal, "instrument readout passed click to water"
        # A new press after release must still work. Do not select Exit in this case.
        press("F7", .54)
        reopened = photo("FocusReopen")
        assert mint(reopened) > 495
        click(363, 850)
        fresh = photo("FocusAerial")
        # The Aerial pill is the third 63x37 control in design units; a global
        # count of mint pixels cannot tell a working click from the default Shore view.
        def aerial_pixels(image):
            r, g, b = image[749:777, 300:353].transpose(2, 0, 1)
            return int(((g > 180) & (b > 163) & (g > r + 55) & (r < 168)).sum())

        assert aerial_pixels(reopened) < 280 and aerial_pixels(fresh) > 925 and change(reopened, fresh) > 14, (
            "released paddle suppressed a subsequent camera press"
        )
        press("Escape", .55)
        assert movement_lab_ready(photo("FocusBack"))
        print("PASS panel hit shield, held-button transition and fresh controls", flush=True)
        return
    click(655, 850)  # Pause via the real strip.
    time.sleep(0.43)
    held = photo("Pause")
    time.sleep(0.5)
    second = photo("PauseAgain")
    print("pause comparisons", change(before, held), change(held, second), flush=True)
    assert change(held, second) < 1.9 and change(before, held) > 2.0
    # Change the renderer only, keeping the paused camera, clock and physical readout.
    for name in ("Low", "Medium", "High", "Linked"):
        press("o", 0.65)
        changed = photo("Optics" + name)
        clock_strip = np.s_[714:740, 386:761]
        assert np.abs(changed[clock_strip] - second[clock_strip]).mean() < 1.8, "clock changed with optics"
        assert (
            np.abs(changed[713:740, 1120:1260] - second[713:740, 1120:1260]).mean() > 1.0
            if name != "Linked"
            else change(changed, second) < 2.1
        )
        if name == "Low":
            assert change(changed, second) > 1.65, "low optics ignored"
    click(295, 850)  # Float
    time.sleep(0.36)
    close = photo("Float")
    assert marker(close) > 1400 and change(held, close) > 9.0, "Float camera not selected"
    press("p", 0.8)
    exported = list(stills.glob("Shoal-*.png"))
    assert len(exported) == 1, "No saved Shoal photo"
    raw = np.asarray(Image.open(exported[0]).convert("RGB")).astype("int16")
    assert raw.shape == close.shape and mint(raw) < 100 and change(close, raw) < 1.45
    press("l", 0.64)
    morning = photo("Dawn")
    press("l", 0.54)
    original = photo("Day")
    assert change(close, morning) > 12 and change(original, close) < 0.27 * change(close, morning)
    press("m", 0.45)
    clean = photo("NoFloat")
    assert marker(clean) < 0.2 * marker(close), "Float not removed"
    press("m", 0.45)
    restored = photo("Restored")
    assert marker(restored) > 1400
    click(363, 850)  # Aerial
    press("b")
    press("r", 0.35)
    still = photo("Calm")
    assert change(close, still) > 12
    # Same lens, same coast and a frame with no disturbance. TSR is not bit-exact even while paused.
    press("F5", 0.42)
    control = photo("NoImpact")
    press("r", 0.44)
    reference = photo("Rearmed")
    click(800, 450)
    press("F5", 0.33)
    splash = photo("Impact")
    response = np.abs(splash - reference).mean(2)
    drift = np.abs(control - still).mean(2)
    inside = response[353:457, 668:772]
    surround = response[135:261, 748:963]
    floor = drift[353:457, 668:772]
    outer = drift[135:261, 748:963]
    print(
        "single tick: centre, no-drop centre, control region, no-drop control",
        inside.mean(),
        floor.mean(),
        surround.mean(),
        outer.mean(),
        flush=True,
    )
    assert (inside > 30).sum() > 135 and inside.mean() > 3.5 * max(1.0, floor.mean(), surround.mean())
    assert surround.mean() < max(1.25, outer.mean() * 1.7 + 0.3) and np.quantile(surround, 0.995) < 29
    press("space")
    time.sleep(0.12)
    ring = photo("Rings")
    assert np.abs(ring - still).mean(2)[225:613, 500:1030].max() > 6
    mouse(640, 515)
    time.sleep(0.1)
    pointer(1, True)
    for i in range(19):
        mouse(640 + 21 * i, 515 - 9 * i)
        time.sleep(0.038)
    pointer(1, False)
    time.sleep(0.11)
    drag = photo("Dragged")
    trail(reference, drag)
    assert (np.abs(drag - ring).mean(2)[240:625, 445:1075] > 8).sum() > 450
    press("b")
    press("F2", 0.7)
    photo("High")
    press("F2", 0.6)
    photo("Low")
    press("F2", 0.6)
    photo("Medium")
    click(499, 850)
    time.sleep(0.46)
    detail = photo("Macro")
    press("Return", 0.1)
    photo("Crown")
    click(567, 850)
    time.sleep(0.35)
    wash = photo("Wash")
    assert change(wash, detail) > 9
    click(431, 850)
    time.sleep(0.42)
    drift = photo("Drift")
    press("h")
    no_ui = photo("Hide")
    assert mint(no_ui) < 108 and mint(drift) > 510
    press("h")
    press("space")
    mouse(773, 402)
    time.sleep(0.24)
    orig = photo("LookStart")
    pointer(3, True)
    for i in range(13):
        mouse(773 + 18 * i, 402 + 3 * i)
        time.sleep(0.036)
    pointer(3, False)
    time.sleep(0.34)
    pan = photo("Pan")
    assert change(pan, orig) > 4.5
    pointer(4, True)
    time.sleep(0.05)
    pointer(4, False)
    time.sleep(0.38)
    zoom = photo("Zoom")
    assert change(zoom, pan) > 1.5
    click(1344, 850)
    if direct:
        # The character lab is first requested *now*. Wait for its rendered room,
        # not merely the disappearance of a water control or an empty black frame.
        for _ in range(72):
            time.sleep(0.20)
            view = photo("FirstRoom")
            if change(view, zoom) > 20 and mint(view) < 108 and movement_lab_ready(view):
                break
        else:
            raise AssertionError("deferred lab did not appear on return")
        time.sleep(1.0)
    time.sleep(0.62)
    end = photo("Return")
    assert change(end, zoom) > 20
    press("F7", 0.51)
    again = photo("Reopen")
    assert mint(again) > 498
    press("Escape", 0.51)
    back = photo("Back")
    assert change(again, back) > 20 and movement_lab_ready(back)
    print(
        "PASS private Shoal UI: 6 cameras, two lights, mouse/drag, pause, clean saved still, marker reset, still water, step, three budgets, pan, zoom and lab recovery",
        flush=True,
    )

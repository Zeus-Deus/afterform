"""Exercise the coast -> studio guard without exhausting the device or editing live content."""

import configparser
import time
from pathlib import Path

import numpy as np
from shoal_input import movement_lab_ready, water_ready
from Xlib import X


def exercise(case, d, window, game, dest, server, screen, snap, key):
    import os

    assert case in ("light", "lite", "wait", "missing", "repair")
    assert server.poll() is None and server.args[1] == screen and "-auth" in server.args
    assert os.environ["DISPLAY"] == screen and os.environ["XAUTHORITY"] == str(dest / "local.auth")
    assert window.get_attributes().map_state == X.IsViewable
    assert not list(Path(dest).rglob("GameUserSettings.ini")), "room test needs a fresh profile"

    def frame(name):
        assert game.poll() is None and server.poll() is None
        d.sync()
        v = np.asarray(snap(name).convert("RGB")).astype(np.int16)
        assert v.shape == (810, 1440, 3)
        return v

    def green(region):
        r, g, b = region.transpose(2, 0, 1)
        return int(((g > 183) & (b > 150) & (g > r + 55) & (r < 163)).sum())

    assert water_ready(frame("BudgetCoast"))
    key("space", 0.14)
    time.sleep(0.52)
    held = frame("BudgetHeld")
    key("F7", 0.14)
    if case in ("wait", "missing", "repair"):
        time.sleep(2.4)
        for name in ("BudgetWait", "BudgetRetry"):
            view = frame(name)
            assert water_ready(view) and not movement_lab_ready(view), (
                "failed admission destroyed the coast"
            )
            assert np.abs(view[:665] - held[:665]).mean() < 2, "admission lost the held coast frame"
            assert green(view[713:747, 830:1270]) > 210, "no visible retry instructions"
            if name == "BudgetWait":
                key("F7", 0.13)
                time.sleep(0.46)
        # A successful exposure still needs feedback while the room control says Retry.
        shots = dest / "instance/Saved/Stills"
        assert not list(shots.glob("*.png"))
        key("p", 0.14)
        until = time.monotonic() + 3.2
        while time.monotonic() < until and not list(shots.glob("*.png")):
            time.sleep(0.04)
        time.sleep(0.26)
        message = frame("BudgetPhoto")
        assert len(list(shots.glob("*.png"))) == 1, "no saved photograph during hold"
        hints = np.s_[713:739, 832:1270]
        assert green(message[hints]) > 75 and np.abs(message[hints] - view[hints]).mean() > 2.4, (
            "photo feedback hidden by the hold message"
        )
        retry = np.s_[741:778, 1158:1261]
        assert np.abs(message[retry] - view[retry]).mean() < 2, "temporary note hid retry button"
        time.sleep(1.84)
        resumed = frame("BudgetReminder")
        assert np.abs(resumed[hints] - view[hints]).mean() < 1.5, "hold instructions lost after photo"
        print("PASS retained paused coast, retry, photo and reminder", case, flush=True)
        if case != "repair":
            return  # Desktop.py sends Escape to quit safely without requesting the lab.
        # Only the disposable project prepared by test_shoal_recovery.py can have this layout.
        copy = dest.parent / "Fixture/Afterform"
        marker = copy / "Content/Motion/Mira.afm"
        good = dest.parent / "held.afm"
        assert copy.resolve() == copy and copy.parent.parent.name.startswith("afterform-room-")
        assert marker.resolve() == marker and marker.read_bytes() == b"" and marker.stat().st_nlink == 1
        assert (
            good.resolve() == good
            and good.read_bytes()
            == (Path(__file__).resolve().parents[2] / "Content/Motion/Mira.afm").read_bytes()
        )
        good.replace(marker)
        key("F7", 0.14)
    for _ in range(60):
        time.sleep(0.20)
        if movement_lab_ready(frame("BudgetLoading")):
            break
    else:
        raise AssertionError("no room after light admission")
    time.sleep(1.0)
    room = frame("BudgetRoom")
    assert green(room[602:627, 1195:1295]) > 1300, "Track button absent"
    assert green(room[575:596, 1307:1404]) < 120, "Lumen selected on light return"
    print("PASS fitted room with probe lighting after direct start", flush=True)


def check_settings(case, dest):
    profiles = list((dest / "instance/Saved/Config").rglob("GameUserSettings.ini"))
    data = configparser.ConfigParser(strict=False)
    data.read(profiles)
    section = "Afterform.LabProfile"
    if case in ("wait", "missing"):
        assert not data.has_section(section), "uninitialized lab state was written"
    else:
        assert data.getboolean(section, "FibreDetail"), "fallback overwrote hair preference"
        assert data.getint(section, "LightingMask") == 1, "fallback overwrote lighting preference"
    print("PASS session-only room policy; no preference downgrade", flush=True)

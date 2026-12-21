"""Linux editor regression: isolate a broken lab asset without touching project content."""

import argparse
import json
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--editor", type=Path, required=True)
parser.add_argument("--timeout", type=int, default=90)
a = parser.parse_args()
assert a.editor.is_file() and a.editor.is_absolute()
assert (root / "Binaries/Linux/libUnrealEditor-Afterform.so").is_file(), "Build the editor target first"
asset = root / "Content/Motion/Mira.afm"
assert asset.is_file() and asset.stat().st_size > 8
original = asset.read_bytes()
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR"), prefix="afterform-missing-") as temp:
    data = Path(temp)
    empty = data / "empty"
    empty.touch()
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in {
            "DISPLAY",
            "WAYLAND_DISPLAY",
            "XAUTHORITY",
            "PYTHONPATH",
            "SDL_VIDEODRIVER",
            "SDL_VIDEO_DRIVER",
        }
    }
    for tag in ("Ocean", "Broken"):
        profile = data / tag
        profile.mkdir()
        log = profile / "player.log"
        # The input asset is invisible only inside this namespace. Do not copy, rename
        # or remove real project files. Each player receives an empty writable profile.
        command = [
            "bwrap",
            "--die-with-parent",
            "--unshare-all",
            "--ro-bind",
            "/",
            "/",
            # A broad bind alone would leave devices nodev. UE needs /dev/urandom on startup.
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--bind",
            str(data),
            str(data),
            "--setenv",
            "HOME",
            str(data),
            "--setenv",
            "TMPDIR",
            str(profile),
            "--ro-bind",
            str(empty),
            str(asset),
            "--",
            str(a.editor),
            str(root / "Afterform.uproject"),
            "/Game/Hall/L_Gallery",
            "-game",
            "-nullrhi",
            "-nosound",
            "-NoCrashReports",
            "-NoSplash",
            "-unattended",
            "-NoP4",
            "-noanalytics",
            "-NoZenAutoLaunch",
            "-ddc=(EnginePak=InstalledEnginePak,InstalledLocal)",
            "-stdout",
            "-FullStdOutLogOutput",
            "-UserDir=" + str(profile),
            "-AFTake=" + tag,
            "-AFFrames=4",
            "-AFWarm=3",
            "-AFPerf",
            "-AFRate=30",
        ]
        if tag == "Ocean":
            command.extend(["-AFShoal=0", "-AFQuality=1", "-AFNoFloat"])
        with log.open("wb") as stream:
            game = subprocess.Popen(
                command, env=env, start_new_session=True, stdout=stream, stderr=subprocess.STDOUT
            )
            deadline = time.monotonic() + a.timeout
            error_seen = None
            try:
                while game.poll() is None:
                    now = time.monotonic()
                    output = log.read_bytes()
                    if error_seen is None and b"AF Missing motion data or rig mismatch" in output:
                        error_seen = now
                    # UE can spend more than ten seconds draining outstanding mesh builds
                    # after a clean exit request. Require the request immediately; bound
                    # actual teardown separately by the overall subprocess deadline.
                    if error_seen is not None and now - error_seen > 3 and b"ReturnCode=1," not in output:
                        raise AssertionError("Capture failed to request exit after a missing motion asset")
                    if now >= deadline:
                        raise AssertionError(f"No timely exit from {tag} within {a.timeout} seconds")
                    try:
                        game.wait(timeout=0.25)
                    except subprocess.TimeoutExpired:
                        pass
            finally:
                if game.poll() is None:
                    os.killpg(game.pid, signal.SIGTERM)
                    try:
                        game.wait(timeout=6)
                    except subprocess.TimeoutExpired:
                        os.killpg(game.pid, signal.SIGKILL)
                        game.wait(timeout=6)
        text = log.read_text(errors="replace")
        assert asset.read_bytes() == original
        report = profile / "Saved/Takes" / tag / "report.json"
        problems = [
            line[:220]
            for line in text.splitlines()
            if "Ensure condition failed" in line
            or "Fatal error" in line
            or (": Error:" in line and "AF Missing motion data or rig mismatch" not in line)
        ]
        assert not problems, problems[:3]
        if tag == "Ocean":
            assert game.returncode == 0 and report.is_file(), (tag, game.returncode)
            info = json.loads(report.read_bytes())
            assert info["lab_assets"] == 0 and info["frames"] == 4 and info["ticks"] == 8
        else:
            assert "AF Missing motion data or rig mismatch" in text, (tag, game.returncode)
            assert "ReturnCode=1," in text.split("AF Missing motion data or rig mismatch", 1)[1]
            assert game.returncode == 1 and not report.exists(), (game.returncode, report.exists())
        print("PASS", tag, "exit", game.returncode, "report", report.is_file(), flush=True)

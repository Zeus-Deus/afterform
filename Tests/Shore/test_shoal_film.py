"""Exercise the installed player's film command without needing a GPU for argument checks."""

import argparse
import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--player", type=Path)
parser.add_argument("--take", type=Path)
a = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")
path = a.player / "Film.py" if a.player else root / "Tools/Water/film.py"
assert path.is_file(), "No portable Shoal film command"
loader = importlib.util.spec_from_file_location("film", path)
f = importlib.util.module_from_spec(loader)
loader.loader.exec_module(f)


def cli(*args, ok=True):
    p = subprocess.run(
        [sys.executable, "-IB", path, *map(str, args)],
        capture_output=True,
        text=True,
        timeout=12,
        check=False,
    )
    assert (p.returncode == 0) == ok and "Traceback" not in p.stderr, (args, p.stdout, p.stderr)
    return p.stdout if ok else p.stderr


with tempfile.TemporaryDirectory(prefix="film test ") as folder:
    base = Path(folder)
    for shot in ("dawn", "cove", "impact", "float", "wash", "overhead"):
        out = base / "unused path"
        cfg = json.loads(cli(shot, out, "--plan", "--seconds", 4, "--detail", "low", "--portrait"))
        assert cfg["fps"] == 30 and cfg["width"] == 1080 and cfg["height"] == 1920 and cfg["frames"] == 120
        flags = cfg["flags"]
        assert "-RenderOffScreen" in flags and "-AFQuality=1" in flags and "-AFClean" in flags
        assert ("-AFNoFloat" in flags) == (shot != "float") and ("-AFDawn" in flags) == (shot == "dawn")
        assert not out.exists() and not list(base.iterdir())
    for flag in (("--seconds", "0"), ("--seconds", "42"), ("--fps", "-1"), ("--detail", "turbo")):
        cli("dawn", out, "--plan", *flag, ok=False)
    # Camera and sun are independent. Changing light must not silently switch to Drift.
    for shot, view, light in (
        ("wash", "wash", "dawn"),
        ("dawn", "drift", "day"),
        ("float", "float", "dawn"),
    ):
        recipe = json.loads(cli(shot, out, "--plan", "--light", light, "--portrait"))
        assert recipe["view"] == view and recipe["light"] == light
        assert ("-AFDawn" in recipe["flags"]) == (light == "dawn")
        assert ("-AFNoFloat" in recipe["flags"]) == (shot != "float")
    cli("cove", out, "--plan", "--light", "night", ok=False)
    # --keep-frames should identify the exact, ordered lossless sources as well as
    # the MP4. Use this test file and the script as two different bytestrings.
    fixtures = base / "stride"
    fixtures.mkdir()
    png0 = fixtures / "frame00000.png"
    png1 = fixtures / "frame00001.png"
    png0.write_bytes(path.read_bytes())
    png1.write_bytes(Path(__file__).read_bytes())
    assert hasattr(f, "frame_digest"), "lossless sequence has no identity"
    tag = f.frame_digest(fixtures, 2)
    png0.write_bytes(Path(__file__).read_bytes())
    png1.write_bytes(path.read_bytes())
    assert f.frame_digest(fixtures, 2) != tag, "retimed sequence went unnoticed"
    png1.unlink()
    try:
        f.frame_digest(fixtures, 2)
    except (OSError, ValueError):
        pass
    else:
        raise AssertionError("missing frame not detected")
    assert "new" in cli("dawn", base, ok=False).lower()
    plan = json.loads(cli("impact", out, "--fps", 60, "--size", 720, "--seconds", 2, "--plan"))
    assert (
        plan["frames"] == 120 and plan["width"] == 1280 and plan["height"] == 720 and plan["view"] == "impact"
    )
    assert 20 <= plan["drop"] < 60 and "-AFCalm" in plan["flags"]
    mixed = json.loads(cli("impact", out, "--plan", "--detail", "high", "--optics", "low"))
    assert "-AFQuality=3" in mixed["flags"] and "-AFOptics=1" in mixed["flags"]
    assert mixed["optics"] == "low" and "-AFOptics=" not in " ".join(plan["flags"])
    assert plan["optics"] == "linked"
    for v in ("-AFTake=Shoal", "-AFFrames=120", "-AFRate=60", "-AFStartTick=0"):
        assert v in plan["flags"]
    if not a.player:
        assert "player" in cli("dawn", out, "--player", base, ok=False).lower()
        assert not out.exists()
        # Exercise the fallback shell launcher, which waits for rather than execs its child.
        # No GPU, cooked game or encoder needed; even a regression exits after three seconds.
        (base / "Afterform.sh").write_text("sleep 3 &\necho $! > child.pid\nwait\n")
        with (
            patch.object(f, "PLAYER_TIMEOUT", 0.5),
            patch.object(f, "identity", return_value={}),
            patch.object(f.shutil, "which", return_value=True),
            patch.object(f.subprocess, "check_output", return_value="libx264 "),
        ):
            binary = base / f.BINARY
            binary.parent.mkdir(parents=True)
            binary.touch()
            try:
                f.render(base, out, dict(plan, frames=1), False)
            except ValueError as exc:
                assert "timed out" in str(exc) and "player" in str(exc).lower(), exc
            else:
                raise AssertionError("stalled renderer did not time out")
        pid = int((base / "child.pid").read_text())
        time.sleep(0.1)  # Allow the orphaned sleep to exit even if init has not reaped it yet.
        with suppress(FileNotFoundError):
            state = Path(f"/proc/{pid}/stat").read_text().split()[2]
            assert state in ("X", "Z"), "launcher leaked its child"
        assert not out.exists() and not list(base.glob(".shoal-*")), "partial take left behind"
        print("PASS: stalled launcher and child stopped; no temporary or published take")
print("PASS: shot recipes, simulation flags, portrait, non-writing preview and output collision guard")


def probe(media):
    # Decode, don't trust the container's declared packet count or a rehashed manifest.
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-show_entries",
            (
                "stream=codec_name,avg_frame_rate,duration,nb_read_frames:format=duration:"
                "frame=width,height,pts_time"
            ),
            "-of",
            "json",
            media,
        ],
        capture_output=True,
        check=True,
    )
    assert not result.stderr, result.stderr
    return json.loads(result.stdout)


def check_images(media, cfg, count):
    frames = media["frames"]
    assert len(frames) == count, ("decoded frame count", len(frames), count)
    for i, frame in enumerate(frames):
        assert (frame["width"], frame["height"]) == (cfg["width"], cfg["height"]), ("frame size", i, frame)


if a.take:
    assert a.player
    dest = a.take
    record = json.loads((dest / "Take.json").read_text())
    cfg = record["plan"]
    assert record["build"] == f.identity(a.player.resolve())
    paths = ["Shoal.mp4", "Cover.png", "water.csv", "report.json"]
    for name in paths:
        assert record["files"][name] == hashlib.sha256((dest / name).read_bytes()).hexdigest()
    report = json.loads((dest / "report.json").read_text())
    rows = list(csv.DictReader((dest / "water.csv").read_text().splitlines()))
    assert len(rows) == report["frames"] == cfg["frames"]
    assert report["rate"] == cfg["fps"] and cfg["frames"] == cfg["fps"] * cfg["seconds"]
    assert report["ticks"] == int(rows[-1]["tick"]) == cfg["start"] + 60 * cfg["seconds"]
    assert report["view"] == cfg["view"] and report["light"] == cfg["light"] and report["lab_assets"] == 0
    assert report["quality"] == cfg["detail"] and report["optics"] == (
        cfg["detail"] if cfg["optics"] == "linked" else cfg["optics"]
    )
    assert report.get("film_views") == cfg["frames"], "incomplete film-view history"
    assert f"-AFWarm={report['warm']}" in cfg["flags"] and report["warm"] >= 32
    assert report["pass"] == report["deferred"] == 0
    assert report["uploads"] == int(rows[-1]["uploads"]) == cfg["frames"] + 1
    assert report["mirror"] == int(report["optics"] == "high")
    views = report["mirror_views"]
    assert type(views) is int and (
        report["uploads"] <= views <= report["uploads"] + 2 if report["mirror"] else views == 0
    ), ("mirror views vs uploads", views, report["uploads"])
    movie = probe(dest / "Shoal.mp4")
    check_images(movie, cfg, cfg["frames"])
    (video,) = movie["streams"]
    assert video["codec_name"] == "h264" and int(video["nb_read_frames"]) == cfg["frames"]
    assert video["avg_frame_rate"] == f"{cfg['fps']}/1", ("frame rate", video)
    for i, frame in enumerate(movie["frames"]):
        assert abs(float(frame["pts_time"]) - i / cfg["fps"]) < 0.001, ("presentation time", i, frame)
    for track in (video, movie["format"]):
        assert abs(float(track["duration"]) - cfg["seconds"]) < 0.001, ("duration", track)
    check_images(probe(dest / "Cover.png"), cfg, 1)
    expected = {*paths, "Take.json"}
    if "frames_sha256" in record:
        expected.add("Frames")
        assert record["frames_sha256"] == f.frame_digest(dest / "Frames", cfg["frames"])
        check_images(probe(dest / "Frames/frame%05d.png"), cfg, cfg["frames"])
        assert (dest / "Frames" / f"frame{record['cover']:05d}.png").read_bytes() == (
            dest / "Cover.png"
        ).read_bytes()
    assert expected == {p.name for p in dest.iterdir()}
    assert not list(dest.rglob("*.log")) and all(
        str(Path.home()) not in (dest / p).read_text() for p in ("Take.json", "report.json", "water.csv")
    )
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", dest / "Shoal.mp4", "-f", "null", "-"],
        check=True,
    )
    print("PASS: exact archived player, verified movie/frame counts, trace and clean take manifest")

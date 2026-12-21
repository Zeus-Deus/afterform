"""Render a silent, HUD-free Shoal take with the Linux player. Needs Python 3.11+, ffmpeg and ffprobe."""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import signal
import struct
import subprocess
import tempfile
from pathlib import Path

# Camera index, view label, start tick. All paths are game-owned; no downloaded footage or frame interpolation.
SHOTS = {
    "dawn": (3, "drift", 112),
    "cove": (3, "drift", 58),
    "impact": (4, "impact", 0),
    "float": (1, "float", 90),
    "wash": (5, "wash", 135),
    "overhead": (2, "aerial", 85),
}
DETAILS = ("low", "medium", "high")
BINARY = "Afterform/Binaries/Linux/Afterform-Linux-Shipping"
WARM_FRAMES = 96
PLAYER_TIMEOUT = 600  # Allow a cold Vulkan launch, simulation pre-roll and 96 warm-up frames.


def require(ok, message):
    if not ok:
        raise ValueError(message)


def plan(args):
    width, height = args.size * 16 // 9, args.size
    if args.portrait:
        width, height = height, width
    camera, view, start = SHOTS[args.shot]
    if args.start is not None:
        start = args.start
    frames = args.seconds * args.fps
    drop = args.fps * 2 // 3 if args.shot in ("impact", "overhead") else -1
    marker = args.shot == "float"
    light = args.light or ("dawn" if args.shot == "dawn" else "day")
    flags = [
        "-windowed",
        "-ForceRes",
        f"-ResX={width}",
        f"-ResY={height}",
        "-RenderOffScreen",
        "-NoSound",
        "-NoSplash",
        "-NoCrashReports",
        "-unattended",
        "-NoAnalytics",
        "-NoP4",
        "-AFClean",
        "-AFTake=Shoal",
        f"-AFShoal={camera}",
        f"-AFQuality={1 + DETAILS.index(args.detail)}",
        f"-AFFrames={frames}",
        f"-AFRate={args.fps}",
        f"-AFWarm={WARM_FRAMES}",
        f"-AFStartTick={start}",
        f"-AFDropFrame={drop}",
    ]
    if args.optics != "linked":
        flags.append(f"-AFOptics={1 + DETAILS.index(args.optics)}")
    if not marker:
        flags.append("-AFNoFloat")
    if light == "dawn":
        flags.append("-AFDawn")
    if args.shot == "impact":
        flags.append("-AFCalm")
    return {
        "shot": args.shot,
        "view": view,
        "light": light,
        "detail": args.detail,
        "optics": args.optics,
        "width": width,
        "height": height,
        "seconds": args.seconds,
        "fps": args.fps,
        "frames": frames,
        "drop": drop,
        "start": start,
        "marker": marker,
        "flags": flags,
    }


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def frame_digest(folder, count):
    """SHA-256 of ordered, fixed-size binary SHA-256 frame digests."""
    roll = hashlib.sha256()
    require(
        count > 0 and not folder.is_symlink() and len(list(folder.iterdir())) == count,
        "Incomplete or unexpected frame set",
    )
    for i in range(count):
        image = folder / f"frame{i:05d}.png"
        require(image.is_file() and not image.is_symlink(), "Missing or redirected frame")
        roll.update(bytes.fromhex(digest(image)))
    return roll.hexdigest()


def identity(game):
    files = [game / BINARY, game / "Afterform.sh"]
    if (game / "Play.sh").exists():
        files.append(game / "Play.sh")
    paks = game / "Afterform/Content/Paks"
    for suffix in ("pak", "ucas", "utoc"):
        require((paks / ("Afterform-Linux." + suffix)).is_file(), "Extract the complete Linux player first")
    files.extend(sorted(paks.glob("*")))
    require(all(p.is_file() and p.resolve() == p for p in files), "Missing or redirected player file")
    return {str(p.relative_to(game)): digest(p) for p in files}


def check_frames(folder, p):
    n = p["frames"]
    report = json.loads((folder / "report.json").read_bytes())
    expected = {
        "frames": n,
        "film_views": n,
        "warm": WARM_FRAMES,
        "ticks": p["start"] + 60 * p["seconds"],
        "rate": p["fps"],
        "start": p["start"],
        "view": p["view"],
        "impacts": int(p["drop"] >= 0),
        "marker": int(p["marker"]),
        "bed": "survey",
        "quality": p["detail"],
        "optics": p["detail"] if p["optics"] == "linked" else p["optics"],
        "linked": int(p["optics"] == "linked"),
        "deferred": 0,
        "mode": "still" if p["shot"] == "impact" else "swell",
        "light": p["light"],
        "lab_assets": 0,
        "spray": 1,
    }
    expected["pass"] = 0
    expected["mirror"] = int(expected["optics"] == "high")
    # Start uploads once, then every film frame advances at least one 60 Hz tick.
    # UpdateMirror refreshes on every upload; warm-up viewport changes can add views.
    uploads = report["uploads"]
    require(uploads == n + 1, "Unexpected water upload count")
    views = report.get("mirror_views")
    require(
        type(views) is int and (uploads <= views <= uploads + 2 if expected["mirror"] else views == 0),
        "Reflection capture missing, stale or unexpectedly enabled",
    )
    for k, value in expected.items():
        require(report.get(k) == value, "Unexpected shot parameter: " + k)
    rows = list(csv.DictReader((folder / "water.csv").read_text(encoding="utf-8-sig").splitlines()))
    require(len(rows) == n and len(list(folder.glob("frame*.png"))) == n, "Incomplete take")
    for i, row in enumerate(rows):
        tick = p["start"] + ((i + 1) * 60 + p["fps"] // 2) // p["fps"]
        require(
            int(row["frame"]) == i
            and int(row["tick"]) == tick
            and int(row["uploads"]) == i + 2
            and int(row["deferred"]) == 0
            and int(row["impact_count"]) == int(0 <= p["drop"] <= i)
            and all(math.isfinite(float(x)) for x in row.values()),
            "Invalid water trace at frame " + str(i),
        )
        image = folder / f"frame{i:05d}.png"
        with image.open("rb") as f:
            header = f.read(24)
        require(
            header[:8] == b"\x89PNG\r\n\x1a\n"
            and struct.unpack(">II", header[16:24]) == (p["width"], p["height"])
            and image.stat().st_size > 28000,
            "Invalid image " + str(i),
        )
    require(
        digest(folder / "frame00000.png") != digest(folder / f"frame{n - 1:05d}.png"), "No visible movement"
    )


def encode(folder, dest, p):
    rate = str(p["fps"])
    film = dest / "Shoal.mp4"
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
    subprocess.run(
        [
            *ff,
            "-framerate",
            rate,
            "-i",
            "frame%05d.png",
            "-an",
            "-map_metadata",
            "-1",
            "-vf",
            "scale=iw:ih:out_color_matrix=bt709,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "15",
            "-threads",
            "6",
            "-movflags",
            "+faststart",
            film,
        ],
        cwd=folder,
        check=True,
    )
    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_packets",
                "-show_entries",
                "stream=codec_name,avg_frame_rate,nb_read_packets,width,height,duration",
                "-of",
                "json",
                film,
            ]
        )
    )["streams"]
    require(len(probe) == 1, "Expected silent video only")
    s = probe[0]
    require(
        s["codec_name"] == "h264"
        and int(s["nb_read_packets"]) == p["frames"]
        and s["width"] == p["width"]
        and s["height"] == p["height"]
        and s["avg_frame_rate"] == rate + "/1"
        and abs(float(s["duration"]) - p["seconds"]) < 0.001,
        "Encoded media does not match shot",
    )
    subprocess.run([*ff, "-i", film, "-f", "null", "-"], check=True)
    cover = p["frames"] // 2 if p["drop"] < 0 else p["drop"] + p["fps"] // 6
    shutil.copyfile(folder / f"frame{cover:05d}.png", dest / "Cover.png")
    for name in ("report.json", "water.csv"):
        shutil.copyfile(folder / name, dest / name)
    return cover


def wait_player(player, folder, frames):
    # A long 4K capture can legitimately take longer than startup. Extend only
    # after seeing the first frame; a missing prerequisite must not buy more time.
    try:
        try:
            code = player.wait(timeout=PLAYER_TIMEOUT)
        except subprocess.TimeoutExpired:
            require(
                (folder / "frame00000.png").is_file(),
                "Player timed out before the first frame. Check the player installation and Vulkan driver.",
            )
            code = player.wait(timeout=5 * frames)
    except subprocess.TimeoutExpired:
        raise ValueError("Player timed out during capture. Try --size 720 or a shorter shot.") from None
    finally:
        if player.returncode is None:
            # Afterform.sh can wait for Shipping instead of exec'ing it. Kill the
            # isolated group before Popen reaps the launcher and work is removed.
            try:
                os.killpg(player.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    require(code == 0, f"Player exited with status {code}. Check the installation and Vulkan driver.")
    require(
        (folder / "report.json").is_file(),
        "Player exited without a take. Check the player build and Vulkan support.",
    )


def render(game, out, p, keep):
    require(
        not out.exists() and not out.is_symlink(), "Choose a new output directory; nothing is overwritten."
    )
    game = game.resolve()
    require((game / BINARY).is_file(), "Supply the unpacked Afterform Linux player with --player")
    require(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Install FFmpeg with libx264 and ffprobe")
    require(
        "libx264 " in subprocess.check_output(["ffmpeg", "-hide_banner", "-encoders"], text=True),
        "FFmpeg needs libx264",
    )
    build = identity(game)
    out.parent.mkdir(parents=True, exist_ok=True)
    size = p["width"] * p["height"] * p["frames"] * 5
    require(
        shutil.disk_usage(out.parent).free > size + 256_000_000, "Not enough space for intermediate frames"
    )
    require(not any(c in str(out) for c in ('"', "\n", "\r")), "Unsupported output path")
    env = os.environ.copy()
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "SDL_VIDEODRIVER", "SDL_VIDEO_DRIVER"):
        env.pop(name, None)
    with tempfile.TemporaryDirectory(prefix=".shoal-", dir=out.parent) as tmp:
        work = Path(tmp)
        profile = work / "Profile"
        profile.mkdir()
        folder = profile / "Saved/Takes/Shoal"
        dest = work / "Take"
        dest.mkdir()
        launcher = "Play.sh" if (game / "Play.sh").exists() else "Afterform.sh"
        print("Rendering", p["frames"], "frames. Fixed-step capture, not a playback benchmark.", flush=True)
        with (
            (work / "runtime.txt").open("wb") as log,
            subprocess.Popen(
                [
                    "bash",
                    game / launcher,
                    *p["flags"],
                    f"-UserDir={profile}",
                    "-stdout",
                    "-FullStdOutLogOutput",
                ],
                cwd=game,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            ) as player,
        ):
            wait_player(player, folder, p["frames"])
        text = (work / "runtime.txt").read_text(errors="replace")
        require(
            not any(
                x in text
                for x in (
                    "Fatal error",
                    "Error: ",
                    "Ensure condition failed",
                    "Failed to compile",
                    "Default Material will be used",
                    "SHADER ERROR",
                    "Fatal X11",
                )
            ),
            "The renderer logged an error; no movie was exported",
        )
        check_frames(folder, p)
        require(identity(game) == build, "The player changed during capture")
        cover = encode(folder, dest, p)
        files = {file.name: digest(file) for file in sorted(dest.iterdir())}
        record = {"plan": p, "build": build, "cover": cover, "files": files}
        if keep:
            frames = dest / "Frames"
            frames.mkdir()
            for f in folder.glob("frame*.png"):
                f.rename(frames / f.name)
            record["frames_sha256"] = frame_digest(frames, p["frames"])
        (dest / "Take.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        # Reserve the final name exclusively; the renderer never writes over a previous take.
        out.mkdir()
        for f in dest.iterdir():
            f.rename(out / f.name)
    print(out / "Shoal.mp4")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("shot", choices=SHOTS)
    cli.add_argument("output", type=Path, help="A new folder; no existing take is replaced")
    cli.add_argument("--player", type=Path, default=Path(__file__).resolve().parent)
    cli.add_argument("--seconds", type=int, default=6, help="1 to 15 seconds")
    cli.add_argument("--start", type=int, help="Optional 60 Hz simulation tick, 0 to 2400")
    cli.add_argument("--fps", type=int, choices=(24, 30, 60), default=30)
    cli.add_argument(
        "--size", type=int, choices=(720, 1080, 1440, 2160), default=1080, help="Short side in pixels"
    )
    cli.add_argument(
        "--portrait", action="store_true", help="Render a 9:16 lens instead of cropping a 16:9 movie"
    )
    cli.add_argument("--detail", choices=DETAILS, default="high")
    cli.add_argument(
        "--light", choices=("day", "dawn"), help="Override the sun without changing the lens or water"
    )
    cli.add_argument(
        "--optics",
        choices=("linked", *DETAILS),
        default="linked",
        help="Draw the same simulation with different optics; linked follows --detail",
    )
    cli.add_argument(
        "--plan", action="store_true", help="Print the recipe and exit; do not launch or write"
    )
    cli.add_argument(
        "--keep-frames", action="store_true", help="Keep every uncompressed-source PNG for editing"
    )
    args = cli.parse_args()
    if not 1 <= args.seconds <= 15 or (args.start is not None and not 0 <= args.start <= 2400):
        cli.error("Invalid duration or start tick")
    p = plan(args)
    if args.plan:
        print(json.dumps(p, indent=2))
        return
    try:
        render(args.player, args.output.absolute(), p, args.keep_frames)
    except (OSError, ValueError, TypeError, KeyError, struct.error, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()

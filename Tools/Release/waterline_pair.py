"""Assemble matched records from waterline_capture.py. No fabricated frames or held cuts.

Usage: python Tools/Release/waterline_pair.py /path/to/Run/Saved/Takes /new/films [--only Bring-your-own]
Dependency: Python 3.11+, Pillow, NumPy, OpenCV, FFmpeg.
"""

from pathlib import Path
from functools import lru_cache
import argparse, csv, json, subprocess as sp, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
# Title, shot names, labels and short viewing cues. Captures contain unmodified frames and telemetry.
STUDIES = {
    "Waterline-compare": (
        "Pool exit",
        ("PoolRef", "Pool"),
        ("Animation only", "Afterform"),
        ("Fitted to skeleton", "Cloth, guides and water"),
    ),
    "Wet-fabric": (
        "Material response",
        ("Cotton", "Shell"),
        ("Cotton knit", "Shell"),
        ("Absorbent fabric", "Water-repellent fabric"),
    ),
    "Hair-Guide": (
        "Head turn",
        ("Rigid", "Hair"),
        ("Head-attached", "Simulated guides"),
        ("No guide motion", "Live guide motion"),
    ),
    "Bring-your-own": (
        "One gesture, two patterns",
        ("Drawcord", "Cape"),
        ("Training vest", "Tide Cape"),
        ("Fitted vest", "Blender export"),
    ),
    "Zipper-and-seam": (
        "Fasteners",
        ("Slider", "Rupture"),
        ("Zipper", "Breakaway seam"),
        ("Reversible", "Progressive failure"),
    ),
    "Cord-study": (
        "Direct fabric control",
        ("Drawcord",),
        ("Drawcord and hem",),
        ("Pull the tip, then lift the fabric",),
    ),
}


@lru_cache(None)
def font(size, bold):
    face = ImageFont.truetype(str(ROOT / "SourceArt/Interface/Inter.ttf"), size)
    face.set_variation_by_name("Bold" if bold else "Regular")
    return face


def compose(root, output, kind):
    corner, names, labels, hints = STUDIES[kind]
    folders = [root / name for name in names]
    movie = output / (kind + ".mp4")
    still = movie.with_suffix(".jpg")
    if movie.exists() or still.exists():
        raise FileExistsError("Keep previous take: " + str(movie))
    meta = [json.loads((f / "report.json").read_text()) for f in folders]
    rows = [list(csv.DictReader((f / "layers.csv").open())) for f in folders]
    n = len(rows[0])
    assert n > 1 and all(len(a) == m["frames"] == n for a, m in zip(rows, meta))
    fps = round(n / float(rows[0][-1]["time_s"]))
    assert fps in (15, 18, 24, 30, 60)
    closure = kind in ("Bring-your-own", "Zipper-and-seam", "Cord-study")
    hair = kind == "Hair-Guide"
    if kind == "Waterline-compare":
        assert meta[0]["reference"] and not meta[1]["reference"]
    if kind == "Wet-fabric":
        assert not meta[0]["shell"] and meta[1]["shell"]
    if hair:
        assert not int(rows[0][-1]["hair_steps"]) and int(rows[1][-1]["hair_steps"]) > 0
    if kind == "Bring-your-own":
        assert [m["artist_pattern"] for m in meta] == [False, True]
        assert [int(r[0]["closed"]) for r in rows] == [29, 19]
        assert all(a["extension_cm"] == b["extension_cm"] for a, b in zip(*rows))
    if kind == "Zipper-and-seam":
        assert [m["closure"] for m in meta] == [0, 2]
        assert [int(r[-1]["closed"]) for r in rows] == [29, 0]
        assert all(min(int(i["closed"]) for i in r) == 0 for r in rows)
    if kind in ("Cord-study", "Bring-your-own"):
        assert all(m["cord_tests"] == 22 * n and not m["cord_crossings"] for m in meta)
    if len(rows) > 1:
        for k in (
            "frame",
            "time_s",
            "head_x",
            "head_y",
            "head_z",
            "root_x",
            "root_y",
            "root_z",
            "camera_x",
            "camera_y",
            "camera_z",
            "fov_deg",
        ):
            assert all(a[k] == b[k] for a, b in zip(*rows)), k
    w0, h0 = meta[0]["width"], meta[0]["height"]
    k = len(names)
    w = (w0 if k == 1 else int(w0 * 0.552) if kind == "Bring-your-own" else w0 // 2) & ~1
    h = h0 & ~1
    offset = (w0 - w) // 2
    size = 36 + k * (w + 12), h + 172
    hero = (
        max(range(n), key=lambda i: float(rows[1][i]["hair_lag_cm"]))
        if hair
        else round(fps * 1.77)
        if kind == "Zipper-and-seam"
        else round(fps * 3.62)
        if closure
        else round(fps * 8.15)
        if kind == "Wet-fabric"
        else round(fps * 4.43)
    )
    assert 0 < hero < n
    white = "#f3f6f7"
    dim = "#b2c7d0"
    mint = "#8be4c8"
    back = "#101a1e"

    def make(i):
        im = Image.new("RGB", size, back)
        bar = ImageDraw.Draw(im)

        def text(x, y, value, sz=19, col=white, bold=False, right=False):
            f = font(sz, bold)
            bar.text((x, y), value, font=f, fill=col, anchor="rm" if right else "lm")

        text(24, 24, "AFTERFORM    /    WATERLINE", 16, mint, True)
        text(
            size[0] - 24,
            24,
            f"{corner}     /     UE 5.9     /     {float(rows[0][i]['time_s']):.2f} s",
            17,
            dim,
            True,
            True,
        )
        for j, (f, r) in enumerate(zip(folders, rows)):
            x = 24 + j * (w + 12)
            v = r[i]
            text(x, 58, labels[j], 29, white, True)
            text(x + w, 59, hints[j], 18, dim, False, True)
            with Image.open(f / f"frame{i:05}.png") as a:
                assert a.size == (w0, h0)
                im.paste(a.crop((offset, 0, offset + w, h)).convert("RGB"), (x, 88))
            if closure:
                total = int(r[0]["closed"])
                fraction = int(v["closed"]) / total
                primary = f"{v['closed']} / {total} pairs closed"
                secondary = f"Widest gap   {float(v['opening_cm']):.1f} cm"
            elif hair:
                magnitude = float(v["hair_lag_cm"])
                fraction = magnitude / 25.0
                primary = f"Tip offset   {magnitude:.1f} cm"
                secondary = f"Tip spread   {float(v['hair_width_cm']):.1f} cm"
            else:
                fraction = float(v["wet"])
                primary = (
                    f"Cloth moisture   {fraction:.0%}"
                    if not meta[j]["reference"]
                    else "Moisture simulation off"
                )
                secondary = f"Hem offset   {float(v['hem_cm']):.1f} cm"
            text(x, h + 121, primary, 22, white, True)
            text(x + w, h + 121, secondary, 20, dim, False, True)
            bar.rounded_rectangle((x, h + 145, x + w, h + 151), 3, fill="#30444c")
            if fraction > 0:
                bar.rounded_rectangle(
                    (x, h + 145, x + max(2, min(w, w * fraction)), h + 151),
                    2,
                    fill=mint if j == k - 1 else dim,
                )
        return im

    encoder = sp.Popen(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-n",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "%dx%d" % size,
            "-framerate",
            str(fps),
            "-i",
            "-",
            "-map_metadata",
            "-1",
            "-an",
            "-vcodec",
            "libx264",
            "-preset",
            "fast",
            "-threads",
            "6",
            "-crf",
            "19" if fps >= 30 else "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(movie),
        ],
        stdin=sp.PIPE,
    )
    try:
        for i in range(n):
            frame = make(i)
            encoder.stdin.write(frame.tobytes())
            if i == hero:
                frame.save(still, quality=95, subsampling=0)
    finally:
        encoder.stdin.close()
        assert encoder.wait() == 0
    sp.run(
        [sys.executable, str(ROOT / "Tests/Shore/test_study_video.py"), str(movie), *map(str, folders)],
        check=True,
    )
    print(movie.name, "frame size", size, "still", hero, "bytes", movie.stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("takes", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", choices=tuple(STUDIES), action="append")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for key in args.only or STUDIES:
        compose(args.takes, args.output, key)

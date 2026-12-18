"""Three matching UE captures of a mesh converted with the Blender panel.

Usage: python Tools/Shore/closures_video.py OUTPUT.mp4 TieFolder ZipFolder TearFolder
Needs OpenCV, Pillow, NumPy, FFmpeg and the full project. Never overwrites a previous cut.
"""

from pathlib import Path
import csv, subprocess as sp, sys, json
from functools import lru_cache
import cv2 as cv
from PIL import Image, ImageDraw, ImageFont

out, tie, zipper, tear = map(Path, sys.argv[1:])
folders = [tie, zipper, tear]
cv.setNumThreads(1)
root = Path(__file__).resolve().parents[2]
assert out.suffix == ".mp4" and not out.exists() and not out.with_suffix(".jpg").exists()
reports = [json.loads((d / "report.json").read_text()) for d in folders]
assert [r["closure"] for r in reports] == [1, 0, 2] and all(r["pattern_name"] == "Crew" for r in reports)
rows = [list(csv.DictReader((d / "layers.csv").open())) for d in folders]
n = len(rows[0])
assert all(len(a) == n for a in rows)
assert n >= 190 and abs(float(rows[0][-1]["time_s"]) - n / 24) < 0.001
white = "#f3f6f7"
dim = "#b6c8cf"
mint = "#8be4c8"
back = "#0f1b1f"
yellow = "#ffbd7e"
blue = "#8accf7"
cold = "#34484d"


@lru_cache(None)
def font(size, bold):
    f = ImageFont.truetype(str(root / "SourceArt/Interface/Inter.ttf"), size)
    f.set_variation_by_name("Bold" if bold else "Regular")
    return f


def label(draw, x, y, value, size, color=white, bold=False, right=False):
    f = font(size, bold)
    draw.text((x, y), value, font=f, fill=color, anchor="rm" if right else "lm")


def make(i):
    im = Image.new("RGB", (1920, 960), back)
    bar = ImageDraw.Draw(im)
    t = float(rows[0][i]["time_s"])
    label(bar, 24, 28, "AFTERFORM     /     ONE BLENDER MESH, THREE CLOSURES", 19, mint, True)
    label(
        bar,
        1896,
        28,
        "CREW     ·     931 POINTS      /      UE 5.9      /      %.2f s" % t,
        18,
        dim,
        True,
        True,
    )
    for j, (folder, name, accent) in enumerate(
        zip(folders, ["Drawcord", "Zipper", "Breakaway seam"], [yellow, blue, mint])
    ):
        x = 24 + 628 * j
        row = rows[j][i]
        closed = int(row["closed"])
        gap = float(row["opening_cm"])
        assert 0 <= closed <= 19
        if j == 0:
            status = "Released" if not closed else "Tied"
        elif j == 1:
            status = "Zipped" if closed == 19 else "Open" if not closed else "Closing" if t > 5 else "Opening"
        else:
            status = "Intact" if closed == 19 else "Broken" if not closed else "Giving way"
        label(bar, x, 71, name, 32, white, True)
        label(bar, x + 616, 73, status, 23, accent, True, True)
        frame = cv.imread(str(folder / f"frame{i:05}.png"))
        assert frame.shape == (945, 1512, 3)
        crop = cv.resize(frame[:, 371:1141], (616, 756), interpolation=cv.INTER_AREA)
        im.paste(Image.fromarray(cv.cvtColor(crop, cv.COLOR_BGR2RGB)), (x, 100))
        label(bar, x, 892, f"{closed} / 19 pairs closed", 24, white, True)
        label(bar, x + 616, 892, "Widest gap   %.1f cm" % gap, 22, dim, False, True)
        for k in range(19):
            a = x + 32 * k
            bar.rounded_rectangle((a, 923, a + 26, 933), radius=3, fill=accent if k >= 19 - closed else cold)
    return im


out.parent.mkdir(parents=True, exist_ok=True)
enc = sp.Popen(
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
        "1920x960",
        "-framerate",
        "24",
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
        "4",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out),
    ],
    stdin=sp.PIPE,
)
try:
    for i in range(n):
        frame = make(i)
        enc.stdin.write(frame.tobytes())
        if i == 40:
            frame.save(out.with_suffix(".jpg"), quality=95, subsampling=0)
finally:
    enc.stdin.close()
    assert enc.wait() == 0
sp.run(
    [sys.executable, str(root / "Tests/Shore/test_closures_video.py"), str(out), *map(str, folders)],
    check=True,
)
print(out, n, "frames", out.stat().st_size, "bytes")

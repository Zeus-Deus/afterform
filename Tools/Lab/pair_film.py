"""Make an explanatory side-by-side from two real UE takes, without synthesising motion.
The graph is the last second of measurements sampled on the two coincident timelines.
"""

from pathlib import Path
import sys, csv, json, subprocess
from functools import lru_cache
from PIL import Image, ImageFont, ImageDraw

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"
output = R / "Saved/Lab/Previews"
a, b = (
    map(Path, sys.argv[1:3])
    if len(sys.argv) > 2
    else (R / "Saved/Takes/MatchedA", R / "Saved/Takes/MatchedB")
)
video = Path(sys.argv[3]) if len(sys.argv) > 3 else output / "SideBySide.mp4"
stats = json.loads((b / "paired.json").read_text())
ra, rb = [list(csv.DictReader((p / "series.csv").open())) for p in (a, b)]
assert stats["matched_skeleton_samples"] == len(rb) == len(ra) == 1440
assert all(ra[j]["seconds"] == rb[j]["seconds"] and ra[j]["phase"] == rb[j]["phase"] for j in range(len(rb)))


@lru_cache(maxsize=32)
def font(size, bold):
    p = cache / "Inter.ttf"
    f = ImageFont.truetype(str(p if p.exists() else R / "SourceArt/Interface/Inter.ttf"), size)
    f.set_variation_by_axes([16, bold])
    return f


def make(i):
    j = 4 * i + 3
    s = rb[j]
    second = s["athlete"] == "Theo"
    mint = "#ffbc84" if second else "#79e9cc"
    white = "#f6faf9"
    gray = "#b3c2c6"
    bg = "#0b151a"
    img = Image.new("RGB", (1520, 1064), bg)
    d = ImageDraw.Draw(img)

    def label(x, y, t, z, c=white, w=570, anc="lm"):
        d.text((x, y), t, c, font(z, w), anchor=anc)

    for k in range(3):
        d.line((30 + k * 10, 44, 40 + k * 10, 21 - k * 2), mint, 5)
    label(84, 32, "AFTERFORM", 23, w=710)
    label(
        758,
        32,
        s["athlete"] + "    /    " + ["Idle", "Walk", "Run", "Jump"][int(s["motion"])],
        22,
        white,
        620,
        "mm",
    )
    label(1490, 32, "MATCHED MOTION     /     UE 5.9", 16, gray, 600, "rm")
    for k, path in enumerate((a, b)):
        pic = Image.open(path / f"frame{i:05d}.png").convert("RGB")
        assert pic.size == (1440, 900)
        x = k * 762
        img.paste(pic.crop((341, 0, 1099, 900)), (x, 64))
        col = mint if k else white
        d.rounded_rectangle((x + 22, 85, x + 66, 129), radius=10, fill=col)
        label(x + 44, 107, "B" if k else "A", 23, bg, 750, "mm")
        label(x + 82, 107, "Neural response" if k else "Motion only", 22, col, 620)
        num = float((rb if k else ra)[j]["abdomen_z_mm"])
        label(x + 28, 994, "ABDOMEN  /  VERTICAL", 15, gray, 600)
        label(x + 28, 1028, f"{num:+.1f} mm" if k else "0.0 mm", 26, col, 630)
        d.line((x + 242, 1012, x + 724, 1012), "#34474c", 1)
        pts = []
        for n in range(121):
            v = j - 120 + n
            value = 0 if v < 0 or (v < 720 and second) else float((rb if k else ra)[v]["abdomen_z_mm"])
            pts.append((x + 244 + n * 4, 1012 - value * 1.1))
        d.line(pts, col, width=3, joint="curve")
        xx, yy = pts[-1]
        d.ellipse((xx - 5, yy - 5, xx + 5, yy + 5), fill=col)
    d.rectangle((0, 1060, round((i + 1) * 1520 / 360), 1063), fill=mint)
    return img


if __name__ == "__main__":
    output.mkdir(parents=True, exist_ok=True)
    video.parent.mkdir(parents=True, exist_ok=True)
    for k in (47, 115, 223, 297):
        make(k).resize((760, 532), Image.Resampling.LANCZOS).save(output / f"side{k}.jpg", quality=93)
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1520x1064",
            "-r",
            "30",
            "-i",
            "-",
            "-an",
            "-vcodec",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(video),
        ],
        stdin=subprocess.PIPE,
    )
    for i in range(360):
        proc.stdin.write(make(i).tobytes())
    proc.stdin.close()
    assert proc.wait() == 0
    print(video, video.stat().st_size)

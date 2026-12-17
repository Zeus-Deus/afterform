"""Capture player-facing evidence of a fixed-point grab from the actual Linux build."""

from pathlib import Path
import sys, json
import numpy as np
import csv
from PIL import Image, ImageFont, ImageDraw

R = Path(__file__).resolve().parents[2]
D = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else R / "Dist/Afterform-Depth.jpg"
r = json.loads((D / "report.json").read_text())
assert r["frames"] == 180 and r["width"] == 1920 and r["height"] == 1080
rows = list(csv.DictReader((D / "series.csv").open()))
assert len(rows) == 720
normal = np.array([float(t["surface_mm"]) for t in rows])
p = normal.reshape(-1, 4)[:, -1]
sel = [int(p.argmax()), int(p.argmin()), 169]
base = "#0b171b"
primary = "#b1f1df"
text = "#f1f8f6"
amber = "#ffbc83"
muted = "#adc1c3"
stroke = "#385158"
im = Image.new("RGB", (1696, 1086), base)
d = ImageDraw.Draw(im)


def font(size, bold=580):
    f = ImageFont.truetype(str(R / "SourceArt/Interface/Inter.ttf"), size)
    f.set_variation_by_axes([19, bold])
    return f


def label(x, y, msg, size=20, color=text, bold=585, anchor="lm"):
    d.text((x, y), msg, font=font(size, bold), fill=color, anchor=anchor)


for i in range(3):
    d.line((38 + 13 * i, 62, 49 + 13 * i, 36), primary, 6)
label(95, 49, "AFTERFORM", 27, text, 741)
label(314, 49, "/", 26, muted, 470)
label(358, 49, "A single grab, viewed from the side", 25)
label(1659, 49, "THEO   /   UE 5.9", 18, muted, 635, "rm")
d.line((36, 94, 1660, 94), stroke, 2)
for j, k in enumerate(sel):
    x = 36 + j * 545
    col = (primary, amber, text)[j]
    label(x, 137, ("Pull", "Press", "Settled")[j], 26, col, 643)
    label(x + 531, 137, (f"{p[k]:+.1f} mm" if j < 2 else f"{abs(p[k]):.1f} mm"), 24, col, 650, "rm")
    fr = Image.open(D / f"frame{k:05d}.png").convert("RGB")
    crop = fr.crop((450, 247, 1146, 949))
    im.paste(crop.resize((531, 536), Image.Resampling.LANCZOS), (x, 174))
    label(x, 747, ("Wheel up", "Wheel down", "Let go and watch it settle")[j], 20, text, 543)
    label(
        x + 530,
        747,
        f"{float(rows[4 * k + 3]['seconds']) - float(rows[0]['seconds']):.2f} s",
        18,
        muted,
        450,
        "rm",
    )
chart = (62, 815, 1648, 995)
lo, hi = chart[0], chart[2]
center = 905
xpts = lo + (hi - lo) * np.arange(720) / 719
ypts = center - 2.1 * normal
for v in [0, 30, -30]:
    yp = center - 2.1 * v
    d.line((lo, yp, hi, yp), stroke, 1 if v else 2)
    label(48, yp, str(v), 14, muted, 545, "rm")
for sec in range(7):
    x = lo + (hi - lo) * sec / 6
    d.line((x, 992, x, 998), stroke, 2)
    label(x, 1008, str(sec) + " s", 14, muted, 500, "mm")
releases = [i for i in range(1, len(rows)) if rows[i - 1]["held"] == "1" and rows[i]["held"] == "0"]
assert len(releases) == 1
rx = xpts[releases[0]]
for yy in range(823, 992, 10):
    d.line((rx, yy, rx, yy + 5), muted, 1)
label(rx, 805, "Release", 16, text, 600, "mm")
for j in range(1, len(rows)):
    d.line((xpts[j - 1], ypts[j - 1], xpts[j], ypts[j]), primary if normal[j] >= 0 else amber, 4)
for j, k in enumerate(sel):
    i = k * 4 + 3
    x = xpts[i]
    y = ypts[i]
    color = (primary, amber, text)[j]
    d.line((x, 807, x, 1001), stroke, 2)
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=color, outline=base, width=2)
label(
    36,
    1041,
    "Signed travel along the surface normal in millimetres. Positive is out, negative is in.",
    20,
    muted,
    510,
)
label(1659, 1041, "120 Hz    /    6 seconds", 19, muted, 580, "rm")
im.save(out, quality=95, subsampling=0)
print("Real frames", sel, "sampled travel", p[sel])

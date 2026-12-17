"""One real paused pull. Match the photographs to the seven keyboard exports before laying out the proof."""

from pathlib import Path
import sys, csv, json
from PIL import Image, ImageDraw
from boards import header, label, white, mint, warm, quiet, line, bg

R = Path(sys.argv[1])
out = Path(sys.argv[2])
D = R / "Freeze" if (R / "Freeze").is_dir() else R / "step"
files = sorted((D / "instance/Saved/Measurements").glob("*.csv"))
assert len(files) == 7
series = [list(csv.DictReader(p.open())) for p in files]
now = [float(v[-1]["seconds"]) for v in series]
assert [round(120 * (b - a)) for a, b in zip(now, now[1:])][:5] == [0, 4, 4, 4, 24]
assert files[0].read_bytes() == files[1].read_bytes()
assert len({r[-1]["anchor_tri"] for r in series[:6]}) == 1
values = [float(v[-1]["surface_mm"]) for v in series]
assert values[0] > 10 and values[3] < 0 and abs(values[5]) < 0.2
im = Image.new("RGB", (2280, 1154), bg)
d = header(im, "Step through a release", "P   /   PAUSE      F5   /   STEP")
for j, (source, n, title) in enumerate(
    [
        ("frozenLoad", 0, "Hold the pull"),
        ("frameOne", 2, "Release"),
        ("frameTwo", 3, "Rebound"),
        ("frameNine", 5, "Settle"),
    ]
):
    x = 40 + j * 553
    photo = Image.open(D / (source + ".png")).convert("RGB")
    assert photo.size == (1440, 810)
    im.paste(photo.crop((445, 142, 982, 636)), (x, 174))
    label(d, x, 143, title, 22, white, 635)
    label(d, x + 536, 143, f"{int(round((now[n] - now[0]) * 1000))} ms", 19, quiet, 550, "rm")
    label(d, x, 710, "Surface", 19, quiet)
    metric = f"{values[n]:+.1f} mm" if abs(values[n]) >= 0.05 else "0.0 mm"
    label(d, x + 536, 710, metric, 24, mint if j != 2 else warm, 660, "rm")
# The plot uses all recorded points; the four stills are marked at their actual times.
sel = [r for r in series[5] if float(r["seconds"]) >= now[0] - 0.042]
assert len(sel) >= 41
left, right = 242, 2210
xcoord = lambda t: round(left + (t - now[0] + 0.05) * (right - left) / 0.36)
coord = lambda val: round(952 - val * 3.86)
for v in (40, 20, 0, -10):
    y = coord(v)
    label(d, 179, y, str(v) + " mm", 17, quiet, 553, "rm")
    d.line((203, y, 2220, y), fill=line if v else "#547477", width=2)
points = [(xcoord(float(r["seconds"])), coord(float(r["surface_mm"]))) for r in sel]
d.line(points, fill=mint, width=4, joint="curve")
for n in (0, 2, 3, 5):
    x, y = xcoord(now[n]), coord(values[n])
    color = warm if n == 3 else mint
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=color, outline=bg, width=2)
    label(d, x, 1020, f"{round(1000 * (now[n] - now[0]))} ms", 16, quiet, 516, "mm")
label(
    d,
    40,
    1098,
    "Hold Ctrl to see past the glove. Press P to pause. Let go, then press F5 to advance 1/30 s.",
    23,
    white,
    578,
)
label(d, 2236, 1098, "120 Hz  /  LOCAL OFFSET", 16, mint, 600, "rm")
im.save(out, quality=96, subsampling=0)
print(
    "PASS: frame-step card follows samples",
    list(zip([round(v - now[0], 4) for v in now], [round(v, 3) for v in values])),
)

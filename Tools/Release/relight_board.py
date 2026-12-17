"""A lighting example must illustrate the actual light sweep and avoid any digital relighting."""

from pathlib import Path
import sys, csv
from PIL import Image, ImageDraw
from boards import header, label, copyto, white, mint, warm, quiet, line, bg

D = Path(sys.argv[1])
out = Path(sys.argv[2])
rows = list(csv.DictReader((D / "series.csv").open()))
assert len(rows) == 720
im = Image.new("RGB", (1840, 1020), bg)
d = header(im, "Move the light", "PORTRAIT     /     UE 5.9   +   LUMEN")
for j, (k, title) in enumerate([(6, "Original light"), (65, "Turn the key"), (126, "Dim and warm")]):
    row = rows[4 * k + 3]
    assert row["scene"] == "3" and row["lumen"] == "1"
    assert float(row["blink"]) < 0.02, "Select an open-eye frame from the lighting pass"
    x = 39 + j * 592
    label(d, x, 144, title, 25, mint if j == 0 else warm if j == 2 else white, 670)
    src = Image.open(D / f"frame{k:05d}.png").convert("RGB")
    copyto(im, src, (695, 65, 1367, 892), (x, 182, 577, 710))
    label(
        d,
        x,
        930,
        "Direction {:+.0f}°   /   Key {:.2f}×   /   Warmth {:+.2f}".format(
            *[float(row[a]) for a in ("light_yaw", "key_gain", "warmth")]
        ),
        20,
        quiet,
        510,
    )
d.line((39, 960, 1801, 960), line, 2)
label(d, 39, 990, "F2  /  Adjust the lights. Each location remembers its own settings.", 20, white, 560)
label(d, 1801, 990, "F9   /   SAVE A CLEAN PNG", 17, mint, 686, "rm")
im.save(out, quality=96, subsampling=0)

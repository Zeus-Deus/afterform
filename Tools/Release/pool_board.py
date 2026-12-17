"""Product proof: keep the exact standard and wet rendering paired under a single unchanged light rig."""

from pathlib import Path
import sys, json
from functools import lru_cache
from PIL import Image, ImageFont, ImageDraw

R = Path(__file__).resolve().parents[2]
shots = Path(sys.argv[1])
out = Path(sys.argv[2])
fontfile = str(R / "SourceArt/Interface/Inter.ttf")


@lru_cache(None)
def font(sz, w):
    z = ImageFont.truetype(fontfile, sz)
    z.set_variation_by_axes([18, w])
    return z


canvas = Image.new("RGB", (1696, 1684), "#0c161b")
d = ImageDraw.Draw(canvas)
white = "#eff7f5"
mint = "#82e4cc"
warm = "#ffc085"
quiet = "#acc2c5"


def txt(x, y, text, sz=20, w=550, c=white, anc="lm"):
    d.text((x, y), text, font=font(sz, w), anchor=anc, fill=c)


txt(40, 52, "AFTERFORM", 23, 705, mint)
txt(230, 52, "/  On the pool deck", 27, 571)
txt(1656, 52, "SAME TIME, CAMERA AND LIGHT     /     LUMEN", 18, 622, quiet, "rm")
for j, who in enumerate(("Mira", "Theo")):
    y = 93 + j * 742
    dry, wet = [shots / (who + "Pool" + s) for s in ("Dry", "Wet")]
    assert (dry / "series.csv").read_bytes() == (wet / "series.csv").read_bytes()
    for k, path in enumerate((dry, wet)):
        q = json.loads((path / "report.json").read_bytes())
        assert q["wet_finish"] is bool(k) and q["pool_time_lock"] and q["lighting"] == "Lumen"
        x = 40 + k * 815
        a = Image.open(path / "frame00019.png").convert("RGB")
        assert a.size == (1920, 1080)
        top = 231 if not j else 213
        canvas.paste(a.crop((560, top, 1361, top + 671)), (x, y + 39))
        txt(x, y + 12, who + "   /   " + ("Dry" if not k else "Wet"), 22, 594, white if not k else mint)
        txt(x + 800, y + 12, "ONE-PIECE" if not j else "SWIM VEST", 16, 615, quiet, "rm")
txt(40, 1623, "Press 8 to compare the finish. Look at the shoulder and the collar seam.", 22, 578)
txt(1656, 1623, "NO CHANGE TO MOTION", 17, 584, quiet, "rm")
canvas.save(out, quality=97, subsampling=0)

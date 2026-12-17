"""Side-by-side proof using matching renders, no changes to the light, complexion, or eye pose."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from functools import lru_cache
import json, sys

T = Path(sys.argv[1])
out = Path(sys.argv[2])
fontfile = str(Path(__file__).resolve().parents[2] / "SourceArt/Interface/Inter.ttf")


@lru_cache(None)
def font(sz, w):
    f = ImageFont.truetype(fontfile, sz)
    f.set_variation_by_axes([18, w])
    return f


canvas = Image.new("RGB", (1744, 1488), "#0c161b")
d = ImageDraw.Draw(canvas)
white = "#eff7f5"
mint = "#82e4cc"
warm = "#ffc085"
quiet = "#a1b9be"


def txt(x, y, text, sz=20, w=550, c=white, anc="lm"):
    d.text((x, y), text, font=font(sz, w), anchor=anc, fill=c)


txt(40, 52, "AFTERFORM", 23, 705, mint)
txt(230, 52, "/  Hair detail", 27, 571)
txt(1703, 52, "DAYLIGHT     /    5.9  +  LUMEN", 18, 622, quiet, "rm")
for j, who in enumerate(("Mira", "Theo")):
    y = 93 + j * 651
    quality = T / (who + "Light7")
    fallback = T / (who + "Light7Lite")
    assert (quality / "series.csv").read_bytes() == (fallback / "series.csv").read_bytes()
    r = json.loads((quality / "report.json").read_bytes())
    count = r["strand_curves"]
    assert (
        r["strand_frames"] == r["frames"]
        and json.loads((fallback / "report.json").read_bytes())["strand_frames"] == 0
    )
    for k, path in enumerate((fallback, quality)):
        x = 40 + k * 838
        a = Image.open(path / "frame00020.png").convert("RGB")
        assert a.size == (2560, 1440)
        top = 7 if not j else 5
        canvas.paste(a.crop((871, top, 1697, top + 589)), (x, y + 39))
        txt(
            x,
            y + 12,
            who + "   /   " + ("Fitted hair" if not k else "Individual strands"),
            21,
            594,
            white if not k else mint,
        )
        txt(x + 825, y + 12, ("LIGHTWEIGHT" if not k else f"{count:,} CURVES"), 16, 615, quiet, "rm")
txt(40, 1438, "Press F4 to switch. A swim cap covers both layers.", 22, 578)
txt(1702, 1438, "SAME CAMERA, TIME AND POSE", 17, 584, quiet, "rm")
canvas.save(out, quality=97, subsampling=0)

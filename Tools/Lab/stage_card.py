"""Contact sheet from in-engine captures. Never replaces or alters an athlete or game lighting."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"
output = R / "Saved/Lab/Previews"
src = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "Saved/Takes/GalleryQA"
img = Image.new("RGB", (1740, 1910), "#0c161b")
D = ImageDraw.Draw(img)


def label(x, y, msg, size=20, color="#ebf3f5", weight=560, anchor="lm"):
    f = ImageFont.truetype(str(cache / "Inter.ttf"), size)
    f.set_variation_by_axes([16, weight])
    D.text((x, y), msg, font=f, fill=color, anchor=anchor)


for i in range(3):
    D.line((38 + 13 * i, 73, 53 + 13 * i, 37 - 3 * i), "#70e1c4", 7)
label(109, 55, "AFTERFORM", 30, weight=740)
label(1697, 55, "LOCATION TEST     /     UNREAL 5.9", 21, "#96b7bf", 600, "rm")
for j, (frame, tag, details) in enumerate(
    [
        (14, "Track", "Mira   /   Training"),
        (121, "Daylight gym", "Theo   /   Shorts"),
        (57, "Pool deck", "Mira   /   One-piece"),
        (172, "Portrait", "Theo   /   Briefs"),
    ]
):
    xx, yy = 36 + (j % 2) * 844, 105 + (j // 2) * 897
    pic = Image.open(src / f"frame{frame:05d}.png").convert("RGB")
    w, h = pic.size
    s = h / 900
    left = w * 0.5 + 73 * s
    pic = pic.crop((int(left - 409 * s), int(10 * s), int(left + 409 * s), int(823 * s)))
    pic = pic.resize((824, 819), Image.Resampling.LANCZOS)
    img.paste(pic, (xx, yy))
    label(xx + 2, yy + 852, "0" + str(j + 1), 17, "#74dfc9", 680)
    label(xx + 44, yy + 852, tag, 24, weight=700)
    label(xx + 821, yy + 852, details, 19, "#9fb5bb", 490, "rm")
img.save(output / "Locations.jpg", quality=95, subsampling=0)

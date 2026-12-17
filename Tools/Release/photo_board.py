"""Light the very same pose four ways. All tiles are native UE captures, no grading."""

from pathlib import Path
import sys, csv, json
from PIL import Image
from boards import header, label, bg, white, quiet, mint, warm, line

D = Path(sys.argv[1])
out = Path(sys.argv[2])
im = Image.new("RGB", (2400, 1452), bg)
d = header(im, "Four lights, one pose", "F6   /   CHANGE SETUP         F2   /   ADJUST         F9   /   SAVE")
recipes = [
    ("Studio", "Room", "Original"),
    ("Window", "Window", "Side light"),
    ("Dusk", "Dusk", "Low warm key"),
    ("Rim", "Rim", "Backlight"),
]
for i, who in enumerate(("Mira", "Theo")):
    fixed = None
    for j, (key, label_text, detail) in enumerate(recipes):
        src = D / (who + key)
        q = json.loads((src / "report.json").read_bytes())
        assert q["frames"] == 24 and q["light_look"] == j and q["lighting"] == "HDR"
        pose = list(csv.DictReader((src / "series.csv").open()))[83]
        state = tuple(
            pose[t] for t in ("seconds", "athlete", "kit", "head_x", "head_y", "head_z", "motion", "scene")
        )
        assert fixed is None or fixed == state
        fixed = state
        x = 38 + j * 586
        y = 179 + i * 596
        if i == 0:
            label(d, x, 142, label_text, 29, mint if j != 2 else warm, 675)
            label(d, x + 566, 142, detail, 22, quiet, 490, "rm")
        shot = Image.open(src / "frame00020.png").convert("RGB")
        assert shot.size == (2560, 1440)
        im.paste(shot.crop((784, 77, 1776, 1069)).resize((566, 566), Image.Resampling.LANCZOS), (x, y))
        label(d, x + 17, y + 539, who, 22, white, 590)
d.line((38, 1372, 2362, 1372), line, 2)
label(
    d,
    38,
    1410,
    "Same frame and HDR environment. Look at the cheek shadows and the light at the hairline.",
    23,
    white,
    480,
)
label(d, 2362, 1410, "PORTRAIT ROOM     /     UE 5.9", 18, quiet, 610, "rm")
im.save(out, quality=96, subsampling=0)
print(out, im.size)

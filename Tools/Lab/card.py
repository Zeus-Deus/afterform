from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

R = Path(__file__).resolve().parents[2]
pr = R / "Saved/Lab/Previews"
w, h = 1770, 1160
y, x = np.mgrid[:h, :w].astype("f")
weight = np.exp(-(((y - 540) / 682) ** 2) - ((x - 854) / 1760) ** 2)
img = Image.fromarray(np.uint8(np.array([142, 158, 168]) + np.array([87, 79, 73]) * weight[:, :, None]))
D = ImageDraw.Draw(img)
font = "/usr/share/fonts/liberation/LiberationSans-"
mono = "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf"


def text(x, y, t, s, c, b="mono"):
    D.text((x, y), t, c, font=ImageFont.truetype(mono if b == "mono" else font + b + ".ttf", s), anchor="lm")


ink = "#172c36"
col = "#146268"
text(58, 62, "AF   /   AFTERFORM", 29, ink, "Bold")
text(1290, 62, "CHARACTER STUDY    /    01", 23, ink)
D.line((58, 114, w - 58, 114), "#6b868d", 2)
for i, (a, pose, caption) in enumerate(
    [
        ("Mira", "idle5", "01   MIRA"),
        ("Mira", "run2track", "RUN   /   SIDE"),
        ("Theo", "idle5", "02   THEO"),
        ("Theo", "walk0track", "WALK   /   SIDE"),
    ]
):
    p = Image.open(pr / (a + "_" + pose + ".png"))
    p = p.crop(p.getbbox())
    cx = [244, 674, 1104, 1530][i]
    Y = 1009
    sc = min((810 if a == "Mira" else 866) / p.height, (443 if i % 2 else 384) / p.width)
    p = p.resize((round(p.width * sc), round(p.height * sc)), Image.Resampling.LANCZOS)
    if i == 2:
        D.line((886, 169, 886, 1030), "#9db1b9", 1)
    shadow = Image.fromarray(
        np.uint8(
            105 * np.exp(-(((x - cx) / 122) ** 2) - ((y - Y + 4) / 13) ** 2)
            + 41 * np.exp(-(((x - cx - 5) / 185) ** 2) - ((y - Y + 6) / 36) ** 2)
        )
    )
    img.paste("#253847", (0, 0, w, h), shadow)
    img.paste(p, (cx - p.width // 2, Y - p.height), p)
    text(cx - 110, 1084, caption, 23, col if i % 2 else ink, "mono" if i % 2 else "Bold")
img.save(pr / "Athletes.jpg", quality=95, subsampling=0)

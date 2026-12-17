import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[1]
W, H = 1840, 728
x, y = np.meshgrid(np.arange(W), np.arange(H))
f = np.exp(-(((y - 280) / 480) ** 2) - ((x - 870) / 1100) ** 2)
img = Image.fromarray((np.array([9, 15, 28]) + f[:, :, None] * np.array([16, 24, 39])).astype("uint8"))
d = ImageDraw.Draw(img)


def label(x, y, t, size, color, face="sans"):
    font = ImageFont.truetype(subprocess.check_output(["fc-match", "-f", "%{file}", face]).decode(), size)
    d.text((x, y), t, font=font, fill=color, anchor="lm")


white = "#eaf4ff"
accent = "#82d9e2"
muted = "#a3b6cd"
label(48, 52, "AF   /   AFTERFORM", 22, accent, "monospace")
label(1496, 52, "01    REST SHAPES", 21, muted, "monospace")
d.line((48, 96, W - 48, 96), "#37465d", 2)
for i, (file, name) in enumerate(
    [
        ("Basis", "Reference form"),
        ("Compact", "Compact"),
        ("Pectoral", "Pectoral"),
        ("Adipose", "Fuller, soft contour"),
    ]
):
    im = Image.open(root / "Saved" / (file + ".png")).convert("RGBA")
    im = im.crop(im.getbbox())
    im = im.resize((int(im.width * 0.71), int(im.height * 0.71)), Image.Resampling.LANCZOS)
    cx = 248 + i * 448
    img.paste(im, (cx - im.width // 2, 120), im)
    if i > 0:
        d.line((cx - 224, 137, cx - 224, 588), "#304055")
    label(cx - 193, 659, "0" + str(i + 1), 22, accent, "monospace")
    label(cx - 141, 657, name, 30, white, "sans:bold")
img.save(root / "Docs/Torso/Afterform-forms.png")

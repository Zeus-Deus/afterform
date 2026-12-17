from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = Path(__file__).resolve().parents[2]
dest = R / "Saved/Lab/Previews"
W, H = 1640, 1490
y, x = np.mgrid[:H, :W].astype("f")
wgt = np.exp(-(((y - 630) / 1212) ** 2) - ((x - 730) / 1640) ** 2)
img = Image.fromarray(np.uint8(np.array([148, 161, 171]) + np.array([85, 80, 74]) * wgt[:, :, None]))
D = ImageDraw.Draw(img)


def label(x, y, msg, size=20, color="#182d36", style=620, anchor="lm"):
    font = ImageFont.truetype(str(R / "Saved/Lab/Cache/Inter.ttf"), size)
    font.set_variation_by_axes([16, style])
    D.text((x, y), msg, font=font, fill=color, anchor=anchor)


label(49, 58, "AF    /    AFTERFORM", 29)
label(W - 50, 58, "KIT FITTING    /    02", 22, style=510, anchor="rm")
D.line((49, 108, W - 49, 108), "#6b868d", 2)
for i, t in enumerate(["Training", "Shorts", "Race", "Two-piece   /   Briefs"]):
    xx = 246 + i * 381
    label(xx, 160, t, 24, "#1d535a", 650, "mm")
    if i > 0:
        D.line((xx - 190, 141, xx - 190, 1424), "#a2b3bc", 2)
for row, name in enumerate(["Mira", "Theo"]):
    baseline = 764 + row * 660
    for i, kit in enumerate(["", "Short", "Race", "Swim"]):
        pic = Image.open(dest / (name + "_" + kit + "idle5V2.png"))
        pic = pic.crop(pic.getbbox())
        cx = 241 + i * 381
        scale = (543 if not row else 590) / pic.height
        pic = pic.resize((round(pic.width * scale), round(pic.height * scale)), Image.Resampling.LANCZOS)
        shadow = Image.fromarray(
            np.uint8(
                81 * np.exp(-(((x - cx) / 68) ** 2) - ((y - baseline + 4) / 9) ** 2)
                + 42 * np.exp(-(((x - cx) / 109) ** 2) - ((y - baseline + 4) / 15) ** 2)
            )
        )
        img.paste("#253847", (0, 0, W, H), shadow)
        img.paste(pic, (cx - pic.width // 2, baseline - pic.height), pic)
    label(67, baseline - 24, "0" + str(row + 1) + "   /   " + name.upper(), 15, "#2d4d55")
img.save(dest / "Kits.jpg", quality=95, subsampling=0)

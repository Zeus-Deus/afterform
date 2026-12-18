"""One original two-panel sports print. Cotton is ivory; shell tint is a uniform."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = Path(__file__).resolve().parents[2]
out = R / "SourceArt/Shore"
out.mkdir(parents=True, exist_ok=True)
W, H = 2048, 1024
Y, X = np.mgrid[:H, :W].astype("f")
u = X / W
v = Y / H
s = (0.25 - abs(abs(u - 0.5) - 0.25)) / 0.25
facing = abs(u - 0.5) > 0.25
# Binding follows both selvages and the real neckline. In 3D the print wraps
# around the flanks, leaving the central fields to read the changing folds.
a = np.full((H, W, 3), [234, 234, 216], dtype="f")
dark = (18, 52, 61)
petrol = (18, 95, 101)
pop = (244, 102, 43)
half = 0.805 - 0.12 * np.cos(np.minimum(1, v) * np.pi) - 0.13 * v
edge = s - half
for condition, color in [
    (edge > -0.018, (78, 142, 136)),
    (edge > -0.004, (227, 225, 199)),
    (edge > 0.016, petrol),
    (edge > 0.056, dark),
    ((v < 0.029) | (v > 0.96), dark),
    ((v > 0.949) & (v < 0.957), petrol),
    ((v > 0.965) & (v < 0.973), pop),
    (np.minimum(u, 1 - u) < 0.011, dark),
]:
    a[condition] = color
# Flatlock thread. Fine contrast is deliberately small to survive mipmapping.
loop = (
    (abs(v - 0.039) < 0.0015)
    | (abs(v - 0.942) < 0.0016)
    | (abs(edge + 0.035) < 0.004)
    | (abs(np.minimum(u, 1 - u) - 0.015) < 0.0013)
)
a[loop & (((X + Y * 1.7) % 9) < 6)] *= 0.61
img = Image.fromarray(np.uint8(a))
pen = ImageDraw.Draw(img)


def label(x, y, msg, pixels, ink):
    f = ImageFont.truetype(str(R / "SourceArt/Interface/Inter.ttf"), pixels)
    f.set_variation_by_name("Bold")
    pen.text((x, y), msg, font=f, anchor="mm", fill=ink)


# Swimmer's left and right chest crests and back number.
for ox, oy, factor in [(163, 211, 0.88), (1024, 180, 1.3)]:
    for k in range(3):
        x = ox + (k - 1) * 25 * factor
        h = (34 + 11 * k) * factor
        pen.polygon(
            [(x - 15 * factor, oy), (x, oy), (x + 18 * factor, oy - h), (x + 3 * factor, oy - h)],
            fill=pop if k == 2 else dark,
        )
label(165, 241, "AFTERFORM", 18, dark)
label(1875, 209, "07", 60, dark)
label(1875, 248, "A Q U A T I C S", 12, petrol)
label(1024, 246, "AFTERFORM", 52, dark)
label(1024, 322, "S W I M   /   C L U B", 28, petrol)
label(1024, 535, "07", 265, dark)
pen.rounded_rectangle((105, 806, 301, 890), 7, fill=dark)
label(205, 833, "AF  /  RESEARCH", 18, (245, 242, 218))
label(205, 861, "FIELD   SERIES     07", 13, (169, 225, 212))
g = np.random.default_rng(4137)
gr = np.sin(2.07 * X + 0.7 * np.sin(1.7 * Y)) * 2.8 + np.cos(1.91 * Y) * 2.7 + g.normal(0, 3.8, (H, W))
image = np.clip(np.asarray(img).astype("f") * (1 + gr[:, :, None] / 180), 0, 255).astype("uint8")
Image.fromarray(image).save(out / "Knit.png")
print("PASS independent garment artwork", image.shape, np.round(image.mean((0, 1)), 2))

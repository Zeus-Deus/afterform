"""Two optical weights, full ASCII, 3x supersampling. Preserve alpha at atlas borders."""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

R = Path(__file__).resolve().parents[2]
dest = R / "SourceArt/Interface"
atlas = Image.new("RGBA", (1024, 1024), (255, 255, 255, 0))
D = ImageDraw.Draw(atlas)
width = []
for i, w in enumerate([480, 690]):
    font = ImageFont.truetype(R / "Saved/Lab/Cache/Inter.ttf", 42)
    font.set_variation_by_axes([16, w])
    width.append([])
    for j in range(95):
        c = chr(32 + j)
        x = (j % 16) * 64
        y = (i * 6 + j // 16) * 64
        d = font.getlength(c)
        width[i].append(round(d, 2))
        D.text((x + 5, y + 31), c, (255, 255, 255, 255), font=font, anchor="lm")
atlas.save(dest / "TypeAtlas.png")
print("Width", max(map(max, width)))
(R / "Source/Afterform/Atlas.inl").write_text(
    "// Inter 16pt optical, 480 / 690 — advance widths at 42px.\nstatic constexpr float AFWidth[2][95]={\n"
    + ",\n".join("{" + ",".join(f"{v:.2f}f" for v in group) + "}" for group in width)
    + "};\n"
)

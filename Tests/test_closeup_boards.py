"""Validate complete pilot/production source frames of each card, with no interpolation or retiming."""

from pathlib import Path
from PIL import Image, ImageChops, ImageStat
import json, sys

T = Path(sys.argv[1])
D = Path(sys.argv[2])
for which in ("Water", "Strands", "Eyes"):
    card = Image.open(D / f"Afterform-{which}.jpg").convert("RGB")
    errs = []
    for i, who in enumerate(("Mira", "Theo")):
        for j in (0, 1):
            if which == "Water":
                take = who + ("PoolDry", "PoolWet")[j]
                x, y = 40 + j * 815, 132 + i * 742
                left, top = 560, (231, 213)[i]
                width, height = 801, 671
                n = 19
            elif which == "Strands":
                take = who + ("Light7Lite", "Light7")[j]
                x, y = 40 + j * 838, 132 + i * 651
                left, top = 871, (7, 5)[i]
                width, height = 826, 589
                n = 20
            else:
                take = who + ("Shade", "Bright")[j]
                x, y = 40 + j * 840, 201 + i * 590
                left, top = 892, 277
                width, height = 820, 492
                n = 20
            raw = (
                Image.open(T / take / f"frame{n:05d}.png")
                .convert("RGB")
                .crop((left, top, left + width, top + height))
            )
            cut = card.crop((x, y, x + width, y + height))
            err = ImageStat.Stat(ImageChops.difference(raw, cut)).mean
            assert max(err) < 2.8, (which, take, err)
            errs.append(round(max(err), 2))
    print(which, errs)
print("PASS: 12 close-up crops agree with source frames at matched time and lens")

"""Check continuity of the two eyebrow cards after downsampling, not just full-res ink coverage."""

from pathlib import Path
import cv2 as cv
import numpy as np

base = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    a = cv.imread(str(base / f"SourceArt/Lab/Maps/{who}_Eyebrows.png"), cv.IMREAD_UNCHANGED)[:, :, 3]
    for scale in (2, 4, 8):
        side = 512 // scale
        low = cv.resize(a, (side, side), interpolation=cv.INTER_AREA)
        ink = low >= 72
        _, _, st, _ = cv.connectedComponentsWithStats(ink.astype("uint8"), 8)
        masses = np.sort(st[1:, 4])
        fraction = masses[-2:].sum() / ink.sum()
        print(
            who,
            scale,
            round(float(fraction), 3),
            "two main arcs;",
            int(ink.sum()) * scale**2,
            "equivalent texels",
        )
        assert len(masses) > 1 and masses[-2] > masses[-1] * 0.45
        assert fraction > 0.86, "Brows break into visible islands at an ordinary portrait distance"
        assert 9500 < ink.sum() * scale**2 < 21000
print("PASS: brow fibres resolve to two continuous arches across the three portrait mips")

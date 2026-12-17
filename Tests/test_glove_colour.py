"""Distinguish a cooked glove from a fallback engine checker, even with no visible UI text.
Only measure newly occluded, previously identical pixels in the hand / contact window."""

from pathlib import Path
import sys
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
scores = []
compact = "TouchTools" if (D / "TouchTools").is_dir() else "Compact"
for j, name in enumerate(("Tap", "Slap", "Push", "Grab", "Punch")):
    vals = []
    for i in [19, 28, 31, 34, 41]:
        n = "frame%05d.png" % (90 * j + i)
        a, b = [
            cv.imread(str(D / key / n))[244:702, 704:1110, ::-1].astype("i") for key in (compact, "Glove")
        ]
        err = np.abs(a - b).max(2) > 22
        mask = cv.morphologyEx(err.astype("uint8"), cv.MORPH_OPEN, np.ones((4, 4), "uint8"))
        n, lab, stat, _ = cv.connectedComponentsWithStats(mask, 8)
        assert n > 1
        id = 1 + int(np.argmax(stat[1:, 4]))
        sel = cv.erode((lab == id).astype("uint8"), np.ones((3, 3), "uint8")).astype(bool)
        assert sel.sum() > 180, (name, sel.sum())
        r, g, blue = b[sel].T
        # Green-blue textile relative to neighbouring neutrals, excluding the HUD accent rings.
        valid = (r < 167) & (g - r > 14) & (blue - r > 11) & (g > 52) & (g < 205) & (abs(blue - g) < 33)
        vals.append(int(np.count_nonzero(valid)))
    print(name, vals)
    scores.append(float(np.median(vals)))
assert min(scores) > 88 and np.mean(scores) > 230, (
    "Missing jade cloth; check the skeletal and morph permutations",
    scores,
)
print("PASS: cooked glove has the expected coloured fabric in all five tool views")

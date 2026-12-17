"""Guard the weave and contrast of the new rolled trim without tinting exposed skin or opening the coverage mask."""

from pathlib import Path
import cv2 as cv
from PIL import Image
import numpy as np
import sys

root = Path(__file__).resolve().parents[1]
source = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    for kit in ("", "Short", "Race", "Swim"):
        prefix = who + "_" + kit
        load = lambda p: np.asarray(Image.open(p))
        base = root / "SourceArt/Lab/Maps"
        original = load(source / (prefix + "Base.png"))
        current = load(base / (prefix + "Base.png"))
        optical = load(source / (prefix + "Optics.png"))
        mask = (optical[:, :, 3] > 0) & (optical[:, :, 1] == 0) & (original[:, :, 3] == 255)
        d = cv.GaussianBlur(
            cv.distanceTransform((optical[:, :, 1] == 0).astype("uint8"), cv.DIST_L2, 5), (5, 5), 0.94
        )
        e = np.abs(original.astype("i") - current).max(2)
        rim = mask & (d > 3.0) & (d < 10.0)
        v = np.percentile(e[rim], [10, 50, 90, 98])
        print(prefix, "sRGB trim delta percentiles", v)
        assert 10 < v[1] < 70 and v[2] > 24 and v[3] < 109, "Contrast thread missing or overdone"
        assert not np.any(e[~mask]) and not np.any(e[d > 23])
        assert np.array_equal(original[:, :, 3], current[:, :, 3])
print("PASS: narrow two-tone edging, only on original textile pixels, no skin/coverage changes")

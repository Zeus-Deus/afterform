"""Readability test: neither tip nor hem should sit behind the old full-width control strip."""

from pathlib import Path
import sys, cv2 as cv, numpy as np

for path in sys.argv[1:]:
    im = cv.imread(str(Path(path)))
    h, w = im.shape[:2]
    dark = cv.inRange(im, (12, 10, 5), (48, 42, 37))
    # Opaque HUD silhouettes have near-constant dark cyan. Bottom must stay open in the middle.
    kernel = np.ones((5, 5), np.uint8)
    flat = cv.morphologyEx(dark, cv.MORPH_CLOSE, kernel)
    n, _, stats, centres = cv.connectedComponentsWithStats(flat)
    panels = [tuple(map(int, a)) for a in stats[1:] if a[4] > w * h * 0.019]
    print(Path(path).name, panels)
    assert any(x < w * 0.15 and y < h * 0.3 and ht > h * 0.55 for x, y, wd, ht, area in panels), (
        "missing left menu"
    )
    # The old footer can touch a dark spot in the scene. Test the actual bottom strip as well.
    stripe = flat[int(h * 0.91) : int(h * 0.973), int(w * 0.04) : int(w * 0.96)]
    assert np.max((stripe != 0).mean(axis=1)) < 0.84, "footer occludes hem"

"""Compare a revised fitted hairstyle to the previous one, with or without strands.
Requires matching head poses, camera and room. Only the front window has a clean
light backdrop wide enough to measure the contour on both sides of the head.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

old, new = map(Path, sys.argv[1:3])
for who in ("Mira", "Theo"):
    for suffix in ("", "Lite"):
        a, b = (d / (who + "Light7" + suffix) for d in (old, new))
        assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
        peaks = []
        for k in (14, 17, 20, 23):
            x, y = (cv.imread(str(path / f"frame{k:05d}.png"), 0) for path in (a, b))
            assert x.shape == y.shape == (1440, 2560)
            delta = cv.absdiff(x, y)

            def silhouette(img):
                g = cv.GaussianBlur(img, (0, 0), 1.25)
                top = 108 + np.argmax(g[108:262, 1185:1375] < 86, axis=0)
                band = g[250:344, 1020:1576]
                first = np.argmax(band < 73, axis=1)
                last = np.argmax(band[:, ::-1] < 73, axis=1)
                assert np.median(top) > 134 and np.median(top) < 232
                return np.array([np.median(top), np.median(first + last)])

            outline = silhouette(y) - silhouette(x)
            change = np.count_nonzero(delta[128:360, 1020:1576] > 14)
            peaks.append([*outline, change])
            assert np.mean(delta[480:925, 65:604]) < 2.5
        top, side, changed = np.median(peaks, 0)
        print(
            who, suffix or "strands", "crown and lateral inset px, changed samples", top, side, int(changed)
        )
        assert top > 0.45 and top < 22, "Continuous crown still has the same height"
        if who == "Theo":
            assert 2.5 < side < 45, "Heavy temple or excessive loss of coverage"
        assert changed > 1450, "No perceptible change in silhouette or comb"
print("PASS: slimmer crown in the actual player on both fitted and high-detail paths")

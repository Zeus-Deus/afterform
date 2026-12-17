"""The arch should retain its shadow but avoid solid, high-contrast cutouts at the tips.
This comparison accepts a new player with brow motion disabled on the reference pass.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

old, new = map(Path, sys.argv[1:3])
for who in ("Mira", "Theo"):
    a, b = old / (who + "Light7"), new / (who + "Light7Rest")
    assert (b / "report.json").is_file(), "Missing matched static-brow pass"
    assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
    result = []
    for i in [8, 12, 16, 20, 23]:
        x, y = (cv.imread(str(path / f"frame{i:05d}.png"), 0) for path in (a, b))
        for center in (1191, 1386):
            region = np.s_[416:520, center - 86 : center + 86]

            def detail(arr):
                g = arr[region].astype("f")
                v = abs(g - cv.GaussianBlur(g, (0, 0), 1.25))
                return np.percentile(v, 98), np.sum(g < 65), np.sum(v > 19)

            result.append([*detail(x), *detail(y)])
    hi1, ink1, out1, hi2, ink2, out2 = np.mean(result, 0)
    print(who, "brow HF / ink / spikes before and after", np.mean(result, 0).round(2))
    assert 0.35 * ink1 < ink2 < 1.38 * ink1 and 0.40 * hi1 < hi2 < 0.94 * hi1 and out2 < 0.86 * out1
print("PASS: area coverage reduces hard brow edges without removing the arch")

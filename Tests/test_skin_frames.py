"""A calibrated optical finish should relieve grain without erasing fine skin detail.
Measure the face at matching pose, source exposure, light, iris and lash layers. No makeup on clothing.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

old, new = map(Path, sys.argv[1:3])
for who in ("Mira", "Theo"):
    a, b = (p / (who + "Light7") for p in (old, new))
    assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
    result = []
    # Windows are on both cheeks, the central forehead and nasal bridge, away
    # from lashes, brows and the room. Keep low-frequency luminance separately.
    regions = [
        np.s_[600:642, 1142:1192],
        np.s_[605:641, 1402:1445],
        np.s_[425:466, 1240:1336],
        np.s_[568:612, 1277:1297],
    ]
    for i in [8, 12, 16, 20, 23]:
        x, y = [
            cv.imread(str(path / f"frame{i:05d}.png"), cv.IMREAD_GRAYSCALE).astype("f") for path in (a, b)
        ]
        for region in regions:
            dark, bright = x[region], y[region]

            def detail(q):
                return (q - cv.GaussianBlur(q, (0, 0), 1.25)).std()

            result.append(
                (detail(dark), detail(bright), abs(dark.mean() - bright.mean()), np.mean(abs(dark - bright)))
            )
        assert np.mean(abs(x[:235, :420] - y[:235, :420])) < 1.6, "Global camera or lighting change"
    values = np.asarray(result)
    ratio = values[:, 1] / values[:, 0]
    print(
        who,
        "detail SD, absolute luminance change, MAE",
        np.median(values, axis=0).round(3),
        "ratio",
        np.percentile(ratio, [10, 50, 90]).round(3),
    )
    assert 0.53 < np.median(ratio) < 0.977, "Skin is either overly soft or grain has not receded"
    assert np.min(ratio) > 0.34 and np.percentile(values[:, 2], 95) < 9.0, (
        "Lost fine texture or changed the baseline tone"
    )
    assert np.percentile(values[:, 3], 75) > 0.38, "The new response was not visible"
print("PASS: calibrated close-up grain, retained facial microstructure, stable exposure and colour")

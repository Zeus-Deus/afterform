"""Compare a new lash-only build to a matched, hard-clip reference. Do not mix lighting or poses.
The high-frequency halo is particularly visible during small head movements.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

old, new = map(Path, sys.argv[1:3])
for who in ("Mira", "Theo"):
    a, b = (path / (who + "Light7") for path in (old, new))
    assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
    metrics = []
    counts = []
    for i in [8, 11, 14, 16, 19, 20, 22, 23]:
        x, y = (cv.imread(str(path / f"frame{i:05d}.png"), cv.IMREAD_GRAYSCALE) for path in (a, b))
        assert x is not None and x.shape == y.shape == (1440, 2560)
        changed = cv.absdiff(x, y)
        # Compare upper and lower margins, leaving the opaque pupil out of the metric.
        for mid in [1207, 1387] if who == "Mira" else [1207, 1376]:
            yy, xx = np.s_[526:572, mid - 62 : mid + 62]
            counts.append((changed[yy, xx] > 15).sum())
            for_band = []
            for z in (x, y):
                field = z[yy, xx].astype("f")
                hf = field - cv.GaussianBlur(field, (0, 0), 1.3)
                margin = np.ones_like(hf, bool)
                margin[11:32, 43:85] = False
                for_band.extend(
                    [float(np.mean(np.abs(hf[margin]))), float(np.mean((np.abs(hf[margin]) > 26)))]
                )
            metrics.append(for_band)
        assert np.mean(changed[650:756, 1150:1430]) < 3.5, "The cheek changed in a lash-only test"
    old_h, old_spikes, new_h, new_spikes = np.mean(metrics, axis=0)
    print(
        who,
        "median changed pixels",
        np.median(counts),
        "high freq residual",
        np.round([old_h, new_h], 3),
        "strong outliers",
        np.round([old_spikes, new_spikes], 4),
        flush=True,
    )
    assert np.median(counts) > 45 and min(counts) > 18, "No visible change to both eye margins"
    assert new_h < old_h * 0.975 and new_spikes < old_spikes * 0.91, (
        "Sharp, disconnected eyelid fragments did not fall"
    )
    assert new_h > old_h * 0.39, "Lost the eyelid edge rather than feathering it"
print("PASS: both athletes retain lash detail with fewer high-contrast fragments")

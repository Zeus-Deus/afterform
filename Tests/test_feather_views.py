"""Matched portrait regression: irregular perimeter and soft transition short of the eyebrows."""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

before, after = (Path(s) for s in sys.argv[1:3])
for who in ("Mira", "Theo"):
    for i in (14, 20):
        a, b = [cv.imread(str(g / (who + "Light7") / f"frame{i:05d}.png")) for g in (before, after)]
        assert a.shape == b.shape == (1440, 2560, 3)
        e = cv.absdiff(a, b).astype(float).max(2)
        delta = (e[270:450, 1056:1492] > 14).sum()
        print(who, i, int(delta), "updated root pixels")
        assert delta > 3500, "No perceptible update at the hairline"
        assert e[510:860, 1125:1495].mean() < 4.0 and e[270:1200, 0:700].mean() < 1.8
        for m in (a, b):
            v = cv.cvtColor(m, cv.COLOR_BGR2GRAY)
            x = np.arange(1175, 1395)
            top = np.median(v[246:305, 1175:1395])
            mid = np.median(v[445:461, 1175:1395])
            edge = np.argmax(v[247:463, 1175:1395] > (top * 0.49 + mid * 0.51), axis=0) + 247
            field = (v[edge + np.arange(-16, 28)[:, None], x] - top) / (mid - top)
            mixed = ((field > 0.2) & (field < 0.8)).sum(0).mean()
            print("edge", np.round(np.percentile(edge, [10, 50, 90]), 1), "soft pixels", round(mixed, 1))
            if m is a:
                prior = np.median(edge)
            else:
                assert abs(np.median(edge) - prior) < 10.0, "Changed the haircut instead of softening it"
                assert mixed > 13 and np.quantile(edge, 0.95) < 441, "Hard or overgrown root"
print("PASS: new fibre boundary without a shifted facial silhouette or stray hairs on the eyes")

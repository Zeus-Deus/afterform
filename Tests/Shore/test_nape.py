"""Detect the pair of isolated dark slivers in the rear-view dry head-turn close-up.
Use -AFShore=2 -AFClean -AFHDR, 1440x900, 24 Hz, 42 warm frames, default camera.
"""

from pathlib import Path
import sys, json
import numpy as np
import cv2 as cv

cv.setNumThreads(1)


def check(p):
    report = json.loads((p / "report.json").read_text())
    assert report["width"] == 1440 and report["height"] == 900
    assert report["shore_mode"] == 2 and report["athletes"] == 1 and report["guides"] >= 9
    t = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
    seen = []
    for i in [7, 92]:
        if i >= len(t):
            continue
        assert abs(float(t["time_s"][i]) - (i + 1) / 24) < 0.0001
        image = cv.imread(str(p / f"frame{i:05}.png"))
        assert image.shape == (900, 1440, 3)
        y = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
        area = y[487:542, 668:722]
        assert np.median(area) > 80, "camera/lighting not comparable"
        # Only count components surrounded by neck on all sides, not the ponytail.
        flecks = [
            (int(x + 668), int(y0 + 487), int(w), int(h))
            for x, y0, w, h, n in cv.connectedComponentsWithStats((area < 40).astype("uint8"))[2][1:]
            if x > 0
            and y0 > 0
            and x + w < area.shape[1]
            and y0 + h < area.shape[0]
            and 7 <= h
            and w <= 8
            and n >= 8
        ]
        print(p.name, i, "detached dark slivers", flecks)
        seen.extend(flecks)
    assert len(t) >= 8 and not seen, "free-floating lines on skin below gather"


for f in sys.argv[1:]:
    check(Path(f))

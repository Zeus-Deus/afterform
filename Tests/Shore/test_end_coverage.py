"""At the first stop detect breakup of dark tips against the bright shoulder in the dry swing shot.

Count *pixels* in tiny disconnected components, not the number of visible hairs. The image
measurement is specific to the stated 1440x900, 24 Hz, default lens and studio lighting.
"""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

cv.setNumThreads(1)
for location in sys.argv[1:]:
    p = Path(location)
    r = json.loads((p / "report.json").read_text())
    assert r["shore_mode"] == 2 and r["athletes"] == 1 and r["width"] == 1440 and r["height"] == 900
    a = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
    assert min(a["hair_wet"]) == max(a["hair_wet"]) == 0 and a["hair_steps"][-1] > 0
    ratios = []
    fill = []
    for i in range(10):
        assert abs(float(a["time_s"][i]) - (i + 1) / 24) < 0.001
        img = cv.imread(str(p / f"frame{i:05}.png"))
        y = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        tips = (y[740:875, 520:630] < 80).astype("uint8")
        ink = cv.connectedComponentsWithStats(tips)[2][1:, 4]
        ratios.append(float(ink[ink <= 6].sum()) / max(1, int(ink.sum())))
        fill.append(float(tips.mean()))
    print(
        p.name,
        "median fill and isolated pixel fraction",
        round(float(np.median(fill)), 4),
        round(float(np.median(ratios)), 5),
    )
    assert 0.21 < np.median(fill) < 0.43, "keep a tapered silhouette, not a solid block"
    assert np.median(ratios) < 0.009, "broken strokes in tips"

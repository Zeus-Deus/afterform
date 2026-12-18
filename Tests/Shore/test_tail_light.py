"""A chestnut tail should retain colour and local contrast over the white vest, not crush to black.
View: Mira, default close rear head turn, 1440x900 at 24 fps with 42 warm frames, HDR studio, dry.
"""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

cv.setNumThreads(1)

for arg in sys.argv[1:]:
    p = Path(arg)
    r = json.loads((p / "report.json").read_text())
    a = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
    assert r["shore_mode"] == 2 and r["athletes"] == 1 and r["width"] == 1440 and r["height"] == 900
    assert abs(float(a["time_s"][7]) - 1 / 3) < 0.001 and a["hair_wet"][7] < 0.01
    image = cv.imread(str(p / "frame00007.png"))
    roi = image[598:713, 568:599]
    y = cv.cvtColor(roi, cv.COLOR_BGR2GRAY)
    crown = cv.cvtColor(image[297:371, 706:791], cv.COLOR_BGR2GRAY)
    mid = np.median(y)
    warm = np.median(roi[:, :, 2].astype(float) - roi[:, :, 0])
    black = np.mean(y < 4)
    print(
        p.name,
        "lower tail 10/50/90",
        np.percentile(y, [10, 50, 90]),
        "crown median",
        np.median(crown),
        "crushed",
        round(float(black), 3),
        "red minus blue",
        warm,
    )
    assert 8 < mid < np.median(crown) * 1.6 and black < 0.10, "darkest region loses all fibre detail"
    assert np.percentile(y, 90) - np.percentile(y, 10) > 7 and warm > 3 and np.percentile(y, 75) < 65

"""Match photographed frame locations with the actual game measurements and test menu skin defaults."""

from pathlib import Path
import sys, csv, json
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
for m in ("Lumen", "HDR"):
    take = D / ("KitsClean" + m)
    stats = json.loads((take / "report.json").read_text())
    assert stats["frames"] == 360
    rows = list(csv.DictReader((take / "series.csv").open()))
    assert len(rows) == 1440
    for slot in range(8):
        who = "Theo" if slot >= 4 else "Mira"
        frame = slot * 45 + 25
        for k in (frame - 14, frame, frame + 15):
            v = rows[k * 4 + 3]
            assert v["athlete"] == who and int(v["kit"]) == slot % 4 and int(v["cap"]) == int(slot % 4 == 2)
            img = cv.imread(str(take / f"frame{k:05d}.png"))
            assert img is not None
            roi = img[8:1051, 640:1280]
            assert roi.shape == (1043, 640, 3) and np.std(roi) > 15
            # No checkerboard/magenta error shaders.
            b, g, r = roi.transpose(2, 0, 1)
            assert np.count_nonzero((r > 225) & (b > 220) & (g < 50)) < 16
print("PASS: all 8 kit and cap defaults in both light passes, 48 full-height frames checked")

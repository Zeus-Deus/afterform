"""Per-event on-screen return time must match the player's independently sampled CSV.
The report records completed measurements, not merely the available input gestures.
"""

from pathlib import Path
from itertools import groupby
import sys, csv, json
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for name, count in [("Retest", 2), ("Depth", 1), ("Glove", 5), ("TouchTools", 5), ("ObserveHD", 5)]:
    p = root / name
    record = json.loads((p / "report.json").read_bytes())
    assert "returns_ms" in record, "No live measurement of the time back below 1 mm"
    data = list(csv.DictReader((p / "series.csv").open()))
    times = []
    for number, g in groupby(range(len(data)), lambda i: int(data[i]["contact_id"])):
        if not number:
            continue
        ids = list(g)
        off = next(k for k in ids[1:] if data[k - 1]["held"] == "1" and data[k]["held"] == "0")
        end = ids[-1]
        assert data[end + 1]["tool"] == "none"
        still = next(
            i
            for i in range(off, end + 1)
            if all(float(data[j]["distance_cm"]) < 0.1 for j in range(i, end + 1))
        )
        assert end - still + 1 >= 12
        delay = round(1000 * (float(data[still]["seconds"]) - float(data[off]["seconds"])))
        assert delay == round((still - off) * 1000 / 120)
        times.append(delay)
    print(name, "CSV / displayed ms", times, record["returns_ms"])
    assert times == record["returns_ms"] and len(times) == count
    if name == "Retest":
        assert times[0] > times[1] + 20 and record["repeat_of_ms"] == times[0]

        def panel(k):
            img = cv.imread(str(p / f"frame{k:05d}.png"))
            assert img.shape == (1080, 1920, 3)
            return img[655:694, 1718:1881]

        def accent(k):
            b, g, r = np.moveaxis(panel(k).astype("i"), -1, 0)
            return int(np.count_nonzero((g > 133) & (g - r > 37) & (b - r > 29)))

        scores = [accent(k) for k in (22, 48, 58, 77, 104, 121, 147, 159, 182)]
        print("right side of response row, accent pixels:", scores)
        assert min(scores[3], scores[4], scores[7], scores[8]) > 75, "No persistent reading for both presses"
        assert max(scores[0], scores[1], scores[2], scores[5], scores[6]) < 25, (
            "Stale or premature reading during contact"
        )
        assert cv.absdiff(panel(77), panel(182)).mean() > 1.3, "Replayed result not refreshed"
print("PASS: settled travel displayed and replaced after repeat; 18 timings agree with the trace")

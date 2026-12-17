"""Evaluate an optional mesh glove separately from the compact measurement cursor.
Both must run the same contact solver; a visible glove must not block profile changes.
"""

from pathlib import Path
import sys, subprocess, csv, json, os
import numpy as np
import cv2 as cv

root = Path(sys.argv[1])
small = root / ("TouchTools" if (root / "TouchTools").is_dir() else "Compact")
hand = root / "Glove"
for d in (small, hand):
    assert (d / "report.json").is_file(), d
meta = [json.loads((d / "report.json").read_text()) for d in (small, hand)]
assert meta[0]["contacts"] == meta[1]["contacts"] == 5
assert meta[1].get("glove_ready") and meta[1].get("glove_tools") == 31, (
    "3D hand not installed for all five tools"
)
assert not meta[0].get("glove_tools"), "Compact cursor changed"
assert meta[1].get("glove_frames", 0) > 100
traces = [(d / "series.csv").read_bytes() for d in (small, hand)]
assert traces[0] == traces[1], "Presentation must never affect the commands or motion"
rows = list(csv.DictReader((hand / "series.csv").open()))
assert len(rows) > 1200
for interval, gesture in enumerate(["tap", "slap", "push", "grab", "punch"]):
    seen = []
    for k in [19, 28, 30, 31, 34, 41, 49, 54]:
        a, b = [cv.imread(str(d / f"frame{90 * interval + k:05d}.png")) for d in (small, hand)]
        assert a.shape == b.shape == (900, 1600, 3)
        err = cv.absdiff(a, b).max(2)
        field = err[62:813, 397:1260]
        v0 = (field > 23).sum()
        seen.append(int(v0))
        assert v0 < 125000, "The glove covers too much of the actor"
        assert np.mean(err[:330, :285]) < 0.85 and np.mean(err[-95:, 300:]) < 1.6
    print(gesture, "distinct hand pixels", seen)
    assert np.median(seen) > 640 and min(seen[1:4]) > 450, "No visible hand at contact"
print("PASS: spatial input hand at all five targets, compact cursor retained and solver bit-identical")

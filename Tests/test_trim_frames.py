"""A clean, paired clothing camera pass. Use the same light, fallback room and contact state for all kits."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

x, y = map(Path, sys.argv[1:3])
for name in ("Mira", "Theo"):
    for i in range(4):
        a, b = [p / (name + "Hem" + str(i)) for p in (x, y)]
        assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
        for d in (a, b):
            info = json.loads((d / "report.json").read_bytes())
            assert (
                info["bindings_ok"]
                and info["frames"] == 24
                and info["width"] == 1920
                and not info["wet_finish"]
            )
        changes = []
        for t in (12, 19, 23):
            old, new = [cv.imread(str(d / f"frame{t:05d}.png")) for d in (a, b)]
            diff = cv.absdiff(old, new).max(2)
            near = diff[106:1018, 483:1437]
            far = diff[34:480, 80:280]
            changes.append(int((near > 13).sum()))
            assert far.mean() < 1.9 and (far > 24).sum() < 86
        print(name, i, changes)
        assert min(changes) > 1100, "No perceptible garment-edge revision"
        assert max(changes) < 124000, "Unrelated body changes"
print("PASS: all garment hems visible at fixed camera and identical dynamics")

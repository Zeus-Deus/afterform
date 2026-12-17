"""An exact A/B portrait pass with and without facial effort at the same instant."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    paths = [root / (who + "Recover" + s) for s in ("", "Plain")]
    data = [json.loads((p / "report.json").read_bytes()) for p in paths]
    primary, control = data
    assert primary.get("expression_ready") is True, "Missing the two cooked expression keys"
    assert primary["expression_peak"] > 0.32 and control["expression_peak"] == 0.0
    assert primary["frames"] == control["frames"] and primary["frames"] >= 65
    assert (paths[0] / "series.csv").read_bytes() == (paths[1] / "series.csv").read_bytes()
    count = []
    for i in [3, 14, 24, 34, 44, 55, 64]:
        a, b = [cv.imread(str(path / f"frame{i:05d}.png")) for path in paths]
        assert a.shape == b.shape == (1080, 1920, 3)
        d = cv.absdiff(a, b).astype(float).max(2)
        obs = d[476:784, 781:1152]
        other = d[196:444, 779:1150]
        count.append(int((obs > 16).sum()))
        assert np.mean(other) < 3.2 and np.mean(d[127:900, 97:445]) < 1.6
    print(who, "lower face pixels over sixteen", count)
    assert max(count) > 400 and max(count) > min(count) * 1.75, "Expression not visible or unchanging"
print("PASS: mouth, cheeks and jaw follow effort, no change to gaze, pose or contact measurements")

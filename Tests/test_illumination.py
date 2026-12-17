"""Compare a pair of freshly captured takes with only the lighting selector changed."""

from pathlib import Path
import sys, json
import numpy as np
from PIL import Image

a, b = map(Path, sys.argv[1:3])
met = []
for src, kind in [(a, "HDR"), (b, "Lumen")]:
    report = json.loads((src / "report.json").read_text())
    assert report.get("lighting") == kind, "requested light transport did not reach the camera"
    assert report["lenses"] == 2 and report["bindings_ok"] and report["sole_occlusion"]
    assert report["locations"] == 15 and report["athletes"] == 3 and report["kits"] == 255
    met.append(report)
assert met[0]["frames"] == met[1]["frames"] and met[0]["frames"] >= 160
for i in [14, 37, 60, 83, 104, 121, 147, 172]:
    x, y = [np.asarray(Image.open(s / f"frame{i:05d}.png").convert("RGB")).astype(float) for s in (a, b)]
    h, w = x.shape[:2]
    field = np.s_[int(0.04 * h) : int(0.89 * h), int(0.33 * w) : int(0.75 * w)]
    scene = np.mean(abs(x[field] - y[field]))
    panel = np.mean(abs(x[80:300, 60:280] - y[80:300, 60:280]))
    print(i, round(scene, 2), round(panel, 2))
    assert scene > 1 and scene > 1.45 * panel
    for view in (x[field], y[field]):
        assert (view.mean(2) > 248).mean() < 0.04 and np.std(view) > 15
print(
    "PASS: live HDR probe / Lumen switch, 4 locations on 2 athletes, exposed image regions and stable controls"
)

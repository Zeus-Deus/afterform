"""Avoid fake one-size sits under airborne feet: compare height-aware shadow vs control and check attenuation."""

from pathlib import Path
import json, sys
import numpy as np
from PIL import Image

r = Path(sys.argv[1])
s = json.loads((r / "report.json").read_text())
assert s.get("sole_occlusion") is True, "No tracked contact shadows on the current character"
assert s["sole_samples"] > 0 and s["sole_peak"] > 0.4
if s["jump_cm"] > 17:
    assert s["sole_flight"] < 0.06, "ambient contact must lift in a jump"
if len(sys.argv) > 2:

    def image(p):
        return np.asarray(Image.open(p / "frame00003.png").convert("RGB")).astype(float)

    diff = image(Path(sys.argv[2])) - image(r)
    n = np.mean(diff, axis=2)
    y, x = np.where(n > 7)
    h, w = n.shape
    print("darker area", len(y), "bottom", round(np.median(y) / h, 3), "99%", round(np.percentile(n, 99), 3))
    assert len(y) > 600 and np.median(y) / h > 0.5 and np.mean(abs(n[: int(h * 0.25)])) < 0.32
print("PASS: height-aware contact shade")

"""Detect loss of absolute pointer routing or inference on the wrong side of a drag."""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

D = Path(sys.argv[1])
for which in ["grab", "moving", "push"]:
    samples = []
    for key in ["Over", "Hold", "After"]:
        a = np.array(Image.open(D / (which + key + ".png")).convert("RGB"))
        h, w, _ = a.shape
        roi = a[int(0.17 * h) : int(0.82 * h), int(0.30 * w) : int(0.76 * w)].astype(int)
        ink = np.max(abs(roi - [120, 230, 207]), 2) < 16
        y, x = np.where(ink)
        samples.append((len(x), int(np.median(x)) if len(x) else 0, int(np.median(y)) if len(x) else 0))
    print(which, samples)
    assert samples[0][0] > 105 and samples[1][0] > 250
    if which != "push":
        assert abs(samples[1][1] - samples[0][1]) > 20
    if which == "push":
        assert samples[2][0] > 175, "pointer must stay over the athlete after release"
print("PASS: projected hand and real left mouse drag while idle and walking, press/release")

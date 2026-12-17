"""A pool comparison should neither freeze the water nor advance reflections on wall time."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

D = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    pair = [D / (who + "Pool" + k) for k in ("Dry", "Wet")]
    for t in pair:
        q = json.loads((t / "report.json").read_bytes())
        assert q.get("pool_time_lock") is True, "Water motion is not synchronized to the pose"

    def waves(t, i):
        a = cv.imread(str(t / f"frame{i:05d}.png"))
        return a[781:981, 48:460].astype("f")

    err = []
    for k in (3, 7, 10, 14, 18, 23):
        a, b = [waves(t, k) for t in pair]
        err.append(float(np.max(abs(a - b), axis=2).mean()))
    m = float(np.max(abs(waves(pair[0], 1) - waves(pair[0], 22)), axis=2).mean())
    print(who, "A/B wave differences", np.round(err, 2), "motion amplitude", round(m, 2))
    assert m > 3.9 and max(err) < 2.65 and max(err) < 0.31 * m, (
        "Frozen surface or uncontrolled clock on the pool shader"
    )
print("PASS: independently loaded, synchronized pool reflections without static water")

"""One fixed pointer; change only the wheel. The surface must reverse without zooming.
The same test records two quick slaps as distinct inputs, impact blinks, and steady breathing.
"""

from pathlib import Path
import sys, csv, itertools
import numpy as np
from PIL import Image

D = Path(sys.argv[1])
files = sorted((D / "instance/Saved/Measurements").glob("*.csv"))
assert files
rows = list(csv.DictReader(files[-1].open()))


def value(k):
    return np.array([float(r[k]) for r in rows])


for region in ["abdomen"]:
    held = [r for r in rows if r["tool"] == "grab" and r["contact_region"] == "2"]
    assert held
    amounts = [float(t["surface_mm"]) for t in held]
    print("Static pointer signed travel min / max:", min(amounts), max(amounts))
    assert min(amounts) < -7 and max(amounts) > 12, (
        "Grip must be pullable toward the user and pushable back in a single hold"
    )
    assert min(float(t["grip_cm"]) for t in held) < -3 and max(float(t["grip_cm"]) for t in held) > 3
    for a, b in [("startDepth", "depthPull"), ("depthPull", "depthPush"), ("depthPush", "endDepth")]:

        def room(k):
            return np.asarray(Image.open(D / (k + ".png")).convert("RGB")).astype("f")[84:695, 363:520]

        error = float(abs(room(a) - room(b)).mean())
        print("Room edges", a, b, error)
        assert error < 4, "Wheel zoomed instead of changing depth"
    slaps = {r["contact_id"] for r in rows if r["tool"] == "slap"}
    assert len(slaps) == 2, slaps
    for event in slaps:
        hit = [r for r in rows if r["contact_id"] == event]
        assert max(float(r["blink"]) for r in hit) > 0.30
    assert np.abs(np.diff(value("breath"))).max() < 0.018, "Breathing discontinuity when speed changed"
    assert max(value("breath")) > 0.28 and min(value("breath")) < -0.28
    assert np.isfinite(value("grip_cm")).all()
    print("PASS: grab depth changes sign, no camera zoom, separate impulses, blinks and continuous breathing")

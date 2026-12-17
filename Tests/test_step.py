"""Step must advance exactly one 30 Hz inspection frame, even when paused after a moving grab."""

from pathlib import Path
import sys, csv
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
files = sorted((D / "instance/Saved/Measurements").glob("*.csv"))
assert len(files) == 7, ("exports during pause", len(files))
rows = [list(csv.DictReader(p.open())) for p in files]
assert files[0].read_bytes() == files[1].read_bytes(), "Pause did not freeze the simulation"
time = np.array([float(r[-1]["seconds"]) for r in rows])
ticks = np.rint(np.diff(time) * 120).astype(int).tolist()
print("simulated ticks per action", ticks)
assert ticks[:5] == [0, 4, 4, 4, 24] and ticks[-1] > 25, "F5, Step button or 0.35x ignored exact stepping"
x = rows[0][-1]
assert x["tool"] == "grab" and x["held"] == "1" and float(x["surface_mm"]) > 12
for r in rows[2:6]:
    assert r[-1]["contact_id"] == x["contact_id"] and r[-1]["anchor_tri"] == x["anchor_tri"]
    assert r[-1]["held"] == "0"
    assert np.allclose(np.diff([float(q["seconds"]) for q in r]), 1 / 120, atol=1.0e-5)
values = [float(r[-1]["surface_mm"]) for r in rows]
print("normal mm", np.round(values, 3))
assert abs(values[2] - values[0]) > 1.0 and abs(values[-1]) < 0.15 * values[0]
src = lambda n: cv.imread(str(D / (n + ".png")))
mask = np.s_[737:789, 133:239]
assert cv.absdiff(src("frameTwo"), src("playingAgain"))[mask].mean() > 6.0, (
    "Step mode is not visible in the rail"
)
print(
    "PASS: identical frozen exports, key and button stepping, release rebound, slow speed and resumed clock"
)

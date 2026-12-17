"""Detect static fill or a wrong-side response on a pure normal contact segment."""

from pathlib import Path
import sys, csv
import numpy as np

x = Path(sys.argv[1])
rows = list(csv.DictReader((x / "series.csv").open()))
keys = ["surface_mm", "abdomen_y_mm", "grip_cm", "held"]
s, y, g, hold = np.array([[float(r[k]) for k in keys] for r in rows]).T
valid = (hold > 0) & (abs(g) > 3.4)
assert valid.sum() > 53
plus = valid & (g > 0)
minus = valid & (g < 0)
assert min(plus.sum(), minus.sum()) > 24
# Force and inertia can temporarily disagree at an edge. Compare only settled samples.
vectors = []
for mask in [plus, minus]:
    ind = np.where(mask)[0][-22:]
    params = np.mean([s[ind], y[ind]], axis=1)
    vectors.append(params)
    print("Local offset and broader forward response, mm:", params.round(3))
assert vectors[0][0] > 15 and vectors[1][0] < -15
assert vectors[0][1] > 0 and vectors[1][1] < 0, "Broader area moves the other way"
assert np.max(abs(y[-50:])) < 0.38
print("PASS: narrow and broad responses agree on the sign of the load; release settles")

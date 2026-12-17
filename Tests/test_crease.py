"""Compare a fabric grip with and without dynamic surface relief at the identical vertex-driven pose.
New highlights should move with the local contact and disappear on release, not alter the whole shot.
"""

from pathlib import Path
import numpy as np, sys, json, csv
import cv2 as cv

A, B = [Path(k) for k in sys.argv[1:3]]
assert (A / "series.csv").read_bytes() == (B / "series.csv").read_bytes(), (
    "Shading may not drive the simulation"
)
traces = list(csv.DictReader((A / "series.csv").open()))
assert len(traces) == 720
for folder in (A, B):
    m = json.loads((folder / "report.json").read_text())
    assert m["contacts"] == 1 and m["frames"] == 180
    assert m["height"] == 1080 and m.get("glove_frames", 0) == 0
changes = []
for k in [12, 25, 53, 68, 85, 109, 128, 168, 177]:
    a, b = [cv.imread(str(folder / f"frame{k:05d}.png")) for folder in (A, B)]
    err = cv.absdiff(a, b).max(2)
    field = err[310:897, 669:1223]
    far = err[90:728, 484:619]
    local = np.count_nonzero(field > 9)
    changes.append(local)
    print(
        k,
        round(float(traces[k * 4 + 3]["surface_mm"]), 2),
        "mm, changed pixels near",
        local,
        "far",
        int((far > 9).sum()),
    )
    assert np.mean(far) < 1.4
assert changes[3] > 550 and changes[3] > max(changes[0], changes[1], changes[-1]) * 3, (
    "No local knit response to the grab"
)
assert max(changes[-2:]) < max(150, 0.14 * changes[3])
print("PASS: transient local fabric highlights at a matched grip and clean return to rest")

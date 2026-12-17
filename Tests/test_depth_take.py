"""The identical projected anchor must move out and in, then fully settle after release."""

from pathlib import Path
import sys, json, csv
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
report = json.loads((D / "report.json").read_text())
rows = list(csv.DictReader((D / "series.csv").open()))
assert report["bindings_ok"] and report["contacts"] == 1 and report["contact_types"] == 4
assert [r["tool"] for r in rows].count("grab") > 140
ids = {int(r["contact_id"]) for r in rows}
assert ids == {0, 1}
values = lambda k: np.asarray([float(r[k]) for r in rows])
N = values("surface_mm")
depth = values("grip_cm")
active = values("held") > 0
assert N.max() > 13 and N.min() < -13 and N.argmax() < N.argmin()
assert np.max(abs(N[-90:])) < 0.03 and np.sum(active) > 130
assert np.corrcoef(N[active], depth[active])[0, 1] > 0.935
assert (values("contact_region")[active] == 2).all() and (depth[~active] == 0).all()
assert all(r["athlete"] == "Theo" and r["kit"] == "0" for r in rows)
assert len(rows) == report["frames"] * 4
# At the near side view a visible displacement must be confined to the character, not a camera jump.
x, z = np.argmax(N) // 4, np.argmin(N) // 4
frames = [cv.imread(str(D / f"frame{k:05d}.png")) for k in (x, z)]
assert all(f is not None for f in frames)
a, b = frames
delta = cv.absdiff(a, b).max(axis=2)
h, w = delta.shape
# The region callout moves horizontally beside the target, so compare empty
# corners above AND below it on both sides, away from the face and HUD rails.
corners = [
    delta[int(h * top) : int(h * bottom), int(w * lo) : int(w * hi)].mean()
    for top, bottom in ((0.17, 0.33), (0.58, 0.82))
    for lo, hi in ((0.24, 0.31), (0.68, 0.76))
]
center = delta[int(h * 0.18) : int(h * 0.81), int(w * 0.40) : int(w * 0.66)]
print(
    "Grip range (mm):",
    N.max(),
    N.min(),
    "frames",
    x,
    z,
    "centre / corners:",
    center.mean(),
    np.round(corners, 3),
)
assert center.mean() > 3.5 and center.mean() > max(corners) * 3.5 and max(corners) < 2.5
assert abs(N[-1]) < 0.001
print("PASS: physical view and event telemetry show reversible deformation without a camera change")

"""A camera move with the right button must not become a 14 cm tug on left release."""

from pathlib import Path
import sys, csv
import numpy as np
from PIL import Image

R = Path(sys.argv[1])
path = sorted((R / "instance/Saved/Measurements").glob("*.csv"))[-1]
rows = list(csv.DictReader(path.open()))
g = [r for r in rows if r["held"] == "1" and float(r["grip_cm"]) > 4.5]
assert len(g) > 135 and len({r["anchor_tri"] for r in g}) == 1
v = np.asarray([[float(r[k]) for r in g] for k in ("drag_cm", "grip_cm", "surface_mm", "shear_cm")])
print(
    "held length",
    len(g),
    "first and last medians",
    np.median(v[:, 25:50], 1).round(2),
    np.median(v[:, -25:], 1).round(2),
)
a, b = [np.array(Image.open(R / (n + ".png")).convert("RGB")).astype("f") for n in ("grabFront", "heldSide")]
assert abs(a - b)[82:678, 534:976].mean() > 13
assert np.max(v[0]) < 0.3, "Camera movement is being counted as grip motion"
assert np.ptp(v[1]) < 0.001 and np.percentile(v[2], 30) > 9 and np.percentile(v[3], 96) < 0.15
assert abs(float(rows[-1]["surface_mm"])) < 0.03
# A long hand tether after orbit implies unwanted sideways traction even if physics stayed correct.
import cv2 as cv

segment = b[143:525, 382:1148]
mask = (abs(segment - [120, 230, 207]).max(2) < 16).astype("uint8")
st = cv.connectedComponentsWithStats(mask, 8)[2][1:]
assert mask.sum() > 325 and np.max(st[:, 2]) < 90, (
    "After an orbit the marker should stay at the target, not stretch to the old pointer"
)
print("PASS: orbiting with the right mouse button preserves left-held depth and does not apply shear")

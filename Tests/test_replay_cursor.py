"""A repeated push uses an amber pointer while held, not while returning to rest."""

from pathlib import Path
import sys, csv
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
rows = list(csv.DictReader((D / "series.csv").open()))
points = [(k // 4, r) for k, r in enumerate(rows) if k % 4 == 3 and int(r["repeat_of"]) > 0]
assert len(points) > 24
active = [i for i, r in points if int(r["held"])]
passive = [i for i, r in points if not int(r["held"])]
assert len(active) > 18 and len(passive) > 3


def amber(i):
    frame = cv.imread(str(D / f"frame{i:05d}.png"))
    assert frame is not None
    h, w = frame.shape[:2]
    b, g, r = (
        frame[int(0.305 * h) : int(0.745 * h), int(0.356 * w) : int(0.677 * w)].transpose(2, 0, 1).astype("i")
    )
    return np.count_nonzero((abs(r - 255) < 6) & (abs(g - 190) < 10) & (abs(b - 128) < 10))


press = np.array([amber(k) for k in active[2:-2:4]])
release = np.array([amber(k) for k in passive[1:]])
print("Amber pointer area during held / released:", press, release)
assert press.min() > 200
assert release.max() < 100, "The recorded hand remains attached after mouse-up"
print("PASS: replay hand follows the press, then clears the surface to show the rebound")

"""Check timing, movement versus fixed control, and propagating waves in the actual export."""

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

codec = cv.VideoCapture(str(Path(sys.argv[1])))
assert codec.isOpened(), "no counterflow film"
assert abs(codec.get(cv.CAP_PROP_FPS) - 30) < 0.001
at = []
for i in range(240):
    ok, image = codec.read()
    assert ok and image.shape == (810, 1440, 3)
    at.append([image[206:626, x : x + 650, ::-1] for x in (56, 734)])
assert not codec.read()[0]
for k in (0, 1):

    def centre(i, k=k):
        a = at[i][k]
        rows, cols = np.where((a[:, :, 0] > 200) & (a[:, :, 1] < 190) & (a[:, :, 2] < 90))
        assert len(rows) > 500
        return np.mean(cols)

    delta = centre(134) - centre(14)  # frame-end positions at 4.5 and 0.5 seconds
    expected = 96 * 4 * 650 / 644 if k else 0
    assert abs(delta - expected) < 1, (delta, expected)

    def motion(i, j, k=k):
        mask = np.zeros(at[0][k].shape[:2], bool)
        mask[70:155, 250:395] = True
        return np.mean(np.abs(at[i][k][mask].astype(float) - at[j][k][mask]))

    assert motion(8, 75) > (7 if k == 0 else 0.1)
    assert motion(149, 168) > 2, (k, motion(149, 168))
print("PASS real fields: 240 frames; one moving section, one held; two radiated impacts")

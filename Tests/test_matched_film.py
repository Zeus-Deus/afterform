"""Verify the two camera exports, then compare decoded recording pairs to the source areas."""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

T = Path(sys.argv[1])
out = Path(sys.argv[2])
assert out.exists(), out
v = cv.VideoCapture(str(out))
assert v.isOpened() and abs(v.get(cv.CAP_PROP_FPS) - 30) < 0.001
assert int(v.get(cv.CAP_PROP_FRAME_COUNT)) == 360
records = []
for i in range(360):
    ok, f = v.read()
    assert ok and f.shape == (1064, 1520, 3)
    if i % 15 == 7:
        for k, mode in enumerate(("SoloBare", "SoloNeural")):
            ref = cv.imread(str(T / mode / f"frame{i:05d}.png"))[115:843, 381:1031]
            clip = f[179:907, 40 + k * 762 : 690 + k * 762]
            diff = cv.absdiff(
                cv.cvtColor(ref, cv.COLOR_BGR2GRAY), cv.cvtColor(clip, cv.COLOR_BGR2GRAY)
            ).mean()
            assert diff < 4.2, (i, k, diff)
            records.append(diff)
assert not v.read()[0]
v.release()
print(
    "PASS: full 360-frame decode and",
    len(records),
    "source crops; maximum luma error",
    round(max(records), 2),
)

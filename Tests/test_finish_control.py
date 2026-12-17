"""Independent same-finish launch is a negative control for the local texture test."""

from pathlib import Path
import sys
import cv2 as cv
from finish_signal import measure

D = Path(sys.argv[1])
ref = Path(sys.argv[2])
count = 0
for kit in (0, 4):
    for i in (19, 25, 33, 40):
        f = f"frame{kit * 45 + i:05d}.png"
        clean, wet, dry = [cv.imread(str(g / f)) for g in (D / "KitsCleanLumen", D / "KitsWetLumen", ref)]
        assert not measure(clean, clean)[0]
        ok, n, energy = measure(clean, dry)
        print("control", kit, i, n, energy, ok)
        assert not ok, "Independent dry repeats registered as wet"
        ok, n, energy = measure(wet, dry)
        print("finish", kit, i, n, energy, ok)
        assert ok, "Wet finish was not detected with the new control"
        count += 1
assert count == 8
print(
    "PASS: cross-launch optical test rejects identical and independently rerendered dry frames, accepts actual wet finish"
)

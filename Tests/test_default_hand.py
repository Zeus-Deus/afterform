"""A new desktop user should see an actual lit hand: first hover, switch to compact, then back."""

from pathlib import Path
import sys, numpy as np
from PIL import Image

R = Path(sys.argv[1])
get = lambda t: np.asarray(Image.open(R / (t + ".png")).convert("RGB")).astype("i")
large, small = get("gloveBefore"), get("smallBefore")


def affected(on, off):
    err = abs(on - off).max(2)[239:472, 692:1045]
    return int((err > 28).sum())


a = affected(large, get("gloveClear"))
b = affected(small, get("smallClear"))
print("first hover vs compact occlusion, pixels:", a, b)
assert a > 1050 and 375 < b < 1040 and a > b * 1.65, "First hover is not the spatial hand"
assert np.abs(get("gloveBack") - large)[229:486, 691:1026].mean() < 3.0
print("PASS: first hover in 3D, compact alternative and immediate return")

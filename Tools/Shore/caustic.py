"""Bake periodic light concentration from rays refracted by a random band-limited heightfield."""

from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.ndimage import gaussian_filter

rng = np.random.default_rng(41309)
N = 3072
x, y = np.meshgrid(np.arange(N, dtype="f"), np.arange(N, dtype="f"))
a = np.zeros_like(x)
for scale, amount in [(8, 2.1), (14, 1.3), (25, 0.54), (33, 0.12)]:
    n = rng.normal(size=(scale, scale)).astype("f")
    a += cv.remap(n, x * (scale / N), y * (scale / N), cv.INTER_CUBIC, borderMode=cv.BORDER_WRAP) * amount
v = np.zeros_like(a)
for i in [-1, 0, 1]:
    d = 2450 * (1 + 0.024 * i)
    u = (x + d * (np.roll(a, 1, 1) - np.roll(a, -1, 1))).round().astype("i") % N
    t = (y + d * (np.roll(a, 1, 0) - np.roll(a, -1, 0))).round().astype("i") % N
    v += np.bincount((u + N * t).ravel(), minlength=N * N).reshape(N, N)
v = cv.resize(v / 3, (1024, 1024), interpolation=cv.INTER_AREA)
v = gaussian_filter(v, 0.93, mode="wrap")
# Mid-grey is approximately uniform illumination. Repeated sampling at other angles breaks repetition.
img = np.uint8(np.clip((v / 4) ** 0.48 * 255, 0, 255))
assert cv.imwrite(str(Path(__file__).resolve().parents[2] / "SourceArt/Shore/Rays.png"), np.dstack([img] * 3))
print("ray quartiles", np.percentile(img, [1, 50, 90, 99]))

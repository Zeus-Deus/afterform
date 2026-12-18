"""Photo QA for the standard front tracking plate, 16:9. Use the same time and camera for each revision."""

from pathlib import Path
import sys, cv2 as cv, numpy as np

p = Path(sys.argv[1])
r = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
mid = []
dark = []
high = []
for t in (3.4, 4.0, 5.0, 6.2, 7.4, 8.5, 10.25):
    i = np.argmin(abs(r["time_s"] - t))
    im = cv.imread(str(p / ("frame%05d.png" % i)), cv.IMREAD_GRAYSCALE)
    h, w = im.shape
    assert abs(w / h - 16 / 9) < 0.02
    a = im[round(h * 0.135) : round(h * 0.62), round(w * 0.424) : round(w * 0.576)]
    mid.append(np.percentile(a, 50))
    dark.append((a < 15).mean())
    high.append((a > 247).mean())
print(
    p.name,
    "central exposure across steps (sRGB)",
    np.array(mid).round(1),
    "shadows",
    np.round(dark, 3),
    "highlights",
    np.round(high, 4),
)
assert np.median(mid) > 78 and min(mid) > 59 and np.max(dark) < 0.09 and np.max(high) < 0.024, (
    "check character exposure, bounce or light balance"
)

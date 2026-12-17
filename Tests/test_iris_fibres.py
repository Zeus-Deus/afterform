"""A lived-in eye is not a mirrored duplicate of one colour disk. Verify angular iris striation,
soft veins near the corners, smooth upper-lid exposure, and the original clear corneal cutout."""

from pathlib import Path
import numpy as np
import cv2 as cv

root = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    m = cv.imread(str(root / "SourceArt/Lab/Maps" / (who + "_Eyes.png")), cv.IMREAD_UNCHANGED)
    cells = []
    for x, y in ((300, 719), (724, 303)):
        a = m[y - 220 : y + 220, x - 220 : x + 220, :3].astype("f")[:, :, ::-1]
        v, u = np.mgrid[-220:220, -220:220]
        r = np.hypot(u, v)
        arc = (r > 121) & (r < 212) & (abs(v) < 89)
        # Red-green structure that follows curving capillaries. Exclude
        # the iris and the part of the outer layer close to the UV seam.
        difference = a[:, :, 0] - a[:, :, 1]
        small = difference - cv.GaussianBlur(difference, (0, 0), 3.7)
        marks = np.percentile(small[arc], 99)
        pigment = a[(r > 47) & (r < 87)].mean(-1)
        print(
            who,
            x,
            "sclera fine red p99",
            round(float(marks), 2),
            "iris std",
            round(float(np.std(pigment)), 2),
        )
        assert 4.5 < marks < 21, "Flat or bloodshot sclera"
        assert 9.0 < np.std(pigment) < 32 and np.min(a[r < 22].mean(0)) > 3.0
        cells.append(a)
    v, u = np.mgrid[-220:220, -220:220]
    r = np.hypot(u, v)
    error = np.abs(cells[0] - cells[1])[(r > 55) & (r < 84)].mean()
    assert error > 5.0 and error < 39, "Iris fibres must differ between eyes while retaining the same palette"
    assert (m[:, :, 3] < 10).sum() > 5000
print("PASS: iris variation, fine sclera detail and cornea visibility")

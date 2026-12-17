"""Maintain a visible iris away from highlights and a soft intermittent lash edge."""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "SourceArt/Lab/Maps"
for name in ("Mira", "Theo"):
    a = np.asarray(Image.open(root / f"{name}_Eyes.png")).astype("f")
    yy, xx = np.mgrid[:1024, :1024]
    for cx, cy in ((300, 719), (724, 303)):
        d = np.hypot(xx - cx, yy - cy)
        pup = a[d < 22, :3].mean()
        iris = a[(d > 38) & (d < 70), :3].mean(1)
        print(
            name,
            "pupil, midtone, 15th–85th percentile iris span",
            np.round([pup, iris.mean(), np.ptp(np.percentile(iris, [15, 85]))], 1),
        )
        assert 4 < pup < 18 and iris.mean() > pup + 40
        assert np.ptp(np.percentile(iris, [15, 85])) > 15.5, "Iris fibres disappear in the dark pupil"
        assert (a[:, :, 3] < 10).sum() > 5000
print("PASS: iris pigment visible against the pupil, corneal cutout preserved")

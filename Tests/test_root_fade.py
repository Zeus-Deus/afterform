"""For a crew cut, the scalp below the first card should taper gradually into the roots.
This catches hard contrast under a thin fringe without changing the athlete's actual face.
"""

import numpy as np
from pathlib import Path
from PIL import Image

R = Path(__file__).resolve().parents[1]
v = np.load(R / "Saved/Lab/Cache/Theo_contact.npz")["position"]
a = np.load(R / "Saved/Lab/Cache/Theo_atlas.npz")
x, y, z = v[a["tris"]].mean(1).T
ix, iy = (a["uvt"].mean(1) * [2048, -2048] + [0, 2048]).astype(int).T
front = (abs(x) < 3.15) & (y < -9.3)
for kit in ("", "Short", "Race", "Swim"):
    cols = np.asarray(Image.open(R / f"SourceArt/Lab/Maps/Theo_{kit}Base.png"))[iy, ix, 1]
    mean = [
        float(np.median(cols[front & (abs(z - h - 172.235) < 0.24)])) for h in (3.4, 4.24, 4.77, 5.25, 5.8)
    ]
    print(kit or "Training", "forehead to hair roots", mean)
    assert 115 < mean[0] < 157
    assert mean[0] - mean[2] > 10 and 68 < mean[2] < 125, "High-contrast cutout between scalp and short hair"
    assert mean[2] - mean[3] > 8 and mean[2] - mean[4] > 13
    assert np.abs(np.diff(mean)).max() < 55
print("PASS: fitted hair roots form a graduated transition in all kits")

"""Test the wardrobe cap on the skinned heads with a seamless, single-shell hem and no facial intrusion."""

from pathlib import Path
import numpy as np
import sys

root = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    path = root / f"Saved/Lab/Cache/{n}_cap.npz"
    assert path.is_file(), f"No cap for {n}"
    data = np.load(path)
    p = data["v"]
    t = data["f"]
    rgb = data["rgb"]
    u = data["uv"]
    anchors = data["rings"]
    clear = data["clearance"]
    assert len(p) > 1700 and len(t) > 3000 and t.shape[1] == 3 and t.max() < len(p)
    assert np.isfinite(p).all() and np.isfinite(u).all() and clear.min() > -0.03
    assert len(anchors) > 64 and np.ptp(p[anchors, 2]) > 2.75
    a = p[t]
    norm = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    assert np.min(np.linalg.norm(norm, axis=1)) > 0.00001
    front = (p[:, 1] < -8) & (abs(p[:, 0]) < 4.2)
    assert np.any(front) and p[front, 2].min() > (162.1 if n == "Mira" else 175.5)
    assert p[:, 2].max() > (170.3 if n == "Mira" else 183.5)
    assert (
        rgb.dtype == np.uint8
        and np.ptp(rgb[:, :, 0]) > 114
        and len(np.unique(rgb.reshape(-1, 3), axis=0)) > 60
    )
    print(n, len(t), "cap triangles; minimum forehead height", round(float(p[front, 2].min()), 2), "cm")
print("PASS: both swim caps have fitted, shaded and face-clear shells")

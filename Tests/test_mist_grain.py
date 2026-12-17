"""Prevent a broad horizontal tide mark across the shirt. Inspect in 3D, not in UV image rows."""

from pathlib import Path
import numpy as np
import cv2 as cv

root = Path(__file__).resolve().parents[1]
cache = root / "Saved/Lab/Cache"
for who in ("Mira", "Theo"):
    data = np.load(cache / (who + "_atlas.npz"))
    p = np.load(cache / (who + "_contact.npz"))["position"][data["tris"]].mean(1)
    u, v = (data["uvt"].mean(1) * [4096, -4096] + [0, 4096]).astype(int).T
    film = cv.imread(str(root / "SourceArt/Pool" / (who + "Mist.png")), cv.IMREAD_UNCHANGED)[v, u, 3] / 255.0
    x, y, z = p.T
    for label, valid in [("front", y < 0), ("back", y > 0)]:
        sel = (abs(x) < 14.0) & (z > 92) & (z < 134) & valid
        Z = z[sel]
        L = film[sel]
        q = np.arange(92.0, 134.0, 0.75)
        V = np.array(
            [L[(Z > h) & (Z < h + 0.75)].mean() for h in q if np.count_nonzero((Z > h) & (Z < h + 0.75)) > 6]
        )
        print(
            who,
            label,
            "local variation",
            round(float(np.std(L)), 3),
            "row variation",
            round(float(np.std(V)), 3),
            "row range",
            round(float(np.ptp(np.percentile(V, [8, 92]))), 3),
        )
        assert len(V) > 41 and 0.061 < np.std(L) < 0.135 and 0.4 < np.mean(L) < 0.59
        assert np.std(V) < 0.031 and np.ptp(np.percentile(V, [8, 92])) < 0.09, (
            "Water film is striped across the suit"
        )
print("PASS: irregular film with no strong horizontal bands, both sides of both athletes")

"""Check every native strand and the segment interiors near the ear, not just its root."""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    data = np.load(R / "Saved/Lab/Cache" / (who + "_groom.npz"))
    p = data["p"]
    zone = data["zone"]
    cz = 158.837 if who == "Mira" else 172.235
    # Ear keep-out measured from the pinna and upper helix in the actual neutral head.
    errs = np.zeros(len(p), bool)
    for t in (0.0, 0.333, 0.667, 1.0):
        x, y, z = np.moveaxis((1.0 - t) * p[:, :-1] + t * p[:, 1:], -1, 0)
        near = (np.abs(x) > 7.1) & (y > -6.34) & (y < -2.10)
        ear = near & (z < cz + (0.72 if who == "Mira" else 1.06) - 0.223 * (y + 4.46) ** 2) & (z > cz - 5.01)
        errs |= ear.any(1)
    print(who, int(errs.sum()), "fibres crossing the ear; affected regions", np.bincount(zone[errs]).tolist())
    assert not errs.any(), "A temple or lower root touches the visible ear"
    for sign in (-1, 1):
        root = p[:, 0, :]
        temple = (root[:, 0] * sign > 5.95) & (root[:, 1] < -6.49) & (np.abs(root[:, 2] - cz) < 2.33)
        assert temple.sum() > 120, "Removing ear strays must not empty the whole temple"
    if who == "Mira":
        front = (zone == 0) & (abs(p[:, 0, 0]) < 3.0)
        sweep = p[front, 9, 0] - p[front, 0, 0]
        print("Forelock 5/50/95% horizontal sweep", np.round(np.percentile(sweep, [5, 50, 95]), 2))
        assert np.std(sweep) > 0.49, "Hair too uniformly vertical near the brow"
print("PASS: ear clearance, full temple coverage and gently varying sweep")

"""Catch blocky corners and isolated flyaways in the hero camera's projected profile."""

from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d

R = Path(__file__).resolve().parents[1]
for n in ("Theo", "Mira"):
    data = np.load(R / "Saved/Lab/Cache" / (n + "_tailor.npz"))
    p = data["p"]
    fringe = p[data["fringe"]]
    x, y, z = fringe.T
    first = data["added"][data["slot"] == 4].min()
    hair = p[first:].reshape(-1, 8, 2, 3)
    center = hair.mean(2)
    if n == "Theo":
        xbins = np.linspace(-4.9, 4.9, 49)
        mins = np.array([z[(abs(x - q) < 0.36) & (y < -9)].min() for q in xbins])
        height = mins - 172.235
        step = abs(np.diff(mins)).max()
        sides = np.mean(height[abs(xbins) > 4.1])
        middle = np.mean(height[abs(xbins) < 1.9])
        print(n, "root centre and sides, largest step (cm)", np.round([middle, sides, step], 3))
        assert 4.1 < middle < 5.8 and 0.09 < sides - middle < 1.17, (
            "Front rises above the temples, giving the impression of a helmet"
        )
        assert step < 0.79, "Stair steps in fringe"
        gate = (abs(center[:, 0, 0]) < 4.2) & (center[:, 0, 1] < -9) & (center[:, 0, 2] < 178.2)
        trajectories = center[gate]
        flow = np.median(
            (trajectories[:, -1, 0] - trajectories[:, 0, 0])
            / (trajectories[:, -1, 2] - trajectories[:, 0, 2])
        )
        assert len(trajectories) > 39 and -0.92 < flow < -0.24, (
            "Front fibres should have a lateral comb direction"
        )
    width = np.linalg.norm(hair[:, :, 1] - hair[:, :, 0], axis=2)
    print(n, "95th percentile fibre width in mm", np.round(np.percentile(width[:, 0], 95) * 10.0, 3))
    assert np.percentile(width[:, 0], 95) * 10.0 < 0.335, "Overly coarse individual strands on the crown"
print("PASS: crown fibre gauge, temple shape and comb direction")

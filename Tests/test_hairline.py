"""Eliminate dark, unsupported spikes on the forehead without dropping the crown volume."""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    data = np.load(R / f"Saved/Lab/Cache/{n}_tailor.npz")
    p = data["p"]
    new = data["added"][data["slot"] == 4]
    hair = p[new.min() :].reshape(-1, 8, 2, 3)
    mid = hair.mean(2)
    width = np.linalg.norm(hair[:, :, 1] - hair[:, :, 0], axis=2)
    front = (mid[:, 0, 1] < -9) & (mid[:, 0, 2] < (167.4 if n == "Mira" else 177.8))
    print(
        n,
        len(mid),
        "wisps; front",
        int(front.sum()),
        "median full root width mm",
        round(float(np.median(width[front, 0]) * 10), 3),
    )
    assert len(mid) > 300 and 40 < front.sum() < 170, (
        "hairline should be a transition, not a row of sharp fringe"
    )
    assert np.median(width[front, 0]) * 10 < 0.22, "too much contrast in the hairline"
    assert np.max(np.linalg.norm(mid[:, 1:] - mid[:, :-1], axis=2)) < 1.32, "isolated stretched ribbon"

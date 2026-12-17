"""Physical and statistical checks for the local finite-element teaching set."""

import numpy as np
from pathlib import Path

r = Path(__file__).resolve().parents[2]
tag = r / "Saved/Lab/Cache/tissue.npz"
assert tag.exists(), "no simulated samples"
d = np.load(tag)
x = d["x"]
w = d["freq"]
a = d["participation"]
assert len(x) >= 1000 and w.shape[1] >= 20
assert np.isfinite(w).all() and np.isfinite(a).all() and (w > 0).all()
dc = (a / (w[:, None, :] ** 2)).sum(2)
assert (dc > 0).all()
for reg in range(5):
    mask = x[:, reg + 3] > 0.5
    assert mask.sum() >= 200
    for i, sense in enumerate([1, -1, -1]):
        corr = np.corrcoef(x[mask, i], np.log(dc[mask, 2]))[0, 1]
        assert corr * sense > 0.06, (i, reg, corr)
    print(
        "region",
        reg,
        "count",
        mask.sum(),
        "1 g static deflection [cm], p10/50/90",
        np.round(np.percentile(dc[mask] * 981, [10, 50, 90], axis=0), 3).tolist(),
    )
print("PASS: positive compliance, stable modes, increasing size and restraint response")

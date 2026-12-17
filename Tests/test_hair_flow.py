"""A carved edge is not a hairstyle. Check that the softer hairline is represented in 3D.
All positions are in the FBX's authoring cm; verify both temple sides independently.
"""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    data = np.load(R / f"Saved/Lab/Cache/{n}_tailor.npz")
    p = data["p"]
    top = data["added"][data["slot"] == 4].min()
    ribbons = p[top:].reshape(-1, 8, 2, 3)
    q = ribbons.mean(2)
    w = np.linalg.norm(ribbons[:, :, 0] - ribbons[:, :, 1], axis=2) * 10
    x, y, z = q[:, 0].T
    z = z - (158.837 if n == "Mira" else 172.235)
    side = (y < -4.1) & (z < 5.25) & (z > -1.9)
    counts = [np.count_nonzero(side & (sign * x > 6.35)) for sign in (-1, 1)]
    crown = (z > 7) & (y < -9.0)
    print(n, "temple counts", counts, "forward crown", int(crown.sum()), "total ribbons", len(x))
    assert min(counts) > 60, "Solid card edge, few individual strands along the temples"
    assert crown.sum() > 310, "Not enough independent breakup on the forward crown"
    assert 1350 < len(x) < 4500 and np.all(w[:, 0] > w[:, -1])
    assert np.percentile(w[:, 0], 95) < 0.335 and np.median(w[side, 0]) < 0.23
    assert np.isfinite(q).all() and np.linalg.norm(np.diff(q, axis=1), axis=2).max() < 1.32
    for sign in (-1, 1):
        sel = q[side & (sign * x > 6.35)]
        assert np.ptp(sel[:, 0, 2]) > 2.2 and np.ptp(sel[:, 0, 1]) > 1.3
        assert np.median(sel[:, -1, 1] - sel[:, 0, 1]) > 0.25, "Combed against the adjacent hairstyle"
print("PASS: independent left and right temple texture, tapered fibres, crown coverage and stroke length")

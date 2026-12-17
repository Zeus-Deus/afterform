"""Keep the fringe clear of brows, tapered at the temples and seated against the forehead.
Test the fitted surface separately from the short secondary fibre ribbons.
"""

from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

root = Path(__file__).resolve().parents[1]
for n in ("Mira", "Theo"):
    a = np.load(root / f"Saved/Lab/Cache/{n}_tailor.npz")
    p = a["p"]
    hair = p[a["fringe"]] if "fringe" in a.files else None
    if hair is None:
        d = np.load(root / f"Saved/Lab/Cache/{n}_extras.npz")
        hair = p[np.unique(d["f"][d["materials"] == 4])]
    scalp = p[:53514]
    eye = 158.837 if n == "Mira" else 172.235
    lid = (np.abs(hair[:, 0]) < 5.0) & (hair[:, 1] < -9.2)
    front = hair[lid]
    zmin = np.min(front[:, 2]) - eye
    central = front[(abs(front[:, 0]) < 4.2) & (front[:, 2] < eye + 6.6)]
    print(n, "fringe height above eye cm", round(float(zmin), 3), "front vertices", len(front))
    assert zmin > 3.32, "Sharp leaf clumps almost touching the eyebrow"
    if n == "Theo":
        assert len(central) > 30
        low = central[central[:, 2] < eye + 5.25]
        d = cKDTree(scalp).query(low)[0]
        print(n, "lower fringe gap cm", np.percentile(d, [5, 50, 95]).round(3))
        assert np.median(d) < 0.66 and np.max(d) < 1.20, "Fringe floats away from the head"
        assert 3.32 < zmin < 5.20
    assert p[:, 2].max() < (172 if n == "Mira" else 187.0)
print("PASS: forehead clearance and hairline seat")

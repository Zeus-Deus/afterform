"""Hair only: compare card placement and fitted volume to the last art reference.

This test needs a copy of the preceding workspace's Saved/Lab/Cache.
The ordinary release test suite checks the resulting absolute fit separately.
"""

from pathlib import Path
import sys
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "Tools/Lab"))
from strands import Head, unit

base = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    ref = np.load(base / (who + "_tailor.npz"))
    fit = np.load(root / "Saved/Lab/Cache" / (who + "_tailor.npz"))
    extras = np.load(root / "Saved/Lab/Cache" / (who + "_extras.npz"))
    hair = extras["f"][extras["materials"] == 4]
    cards = fit["added"][fit["slot"] == 4]
    ids = np.unique(np.vstack((hair, cards)))
    p = fit["p"]
    q = ref["p"]
    for key in ["w", "added", "uv", "slot", "fringe", "look", "up", "centres", "legs"]:
        assert np.array_equal(fit[key], ref[key]), (who, key)
    rest = np.ones(len(p), bool)
    rest[ids] = False
    assert np.array_equal(q[rest], p[rest]), "Changes outside the supported hair layers"
    head = Head(who)
    v = unit(q[ids] - head.origin)
    skin, _ = head.support(v)
    before = np.linalg.norm(q[ids] - head.origin, axis=-1) - skin
    after = np.linalg.norm(p[ids] - head.origin, axis=-1) - skin
    reduction = before - after
    assert (after[(before > 0.12) & (before < 2.8)] > 0.101).all(), "Shell driven below the scalp"
    assert np.max(abs(reduction[before < 0.105])) < 0.001, "Embedded roots or fine margin moved"
    assert np.max(abs(reduction)) < 0.89
    lift = v[:, 2]
    side = abs(v[:, 0])
    front = -v[:, 1]
    crown = (lift > 0.78) & (before > 0.47)
    temple = (side > 0.71) & (lift > 0.13) & (lift < 0.72) & (before > 0.51)
    for label, region in [("crown", crown), ("temple", temple)]:
        if label == "temple" and who == "Mira":
            continue
        med = np.median(reduction[region])
        print(who, label, region.sum(), "median mm closer to scalp", round(med * 10, 3))
        assert region.sum() > 70 and med > (0.055 if who == "Mira" else 0.17), (
            "Full shell still pushes all the strands into a continuous dome"
        )
    if who == "Mira":
        tail = q[ids, 2] < 153
        assert np.array_equal(p[ids][tail], q[ids][tail]), "The tied tail must stay unchanged"
    for tri in [hair, cards]:

        def normals(pos):
            a, b, c = np.moveaxis(pos[tri], 1, 0)
            return np.cross(b - a, c - a)

        n0 = normals(q)
        n1 = normals(p)
        mask = np.linalg.norm(n0, axis=1) > 1.0e-7
        dot = (unit(n0[mask]) * unit(n1[mask])).sum(1)
        print(who, len(tri), "minimum normal agreement", round(dot.min(), 4))
        assert (dot > 0.03).all(), "A hairstyle triangle folded over"
print("PASS: slimmer foundation and cards, soft margin, unchanged rig, face, clothing and tail")

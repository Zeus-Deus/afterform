"""Guide-space quality gate before Alembic: centimetres, root burial, measured curve length and sweep."""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    f = R / "Saved/Lab/Cache" / (who + "_groom.npz")
    assert f.exists(), "No full strand layer for " + who
    data = np.load(f)
    points = data["p"]
    r = data["radius"]
    labels = data["zone"]
    gap = data["root_gap"]
    height = data["height"]
    assert points.shape[1:] == (20, 3) and np.isfinite(points).all() and len(points) > 26000
    assert r.shape == points.shape[:2] and r.max() < 0.015 and r.min() > 0
    assert (r[:, -1] < r[:, 4] * 0.46).all()
    assert np.min(gap) > -0.16 and np.max(gap) < -0.003, "Floating follicle"
    assert height.max() < 1.38 and height.min() > -0.03, "Strands float off the fitted hairstyle"
    seg = np.linalg.norm(np.diff(points, axis=1), axis=2)
    length = seg.sum(1)
    assert 0.50 < length.min() and length.max() < 20 and seg.max() < 1.65
    assert np.min(points[:, :, 2]) > (148.0 if who == "Mira" else 162.0)
    for i, desc in enumerate(("front", "top", "side", "rear", "vellus")):
        sel = labels == i
        assert sel.sum() > 920
        a = points[sel]
        flow = a[:, -1] - a[:, 0]
        if i in (0, 1):
            if who == "Mira":
                assert np.median(flow[:, 1]) > 2.25, "Tied hair should sweep backward"
            else:
                assert np.median(flow[:, 0]) < -0.5, "Crop should break to the side"
        print(
            who,
            desc,
            int(sel.sum()),
            "length p15/50/85",
            np.round(np.percentile(length[sel], [15, 50, 85]), 2),
        )
    print(
        who,
        len(points),
        "strands; max segment",
        round(float(seg.max()), 3),
        "cm; median diameter",
        round(float(20 * np.median(r[:, 5])), 3),
        "mm",
    )
print("PASS: rooted, tapered guides follow scalp and crown, no overlong or detached strands")

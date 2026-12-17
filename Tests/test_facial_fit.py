"""Authoring-only Embree measurements of rendered brow hairs and temple clearance.
Use the actual triangle UVs, not the invisible outskirts of rectangular cards.
"""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "Tools/Lab"))
from fittings import rays, unit, EmbreeScene, TriangleMesh

C = R / "Saved/Lab/Cache"
for name in ("Mira", "Theo"):
    female = name == "Mira"
    ref = 158.837 if female else 172.235
    data = np.load(C / (name + "_extras.npz"))
    fit = np.load(C / (name + "_tailor.npz"))
    p = fit["p"]
    f = data["f"]
    m = data["materials"]
    g = f[m == 0]
    skin = rays(p, g)
    rng = np.random.default_rng(2160)
    t = rng.integers(0, (m == 2).sum(), 22000)
    w = rng.dirichlet([1.0, 1.0, 1.0], len(t))
    brow = np.einsum("ij,ijk->ik", w, p[f[m == 2][t]])
    ix, iy = (np.einsum("ij,ijk->ik", w, data["uv"][m == 2][t]) * [512, -512] + [0, 512]).astype(int).T
    ink = np.asarray(Image.open(R / ("SourceArt/Lab/Maps/" + name + "_Eyebrows.png")))[iy, ix, 3] > 72
    x, y, z = brow[ink].T
    gap = 10.0 * (skin(x, z, 1) - y)
    assert len(x) > 1000
    print(
        name,
        "brow standoff mm",
        np.percentile(gap, [0, 2, 10, 50, 90, 98, 100]).round(3),
        "clipping",
        round(float((gap < 0.0).mean()), 3),
    )
    assert np.mean(gap < 0.0) < 0.012 and 0.14 < np.median(gap) < 1.02 and np.percentile(gap, 99) < 1.62, (
        "Cutout below the skin or floating above the brow"
    )
    head = p[fit["fringe"]]
    x, y, z = head.T
    h = z - ref
    origin = np.array([0.0, -5.0 if female else -5.47, ref + 1.1])
    D = unit(head - origin)
    sc = EmbreeScene()
    mesh = TriangleMesh(sc, p.astype("f"), g.astype("i"))
    d0 = 23.0 - sc.run((origin + 23.0 * D).astype("f"), (-D).astype("f"), query="DISTANCE")
    depth = np.linalg.norm(head - origin, axis=1) - d0
    mask = (y < -7.65) & (h > 0.90) & (abs(x) > 5.63) & (h < 5.7)
    if female:
        mask |= (h < 7.55) & (h > 4.5) & (abs(x) < 5.4) & (y < -9.0)
    assert mask.sum() >= 12
    print(
        name,
        "lower temple standoff in mm",
        np.percentile(10.0 * depth[mask], [0, 25, 50, 80, 95, 100]).round(2),
    )
    assert np.percentile(depth[mask], 95) < 0.53, "Separated temple sheet"
    assert np.percentile(depth[mask], 5) > -0.075
print("PASS: brow and hair edges sit close to the skin on both athletes")

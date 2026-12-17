"""Independent upper facial movement must come from the fitted brow and the surrounding surface.
Evaluate pressure, surprise and release in combination with the actual eyelid shape.
"""

from pathlib import Path
import numpy as np
import sys
from PIL import Image

root = Path(__file__).resolve().parents[1]
cache = root / "Saved/Lab/Cache"
sys.path.insert(0, str(root / "Tools/Lab"))
from fittings import rays

for who in ("Mira", "Theo"):
    d = np.load(cache / (who + "_extras.npz"))
    fit = np.load(cache / (who + "_tailor.npz"))
    p = fit["p"][: len(d["p"])]
    path = cache / (who + "_brow.npz")
    assert path.is_file(), "Both brows remain fixed during exertion, attention shifts and blinks"
    left, right = [np.load(path)[k] for k in ("BrowL", "BrowR")]
    brow = d["f"][d["materials"] == 2]
    face = d["f"][d["materials"] == 0]
    ids = np.unique(brow)
    x, y, z = p.T
    cz = fit["centres"][0, 2]
    for sign, field in [(1, left), (-1, right)]:
        assert p.shape == field.shape and np.isfinite(field).all()
        assert not field[(x * sign <= 0) | (z < cz + 0.30) | (z > cz + 4.6) | (abs(x) > 6.35)].any()
        assert not field[d["f"][~np.isin(d["materials"], [0, 2])]].any(), "Non-brow accessory affected"
        moving = np.linalg.norm(field, axis=1)
        peak = moving[ids[x[ids] * sign > 0]].max()
        print(
            who, sign, "peak motion mm", round(float(10 * peak), 2), "affected vertices", (moving > 0).sum()
        )
        assert 0.098 < peak < 0.25 and (moving > 0.002).sum() > 78
    rng = np.random.default_rng(2160)
    t = rng.integers(0, len(brow), 12000)
    w = rng.dirichlet([1.0, 1.0, 1.0], len(t))
    ix, iy = (
        (np.einsum("ij,ijk->ik", w, d["uv"][d["materials"] == 2][t]) * [512, -512] + [0, 512]).astype(int).T
    )
    ink = np.asarray(Image.open(root / "SourceArt/Lab/Maps" / (who + "_Eyebrows.png")))[iy, ix, 3] > 72
    arc = np.load(cache / (who + "_lid_arc.npy"))
    moving = np.linalg.norm(left + right, axis=1)[face].max(1) > 0.0
    triangles = face[moving]

    def normals(q):
        a, b, c = np.moveaxis(q[triangles], 1, 0)
        return np.cross(b - a, c - a)

    for blink in [0.0, 0.5, 1.0]:
        base = p + (1.0 - blink) * arc + blink * d["blink"]
        normals0 = normals(base)
        for w0, w1 in [(0.0, 0.0), (0.85, 0.2), (-0.58, -0.54), (-0.53, 0.81), (1.0, 1.0)]:
            q = base + left * w0 + right * w1
            agreement = (normals0 * normals(q)).sum(1) / np.maximum(1e-14, (normals0**2).sum(1))
            assert 0.32 < np.min(agreement) and np.max(agreement) < 1.9, (
                who,
                blink,
                w0,
                w1,
                agreement.min(),
                agreement.max(),
            )
            xx, yy, zz = np.einsum("ij,ijk->ik", w, q[brow[t]])[ink].T
            gap = 10 * (rays(q, face)(xx, zz, 1) - yy)
            assert (
                (gap < 0.0).mean() < 0.022 and 0.14 < np.median(gap) < 1.13 and np.percentile(gap, 99) < 1.74
            ), (who, blink, w0, w1, np.percentile(gap, [1, 50, 99]))
    print(
        "PASS:", who, "left/right control, full lid sweep, no floating pigment, clothes and eyes unaffected"
    )

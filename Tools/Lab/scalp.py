"""Trim the crown support and its narrow ribbons as a single radial volume.
Run immediately after the initial tailoring pass and before rebuilding curves.
Body positions, hairline, eye coverage, shading normals, UVs and weights are not repainted.
"""

from pathlib import Path
import numpy as np
from strands import Head, smooth, unit, CACHE


def fit(name, reference=None):
    path = CACHE / (name + "_tailor.npz")
    src = Path(reference) / path.name if reference else path
    with np.load(src) as data:
        values = {key: data[key] for key in data.files}
    head = Head(name)
    base = np.load(CACHE / (name + "_extras.npz"))
    hair = base["f"][base["materials"] == 4]
    cards = values["added"][values["slot"] == 4]
    ids = np.unique(np.vstack((hair, cards)))
    p = values["p"]
    ray = p[ids] - head.origin
    distance = np.linalg.norm(ray, axis=1)
    v = unit(ray)
    skin, _ = head.support(v)
    depth = distance - skin
    side, back, up = v.T
    # Keep the first millimetre of support, and allow receding roots to
    # graduate into the crown. Work in Cartesian space to avoid a pole seam.
    loft = np.maximum(0.0, depth - 0.135)
    seam = smooth(0.12, 0.42, depth) * smooth(3.82, 2.13, depth)
    if head.female:
        # Tied hair: preserve all the length, lift the sweep at the off-centre
        # part and take fullness out of the round top. No change below the tie.
        fade = smooth(0.21, 0.76, up) * smooth(0.91, 0.39, back)
        arc = np.exp(-(((side - 0.11 - 0.12 * back) / 0.125) ** 2))
        amount = 0.197 + 0.063 * arc + 0.034 * np.sin(10.3 * side - 1.6 * back + 0.31)
    else:
        # Retain most of the front lock. Taper volume toward the temples and
        # the occiput. A broad asymmetry supports the diagonal comb direction.
        fade = smooth(-0.42, 0.12, up)
        lateral = smooth(0.31, 0.77, abs(side))
        forelock = smooth(-0.32, -0.79, back) * smooth(0.84, 0.34, abs(side))
        ridge = np.sin(11.5 * side + 5.23 * back + 0.56 * np.sin(side * 5.2))
        amount = 0.247 + 0.16 * lateral + 0.029 * back - 0.118 * forelock + 0.048 * ridge
    cut = np.minimum(0.766, loft * seam * amount * fade)
    shift = v * cut[:, None]
    # Both edges of each thin ribbon must follow its centre line. At a steep
    # change of support, treating the two edges independently can twist a tip.
    ribbons = np.unique(cards)
    assert len(ribbons) % 16 == 0 and np.all(np.diff(ribbons) == 1)
    pairs = np.searchsorted(ids, ribbons).reshape(-1, 2)
    assert np.array_equal(ids[pairs].ravel(), ribbons)
    move = shift[pairs].mean(1)
    move[depth[pairs].min(1) < 0.136] = 0.0
    shift[pairs] = move[:, None, :]
    p[ids] -= shift
    assert np.isfinite(p).all()
    print(
        name,
        "hair foundation, moved vertices",
        int((cut > 0.001).sum()),
        "max reduction mm",
        round(float(10 * cut.max()), 3),
    )
    np.savez(path, **values)


if __name__ == "__main__":
    import sys

    for who in ("Mira", "Theo"):
        fit(who, sys.argv[1])

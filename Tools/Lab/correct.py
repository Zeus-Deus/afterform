"""Local, endpoint-safe regularisation. Operates in rest coordinates (metres).
Blend only where the shoulder and leg fields meet their neighboring torso fields.
The normalized field isn't allowed to vanish along the center of the fold.
"""

import numpy as np


def condition(P, edges, keys, do_blur):
    x, y, z = P.T
    x = abs(x)

    def band(v, center, start, end):
        t = np.clip((abs(v - center) - start) / (end - start), 0.0, 1.0)
        return 1 - t * t * (3 - 2 * t)

    underarm = band(x, 0.156, 0.016, 0.067) * band(z, 1.204, 0.022, 0.103) * band(y, -0.024, 0.039, 0.096)
    inseam = band(x, 0.0, 0.024, 0.074) * band(z, 0.75, 0.03, 0.111) * band(y, -0.064, 0.03, 0.095)
    for name in ["Chest", "Abdomen", "Hips", "Arms", "Legs", "Shoulders"]:
        d = keys[name]
        mask = underarm + inseam
        # A smooth blend between the unconstrained field and the nearby mean.
        alt = do_blur(d.copy(), edges, 24, 0.44)
        keys[name] = d + (alt - d) * mask[:, None]
    return keys


def stabilize(P, triangles, keys, female=True):
    """Project shape gradients away from collapsed triangles in narrow skin folds.

    Use the worst projected-area constraint per face, distribute the smallest linearized
    adjustment to the three vertices and the six active shape keys. No change to neutral.
    Geometry is in the caller's units; only ratios enter the calculation.
    """
    from itertools import product

    names = ["Chest", "Abdomen", "Hips", "Arms", "Legs", "Shoulders", "Summer", "SockFit"]
    delta = np.stack([keys[n] for n in names]).astype("d")
    base = np.array([0.38 if female else 0.27, 0.16, 0.34, 0.41, 0.36, 0.5])
    span = np.array([1.52 if female else 1.22, 1.10, 1.29, 1.28, 1.14, 1.23])
    tabs = (np.array(list(product([0, 1], repeat=6))) - base) * span
    table = np.array([list(u) + [summer, socks] for u in tabs for summer, socks in [(0, 1), (1, 1), (1, 0)]])
    geo = P.astype(float)
    p = geo / np.max(geo[:, 2])
    x, y, z = p.T
    near = ((abs(x) < 0.062) & (z > 0.43) & (z < 0.54)) | (
        (abs(x) > 0.056) & (abs(x) < 0.15) & (z > 0.68) & (z < 0.82)
    )
    t = triangles[near[triangles].any(1)]
    a, b, c = t.T
    area = np.cross(geo[b] - geo[a], geo[c] - geo[a])
    mag = np.linalg.norm(area, axis=1)
    keep = mag > (np.max(geo[:, 2]) * 0.00048) ** 2
    t = t[keep]
    basis = area[keep] / mag[keep, None]
    mag = mag[keep]
    start = delta.copy()
    for count in range(32):
        a, b, c = t.T
        u = geo[b] - geo[a]
        v = geo[c] - geo[a]
        # The signed area is a quadratic in shape weights. Batch evaluate without a (case,triangle,3) tensor.
        de = np.concatenate([u[None], delta[:, b] - delta[:, a]])
        df = np.concatenate([v[None], delta[:, c] - delta[:, a]])
        tau = np.c_[np.ones(len(table)), table]
        quad = np.einsum("ip,in->ipn", tau, tau).reshape(len(tau), -1)
        terms = np.einsum("imk,jmk->ijm", np.cross(basis[None], de), df).reshape(-1, len(t))
        score = (quad @ terms) / mag
        worst = np.argmin(score, axis=0)
        w = table[worst]
        val = score[worst, np.arange(len(t))]
        sel = val < 0.275
        if not sel.any():
            break
        w = w[sel]
        U = np.einsum("mi,imk->mk", np.c_[np.ones(len(w)), w], de[:, sel])
        V = np.einsum("mi,imk->mk", np.c_[np.ones(len(w)), w], df[:, sel])
        gb = np.cross(V, basis[sel])
        gc = np.cross(basis[sel], U)
        grad = np.stack([-gb - gc, gb, gc], 1)
        alpha = (0.36 - val[sel]) * mag[sel] / ((grad**2).sum((1, 2)) * (w[:, :6] ** 2).sum(1)).clip(1e-14)
        edges = t[sel].ravel()
        n = np.bincount(edges, minlength=len(geo))
        step = (grad * alpha[:, None, None]).reshape(-1, 3) / n[edges, None]
        for i in range(6):
            np.add.at(delta[i], edges, step * np.repeat(w[:, i], 3)[:, None] * 0.82)
    print(
        "shape conditioning",
        len(t),
        "fold faces, steps",
        count,
        "minimum ratio",
        round(np.min(val), 4),
        "max edit",
        np.max(abs(delta - start)),
    )
    for i, k in enumerate(names):
        keys[k] = delta[i]
    return keys

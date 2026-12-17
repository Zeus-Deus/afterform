"""Fitted knit collars, calibrated binocular sight lines and tapered scalp flyaways.
This operates only on the already clothed meshes from accessories.py, in centimetres.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from PIL import Image

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1e-10)


def smooth(a, b, t):
    z = np.clip((t - a) / (b - a), 0, 1)
    return z * z * (3 - 2 * z)


def collar(name, p, w, f, mat, uv):
    src = np.load(C / (name + "_contact.npz"))
    body = src["position"] + src["delta"][8]
    t = src["triangles"]
    dr = src["delta"][4]
    shoe = f[mat == 5]
    sole = shoe.min()
    top = np.unique(shoe[p[shoe, 2] > 22])
    assert len(top) == 36
    edges = {}
    for tri, v in zip(shoe, uv[mat == 5]):
        for k in range(3):
            a, b = tri[k - 1], tri[k]
            if p[a, 2] > 22 and p[b, 2] > 22:
                edges[a] = (b, v[k - 1], v[k])
    assert len(edges) == len(top)
    t0 = 23.18 if name == "Mira" else 22.97
    added = []
    skin = []
    faces = []
    coords = []
    clearances = []
    keys = np.zeros_like(p)
    for j, side in enumerate([1, -1]):
        # Slice the actual ankle in the footwear morph, not a flared cylinder.
        K = top[side * p[top, 0] > 0]
        k0 = 11 + j * 7
        T = t[(body[t, 0] * side).min(1) > 7]

        def section(h, delta=0.0):
            cloud = body + dr * delta
            tri = cloud[T]
            a = tri.reshape(-1, 3)
            b = np.roll(tri, 1, 1).reshape(-1, 3)
            sel = (a[:, 2] <= h) & (b[:, 2] > h)
            a = a[sel]
            b = b[sel]
            assert len(a) > 12
            x = a + (b - a) * ((h - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]
            return x[:, :2]

        def outline(h, A, delta=0.0):
            x = section(h, delta)
            O = (x.min(0) + x.max(0)) * 0.5
            U = unit(A - O)
            eq = ConvexHull(x).equations
            m = eq[:, :2]
            offs = -eq[:, 2] - m @ O
            den = U @ m.T
            d = np.min(offs / np.maximum(den, 1e-6), axis=1)
            assert d.min() > 1.4 and d.max() < 7
            return O + U * d[:, None], U

        old = p[K, :2].copy()
        land, normal = outline(t0, old)
        extra, _ = outline(t0, old, 1.0)
        # Use the old arc spacing and new containment but avoid pushing out individual fibres.
        p[K, :2] = land + 0.275 * normal
        p[K, 2] = t0
        keys[K, :2] = extra - land
        mids = np.flatnonzero(
            (np.arange(len(p)) >= sole) & (p[:, 0] * side > 0) & (p[:, 2] > 15.0) & (p[:, 2] < 21.7)
        )
        for mid in mids:
            h = p[mid, 2]
            d, u = outline(h, p[mid : mid + 1, :2])
            s = smooth(14.8, 19.5, h)
            p[mid, :2] = (1 - s) * p[mid, :2] + s * (d[0] + u[0] * 0.37)
        idx = np.r_[mids, K]
        feet = 0.09 * smooth(25.0, 17.0, p[idx, 2])
        w[idx] = 0
        w[idx, k0 + 1] = feet
        w[idx, k0] = 1.0 - feet
        d0 = land.mean(0)
        clearances.extend(((p[K, :2] - land) * normal).sum(1))
        prev = {i: i for i in K}
        # Four loops give the opening a curved folded lip, with the last inside the ankle.
        for ring, (raise_z, rad) in enumerate(((0.30, 0.307), (0.455, 0.167), (0.41, -0.09), (0.035, -0.44))):
            nextrow = {}
            for i, ix in enumerate(K):
                point = np.r_[land[i] + rad * normal[i], t0 + raise_z]
                a = len(p) + len(added)
                nextrow[ix] = a
                added.append(point)
                skin.append(w[ix])
            for k in K:
                h, qa, qb = edges[k]
                a, b = prev[k], prev[h]
                c, d = nextrow[k], nextrow[h]
                q = np.array([0.0, 0.0028])
                a1 = qa - ring * q
                b1 = qb - ring * q
                c1 = a1 - q
                d1 = b1 - q
                faces.extend([(b, a, c), (b, c, d)])
                coords.extend([(b1, a1, c1), (b1, c1, d1)])
            prev = nextrow
    pts = np.vstack((p[sole:], added))
    tris = np.vstack((shoe, faces)) - sole
    assert tris.min() >= 0 and tris.max() < len(pts)
    np.savez(
        C / (name + "_sole_detail.npz"), points=pts, tris=tris, top=top - sole, cuff_clearance=clearances
    )
    delta = np.vstack(
        [keys]
        + [
            np.vstack(
                [keys[top[p[top, 0] > 0]] for _ in range(4)] + [keys[top[p[top, 0] < 0]] for _ in range(4)]
            )
        ]
    )
    return np.array(added), np.array(skin), np.array(faces), np.array(coords), delta


def gaze(name, p, f, mat, uv):
    eye = f[mat == 1]
    v = eye.ravel()
    u = uv[mat == 1].reshape(-1, 2) * [1024, -1024] + [0, 1024]
    centres = []
    look = np.zeros_like(p)
    elev = np.zeros_like(p)
    for sign, origin in [(1, [300, 719]), (-1, [724, 303])]:
        ids = np.unique(v[p[v, 0] * sign > 0])
        x = p[ids]
        center = np.linalg.lstsq(np.c_[2 * x, np.ones(len(x))], (x * x).sum(1), rcond=None)[0][:3]
        centres.append(center)
        near = v[np.linalg.norm(u - origin, axis=1) < 25]
        vector = unit(p[near].mean(0) - center)
        target = unit(np.array([-0.018 * sign, -1.0, 0.026]))
        axis = np.cross(vector, target)
        fix = Rotation.from_rotvec(unit(axis) * np.arcsin(np.linalg.norm(axis)))
        p[ids] = center + fix.apply(x - center)
        d = p[ids] - center
        look[ids] = Rotation.from_rotvec([0, 0, 0.115]).apply(d) - d
        elev[ids] = Rotation.from_rotvec([-0.085, 0, 0]).apply(d) - d
        newdir = unit(p[near].mean(0) - center)
        assert np.linalg.norm(newdir - target) < 1e-5
        print(
            name,
            "iris",
            sign,
            "original",
            vector.round(3),
            "final",
            newdir.round(3),
            "centre",
            center.round(4),
        )
    return look, elev, np.array(centres)


def rays(p, f):
    sc = EmbreeScene()
    mesh = TriangleMesh(sc, p.astype("f"), f.astype("i"))

    def run(x, y, axis):
        if axis == 1:
            o = np.c_[x.ravel(), np.full(x.size, -45.0), y.ravel()]
            u = np.tile([0, 1, 0], (len(o), 1))
        else:
            o = np.c_[x.ravel(), y.ravel(), np.full(x.size, 254.0)]
            u = np.tile([0, 0, -1], (len(o), 1))
        d = sc.run(o.astype("f"), u.astype("f"), query="DISTANCE")
        return (d - 45.0 if axis == 1 else 254.0 - d).reshape(x.shape)

    return run


def fit_groom(name, p, f, mat, ids):
    """Seat the softly shaded eyebrow cards and the lower hair shelves.
    Operate on isolated accessories only. The face and its morphs never move.
    """
    female = name == "Mira"
    eye = 158.837 if female else 172.235
    skin = rays(p, f[mat == 0])
    brow = np.unique(f[mat == 2])
    bx, by, bz = p[brow].T
    # The tilted brow cards previously dipped through the temple on turns.
    # Bring each corner to within a millimetre of its own underlying triangle.
    delta = -0.119 * smooth(1.48, 3.54, abs(bx)) if female else 0.103 * smooth(5.3, 1.9, abs(bx))
    bz = bz + delta + 0.022 * np.sin(bx * 1.52 + 0.22)
    front = skin(bx, bz, 1)
    assert np.all(front < -8.0)
    p[brow, 1] = front - 0.060 - 0.011 * np.sin(bx * 2.7 + 0.51)
    p[brow, 2] = bz
    # Draw the front of the tied-back style a little lower. Then settle both
    # styles along radial directions (a front-only ray cannot see the ears).
    v = p[ids].copy()
    x, y, z = v.T
    if female:
        fore = (
            smooth(-6.48, -11.27, y)
            * smooth(6.6, 4.35, abs(x))
            * smooth(10.3, 7.37, z - eye)
            * smooth(3.55, 5.98, z - eye)
        )
        z -= fore * (0.92 + 0.094 * np.sin(1.52 * x) + 0.053 * np.cos(x * 3.43 + z))
    origin = np.array([0.0, -5.0 if female else -5.47, eye + 1.1])
    D = unit(v - origin)
    sc = EmbreeScene()
    shell = TriangleMesh(sc, p.astype("f"), f[mat == 0].astype("i"))
    plane = 23.0 - sc.run((origin + 23.0 * D).astype("f"), (-D).astype("f"), query="DISTANCE")
    gap = np.linalg.norm(v - origin, axis=1) - plane
    h = z - eye
    side = smooth(4.72, 5.65, abs(x))
    edge = smooth(-4.2, -7.42, y) * smooth(-0.84, 0.87, h) * smooth(8.81, 5.69, h)
    if not female:
        edge *= side
    # Preserve the volume of the upper style and a hint of edge lift; prevent
    # a free-standing flat side panel from throwing a second hard shadow.
    limit = 0.08 + 0.31 * smooth(2.4, 8.7, h) + 0.048 * np.sin(0.39 * h + 3.1 * x)
    fit = np.clip(0.029 + gap * 0.52, 0.050, limit)
    if female:
        fit = np.minimum(fit, 0.068 + 0.29 * smooth(6.29, 8.62, h) + side * 0.069)
    ok = (plane > 4.5) & (plane < 16.0)
    p[ids] = v + D * ((fit - gap) * edge * ok)[:, None]
    if female:
        # The coarse tied-hair shell spans the finer convex forehead. Reserve
        # 2.65 mm for the interpolation sag of its long triangles, not just
        # the small positive clearance at the corners (see crown_clearance).
        x, y, z = p[ids].T
        crown = (
            smooth(-6.3, -9.6, y)
            * smooth(6.7, 4.8, abs(x))
            * smooth(3.6, 5.3, z - eye)
            * smooth(11.25, 8.5, z - eye)
        )
        p[ids, 1] -= 0.265 * crown
    print(name, "temple seating", np.count_nonzero((edge > 0.2) & ok), "brows", len(brow))


def seat_fringe(name, p, f, mat):
    """Follow the actual forehead before generating secondary strands. Depths are cm.

    Short hair cards imported as a vertical fringe can form an opaque row directly
    above the brows. Lift the roots and comb them back toward the scalp; the crown
    keeps its volume. The reference mesh is never displaced, only hair vertices.
    """
    ids = np.unique(f[mat == 4])
    if name != "Theo":
        return ids
    skin = rays(p, f[mat == 0])
    x, y, z = p[ids].T
    front = smooth(-6.3, -11.2, y) * smooth(7.7, 5.3, abs(x))
    center = smooth(6.7, 4.4, abs(x))
    # Restrict the rewrite to the leading two rows of the crop. Preserve the sideburns.
    gate = front * smooth(171.25, 173.5, z) * smooth(181.5, 177.1, z)
    goal = 176.38 + 0.29 * np.cos(0.85 * x - 0.8) - 0.41 * np.sin(0.51 * x) + 0.11 * np.sin(4.5 * x)
    crown = z + gate * ((goal - 174.05) * smooth(179.4, 174.35, z))
    crown = np.maximum(crown, z + np.maximum(175.85 - z, 0.0) * gate * center)
    # Comb the fringe away from the brow and taper it back at each temple. Estimate
    # the current lower boundary from this mesh rather than changing the head itself.
    probe = np.linspace(-6.3, 6.3, 211)
    lows = np.array([crown[(abs(x - q) < 0.33) & (y < -8.0)].min(initial=181.0) for q in probe])
    leading = np.interp(x, probe, gaussian_filter1d(lows, 2.4))
    line = hair_edge(x)
    weight = front * smooth(180.7, 177.64, crown) * smooth(172.0, 175.55, crown)
    crown += weight * np.clip(line - 0.10 - leading, -0.80, 1.54)
    crown += weight * np.maximum(0, line - 0.28 - crown)
    plane = skin(x, crown, 1)
    valid = (plane < -5.0) & (gate > 0.015)
    original = skin(x, z, 1)
    gap = np.clip(original - y, -0.09, 2.4)
    # Fade from roots embedded in scalp to a swept ridge with a few uneven tufts.
    raised = smooth(176.1, 180.45, crown)
    separation = 0.03 + 0.11 * raised + (0.095 + 0.72 * raised) * gap
    separation += 0.045 * np.sin(x * 4.65 + 0.37 * z) + 0.012 * np.sin(12 * x)
    # The outermost row used to form a second, serrated shadow on the
    # forehead. Ease the first 15 mm onto the skin before lofting the crown.
    rise = crown - hair_edge(x)
    graduation = smooth(-0.1, 2.85, rise)
    lip = np.maximum(0.016, 0.043 + 0.024 * np.sin(x * 5.2 + rise * 3.1))
    relief = lip + graduation * (0.86 + 0.21 * np.sin(2.6 * x + 0.69 * rise))
    sweep = smooth(6.7, 4.82, abs(x)) * smooth(3.38, 1.90, rise) * front
    separation += (np.minimum(separation, relief) - separation) * sweep
    target = np.where(valid, plane - separation, y)
    p[ids, 1] = y + (target - y) * gate
    p[ids, 2] = crown
    return ids


def hair_edge(x):
    """Frontal root boundary of the short cut in DCC centimetres."""
    return (
        176.93
        + 0.65 * smooth(1.7, 4.84, abs(x))
        + 0.18 * np.cos(1.05 * x + 0.36)
        - 0.20 * np.exp(-(((x + 0.41) / 0.91) ** 2))
        + 0.094 * np.sin(3.1 * x - 0.41)
        - 0.92 * smooth(5.4, 6.6, abs(x))
    )


def wisps(name, p, f, mat, start):
    female = name == "Mira"
    rng = np.random.default_rng(20261 if female else 20262)
    skin = rays(p, f[mat == 0])
    hair = rays(p, f[mat == 4])
    h0 = 158.3 if female else 171.4
    tex = np.asarray(Image.open(R / f"SourceArt/Lab/Maps/{name}_Hair.png"))
    mask = cv.erode(tex[:, :, 3], np.ones((13, 13), np.uint8)) > 248
    choices = np.argwhere(mask & (tex[:, :, 0] > 29) & (tex[:, :, 0] < 86))[::11]
    assert len(choices) > 120
    length = 8
    u = np.linspace(0, 1, length)
    points = []
    faces = []
    mapping = []

    def ribbon(line, side, wide):
        idx = start + len(points)
        v = rng.uniform(-0.45, 0.45)
        basis = unit(side + v * unit(np.cross(side, np.gradient(line, axis=0))))
        width = wide * (1.0 - 0.88 * u) * (0.7 + 0.3 * np.sin(u * np.pi))
        a = line + basis * width[:, None]
        b = line - basis * width[:, None]
        q = choices[rng.integers(len(choices))][::-1] / 2048 * [1.0, -1.0] + [0, 1]
        uv0 = q + [0.00038, 0]
        uv1 = q - [0.00038, 0]
        for j in range(length):
            points.extend((a[j], b[j]))
            if j:
                k = idx + 2 * j
                faces.extend([(k - 2, k - 1, k), (k - 1, k + 1, k)])
                v0 = np.array([0.0, 0.0026 * (u[j - 1] - 0.5)])
                v1 = np.array([0.0, 0.0026 * (u[j] - 0.5)])
                mapping.extend([[uv0 + v0, uv1 + v0, uv0 + v1], [uv1 + v0, uv1 + v1, uv0 + v1]])

    # The hairline is fitted to the front-most hair card, not painted into the forehead.
    X, Z = np.meshgrid(np.linspace(-6.7, 6.7, 401), np.linspace(h0 - 2.2, h0 + 11.0, 370))
    surf = hair(X, Z, 1)
    sil = surf < -7.4
    zline = np.where(sil, Z, 1e3).min(0)
    zline = gaussian_filter1d(zline, 1.3)
    for _ in range(124):
        x = rng.uniform(-6.4, 6.4)
        edge = np.interp(x, X[0], zline)
        drift = (np.sign(x) * 0.39 if female else -0.83) + rng.normal(0, 0.23)
        xx = x + drift * u + 0.11 * np.sin(np.pi * u) * rng.normal()
        zz = edge - rng.uniform(0.008, 0.19) + u * rng.uniform(1.14, 2.08)
        cap = hair(xx, zz, 1)
        face = skin(xx, zz, 1)
        ok = cap < -7.0
        if not ok[-1] or face[0] > -7.0 or ok.sum() < 3 or (not female and edge < h0 + 1.9):
            continue
        front = np.minimum(cap, face)
        front = np.interp(u, u[front < -7], front[front < -7])
        yy = gaussian_filter1d(front, 0.82) - 0.03 - rng.uniform(0.024, 0.23) * np.sin(u * np.pi)
        yy[0] = face[0] + 0.04
        yy[-1] = cap[-1] + 0.045
        line = np.c_[xx, yy, zz]
        side = unit(np.cross(np.tile([0.044, -1, 0.0], (length, 1)), np.gradient(line, axis=0)))
        ribbon(line, side, rng.uniform(0.0065, 0.015))
    # Silhouette strands rise and fall back onto the crown, with both ends anchored.
    for _ in range(470):
        x = rng.uniform(-7.65, 7.65)
        y = rng.uniform(-12.2, 1.9)
        flow = rng.uniform(1.3, 4.0) if female else rng.uniform(-2.2, 1.5)
        xx = x + u * (rng.normal(0.0, 0.66) if female else rng.normal(-1.48, 0.8))
        yy = y + flow * u + 0.22 * np.sin(u * np.pi) * rng.normal()
        z = hair(xx, yy, 2)
        if z.min() < h0 + 3.45 or np.max(abs(np.diff(z))) > 0.88:
            continue
        zz = gaussian_filter1d(z, 0.68, mode="nearest") + rng.uniform(
            0.041, 0.32 if not female else 0.23
        ) * np.sin(u * np.pi)
        zz[[0, -1]] = z[[0, -1]] - 0.071
        line = np.c_[xx, yy, zz]
        side = unit(np.cross(np.tile([0.0, 0.0, 1.0], (length, 1)), np.gradient(line, axis=0)))
        ribbon(line, side, rng.uniform(0.008, 0.0235))
    # The small fringe ribbons above are followed by combed groups, sampled
    # from two radial charts to cover the crown and each temple separately.
    from comb import layers

    layers(name, p, f, mat, ribbon)
    print(name, "fine hair ribbons", len(points) // (length * 2))
    assert len(points) > 4000
    return np.array(points), np.array(faces), np.array(mapping)


def build(name):
    d = np.load(C / (name + "_extras.npz"))
    p = d["p"]
    f = d["f"]
    mat = d["materials"]
    uv = d["uv"]
    w = d["w"]
    look, up, centres = gaze(name, p, f, mat, uv)
    more, mw, top, tu, delta = collar(name, p, w, f, mat, uv)
    fringe = seat_fringe(name, p, f, mat)
    fit_groom(name, p, f, mat, fringe)
    strand, sf, su = wisps(name, p, f, mat, len(p) + len(more))
    sw = np.zeros((len(strand), 20))
    sw[:, 5] = 1
    p = np.vstack((p, more, strand))
    w = np.vstack((w, mw, sw))
    assert np.allclose(w.sum(1), 1.0, atol=0.00025)
    added = np.vstack((top, sf))
    newuv = np.concatenate((tu, su))
    slots = np.r_[np.full(len(top), 5), np.full(len(sf), 4)]
    assert added.max() < len(p) and len(added) == len(newuv) == len(slots)
    assert np.isfinite(p).all() and np.max(p[:, 2]) < 187 and np.min(p[:, 2]) > -0.01
    np.savez(
        C / (name + "_tailor.npz"),
        p=p,
        w=w,
        added=added,
        uv=newuv,
        slot=slots,
        look=look,
        up=up,
        legs=delta,
        centres=centres,
        fringe=fringe,
    )
    # The fallback ribbons and the strand support use one fitted profile.
    from scalp import fit
    fit(name)


if __name__ == "__main__":
    for n in ("Mira", "Theo"):
        build(n)

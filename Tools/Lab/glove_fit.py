"""Dress a five-pose right hand. Originals are in cm, in a wrist-centred frame.
The cuff, ripstop, padded back, flex grooves, seam allowances and insignia are
new. No contact forces or collision data live in the display asset.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image
import json
from scipy.sparse import csr_matrix, diags

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
dest = R / "SourceArt/Touch"
dest.mkdir(exist_ok=True, parents=True)
N = 1024
names = ("Rest", "Point", "Spread", "Clasp", "Fist")


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True).clip(1.0e-10)


def smooth(a, b, t):
    z = np.clip((t - a) / (b - a), 0, 1)
    return z * z * (3 - 2 * z)


def bell(t):
    return np.exp(-t * t)


def stroke(t, w):
    return smooth(w, 0, np.abs(t))


def normals(p, f):
    t = p[f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return unit(np.column_stack([np.bincount(f.ravel(), np.repeat(a, 3), minlength=len(p)) for a in fn.T]))


def atlas(f, uv, field):
    # Chunked barycentric rasterisation of the same flat-pattern UVs used by
    # the live mesh. The seam foot uses nearest-island padding, not a blur.
    tex = uv * [N, -N] + [-0.5, N - 0.5]
    lo = np.floor(tex.min(1)).astype(int)
    hi = np.ceil(tex.max(1)).astype(int)
    width = hi[:, 0] - lo[:, 0] + 1
    n = width * (hi[:, 1] - lo[:, 1] + 1)
    out = np.zeros((N, N, field.shape[-1]), "f")
    filled = np.zeros((N, N), "uint8")
    for i in range(0, len(n), 800):
        c = n[i : i + 800]
        j = np.repeat(np.arange(len(c)) + i, c)
        q = np.arange(len(j)) - np.repeat(np.cumsum(c) - c, c)
        x = lo[j, 0] + q % width[j]
        y = lo[j, 1] + q // width[j]
        v0 = tex[j, 0]
        a, b = tex[j, 1] - v0, tex[j, 2] - v0
        dx = x - v0[:, 0]
        dy = y - v0[:, 1]
        det = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        valid = np.abs(det) > 1.0e-7
        det[~valid] = 1.0
        u = (dx * b[:, 1] - dy * b[:, 0]) / det
        v = (dy * a[:, 0] - dx * a[:, 1]) / det
        ok = (
            valid & (u >= -0.001) & (v >= -0.001) & (u + v <= 1.001) & (x >= 0) & (x < N) & (y >= 0) & (y < N)
        )
        x, y = x[ok], y[ok]
        ix = f[j[ok]]
        u, v = u[ok, None], v[ok, None]
        out[y, x] = field[ix[:, 0]] * (1.0 - u - v) + field[ix[:, 1]] * u + field[ix[:, 2]] * v
        filled[y, x] = 1
    dist, indices = cv.distanceTransformWithLabels(1 - filled, cv.DIST_L2, 5, labelType=cv.DIST_LABEL_PIXEL)
    return out[filled > 0], indices - 1, dist


def sew():
    q = np.load(C / "glove_pose.npz")
    f = q["f"].astype("i")
    w = q["weights"]
    uv = q["uv"].copy()
    arm = uv[:, :, 0].mean(1) < 0.25
    uv[~arm] = (uv[~arm] - [0.36, 0.010]) * 4.41 + [0.112, 0.156]
    uv[arm] = (uv[arm] - [0.008, 0.796]) * 4.24 + [0.012, 0.272]
    edge = np.column_stack((f.ravel(), f[:, [1, 2, 0]].ravel()))
    pairs, count = np.unique(np.sort(edge, axis=1), axis=0, return_counts=True)
    rim = pairs[count == 1]
    assert len(rim) == 80 and np.all(count <= 2)
    boundary = np.unique(rim)
    r = boundary[0]
    ids = [r]
    last = -1
    while True:
        rho = rim[np.any(rim == r, axis=1)].ravel()
        nxt = rho[(rho != r) & (rho != last)][0]
        if nxt == ids[0]:
            break
        ids.append(nxt)
        last, r = r, nxt
        assert len(ids) <= len(boundary)
    assert len(ids) == len(boundary)
    ids = np.array(ids)
    # Orient the rim counterclockwise in the glove frame, then level the
    # irregular clipped forearm into a regular elastic binding.
    s = q["Rest"][ids, :2]
    s -= s.mean(0)
    turn = np.unwrap(np.arctan2(s[:, 1], s[:, 0]))
    if np.mean(np.diff(turn)) < 0:
        ids = ids[::-1]
        turn = turn[::-1]
    t = np.arange(len(ids)) * 2.0 * np.pi / len(ids)
    t += np.median(turn - t)
    i, j = pairs.T
    src = np.r_[i, j]
    dst = np.r_[j, i]
    g = csr_matrix((np.ones(len(src)), (src, dst)), shape=(len(w), len(w)))
    g = diags(1.0 / np.asarray(g.sum(1)).ravel()) @ g
    a = np.deg2rad(10.2)
    rot = np.array([[1.0, 0.0, 0.0], [0, np.cos(a), np.sin(a)], [0, -np.sin(a), np.cos(a)]])
    poses = {}
    rims = []
    for key in names:
        p = q[key] @ rot
        # Tuck the thumb pad into the same plane as the heel when the glove
        # opens. On closing, bring it across the curled fingers, not through them.
        thumb = w[:, 1] * smooth(2.0, 11.1, q["Spread"][:, 2])
        splay = smooth(7.5, 17.0, q["Spread"][:, 2])
        if key == "Spread":
            p[:, 1] -= thumb * 3.86
            p[:, 0] -= thumb * 0.34
        elif key == "Rest":
            p[:, 1] -= thumb * 2.83
            p[:, 0] += splay * (w[:, 2] * 0.59 - w[:, 3] * 0.71 - w[:, 4] * 1.05 - w[:, 5] * 1.43)
        elif key == "Clasp":
            p[:, 0] -= thumb * 0.88
            p[:, 1] += thumb * 0.37
        elif key == "Fist":
            p[:, 1] += thumb * 0.5
            p[:, 1] += splay * (w[:, 2] * 0.19 + w[:, 4] * 0.34 + w[:, 5] * 0.50)
        # Smooth away fingernail edges and creases. Keep the glove's panels
        # over the metacarpals and close finger spacing without a puffed mitten.
        for k in range(6):
            p += 0.46 * (g @ p - p)
        x, y, z = p.T
        back = smooth(0.6, -1.35, y) * smooth(1.0, 4.7, z) * smooth(12.0, 9.2, z)
        pad = 0.23 * back * bell((z - 8.5) / 3.3)
        p += normals(p, f) * (0.072 + 0.063 * (1 - np.clip(w.sum(1), 0, 1)) + pad)[:, None]
        x, y, z = p.T
        blend = smooth(1.7, -2.45, z)
        angle = np.arctan2((y + 0.052 * z) / 2.37, (x - 0.13 * z) / 3.17)
        angle[ids] = t
        r = 0.02 * np.cos(angle * 32.0) + 0.046 * np.sin(3.2 * z)
        p[:, 0] = x + blend * ((3.18 + r) * np.cos(angle) - x)
        p[:, 1] = y + blend * ((2.34 + r) * np.sin(angle) - y)
        p[ids] = np.column_stack([3.18 * np.cos(t), 2.34 * np.sin(t), np.full(len(t), -3.63)])
        # The profile folds over twice and turns in, with a closed black cuff
        # end so that an orbit never exposes the inside of a one-sided shell.
        profile = [
            (-3.75, 0.01),
            (-3.82, 0.12),
            (-3.81, 0.26),
            (-3.55, 0.29),
            (-3.28, 0.37),
            (-2.87, 0.38),
            (-2.71, 0.32),
            (-2.64, 0.25),
            (-2.6, 0.15),
            (-2.63, -0.21),
        ]
        # Construct the band from its upper lip down, continuously outside the hand.
        profile = [
            (-3.72, 0.05),
            (-3.77, 0.16),
            (-3.80, 0.31),
            (-3.90, 0.41),
            (-4.08, 0.44),
            (-4.19, 0.385),
            (-4.30, 0.42),
            (-5.41, 0.42),
            (-5.55, 0.385),
            (-5.7, 0.26),
            (-5.72, 0.08),
            (-5.61, -0.12),
            (-5.48, -0.17),
            (-5.41, -0.38),
            (-5.4, -1.2),
        ]
        ring = lambda dz, dr: np.column_stack(
            [(3.18 + dr) * np.cos(t), (2.34 + dr) * np.sin(t), np.full(len(t), dz)]
        )
        poses[key] = np.vstack([p, *[ring(dz, dr) for dz, dr in profile], [[0.0, 0.0, -5.40]]])
    sf = []
    su = []
    old = ids
    k = len(w)
    L = len(ids)
    for j in range(len(profile)):
        new = np.arange(k, k + L)
        k += L
        for i in range(L):
            b = (i + 1) % L
            left = 0.023 + 0.952 * i / L
            right = 0.023 + 0.952 * (i + 1) / L
            top = 0.134 - 0.119 * j / len(profile)
            bottom = 0.134 - 0.119 * (j + 1) / len(profile)
            sf.extend([[old[i], new[i], old[b]], [old[b], new[i], new[b]]])
            su.extend(
                [[[left, top], [left, bottom], [right, top]], [[right, top], [left, bottom], [right, bottom]]]
            )
        old = new
    for i in range(L):
        j = (i + 1) % L
        sf.append([old[i], k, old[j]])
        su.append(
            [
                [0.023 + 0.952 * i / L, 0.015],
                [0.023 + 0.952 * (i + 0.5) / L, 0.004],
                [0.023 + 0.952 * (i + 1) / L, 0.015],
            ]
        )
    f = np.vstack((f, sf)).astype("i")
    uv = np.concatenate((uv, su))
    assert len(f) == len(uv)
    assert uv.min() > 0 and uv.max() < 1.0, (uv.min(), uv.max())
    # Ensure closed, consistent winding including the band.
    edges = np.column_stack((f.ravel(), f[:, [1, 2, 0]].ravel()))
    assert np.all(np.unique(np.sort(edges, 1), axis=0, return_counts=True)[1] == 2)
    assert len(np.unique(edges, axis=0)) == len(edges)
    w = np.vstack((w, np.zeros((len(poses["Rest"]) - len(w), 6))))
    return poses, w, f, uv


def paint(field):
    x, y, z = field[:, :3].T
    nx, ny, nz = field[:, 3:6].T
    w = field[:, 6:12]
    an = np.arctan2(x, -y)
    digit = np.clip(w.sum(1), 0, 1)
    hand = 1.0 - digit
    knuckle = smooth(6.6, 8.35, z) * smooth(12.5, 10.45, z)
    rib = smooth(1.75, 0.14, z)
    palm = smooth(-0.57, 0.14, ny)
    # Tonal graphite and jade outside; high contrast ice-grey contact panels.
    seam1 = z - (1.14 + 0.15 * x + 0.32 * np.cos(0.89 * x))
    seam2 = z - (8.51 - 0.20 * x - 0.058 * x * x)
    panel = (
        smooth(0.2, 0.48, seam1)
        * smooth(0.56, 0.28, seam2)
        * smooth(0.12, 0.87, hand)
        * smooth(-0.03, -0.39, ny)
    )
    finger_rim = (0.7 - np.abs(nx)) + 0.046 * np.cos(z * 4.8)
    sleeve = smooth(0.04, 0.86, rib)
    tip = np.zeros(len(z))
    flex = tip.copy()
    for k, end in enumerate((0, 11.76, 19.36, 20.26, 18.65, 14.7)):
        if k == 0:
            continue
        t = z - end
        tip += w[:, k] * smooth(-2.55, -2.28, t)
        flex += w[:, k] * (stroke(t + 2.94, 0.18) + stroke(t + 4.96, 0.21))
    top = 1.0 - palm
    pad = knuckle * top * smooth(-0.55, -0.84, ny) + 0.35 * tip
    knit = np.sin(x * 64.0 + z * 28.0) * np.sin(z * 61.0 - x * 5.0)
    freq = (np.sin(an * 189.0 + 0.3) + 0.21 * np.cos(30.0 * an)) * sleeve
    perforate = bell(np.sin((x + 0.08 * z) * 11.8) / 0.45) * bell(np.sin(z * 11.2) / 0.51)
    vents = perforate * panel * smooth(0.0, 2.46, abs(x - 0.37)) * smooth(3.1, 3.8, z)
    edge = (stroke(seam2, 0.091) + stroke(seam1, 0.082)) * hand * top
    dart = stroke(finger_rim, 0.068) * digit * top * (1 - 0.83 * tip)
    seams = (stroke(seam2 + 0.24, 0.055) + stroke(seam1 - 0.25, 0.052)) * hand * top
    dotted = smooth(-0.18, 0.19, np.sin(25 * x)) * seams
    strip = stroke(seam2 - 0.30, 0.15) * hand * top
    badge = smooth(2.07, 1.91, abs(x - 0.28)) * smooth(1.6, 1.37, abs(z - 5.0)) * panel
    sign = np.zeros(len(x))
    for i in (-1, 0, 1):
        sign += smooth(0.21, 0.13, np.abs(x - 0.47 * (z - 5.02) - 0.28 - i * 0.72)) * smooth(
            1.15, 0.98, abs(z - 5.02)
        )
    sign = sign.clip(0, 1) * badge

    def base(rgb):
        return np.broadcast_to(np.array(rgb, "f"), (len(x), 3)).copy()

    color = base([32, 52, 61])

    def tint(c, amount):
        color[:] += np.clip(amount, 0, 1)[:, None] * (np.asarray(c) - color)

    tint([60, 81, 91], digit * top)
    tint([24, 38, 43], palm)
    tint([75, 99, 106], pad)
    tint([130, 181, 173], panel)
    tint([176, 205, 202], tip * 0.89)
    tint([129, 233, 208], strip + edge + dart * 0.85)
    tint([27, 53, 60], badge)
    tint([178, 251, 227], sign)
    tint([235, 242, 224], dotted)
    tint([17, 35, 43], flex * 0.88 + vents * 0.96)
    tint([24, 41, 49], sleeve)
    tint([94, 213, 183], stroke(z + 1.23, 0.29) + stroke(z + 1.64, 0.091) + stroke(z + 4.29, 0.127))
    tint([34, 108, 109], smooth(-3.77, -4.0, z) * smooth(-5.66, -5.27, z) * 0.62)
    tint([13, 23, 27], smooth(-5.29, -5.4, z) * smooth(0.72, -0.44, nz))
    color *= np.clip(1.0 + knit[:, None] * 0.12 + freq[:, None] * 0.13, 0.53, 1.32)
    rough = (
        165 + 23.0 * palm - 37.0 * tip - 21.0 * panel - 43.0 * edge - 84.0 * sign + 6.0 * knit + 7.0 * freq
    ).clip(58, 222)
    height = (
        0.053 * knit
        + 0.081 * freq
        + edge * 0.62
        + 0.18 * strip
        + 0.55 * dart
        + 0.44 * dotted
        + 0.38 * badge
        + 0.34 * sign
        - 0.31 * flex
        - 0.21 * vents
    )
    return color, rough, height


def run():
    poses, w, f, uv = sew()
    ref = poses["Spread"]
    field = np.column_stack((ref, normals(ref, f), w))
    d, idx, dist = atlas(f, uv, field)
    c, r, h = paint(d)
    print("Painted", len(c), "texels")
    color = c[idx]
    rough = r[idx]
    height = h[idx]
    noise = np.random.default_rng(12831).standard_normal((N, N)).astype("f")
    color += noise[:, :, None] * 3.1
    rough += noise * 5.3
    height += noise * 0.017
    color[dist > 7] = [29, 52, 56]
    height[dist > 7] = 0
    rough[dist > 7] = 175.0
    dx = -cv.Sobel(height, -1, 1, 0) * 0.215
    dy = -cv.Sobel(height, -1, 0, 1) * 0.215
    norm = unit(np.dstack((dx, dy, np.ones_like(dx))))

    def save(name, data):
        Image.fromarray(np.uint8(np.clip(np.round(data), 0, 255))).save(dest / (name + ".png"))

    save("Glove", color)
    save("Glove_N", (norm + 1) * 127.5)
    save("Glove_R", rough)
    meta = {"units": "cm", "vertices": len(ref), "triangles": len(f), "poses": {}}
    for n, p in poses.items():
        tri = p[f]
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) * 0.5
        # A local palm plane, index tip, and several pre-measured support points.
        palm = np.median(p[(abs(p[:, 0]) < 1.6) & (p[:, 1] > 0) & (abs(p[:, 2] - 7.0) < 1.5)], axis=0)
        tip = np.mean(p[(w[:, 2] > 0.75) & (ref[:, 2] > np.max(ref[w[:, 2] > 0.75, 2]) - 0.27)], axis=0)
        fit = {
            "span": np.ptp(p, 0).round(3).tolist(),
            "palm": palm.round(4).tolist(),
            "tip": tip.round(4).tolist(),
            "seam_error": float(np.max(abs(p[ref[:, 2] < -3.85] - ref[ref[:, 2] < -3.85]))),
            "min_area": float(area.min()),
        }
        meta["poses"][n] = fit
        print(n, fit)
    np.savez_compressed(C / "glove_fit.npz", f=f, uv=uv, weights=w, col=paint(field)[0], **poses)
    (dest / "Fitting.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    run()

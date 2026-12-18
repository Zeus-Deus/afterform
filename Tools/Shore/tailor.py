"""Draft an open-front training vest on the public skin proxy, in UE mesh centimetres.

The first and last columns are separate selvages. Only the ordered stitch list connects them.
Upper-quadrant dart cut-outs leave proper armholes, and the shoulder bridges remain pinned.
"""

import numpy as np
import struct
from pathlib import Path
from scipy.ndimage import gaussian_filter1d
from pattern import write_pattern

base = Path(__file__).resolve().parents[2] / "Content/Motion"
Q = 16
M = 4 * Q
J = 19
K = 28
F = 12


def draft(who):
    male = who == "Theo"
    with (base / (who + ".afc")).open("rb") as f:
        tag, count, *_ = struct.unpack("<4sIIIIf", f.read(24))
        assert tag == b"AFC1"
        points = np.fromfile(f, "<f4", count * 3).reshape(-1, 3)
        joints = np.fromfile(f, "u1", count * 4).reshape(-1, 4)
        weight = np.fromfile(f, "<f4", count * 4).reshape(-1, 4)
    points = points[(weight * np.isin(joints, [7, 8, 9, 14, 15, 16])).sum(1) < 0.25]
    points = np.vstack([points, points * [-1, 1, 1]])
    with (base / (who + ".afm")).open("rb") as f:
        f.read(8)
        names = [f.read(40)[:24].rstrip(b"\0").decode() for _ in range(20)]
    vs = []
    tri = []
    ids = {}

    def add(i, j, p, normal, pin, gap, region):
        ids[i, j] = len(vs)
        z = p[2]
        chest = np.clip((z - (114 if male else 103)) / 18, 0, 1)
        pelvis = np.clip(((120 if male else 109) - z) / 16, 0, 1)
        spine = 1 - pelvis - chest
        if spine < 0:
            chest += spine
            spine = 0
        vs.append(
            (
                p,
                normal,
                [i / M, max(0.0, 1 - j / K)],
                pin,
                (1 - pin) * np.interp(j, [0, 16, 23, K], [19, 12, 9, 1]),
                max(0, gap),
                region,
                [1, 2, 3, 0],
                [pelvis, spine, chest, 0],
            )
        )

    # Radial silhouette; envelope from a narrow cone, symmetrised before fitting.
    zs = np.linspace(91 if male else 82, 133 if male else 120, J + 1)
    for j, z in enumerate(zs):
        y = np.interp(
            z, zs[[0, 5, 11, 15, J]], [2.5, 2.4, 4.0, 4.0, 4.0] if male else [2.4, 2.5, 4.6, 6.0, 6.2]
        )
        part = points[np.abs(points[:, 2] - z) < 3.1] - [0, y, z]
        a = (np.arange(M) * np.pi * 2 / M)[:, None]
        axis = np.c_[np.sin(a), np.cos(a)]
        proj = axis @ part[:, :2].T
        side = axis @ np.c_[part[:, 1], -part[:, 0]].T
        r = np.max(proj - 0.045 * side**2 - 0.066 * part[None, :, 2] ** 2, 1)
        r = gaussian_filter1d(r, 1, mode="wrap")
        for i in range(M + 1):
            v = axis[i % M]
            ang = float(a[i % M, 0])
            flank = v[0] ** 2
            drape = (1 - j / J) ** 0.81
            crinkle = (
                0.57 * np.sin(ang * 11 + j * 0.24)
                + 0.34 * np.cos(ang * 7 - j * 0.23)
                + 0.31 * np.cos(ang * 16 + j * 0.07)
            )
            ease = 1.48 + drape * (2.35 - 0.8 * flank + crinkle) + 0.28 * np.cos(ang * 8.0 + j * 0.22)
            pos = np.r_[
                v * (r[i % M] + ease) + [0, y], z + drape * (0.66 * np.cos(ang * 4) + 0.47 * np.cos(ang * 3))
            ]
            if i in (0, M):
                pos[0] = 0.084 if not i else -0.084
            region = (0 if pos[0] > 0 else 1) if j >= 16 else (2 if v[1] > 0.55 and j >= 7 else -1)
            add(i, j, pos, np.r_[v, 0], 0.089 * (j / J) ** 2, ease - 0.71, region)
    # Front and back upper yokes. Draft to measured cross-sections around the shoulder.
    shoulderBase = 152.0 if male else 138.0
    for j in range(J + 1, K + 1):
        t = (j - J) / (K - J)
        for i in range(M + 1):
            back = Q <= i <= Q * 3
            a = abs(i - 2 * Q) if back else min(i, M - i)
            if a > F:
                continue
            u = a / F
            sign = 1 if i <= 2 * Q else -1
            start = vs[ids[i, J]][0]
            collar = 1 - np.clip((u - 0.04) / 0.42, 0, 1) ** 1.35
            x = (17.9 if male else 14.6) * u**0.95
            z = shoulderBase + 5.25 - 2.9 * u**2 - collar * (1.9 if back else 8.0)
            dest = np.array(
                [
                    x * sign,
                    (0.8 if male else 1.2) + (-1 if back else 1) * (4.2 + 2.35 * collar + 1.15 * (1 - u)),
                    z,
                ]
            )
            pos = (1 - t) * start + t * dest
            if i in (0, M):
                pos[0] = 0.084 if not i else -0.084
            sel = points[(abs(points[:, 0] - pos[0]) < 1.6) & (abs(points[:, 2] - pos[2]) < 1.75)]
            if len(sel):
                pos[1] = min(pos[1], sel[:, 1].min() - 1.36) if back else max(pos[1], sel[:, 1].max() + 1.44)
            pos[1] += (-0.27 if back else 0.29) * np.sin(np.pi * t)
            normal = np.array([0.32 * sign * u, -1.0 if back else 1.0, 0.55 * t])
            normal /= np.linalg.norm(normal)
            pin = np.clip(0.07 + 0.66 * t**2 + 0.32 * max(0, 1 - abs(u - 0.78) * 3) * t, 0, 1)
            add(i, j, pos, normal, pin, 0.61, -1 if back else int(sign < 0))
    # Small changes of nearest body sample must not produce a five-centimetre
    # step in the armhole. Fair each depth curve, keeping at least 0.7 cm of
    # the original envelope allowance and fixing both attachment rows.
    for i in range(M + 1):
        if (i, K) not in ids:
            continue
        sign = -1.0 if Q <= i <= 3 * Q else 1.0
        points_at = [vs[ids[i, j]][0] for j in range(J, K + 1)]
        depth = np.array([p[1] * sign for p in points_at])
        limit = depth - 0.62
        for _ in range(10):
            target = 0.25 * (depth[:-2] + depth[2:]) + 0.5 * depth[1:-1]
            depth[1:-1] = np.maximum(target, limit[1:-1])
        for p, y_at in zip(points_at, depth):
            p[1] = sign * y_at

    def pair(a, b, c, d, alt):
        tri.extend([a, b, d, d, b, c] if alt else [a, b, c, a, c, d])

    for i in range(M):
        for j in range(K):
            loop = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if all(x in ids for x in loop):
                pair(*(ids[x] for x in loop), (i + j) % 2)
    # Keep the shoulder bridge UVs independent. Extrapolating the front panel
    # above the atlas wraps to the bottom hem, and the back edge interpolates
    # through the crest. Separate *draw corners* leave physics welded.
    corner_uv = [vs[index][2] for index in tri]
    # Curved shoulder bridges connect to both panels, with a round neck opening.
    for sign in (1, -1):
        for a in range(6, F + 1):
            i = a if sign == 1 else M - a
            k = 2 * Q - sign * a
            f, b = vs[ids[i, K]][0], vs[ids[k, K]][0]
            for h in range(1, 6):
                t = h / 6
                pos = f * (1 - t) + b * t
                pos[2] += np.sin(t * np.pi) * (3.1 + 0.68 * (1 - a / F))
                add(i, K + h, pos, [0, 0, 1], 1, 0.6, -1)
            ids[i, K + 6] = ids[k, K]
        for a in range(6, F):
            i = a if sign == 1 else M - a - 1
            for h in range(K, K + 6):
                uv = {
                    ids[lift, row]: (
                        0.144 + 0.048 * (min(lift, M - lift) - 6) / (F - 6),
                        0.146 + 0.14 * (row - K) / 6,
                    )
                    for row in (h, h + 1)
                    for lift in (i, i + 1)
                }
                pair(ids[i, h], ids[i + 1, h], ids[i + 1, h + 1], ids[i, h + 1], h % 2)
                corner_uv.extend(uv[index] for index in tri[-6:])
    pairs = [(ids[0, j], ids[M, j]) for j in range(K, -1, -1)]
    write_pattern(base / (who + ".afw"), vs, tri, pairs, names, corner_uvs=corner_uv)
    print(who, len(vs), len(tri) // 3, len(pairs))


if __name__ == "__main__":
    for who in ("Mira", "Theo"):
        draft(who)

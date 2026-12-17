"""Approximate skinned hand vs hip / thigh clearance during authored motion, without assuming camera orientation.
At each native clip sample test a decimated set of hand vertices against outward facing leg and torso planes.
Only report a penetration if the local triangle projects inside a neighbourhood of its own centroid.
"""

from pathlib import Path
import sys, subprocess
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as RR

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "Tools/Lab"))
from support import geometry, poses


def fit(n, k, clip):
    row = " ".join(map(str, [int(n == "Theo"), int(clip == "run"), *k])) + "\n"
    values = subprocess.check_output([str(root / "Saved/Lab/PoseFit")], input=row, text=True)
    width, steer = map(float, values.split())
    assert 0 <= width <= 0.235 and 0 <= steer <= 0.36
    return width, steer


def check(n):
    info, data, rest, _ = geometry(n)
    d = np.load(root / f"Saved/Lab/Cache/{n}_contact.npz")
    p = d["position"]
    w = d["weights"]
    T = d["triangles"]
    m = d["delta"]
    hand = np.where((w[:, 9] + w[:, 16]) > 0.6)[0][::10]
    core = (w[:, [6, 7, 8, 9, 13, 14, 15, 16]].sum(1) < 0.09) & (p[:, 2] > 43) & (p[:, 2] < 138)
    tri = T[core[T].all(1) & (np.abs(p[T, 0]).max(1) > 9)]
    used, rev = np.unique(tri.ravel(), return_inverse=True)
    tri = rev.reshape(-1, 3)
    selection = np.r_[used, hand]
    skin = w[selection]
    idx = np.argsort(skin, axis=1)[:, -4:]
    weights = np.take_along_axis(skin, idx, axis=1)
    for profile, k in [
        (
            "neutral",
            [0.27, 0.17, 0.27, 0.49, 0.39, 0.54] if n == "Theo" else [0.38, 0.16, 0.34, 0.38, 0.35, 0.48],
        ),
        ("soft", [0.78, 0.74, 0.77, 0.54, 0.67, 0.55]),
        ("max", [1] * 6),
        ("lean", [0] * 6),
        ("lower", [0, 0, 1, 0, 1, 0]),
        ("upper", [1, 1, 0, 0, 0, 0]),
        ("legs", [0, 0, 0, 0, 1, 0]),
        ("hips", [0, 0, 1, 0, 0, 0]),
        ("mixed", [1, 1, 1, 0, 1, 0]),
    ]:
        mix = (np.array(k) - [0.27 if n == "Theo" else 0.38, 0.16, 0.34, 0.41, 0.36, 0.5]) * [
            1.22 if n == "Theo" else 1.52,
            1.10,
            1.29,
            1.28,
            1.14,
            1.23,
        ]
        points = p[selection] + np.einsum("ijk,i->jk", m[:6, selection], mix)
        offsets = points[:, None, :] - rest[idx]
        stats = []
        for clip in ["idle", "walk", "run", "jump"]:
            _, Q = poses(info, data, rest, clip)
            pos = np.zeros((len(Q), 20, 3))
            pos[:, 1] = rest[1]
            side, steer = fit(n, k, clip)
            for i, sign in enumerate([1, -1]):
                j = 7 + 7 * i
                Q[:, j : j + 3] = RR.from_rotvec([0, -sign * side, 0]).as_matrix() @ Q[:, j : j + 3]
                Q[:, j + 3] = (
                    RR.from_rotvec([0, -sign * 0.042 * max(0, k[4] - 0.29), 0]).as_matrix() @ Q[:, j + 3]
                )
                # Reflection across the Y plane reverses twist around vertical in artist space.
                Q[:, j + 1 : j + 3] = RR.from_rotvec([0, 0, sign * steer]).as_matrix() @ Q[:, j + 1 : j + 3]
            for i, joint in enumerate(info["order"][2:], 2):
                par = info["order"].index(data["bones"][joint][0])
                pos[:, i] = pos[:, par] + Q[:, par] @ (rest[i] - rest[par])
            record = []
            for t in range(0, len(Q), 2):
                world = np.sum(
                    weights[:, :, None] * (pos[t, idx] + np.einsum("ijkl,ijl->ijk", Q[t, idx], offsets)),
                    axis=1,
                )
                a, b, c = world[tri].transpose(1, 0, 2)
                centroid = (a + b + c) / 3
                norm = np.cross(b - a, c - a)
                norm /= np.linalg.norm(norm, axis=1, keepdims=True).clip(0.0001)
                points_hand = world[len(used) :]
                dist, id = cKDTree(centroid).query(points_hand, 3)
                dot = ((points_hand[:, None] - centroid[id]) * norm[id]).sum(2)
                sign = np.where(np.median(dot, axis=1) < 0, -1.0, 1.0)
                value = sign * dist[:, 0]
                value[dist[:, 0] > 5] = 5
                record.append(np.percentile(value, 1))
            stats.append((clip, round(float(np.min(record)), 2), int(np.argmin(record)) * 2))
        print(n, profile, stats, flush=True)
        yield min(z[1] for z in stats)


if __name__ == "__main__":
    subprocess.run(
        [
            "clang++",
            "-std=c++20",
            "-O2",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-ISource/Afterform",
            "Tests/PoseFit.cpp",
            "-o",
            "Saved/Lab/PoseFit",
        ],
        cwd=root,
        check=True,
    )
    result = [v for n in ("Mira", "Theo") for v in check(n)]
    assert min(result) > -0.45, "hand penetrates hip or thigh at sampled poses"

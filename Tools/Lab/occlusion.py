"""Hemispherical near-field visibility baked on the same anatomical surface as the garments.
No external mesh. Two distance scales distinguish creases from broader body occlusion.
"""

from pathlib import Path
import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"


def norm(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True).clip(0.000001)


def bake(n):
    d = np.load(C / (n + "_contact.npz"))
    P = d["position"].astype("f")
    T = d["triangles"].astype("i")
    N = np.zeros_like(P)
    a, b, c = T.T
    tri = np.cross(P[b] - P[a], P[c] - P[a])
    for idx in T.T:
        np.add.at(N, idx, tri)
    N = norm(N)
    U = norm(
        np.cross(N, np.where(abs(N[:, 2:]) < 0.8, np.array([0, 0, 1.0], "f"), np.array([0, 1.0, 0.0], "f")))
    )
    V = norm(np.cross(N, U))
    sc = EmbreeScene()
    mesh = TriangleMesh(sc, P, T)
    O = P + N * 0.04
    occ = np.zeros((len(P), 2))
    ang = np.random.default_rng(413).uniform(0, 2 * np.pi, len(P)).astype("f")
    samples = 112
    for k in range(samples):
        r = (k + 0.5) / samples
        phi = ang + np.float32(2.39996323 * k)
        dirs = N * np.sqrt(1.0 - r) + (U * np.cos(phi)[:, None] + V * np.sin(phi)[:, None]) * np.sqrt(r)
        ds = sc.run(O, dirs.astype("f"), query="DISTANCE")
        occ += np.exp(-np.minimum(45.0, np.maximum(ds, 0.0))[:, None] / np.array([1.37, 7.53]))
    occ /= samples
    edges = np.concatenate((T, T[:, [1, 2, 0]]), 1)
    i, j = edges[:, :3].ravel(), edges[:, 3:].ravel()
    deg = np.bincount(i, minlength=len(P)).clip(1)
    for k in range(3):
        occ = occ * 0.53 + 0.47 * np.stack(
            [np.bincount(i, weights=occ[j, p], minlength=len(P)) / deg for p in (0, 1)], 1
        )
    assert np.isfinite(occ).all() and np.mean(occ[:, 1]) > 0.015
    print(n, np.percentile(occ, [1, 50, 80, 95, 99], axis=0).round(3))
    np.save(C / (n + "_ao.npy"), occ.astype("f"))


if __name__ == "__main__":
    for name in ("Mira", "Theo"):
        bake(name)

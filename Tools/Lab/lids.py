"""Fit a relaxed upper-lid crease without moving eyeballs, tear ducts or unrelated vertices.

Units are author centimetres. The morph is additive to rest, not to the existing Blink.
Keep the falloff differentiable through the lid folds: scaling the blink vectors in reverse
can turn over narrow triangles. The full blink is exactly the original sealed shape.
"""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[2]
CACHE = R / "Saved/Lab/Cache"


def smooth(lo, hi, value):
    p = np.clip((value - lo) / (hi - lo), 0, 1)
    return p * p * (3.0 - 2.0 * p)


def measure_normals(p, faces):
    q = p[faces]
    return np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])


def fit(who):
    raw = np.load(CACHE / (who + "_extras.npz"))
    data = np.load(CACHE / (who + "_tailor.npz"))
    face = raw["f"][raw["materials"] == 0]
    p = data["p"][: len(raw["p"])]
    walk = np.zeros_like(p)
    x, y, z = p.T
    cx, cy, cz = data["centres"][0]
    male = who == "Theo"
    offset = np.abs(x) - cx
    h = z - cz
    # The upper and lower lid move together at the corners, not as a scaled blink.
    # We keep a slight asymmetry in the arc, like the underlying mesh.
    height = (0.326 if male else 0.067) * (1 - 0.022 * np.sign(x))
    apex = np.exp(-(((offset + 0.055) / 1.53) ** 4))
    upper = 0.5 + 0.5 * np.tanh((h + (0.268 if male else 0.135)) / 0.168)
    bend = np.exp(-((np.maximum(h - (0.25 if male else 0.41), 0) / (0.983 if male else 0.822)) ** 2))
    fall = smooth(-1.51, -0.85, h) * smooth(2.10, 1.56, h)
    front = smooth(cy + 0.36, cy - 0.84, y)
    limit = apex * fall * front * smooth(1.02, 1.83, np.abs(x)) * smooth(5.36, 4.23, np.abs(x))
    # Include the lash roots, but never the globe or the hair cards. The brow
    # follows the underlying skin through the same low-frequency spatial warp.
    valid = np.zeros(len(p), bool)
    valid[np.unique(raw["f"][np.isin(raw["materials"], [0, 2, 3])])] = True
    target = height * limit * valid
    lift = (upper + (1.0 - upper) * (0.151 if male else 0.072)) * bend
    walk[:, 2] = target * lift
    # Retreat slightly over the wet dome when the lid opens; avoid occluding the iris.
    walk[:, 1] = target * upper * 0.115 * bend
    walk[np.linalg.norm(walk, axis=1) < 0.00015] = 0
    n0 = measure_normals(p, face)
    n1 = measure_normals(p + walk, face)
    q = np.sum(n0 * n1, axis=1) / np.maximum(np.sum(n0 * n0, axis=1), 1e-14)
    mask = np.linalg.norm(walk[face], axis=2).max(1) > 0.0
    assert np.min(q[mask]) > 0.35, ("inverted or compressed lid", who, np.min(q[mask]))
    assert not np.any(walk[raw["f"][raw["materials"] == 1]])
    assert not np.any(walk[z < cz - 1.6]) and np.isfinite(walk).all()
    print(
        who,
        "moved vertices",
        int(np.count_nonzero(walk[:, 2])),
        "lift mm",
        round(float(10 * walk[:, 2].max()), 2),
        "minimum projected area fraction",
        round(float(np.min(q[mask])), 3),
    )
    np.save(CACHE / (who + "_lid_arc.npy"), walk.astype("f"))
    return walk


if __name__ == "__main__":
    for who in ("Mira", "Theo"):
        fit(who)

"""Measure projected aperture, iris exposure, and blink seal on the skinned author's neutral head.
The ray test compares skin and sclera/iris geometry at the same sample points, skipping the transparent part of the outer eye.
"""

from pathlib import Path
import sys
import numpy as np
from PIL import Image
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

R = Path(__file__).resolve().parents[1]


def eye(who, side, change=None, blink=None, verbose=False):
    root = R / "Saved/Lab/Cache"
    data = np.load(root / (who + "_extras.npz"))
    d = np.load(root / (who + "_tailor.npz"))
    base = d["p"][: len(data["p"])].copy()
    deforms = data["blink"].copy()
    lift = root / (who + "_lid_arc.npy")
    if lift.is_file() and change is None:
        delta = np.load(lift) * 0.94
        base += delta
        deforms -= delta
    if change is not None:
        base += change
    if blink is not None:
        deforms = blink
    cx, cy, cz = d["centres"][0 if side == 1 else 1]
    x = np.arange(-1.9, 1.9001, 0.0125)
    z = np.arange(-1.20, 1.201, 0.0125)
    xx, zz = np.meshgrid(x, z)
    src = np.c_[cx + side * xx.ravel(), np.full(xx.size, -42.0), cz + zz.ravel()].astype("f")
    direct = np.tile(np.array([[0, 1, 0]], "f"), (len(src), 1))
    eye_tri = data["f"][data["materials"] == 1]
    corner_uv = data["uv"][data["materials"] == 1]
    alpha = np.asarray(Image.open(R / "SourceArt/Lab/Maps" / (who + "_Eyes.png")))[:, :, 3]
    center = np.array((300, 719) if side == 1 else (724, 303), float)
    # The outer globe's central area is cut out in the opacity map. Re-evaluate the next intersection.
    dist = np.full(len(src), np.inf)
    radii = dist.copy()
    origin = src.copy()
    active = np.ones(len(src), bool)
    sc = EmbreeScene()
    mesh = TriangleMesh(sc, base.astype("f"), eye_tri.astype("i"))
    for _ in range(5):
        if not active.any():
            break
        ids = np.where(active)[0]
        org = origin[ids]
        axis = direct[ids]
        res = sc.run(org, axis, query="INTERSECT", output=1)
        idx = res["primID"]
        good = (idx >= 0) & (idx < len(eye_tri))
        active[ids[~good]] = False
        if not np.any(good):
            break
        sel = ids[good]
        t = idx[good].astype("i")
        u = res["u"][good]
        v = res["v"][good]
        depth = res["tfar"][good] + org[good, 1]
        uv = np.einsum("ij,ijk->ik", np.c_[1 - u - v, u, v], corner_uv[t]) * [1024, -1024] + [-0.5, 1023.5]
        a = alpha[np.rint(uv[:, 1]).astype(int).clip(0, 1023), np.rint(uv[:, 0]).astype(int).clip(0, 1023)]
        solid = a >= 72
        part = sel[solid]
        dist[part] = depth[solid]
        radii[part] = np.linalg.norm(uv[solid] - center, axis=1)
        active[part] = False
        origin[sel[~solid], 1] = depth[~solid] + 0.0001
    iris = radii < 104
    pupil = radii < 35
    face = data["f"][data["materials"] == 0]
    tris = base[face]
    local = face[
        ((abs(tris[:, :, 0] - cx) < 2.1) & (abs(tris[:, :, 2] - cz) < 1.9) & (tris[:, :, 1] < cy + 0.7)).any(
            1
        )
    ]
    out = []
    for ratio in [0.0, 0.5, 1.0]:
        c = EmbreeScene()
        g = TriangleMesh(c, (base + ratio * deforms).astype("f"), local.astype("i"))
        cover = c.run(src, direct, query="DISTANCE") + src[:, 1]
        see = dist < cover
        assert np.isfinite(dist[see]).all()
        cross = see.reshape(xx.shape)[:, abs(x) < 0.1].mean(axis=1) > 0.55
        gap = float(cross.sum() * 0.125)
        bounds = z[cross] * 10
        res = np.array(
            [
                gap,
                *(np.array([bounds.min(), bounds.max()]) if len(bounds) else np.zeros(2)),
                (see & iris).sum() / max(1, iris.sum()),
                (see & pupil).sum() / max(1, pupil.sum()),
                see.sum() * 0.125**2,
            ]
        )
        out.append(res)
        if verbose:
            print(who, side, ratio, "gap, lower/upper mm, iris, pupil, area:", np.round(res, 3))
    return np.array(out)


if __name__ == "__main__":
    records = []
    for who in ("Mira", "Theo"):
        for side in (-1, 1):
            records.append(eye(who, side, verbose=True))
    r = np.asarray(records)
    open_eye = r[:, 0, :]
    full_blink = r[:, 2, :]
    assert np.all(open_eye[:, 0] >= 8.4) and np.all(open_eye[:, 0] <= 11.2), (
        "Resting lids cover too much of the iris or are unnaturally wide"
    )
    assert np.min(open_eye[:, 2]) > 2.65 and np.min(open_eye[:, 4]) > 0.89, (
        "Upper lid covers the pupil at rest"
    )
    assert np.max(full_blink[:, 5] / open_eye[:, 5]) < 0.025, "Visible eye at full closure"
    assert np.all(r[:, 1, 5] / open_eye[:, 5] < 0.66) and np.all(r[:, 1, 5] / open_eye[:, 5] > 0.19), (
        "Middle of blink has an abrupt jump"
    )
    print("PASS: bilateral pupil visibility, resting aperture, smooth closure and blink seal")

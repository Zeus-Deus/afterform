"""Build per-character skinning proxies. Index, barycentric and weight information lives in mesh space.
The private hand cursor never animates an unrelated sphere: raycasts use this surface with all shape,
pose and tissue deltas applied. Vertex order and morph names are part of the interchange contract.
"""

from pathlib import Path
import json, struct
import fast_simplification as fs
import numpy as np
from scipy.spatial import cKDTree

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"
for name in ["Mira", "Theo"]:
    data = np.load(cache / f"{name}_contact.npz")
    P = data["position"]
    T = data["triangles"]
    W = data["weights"]
    D = data["delta"]
    names = data["names"]
    rig = json.loads((cache / f"{name}_bind.json").read_text())
    print(name, "bare foot offset", rig["to_floor"])
    # Exclude eye/teeth, scalp and fingertips from contact; preserve the complete visible rig for rendering.
    valid = (P[T, 2].min(1) < rig["bones"]["neck"][1][2] + 2) & (P[T, 2].max(1) > 10)
    Q, F = fs.simplify(P.astype(float), T[valid].astype(np.int32), target_count=15500, agg=5.1)
    used, Fm = np.unique(F.reshape(-1), return_inverse=True)
    Q = Q[used]
    F = Fm.reshape(-1, 3)
    ds, idx = cKDTree(P).query(Q, 4)
    weight = 1 / (ds**2 + 0.0001)
    weight /= weight.sum(1, keepdims=True)
    m = (weight[:, :, None] * W[idx]).sum(1)
    j = np.argsort(m, axis=1)[:, -4:]
    m = np.take_along_axis(m, j, axis=1)
    m /= m.sum(1, keepdims=True)
    assert np.isfinite(m).all() and len(Q) < 16000
    flip = np.array([1, -1, 1])
    deltas = np.sum(weight[None, :, :, None] * D[:, idx, :], axis=2) * flip
    assert len(names) == 36
    # Mobile tissue coverage used when distributing the contact loading. Rigid areas get just local indentation.
    output = R / f"Content/Motion/{name}.afc"
    with open(output, "wb") as f:
        f.write(b"AFC1")
        f.write(struct.pack("<IIIIf", len(Q), F.size, len(names), len(W), rig["to_floor"]))
        f.write((Q * flip).astype("<f4").tobytes())
        f.write(j.astype("u1").tobytes())
        f.write(m.astype("<f4").tobytes())
        f.write(F[:, [0, 2, 1]].astype("<i4").tobytes())
        for k, key in enumerate(names):
            good = np.flatnonzero(np.max(np.abs(deltas[k]), axis=1) > 0.003)
            f.write(struct.pack("<24si", key.encode(), len(good)))
            f.write(good.astype("<i4").tobytes())
            f.write(deltas[k, good].astype("<f4").tobytes())
    print(
        name,
        len(Q),
        "vertices",
        len(F),
        "tris",
        "max distance to nearest source point",
        round(float(ds[:, 0].max()), 2),
        "cm",
        output.stat().st_size,
    )

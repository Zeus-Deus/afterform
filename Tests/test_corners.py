"""Check every simultaneous shape endpoint for folds in the underlying clothed surface.
The deployed 6 morph weights are interpolated in pose space. This is a conservative
orientation check, not a medical model or a proof of global self-intersection freedom.
"""

from pathlib import Path
import itertools, numpy as np

R = Path(__file__).resolve().parents[1]


def check(n, source=""):
    data = np.load(source or R / f"Saved/Lab/Cache/{n}_contact.npz")
    p = data["position"]
    t = data["triangles"]
    d = data["delta"]
    isf = n == "Mira"
    base = np.array([0.38 if isf else 0.27, 0.16, 0.34, 0.41, 0.36, 0.5], dtype="f")
    span = np.array([1.52 if isf else 1.22, 1.10, 1.29, 1.28, 1.14, 1.23], dtype="f")
    conditions = [(0, 1), (1, 1), (1, 0)]
    tabs = np.array(
        [[(np.asarray(u) - base) * span for u in itertools.product([0, 1], repeat=6)]], dtype="f"
    )[0]
    table = np.array([list(u) + [summer, socks] for u in tabs for summer, socks in conditions], dtype="f")
    d = d[[0, 1, 2, 3, 4, 5, 7, 8]]
    ids = np.flatnonzero(np.max(np.abs(d[:, t]), axis=(0, 2, 3)) > 0.0001)
    t = t[ids]
    a, b, c = t.T
    e1 = p[b] - p[a]
    e2 = p[c] - p[a]
    normal = np.cross(e1, e2)
    weight = (normal**2).sum(1)
    big = weight > 1.0e-4
    m1 = (d[:, b] - d[:, a]).reshape(len(d), -1)
    m2 = (d[:, c] - d[:, a]).reshape(len(d), -1)
    bad = np.zeros(len(t), bool)
    peak = 0
    worst = None
    for k, u in enumerate(table):
        x = e1 + (u @ m1).reshape(-1, 3)
        y = e2 + (u @ m2).reshape(-1, 3)
        dot = (np.cross(x, y) * normal).sum(1)
        m = (dot <= 0) & big
        bad |= m
        if m.sum() > peak:
            peak = int(m.sum())
            worst = k
    result = (n, len(table), peak, int(bad.sum()), worst)
    print("name, profiles, max inverted, distinct affected triangles, worst profile:", result, flush=True)
    if peak:
        q = p[t[bad]].mean(1)
        print(
            "centroids",
            len(q),
            q.min(0).round(2),
            q.max(0).round(2),
            "worst weights",
            table[worst].round(2),
            flush=True,
        )
    return peak == 0


if __name__ == "__main__":
    assert all([check(name) for name in ["Mira", "Theo"]]), (
        "orientation changed by >90 degrees in shape endpoint combinations"
    )

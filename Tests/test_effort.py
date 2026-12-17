"""The subtle exertion and response shapes must bend only a small, well behaved facial area.
Check the skin, skip any detached haircut/brow/eye cards and bound the whole two-key envelope.
"""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
C = R / "Saved/Lab/Cache"
for who in ("Mira", "Theo"):
    path = C / (who + "_effort.npz")
    assert path.is_file(), "No independent exertion and focus shapes for " + who
    raw = np.load(C / (who + "_extras.npz"))
    d = np.load(C / (who + "_tailor.npz"))
    m = np.load(path)
    t = raw["f"][raw["materials"] == 0]
    p = d["p"][: len(raw["p"])]
    x, y, z = p.T
    h = z - d["centres"][0, 2]
    valid = np.zeros(len(p), bool)
    valid[np.unique(t)] = True
    for k in ("Exhale", "Brace"):
        field = m[k]
        assert field.shape == p.shape and np.isfinite(field).all()
        assert not np.any(field[~valid]) and not np.any(field[(h < -13.0) | (h > -1.29) | (abs(x) > 7.1)])
        n = np.linalg.norm(field, axis=1) * 10.0
        mx = n.max()
        num = (n > 0.15).sum()
        print(who, k, "vertices over .15 mm", num, "max mm", round(float(mx), 3))
        assert num > 750 and 0.9 < mx < 3.65
        assert np.mean(n[(h > -7.7) & (h < -5.0) & (abs(x) < 2.0) & (y < -13)]) > 0.38
    assert abs((m["Exhale"] * m["Brace"]).sum()) < 0.8 * np.linalg.norm(m["Exhale"]) * np.linalg.norm(
        m["Brace"]
    )
    assert m["Exhale"][:, 2].min() < -0.12 and m["Brace"][:, 2].max() > 0.069
    area = lambda v: np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    norm = area(p)
    use = (np.linalg.norm(norm, axis=1) > 1.0e-6) & (h[t].max(1) > -13.2)
    for i, j in [(0, 1), (1, 0), (1, 1), (0.48, 0.74)]:
        face = area(p + i * m["Exhale"] + j * m["Brace"])
        stretch = (norm[use] * face[use]).sum(1) / (norm[use] ** 2).sum(1)
        assert stretch.min() > 0.36 and stretch.max() < 1.77, (who, i, j, stretch.min(), stretch.max())
print(
    "PASS: closed facial surface, local exertion and brace without detached accessories or inverted triangles"
)

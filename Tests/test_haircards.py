"""Track cutout alpha over actual front-of-head triangles. Author workspace check only."""

from pathlib import Path
import sys
import numpy as np
import cv2 as cv
from PIL import Image

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "Tools/Lab"))
from fittings import hair_edge

cache = R / "Saved/Lab/Cache"
a = np.load(cache / "Theo_extras.npz")
h = a["materials"] == 4
tri = np.load(cache / "Theo_tailor.npz")["p"][a["f"][h]]
uv = a["uv"][h]
alpha = np.asarray(Image.open(R / "SourceArt/Lab/Maps/Theo_Hair.png"))[:, :, 3]
rng = np.random.default_rng(535)
# Area-weighted barycentric samples over the fitted cap cards, not the added flyaways.
area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=-1)
ids = rng.choice(len(tri), p=area / area.sum(), size=190000)
coords = rng.dirichlet([1.0, 1.0, 1.0], len(ids))
x, y, z = np.einsum("ij,ijk->ik", coords, tri[ids]).T
u, v = np.einsum("ij,ijk->ik", coords, uv[ids]).T
A = alpha[np.clip(((1 - v) * 2048).astype(int), 0, 2047), np.clip((u * 2048).astype(int), 0, 2047)]
front = (abs(x) < 5.35) & (y < -9.5)
d = z - hair_edge(x)


def measure(lo, hi):
    s = A[front & (d >= lo) & (d < hi)]
    assert len(s) > 70
    print(
        "band",
        lo,
        hi,
        "n",
        len(s),
        "coverage at cutout",
        round(float((s > 94).mean()), 3),
        "median alpha",
        np.median(s),
        "near edge",
        round(float(((s > 15) & (s < 238)).mean()), 3),
    )
    return (s > 94).mean()


root, mid, crown = measure(-0.28, 0.17), measure(0.17, 0.48), measure(0.7, 1.4)
assert 0.015 < root < 0.56 and root + 0.05 < mid and mid < crown + 0.1 and crown > 0.47
print("PASS: front hair cards feather gradually at the scalp")

"""Art gates to keep the runtime detail pass verifiable from the actual source maps and FBX cache."""

from pathlib import Path
from PIL import Image
import numpy as np
import sys

root = Path(__file__).resolve().parents[1]
maps = root / "SourceArt/Lab/Maps"
test = sys.argv[1]
for n in ("Mira", "Theo"):

    def get(label):
        return np.asarray(Image.open(maps / (n + "_" + label + ".png")))

    if test == "optics":
        iris = get("Eyes")
        brow = get("Eyebrows")
        yy, xx = np.mgrid[:1024, :1024]
        rad = np.hypot(xx - 724, yy - 303)
        oculus = iris[(rad < 81) & (rad > 42), :3].mean(0)
        c = brow[brow[:, :, 3] > 90, :3]
        print(n, "iris mean, eyebrow color std, density", oculus.round(1), c.std(0).round(2), len(c))
        assert c.std(0).mean() > 6.0, "flat constant brown fills each brow card"
        assert 8000 < len(c) < 16500, "implausible brow coverage at the UV scale"
        assert oculus[0] / oculus[1] < 1.7 and 32 < oculus.mean() < 114
        assert (iris[:, :, 3] < 10).sum() > 5000, "corneal transparency lost"
    elif test == "feet":
        d = np.load(root / f"Saved/Lab/Cache/{n}_sole_detail.npz")
        p = d["points"]
        tri = d["tris"]
        t = d["top"]
        assert len(p) > 1600 and len(tri) > 1500
        assert np.isfinite(p).all() and len(t) > 30 and np.min(p[:, 2]) > -0.001
        assert np.ptp(p[t, 2]) < 0.05, "sock collar must remain a smooth, flat loop"
        assert np.all(d["cuff_clearance"] > 0.005), "cuff intersects the ankle"
    else:
        raise ValueError(test)

"""Measure textile construction in UV space. Reject flat specular fills and skin/cloth leaks."""

from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image

root = Path(__file__).resolve().parents[1]
for name in ("Mira", "Theo"):
    roughness = []
    for kit in ("", "Short", "Race", "Swim"):
        prefix = name + "_" + kit

        def load(label):
            return np.asarray(Image.open(root / ("SourceArt/Lab/Maps/" + prefix + label + ".png")))

        base, optics, rough, normal = map(load, ["Base", "Optics", "Rough", "N"])
        # Gates are evaluated only on actual triangles (no padded, unassigned atlas pixels).
        arch = np.load(root / ("Saved/Lab/Cache/" + name + "_atlas.npz"))
        tri = arch["tris"]
        uv = np.mean(arch["uvt"], 1)
        x, y = np.int32(uv * [2048, -2048] + [0, 2048]).T
        pos = np.load(root / ("Saved/Lab/Cache/" + name + "_contact.npz"))["position"][tri].mean(1)
        fabric = (optics[y, x, 1] == 0) & (pos[:, 2] > 27)
        assert np.all(base[y, x, 3][pos[:, 2] > 27] == 255), "Unexpected transparency"
        assert fabric.sum() > 6000
        s = optics[y, x, 2][fabric].astype(float)
        r = rough[y, x][fabric].astype(float)
        interior = cv.distanceTransform((optics[:, :, 1] > 20).astype(np.uint8), cv.DIST_L2, 5)
        rim = (interior[y, x] > 0.8) & (interior[y, x] < 3.0) & (pos[:, 2] > 32)
        print(
            prefix,
            "cloth roughness",
            round(r.mean(), 1),
            "reflectance spread",
            round(s.std(), 2),
            "border count",
            int(rim.sum()),
        )
        assert s.std() > 2.2, "Single specular constant across seams, panels and fabric"
        assert normal[y, x, :2][fabric].std() > 6
        roughness.append(np.median(r))
        if kit in ("Swim", "Race"):
            assert np.all(base[:, :, 3] == 255), "Unexpected transparent swimwear"
            assert r.mean() < 126
            assert s.mean() > 75
    assert max(roughness[2:]) < min(roughness[:2]) - 26
    print("PASS:", name, "sports fabrics differ from swim fabric, opaque coverage and panel variation")

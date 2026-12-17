"""Guard face-only projection from UV leaks, including into any of the four sports kits."""

from pathlib import Path
import sys
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
maps = R / "SourceArt/Lab/Maps"
src = Path(sys.argv[1]) if len(sys.argv) > 1 else R / "Saved/Lab/PreFace"
for n in ("Mira", "Theo"):
    d = np.load(R / f"Saved/Lab/Cache/{n}_atlas.npz")
    p = np.load(R / f"Saved/Lab/Cache/{n}_contact.npz")["position"]
    v = p[d["tris"]].mean(1)
    x, y = (d["uvt"].mean(1) * 2048).astype(int).T
    y = 2047 - y
    ref = None
    for kit in ("", "Short", "Race", "Swim"):
        f = n + "_" + kit
        orig = np.array(Image.open(src / (f + "Base.png")))
        result = np.array(Image.open(maps / (f + "Base.png")))
        skin = np.array(Image.open(maps / (f + "Optics.png")))[:, :, 1] > 20
        diff = abs(result.astype(int) - orig).max(2) > 3
        changes = diff[y, x]
        assert diff.sum() > 30000 and not (diff & ~skin).any()
        assert np.array_equal(result[:, :, 3], orig[:, :, 3])
        assert v[changes, 2].min() > (144 if n == "Mira" else 157)
        if ref is None:
            ref = result[diff]
        else:
            assert np.array_equal(ref, result[diff])
        print(
            n,
            kit or "Training",
            np.count_nonzero(diff),
            "edited texels, none on fabric, z min %.2f" % v[changes, 2].min(),
        )

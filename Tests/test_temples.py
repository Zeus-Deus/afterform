"""Limit the pale horizontal forehead band between projected face pigment and a receding crop."""

from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
for n in ("Theo", "Mira"):
    C = R / "Saved/Lab/Cache"
    data = np.load(C / (n + "_atlas.npz"))
    p = np.load(C / (n + "_contact.npz"))["position"][data["tris"]].mean(1)
    x, y, z = p.T
    h = z - (172.235 if n == "Theo" else 158.837)
    ix, iy = (data["uvt"].mean(1) * [2048, -2048] + [0, 2048]).astype(int).T

    def colors(label):
        c = np.array(Image.open(R / ("SourceArt/Lab/Maps/" + label)))[iy, ix]
        return c.astype(float)

    albedo = colors(n + "_Base.png")[:, :3]
    rough = colors(n + "_Rough.png")
    gate = (abs(x) < 4.4) & (y < -9.0) & (h > 0.0) & (h < 8.5)
    a = gate & (h > 2.45) & (h < 3.12)
    b = gate & (h > 3.74) & (h < 4.64)
    assert a.sum() > 18 and b.sum() > 18
    wide = np.median(albedo[b], 0) - np.median(albedo[a], 0)
    print(n, "forehead difference (8-bit RGB):", wide, "upper roughness:", np.median(rough[b]))
    assert wide[1] < 11.0, "Abrupt bright upper band at the registered face boundary"
    assert np.median(rough[b]) >= 122.0
    assert np.max(np.abs(wide)) < 19.0
    for key in ("Short", "Race", "Swim"):
        assert np.array_equal(albedo[gate], colors(n + "_" + key + "Base.png")[gate, :3])
    print("PASS:", n, "forehead tone and roughness follow the head in each outfit")

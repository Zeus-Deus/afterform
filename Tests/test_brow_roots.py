"""Fit the lower, continuous pigment to the line of follicles on the actual skin.
A discontinuous or rectangular brow cannot pass on the merit of the top card alone."""

from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
C = R / "Saved/Lab/Cache"
maps = R / "SourceArt/Lab/Maps"
for name in ("Mira", "Theo"):
    female = name == "Mira"
    ref = 158.837 if female else 172.235
    uv = np.load(C / (name + "_atlas.npz"))
    base = np.load(C / (name + "_contact.npz"))
    p = base["position"][uv["tris"]].mean(1)
    x, y, z = p.T
    z = z - ref
    ix, iy = (uv["uvt"].mean(1) * [2048, -2048] + [0, 2048]).astype(int).T
    rgb = np.array(Image.open(maps / (name + "_Base.png")))[iy, ix, :3].astype("f")
    # Sample where the fitted arches are and verify both a soft bed and a clear taper.
    # Median height of visible ink on the final, refitted cards in 5 mm bins.
    centres = (
        [1.108, 1.381, 1.556, 1.636, 1.621, 1.615, 1.478, 1.247, 0.823]
        if female
        else [0.831, 0.908, 0.932, 1.016, 1.151, 1.242, 1.196, 1.114, 0.863]
    )
    h = np.interp(abs(x), np.arange(1.5, 5.75, 0.5), centres)
    off = z - h
    for side in (-1, 1):
        arc = (y < -9.5) & (x * side > 1.55) & (x * side < 5.13)
        center = arc & (abs(off) < 0.125)
        upper = arc & (off > 0.28) & (off < 0.53)
        assert min(center.sum(), upper.sum()) >= 12
        middle = np.median(rgb[center, 0])
        above = np.median(rgb[upper, 0])
        spread = np.percentile(rgb[center, 0], [5, 95])
        print(name, side, "brow / above, range:", middle, above, spread)
        assert 36.0 < above - middle < 86.0, "Missing continuous brow pigment beneath the cutout"
        assert spread[1] - spread[0] > 13 and middle > 90
        for k in ("Short", "Race", "Swim"):
            other = np.array(Image.open(maps / (name + "_" + k + "Base.png")))[iy, ix, :3]
            assert np.array_equal(other[arc & (abs(off) < 0.55)], rgb[arc & (abs(off) < 0.55)])
print("PASS: pigmented brow roots blend into the skin and stay registered in all eight outfits")

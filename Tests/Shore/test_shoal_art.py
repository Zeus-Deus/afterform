"""Check packed scene data independently of UE import. Use the same pixel centres as the material."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--path", type=Path, default=root / "SourceArt/Shoal")
p.add_argument("--cooked-inputs", action="store_true")
args = p.parse_args()
if not __debug__:
    p.error("Assertions must be enabled")


def get(name, shape):
    f = args.path / (name + ".png")
    assert f.is_file(), f"Missing Shoal source {name}"
    with Image.open(f) as im:
        assert im.size == shape and not im.getexif() and not im.info.get("icc_profile")
        if args.cooked_inputs:
            assert (root / "Content/Hall/Shoal" / (name + ".uasset")).is_file()
        return np.asarray(im.convert("RGBA"), dtype=np.float32) / 255.0


for n in ("CapeRock", "Basalt"):
    f = root / "SourceArt/Shoal" / ("SM_" + n + ".fbx")
    assert f.is_file() and f.stat().st_size > 100000 and b"/home/" not in f.read_bytes(), (
        "No portable headland " + n
    )
    surface = get(n + "Color", (2048, 2048))
    normals = get(n + "Detail", (2048, 2048))
    assert surface[:, :, 3].std() > 0.025 and surface[:, :, :3].std() > 0.075
    assert normals[:, :, 2].mean() > 0.71 and normals[:, :, :2].std() > 0.035
    if args.cooked_inputs:
        for prefix in ("SM_", "M_"):
            assert (root / "Content/Hall/Shoal" / (prefix + n + ".uasset")).exists()

sky = get("Horizon", (4096, 1024))
L = np.exp2(sky[..., :3] * 6.0) - 1.0
# The encoded solar core is clipped; measure its centroid, not the first saturated pixel.
ys, xs = np.where(L[..., 0] > 62.0)
assert len(xs) > 20
x, y = xs.mean(), ys.mean()
print("sun", x, y)
assert abs(x - 2593) < 5 and abs(y - 836) < 5
assert 0.4 < L[:800:20, ::25, 2].mean() < 10 and np.isfinite(L).all()
del L, sky
sunrise = get("Sunrise", (4096, 1024))
core = (sunrise[:, :, 0] > 0.993) & (sunrise[:, :, 1] > 0.95)
y, x = np.where(core)
assert len(x) > 2 and abs(x.mean() - 2458) < 20 and abs(y.mean() - 1001) < 16, (len(x), x.mean(), y.mean())
del sunrise
grain, normal = [get(n, (2048, 2048)) for n in ("Shingle", "Mineral")]
assert grain[:, :, 3].std() > 0.07 and 0.15 < grain[:, :, :3].mean() < 0.8
assert (
    np.quantile(normal[:, :, 2], 0.5) > 0.84
    and normal[:, :, :2].std() > 0.05
    and normal[:, :, 3].std() > 0.03
)
wind = get("Swell", (1024, 1024))
assert np.all(np.abs(wind[:, :, :2].mean((0, 1)) - 0.5) < 0.01)
assert np.min(wind.std((0, 1))) > 0.075
for axis in (0, 1):
    seam = np.abs(np.take(wind, 0, axis=axis) - np.take(wind, -1, axis=axis)).mean()
    assert seam < 2 * np.abs(np.diff(wind, axis=axis)).mean()
bank = get("Shelf", (2048, 2048))
z = (bank[:, :, 0] * 65280 + bank[:, :, 1] * 255) / 65535 * 4 - 1
sun_bank = get("ShelfDawn", (2048, 2048))
assert np.array_equal(bank[:, :, :3], sun_bank[:, :, :3]), "Light must not change elevation"
assert sun_bank[:, :, 3].mean() < bank[:, :, 3].mean() - 0.03
# Four horizontal cuts of the same rock survey: only the optics use this sub-cell information.
# Test sign *and* scale on the contour shoulders; a binary alpha mask is not a distance map.
from scipy.ndimage import distance_transform_edt

contour = get("Contour", (1024, 1024))
for i, tide in enumerate((-0.20, 0.0, 0.20, 0.40)):
    dry = z >= tide
    got = (contour[:, :, i] - 0.25) * 3.2
    exact = (distance_transform_edt(~dry) - distance_transform_edt(dry)) * (19.2 / 2048)
    exact = exact.reshape(1024, 2, 1024, 2).mean((1, 3))
    assert np.abs(got - np.clip(exact, -0.8, 2.4)).max() < 0.007
    inner = (np.abs(exact) < 0.25) & (np.abs(exact) > 0.018)
    assert inner.sum() > 15000 and np.array_equal(got[inner] > 0, exact[inner] > 0)
assert np.diff(contour, axis=2).min() >= 0 and np.quantile(contour[472:550, 172:427, 1], 0.2) > 0.67
albedo = get("Ledge", (2048, 2048))
assert 1 < z.max() < 2.98 and z.min() == -1
assert np.all(z[930:1090, 250:925] < -0.5), "display rock crosses the action"
assert np.min(bank[:, :, 2:].std((0, 1))) > 0.045
assert 0.05 < np.mean(z > 0) < 0.42 and albedo[z > 0.03, :3].std() > 0.06
if args.cooked_inputs:
    assert (root / "Content/Hall/Shoal/M_Shoal.uasset").is_file()
print("PASS: sky / bed albedo + relief / occlusion / periodic slope spectrum / scan extent", float(z.max()))

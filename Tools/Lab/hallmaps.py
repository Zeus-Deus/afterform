"""Grade CC0 Poly Haven surfaces for the movement gallery."""

from pathlib import Path
import cv2 as cv
import numpy as np

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
O = R / "SourceArt/Hall"
O.mkdir(exist_ok=True)


def out(name, A):
    cv.imwrite(str(O / (name + ".png")), np.uint8(np.clip(A, 0, 255)))


def surface(prefix, material, rgb, gain, roughness, res=1024):
    def im(k):
        return cv.resize(
            cv.imread(str(C / (prefix + "_" + k + ".jpg"))), (res, res), interpolation=cv.INTER_AREA
        ).astype(np.float32)

    t = im("diff")
    shade = (t - np.mean(t, axis=(0, 1))) * gain + np.array(rgb[::-1])
    out(material, shade)
    n = im("nor_dx")
    n[:, :, 1:] = 128 + (n[:, :, 1:] - 128) * min(gain + 0.12, 0.93)
    out(material + "_N", n)
    q = im("rough").mean(2)
    out(material + "_R", roughness * 255 + 0.38 * (q - q.mean()))


surface("oak_veneer_01", "Oak", (171, 131, 93), 0.94, 0.39)
surface("concrete_wall_004", "Plaster", (170, 177, 177), 0.76, 0.7)
surface("concrete_floor_02", "Floor", (119, 127, 129), 0.235, 0.41, 2048)
# Tartan flecks, different scale to the perimeter.
rng = np.random.default_rng(42)
c = rng.random((1024, 1024))
n = rng.normal(size=c.shape)
a = cv.GaussianBlur(np.float32((c > 0.94) * 55 - (c < 0.09) * 41 + n * 8), (3, 3), 0.6)
out("Track", np.array([83, 78, 59]) + a[:, :, None])
out("Track_R", 168 + n * 6 + a * 0.25)
out(
    "Track_N",
    np.dstack(
        (np.ones_like(a) * 250, 128 - cv.Sobel(a, -1, 0, 1) * 0.52, 128 - cv.Sobel(a, -1, 1, 0) * 0.52)
    ),
)
park = cv.imread(str(C / "Park.hdr"), -1)
park *= np.array([1.13, 1.08, 1.0])
cv.imwrite(str(O / "Ambient.hdr"), cv.resize(park, (1024, 512), interpolation=cv.INTER_AREA))
p = park / (park + 0.51)
out("Vista", cv.GaussianBlur(p, (5, 5), 1.24) ** (1 / 2.2) * 255)

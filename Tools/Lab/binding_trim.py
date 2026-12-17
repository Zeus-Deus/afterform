"""Fold the clothing edge and double-stitch it on the existing integrated cloth.
Reads an untrimmed set of the 2048² sports maps. Keep an unmodified source:
this is a finishing pass, not an accumulating filter. Colour is restricted
to the binding. Skin and transparency never change. Measure inward from exposed skin,
not from the nearest UV island boundary. Units for the relief channel are mm.

Usage: python Tools/Lab/binding_trim.py PATH_TO_UNTRIMMED_MAPS [DESTINATION]
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[2]


def smooth(a, b, x):
    p = np.clip((x - a) / (b - a), 0, 1)
    return p * p * (3.0 - 2.0 * p)


def bind(src, dest, who, kit, reference=None):
    key = who + "_" + kit
    swim = kit in ("Race", "Swim")

    def load(ch):
        return np.array(Image.open(src / (key + ch + ".png")))

    optics, normal, base, rough = map(load, ("Optics", "N", "Base", "Rough"))
    assert base.shape == optics.shape == (2048, 2048, 4)
    assert base.shape[-1] == 4
    cloth = (optics[:, :, 1] == 0) & (optics[:, :, 3] > 0) & (base[:, :, 3] == 255)
    # Use the scattering channel to find the opposite, exposed side of each
    # opening. Avoid picking up the hidden foot when trainers are enabled.
    raw = cv.distanceTransform((optics[:, :, 1] == 0).astype("uint8"), cv.DIST_L2, 5)
    dst = cv.GaussianBlur(raw, (5, 5), 0.94)
    near = cloth & (dst <= 41.0)
    y, x = np.nonzero(near)
    x = x.astype("f")
    y = y.astype("f")
    d = dst[near]
    h = optics[:, :, 3][near].astype("f") * (3.3 / 255.0)
    g = lambda centre, width: np.exp(-(((d - centre) / width) ** 2))
    # An irregular spread of little gathers fans inward from the elastic. The
    # two waves never align along the entire binding or march down the sleeve.
    nx = cv.Sobel(dst, -1, 1, 0, ksize=3, scale=0.125)[near]
    ny = cv.Sobel(dst, -1, 0, 1, ksize=3, scale=0.125)[near]
    small = np.sin(0.14 * x + 0.072 * y + 1.6 * np.sin(0.048 * y))
    large = np.cos(0.057 * y - 0.038 * x + 0.37 * np.sin(0.083 * x))
    angle = 0.58 * x + 0.46 * y + 0.11 * d + 1.5 * small + 0.74 * large
    crossed = 0.37 * x - 0.49 * y + 0.14 * d + 1.4 * large
    along = np.minimum(1.0, np.abs(0.79 * ny - 0.61 * nx))
    direction = along * along * (3 - 2 * along)
    fold = direction * np.sin(angle) + (1.0 - direction) * np.sin(crossed)
    draw = smooth(7.0, 11.0, d) * smooth(39.0, 17.0, d) * (0.36 + 0.64 * large**2) * (0.48 if swim else 1.0)
    flutes = draw * (0.57 * fold + 0.43 * fold**3)
    edge = g(3.72, 3.07)
    locker = g(8.57, 1.57)
    trench = g(6.55, 1.15)
    binding = smooth(0.03, 1.57, d) * smooth(10.4, 6.75, d)
    thread = smooth(-0.52, 0.46, np.sin(1.47 * x + 0.89 * y + 0.86 * small))
    # Raised round fold, recessed channel and stitched return flange. Limit
    # the lift so the contact proxy used for the lab does not gain a gap.
    nominal = 0.82 if swim else 1.24
    loft = nominal + 0.42 * binding + 1.07 * edge + 0.50 * locker - 0.14 * trench + 0.073 * small * edge
    target = np.maximum(h, loft) + 0.33 * flutes + 0.06 * thread * locker
    target = h + (target - h) * smooth(41.0, 28.0, d)
    target = np.clip(target, 0.39, 3.15)
    optics[:, :, 3][near] = np.rint(target * (255.0 / 3.3)).astype(np.uint8)
    # Height in the same tangent orientation as the original garment maps.
    # Transition smoothly rather than drawing a dark border round a cutout.
    relief = np.zeros_like(dst)
    relief[near] = (
        0.44 * edge
        + 0.132 * binding
        - 0.205 * trench
        + 0.29 * locker
        + 0.195 * flutes
        + 0.052 * locker * thread
    )
    dx = cv.Sobel(relief, -1, 1, 0, ksize=3, scale=-0.206)[near]
    dy = cv.Sobel(relief, -1, 0, 1, ksize=3, scale=-0.206)[near]
    n = normal[near, :3].astype("f") / 127.5 - 1.0
    n[:, :2] += np.column_stack((dx, dy)) * np.maximum(0.05, n[:, 2, None])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 0.001)
    normal[near, :3] = np.rint(127.5 * n + 127.5).clip(0, 255).astype("uint8")
    rough[near] = (
        np.rint(rough[near].astype("f") - 17.0 * edge + 9.0 * trench + 9.0 * locker + 10.0 * flutes)
        .clip(68, 207)
        .astype("uint8")
    )
    optics[:, :, 2][near] = (
        np.rint(optics[:, :, 2][near].astype("f") + 12.0 * edge + 5.0 * locker * thread - 7.0 * trench)
        .clip(16.0, 160.0)
        .astype("uint8")
    )
    optics[:, :, 0][near] = (
        np.rint(
            optics[:, :, 0][near].astype("f")
            * (1.0 - 0.145 * trench - 0.10 * g(1.0, 0.87) - 0.057 * draw * (1.0 - fold))
        )
        .clip(0, 255)
        .astype("uint8")
    )
    # Keep one narrow yarn return in each kit's colour family. Bright printed
    # panels get a shadowed return rather than an even brighter outline.
    palette = {
        "Mira": [(151, 233, 218), (255, 185, 158), (161, 246, 209), (255, 225, 164)],
        "Theo": [(242, 183, 123), (183, 234, 193), (246, 177, 106), (255, 189, 129)],
    }
    index = ("", "Short", "Race", "Swim").index(kit)
    accent = np.asarray(palette[who][index], "f")
    overlock = smooth(2.2, 4.2, d) * smooth(7.7, 5.6, d)
    yarn = (0.64 + 0.35 * thread) * g(9.34, 1.24)
    shade = 0.30 * g(1.34, 0.83) + 0.22 * trench + 0.16 * g(11.9, 1.05)
    stitch = (overlock * (0.478 if kit in ("", "Race") else 0.352) + 0.255 * yarn) * smooth(16.0, 13.0, d)

    def dye(col):
        rgb = col[near, :3].astype("f")
        select = smooth(109.0, 184.0, rgb.max(1))
        target = accent[None, :] * (1.0 - select[:, None]) + rgb * select[:, None] * 0.32
        tint = rgb + (target - rgb) * stitch[:, None] - rgb * shade[:, None]
        col[near, :3] = np.rint(rgb + np.clip(tint - rgb, -98.0, 98.0)).clip(0, 255).astype("uint8")
        return col

    if reference:
        # For a face-only regression compare the two face layers under the
        # very same cloth pass. Keep the untrimmed source intact separately.
        a, b = reference
        old = np.array(Image.open(a / (key + "Base.png")))
        assert np.array_equal(old[cloth], base[cloth])
        Image.fromarray(dye(old)).save(b / (key + "Base.png"), compress_level=4)
    for tag, a in [("Base", dye(base)), ("Optics", optics), ("N", normal), ("Rough", rough)]:
        Image.fromarray(a).save(dest / (key + tag + ".png"), compress_level=4)
    print(
        key,
        "binding samples",
        len(h),
        "median / max, mm",
        np.round(np.percentile(target, [50, 100]), 3),
        flush=True,
    )


if __name__ == "__main__":
    src = Path(sys.argv[1]).resolve()
    dest = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else R / "SourceArt/Lab/Maps"
    assert src.is_dir() and dest.is_dir() and not src.samefile(dest)
    ref = None
    if len(sys.argv) > 3:
        a, b = map(Path, sys.argv[3:5])
        b.mkdir(exist_ok=True, parents=True)
        assert not a.samefile(b)
        ref = (a, b)
    for who in ("Mira", "Theo"):
        for kit in ("", "Short", "Race", "Swim"):
            bind(src, dest, who, kit, ref)

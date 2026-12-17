"""Lay a fine, diffuse bed below the true brow cards and along the pulled-back hairline.
Run once, after face_bands.py and lashes.py. All edits use registered head space:
no touch to garments, iris, eye wetness, silhouette, UVs or character weight data.
"""

from pathlib import Path
import sys
import numpy as np
import cv2 as cv
from PIL import Image
from scipy.interpolate import PchipInterpolator
from textiles import cache, dest, save, raster, smooth
from fittings import hair_edge


def paint(name, source):
    female = name == "Mira"
    ref = 158.837 if female else 172.235
    atlas = np.load(cache / (name + "_atlas.npz"))
    body = np.load(cache / (name + "_contact.npz"))
    path = cache / (name + "_head_detail.npz")
    np.savez(path, tris=atlas["tris"], uvt=atlas["uvt"], fields=body["position"])
    try:
        data, ok, dist, idx = raster(path)
    finally:
        path.unlink(missing_ok=True)
    x, y, z = data[ok][:, :3].T
    z = z - ref
    a = np.abs(x)
    skin = np.asarray(Image.open(source / (name + "_Optics.png")))[:, :, 1] > 20
    facing = smooth(-7.25, -10.0, y) * smooth(7.43, 6.52, a)
    # Arch coordinates from samples of the fitted alpha coverage, before the
    # final small vertical corrections shared with fittings.fit_groom().
    samples = (
        [0.9, 1.09, 1.39, 1.61, 1.73, 1.72, 1.72, 1.58, 1.38, 0.92, 0.72]
        if female
        else [0.56, 0.73, 0.80, 0.88, 0.98, 1.14, 1.2, 1.16, 1.12, 0.80, 0.51]
    )
    line = PchipInterpolator(np.arange(1.0, 6.2, 0.5), samples)(np.clip(a, 1.0, 6.0)).astype("f")
    line += (-0.119 * smooth(1.48, 3.54, a) if female else 0.103 * smooth(5.3, 1.9, a)) + 0.022 * np.sin(
        x * 1.52 + 0.22
    )
    offset = z - line
    width = np.interp(a, [1.0, 1.62, 2.4, 3.6, 4.54, 5.8], [0.118, 0.201, 0.216, 0.204, 0.149, 0.061]) * (
        0.92 if female else 1.03
    )
    strand = (
        a - 0.39 * offset - 0.94 * offset * smooth(1.45, 3.11, a) + 0.036 * np.sin(4.6 * a + offset * 0.9)
    )
    thread = (
        np.sin(75 * strand + 0.71 * np.sin(41 * strand + 1.3 * x)) * 0.49
        + 0.28 * np.sin(113.7 * strand)
        + 0.23 * np.sin(27.5 * strand - 0.71)
    )
    border = smooth(1.09 if female else 0.87, 1.89, a) * smooth(5.87, 4.30, a)
    roots = (
        border
        * facing
        * np.exp(-0.5 * ((offset + 0.006 - 0.027 * thread) / width) ** 2)
        * (0.51 + 0.134 * thread + 0.037 * np.sin(x * 12.7))
    )
    roots *= smooth(-0.35, 0.24, z)
    # Vellus root tint, lifted gently into the swept hair. Irregular follicles
    # are composited only on the underlying scalp; never across a UV seam.
    if female:
        h = np.interp(
            x,
            [-7.0, -6.0, -5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
            [2.65, 5.3, 5.96, 6.36, 6.65, 6.86, 7.0, 7.05, 6.91, 6.64, 6.45, 6.22, 5.58, 4.50, 2.32],
        )
        rise = z - h
        flow = x - 0.082 * x * rise + 0.074 * np.sin(0.94 * x + 0.56 * rise)
        wiggle = (
            0.082 * np.sin(21.3 * flow + 0.67 * np.sin(31.3 * flow))
            + 0.069 * np.sin(69.7 * flow)
            + 0.038 * np.cos(5.46 * flow)
        )
        bed = (
            facing
            * smooth(-0.52, 0.42, rise + wiggle)
            * smooth(2.25, 1.52, rise)
            * smooth(6.41, 5.44, a)
            * (0.83 + 0.10 * np.sin(44.3 * flow))
        )
    else:
        rise = z + ref - hair_edge(x)
        flow = x + 0.42 * rise + 0.052 * np.sin(2.4 * x + rise)
        bed = (
            facing
            * smooth(-0.29, 0.40, rise + 0.079 * np.sin(25.0 * flow))
            * smooth(1.6, 0.79, rise)
            * smooth(6.2, 4.42, a)
            * (0.29 + 0.15 * np.sin(58.7 * flow))
        )
    gate = skin * smooth(3.9, 0.45, dist)
    brow = gate * roots[idx]
    fringe = gate * bed[idx]
    print(name, "brow roots", int((brow > 0.09).sum()), "hair transition", int((fringe > 0.1).sum()))
    assert 480 < (brow > 0.1).sum() < 8000 and not (brow[~skin] > 0).any()
    shade = np.array([76.0, 51.0, 39.0] if female else [64.0, 44.0, 34.0])
    root_color = np.array([53.0, 38.0, 30.0])
    for tag in ("", "Short", "Race", "Swim"):
        fn = name + "_" + tag
        base = np.array(Image.open(source / (fn + "Base.png")))
        raw = base[:, :, :3].astype("f")
        raw += (np.minimum(raw, shade) - raw) * brow[:, :, None]
        raw += (np.minimum(raw, root_color) - raw) * fringe[:, :, None]
        base[:, :, :3] = np.uint8(np.clip(np.rint(raw), 0, 255))
        save(fn + "Base", base)
        rough = np.array(Image.open(source / (fn + "Rough.png"))).astype("f")
        rough += (181.0 - rough) * brow + (197.0 - rough) * fringe
        save(fn + "Rough", np.rint(rough))
    # Dye thinner clumps closer to the underlying skin. Hard alpha coverage
    # still provides crisp top fibres, but no solid, uniformly black silhouette.
    tex = np.array(Image.open(source / (name + "_Eyebrows.png"))).astype("f")
    density = cv.GaussianBlur(tex[:, :, 3], (0, 0), 2.71)
    tint = np.clip(1.0 - density / 136.0, 0, 1.0) * 0.39 + 0.089
    target = np.array([150.0, 108.0, 85.0] if female else [133.0, 92.0, 67.0])
    tex[:, :, :3] += (target - tex[:, :, :3]) * tint[:, :, None]
    save(name + "_Eyebrows", tex)


if __name__ == "__main__":
    for n in ("Mira", "Theo"):
        paint(n, Path(sys.argv[1]) if len(sys.argv) > 1 else dest)

"""Fit opaque silicone swim caps to the two dressed meshes. Distances are in centimetres.

Each cap is an open shell sampled on a convex support of that character's skull.
The front dips toward the hairline, the sides arc over the ears, and a rounded
silicone hem follows the opening. Two authored side marks are printed in UV space.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from scipy.spatial import ConvexHull
from PIL import Image

R = Path(__file__).resolve().parents[2]
D = R / "SourceArt/Pool"
D.mkdir(exist_ok=True)
C = R / "Saved/Lab/Cache"


def paint(name):
    n = name == "Mira"
    y, x = np.mgrid[:512, :1024].astype("f")
    v = 1 - y / 512.0
    a = (x / 1024.0 - 0.5) * np.pi * 2.0
    yoke = 0.26 + 0.084 * np.cos(a * 2.2 + 0.22) + 0.04 * np.sin(3.0 * a - 0.4)
    rgb = np.zeros((512, 1024, 3), "f")
    rgb[:] = [24, 50, 73] if n else [22, 43, 72]
    c1 = np.array([56, 195, 191] if n else [236, 137, 45])
    c2 = np.array([37, 117, 131] if n else [36, 94, 152])
    d = v - yoke
    rgb += (0.84 * np.exp(-(((d - 0.07) / 0.151) ** 2)) * np.sin(a) ** 2)[:, :, None] * (c2 - rgb)
    rgb[np.abs(d) < 0.009] = c1
    rgb[np.abs(d - 0.027) < 0.0045] = c2 + 18
    rgb[v < 0.034] = c2
    rgb[(v > 0.036) & (v < 0.044)] = c1
    # Crest and two versions of the mark; no text wraps through the rear seam.
    for side in (-1, 1):
        x0 = 512 + side * 244
        for i in range(-1, 2):
            v0 = np.int32(
                [
                    [x0 + side * (i * 19 + q), 257 + t]
                    for q, t in [(-14, 22), (-4, 22), (11, -21 - i * 4), (1, -21 - i * 4)]
                ]
            )
            cv.fillConvexPoly(rgb, v0, (231.0, 249.0, 241.0) if i < 1 else tuple(map(float, c1)))
    rgb += np.random.default_rng(411).normal(0, 1.3, (512, 1024, 1))
    # The crown collapses to a point; keep the colour there uniform. Match the rear seam exactly.
    result = np.uint8(np.clip(rgb, 0, 255))
    result[:, 0] = result[:, -1]
    result[:9] = result[0, 0]
    Image.fromarray(result).save(D / (name + "Cap.png"))
    return result


def shell(name):
    n = name == "Mira"
    d = np.load(C / (name + "_contact.npz"))
    skin = d["position"][d["weights"][:, 5] > 0.90].astype(float)
    eye = 158.837 if n else 172.235
    # Exclude nose, cheeks and ears from the fitted cranial envelope.
    scalp = skin[
        (skin[:, 2] > eye - 7.7)
        & (skin[:, 1] > -16.05)
        & ((abs(skin[:, 0]) < 7.55) | (skin[:, 2] > eye + 1.6))
    ]
    origin = np.array([0.0, -5.3, eye + 0.89])
    eq = ConvexHull(scalp).equations
    num = -eq[:, 3] - eq[:, :3] @ origin
    assert np.min(num) > 0
    count = 112
    angle = np.linspace(-np.pi, np.pi, count, endpoint=False)
    # Dips behind the ear, snug above the brow, generous nape coverage.
    front = np.cos(angle)
    side = np.sin(angle)
    hem = 0.01 + 0.344 * np.maximum(0, front) ** 1.05 - 0.668 * np.maximum(0, -front) ** 0.82 + 0.08 * side**6
    hem += 0.009 * np.sin(4 * angle + 0.6)
    # Roll off each transition into the sides instead of a hard corner at the ears.
    from scipy.ndimage import gaussian_filter1d

    hem = gaussian_filter1d(hem, 1.3, mode="wrap")
    u = np.r_[0.0, 0.004, 0.012, 0.02, 0.031, 0.048, np.linspace(0.067, 0.982, 42)]
    el = hem[None, :] + u[:, None] * (np.pi / 2.0 - hem[None, :])
    az = angle[None, :] + 0 * el
    rays = np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], axis=2).reshape(-1, 3)
    rays = np.vstack([rays, [0, 0, 1]])
    hit = np.concatenate(
        [np.min(num / np.maximum(v @ eq[:, :3].T, 1e-8), axis=1) for v in np.array_split(rays, 48)]
    )
    assert np.min(hit) > 6.0 and np.max(hit) < 14.0
    s = u[:, None]
    at_back = np.maximum(-np.cos(az), 0.0)
    bunched = np.exp(-(((s - 0.33) / 0.24) ** 2)) * np.maximum(0.0, -np.cos(az)) ** 14
    thickness = 0.24 + (0.52 if n else 0.23) * np.sin(s * np.pi * 0.78) + (0.39 if n else 0.18) * at_back
    thickness += (0.88 if n else 0.19) * bunched
    # Non-uniform tension pleats around the hem and at the temples.
    pleats = np.sin(33.0 * az + 9 * s + 0.7 * np.sin(5.2 * az)) + 0.51 * np.cos(69 * az - 21 * s)
    thickness += 0.081 * np.exp(-5.3 * s) * pleats * (0.26 + 0.73 * np.abs(np.sin(az)))
    thickness += 0.028 * np.exp(-(((s - 0.049) / 0.012) ** 2))
    thickness += 0.06 * np.exp(-(((np.cos(az) - 0.34) / 0.045) ** 2)) * np.sin(0.92 * np.pi * s)
    thickness[:4] = np.array([-0.012, 0.116, 0.232, 0.247])[:, None]
    thickness = thickness * (1.0 - s**4) + (0.85 if n else 0.55) * s**4
    thickness = np.r_[thickness.ravel(), 0.85 if n else 0.55]
    v = origin + (hit + thickness)[:, None] * rays
    triangles = []
    uv = []
    for row, y0 in enumerate(u):
        for col in range(count):
            a = row * count + col
            b = row * count + (col + 1) % count
            x0 = col / count
            x1 = (col + 1) / count
            if row + 1 == len(u):
                triangles.append([a, b, len(v) - 1])
                uv.append([(x0, y0), (x1, y0), ((x0 + x1) / 2.0, 1.0)])
                continue
            c, d1 = a + count, b + count
            y1 = u[row + 1]
            triangles.extend([[a, b, c], [b, d1, c]])
            uv.extend([[(x0, y0), (x1, y0), (x0, y1)], [(x1, y0), (x1, y1), (x0, y1)]])
    triangles = np.asarray(triangles)
    xyz = v[triangles]
    dot = np.sum(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]) * (xyz.mean(1) - origin), axis=1)
    assert dot.min() > 0
    np.savez(
        C / (name + "_cap.npz"),
        v=v,
        f=triangles,
        uv=np.asarray(uv),
        rgb=paint(name),
        clearance=thickness,
        rings=np.arange(count),
    )
    print(name, len(v), len(triangles), np.round((v.min(0), v.max(0)), 2))


if __name__ == "__main__":
    for n in ("Mira", "Theo"):
        shell(n)

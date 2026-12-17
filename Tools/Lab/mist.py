"""Bake a water film in rest-space centimetres, using the existing opaque garment atlas.

R,G encode local tangent slopes, B the bead meniscus, A the area of thin film. Alpha
is not opacity. Authoring inputs: the *clothed* binding positions and surface UVs.
A single atlas follows all four outfits, their deformations and both comparison copies.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "Saved/Lab/Cache"
DEST = ROOT / "SourceArt/Pool"
N = 4096


def smooth(lo, hi, x):
    z = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return z * z * (3.0 - 2.0 * z)


def sample(who):
    atlas = np.load(CACHE / (who + "_atlas.npz"))
    rest = np.load(CACHE / (who + "_contact.npz"))["position"][atlas["tris"]].astype("f")
    uv = atlas["uvt"].astype("f") * [N, -N] + [-0.5, N - 0.5]
    pos = np.zeros((N, N, 3), "f")
    inside = np.zeros((N, N), np.uint8)
    lo = np.floor(uv.min(1)).astype("i")
    hi = np.ceil(uv.max(1)).astype("i")
    wh = hi - lo + 1
    count = np.prod(wh, axis=1)
    t0 = uv[:, 0]
    s = uv[:, 1] - t0
    t = uv[:, 2] - t0
    det = s[:, 0] * t[:, 1] - s[:, 1] * t[:, 0]
    for i in range(0, len(count), 800):
        n = count[i : i + 800]
        idx = np.repeat(np.arange(len(n)) + i, n)
        k = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)
        x = lo[idx, 0] + k % wh[idx, 0]
        y = lo[idx, 1] + k // wh[idx, 0]
        dx = x - t0[idx, 0]
        dy = y - t0[idx, 1]
        d = det[idx]
        d[abs(d) < 1e-8] = 1e-8
        b = (dx * t[idx, 1] - dy * t[idx, 0]) / d
        c = (dy * s[idx, 0] - dx * s[idx, 1]) / d
        ok = (b >= -0.00001) & (c >= -0.00001) & (b + c <= 1.00001)
        x = x[ok]
        y = y[ok]
        m = idx[ok]
        b = b[ok, None]
        c = c[ok, None]
        pos[y, x] = (1.0 - b - c) * rest[m, 0] + b * rest[m, 1] + c * rest[m, 2]
        inside[y, x] = 1
    return rest, pos, inside


def surface_film(x, y, h, noise):
    # Independent isotropic volumes rather than bands across the swimsuit.
    # Direction is anchored in centimetres on the undeformed athlete, not in
    # screen space. A finer component breaks up the large, damp areas.
    flow = np.full_like(x, 0.516)
    for level, (size, weight) in enumerate(((3.32, 0.081), (1.54, 0.088), (0.71, 0.078), (0.30, 0.051))):
        coords = np.array(
            [
                0.78 * x + 0.47 * y - 0.41 * h,
                -0.56 * x + 0.81 * y - 0.14 * h,
                0.27 * x + 0.34 * y + 0.905 * h,
            ],
            dtype="f",
        )
        coords /= size
        flow += weight * map_coordinates(noise[level], coords, order=1, mode="grid-wrap", prefilter=False)
    return flow


def build(who):
    rng = np.random.default_rng(9253 if who == "Mira" else 5441)
    ref = 158.837 if who == "Mira" else 172.235
    face, pos, mask = sample(who)
    # Area-weighted physical locations give consistent density despite UV distortion.
    area = np.linalg.norm(np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0]), axis=1) * 0.5
    hits = face[rng.choice(len(area), int(area.sum() * 2.2), p=area / area.sum())]
    f = rng.random((len(hits), 2))
    f[f.sum(1) > 1] = 1.0 - f[f.sum(1) > 1]
    seeds = hits[:, 0] + f[:, :1] * (hits[:, 1] - hits[:, 0]) + f[:, 1:] * (hits[:, 2] - hits[:, 0])
    tree = cKDTree(seeds)
    size = np.clip(np.exp(rng.normal(-2.61, 0.46, len(seeds))), 0.032, 0.176).astype("f")
    size *= 1.0 - 0.25 * smooth(ref - 14, ref - 4, seeds[:, 2])
    # The larger beads are elongated in gravity's direction. Keep smaller
    # droplets round. A few have a tapered trail toward their origin above.
    gravity = (smooth(0.081, 0.16, size) * rng.random(len(seeds))).astype("f")
    tilt = rng.normal(0.0, 0.116, len(seeds)).astype("f")
    stretched = (rng.random(len(seeds)) < 0.037).astype("f")
    amount = rng.uniform(0.68, 1.0, len(seeds)).astype("f")
    # Keep the location and size of each bead unchanged between optical passes.
    noise = np.random.default_rng(5911 if who == "Mira" else 15051).standard_normal(
        (4, 80, 80, 80), dtype="f"
    )
    height = np.zeros((N, N), "f")
    shine = np.zeros_like(height)
    film = np.zeros_like(height)
    for first in range(0, N, 78):
        sl = slice(first, first + 78)
        ok = mask[sl].astype(bool)
        xyz = pos[sl][ok]
        if not len(xyz):
            continue
        x, y, h = xyz.T
        z = h - ref
        # T-zone and temples hold a somewhat stronger film. Keep lash lines,
        # eyelids, the hair bed, nostril and mouth recesses clean.
        forehead = smooth(-4.3, 0.3, z) * smooth(5.5, 3.8, z) * smooth(-6.0, -11.0, y)
        flow = np.clip(surface_film(x, y, h, noise) + 0.038 * forehead, 0.26, 0.84)
        lid = (
            smooth(2.42, 1.81, np.abs(np.abs(x) - 3.11)) * smooth(1.46, 1.02, abs(z)) * smooth(-8.27, -9.8, y)
        )
        mouth = smooth(3.64, 2.1, abs(x)) * smooth(1.68, 0.64, abs(z + 5.33)) * smooth(-8.0, -11.0, y)
        guard = (1.0 - lid) * (1.0 - 0.83 * mouth) * smooth(7.43, 4.78, z) * smooth(1.7, 4.2, h)
        layer = flow * guard
        _, idx = tree.query(xyz, k=2, workers=4, distance_upper_bound=0.79)
        active = idx[:, 0] < len(seeds)
        idx = idx[active]
        zz = xyz[active]
        sel = idx < len(seeds)
        idx[~sel] = 0
        offset = zz[:, None, :] - seeds[idx].astype("f")
        r = size[idx]
        g = gravity[idx]
        fall = offset[:, :, 2]
        offset[:, :, 0] += tilt[idx] * fall
        r *= 1.0 + 0.11 * np.sin(17.1 * zz[:, 0:1] + 6.78 * zz[:, 1:2] + 3.1 * zz[:, 2:3])
        hz = fall / (1.0 + 0.76 * g)
        base = ((offset[:, :, 0] ** 2 + offset[:, :, 1] ** 2) + hz * hz) / (r * r)
        trail = (fall > 0) * stretched[idx] * smooth(0.08, 0.14, r)
        streak = offset[:, :, 0] ** 2 + offset[:, :, 1] ** 2 + (fall * 0.221) ** 2
        wake = smooth(1.09, 0.08, streak / np.maximum(r * r * 0.34, 1.0e-7)) * trail
        bead = amount[idx] * (
            smooth(1.07, 0.59, base) * (0.89 + 0.11 * smooth(0.0, 0.44, base)) + 0.23 * wake
        )
        top = (np.maximum(0.0, 1.0 - base) ** 0.77 + 0.22 * wake) * r * amount[idx] * 0.56
        b = np.zeros(len(xyz), "f")
        p = np.zeros_like(b)
        b[active] = np.max(bead * sel, axis=1)
        p[active] = np.max(top * sel, axis=1)
        film[sl][ok] = layer
        shine[sl][ok] = np.minimum(1.0, b * guard)
        height[sl][ok] = p * guard
    print(
        who,
        "physical seeds",
        len(hits),
        "covered texels",
        mask.sum(),
        "beads",
        int((shine > 0.4).sum()),
        flush=True,
    )
    # Evaluate derivatives only across the surface. The per-axis metric
    # compensates for dense facial UVs and keeps slopes in physical units.
    height = cv.GaussianBlur(height, (3, 3), 0.54)
    slopes = []
    for axis in (1, 0):
        l = np.roll(pos, 1, axis)
        r = np.roll(pos, -1, axis)
        step = np.linalg.norm(r - l, axis=2)
        dh = np.roll(height, 1, axis) - np.roll(height, -1, axis)
        slopes.append(np.where((step < 0.34) & (step > 0.009), dh / np.maximum(step, 0.019), 0.0))
        del l, r, step, dh
    del pos
    strength = cv.erode(mask, np.ones((3, 3), np.uint8))
    du, dv = slopes
    scale = 0.86 * strength / np.sqrt(1.0 + du**2 + dv**2)
    output = np.zeros((N, N, 4), "uint8")
    for i, data in enumerate((0.5 + 0.5 * du * scale, 0.5 + 0.5 * dv * scale, shine, film)):
        output[:, :, i] = np.uint8(np.rint(255 * data).clip(0, 255))
    # Bleed into *unused* texels only, for safe bilinear filtering on island edges.
    distance, indices = cv.distanceTransformWithLabels(1 - mask, cv.DIST_L2, 5, labelType=cv.DIST_LABEL_PIXEL)
    fill = (distance < 14.0) & (mask == 0)
    output[fill] = output[mask > 0][indices[fill] - 1]
    Image.fromarray(output).save(DEST / (who + "Mist.png"), compress_level=4)


if __name__ == "__main__":
    for name in ("Mira", "Theo"):
        build(name)

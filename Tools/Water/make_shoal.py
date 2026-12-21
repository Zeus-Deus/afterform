"""Rebake the sample's optics maps from local CC0 source data (see Docs/Shoal.md).
The shipped PNGs are the portable texture sources. Neither a compiler nor this script is used at runtime.
"""

import argparse
import ctypes as ct
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("inputs", type=Path)
parser.add_argument("--out", type=Path, default=root / "SourceArt/Shoal")
parser.add_argument("--only", choices=("sky", "gravel", "wind", "rocks", "cliffs", "contour"))
a = parser.parse_args()
a.out.mkdir(exist_ok=True, parents=True)
cv.setNumThreads(1)
cv.ocl.setUseOpenCL(False)


def save(name, arr):
    assert np.isfinite(arr).all(), name
    data = np.clip(np.rint(arr * 255), 0, 255).astype("uint8")
    f = a.out / (name + ".png")
    Image.fromarray(data).save(f, compress_level=4)
    print(name, data.shape, np.round(arr.mean((0, 1)), 4), f.stat().st_size, flush=True)


def sky():
    source = cv.imread(str(a.inputs / "sky/simons_town_rocks.hdr"), cv.IMREAD_UNCHANGED)
    assert source.shape == (2048, 4096, 3)
    # Only the hemisphere above the horizontal; no photographic foreground water.
    radiance = np.minimum(7.875, source[:1024, :, ::-1])
    save("Horizon", np.log2(1 + 8 * radiance) / 6)
    early = cv.imread(str(a.inputs / "sky/umhlanga_sunrise.hdr"), cv.IMREAD_UNCHANGED)
    assert early.shape == (2048, 4096, 3)
    # The second real light is stronger relative to the sky. Encode a reduced exposure to save highlights.
    radiance = np.minimum(7.875, early[:1024, :, ::-1] * 0.34)
    save("Sunrise", np.log2(1 + 8 * radiance) / 6)


def gravel():
    def channels(tile):
        def read(name):
            value = np.asarray(Image.open(a.inputs / "tile" / tile / (name + ".png")))
            return value.astype("f") / (65535 if value.dtype.itemsize > 1 else 255)

        z = read("height")
        z = (z - np.mean(z)) / np.std(z)
        return read("albedo"), read("normal_gl"), read("ao"), z

    fine, regular = channels("low_tide_rocks"), channels("dry_river_pebbles")
    control = np.random.default_rng(42).standard_normal((11, 11)).astype("f")
    raw = ndi.map_coordinates(control, np.mgrid[0:11:2048j, 0:11:2048j], mode="grid-wrap")
    w = np.clip(0.28 + 0.39 * raw + 0.11 * regular[3], 0, 1)

    def mix(i):
        k = w if i > 1 else w[:, :, None]
        return fine[i] * (1 - k) + regular[i] * k

    alb = mix(0)
    ao = mix(2)
    # Small contrasts in dry grit, plus occasional larger pebbles on the wash line.
    height = np.clip(0.46 + 0.163 * mix(3), 0, 1)
    n = mix(1) * 2 - 1
    n /= np.maximum(0.05, np.linalg.norm(n, axis=2, keepdims=True))
    save("Shingle", np.dstack((alb, height)))
    save("Mineral", np.dstack((n * 0.5 + 0.5, ao)))


def wind():
    # A periodic, directionally filtered slope spectrum and an independent refraction-density mask.
    # Slide the two normal bands separately at runtime. Neither redefines the CPU water level.
    r = np.random.default_rng(872)
    n = 1024
    k = np.fft.fftfreq(n) * n
    x, y = np.meshgrid(k, k)

    def band(scale, angle, width, exponent):
        c, s = np.cos(angle), np.sin(angle)
        f = np.maximum(0.001, np.hypot(c * x + s * y, (-s * x + c * y) * width))
        m = f ** (-exponent) * np.exp(-0.5 * (scale / f) ** 2 - 0.5 * (f / 155) ** 2)
        v = np.fft.ifft2(m * np.fft.fft2(r.normal(size=f.shape))).real
        return v / v.std()

    u = band(6, 0.3, 1.66, 2.4) + 0.065 * band(22, -0.58, 1.34, 2.04)
    grad = lambda z, axis: (np.roll(z, -1, axis) - np.roll(z, 1, axis)) * 0.5
    xy = np.stack([grad(u, i) for i in [1, 0]], axis=-1)
    xy /= xy.reshape(-1, 2).std(0)
    noise = band(4, 0.6, 1.18, 1.35) + 0.43 * band(36, -0.3, 1, 1.24) + 0.29 * band(104, 0.9, 1, 1.1)
    foam = 0.5 + 0.18 * noise
    # Periodic deposition of sunlight refracted by a long/short band combination.
    path = ndi.gaussian_filter(xy, (4, 4, 0), mode="wrap")
    path *= 6.6 / path.std()
    yy, xx = np.mgrid[:n, :n]
    xx = xx - path[:, :, 0]
    yy = yy - path[:, :, 1]
    energy = np.zeros((n, n))
    fx, fy = xx % 1, yy % 1
    for ox in (0, 1):
        for oy in (0, 1):
            np.add.at(
                energy,
                ((np.floor(yy).astype(int) + oy) % n, (np.floor(xx).astype(int) + ox) % n),
                (fx if ox else 1 - fx) * (fy if oy else 1 - fy),
            )
    caustic = ndi.gaussian_filter(energy, 1.08, mode="wrap")
    save("Swell", np.dstack((xy * 0.16 + 0.5, foam, np.sqrt(caustic) * 0.37)))


def read_mesh(name):
    # The supported survey inputs are the three packed streams of Poly Haven's original glTF export.
    folder = a.inputs / "mesh" / name
    g = json.loads((folder / (name + ".gltf")).read_bytes())

    def source(uri):
        p = (folder / uri).resolve()
        assert p.is_relative_to(folder.resolve())
        return p

    blob = source(g["buffers"][0]["uri"]).read_bytes()
    primitive = g["meshes"][0]["primitives"][0]
    attr = primitive["attributes"]

    def array(i, cols, kind=5126):
        record = g["accessors"][i]
        header = g["bufferViews"][record["bufferView"]]
        assert (
            record["componentType"] == kind
            and not header.get("byteStride")
            and header.get("buffer", 0) == 0
        )
        offset = header.get("byteOffset", 0) + record.get("byteOffset", 0)
        return np.frombuffer(
            blob, "<f4" if kind == 5126 else "<u4", count=cols * record["count"], offset=offset
        ).reshape(-1, cols)

    pos, norm, uv = [array(attr[key], c) for key, c in [("POSITION", 3), ("NORMAL", 3), ("TEXCOORD_0", 2)]]
    ix = array(primitive["indices"], 1, 5125).reshape(-1, 3)
    assert (
        ix.max() < len(pos)
        and len(norm) == len(uv) == len(pos)
        and np.isfinite(pos).all()
        and np.isfinite(uv).all()
    )
    assert np.abs(pos).max() < 5 and np.abs(uv).max() < 2
    uri = next(i["uri"] for i in g["images"] if "_diff_" in i["uri"])
    rgb = np.ascontiguousarray(Image.open(source(uri)).convert("RGB"))
    assert rgb.shape[0] == rgb.shape[1] and rgb.shape[0] <= 8192
    return pos, norm, uv, ix, rgb


def rocks():
    with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
        so = Path(tmp) / "shelf.so"
        subprocess.run(
            [
                os.environ.get("CXX", "c++"),
                "-O3",
                "-std=c++20",
                "-fPIC",
                "-shared",
                "-fno-fast-math",
                "-ffp-contract=off",
                "-Wall",
                "-Werror",
                str(Path(__file__).with_name("Shelf.cpp")),
                "-o",
                so,
            ],
            check=True,
        )
        lib = ct.CDLL(str(so))
        project = lib.projectShelf
        shade = lib.shadeShelf
        project.restype = None
        project.argtypes = [ct.c_int] * 3 + [ct.c_void_p] * 4
        shade.restype = None
        shade.argtypes = [ct.c_int, ct.c_float, ct.c_void_p, ct.c_void_p, ct.c_float, ct.c_float]
        n = 2048
        dx = 19.2 / n
        pixels = np.zeros((n, n, 5), "f")
        pixels[:, :, 0] = -1
        az = 0.145
        el = np.radians(16.481)
        sun = np.array([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)])

        def place(mesh, x, y, z, scale, rotation):
            pos, norm, uv, ix, rgb = mesh
            r = np.radians(rotation)
            c, s = np.cos(r), np.sin(r)
            matrix = np.array([[s, c, 0], [0, 0, 1], [-c, s, 0]], "f")
            world = pos @ matrix * scale + np.array((x, y, z), "f")
            world[:, :2] = (world[:, :2] + (4.8, 9.6)) / dx - 0.5
            light = norm @ (matrix @ sun)
            vtx = np.ascontiguousarray(np.column_stack((world, uv, light)), "f")
            project(
                n, len(rgb), len(ix), ix.ctypes.data, vtx.ctypes.data, rgb.ctypes.data, pixels.ctypes.data
            )

        coast = read_mesh("coast_rocks_05")
        stone = read_mesh("boulder_01")
        layout = (root / "Source/Afterform/ShoalLayout.inl").read_text().splitlines()
        for line in layout:
            if line.startswith("//") or not line.strip():
                continue
            row = re.fullmatch(r"AF_SHOAL_STACK\((CapeRock|Basalt), ([.0-9, -]+)\)", line)
            assert row, line
            x, y, z, scale, yaw = map(float, row[2].split(","))
            place(coast if row[1] == "CapeRock" else stone, x, y, z, scale, yaw)
        # Fill pinholes/skirts only where a scan projects; no flat sheets between the headlands.
        z = pixels[:, :, 0]
        missing = (z == -1) & ndi.binary_closing(z > -0.999, iterations=2)
        near = ndi.distance_transform_edt(z == -1, return_distances=False, return_indices=True)
        pixels[missing] = pixels[near[0][missing], near[1][missing]]
        light = np.empty((n, n, 2), "f")
        shade(n, dx, pixels.ctypes.data, light.ctypes.data, az, el)
        # Bleed texture colours by one texel under the footprint; never spread the heights.
        rim = (z == -1) & ndi.binary_dilation(z > -0.999, iterations=3)
        pixels[rim, 1:] = pixels[near[0][rim], near[1][rim], 1:]
        assert z.max() < 3
        code = np.rint((z + 1) * 65535 / 4).astype("uint16")
        hi = code // 256
        lo = code % 256
        save("Shelf", np.dstack((hi.astype("f") / 255, lo.astype("f") / 255, light)))
        save("Ledge", pixels[:, :, 1:])
        shade(n, dx, pixels.ctypes.data, light.ctypes.data, -0.07, np.radians(2.01404))
        save("ShelfDawn", np.dstack((hi.astype("f") / 255, lo.astype("f") / 255, light)))


def cliffs():
    for key, label in [("coast_rocks_05", "CapeRock"), ("boulder_01", "Basalt")]:

        def read(role, key=key):
            (path,) = (a.inputs / "mesh" / key / "textures").glob("*_" + role + "_*.jpg")
            im = Image.open(path).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
            return np.asarray(im, dtype="f") / 255.0

        albedo = read("diff")
        normal = read("nor_gl")
        arm = read("arm")
        normal[:, :, 1] = 1 - normal[:, :, 1]
        save(label + "Color", np.dstack((albedo, arm[:, :, 0])))
        save(label + "Detail", np.dstack((normal, arm[:, :, 1])))


def contour():
    # Four signed horizontal distance fields at 20 cm intervals. The low/high bytes of the
    # shipping survey are the source, so no upstream scans are needed for a contour rebuild.
    source = (a.inputs if a.only else a.out) / "Shelf.png"
    image = np.asarray(Image.open(source), dtype=np.float32)
    assert image.shape == (2048, 2048, 4)
    elevation = (image[..., 0] * 256 + image[..., 1]) * (4.0 / 65535.0) - 1.0
    layers = []
    for tide in (-0.20, 0.0, 0.20, 0.40):
        land = elevation >= tide
        signed = ndi.distance_transform_edt(~land) - ndi.distance_transform_edt(land)
        # Metres in [-.8, 2.4]. Retain useful precision around the water line.
        distance = cv.resize(signed * (19.2 / 2048), (1024, 1024), interpolation=cv.INTER_AREA)
        layers.append(0.25 + distance / 3.2)
    save("Contour", np.dstack(layers))


for job in (sky, gravel, wind, rocks, cliffs, contour):
    if not a.only or job.__name__ == a.only:
        job()

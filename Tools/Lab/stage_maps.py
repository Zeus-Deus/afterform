"""Convert licensed Poly Haven HDRs to matched reflection probes and graded wall plates.
Only the perimeter uses a panorama: the sprung floor, deck and pool are shadow-receiving geometry.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
import json, hashlib, urllib.request

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Environments"
O = R / "SourceArt/Stage"
for d in C, O:
    d.mkdir(exist_ok=True, parents=True)


def fetch(k, res):
    p = C / (k + "_" + res + ".hdr")
    if not p.exists():

        def get(url):
            req = urllib.request.Request(url, headers={"User-Agent": "Afterform-materials/1.0"})
            return urllib.request.urlopen(req, timeout=200).read()

        entry = json.loads(get("https://api.polyhaven.com/files/" + k))["hdri"][res]["hdr"]
        data = get(entry["url"])
        assert hashlib.md5(data).hexdigest() == entry["md5"]
        p.write_bytes(data)
    return cv.imread(str(p), -1)


def png(label, x):
    assert np.isfinite(x).all()
    assert cv.imwrite(
        str(O / (label + ".png")), np.uint8(np.clip(x, 0, 255)), [cv.IMWRITE_PNG_COMPRESSION, 4]
    )


def room(k, label, res, grade, scale, shift):
    src = fetch(k, res)
    H, W, _ = src.shape
    # Color balance in linear space. Match the location for bounce and reflections, soften extreme bulbs.
    src *= np.array(grade[::-1], "f")
    if shift:
        src = np.roll(src, int(W * shift), axis=1)
    probe = cv.resize(src, (1024, 512), interpolation=cv.INTER_AREA)
    light = 0.213 * probe[:, :, 2] + 0.715 * probe[:, :, 1] + 0.072 * probe[:, :, 0]
    probe *= np.minimum(1, 8.0 / np.maximum(0.001, light))[:, :, None]
    # Specular highlights retain headroom. Mean energy normalised across the locations.
    probe *= 0.56 / np.mean(probe[90:365])
    print(label, "reflection probe", probe.min(), probe.max())
    assert cv.imwrite(str(O / ("Env" + label + ".hdr")), probe)
    if label == "Cove":
        return
    # Keep the middle 50 per cent of the equirectangular image at native horizontal resolution.
    # The dome maps vertical coordinates [.125,.625], with v=.5 (horizon) at .75.
    rgb = src[H // 8 : 5 * H // 8] * scale
    rgb = rgb / (1.0 + rgb / 4.5)
    luma = (rgb @ np.array([0.072, 0.715, 0.213], "f"))[:, :, None]
    rgb = rgb * 0.89 + luma * 0.11
    png("Wall" + label, 255 * (rgb / 3.2).clip(0, 1) ** (1 / 2.2))


if __name__ == "__main__":
    room("wrestling_gym", "Gym", "8k", (0.99, 1.0, 1.02), 0.68, -0.042)
    room("indoor_pool", "Deck", "8k", (0.78, 1.04, 1.37), 0.50, 0.402)
    room("studio_small_09", "Cove", "4k", (1.0, 1.0, 1.0), 1, 0)
    rng = np.random.default_rng(147)
    Y, X = np.mgrid[:1024, :1024].astype("f")

    def rnd(n):
        return cv.resize(rng.standard_normal((n, n), dtype="f"), (1024, 1024), interpolation=cv.INTER_CUBIC)

    def smooth(a, b, x):
        q = np.clip((x - a) / (b - a), 0, 1)
        return q * q * (3 - 2 * q)

    def maps(k, c, r, h, s):
        png(k, c)
        png(k + "_R", r)
        dx = -s * (np.roll(h, -1, 1) - np.roll(h, 1, 1))
        dy = -s * (np.roll(h, -1, 0) - np.roll(h, 1, 0))
        N = np.dstack((np.ones_like(dx), dy, dx))
        N /= np.linalg.norm(N, axis=2, keepdims=True)
        png(k + "_N", 127.5 * N + 127.5)

    field = rnd(1024) * 0.68 + rnd(376) * 0.56 + rnd(110) * 0.23 + rnd(31) * 0.23
    grain = field + 0.28 * np.sin((X + Y) * np.pi / 2) * np.cos((X - Y) * np.pi / 3)
    joint = np.minimum(np.abs(X % 512 - 256), np.abs(Y % 512 - 256))
    seam = 1 - smooth(1.0, 4.0, joint)
    weave = 1 + grain * 0.026 + rnd(13) * 0.018 + rnd(7) * 0.021 - 0.24 * seam
    maps(
        "Canvas",
        weave[:, :, None] * np.array([135, 89, 36]),
        129 + 16 * seam + grain * 5 + rnd(14) * 11,
        grain * 0.17 - seam * 1.7 + rnd(22) * 0.45,
        0.20,
    )
    # Thick, square stone deck tiles with a non-slip ridged perimeter and darker grout.
    repeats = np.minimum(abs(X % 256 - 128), abs(Y % 256 - 128))
    edge = 1 - smooth(1.5, 4.5, repeats)
    stone = rnd(4) * 9 + rnd(7) * 4 + rnd(41) * 2 + field * 4 + np.sin(0.14 * Y + 0.04 * X + rnd(8)) * 2.2
    c = (np.array([157.0, 177.0, 189.0]) + stone[:, :, None]) * (1.0 - edge[:, :, None] * 0.44)
    maps("Terrazzo", c, 105 + 29 * edge + rnd(18) * 6 + field * 4, field * 0.18 - edge * 2.6, 0.19)
    # Rippled, reflective water, multiple moving normal layers are combined in Unreal.
    waves = rnd(14) * 0.79 + rnd(25) * 0.41 + rnd(8) * 1.28 + rnd(41) * 0.17
    waves += np.sin(2 * np.pi * Y * 21 / 1024 + np.cos(2 * np.pi * X * 6 / 1024)) * 1.44
    caustic = (1 - smooth(0.01, 0.37, abs(waves))) * 0.30 + 0.70
    caustic += 0.19 * rnd(7)
    maps(
        "Water", np.array([167, 138, 28]) * caustic[:, :, None], np.clip(28 + waves * 3, 15, 62), waves, 0.43
    )
    print("Stage material sources complete", flush=True)

"""Balance the fine pigment and roughness of registered faces, not a screen filter.
Run on the maps after face_bands, before reimport. Input: an immutable Maps directory.
The surface is rasterized in head space so that the regions cross UV seams correctly.
"""

from pathlib import Path
import sys
import tempfile
import cv2 as cv
import numpy as np
from PIL import Image
from textiles import raster, save, dest, cache, smooth


def areas(who):
    data = np.load(cache / (who + "_atlas.npz"))
    pos = np.load(cache / (who + "_contact.npz"))["position"]
    fields = np.column_stack((pos, data["fields"][:, 4])).astype("f")
    with tempfile.NamedTemporaryFile(prefix=who + "_tone_", suffix=".npz", dir=cache) as tmp:
        np.savez(tmp, uvt=data["uvt"], tris=data["tris"], fields=fields)
        tmp.flush()
        coords, valid, gap, i = raster(Path(tmp.name))
    # The shared rasterizer appends its two ambient-occlusion fields.
    x, y, z, ny = coords[valid, :4].T
    z -= 158.837 if who == "Mira" else 172.235
    # Leave the eyelids, lips and scalp alone. An ellipse for each eye rather than
    # a horizontal band avoids losing the detail on the bridge between them.
    ax = abs(x)
    eye = np.hypot((ax - 3.16) / 1.76, (z + 0.07) / 0.83)
    lip = np.hypot(x / 2.87, (z + 6.46) / 1.37)
    gate = smooth(-6.8, -11.4, y) * smooth(0.1, 0.48, -ny) * smooth(7.7, 5.25, ax)
    gate *= smooth(-10.0, -7.9, z) * smooth(5.1, 3.54, z) * smooth(0.66, 1.52, eye) * smooth(0.65, 1.32, lip)
    gate = gate[i] * smooth(5.0, 1.0, gap)
    forehead = smooth(1.0, 2.8, z)[i]
    cheek = (smooth(1.52, 3.0, ax) * smooth(-0.4, -1.62, z) * smooth(-6.0, -4.25, z))[i]
    nose = (smooth(1.9, 0.77, ax) * smooth(-4.0, -2.95, z) * smooth(1.92, 0.47, z))[i]
    return gate, forehead, cheek, nose


def paint(src, who):
    gate, forehead, cheek, nose = areas(who)
    female = who == "Mira"
    # Reject any facial correction in the bleed of an adjacent texture island.
    core = np.asarray(Image.open(src / (who + "_Optics.png")))[:, :, 1] > 20
    gate *= core
    ys, xs = np.nonzero(gate > 0.00001)
    s = np.s_[ys.min() - 10 : ys.max() + 11, xs.min() - 10 : xs.max() + 11]
    gate, forehead, cheek, nose = (a[s] for a in (gate, forehead, cheek, nose))
    print(who, "visible face, gradient weights", len(xs), np.percentile(gate[gate > 0], [15, 50, 80]))
    assert 40000 < len(xs) < 230000
    blend = gate[:, :, None]

    def weight_smooth(image, radius):
        def blur(v):
            return cv.GaussianBlur(v, (0, 0), radius)

        # Do not mix in padding, eye interiors, fabric or an adjacent island.
        mass = blur(gate).clip(0.0001)
        if image.ndim == 3:
            return blur(image * blend) / mass[:, :, None]
        return blur(image * gate) / mass

    def read(prefix, key):
        return np.array(Image.open(src / (prefix + key + ".png")))

    for kit in ("", "Short", "Race", "Swim"):
        prefix = who + "_" + kit
        base = read(prefix, "Base")
        rgb = base[s][:, :, :3].astype("f")
        low = weight_smooth(rgb, 1.33)
        local = rgb - low
        # Reduce contrast only at the finest pigment scale, and preserve the
        # sparse dark follicles, folds and broad character of the reference.
        # The cheek freckles are low-density pigment, not noise. Prefer the
        # gentler of the two calibrated responses in broad window light.
        guard = 1.0 - 0.84 * smooth(6.0, 21.0, abs(local.mean(2)))
        soften = (0.123 if female else 0.204) + 0.077 * cheek + 0.036 * forehead - 0.032 * nose
        pigment = local * (soften * guard)[:, :, None]
        # Small, broad changes in chroma belong to the skin, not the lights.
        # Cooler across the forehead, warmer at the cheeks. Keep local luma
        # near its input, with no coloured pixels on the garment or sclera.
        cool = np.array([-2.3, 0.51, 1.42] if female else [-2.56, 0.66, 1.23], dtype="f")
        flush = np.array([2.31, -0.42, -1.62] if female else [0.88, 0.57, -1.1], dtype="f")
        tint = (0.46 + 0.62 * forehead - 0.38 * cheek)[:, :, None] * cool
        tint += (cheek + 0.68 * nose)[:, :, None] * flush
        outcome = rgb + blend * (tint - pigment)
        base[s][:, :, :3] = np.rint(outcome).clip(0, 255).astype("uint8")
        save(prefix + "Base", base)
        rough = read(prefix, "Rough")
        r = rough[s].astype("f")
        scatter = read(prefix, "Optics")
        assert not np.any((gate > 0.01) & (scatter[s][:, :, 1] < 20))
        # Keep the nose's oil lobe, broaden reflections on the temple and
        # cheek. Stubble stays dark rather than glittering at grazing angles.
        r += gate * (
            (0.28 if female else 0.36) * (weight_smooth(r, 0.97) - r)
            + (1.7 if female else 4.1)
            + 1.12 * cheek
            - 1.36 * nose
        )
        rough[s] = np.rint(r).clip(0, 255).astype("uint8")
        save(prefix + "Rough", rough)
        gloss = scatter[s][:, :, 2].astype("f")
        gloss -= gate * (1.55 if female else 5.85) * (1.0 - 0.48 * nose)
        scatter[s][:, :, 2] = np.rint(gloss).clip(0, 255).astype("uint8")
        save(prefix + "Optics", scatter)


if __name__ == "__main__":
    src = Path(sys.argv[1])
    assert src.resolve() != dest.resolve()
    for who in ("Mira", "Theo"):
        paint(src, who)

"""Qualify the finer eye layers independently of strong illumination or faked camera effects."""

from pathlib import Path
import numpy as np
from PIL import Image
import cv2 as cv

D = Path(__file__).resolve().parents[1] / "SourceArt/Lab/Maps"
for who in ("Mira", "Theo"):
    lash = np.array(Image.open(D / (who + "_Eyelashes.png")))
    brow = np.array(Image.open(D / (who + "_Eyebrows.png")))
    rgb = lash[lash[:, :, 3] > 71, :3].astype("f")
    print(
        who,
        "cutout count, pigment variation and median",
        len(rgb),
        np.round(rgb.std(0), 2),
        np.median(rgb, 0),
    )
    assert np.mean(rgb.std(0)) > 6.5, "One flat dark pigment across the entire lash card"
    assert 10500 < len(rgb) < (33200 if who == "Mira" else 18500)
    for scale in (2, 4):
        x = cv.resize(lash[:, :, 3], (512 // scale, 512 // scale), interpolation=cv.INTER_AREA)
        ink = (x > 71).sum() * scale**2
        assert 7500 < ink < (39200 if who == "Mira" else 24000), (
            "Eye markings vanish or merge into opaque patches"
        )
    y = brow[brow[:, :, 3] > 71, :3].astype(float)
    assert y[:, 0].mean() > (79 if who == "Mira" else 69), "Brow too close to the darkest lashes"
    assert np.median(rgb[:, 0]) >= 54 and np.median(rgb[:, 0]) <= 93
print("PASS: pigmented, tapered lashes and softer brows even after downsampling")

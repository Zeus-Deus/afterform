"""Author independent brow raises and slight compressions on each fitted head.
One low-frequency deformation carries both the arch and its underlying skin.
The paired player controls are animation only: they never enter the contact mesh.
"""

from pathlib import Path
import numpy as np
from lids import smooth

C = Path(__file__).resolve().parents[2] / "Saved/Lab/Cache"


def sculpt(name):
    raw = np.load(C / (name + "_extras.npz"))
    fit = np.load(C / (name + "_tailor.npz"))
    p = fit["p"][: len(raw["p"])]
    x, y, z = p.T
    cz = fit["centres"][0, 2]
    h = z - cz
    region = np.zeros(len(p), bool)
    region[np.unique(raw["f"][np.isin(raw["materials"], [0, 2])])] = True
    male = name == "Theo"
    # Blend above the eyelid crease. The outer tail lifts less than the centre,
    # and the glabella relaxes outward from the bridge as the arch rises.
    spread = smooth(0.32 if male else 0.44, 1.24 if male else 1.37, h) * smooth(4.37, 1.76, h)
    fade = smooth(-8.8, -11.91, y) * spread * region
    out = {}
    for key, sign in [("BrowL", 1), ("BrowR", -1)]:
        a = x * sign
        area = smooth(0.08, 1.48, a) * smooth(6.26, 3.83, a) * fade
        pad = np.exp(-(((a - 2.36) / 1.96) ** 2))
        peak = (0.135 if male else 0.151) * (1.0 + sign * (0.072 if male else -0.049))
        move = np.zeros_like(p)
        move[:, 0] = sign * area * (0.016 + 0.015 * pad)
        move[:, 1] = area * (-0.026 + 0.014 * pad)
        move[:, 2] = area * peak * (0.68 + 0.32 * pad)
        move[np.linalg.norm(move, axis=1) < 0.00015] = 0.0
        out[key] = move.astype("f")
    np.savez(C / (name + "_brow.npz"), **out)


if __name__ == "__main__":
    for name in ("Mira", "Theo"):
        sculpt(name)

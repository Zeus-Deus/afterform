"""Separate garment and skin detail from the diffuse, low-frequency variation between Lumen runs.

The pose, exposure, light rig and controller trace must match independently. A new fully uniform
image tint, missing effect, or whole-room texture change must not count as a material response.
"""

import numpy as np
import cv2 as cv


def measure(a, b):
    assert a.shape == b.shape == (1080, 1920, 3)
    rgb = a.astype("f") - b.astype("f")
    delta = np.abs(rgb).max(2)
    # Separate large patches of indirect light from individual glints, edge tint and thread detail.
    glints = np.abs(rgb - cv.GaussianBlur(rgb, (0, 0), 3.7)).max(2)
    near = np.s_[195:836, 805:1115]

    def distant(field):
        return np.hstack((field[48:417, 75:445], field[48:417, 1475:1845]))

    body, room = delta[near], distant(delta)
    fine, control = glints[near], distant(glints)
    energy = float(fine.mean())
    background = float(control.mean())
    direct = float((body > 18).mean())
    unrelated = float((room > 18).mean())
    count = int((body > 13).sum())
    ok = (
        count > 780
        and background < 2.4
        and energy > 1.3 * background
        and direct > 0.006
        and direct > 2.5 * unrelated
        and np.quantile(body, 0.98) > 14
    )
    return bool(ok), count, tuple(round(q, 4) for q in (energy, background, direct, unrelated))

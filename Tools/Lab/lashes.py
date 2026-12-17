"""Regrade the four fitted lash islands, without moving the blink shapes.
Run after fibres, using fresh MPFB lash sources instead of repeatedly filtering a baked result.
"""

from pathlib import Path
import numpy as np
import cv2 as cv
from PIL import Image
from fibres import img, save, eyebrows, smooth, dest


def paint(name):
    female = name == "Mira"
    kind = "eyelashes02" if female else "eyelashes01"
    src = img(f"eyelashes/{kind}/{kind}.png")
    a = (src[:, :, 3].astype("f") / 255.0) ** 1.65
    y, x = np.mgrid[:512, :512].astype("f")
    rng = np.random.default_rng(62522 if female else 127)

    def gesture(sy, sx):
        return cv.resize(rng.standard_normal((sy, sx), dtype="f"), (512, 512), interpolation=cv.INTER_CUBIC)

    # The sparse lower layer benefits from softer, paler tips and varying lengths.
    lower = smooth(270, 307, y)
    length = gesture(9, 53)
    strands = gesture(11, 125)
    xx = x + 0.50 * length + 0.31 * strands
    yy = y + (0.96 * length + 0.55 * gesture(5, 73)) * (1.0 + lower * 0.67)
    a = cv.remap(a, xx, yy, cv.INTER_CUBIC, borderMode=cv.BORDER_CONSTANT).clip(0, 1)
    # Estimate the original clump width then erode it in coverage space, not
    # with a higher alpha-test threshold that could drop all lower mip levels.
    dist = cv.distanceTransform((a > 0.38).astype("uint8"), cv.DIST_L2, 5)
    core = smooth(0.2, 2.1, dist)
    value = (0.52 + 0.27 * core) * a ** (1.11 + 0.10 * lower)
    value *= np.clip(0.95 + length * 0.10 + strands * 0.088, 0.57, 1.17)
    value *= 1.0 - lower * (0.195 if female else 0.35)
    if not female:
        value *= 0.942
    pigmentation = (
        66.0 + (9 if not female else 0) + lower * 16.0 + (1.0 - a) * 19.0 + strands * 9.0 + length * 5.2
    )
    rgb = np.stack([pigmentation, pigmentation * 0.725 + 1.5, pigmentation * 0.59 + 2.7], 2)
    # The card is alpha-tested at 0.28. Thin broad bundles without erasing
    # the core where lashes meet the margin. At this resolution a tiny
    # disconnected island reads as a floating dark point during a blink.
    alpha = np.rint(value * 255.0).clip(0, 255).astype("f")
    contraction = 0.386 if female else 0.063
    alpha -= contraction * (alpha - cv.erode(alpha, np.ones((3, 3), np.uint8)))
    _, clusters, stats, _ = cv.connectedComponentsWithStats((alpha >= 71.5).astype("uint8"), 8)
    alpha[stats[:, cv.CC_STAT_AREA][clusters] < 18] = 0.0
    save(name, "Eyelashes", np.dstack((rgb, alpha)))
    eyebrows(name)
    brow = np.array(Image.open(dest / (name + "_Eyebrows.png"))).astype("f")
    # Break up the upper edge when the face is illuminated from the side.
    w = gesture(28, 66)
    q = gesture(16, 87)
    brow = cv.remap(brow, x + 0.51 * w, y + 0.49 * q, cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT)
    brow[:, :, :3] += np.stack([8.0 + q * 3.0, 6.5 + q * 2.7, 5.0 + q * 2.0], axis=2)
    save(name, "Eyebrows", brow)


if __name__ == "__main__":
    for who in ("Mira", "Theo"):
        paint(who)

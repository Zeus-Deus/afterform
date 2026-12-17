"""Branching surface vessels and independent iris crypts in eye texture space.
Run from a fresh MPFB eye source. Do not iterate over a baked eye or change alpha.
"""

from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image
from fibres import eyes, dest, save, smooth


def trace(eye, who, cx, cy, number):
    rng = np.random.default_rng((1709 if who == "Mira" else 20473) + 91 * number)
    width = 240
    image = eye[cy - width : cy + width, cx - width : cx + width, :3]
    y, x = np.mgrid[-width:width, -width:width].astype("f")
    r = np.hypot(x, y)
    phi = np.arctan2(y, x)
    # Angular offsets differ between eyes. The physical pupil remains on the
    # rig's visual axis. Distort only the limbus, collarette, and stroma.
    noise = rng.uniform(-np.pi, np.pi, 9)
    fan = (
        phi
        + 0.02 * np.sin(7.0 * phi + noise[0] + r * 0.044)
        + 0.013 * np.sin(12.0 * phi + noise[3] - r * 0.019)
    )
    ripple = (
        1.6 * np.sin(6 * phi + noise[6])
        + 0.51 * np.cos(18 * fan + noise[1])
        + 0.8 * np.sin(4 * phi + noise[8])
    )
    offset = (ripple + 0.94 * np.sin(61 * fan + noise[3])) * smooth(22.0, 59.0, r) * smooth(124.0, 94.0, r)
    dx = (width + x + x * offset / np.maximum(r, 1.0)).astype("f")
    dy = (width + y + y * offset / np.maximum(r, 1.0)).astype("f")
    rgb = cv.remap(image, dx, dy, cv.INTER_CUBIC, borderMode=cv.BORDER_REFLECT)
    density = smooth(32.0, 53.0, r) * smooth(96.0 if who == "Mira" else 101.0, 76.0, r)
    fine = (
        9.3 * np.sin(49 * fan + 0.025 * r + noise[1])
        + 6.9 * np.cos(85 * fan - 0.017 * r + noise[5])
        + 5.1 * np.sin(97 * fan + 0.025 * r + noise[4])
    )
    ring = r - 58.0 - 3.2 * np.sin(9 * fan + noise[4]) - 2.4 * np.sin(26 * fan + noise[1])
    fine += np.exp(-((ring / 4.0) ** 2)) * 13.2 - 6.0 * np.exp(-(((ring - 5.0) / 3.6) ** 2))
    rgb += (fine * density)[:, :, None] * [1.0, 0.92, 0.76]
    hue = (5.9 * np.sin(16 * fan + noise[0]) + 0.41 * fine) * density
    rgb += hue[:, :, None] * [1.0, 0.28, -0.43]
    # Thin, tapering capillaries from both corners. Vary path, angle and
    # length without touching iris or adding a red disk around it.
    field = np.zeros((width * 4, width * 4), np.uint8)

    def vessel(p0, direction, dist, power, fork):
        a = rng.uniform(-1.0, 1.0)
        phase = rng.uniform(-np.pi, np.pi)
        t = np.linspace(0.0, 1.0, int(dist * 0.84) + 2)
        curve = (np.sin(t * 7.0 + phase) - np.sin(phase)) * a * 4.8 + 0.77 * np.sin(t * 22.0 + a) * np.sin(
            t * np.pi
        )
        un = np.array((np.cos(direction), np.sin(direction)))
        perp = np.array((-un[1], un[0]))
        path = p0[None, :] + dist * t[:, None] * un + curve[:, None] * perp
        screen = np.round(2 * (path + width)).astype("i")
        for j in range(len(t) - 1):
            shade = int(power * (1.0 - t[j] ** 1.5))
            cv.line(
                field,
                tuple(screen[j]),
                tuple(screen[j + 1]),
                shade,
                2 if t[j] < 0.5 and fork else 1,
                cv.LINE_AA,
            )
        if fork:
            for k in range(2):
                j = rng.integers(len(t) // 7, len(t) * 2 // 3)
                vessel(
                    path[j],
                    direction + (-1 if k else 1) * rng.uniform(0.20, 0.61),
                    dist * rng.uniform(0.19, 0.62),
                    power * rng.uniform(0.63, 0.91),
                    False,
                )

    for side in (-1, 1):
        for _ in range(31):
            az = rng.uniform(-0.91, 0.91) + (np.pi if side < 0 else 0.0)
            start = rng.uniform(186.0, 231.0) * np.array([np.cos(az), np.sin(az)])
            vessel(
                start,
                az + np.pi + rng.uniform(-0.36, 0.36),
                rng.uniform(47.0, 124.0),
                rng.uniform(140, 238),
                True,
            )
    cap = (
        cv.resize(cv.GaussianBlur(field, (5, 5), 0.67), (480, 480), interpolation=cv.INTER_AREA).astype("f")
        / 255.0
    )
    arc = smooth(108.0, 140.0, r) * smooth(230.0, 204.0, r)
    cap *= arc
    rgb += cap[:, :, None] * [9.2, -28.0, -19.5]
    # A thin warmer scleral edge. Never bake in a light; the runtime shader
    # still supplies the two corneal reflections and the rotating highlight.
    edge = smooth(116.0, 182.0, abs(x)) * smooth(228.0, 193.0, r)
    rgb += edge[:, :, None] * [3.5, -1.7, -1.2]
    image[:] = rgb


for name in ("Mira", "Theo"):
    eyes(name)
    path = dest / (name + "_Eyes.png")
    source = np.asarray(Image.open(path))
    art = source.astype("f")
    for i, (x, y) in enumerate(((300, 719), (724, 303))):
        trace(art, name, x, y, i)
    assert np.array_equal(art[:, :, 3], source[:, :, 3])
    save(name, "Eyes", art)
    print(name, "stroma and sclera treatment; cornea intact")

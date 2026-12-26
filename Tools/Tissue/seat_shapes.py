"""Morph shapes for a seat that folds, stretches and swings with the leg.

Every shape is a function of position only, so running it on a body and on its clothing moves both together.
Units are cm in the bind pose: X lateral, Y forward, Z up. Needs NumPy only.

    shapes = seat(points, hip=(10, 0, 84), side=1, fold=-11, depth=1.2)

`hip` is the thigh joint, `side` is the sign of X on that side, `fold` the height of the crease under the seat
relative to the joint and `depth` how deep it gets. Returns offsets named Crease and Stretch, and the weights Seat and
Thigh. For the solver's three axis morphs move the points by weight * MorphSpanCm along X, Y and Z.
"""
import numpy as np


def ease(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, at, width):
    return np.exp(-(((x - at) / width) ** 2))


def fold_height(points, hip):
    """Find the crease: the most hollow point of the outline between the seat and the thigh."""
    p = np.asarray(points, float) - hip
    side = np.sign(hip[0])
    z = np.arange(-20, 6, 1.0)
    strip = np.abs(p[:, 0] + side * abs(hip[0]) * 0.15) < 2
    rows = [-p[strip & (np.abs(p[:, 2] - h) < 0.8), 1] for h in z]
    back = np.array([r.max() if len(r) else np.nan for r in rows])
    ok = ~np.isnan(back)
    if ok.sum() < 10:
        return -11.0
    back = np.convolve(np.interp(z, z[ok], back[ok]), np.ones(3) / 3, 'same')
    hollow = back[4:-2] - 2 * back[3:-3] + back[2:-4]
    return float(np.clip(z[3:-3][np.argmax(hollow)], -15, -7))


def seat(points, hip, side, fold=-11.0, depth=1.0):
    p = np.asarray(points, float)
    hx = abs(hip[0])
    u = side * p[:, 0]
    back = hip[1] - p[:, 1]
    z = p[:, 2] - hip[2]
    # The crease runs level near the middle, lifts a little and fades towards the outside.
    line = fold + 0.018 * np.clip(u - 0.6 * hx, 0, None) ** 2
    d = z - line
    across = ease(u, 0.3, 4.5) * (1 - ease(u, hx - 2, hx + 8))
    behind = ease(back, -1.5, 3.5)
    gate = across * behind * depth
    crease = np.zeros_like(p)
    crease[:, 1] = -gate * (-0.9 * bump(d, 0, 1.4) + 0.50 * bump(d, 3.6, 2.8) + 0.22 * bump(d, -3.4, 2.4))
    crease[:, 2] = gate * (-0.75 * bump(d, 2.2, 2.4) + 0.22 * bump(d, -2.0, 1.8))
    # Raised leg: the seat is pulled down over the bone, so it gets longer and flatter and the crease fills.
    wide = ease(u, 0.8, 9) * (1 - ease(u, hx + 1, hx + 11)) * ease(back, 0, 8) * depth
    stretch = np.zeros_like(p)
    stretch[:, 1] = wide * (1.9 * bump(z, -2.0, 7.5) - 0.9 * bump(d, -4, 5))
    stretch[:, 2] = wide * (-1.0 * bump(z, -4, 6))
    # What swings: full over the seat, gone at the waist and the bone. It fades slowly through the crease, or the
    # seat drops over the thigh with a hard edge. Both sides share the middle and add up to one there: sides that
    # stop at the centre line pull apart in a sharp fold.
    hang = ease(u, -4, 4) * (1 - 0.75 * ease(u, hx + 2, hx + 9)) * ease(back, -1, 7)
    weight = hang * (1 - ease(z, -2, 15)) * ease(d, -10, 6)
    round_ = np.hypot(u - hx * 1.1, back)
    thigh = ease(u, 0.2, 6) * ease(round_, 1, 7) * bump(z, -18, 7) * (1 - ease(d, -9, 6))
    return {'Crease': crease, 'Stretch': stretch, 'Seat': weight, 'Thigh': thigh}

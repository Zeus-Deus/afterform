"""Subtle, artist-controlled breathing and focus shapes. Coordinates in centimetres.
Move the jaw and both sides of the lip line continuously instead of cutting an opening.
Use the same rest coordinates as the sculpt and keep eye and hair surfaces fixed.
"""

from pathlib import Path
import numpy as np

C = Path(__file__).resolve().parents[2] / "Saved/Lab/Cache"


def smooth(lo, hi, x):
    p = np.clip((x - lo) / (hi - lo), 0, 1)
    return p * p * (3.0 - 2.0 * p)


def sculpt(who):
    raw = np.load(C / (who + "_extras.npz"))
    data = np.load(C / (who + "_tailor.npz"))
    p = data["p"][: len(raw["p"])]
    x, y, z = p.T
    a = np.abs(x)
    s = np.tanh(x * 1.6)
    h = z - data["centres"][0, 2]
    male = who == "Theo"
    # Signed vertical distance to the middle of the rest lips, narrowing
    # toward the corners. Same spatial field on both sides of the seam.
    v = h + (6.75 if male else 5.84) + 0.038 * np.minimum(a, 2.4) ** 2
    allowed = np.zeros(len(p), bool)
    allowed[np.unique(raw["f"][raw["materials"] == 0])] = True
    extent = (
        smooth(-7.3, -13.7, y)
        * smooth(-1.5, -2.61, h)
        * smooth(-12.9, -9.6, h)
        * smooth(6.96, 5.08, a)
        * allowed
    )
    radius = 2.49 if male else 2.26
    cheek = np.exp(-(((a - 3.98) / 1.62) ** 2) - ((v - 1.6) / 1.98) ** 2)
    corner = np.exp(-(((a - radius) / 1.09) ** 2) - ((v - 0.09) / 0.98) ** 2)
    lip = np.exp(-((x / 1.94) ** 4) - (v / 0.98) ** 2)
    jaw = smooth(1.81, -1.69, v) * np.exp(-((a / 5.3) ** 4))
    lower = smooth(0.74, -0.59, v) * lip
    asym = 1.0 + (0.135 if male else -0.156) * np.tanh(0.94 * x)
    breath = np.zeros_like(p)
    # Relax the jaw down and back, easing the mouth corners independently
    # and rolling the lower lip in. Do not separate duplicate seam vertices.
    breath[:, 0] = -0.045 * s * corner - 0.032 * s * cheek + 0.038 * jaw * (-1.0 if male else 1.0)
    breath[:, 1] = 0.055 * jaw + 0.070 * lower + 0.027 * cheek - 0.051 * corner
    breath[:, 2] = -0.217 * jaw - 0.024 * lower + (0.136 * corner + 0.049 * cheek) * asym
    press = np.zeros_like(p)
    # Effort draws the central lips closer, lifts the cheeks and pulls the
    # corners laterally. Attenuate this shape before applying an exhale.
    press[:, 0] = s * (0.14 * corner + 0.037 * lip + 0.055 * cheek) * asym
    press[:, 1] = 0.076 * lip - 0.064 * cheek + 0.062 * corner + 0.032 * jaw
    press[:, 2] = 0.108 * jaw + 0.104 * cheek * asym - 0.041 * corner - 0.065 * lip * np.tanh(2.4 * v)
    for value in (breath, press):
        value *= extent[:, None]
        value[np.linalg.norm(value, axis=1) < 0.00015] = 0.0
    np.savez(C / (who + "_effort.npz"), Exhale=breath.astype("f"), Brace=press.astype("f"))


if __name__ == "__main__":
    for who in ("Mira", "Theo"):
        sculpt(who)

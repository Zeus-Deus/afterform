"""Use the warm, dark underlayer to identify hair, then check what happens to that region in the live comparison.
A bloom of achromatic fibre reflections can turn dark hair bright grey. The region must retain its pigment
in both indoor HDR and outdoor lighting, without suppressing directional sheen or texture.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    if "--desktop" in sys.argv:
        a, b = ["fibreOn", "fibreOff"] if who == "Mira" else ["fibreTheo", "liteTheo"]
        paths = [root / (key + ".png") for key in (a, b)]
        region = np.s_[29:230, 505:1010]
    else:
        paths = [root / (who + "Light7" + key) / "frame00020.png" for key in ("", "Lite")]
        region = np.s_[25:438, 770:1800]
    on, off = [cv.imread(str(path))[region][:, :, ::-1].astype(float) for path in paths]
    red, green, blue = off.transpose(2, 0, 1)
    m = (red < 83) & (red - blue > 4) & (red > green) & (green < 70)
    m = cv.erode(m.astype("uint8"), np.ones((4, 4), np.uint8)) > 0
    assert m.sum() > 6500, "Camera or lighting changed; no reliable crown mask"
    rgb = on[m]
    highlights = np.mean((np.abs(rgb[:, 0] - rgb[:, 2]) < 16) & (rgb[:, 2] > 97))
    p = np.percentile(rgb, [10, 50, 90], axis=0)
    print(
        who,
        int(m.sum()),
        "samples; median and p90",
        np.round(p[1:, :], 1).tolist(),
        "neutral flare",
        round(float(highlights), 4),
    )
    assert highlights < 0.065 and p[1, 2] < 81.0, "Hair reads as silver under the key light"
    assert p[1, 0] - p[1, 2] > 8.0 and p[2, 0] - p[0, 0] > 13.0, (
        "Loss of warm pigment or natural highlight variation"
    )
    assert np.mean(np.abs(rgb - off[m])) > 2.0, "Groom is not contributing"
print("PASS: warm pigment, controlled specular and visible strand texture")

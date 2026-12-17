"""Tie the response of both pupils to changing light in the real player, not to an animation clock.
A same-scene no-reflex run must otherwise be identical and cannot darken the entire face.
"""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

base = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    values = {}
    for tag in ("Shade", "Bright"):
        dynamic = base / (who + tag)
        fixed = base / (who + tag + "Static")
        q = json.loads((dynamic / "report.json").read_bytes())
        assert "pupil_scale" in q, "No measured light-dependent pupil response"
        values[tag] = q["pupil_scale"]
        assert 0.74 < values[tag] < 1.28
        assert json.loads((fixed / "report.json").read_bytes())["pupil_scale"] == 1.0
        assert (dynamic / "series.csv").read_bytes() == (fixed / "series.csv").read_bytes()
        for k in (14, 20):
            a, b = [cv.imread(str(path / f"frame{k:05d}.png")) for path in (dynamic, fixed)]
            assert a.shape == b.shape == (1440, 2560, 3)
            delta = cv.absdiff(a, b).astype(float).max(2)
            hit = []
            for x in (1198, 1383):
                eye = delta[470:617, x - 64 : x + 64]
                hit.append(int((eye > 14).sum()))
            mask = np.ones_like(delta, bool)
            mask[466:631, 1067:1529] = False
            print(
                who,
                tag,
                k,
                "scale",
                values[tag],
                "changed pixels",
                hit,
                "mean away",
                round(float(np.mean(delta[mask])), 3),
            )
            assert min(hit) > 40 and max(hit) < 1700 and np.mean(delta[mask]) < 1.8, (
                "Pupil edit must affect both eyes and stay local"
            )
    assert values["Shade"] > 1.085 and values["Bright"] < 0.915, (
        "Pupil should narrow as the key light increases"
    )
print("PASS: bilateral light reflex and localized pupil shading in both athletes")

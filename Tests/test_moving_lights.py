"""Relight both walking subjects mid-grab; no lost anchor, false drag or pose resets."""

from pathlib import Path
import sys, csv, itertools
import numpy as np
import cv2 as cv

root = Path(sys.argv[1])
files = sorted((root / "instance/Saved/Measurements").glob("*.csv"))
assert len(files) == 1, "Expected one measurement export"
rows = list(csv.DictReader(files[0].open()))
for who in ("Mira", "Theo"):
    events = [r for r in rows if r["athlete"] == who and r["tool"] == "grab"]
    held = [r for r in events if r["held"] == "1" and float(r["grip_cm"]) > 3.1]
    assert len(held) > 245, f"No sustained grip through all four lights on {who}"
    assert len({r["anchor_tri"] for r in events}) == len({r["contact_id"] for r in events}) == 1
    assert len({r["scene"] for r in held}) == 1
    assert max(float(r["drag_cm"]) for r in held) < 0.002, "A lighting change introduced motion at the mouse"
    assert min(float(r["surface_mm"]) for r in held[47:]) > 4.0
    assert events[-1]["held"] == "0"

    def signature(r):
        return tuple(float(r[t]) for t in ("light_yaw", "key_gain", "warmth", "exposure_ev"))

    groups = [(key, list(data)) for key, data in itertools.groupby(held, key=signature)]
    print(who, [(q[0], len(q[1])) for q in groups])
    assert len(groups) == 5 and len(set(k for k, _ in groups)) == 4 and groups[0][0] == groups[-1][0]
    assert all(len(trial) > 18 for _, trial in groups)
    assert all(r["motion"] == "1" for r in groups[2][1] + groups[3][1] + groups[4][1])
    assert np.ptp([float(r["phase"]) for r in held]) > 0.79
    assert np.ptp([float(r["head_z"]) for r in held]) > 1.0
    assert np.allclose(np.diff([float(r["seconds"]) for r in held]), 1 / 120, atol=0.00001)
    img = cv.imread(str(root / (who + "Released.png")))
    assert img is not None and img.shape == (810, 1440, 3)
    b, g, r = np.moveaxis(img[494:520, 1290:1415].astype("i"), -1, 0)
    ink = (g - r > 30) & (g > 145) if who == "Mira" else (r - g > 30) & (r > 145)
    assert ink.sum() > 95, "No return time in contact panel"
print("PASS: both athletes walked, grip survived all light changes, no false shear, return visible")

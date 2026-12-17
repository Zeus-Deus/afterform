"""Rendering acceptance for fitted swim caps. Require the accent stripes to follow a moving head."""

from pathlib import Path
import sys, csv, json
import cv2 as cv
import numpy as np

R = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    for angle in (23, 125):
        take = R / (who + "Cap" + str(angle))
        f = json.loads((take / "report.json").read_text())
        assert f["bindings_ok"]
        rows = list(csv.DictReader((take / "series.csv").open()))
        assert all(r["athlete"] == who and r["kit"] == "2" and r["cap"] == "1" for r in rows)
        loc = []
        for k in (3, 5, 8, 10, 13, 16, 19, 22):
            img = cv.imread(str(take / f"frame{k:05d}.png"))
            assert img is not None
            b, g, r = img[195:535, 711:1209].astype("f").transpose(2, 0, 1)
            if who == "Mira":
                sel = (g - r > 37) & (b - r > 33) & (abs(b - g) < 41) & (g > 95)
            else:
                sel = (r - g > 51) & (g - b > 39) & (r > 148) & (b < 112)
            count, lab, stat, centres = cv.connectedComponentsWithStats(sel.astype("uint8"), 8)
            # Orange skin highlights can be larger than the upper stripe. Identify the
            # first long horizontal accent instead of tracking a changing area rank.
            candidates = np.where((stat[:, cv.CC_STAT_WIDTH] > 85) & (stat[:, cv.CC_STAT_AREA] > 100))[0]
            candidates = candidates[candidates != 0]
            assert len(candidates), (who, angle, k)
            j = min(candidates, key=lambda idx: stat[idx, cv.CC_STAT_TOP])
            assert stat[j, 4] > 175, (who, k, angle, stat[j])
            loc.append(centres[j])
        assert np.max(np.linalg.norm(np.diff(loc, axis=0), axis=-1)) < 14, (who, angle, loc)
        print("PASS: cap trim", who, angle, np.median(loc, axis=0).round(1))

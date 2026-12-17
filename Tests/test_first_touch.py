"""Check a fresh launch, the in-world contact callout, clean view and saved orbit choice."""

from pathlib import Path
import sys, csv, configparser
from PIL import Image
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
load = lambda x: np.asarray(Image.open(D / (x + ".png")).convert("RGB")).astype("i")
files = sorted((D / "instance/Saved/Measurements").glob("*.csv"))
rows = list(csv.DictReader(files[-1].open()))
g = [r for r in rows if r["tool"] != "none"]
assert g and {r["tool"] for r in g} == {"grab"}, (
    "A novice must be able to grab on first launch without selecting a tool"
)
assert int(g[0]["contact_region"]) == 2 and max(float(r["distance_cm"]) for r in g) > 1.0
assert sum(int(r["held"]) for r in g) >= 184, "H must not drop an active grab"
assert len({r["anchor_tri"] for r in g}) == 1
if "--resume" in sys.argv:
    cfg = configparser.ConfigParser()
    cfg.read(D / "instance/Saved/Config/Linux/GameUserSettings.ini")
    assert cfg.getint("Afterform.LabProfile", "HandTool") == 0
    assert (
        abs(load("orbitSaved")[415:478, 1179:1417] - load("orbitRestored")[415:478, 1179:1417]).mean() < 2.4
    )
positions = []
for n in ("bare", "previewGrab", "liveGrab", "cleanGrab", "previewAgain", "movedAway"):
    img = load(n)
    h, w, _ = img.shape
    c = img[round(h * 0.18) : round(h * 0.68), round(w * 0.239) : round(w * 0.808)]
    mask = (np.abs(c - np.array([17, 29, 33])).max(2) <= 1).astype("uint8")
    st = cv.connectedComponentsWithStats(mask, 8)[2][1:]
    count = [s for s in st if s[2] > 0.065 * w and s[3] > 0.024 * h and s[4] > 0.00125 * w * h]
    print(n, [(int(x), int(y), int(ww), int(hh)) for x, y, ww, hh, _ in count])
    assert len(count) == int(n in ("previewGrab", "liveGrab", "previewAgain")), (
        "Context tag should be absent off-body and with H"
    )
    if count:
        positions.append(count[0][0])
    if n == "liveGrab":
        x, y, bw, bh, _ = count[0]
        block = c[y : y + bh, x : x + bw]
        assert ((block[:, :, 1] > 185) & (block[:, :, 0] < 180) & (block[:, :, 2] > 170)).sum() > 28
        assert (block.min(2) > 185).sum() > 25
        assert x + round(w * 0.239) > w * 0.583 or x + bw + round(w * 0.239) < w * 0.432
assert np.ptp(positions) < 120, "Small motion flips the label to the other side"
print("PASS: new player can immediately grab, hover and get local feedback; H hides the callout")

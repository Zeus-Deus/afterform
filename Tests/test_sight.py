"""Ctrl temporarily hides either hand without changing camera, target or held command."""

from pathlib import Path
import sys, csv, configparser
from PIL import Image
import numpy as np

D = Path(sys.argv[1])
for tag in ("small", "glove", "hold"):
    a, b, c = [
        np.array(Image.open(D / (tag + t + ".png")).convert("RGB")).astype("i")
        for t in ("Before", "Clear", "Back")
    ]
    assert a.shape == (810, 1440, 3)

    def delta(m, n):
        x = abs(m - n).max(2)
        return int((x[254:486, 680:1037] > 26).sum()), float(x[72:550, 55:210].mean())

    p, q, r = delta(a, b), delta(c, b), delta(a, c)
    print(tag, p, q, r)
    assert min(p[0], q[0]) > (360 if tag == "small" else 750), "Hand still obscures indentation on Ctrl"
    if tag != "hold":
        assert r[0] < p[0] * 0.15 and max(p[1], q[1]) < 0.9, "Hand mode, camera or controls moved"
    else:
        assert abs(b[753:804, 490:1290] - a[753:804, 490:1290]).mean() > 1.5, "No live indication of peek"
C = D / "instance/Saved"
ini = configparser.ConfigParser()
ini.read(C / "Config/Linux/GameUserSettings.ini")
assert ini.getboolean("Afterform.LabProfile", "DisplayGlove", fallback=False), (
    "Peek should not change hand preference"
)
files = list((C / "Measurements").glob("*.csv"))
assert len(files) == 1
rows = list(csv.DictReader(files[0].open()))
g = [q for q in rows if q["tool"] == "grab" and q["held"] == "1"]
assert len(g) > 218 and len({q["anchor_tri"] for q in g}) == 1 and len({q["contact_id"] for q in g}) == 1
assert max(float(q["distance_cm"]) for q in g) > 1.3
print("PASS: both Ctrl keys, unobstructed view, one continuous hold, original glove preference")

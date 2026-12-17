"""Read back absolute desktop input, exact saved traces, lighting and profile persistence."""

from pathlib import Path
from PIL import Image
import numpy as np
import sys, csv, configparser

D = Path(sys.argv[1])
full = "--full" in sys.argv


def img(label):
    return np.array(Image.open(D / (label + ".png")).convert("RGB")).astype("f")


def change(a, b, area=(370, 62, 1070, 723)):
    x, y, r, s = area
    d = np.abs(img(a)[y:s, x:r] - img(b)[y:s, x:r])
    print(a, b, round(float(d.mean()), 3))
    return d.mean()


for a, b in [
    ("front", "side"),
    ("side", "rear"),
    ("front", "rear"),
    ("front", "focus"),
    ("direct", "indirect"),
    ("panOver", "panAfter"),
    ("panAfter", "wheelZoom"),
]:
    assert change(a, b) > (11.0 if b in ("side", "rear") else 2.0)
exports = sorted((D / "instance/Saved/Measurements").glob("Afterform-*.csv"))
assert exports, "E failed to write a CSV"
rows = list(csv.DictReader(exports[-1].open()))
assert 140 < len(rows) <= 2400
assert np.allclose(np.diff([float(r["seconds"]) for r in rows]), 1 / 120, atol=0.00001)
for gesture in ["tap", "push", "grab", "slap", "punch"]:
    samples = [r for r in rows if r["tool"] == gesture]
    assert samples, gesture
    peak = max(float(r["distance_cm"]) for r in samples)
    shear = max(float(r["shear_cm"]) for r in samples)
    print(gesture, len(samples), "samples", round(peak * 10, 3), "mm", round(shear * 10, 3), "mm transverse")
    assert peak > 0.2 and peak <= 6.251
    if gesture == "slap":
        assert shear > 0.2
    if gesture == "grab":
        assert max(float(r["surface_mm"]) for r in samples) > 1
    if gesture == "push":
        assert min(float(r["surface_mm"]) for r in samples) < -1
if full:
    for who in ("Mira", "Theo"):
        assert change("saved" + who, "restored" + who, (14, 102, 322, 574)) < 0.55
        assert change("saved" + who, "restored" + who, (1176, 277, 1417, 382)) < 0.70
    assert change("restoredMira", "restoredTheo", (14, 102, 322, 574)) > 3
    config = configparser.ConfigParser()
    config.read(D / "instance/Saved/Config/Linux/GameUserSettings.ini")
    group = config["Afterform.LabProfile"]
    assert group.getint("Kit0") == 1 and group.getint("Kit1") == 2
    assert 0.76 < group.getfloat("Body0Setting0") < 0.86 and 0.6 < group.getfloat("Body1Setting1") < 0.8
    for n in ("Mira", "Theo"):
        for k in range(3):
            assert change(n + str(k), n + str(k + 1), (584, 143, 960, 729)) > 3
    assert change("compare", "spring", (1160, 139, 1420, 254)) > 1
print("PASS: desktop camera, view presets, lighting and real hand inputs; CSV records all five interactions")

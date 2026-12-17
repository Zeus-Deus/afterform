"""Click and keyboard coverage, per-kit/per-athlete wet finish and restart, changing a live grab without losing it."""

from pathlib import Path
import csv, sys, configparser
from PIL import Image
import numpy as np

D = Path(sys.argv[1])
C = D / "instance/Saved"
ini = configparser.ConfigParser()
ini.read(C / "Config/Linux/GameUserSettings.ini")
assert ini.has_option("Afterform.LabProfile", "Moisture"), "No per-kit finish persisted"
# Mira racing kit and Theo practice suit only.
assert ini.getint("Afterform.LabProfile", "Moisture") == (1 << 2 | 1 << 7)


def rgb(n):
    arr = np.array(Image.open(D / (n + ".png")).convert("RGB")).astype("f")
    assert arr.shape == (810, 1440, 3)
    return arr


def measure(a, b):
    delta = np.max(abs(rgb(a) - rgb(b)), axis=2)
    center = delta[127:662, 564:915]
    hud = delta[278:305, 1242:1320]
    return round(float(center.mean()), 3), int((center > 12).sum()), round(float(hud.mean()), 3)


for a, b in [
    ("miraDry", "miraWet"),
    ("miraWet", "miraDryBack"),
    ("theoDry", "theoWet"),
    ("theoRestored", "theoDryAgain"),
]:
    d, n, v = measure(a, b)
    print(a, b, d, n, v)
    assert n > 520 and d > 1.55 and v > 12.0, "Finish did not change on the visible athlete"
assert measure("miraDry", "miraDryBack")[0] < 2.15
assert measure("miraPractice", "miraWet")[2] > 12.0 and measure("miraWetBack", "miraWet")[2] < 5.0
files = list((C / "Measurements").glob("*.csv"))
assert len(files) == 1
rows = list(csv.DictReader(files[0].open()))
g = [q for q in rows if q["tool"] == "grab" and q["held"] == "1"]
assert (
    len(g) > 130 and len({q["anchor_tri"] for q in g}) == 1 and max(float(q["distance_cm"]) for q in g) > 1.1
), "Finish toggle dropped or moved anchor"
print("PASS: optical switch, kit/athlete isolation, saved profile, and continuous grip")

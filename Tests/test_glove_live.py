"""Live F3 and button switch to 3D, contacts and clean photography in glove mode."""

from pathlib import Path
import numpy as np
import sys, csv, configparser
from PIL import Image

D = Path(sys.argv[1])
C = D / "instance/Saved"
ini = configparser.ConfigParser()
ini.read(C / "Config/Linux/GameUserSettings.ini")
assert ini.getboolean("Afterform.LabProfile", "DisplayGlove", fallback=False), (
    "F3 did not enable the 3D glove or choice did not persist"
)
read = lambda n: np.asarray(Image.open(D / (n + ".png")).convert("RGB")).astype("i")
small, glove, again, live, after, reload = map(
    read, ["flat", "glove", "flatAgain", "gloveHold", "offSurface", "restoredGlove"]
)
assert small.shape == (810, 1440, 3)
field = np.s_[157:678, 500:1098]


def changed(a, b):
    return int((np.abs(a[field] - b[field]).max(2) > 32).sum())


print("Hand pixels on / off / restart", changed(small, glove), changed(small, again), changed(small, reload))
assert changed(small, glove) > 700 and changed(small, again) < changed(small, glove) * 0.48
assert changed(live, after) > 500
shots = sorted((C / "Stills").glob("*.png"))
assert len(shots) == 1
still = np.asarray(Image.open(shots[0]).convert("RGB")).astype("i")
assert changed(glove, still) > 725 and changed(again, still) < changed(glove, still) * 0.68, (
    "The clean photograph included the interactive prop"
)
assert np.abs(glove[381:455, 1179:1417] - reload[381:455, 1179:1417]).mean() < 2.4
r = list(csv.DictReader(sorted((C / "Measurements").glob("*.csv"))[-1].open()))
assert any(q["held"] == "1" and q["tool"] == "grab" and float(q["distance_cm"]) > 1.0 for q in r)
print("PASS: 3D glove toggle, press and hold, clean photograph, stored pointer preference")

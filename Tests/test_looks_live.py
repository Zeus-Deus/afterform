"""Private input tests of F6, the lighting-panel look switch, and room / look persistence."""

from pathlib import Path
import sys, csv, configparser
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
D = root / "instance/Saved"
images = (
    "lookStart",
    "lookWindow",
    "lookDusk",
    "lookRim",
    "lookBack",
    "lookWindow2",
    "lookEdit",
    "lookCopy",
    "lookOther",
    "lookReturn",
    "lookRestore",
    "lookReset",
    "lookOrigin",
)
assert all((root / (k + ".png")).is_file() for k in images), "No full room and lighting-look trial"


def img(label):
    p = cv.imread(str(root / ("look" + label + ".png")))
    assert p.shape == (810, 1440, 3)
    return p.astype("f")


def change(a, b, region):
    return float(np.mean(abs(img(a)[region] - img(b)[region])))


body = np.s_[105:652, 598:914]
panel = np.s_[158:470, 44:301]
for a, b in [("Start", "Window"), ("Window", "Dusk"), ("Dusk", "Rim"), ("Rim", "Back")]:
    diff = change(a, b, body)
    print(a, b, "image change", round(diff, 2))
    assert diff > 4.5 and change(a, b, panel) > 1.9, (
        "Changing the look must relight the paused athlete and update dials"
    )
for a, b in [
    ("Start", "Back"),
    ("Start", "Origin"),
    ("Window", "Window2"),
    ("Window", "Reset"),
    ("Edit", "Copy"),
    ("Edit", "Return"),
    ("Edit", "Restore"),
]:
    diff = change(a, b, panel)
    print(a, b, "panel drift", round(diff, 3))
    assert diff < 0.62, "Saved room settings overwritten by a preset, reset or reload"
assert change("Edit", "Window", body) > 4.0 and change("Edit", "Other", panel) > 2.0
assert change("Start", "Back", body) < 4.0, "Cycling back changed the pose or exposure"
photos = sorted((D / "Stills").glob("*.png"))
assert len(photos) == 2 and all(cv.imread(str(x)).shape == (810, 1440, 3) for x in photos)
for path, label in zip(photos, ["Window", "Dusk"]):
    q = cv.imread(str(path)).astype("f")
    assert np.abs(q[body] - img(label)[body]).mean() < 4 and np.abs(q[panel] - img(label)[panel]).mean() > 6
csvs = sorted((D / "Measurements").glob("*.csv"))
assert len(csvs) == 2
flat = [list(csv.DictReader(p.open()))[-1] for p in csvs]
assert float(flat[0]["exposure_ev"]) > 0.64 and abs(float(flat[1]["exposure_ev"])) < 0.01
assert abs(float(flat[0]["light_yaw"])) > 45 and abs(float(flat[1]["light_yaw"])) < 0.01
cfg = configparser.ConfigParser()
cfg.read(D / "Config/Linux/GameUserSettings.ini")
assert cfg.getint("Afterform.LabProfile", "PhotoLook3") == 0
print("PASS: switch with keyboard or mouse while paused, edit/save, separate rooms, reload, reset, PNG, CSV")

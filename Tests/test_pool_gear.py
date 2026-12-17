"""Exercise cap/hair toggles with keyboard and actual pointer clicks. Run after Tests/Desktop.py caps and caps_restore."""

from pathlib import Path
import numpy as np
import sys, csv, configparser
from PIL import Image

D = Path(sys.argv[1])
config = configparser.ConfigParser()
config.read(D / "instance/Saved/Config/Linux/GameUserSettings.ini")
values = config["Afterform.LabProfile"]
assert values.getint("Caps") == 9, "Per-athlete pool gear must survive restart"
assert values.getint("Kit0") == 2 and values.getint("Kit1") == 3


def img(label):
    return np.asarray(Image.open(D / (label + ".png")).convert("RGB")).astype("f")


for n in ("Mira", "Theo"):
    a, b, c = map(img, [n + "Cap", n + "Free", n + "Again"])
    assert a.shape == (810, 1440, 3)
    # The change must affect the head itself. Background and torso stay nearly identical.
    reg = np.s_[35:185, 690:885]
    d1 = abs(a - b).max(axis=2)
    d2 = abs(a - c).max(axis=2)
    print(n, "head change / restored:", np.round([d1[reg].mean(), d2[reg].mean()], 3))
    assert (d1[reg] > 32).sum() > 220

    # Idle motion and blinking move the face by pixels between exposures. Count the
    # printed navy fabric inside the head ROI instead of demanding a static face.
    def blue_mask(img):
        part = img[37:143, 735:841]
        return np.count_nonzero(((part[:, :, 2] - part[:, :, 0]) > 24) & (part[:, :, 0] < 114))

    n0, n1, n2 = [blue_mask(k) for k in (a, b, c)]
    print(n, "navy cap texels on / off / on:", n0, n1, n2)
    assert min(n0, n2) > n1 + 350 and abs(n2 - n0) < 200

    assert d1[370:630, 410:548].mean() < 3.2
    restored = img(n + "CapRestored")
    assert blue_mask(restored) > n1 + 350
    assert np.abs(restored[290:379, 1168:1418] - a[290:379, 1168:1418]).mean() < 2.3
file = sorted((D / "instance/Saved/Measurements").glob("*.csv"))[-1]
v = list(csv.DictReader(file.open()))
assert all(int(r["cap"]) == 0 for r in v if int(r["kit"]) < 2)
for n in ("Mira", "Theo"):
    assert {r["cap"] for r in v if r["athlete"] == n and r["kit"] in ("2", "3")} == {"0", "1"}
print("PASS: independent caps, profile restore, training excludes cap and recorded state matches")

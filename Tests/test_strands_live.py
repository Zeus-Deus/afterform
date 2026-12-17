"""Check real F4, panel switch, cap interlock and restart instead of relying on the render probe."""

from pathlib import Path
import sys, configparser
from PIL import Image
import numpy as np

R = Path(sys.argv[1])
ini = configparser.ConfigParser()
ini.read(R / "instance/Saved/Config/Linux/GameUserSettings.ini")
assert ini.has_option("Afterform.LabProfile", "FibreDetail") and not ini.getboolean(
    "Afterform.LabProfile", "FibreDetail"
), "Missing saved F4 preference"
assert ini.getint("Afterform.LabProfile", "Kit1") == 2, "The cap check must exercise the racing kit"


def diff(a, b, region):
    g = lambda n: np.array(Image.open(R / (n + ".png")).convert("RGB")).astype("i")[region]
    return np.max(abs(g(a) - g(b)), axis=-1)


crown = np.s_[42:270, 542:1004]
neutral = np.s_[409:646, 496:934]
side = np.s_[499:580, 33:145]
for a, b in [
    ("fibreOn", "fibreOff"),
    ("fibreBack", "fibreOff"),
    ("fibreTheo", "liteTheo"),
    ("resumeLite", "resumeHigh"),
]:
    hair = diff(a, b, crown)
    rest = diff(a, b, neutral)
    sw = diff(a, b, side)
    print(
        a,
        b,
        "crown and torso pixels > 17, UI",
        int((hair > 17).sum()),
        int((rest > 17).sum()),
        int((sw > 44).sum()),
    )
    assert (hair > 17).sum() > 630 and sw.mean() > 6.2
    assert rest.mean() < 4.8 and hair.mean() > 1.4 * rest.mean(), "Wrong part of the subject changed"
assert diff("fibreOn", "fibreBack", crown).mean() < 5.0
assert diff("liteTheo", "coveredOff", crown).mean() > 11.0, (
    "No visible change when switching from hair to cap"
)


def area2(name):
    # Average 2 x 2 samples before comparison. TSR jitters the silhouette by
    # fractions of a pixel even when the head is paused; also check unfiltered
    # coverage so sparse tufts cannot disappear just by downsampling.
    x = np.array(Image.open(R / (name + ".png")).convert("RGB")).astype("f")[crown]
    h, w, _ = x.shape
    return x.reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))


change = np.abs(area2("withCap") - area2("coveredOff")).max(-1)
hot = np.count_nonzero(diff("withCap", "coveredOff", crown) > 22)
print("Cap 2x2 mean, full-res changes", round(float(change.mean()), 3), hot)
assert change.mean() < 1.6 and hot < 1150, "The silicone cap did not hide both hair layers"
print("PASS: F4, F2 panel, independent hair for both athletes, no cap leaks and restart")

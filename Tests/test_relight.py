"""Private X trial: a paused body relit in place, PNGs with no HUD, settings persist by room."""

from pathlib import Path
import sys, csv, configparser
import numpy as np
from PIL import Image
from lighting_alignment import WIDGETS, BACKDROP, fixed_controls, fixed_projection

R = Path(sys.argv[1])
D = R / "instance/Saved"
shots = sorted((D / "Stills").glob("*.png"))
assert len(shots) == 3, ("Expected two F9 stills and a button still, no dialog", len(shots))


def openim(path):
    with Image.open(path) as a:
        assert a.size == (1440, 810) and a.format == "PNG"
        return np.array(a.convert("RGB")).astype("f")


def grab(name):
    return openim(R / (name + ".png"))


orig, turn, warm, bright = map(grab, ["rigBase", "rigTurn", "rigWarm", "rigBright"])


def diff(a, b, r):
    return float(np.mean(np.abs(a[r] - b[r])))


body = np.s_[90:695, 624:895]
panel = np.s_[180:472, 48:297]
changes = [diff(orig, turn, body), diff(turn, warm, body), diff(warm, bright, body)]
print("Lighting differences:", np.round(changes, 2))
assert changes[0] > 6 and changes[1] > 3 and changes[2] > 5
assert bright[body].mean() > warm[body].mean() + 3
for frame in (turn, warm, bright):
    fixed_controls(orig, frame)
    print("Paused subject: points, drift and 75th percentile in px", fixed_projection(orig, frame))
for p, ref in zip(shots, (orig, turn, bright)):
    shot = openim(p)
    center = diff(shot, ref, body)
    margin = diff(shot, ref, panel)
    print(p.name, "photo centre, panel differences", round(center, 2), round(margin, 2))
    assert center < 3.2 and margin > 6 and shot.std() > 10
    # Verify both exposed strips against their own clean F9 image; do not
    # mask an unexpected panel or a UI element leaking into a clean still.
    assert all(diff(shot, ref, gap) < 2.0 for gap in BACKDROP)
    assert all(diff(shot, ref, rect) > 6.0 for rect in WIDGETS)
    assert not np.array_equal(shot, ref)
rows = list(csv.DictReader(sorted((D / "Measurements").glob("*.csv"))[-1].open()))
last = rows[-1]
assert int(last["scene"]) == 3 and int(last["lumen"]) in (0, 1)
print(
    "exported light:",
    [
        last[k]
        for k in ("light_yaw", "light_pitch", "key_gain", "fill_gain", "rim_gain", "warmth", "exposure_ev")
    ],
)
assert (
    128 < float(last["light_yaw"]) < 149
    and -0.51 < float(last["warmth"]) < 1.01
    and float(last["exposure_ev"]) > 0.66
)
assert float(last["fill_gain"]) < 0.49 and float(last["rim_gain"]) > 1.3
if "--restore" in sys.argv:
    saved, restored, other, reset = map(grab, ["rigBack", "rigRestored", "lightElsewhere", "rigZero"])
    print(
        "Panel difference on return, relaunch, elsewhere, reset",
        np.round([diff(bright, r, panel) for r in (saved, restored, other, reset)], 2),
    )
    assert diff(bright, saved, panel) < 0.55 and diff(bright, restored, panel) < 0.55
    # The panel is translucent and the title changes with location. Compare the
    # high-contrast thumb, rule and numeric readout pixels on every row.
    for cy in (215, 254, 295, 334, 374, 414, 453):
        row = np.s_[cy - 13 : cy + 14, 130:305]
        same = (abs(orig[row] - other[row]).max(2) > 20).sum()
        changed = (abs(bright[row] - other[row]).max(2) > 25).sum()
        assert same < 10 and changed > 150, (cy, same, changed)
    assert diff(orig, reset, panel) < 0.55 and diff(orig, grab("bodyBack"), panel) > 3
print("PASS: adjustable direction, height, power, colour, exposure and clean stills, no camera displacement")

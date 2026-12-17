"""A lit wall in a panel gap is valid; a shifted camera or changed controls are not."""

from pathlib import Path
import sys

import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
assert Path(__file__).with_name("lighting_alignment.py").is_file(), "No independent camera and HUD checks"
from lighting_alignment import fixed_controls, fixed_projection


def rgb(name):
    return cv.cvtColor(cv.imread(str(root / (name + ".png"))), cv.COLOR_BGR2RGB).astype("f")


def must_fail(check, x, y, label):
    try:
        check(x, y)
    except AssertionError:
        return
    raise AssertionError("Did not detect " + label)


orig, turn, warm, bright, other = map(rgb, ("rigBase", "rigTurn", "rigWarm", "rigBright", "lightElsewhere"))
for frame in (turn, warm, bright):
    fixed_controls(orig, frame)
    fixed_projection(orig, frame)
# Negative controls stay in memory; no edited pictures become evidence.
must_fail(fixed_controls, orig, other, "different selected room")
must_fail(fixed_controls, orig, np.roll(turn, 3, axis=1), "displaced UI")
for dy, dx in ((5, 0), (0, 5), (-3, -3)):
    must_fail(fixed_projection, orig, np.roll(turn, (dy, dx), axis=(0, 1)), "camera motion")
print("PASS: unchanged controls under relighting, moved or misregistered views correctly rejected")

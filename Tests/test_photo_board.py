"""Four lighting looks per athlete in one out-of-engine reference plate, all from captured pixels."""

from pathlib import Path
import sys
import numpy as np
import cv2 as cv

root = Path(sys.argv[1])
board = Path(sys.argv[2])
assert board.is_file(), "No photo lighting contact sheet"
x = cv.imread(str(board))
assert x.shape == (1452, 2400, 3)
for i, who in enumerate(("Mira", "Theo")):
    for j, key in enumerate(("Studio", "Window", "Dusk", "Rim")):
        f = cv.imread(str(root / (who + key) / "frame00020.png"))
        x0 = 38 + 586 * j
        y0 = 179 + 596 * i
        photo = x[y0 + 20 : y0 + 546, x0 + 20 : x0 + 546]
        ref = cv.resize(f[77:1069, 784:1776], (566, 566), interpolation=cv.INTER_AREA)[20:-20, 20:-20]
        error = float(cv.absdiff(photo, ref).mean())
        assert error < 3.6, (who, key, error)
        print(who, key, "mean absolute pixel error", round(error, 3))
print("PASS: eight matched in-engine captures, upright, in order, same crop and no global grade")

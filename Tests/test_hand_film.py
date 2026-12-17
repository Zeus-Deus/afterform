"""Check every hand chapter against the two source captures, not another encode."""

from pathlib import Path
import sys, json, subprocess, csv
import numpy as np
import cv2 as cv

src = Path(sys.argv[1])
file = Path(sys.argv[2])
assert file.is_file(), file
compact = src / ("TouchTools" if (src / "TouchTools").is_dir() else "Compact")
assert (compact / "series.csv").read_bytes() == (src / "Glove/series.csv").read_bytes()
film = cv.VideoCapture(str(file))
assert film.isOpened()
assert int(film.get(cv.CAP_PROP_FRAME_COUNT)) == 450 and abs(film.get(cv.CAP_PROP_FPS) - 30) < 0.001
checks = []
for i in range(450):
    ok, frame = film.read()
    assert ok and frame.shape == (900, 1600, 3)
    if i % 90 not in (15, 33, 42, 52, 66, 79):
        continue
    for view, folder in enumerate((src / "Glove", compact)):
        f = cv.imread(str(folder / f"frame{i:05d}.png"))
        assert f is not None
        crop = cv.resize(f[4:820, 368:1304], (798, 696), interpolation=cv.INTER_AREA)[7:685, 8:790]
        actual = frame[81:759, 8 + 802 * view : 790 + 802 * view]
        e = cv.absdiff(cv.cvtColor(crop, cv.COLOR_BGR2GRAY), cv.cvtColor(actual, cv.COLOR_BGR2GRAY)).mean()
        assert e < 4.0, (i, view, e)
        checks.append(e)
film.release()
assert len(checks) == 60
print(
    "PASS: 450 frames, 30 fps, two matching source crops at 30 times, max luma difference",
    round(max(checks), 3),
)

"""Match the edited player clip to individual window reads, controller log and build hashes."""

import hashlib, json, sys, subprocess as sp
from pathlib import Path
import cv2 as cv
import numpy as np

root, video, build = map(Path, sys.argv[1:])
cv.setNumThreads(1)
assert video.exists(), "No edited clip produced from the window"
data = json.loads((root / "live.json").read_text())
assert len(data["build"]) >= 6
for name, digest in data["build"].items():
    with (build / name).open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest, name
capt = cv.VideoCapture(str(root / "window.mkv"))
movie = cv.VideoCapture(str(video))
assert capt.isOpened() and movie.isOpened()
assert movie.get(cv.CAP_PROP_FPS) == capt.get(cv.CAP_PROP_FPS) == 30
snaps = {label: cv.imread(str(root / (label + ".png"))) for label in data["snaps"]}
errors = {k: [] for k in snaps}
i = 0
worst = 0
while True:
    ok, raw = capt.read()
    ok2, frame = movie.read()
    assert ok == ok2, "film and capture must end together"
    if not ok:
        break
    assert raw.shape == (810, 1440, 3) and frame.shape == (900, 1440, 3)
    center = np.s_[77:755, 319:1190]
    for key, t in data["snaps"].items():
        if abs(i / 30 - t) < 0.23:
            errors[key].append((cv.absdiff(raw[center], snaps[key][center]).mean(), i))
    delta = cv.absdiff(frame[:810], raw).mean()
    worst = max(worst, delta)
    assert delta < 4, (i, delta)
    assert (cv.cvtColor(frame[810:], cv.COLOR_BGR2GRAY) > 160).sum() > 800
    i += 1
assert 225 <= i <= 360
for key, vals in errors.items():
    error, frame = min(vals)
    assert error < 2.8, (key, error, frame)
assert [min(errors[k])[1] for k in snaps] == sorted(min(errors[k])[1] for k in snaps)
sp.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(video), "-f", "null", "-"], check=True)
print(
    "PASS window/film",
    i,
    "frames,",
    len(snaps),
    "independent reads, worst frame MAE %.3f, worst snapshot %.3f"
    % (worst, max(min(a)[0] for a in errors.values())),
)

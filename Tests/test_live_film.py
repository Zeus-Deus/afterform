"""The captioned live example must reproduce the entire original, frame by frame and in order."""

from pathlib import Path
import sys
import json
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
film = Path(sys.argv[2])
assert film.is_file(), "No real-time tutorial on the installed player"
assert film.stat().st_size < 16 * 1024**2
cues = json.loads((root / "Events.json").read_bytes())["markers"]
a = cv.VideoCapture(str(root / "Window.mkv"))
b = cv.VideoCapture(str(film))
assert a.isOpened() and b.isOpened() and abs(b.get(cv.CAP_PROP_FPS) - 30) < 0.01
errors, keys, previews = [], [], []
while True:
    ok, raw = a.read()
    exists, encoded = b.read()
    assert ok == exists, "Live film dropped or inserted frames"
    if not ok:
        break
    assert encoded.shape == (900, 1440, 3) and raw.shape == (810, 1440, 3)
    t = len(errors) / 30
    err = cv.absdiff(cv.cvtColor(raw, cv.COLOR_BGR2GRAY), cv.cvtColor(encoded[:810], cv.COLOR_BGR2GRAY))
    errors.append(float(err.mean()))
    for i, (start, label) in enumerate(cues):
        if label in keys or t < start + 0.41:
            continue
        keys.append(label)
        strip = encoded[810:]
        bright = strip.max(2) > 144
        assert (
            bright[:, :306].sum() > 220 and bright[:, 313:1170].sum() > 500 and bright[:, 1175:].sum() > 165
        ), (label, t)
        assert bright[:6, :].sum() < 3 and bright[-5:, :].sum() < 3
        previews.append(cv.resize(encoded, (608, 380), interpolation=cv.INTER_AREA))
assert len(keys) == len(cues) == 11
assert len(errors) > 440 and max(errors) < 5.5 and np.mean(errors) < 3.2, (max(errors), np.mean(errors))
previews.append(np.zeros_like(previews[0]))
for j, items in enumerate((previews[:6], previews[6:])):
    sheet = np.vstack([np.hstack(items[i : i + 2]) for i in range(0, len(items), 2)])
    assert cv.imwrite(str(root / f"Screen-review{j}.jpg"), sheet, [cv.IMWRITE_JPEG_QUALITY, 96])
print(
    "PASS: captioned desktop example preserves every frame in order;",
    len(errors),
    "frames,",
    len(keys),
    "captions, max luma difference",
    round(max(errors), 3),
)

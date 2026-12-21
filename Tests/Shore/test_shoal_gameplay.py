"""Validate a live private-window recording of controls. This is not a fixed-time water take."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("folder", type=Path)
cli.add_argument("--player", type=Path, required=True)
cli.add_argument("--movie", type=Path)
a = cli.parse_args()
if not __debug__:
    cli.error("Assertions must be enabled")

assert (a.folder / "route.json").is_file(), "need a recorded Shoal control session"
route = json.loads((a.folder / "route.json").read_text())
assert not (a.folder / "local.auth").exists()
assert {entry["name"] for entry in route["events"]} >= {
    "Float",
    "Aerial",
    "Trace",
    "Impact",
    "Still",
    "Hit",
    "Drift",
    "Empty",
    "Dawn",
    "Clean",
}
assert set(route["snaps"]) == {
    "Coast",
    "Float",
    "Aerial",
    "Painting",
    "Impact",
    "After",
    "Drift",
    "Dawn",
    "Clean",
}
expected = {
    "Play.sh",
    "Afterform.sh",
    "Afterform/Binaries/Linux/Afterform-Linux-Shipping",
    *[str(p.relative_to(a.player)) for p in (a.player / "Afterform/Content/Paks").glob("*")],
}
assert set(route["build"]) == expected
for rel in expected:
    with (a.player / rel).open("rb") as f:
        assert route["build"][rel] == hashlib.file_digest(f, "sha256").hexdigest()


def sample(view):
    return cv.resize(view, (360, 203), interpolation=cv.INTER_AREA).astype(np.int16)


shots = {k: cv.imread(str(a.folder / (k + ".png"))) for k in route["snaps"]}
assert all(x.shape == (810, 1440, 3) for x in shots.values())


def readout(image):
    b, g, r = cv.split(image[731:779, 156:1283].astype(np.int16))
    return int(np.sum((g > 180) & (b > 163) & (g > r + 55) & (r < 168)))


for name, im in shots.items():
    if name == "Clean":
        assert readout(im) < 120
    else:
        assert readout(im) > 500, (name, readout(im))


def orange(im):
    b, g, r = cv.split(im[100:630, 300:1190].astype(np.int16))
    return int(np.sum((r > 120) & (r > 1.6 * g) & (r > 1.8 * b) & (g > 0.91 * b)))


assert orange(shots["Float"]) > 1700 and orange(shots["Float"]) > 2 * orange(shots["Coast"])
assert np.abs(sample(shots["Aerial"]) - sample(shots["Float"])).mean() > 12
assert np.abs(sample(shots["Drift"]) - sample(shots["Dawn"])).mean() > 17
movie = a.movie or a.folder / "window.mkv"
cap = cv.VideoCapture(str(movie))
assert cap.isOpened()
fps = cap.get(cv.CAP_PROP_FPS)
assert abs(fps - 30) < 0.01
frames = []
while True:
    ok, frame = cap.read()
    if not ok:
        break
    assert frame.shape == (810, 1440, 3) and frame.std() > 12 and frame.mean() > 20
    frames.append(sample(frame))
cap.release()
assert 14 < len(frames) / fps < 17, (len(frames), fps)
marks = {}
for label, t in route["snaps"].items():
    ref = sample(shots[label])
    centre = int(t * fps)
    cost, index = min(
        (float(np.abs(frames[i] - ref).mean()), i)
        for i in range(max(0, centre - 12), min(len(frames), centre + 12))
    )
    assert cost < 18, (label, cost, index)
    marks[label] = index
assert list(marks.values()) == sorted(marks.values())
# A rising curtain is local to centre and persists longer than a cursor flash.
centre = np.stack([f[41:100, 133:231] for f in frames[marks["Impact"] : marks["After"]]])
assert len(centre) > 22
base = centre[:3].mean(0)
changed = np.abs(centre - base).mean(3) > 23
pixels = changed.sum((1, 2))
assert pixels.max() > 320 and (pixels > 100).sum() >= 4
# A drag impulse lies below the top-third control strip and differs from the static water.
assert (np.abs(sample(shots["Painting"]) - sample(shots["Aerial"]))[61:155, 100:255].mean(2) > 17).sum() > 150
print(
    "PASS: exact player, real-time control session",
    len(frames),
    "frames; peak splash coverage",
    int(pixels.max()),
    "pixels at 360px; matched frames",
    marks,
)

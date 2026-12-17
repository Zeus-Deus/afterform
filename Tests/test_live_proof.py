"""Accept only an uncut application capture with a matching private input trace, not an engine camera test."""

from pathlib import Path
import hashlib, json, csv, sys
import numpy as np
import cv2 as cv

case = Path(sys.argv[1])
movie = case / "Window.mkv"
assert movie.is_file() and (case / "Events.json").is_file(), "No continuous desktop record of the grip"
events = json.loads((case / "Events.json").read_bytes())
assert events["source"] == "Private X11 application window" and events["fps"] == 30
assert events["capture"] == hashlib.file_digest(movie.open("rb"), "sha256").hexdigest()
assert [event[1] for event in events["markers"]] == [
    "Grab",
    "Focus",
    "Pull",
    "Orbit",
    "Press",
    "Clear view",
    "Pause",
    "Step",
    "Firmness",
    "Repeat",
    "Return",
]
assert all(a[0] < b[0] for a, b in zip(events["markers"], events["markers"][1:]))
if len(sys.argv) > 2:
    build = json.loads((Path(sys.argv[2]) / "Run.json").read_bytes())["build"]
    assert build == events["build"], "Clip is from another build"
(file,) = (case / "instance/Saved/Measurements").glob("*.csv")
trace = list(csv.DictReader(file.open()))
assert trace[0]["tool"] == "none" and trace[-1]["tool"] == "none", (
    "The 20 s rolling export must contain the start and end of both gestures"
)
ids = sorted({int(r["contact_id"]) for r in trace if r["tool"] != "none"})
assert len(ids) == 2, ids
a, b = [[r for r in trace if int(r["contact_id"]) == k] for k in ids]
assert all(r["tool"] == "grab" and r["athlete"] == "Mira" and r["contact_region"] == "2" for r in a + b)
assert len({r["anchor_tri"] for r in a + b}) == 1 and all(int(r["repeat_of"]) == ids[0] for r in b)
assert all(int(r["repeat_of"]) == 0 for r in a)
assert float(a[0]["firmness"]) < 0.18 and float(b[0]["firmness"]) > 0.82
x, y = [
    np.array([[float(r[k]) for k in ("grip_cm", "drag_cm")] for r in g if r["held"] == "1"]) for g in (a, b)
]
assert len(x) > 360 and x.shape == y.shape and np.max(np.abs(x - y)) < 0.0002, (x.shape, y.shape)
assert np.max(x[:, 0]) >= 4.5 and np.min(x[:, 0]) <= -4.5
assert np.max(x[:, 1]) < 0.3, "Turning the camera injected shear"
peaks = []
for g in (a, b):
    mm = np.array([float(r["surface_mm"]) for r in g])
    assert mm.max() > 9 and mm.min() < -9 and abs(mm[-1]) < 0.1
    assert g[-1]["held"] == "0"
    peaks.append(float(np.max(np.abs(mm))))
assert peaks[1] < 0.85 * peaks[0], peaks
print("Input: same anchor", a[0]["anchor_tri"], "steps", len(x), "signed peaks", np.round(peaks, 2))
cap = cv.VideoCapture(str(movie))
assert abs(cap.get(cv.CAP_PROP_FPS) - 30) < 0.01
snapshots = {k: cv.imread(str(case / (k + ".png"))) for k in events["photos"]}
assert len(snapshots) >= 9 and all(a is not None and a.shape == (810, 1440, 3) for a in snapshots.values())
frames = []
while True:
    ok, im = cap.read()
    if not ok:
        break
    assert im.shape == (810, 1440, 3) and np.mean(im[25:780:5, 385:1075:5]) > 12
    frames.append(cv.resize(im, (360, 202), interpolation=cv.INTER_AREA))
assert 440 < len(frames) < 1050, len(frames)
assert abs(len(frames) / 30 - events["elapsed"]) < 0.55
assert events["markers"][-1][0] < len(frames) / 30
for name, photo in snapshots.items():
    mid = int(round(events["photos"][name] * 30))
    sm = cv.resize(photo, (360, 202), interpolation=cv.INTER_AREA)
    best = min(float(cv.absdiff(sm, f).mean()) for f in frames[max(0, mid - 10) : mid + 12])
    assert best < 4.2, (name, best)
assert cv.absdiff(snapshots["BeforeTurn"], snapshots["AfterTurn"])[130:630, 480:997].mean() > 14
assert cv.absdiff(snapshots["Peak"], snapshots["Pressed"])[170:705, 461:983].mean() > 1.0
assert cv.absdiff(snapshots["Step1"], snapshots["Step2"])[195:610, 560:965].mean() > 0.48
print(
    "PASS: continuous application playback,",
    len(frames),
    "frames;",
    len(snapshots),
    "matched frames and the same two-way input at both settings",
)

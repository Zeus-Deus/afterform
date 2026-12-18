"""Check every video panel against the Unreal take of the exported closed-mesh conversion.

Usage: python Tests/Shore/test_closures_video.py Preview.mp4 TieFolder ZipFolder TearFolder
"""

from pathlib import Path
import csv, json, sys
import cv2 as cv
import numpy as np

preview, tie, zipper, tear = map(Path, sys.argv[1:])
folders = [tie, zipper, tear]
cv.setNumThreads(1)
streams = [list(csv.DictReader((p / "layers.csv").open())) for p in folders]
info = [json.loads((p / "report.json").read_text()) for p in folders]
n = len(streams[0])
assert n >= 190 and all(m["frames"] == len(a) == n for m, a in zip(info, streams))
assert [m["closure"] for m in info] == [1, 0, 2]
for k in (
    "athletes",
    "lighting",
    "width",
    "height",
    "quality",
    "mask",
    "shell",
    "pattern_name",
    "particles",
    "draw_vertices",
    "pattern_bones",
):
    assert len({m[k] for m in info}) == 1, k
assert all(m["artist_pattern"] and not m["reference"] and m["pattern_name"] == "Crew" for m in info)
assert info[0]["cord_tests"] == 22 * n and not info[0]["cord_crossings"]
for i in range(n):
    for key in (
        "frame",
        "time_s",
        "quality",
        "features",
        "root_x",
        "root_y",
        "root_z",
        "head_x",
        "head_y",
        "head_z",
        "camera_x",
        "camera_y",
        "camera_z",
        "fov_deg",
        "cloth_steps",
    ):
        assert len({a[i][key] for a in streams}) == 1, (i, key)
counts = np.array([[int(r["closed"]) for r in a] for a in streams])
steps = np.diff(counts)
assert set(counts[0]) == {0, 19} and (steps[0] <= 0).all()
assert counts[1, 0] == counts[1, -1] == 19 and min(counts[1]) == 0 and len(set(counts[1])) > 10
assert (steps[2] <= 0).all() and len(set(counts[2])) > 10 and counts[2, -1] == 0
assert preview.exists(), "The three-way recording is missing"
vid = cv.VideoCapture(str(preview))
assert (
    vid.isOpened()
    and abs(vid.get(cv.CAP_PROP_FPS) - 24) < 0.001
    and int(vid.get(cv.CAP_PROP_FRAME_COUNT)) == n
)
worst = [0.0, 0.0, 0.0]
for i in range(n):
    ok, pic = vid.read()
    assert ok and pic.shape == (960, 1920, 3)
    gray = cv.cvtColor(pic, cv.COLOR_BGR2GRAY)
    for j, f in enumerate(folders):
        x = 24 + 628 * j
        orig = cv.imread(str(f / f"frame{i:05}.png"), cv.IMREAD_GRAYSCALE)
        assert orig.shape == (945, 1512)
        resized = cv.resize(orig[:, 371:1141], (616, 756), interpolation=cv.INTER_AREA)
        diff = cv.absdiff(gray[100:856, x : x + 616], resized)
        worst[j] = max(worst[j], float(diff.mean()))
        assert float(diff.mean()) < 4 and np.mean(diff > 40) < 0.012, (i, j, diff.mean())
        # Each of the 19 lights represents one actual, ordered stitch pair.
        for k in range(19):
            hot = int(gray[928, x + 8 + 32 * k]) > 135
            assert hot == (k >= 19 - counts[j, i]), (i, j, k, counts[j, i])
assert not vid.read()[0]
vid.release()
print(
    "PASS",
    n,
    "matched takes at 24 fps; all three video crops, max mean luma error",
    np.round(worst, 3),
    "; stitch readings checked:",
    counts.size * 19,
)

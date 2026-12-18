"""Isolate the optical pass on a saturated cover-up, not a change of animation or fit.

Usage: live_wet opaque_wet repeat_live_wet [shell_wet]. Same fixed front detail camera.
"""

from pathlib import Path
import sys, json, cv2 as cv, numpy as np

paths = list(map(Path, sys.argv[1:]))
assert len(paths) in (3, 4)
meta = [json.loads((p / "report.json").read_text()) for p in paths]
assert all("transmission" in m for m in meta), "No optical-only control in this player"
assert [m["transmission"] for m in meta[:3]] == [True, False, True]
assert [m["voile"] for m in meta[:3]] == [True, False, True]
assert all(m["frames"] == meta[0]["frames"] and m["frames"] >= 6 for m in meta)
traces = [np.genfromtxt(p / "layers.csv", names=True, delimiter=",") for p in paths]
for rows in traces[:3]:
    assert np.min(rows["wet"]) > 0.95 and len(rows) == meta[0]["frames"]
    for key in rows.dtype.names:
        if key not in ("cpu_ms", "draw_ms"):
            assert np.array_equal(rows[key], traces[0][key]), key
if len(paths) == 4:
    assert meta[3]["shell"] and not meta[3]["voile"]
metrics = []
for i in range(meta[0]["frames"] - 6, meta[0]["frames"]):
    a, b, c = [cv.imread(str(p / f"frame{i:05}.png")).astype("float32") for p in paths[:3]]
    h, w = a.shape[:2]
    delta = np.mean(abs(a - b), axis=2)
    noise = np.mean(abs(a - c), axis=2)
    center = np.s_[int(h * 0.21) : int(h * 0.69), int(w * 0.39) : int(w * 0.61)]
    wall = np.s_[:, 0 : int(0.15 * w)]
    metrics.append(
        [delta[center].mean(), noise[center].mean(), delta[wall].mean(), (delta[center] > 15).mean()]
    )
change, drift, elsewhere, coverage = np.median(metrics, axis=0)
print(
    "centre RGB Δ %.3f, repeated ON drift %.3f, background Δ %.3f, coverage >15/255 %.3f"
    % (change, drift, elsewhere, coverage)
)
assert change > max(6, drift * 2, elsewhere * 3) and coverage > 0.15, "No resolved local fabric transmission"
print("PASS: optical switch only, unchanged pose and cloth motion; wet cotton vs opaque control")

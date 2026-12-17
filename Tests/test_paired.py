"""Compare a capture pair with and without secondary motion at identical skeleton times."""

import sys, json, csv
from pathlib import Path
import numpy as np
import cv2 as cv

A, B = map(Path, sys.argv[1:3])
stats = []
for src in A, B:
    data = json.loads((src / "report.json").read_text())
    rows = list(csv.DictReader((src / "series.csv").open()))
    assert data["bindings_ok"] and data["athletes"] == 3 and data["modes"] & 7 == 7
    assert len(rows) > 320 and (src / "frame00000.png").is_file()
    stats.append((data, rows))
assert stats[0][0]["frames"] == stats[1][0]["frames"]
assert len(stats[0][1]) == len(stats[1][1])
fields = stats[0][1][0].keys()
signals = [p for p in fields if p.endswith("_mm") and p != "surface_mm"]
assert len(signals) == 27


def values(k, cols):
    return np.array([[float(r[c]) for c in cols] for r in stats[k][1]])


assert np.max(abs(values(0, signals))) == 0
columns = ("seconds head_x head_y head_z phase kit scene motion chest abdomen hips arms legs "
           "shoulders firmness damping support response").split()
assert np.array_equal(values(0, columns), values(1, columns)), "Body, phase, settings or pose changed"
for left, right in zip(stats[0][1], stats[1][1]):
    assert left["athlete"] == right["athlete"] and left["tool"] == right["tool"] == "none"
    assert left["solver"] == "off" and right["solver"] == stats[1][0]["model"].lower()
    for light in 'cap lumen light_yaw light_pitch key_gain fill_gain rim_gain warmth exposure_ev'.split():
        assert left.get(light) == right.get(light), light
report = {}
for name in ["Mira", "Theo"]:
    v = values(1, signals)[[r["athlete"] == name for r in stats[1][1]]].reshape(-1, 9, 3)
    peaks = np.linalg.norm(v, axis=2).max(0)
    assert np.all(peaks > 0.2) and peaks.max() < 42.21
    report[name] = {"peak_mm": peaks.round(2).tolist()}
records = []
for k in range(0, stats[0][0]["frames"], 3):
    p, q = [cv.imread(str(path / f"frame{k:05d}.png")) for path in (A, B)]
    assert p is not None and q is not None and p.shape == q.shape
    h, w, _ = p.shape
    err = cv.absdiff(p, q).max(2)
    front = err[:, int(w * 0.34) : int(w * 0.66)]
    edge = err[:, int(w * 0.06) : int(w * 0.16)]
    records.append((k, float((front > 12).mean()), float((edge > 12).mean())))
r = np.array(records)
assert np.percentile(r[:, 1], 80) > 0.004 and np.mean(r[:, 1]) > np.mean(r[:, 2]) * 4
report.update(
    {
        "matched_skeleton_samples": len(stats[0][1]),
        "frame_pairs_checked": len(r),
        "motion_only_peak_mm": 0,
        "mean_changed_fraction_center": float(r[:, 1].mean()),
        "mean_changed_fraction_edge": float(r[:, 2].mean()),
        "largest_change_frame": int(r[np.argmax(r[:, 1]), 0]),
    }
)
print(json.dumps(report, indent=2))
(B / "paired.json").write_text(json.dumps(report, indent=2) + "\n")

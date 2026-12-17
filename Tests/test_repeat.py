"""Real pointer experiment: same recorded gesture, different firmness and camera, and during a walk."""

from pathlib import Path
import sys, csv
import numpy as np

root = Path(sys.argv[1])
files = sorted((root / "instance/Saved/Measurements").glob("*.csv"))
rows = list(csv.DictReader(files[-1].open()))
assert 900 < len(rows) <= 2400
ids = sorted(set(int(r["contact_id"]) for r in rows if r["tool"] != "none"))
print("Recorded contacts:", ids)
assert len(ids) == 4, (
    "The held gesture did not repeat on Enter, button, and after returning from another athlete"
)
trials = [[r for r in rows if int(r["contact_id"]) == k] for k in ids]
assert all(
    r["tool"] == "grab" and r["contact_region"] == "2" and r["athlete"] == "Mira" for t in trials for r in t
)
assert all(int(r["repeat_of"]) == (0 if j == 0 else ids[0]) for j, t in enumerate(trials) for r in t)
assert len(set(r["anchor_tri"] for tr in trials for r in tr)) == 1 and int(trials[0][0]["anchor_tri"]) >= 0
assert all(t[-1]["held"] == "0" for t in trials)
assert any(r["motion"] == "1" for r in trials[2])
seqs = [
    np.array([[float(r[k]) for k in ("grip_cm", "drag_cm")] for r in t if r["held"] == "1"]) for t in trials
]
assert min(len(q) for q in seqs) > 75
assert all(q.shape == seqs[0].shape and np.max(np.abs(q - seqs[0])) < 0.0002 for q in seqs)
peaks = [max(float(r["distance_cm"]) for r in t) * 10 for t in trials]
firmness = [float(t[len(t) // 2]["firmness"]) for t in trials]
print("Input counts", [len(q) for q in seqs], "firmness", firmness, "peak mm", np.round(peaks, 2))
assert firmness[0] < 0.16 and firmness[1] > 0.84 and firmness[2] < 0.16
assert peaks[1] < peaks[0] * 0.78 and abs(peaks[2] - peaks[0]) < 1.6 and abs(peaks[3] - peaks[0]) < 1.6
print(
    "PASS: identical grip and drag, same anchor under rotation and motion, per-athlete recall, real change of response"
)

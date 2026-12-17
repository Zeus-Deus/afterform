"""Consistency checks for a two-pass trial using the very same surface anchor and control inputs."""

from pathlib import Path
import sys, json, csv
import numpy as np

D = Path(sys.argv[1])
report = json.loads((D / "report.json").read_text())
rows = list(csv.DictReader((D / "series.csv").open()))
assert report["contacts"] == 2 and report["regions"] == 4, (
    "Two same-triangle contacts on the abdomen required"
)
assert set(r["contact_id"] for r in rows) == {"0", "1", "2"}
assert int(report["frames"]) == len(rows) / 4
peaks = []
signals = []
modes = []
for j in [1, 2]:
    g = [x for x in rows if int(x["contact_id"]) == j]
    assert {int(r["repeat_of"]) for r in g} == {j - 1} and {r["tool"] for r in g} == {"push"}
    assert all(r["contact_region"] == "2" for r in g)
    hold = [x for x in g if x["held"] == "1"]
    assert len(hold) > 50
    modes.append(float(hold[0]["firmness"]))
    signals.append([(x["anchor_tri"], x["drag_cm"], x["force"], x["grip_cm"]) for x in hold])
    peaks.append(max(float(x["distance_cm"]) for x in g) * 10)
assert signals[0] == signals[1] and np.ptp(modes) > 0.72
assert peaks[1] < peaks[0] * 0.78 and abs(report["local_peaks"][1] - peaks[0]) < 0.001
assert all(abs(float(x["distance_cm"])) < 0.0005 for x in rows[-46:])
print(
    "PASS: identical projected pressure", len(signals[0]), "samples; firmness", modes, "result", peaks, "mm"
)

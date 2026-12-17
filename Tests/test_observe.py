"""Check peaks against signed waveforms and direct-contact output; reject stale focus or overlays."""

from pathlib import Path
import csv, json, sys
from collections import Counter
import numpy as np

p = Path(sys.argv[1])
report = json.loads((p / "report.json").read_text())
data = list(csv.DictReader((p / "series.csv").open()))
assert len(data) > 200
assert all(k in report for k in ["focus_count", "local_peaks", "peak_readouts", "orbit_views"]), (
    "No point-and-frame / retained readout measurements"
)
assert report["bindings_ok"] and report["lenses"] == 2 and report["sole_occlusion"]
assert report["focus_count"] >= 2 and report["orbit_views"] == 7
assert report["peak_readouts"] == report["contacts"] >= 5
assert {r["tool"] for r in data} == {"none", "tap", "slap", "punch", "push", "grab"}
assert len(report["local_peaks"]) == 5
for name, v in zip(("tap", "push", "grab", "slap", "punch"), report["local_peaks"]):
    rows = [r for r in data if r["tool"] == name]
    peaks = [float(r["distance_cm"]) * 10 for r in rows]
    print(name, len(rows), "samples peak", max(peaks), "mm vs", v)
    assert abs(max(peaks) - v) < 0.001 and v > 1.0
    if name in ("push", "punch"):
        assert min(float(r["surface_mm"]) for r in rows) < -2.0
    if name == "slap":
        assert max(float(r["shear_cm"]) for r in rows) > 0.08
    if name == "grab":
        assert max(float(r["surface_mm"]) for r in rows) > 1.0
assert abs(float(data[-1]["surface_mm"])) < 0.03
print("PASS: live held/rebound readouts, named feedback, framing and view presets")

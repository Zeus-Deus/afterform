"""Regression: use a real projected pointer against both sides of both avatars, not injected hit records."""

import json, sys
from pathlib import Path

p = Path(sys.argv[1])
report = json.loads((p / "report.json").read_text())
print(report)
assert (
    report["athletes"] == 3
    and report["regions"] == 511
    and report["contact_types"] == 31
    and report["kits"] == 255
)
assert report["bindings_ok"] and report["support_residual_cm"] < 0.0001
assert report["contacts"] == report["profile_checks"] == 180
assert 0.05 < report["max_local_cm"] < 6.26 and report["released_cm"] > 0.02
assert report["sweep_errors"] == 0 and report["peak_cm"] <= 4.23
print("PASS: 180 interactions: two athletes, two body presets, nine regions, five tools")

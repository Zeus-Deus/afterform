"""Same motion, animated vs guide-driven vs saturated. Lag is relative to each guide's animated endpoint."""

from pathlib import Path
import sys, json, numpy as np

paths = list(map(Path, sys.argv[1:]))
assert len(paths) == 3
items = [np.genfromtxt(p / "layers.csv", names=True, delimiter=",") for p in paths]
dry, base, wet = items
for p, a in zip(paths, items):
    stats = json.loads((p / "report.json").read_text())
    assert stats["guides"] >= 9 and stats["shore_mode"] == 2 and stats["frames"] == len(a)
    assert "root_error_cm" in a.dtype.names and max(a["root_error_cm"]) < 0.001, (
        "unmeasured or loose guide roots"
    )
    assert len(a) == len(dry) and a["time_s"][-1] > 4.55
    for name in ("time_s", "head_x", "head_y", "head_z", "camera_x", "camera_y", "camera_z", "fov_deg"):
        assert np.array_equal(a[name], dry[name]), name
    assert np.isfinite(a.view(float)).all()
assert (
    max(base["hair_steps"]) == max(base["hair_lag_cm"]) == 0
    and base["cloth_steps"][-1] == dry["cloth_steps"][-1]
)
assert max(dry["hair_steps"]) > 50 and max(dry["guide_contacts"]) > 0
assert max(dry["hair_lag_cm"]) > 7 and np.median(dry["hair_lag_cm"][-8:]) < 5 and min(wet["hair_wet"]) > 0.98
assert max(dry["hair_wet"]) == 0
lag = np.sqrt(sum((dry["hair_tip_" + k] - base["hair_tip_" + k]) ** 2 for k in "xyz"))
assert max(lag) > 5
w = lambda a: float(np.median(a["hair_width_cm"][-10:]))
assert w(wet) < 0.77 * w(dry)
print(
    "PASS",
    len(dry),
    "matched samples, max difference of mean tip positions (cm)",
    float(lag.max()),
    "end median spreads dry/wet",
    w(dry),
    w(wet),
    "peak individual guide deviation",
    max(dry["hair_lag_cm"]),
)

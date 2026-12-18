"""Validate complete motion, water and hair outputs instead of relying on artistic still frames."""

from pathlib import Path
import sys, json, numpy as np

p = Path(sys.argv[1])
r = json.loads((p / "report.json").read_text())
assert r.get("natatorium") and r.get("shore_mode") == 0, "No working exit scene"
a = np.genfromtxt(p / "layers.csv", names=True, delimiter=",")
assert len(a) == r["frames"] and (a["mode"] == 0).all()
assert a["root_x"][0] < -285 and a["root_z"][0] < -150 and a["root_x"][-1] > 98 and abs(a["root_z"][-1]) < 2
assert np.diff(a["root_x"]).min() > -1.6 and np.max(np.abs(np.diff(a["root_z"]))) < 7
assert np.max(np.diff(a["time_s"])) < 0.085
assert r["speed_cm_s"] > 40, "ascent speed must be evaluated independent of wakes and lighting"
if r["reference"]:
    assert np.max(a["cloth_steps"]) == np.max(a["hair_steps"]) == np.max(a["wet"]) == 0
    assert not r["wake_steps"] and not r["drop_emissions"]
else:
    assert a["immersion"][0] > 0.95 and a["immersion"][-1] < 0.04 and (a["wet"][-1] > 0.08 or r["shell"])
    assert np.percentile(a["wet"], 70) > 0.3 and a["wet"][-1] < 0.98
    assert r["wake_steps"] > 0 and r["wake_peak_cm"] > 0.1 and r["drop_emissions"] > 20
    assert np.max(a["cloth_steps"]) > 50 and np.max(a["hem_cm"]) > 1 and np.max(a["opening_cm"]) < 3.5
    if r["guides"]:
        assert np.max(a["hair_lag_cm"]) > 1
if len(sys.argv) > 2:
    b = np.genfromtxt(Path(sys.argv[2]) / "layers.csv", names=True, delimiter=",")
    assert len(a) == len(b)
    for k in (
        "time_s",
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
        "root_speed_cm_s",
    ):
        assert np.array_equal(a[k], b[k]), k
    other = json.loads((Path(sys.argv[2]) / "report.json").read_text())
    for key in ("lighting", "speed_cm_s", "track_frames", "frames", "quality", "shell"):
        assert r[key] == other[key], key
print(
    "PASS",
    p.name,
    len(a),
    "samples",
    float(np.round(a["time_s"][-1], 3)),
    "s. end moisture",
    round(a["wet"][-1], 3),
    "wake cm",
    r["wake_peak_cm"],
    "drops",
    r["drop_emissions"],
)

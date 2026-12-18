"""Two garments on one climb: change the preset, not the pose, tier or camera."""

from pathlib import Path
import sys, json, numpy as np

paths = list(map(Path, sys.argv[1:]))
assert len(paths) == 2
m, n = [json.loads((p / "report.json").read_text()) for p in paths]
a, b = [np.genfromtxt(p / "layers.csv", names=True, delimiter=",") for p in paths]
assert not m["shell"] and n["shell"] and not m["reference"] and not n["reference"]
assert m["frames"] == len(a) == n["frames"] == len(b) > 100
for k in (
    "athletes",
    "lighting",
    "speed_cm_s",
    "track_frames",
    "mask",
    "quality",
    "width",
    "height",
    "pattern_name",
):
    assert m.get(k) == n.get(k), k
for k in (
    "frame",
    "time_s",
    "mode",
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
    "cloth_steps",
    "hair_steps",
    "footprints",
    "skin_wet",
    "hair_wet",
):
    assert np.array_equal(a[k], b[k]), k
assert a["wet"][-1] > 0.40 and b["wet"][-1] < 0.05 and a["fabric_drops"][-1] > 3 * b["fabric_drops"][-1]
assert max(abs(a["hem_cm"] - b["hem_cm"])) > 1.0
print(
    "PASS",
    len(a),
    "matched samples. End moisture cotton vs shell %.4f / %.4f, emitted fabric drops %d / %d"
    % (a["wet"][-1], b["wet"][-1], a["fabric_drops"][-1], b["fabric_drops"][-1]),
)

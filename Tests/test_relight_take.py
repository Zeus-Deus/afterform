"""A scripted light sweep must use real slider input and update visibly in the same room."""

from pathlib import Path
import sys, json, csv
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
r = json.loads((D / "report.json").read_text())
data = list(csv.DictReader((D / "series.csv").open()))
assert r["bindings_ok"] and r["frames"] == 180 and len(data) == 720
assert all(row["scene"] == "3" and row["motion"] == "0" and row["kit"] == "1" for row in data)
assert "light_yaw" in data[0] and "exposure_ev" in data[0]


def column(k):
    return np.array([float(row[k]) for row in data])


yaw = column("light_yaw")
energy = column("key_gain")
assert yaw[-1] == yaw[0] == 0.0 and np.ptp(yaw) > 157 and np.abs(np.diff(yaw)).max() < 5.0
assert np.ptp(energy) > 0.44 and energy[-1] == 1.0
assert np.ptp(column("warmth")) > 0.67 and column("warmth")[-1] == 0.0
assert np.ptp(column("exposure_ev")) == 0.0 and np.ptp(column("lumen")) == 0.0
chunks = []
for idx in (19, 89, 145, 174):
    img = cv.imread(str(D / f"frame{idx:05d}.png"))
    assert img.shape == (1080, 1920, 3)
    st = img[145:862, 769:1320].astype("f")
    chunks.append(st)
    assert np.mean(st.min(2) > 243) < 0.025
err = [float(np.mean(abs(a - chunks[0]))) for a in chunks[1:]]
print(
    "Direction range",
    yaw.min(),
    yaw.max(),
    "key",
    energy.min(),
    energy.max(),
    "paired changes",
    np.round(err, 2),
)
assert err[0] > 7 and err[1] > 7
print("PASS: continuous light sweep, key power, warmth and reset at constant exposure")

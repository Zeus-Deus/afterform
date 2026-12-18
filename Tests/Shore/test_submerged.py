"""A true underwater starting view, not a crop or just a blue overlay."""

from pathlib import Path
import sys, numpy as np

r = np.genfromtxt(Path(sys.argv[1]) / "layers.csv", names=True, delimiter=",")
assert r["camera_z"][0] < -32 and r["camera_z"][-1] > 25
assert r["camera_x"][0] < -240 and r["root_z"][0] < -160 and r["immersion"][0] > 0.95
assert max(abs(np.diff(r["camera_z"]))) < 7
under = r["camera_z"] < -12
assert sum(under) > 12 and max(r["camera_x"][under]) < 0
print(
    "PASS underwater camera",
    min(r["camera_z"]),
    "to",
    max(r["camera_z"]),
    "cm",
    sum(under),
    "submerged frames",
)

"""CMU Graphics Lab capture reader (ZYX BVH, Y-up) to artist space (+X left, -Y forward, Z up)."""

from pathlib import Path
from scipy.spatial.transform import Rotation as RR
import numpy as np
import re

root = Path(__file__).resolve().parents[2]


def capture(n):
    p = root / "Saved/Lab/Motion" / ("16_" + n + ".bvh")
    hier, motion = p.read_text().split("MOTION")
    stack = []
    parent = {}
    off = {}
    keys = []
    for row in hier.splitlines():
        s = row.strip()
        if s.startswith(("ROOT", "JOINT")):
            name = s.split()[1]
            parent[name] = stack[-1] if stack else None
            keys.append(name)
        elif s == "End Site":
            name = None
        elif s == "{":
            stack.append(name)
        elif s == "}":
            stack.pop()
        elif s.startswith("OFFSET") and stack[-1]:
            off[stack[-1]] = np.array(s.split()[1:], float)
        elif s.startswith("CHANNELS"):
            assert s.endswith("Zrotation Yrotation Xrotation")
    X = np.loadtxt(motion.strip().splitlines()[2:])
    r = X[:, 3:].reshape(-1, len(keys), 3)
    Q = RR.from_euler("ZYX", r.reshape(-1, 3), degrees=True).as_matrix().reshape(len(X), len(keys), 3, 3)
    loc = {}
    rot = {}
    T = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    for k, i in enumerate(keys):
        par = parent[i]
        delta = T @ off[i]
        q = T @ Q[:, k] @ T.T
        loc[i] = (loc[par] + rot[par] @ delta) if par else X[:, :3] @ T.T
        rot[i] = rot[par] @ q if par else q
    return loc, rot


if __name__ == "__main__":
    from scipy.signal import find_peaks

    for n in ["15", "35", "36", "02"]:
        p, r = capture(n)
        dis = (p["RightFoot"] - p["LeftFoot"])[:, 1]
        peaks = find_peaks(dis, distance=55, prominence=2)[0]
        print(n, peaks, dis[peaks].round(2))
        for k in ["Hips", "LeftArm", "LeftForeArm", "LeftHand", "LeftFoot", "LeftToeBase"]:
            vals = p[k] - p["Hips"]
            print(
                k,
                (np.linalg.norm(vals[1:], axis=-1)).mean().round(1),
                vals[1:].min(0).round(2),
                vals[1:].max(0).round(2),
            )
        print(
            "feet heights",
            np.minimum(p["LeftFoot"], p["RightFoot"])[1::20, 2].round(2),
            "hips",
            p["Hips"][1::20, 2].round(2),
        )

"""Evaluate skinned shoe / barefoot support for all clips at native sample phase.
Call on the same captured bind data before and after the runtime support correction.
"""

import numpy as np
import json, sys, struct
from pathlib import Path
from scipy.spatial.transform import Rotation as RR

root = Path(__file__).resolve().parents[1]


def sample(n, clip):
    p = root / "Saved/Lab/Cache"
    info = json.loads((p / (n + "_pose.json")).read_text())
    data = json.loads((p / (n + "_bind.json")).read_text())
    rest = np.array([data["bones"][j][1] for j in info["order"]])
    d = info[clip]
    frames = d["frames"]
    f = len(frames)
    t = np.array([row[:3] for row in frames])
    q = RR.from_quat(np.array([row[3:] for row in frames]).reshape(-1, 4)).as_matrix().reshape(f, 20, 3, 3)
    pos = np.zeros((f, 20, 3))
    pos[:, 1] = rest[1] + t
    for i, k in enumerate(info["order"][2:], 2):
        par = info["order"].index(data["bones"][k][0])
        pos[:, i] = pos[:, par] + q[:, par] @ (rest[i] - rest[par])
    body = np.load(p / (n + "_contact.npz"))["position"]
    sole = np.array(data["sole"])
    bot = np.zeros((2, 2, f))
    speed = np.zeros((2, 2, f))
    foot_h = np.zeros((2, 2, f))
    for j, cloud in enumerate([sole, body]):
        for side, sign in enumerate([1, -1]):
            k = info["order"].index(["foot_l", "foot_r"][side])
            c = cloud[(cloud[:, 2] < 7) & (cloud[:, 0] * sign > 0)]
            r = (q[:, k] @ (c - rest[k]).T).transpose(0, 2, 1) + pos[:, k, None, :]
            bot[j, side] = r[:, :, 2].min(1) - (data["to_floor"] if j else 0)
            idx = r[:, :, 2].argmin(1)
            ve = (np.roll(r, -1, 0) - np.roll(r, 1, 0)) * f / (2 * d["duration"])
            speed[j, side] = ve[np.arange(f), idx, 1] - d["stride"] / d["duration"]
    if "--raw" not in sys.argv:
        # Read back the shipped float32 support data, not a reconstruction of its fitted coefficients.
        points = []
        path = root / f"Content/Motion/{n}.afg"
        with path.open("rb") as binary:
            assert binary.read(4) == b"AFG1"
            for i in range(4):
                k, num = struct.unpack("<ii", binary.read(8))
                pts = np.fromfile(binary, dtype="<f4", count=num * 3).reshape(-1, 3) * [1, -1, 1]
                z = (q[:, k, 2, :] @ pts.T) + pos[:, k, 2, None]
                points.append(z.min(1))
            for key in ("idle", "walk", "run", "jump"):
                count, stride = struct.unpack("<if", binary.read(8))
                values = np.fromfile(binary, dtype="<f4", count=count * 2).reshape(-1, 2)
                if key == clip:
                    lift = values[:, 0]
                    fix = -values[:, 1]
                    newstride = stride
            assert not binary.read(1)
        floor = np.array(points).reshape(2, 2, f).min(1)
        bot[1] += data["to_floor"]
        bot += lift[None, None, :] - floor[:, None, :]
        speed += (np.roll(fix, -1) - np.roll(fix, 1)) * f / (2 * d["duration"]) + (
            d["stride"] - newstride
        ) / d["duration"]
        assert abs(bot.min(1) - lift).max() < 0.01
    return bot, speed


if __name__ == "__main__":
    ok = True
    for n in ("Mira", "Theo"):
        for clip in ("idle", "walk", "run", "jump"):
            h, v = sample(n, clip)
            steps = h.min(1)
            speed = np.abs(v[h < 0.37])
            print(
                n,
                clip,
                "min support cm shoe,foot",
                steps.min(1).round(2),
                "peak",
                steps.max(1).round(2),
                "median slide cm/s",
                round(float(np.median(speed)), 1) if speed.size else "-",
                flush=True,
            )
            if clip in ("walk", "run") and np.median(speed) > 4.5:
                ok = False
            if steps.min() < -0.43 or (clip in ("idle", "walk") and steps.max() > 0.48):
                ok = False
    assert ok, "penetration or hover beyond support band"

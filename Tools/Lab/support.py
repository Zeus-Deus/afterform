"""Build support hulls and optimize mocap stride/root so planted soles slip less.
The recorded airborne component survives in its own track, not a hard height clamp.
Run after motion.py. This leaves the incoming motion unchanged; .afg is additive.
"""

from pathlib import Path
import numpy as np
import struct, json
from scipy.spatial.transform import Rotation as RR
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import ConvexHull

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"


def geometry(n, complete=False):
    info = json.loads((cache / (n + "_pose.json")).read_text())
    data = json.loads((cache / (n + "_bind.json")).read_text())
    rest = np.array([data["bones"][j][1] for j in info["order"]])
    body = np.load(cache / (n + "_contact.npz"))["position"]
    sole = np.array(data["sole"])
    surfaces = []
    for cloud in [sole, body]:
        feet = []
        for side, sign in enumerate([1, -1]):
            k = info["order"].index(["foot_l", "foot_r"][side])
            c = cloud[(cloud[:, 2] < 7) & (cloud[:, 0] * sign > 0)] - rest[k]
            # Keep only vertices that can be the lowest point at some foot orientation.
            if not complete:
                c = c[ConvexHull(c).vertices]
            feet.append((k, c))
        surfaces.append(feet)
    return info, data, rest, surfaces


def poses(info, data, rest, clip):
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
    return pos, q


def plant_solve(h, v, rate):
    # Least squares in cyclic phase space. Fit both feet and regularise jerk and offset;
    # use a separate scalar to fix scale bias in the original capture's stride length.
    f = h.shape[-1]
    unit = np.eye(f)
    dv = (np.roll(unit, -1, 0) - np.roll(unit, 1, 0)) * 0.5 * rate
    acc = (np.roll(unit, -1, 0) + np.roll(unit, 1, 0) - 2 * unit) * rate
    w = np.exp(
        -((np.maximum(0.0, h - h.min(1, keepdims=True)) / 0.68) ** 2 + (0.53 * np.maximum(0, h)) ** 2)
    ) / (1.0 + (v / 25.0) ** 4)
    weight = np.sqrt(w.reshape(-1, 1))
    A = np.vstack(
        [
            np.column_stack((np.tile(dv, (4, 1)), -np.ones(f * 4))) * weight,
            np.column_stack((acc * 0.93, np.zeros(f))),
            np.column_stack((unit * 3.1, np.zeros(f))),
            np.r_[np.zeros(f), 3.0],
        ]
    )
    rhs = np.r_[-v.ravel() * weight.ravel(), np.zeros(f * 2 + 1)]
    fit = np.linalg.lstsq(A, rhs, rcond=None)[0]
    return fit[:-1], fit[-1]


def generate(n):
    info, data, rest, surfaces = geometry(n)
    path = R / f"Content/Motion/{n}.afg"
    with open(path, "wb") as out:
        out.write(b"AFG1")
        for surface in surfaces:
            for k, c in surface:
                out.write(struct.pack("<ii", k, len(c)))
                out.write((c * [1, -1, 1]).astype("<f4").tobytes())
        for clip in ["idle", "walk", "run", "jump"]:
            pos, q = poses(info, data, rest, clip)
            d = info[clip]
            f = len(pos)
            h = np.zeros((2, 2, f))
            speed = np.zeros_like(h)
            rate = f / d["duration"]
            for j, feet in enumerate(surfaces):
                for side, (k, c) in enumerate(feet):
                    pts = (q[:, k] @ c.T).transpose(0, 2, 1) + pos[:, k, None, :]
                    h[j, side] = pts[:, :, 2].min(1) - (data["to_floor"] if j else 0)
                    idx = pts[:, :, 2].argmin(1)
                    ve = (np.roll(pts, -1, 0) - np.roll(pts, 1, 0)) * 0.5 * rate
                    speed[j, side] = ve[np.arange(f), idx, 1] - d["stride"] / d["duration"]
            corr = np.zeros(f)
            ds = 0
            air = np.zeros(f)
            if clip in ("walk", "run"):
                corr, ds = plant_solve(h, speed, rate)
            if clip in ("run", "jump"):
                airborne = np.maximum(h[0].min(0) - (0.32 if clip == "run" else 0.14), 0.0)
                air = gaussian_filter1d(airborne, 0.67, mode="wrap" if clip == "run" else "nearest")
                air[air < 0.025] = 0.0
            stride = d["stride"] + ds * d["duration"]
            assert stride >= 0 and np.abs(corr).max() < 5.0
            out.write(struct.pack("<if", f, stride))
            out.write(np.column_stack((air, -corr)).astype("<f4").tobytes())
            print(
                n,
                clip,
                "stride %.1f -> %.1f" % (d["stride"], stride),
                "peak continuity correction cm",
                round(float(np.max(abs(corr))), 2),
                "flight",
                round(float(air.max()), 2),
            )


if __name__ == "__main__":
    for name in ["Mira", "Theo"]:
        generate(name)

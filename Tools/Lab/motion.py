"""Retarget CMU motion to both training meshes. Resolves static offsets by directions,
keeps constant segment lengths, soft-closes the stride seam, grounds the skinned shoes.
Output is in UE mesh space (+X left, +Y forward)."""

from bvh import capture, root
import numpy as np
import json, struct
from scipy.spatial.transform import Rotation as RR
from scipy.ndimage import gaussian_filter1d as gauss

cache = root / "Saved/Lab/Cache"
dest = root / "Content/Motion"
dest.mkdir(exist_ok=True)


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True).clip(1e-8)


def swing(a, v):
    a = unit(a)
    v = unit(v)
    q = np.c_[np.cross(a, v), 1 + (a * v).sum(-1)]
    return RR.from_quat(q).as_matrix()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def matrix(xyz):
    return RR.from_euler("xyz", xyz, degrees=True).as_matrix()


def curve(x):
    return RR.from_matrix(x).as_euler("xyz", degrees=True)


def seam(x, loop=True):
    if loop:
        x = x.copy()
        ramp = np.linspace(-0.5, 0.5, len(x))[:, None]
        x -= ramp * (x[-1] - x[0])
        x = x[:-1]
    return gauss(x, 1.9, axis=0, mode="wrap" if loop else "nearest")


def retarget(name):
    data = json.loads((cache / (name + "_bind.json")).read_text())
    joints = data["bones"]
    at = {n: np.array(j[1]) for n, j in joints.items()}
    order = list(at)
    out = {"order": order}
    scale = at["pelvis"][2] / 17.8
    for key, n, start, end, ns in [
        ("idle", "02", 8, 145, 96),
        ("walk", "15", 142, 278, 68),
        ("run", "36", 79, 174, 56),
        ("jump", "02", 144, 343, 100),
    ]:
        P, Q = capture(n)
        loop = key != "jump"
        rest = key == "idle"
        run = key == "run"
        jump = key == "jump"
        sl = slice(start, end + 1)
        cnt = end - start + int(jump)
        tt = np.arange(cnt) / cnt
        duration = (end - start) / 120 if not rest else 3.8
        L = {b: seam((v - P["Hips"])[sl], loop) for b, v in P.items()}
        rot = {b: seam(curve(Q[b][sl]), loop) for b in ["Hips", "Spine", "Spine1", "Head"]}
        r = {}
        r["root"] = matrix(np.zeros((cnt, 3)))
        hip = rot["Hips"]
        chest = rot["Spine1"]
        head = rot["Head"]
        for field in [hip, chest, head]:
            field[:, 1:] -= np.mean(field[:, 1:], 0)
        hip[:, 0] = np.clip((hip[:, 0] - np.median(hip[:, 0])) * 0.73 + (2 if run else 0), -12, 16)
        hip[:, 1] *= 0.65
        hip[:, 2] *= 0.84
        chest[:, 0] = (chest[:, 0] - np.percentile(chest[:, 0], 30)) * (0.86 if jump else 0.65) + (
            5 if run else 0.45
        )
        chest[:, 1] *= 0.63
        chest[:, 2] *= 0.88
        head[:, 0] = (head[:, 0] - np.median(head[:, 0])) * 0.32 + (0.9 if run else -0.75)
        head[:, 1:] *= 0.48
        if rest:
            osc = np.sin(tt * 2 * np.pi)
            hip[:, 1] += osc * 0.82
            chest[:, 2] += osc * 0.86
            head[:, 2] += 1.7 * osc
            head[:, 0] += np.sin(tt * 4 * np.pi) * 0.38
        r["pelvis"] = matrix(hip)
        r["spine"] = matrix(0.47 * hip + 0.53 * chest)
        r["chest"] = matrix(chest)
        r["neck"] = matrix(0.4 * chest + 0.6 * head)
        r["head"] = matrix(head)
        for side, letter, sign in [("Left", "_l", 1), ("Right", "_r", -1)]:

            def vec(a, b):
                return L[side + b] - L[side + a]

            def delta(a, b):
                return at[b + letter] - at[a + letter]

            upper = vec("UpLeg", "Leg")
            lower = vec("Leg", "Foot")
            toe = vec("Foot", "ToeBase")
            # Maintain clearance between the two shoes in the sagittal plane.
            upper[:, 0] = upper[:, 0] * 0.78 + sign * (0.09 if not rest else 0.12)
            lower[:, 0] = lower[:, 0] * 0.77 + sign * 0.115
            r["thigh" + letter] = swing(delta("thigh", "calf"), upper)
            r["calf" + letter] = swing(delta("calf", "foot"), lower)
            pitch = np.rad2deg(np.arctan2(-toe[:, 2], -toe[:, 1])) - 16.35
            pitch *= 0.88 if not rest else 0.3
            yaw = np.degrees(np.arctan2(toe[:, 0], np.maximum(-toe[:, 1], 1.3))) * 0.48 + sign * 4
            r["foot" + letter] = matrix(np.c_[pitch, np.zeros(cnt), yaw])
            r["clav" + letter] = r["chest"]
            a = vec("Arm", "ForeArm")
            b = vec("ForeArm", "Hand")
            a[:, 0] = sign * np.maximum(0.79, 0.74 + 0.63 * sign * a[:, 0])
            b[:, 0] = b[:, 0] * 0.73 - sign * 0.16
            if rest:
                a[:, 1] = a[:, 1] * 0.32 + 0.25
                b[:, 1] = b[:, 1] * 0.57 + 0.01
                a[:, 0] += sign * 0.15
                b[:, 0] -= sign * 0.04
            if not jump and not rest:
                a[:, 1] = (a[:, 1] - a[:, 1].mean()) * 1.14 + (2.2 if run else 0.26)
                b[:, 1] = (b[:, 1] - b[:, 1].mean()) * 1.17 + (-3.39 if run else -0.70)
            # First swing the upper arm, then bend from the swung bind-frame forearm to avoid accumulated twist.
            ru = swing(delta("upperarm", "lowerarm"), a)
            rl = swing(ru @ delta("lowerarm", "hand"), b) @ ru
            r["upperarm" + letter] = ru
            r["lowerarm" + letter] = rl
            r["hand" + letter] = rl @ matrix([6, 0, -sign * 3])
        # Foot contact is evaluated against vertices sampled from each athlete's own trainers.
        jointpos = {"root": at["root"], "pelvis": np.repeat(at["pelvis"][None, :], cnt, axis=0)}
        for j in order[2:]:
            par = joints[j][0]
            jointpos[j] = jointpos[par] + r[par] @ (at[j] - at[par])
        floor = []
        shoe = np.array(data["sole"])
        travel = []
        for letter, sign in [("_l", 1), ("_r", -1)]:
            f = "foot" + letter
            sole = shoe[(shoe[:, 0] * sign > 0) & (shoe[:, 2] < 7)] - at[f]
            points = (r[f] @ sole.T).transpose(0, 2, 1) + jointpos[f][:, None, :]
            floor.append(points[:, :, 2].min(1))
            travel.append(jointpos[f][:, 1])
        z = -np.min(floor, 0) - 0.12
        if run or jump:
            mm = np.minimum(P["LeftToeBase"][sl, 2], P["RightToeBase"][sl, 2])
            ground = np.interp(np.arange(len(mm)), [0, len(mm) - 1], [0.85, 0.29]) if run else 0.57
            air = seam(np.maximum(0, (mm - ground - 0.18))[:, None], loop).ravel() * scale
            z += air
        pos = np.zeros((cnt, 3))
        pos[:, 2] = gauss(z, 1.6, mode="wrap" if loop else "nearest")
        track = P["Hips"][sl, :2]
        fwd = np.linalg.norm(track[-1] - track[0]) * scale
        track = track - np.linspace(track[0], track[-1], len(track))
        drift = seam(track, loop)
        pos[:, :2] = (drift - np.mean(drift, axis=0)) * scale * [0.87, 0.4]
        if rest:
            pos[:, 0] += np.sin(tt * 2 * np.pi) * 1.13
        steps = np.linspace(0, cnt - 1 if jump else cnt, ns, endpoint=jump)
        lo = steps.astype(int)
        hi = (lo + 1) % cnt
        fac = (steps - lo)[:, None]

        def resamp(x):
            return x[lo] * (1 - fac) + x[hi] * fac

        arrays = []
        for b in order:
            q = RR.from_matrix(r[b]).as_quat(canonical=True)
            q = unit(resamp(q))
            arrays.append(q)
        q = np.stack(arrays, axis=1)
        arr = resamp(pos)
        out[key] = {
            "duration": duration,
            "stride": 0 if key in ["jump", "idle"] else fwd,
            "frames": [list(x) + list(y.tolist()) for x, y in zip(arr, q)],
        }
        print(
            name,
            key,
            "time",
            round(duration, 3),
            "stride",
            round(fwd, 2),
            "speed",
            round(fwd / duration, 1),
            "offset",
            pos.min(0).round(2),
            pos.max(0).round(2),
        )
    (cache / (name + "_pose.json")).write_text(json.dumps(out))
    with open(dest / (name + ".afm"), "wb") as stream:
        stream.write(b"AFM1")
        stream.write(struct.pack("<I", len(order)))
        for i, k in enumerate(order):
            p = joints[k][0]
            xyz = at[k] * [1, -1, 1]
            stream.write(struct.pack("<24si3f", k.encode(), order.index(p) if p else -1, *xyz))
        for k in ["idle", "walk", "run", "jump"]:
            info = out[k]
            frames = info["frames"]
            stream.write(struct.pack("<iff", len(frames), info["duration"], info["stride"]))
            for f in frames:
                v = np.array(f[:3]) * [1, -1, 1]
                q = np.array(f[3:]) * [-1, 1, -1, 1]
                stream.write(np.r_[v, q.ravel()].astype("<f4").tobytes())


if __name__ == "__main__":
    for name in ["Mira", "Theo"]:
        retarget(name)

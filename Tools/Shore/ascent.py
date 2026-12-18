"""Bake the Shore ascent from the shipped bind skeleton and barefoot support hulls.
All choreography, including IK, uses world axes in cm. Convert at the file boundary.
"""

import struct
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation
from scipy.interpolate import CubicSpline
from scipy.integrate import cumulative_trapezoid
from scipy.ndimage import gaussian_filter1d

MOTION = Path(__file__).resolve().parents[2] / "Content/Motion"
TO_WORLD = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1]])
FPS = 120
F = np.arange(1401)
LAND = np.array([180, 282, 379, 472, 561, 646, 728, 807, 884, 959, 1027, 1095, 1160])
PRINTS = np.array([-278, -242, -206, -170, -134, -98, -62, -26, 14, 67, 124, 170, 160])


def rig(name):
    with (MOTION / f"{name}.afm").open("rb") as f:
        if struct.unpack("<4sI", f.read(8)) != (b"AFM1", 20):
            raise ValueError(f"{name}: expected AFM1 with 20 joints")
        joints = [struct.unpack("<24si3f", f.read(40)) for _ in range(20)]
    rest = np.array([j[2:] for j in joints]) @ TO_WORLD.T
    feet = {}
    with (MOTION / f"{name}.afg").open("rb") as f:
        if f.read(4) != b"AFG1":
            raise ValueError(f"{name}: expected AFG1 ground samples")
        for i in range(4):
            joint, n = struct.unpack("<ii", f.read(8))
            points = np.fromfile(f, "<f4", n * 3).reshape(-1, 3)
            if i >= 2:  # First pair are trainers.
                assert joints[joint][0].startswith(b"foot_")
                feet[joint] = points @ TO_WORLD.T
    return rest, feet


def curve(t, knots, values):
    samples = CubicSpline(knots, values, bc_type="clamped")(np.clip(t, knots[0], knots[-1]))
    samples[t >= knots[-1]] = values[-1]
    return samples


def ease(t, a, b):
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def steps(k, cloud):
    side = -1 if k == 12 else 1
    x = np.full(len(F), -322.0 if k == 12 else -314.0)
    z = np.full(len(F), -171.0)
    y = np.full(len(F), 10.0)
    pitch = np.zeros(len(F))
    yaw = np.full(len(F), 6.0)
    for i in range(int(k == 19), len(LAND), 2):
        start = 100 if not i else LAND[i - 1] + (15 if i < 10 else 11)
        end = LAND[i]
        u = (F - start) / (end - start)
        # Push off the old support, flex through the swing, then load the
        # metatarsals on a stair or catch the heel on the dry approach.
        rise = min(9, i + 1) - np.clip(i - 1, 0, 9)
        roll = 12 if not i else (34 if i < 10 else 38 if i < 12 else 25)
        catch = 4 if i < 9 else -10 if i < 12 else -4
        pitch += roll * ease(F, start - (34 if i < 10 else 30), start + 8)
        if rise:
            peak = 33 if not i else (41 if i == 9 else 45)
            pitch += (peak - roll) * ease(u, 0.09, 0.39)
            pitch += (catch - peak) * ease(u, 0.34 if i == 9 else 0.42, 0.92)
        else:
            pitch += (catch - roll) * ease(u, 0.20, 0.92)
        pitch -= catch * ease(F, end, end + 14)
        if rise:
            # The trailing foot passes *two* noses; draw the toes back until
            # clear of the near riser and lead with the knee, not the ankle.
            dx = curve(u, [0, 0.23, 0.36, 0.57, 0.81, 1], [0, -0.024, 0.061, 0.39, 0.87, 1])
            dz = curve(u, [0, 0.17, 0.34, 0.58, 0.72, 1], [0, 9, 25, 42, 44, 38])
            if rise == 1:
                dz = curve(u, [0, 0.23, 0.43, 0.64, 0.84, 1], [0, 15 if i else 11, 25.5, 27, 23, 19])
        else:
            dx = curve(u, [0, 0.22, 0.53, 0.83, 1], [0, 0.057, 0.52, 0.94, 1])
            dz = curve(u, [0, 0.27, 0.61, 0.8, 1], [0, 6, 3, 4, 0])
        x += (PRINTS[i] - x[-1]) * dx
        z += dz
        y += ((8.5 if i < 9 else 7.5 if i < 11 else 10.0) - y[-1]) * ease(u, 0, 1)
        y += (2.1 if rise else 1.3) * np.sin(np.pi * np.clip(u, 0, 1)) ** 2
        yaw += ((3.5 if i < 11 else 8.0) - yaw[-1]) * ease(u, 0, 1)
        yaw += 3 * np.sin(np.pi * np.clip(u, 0, 1)) ** 2
    # Roll without slip. The forward travel per radian is the instantaneous
    # height of the ankle over the contact point, not a constant toe radius.
    angles = np.arange(-12, 49, 0.025)
    rad = np.deg2rad(angles)
    height = (np.sin(rad[:, None]) * cloud[:, 0] - np.cos(rad[:, None]) * cloud[:, 2]).max(1)
    arc = cumulative_trapezoid(height, rad, initial=0)
    shift = np.interp(pitch, angles, arc) - np.interp(0, angles, arc)
    a = side * np.deg2rad(yaw)
    rot = Rotation.from_euler("yz", np.c_[np.deg2rad(pitch), a]).as_matrix()
    support = -(rot[:, 2] @ cloud.T).min(1)
    pos = np.column_stack((x + shift * np.cos(a), side * y + shift * np.sin(a), z + support))
    return pos, rot


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def xyz(*channels):
    data = np.column_stack(np.broadcast_arrays(*channels))
    return Rotation.from_euler("xyz", data, degrees=True).as_matrix()


def phase():
    # One unit between alternating contacts. Extend through pickup and braking.
    return CubicSpline(np.r_[65, LAND, 1230], np.arange(-1, 14))(F)


def leg(hip, target, thigh, shin, side):
    line = target - hip
    d = np.linalg.norm(line, axis=1, keepdims=True)
    along = line / d
    a, b = np.linalg.norm(thigh), np.linalg.norm(shin)
    reach = (a * a - b * b + d * d) / (2 * d)
    pole = np.cross([1, side * 0.12, 0], along)
    knee = along * reach + unit(np.cross(along, pole)) * np.sqrt(a * a - reach**2)

    def frame(bone, hinge):
        down = unit(bone)
        fore = unit(np.cross(down, hinge))
        return np.stack((fore, np.cross(fore, down), -down), axis=-1)

    return [frame(aim, pole) @ frame(bind, [0, 1, 0]).T for aim, bind in ((knee, thigh), (line - knee, shin))]


def lower_body(rest, feet):
    q = phase()
    stairs = 1 - ease(q, 7.9, 9.5)
    envelope = ease(F, 67, 133) * (1 - ease(q, 11.1, 12.35))
    sway = np.sin(np.pi * (q - 0.065)) * envelope
    lead = np.cos(np.pi * (q + 0.065)) * envelope
    preload = 1 - ease(F, 74, 196)
    tall = rest[1, 2] > 95
    rot = {
        0: xyz(F * 0, 0, 0),
        1: xyz(-2.2 * sway, 2 + 4 * stairs + 6 * preload, 5 * lead - 2 * ease(q, 11.3, 12.4)),
    }
    # COM traverses the supporting foot during the pull-up. Load the right leg
    # before the first lift; after the short closing step leave weight there.
    x = curve(
        F,
        np.r_[66, 122, LAND, 1196, 1230],
        np.r_[-324, -314, PRINTS[:8] - 17, -4, 41, 96, 146, 164, 166, 166.5],
    )
    y = -(2.8 + 1.6 * stairs) * sway + 1.65 * ease(q, 11.5, 12.4)
    z = curve(q, [-0.1, 0.55, 1, 4, 7.8, 8.5, 9.2], [-171, -160.6, -152, -95, -22.8, -9.5, 0])
    root = np.c_[x, np.zeros(len(F)), z]
    desired = np.c_[x, y, z + rest[1, 2]]
    # Normalized height lost to compression, relative to a straight support leg.
    dip = curve(
        q,
        [8, 8.7, 9, 9.14, 9.51, 10.1, 10.5, 11.1, 11.6, 12, 12.55, 13],
        [0, 0.35, -1.7, -2.8, 1.65, -2.65, 1.65, -1.9, 1.25, 0.6, 2, 1.8],
    )
    desired[:, 2] += -2.1 + dip + (0.85 - 1.3 * np.sin(2 * np.pi * q)) * stairs
    desired[:, 2] -= (14.4 if tall else 7.2) * preload
    # Smooth intersection of reachable hip heights, both legs. Leave a small
    # knee bend even at the apex to avoid a straight-knee singularity.
    targets = {}
    for k, cloud in feet.items():
        targets[k], rot[k] = steps(k, cloud)
        offset = rot[1] @ (rest[k - 2] - rest[1])
        length = np.linalg.norm(np.diff(rest[k - 2 : k + 1], axis=0), axis=1).sum()
        planar = targets[k][:, :2] - desired[:, :2] - offset[:, :2]
        ceiling = targets[k][:, 2] - offset[:, 2] + np.sqrt((length - 0.62) ** 2 - (planar**2).sum(1))
        desired[:, 2] = -0.65 * np.logaddexp(-desired[:, 2] / 0.65, -ceiling / 0.65)
    # A heel strike must not send a one-frame impulse through the head.
    # Anticipate low reach limits with smooth dips, before solving the legs.
    limit = desired[:, 2].copy()
    z = gaussian_filter1d(limit, 7.0)
    while (z - limit).max() > 0.015:
        contact = np.argmax(z - limit)
        z -= (z[contact] - limit[contact]) * np.exp(-0.5 * ((F - contact) / 14.0) ** 2)
    desired[:, 2] = z
    for k, ankle in targets.items():
        hip = desired + rot[1] @ (rest[k - 2] - rest[1])
        rot[k - 2], rot[k - 1] = leg(
            hip, ankle, rest[k - 1] - rest[k - 2], rest[k] - rest[k - 1], np.sign(rest[k, 1])
        )
    return root, desired, rot


def align(a, b):
    a, b = unit(a), unit(b)
    return Rotation.from_quat(np.c_[np.cross(a, b), 1 + (a * b).sum(-1)]).as_matrix()


def pose(rest, feet):
    root, pelvis, rot = lower_body(rest, feet)
    q = phase()
    fade = ease(F, 66, 175) * (1 - ease(q, 10.77, 12.6))
    beat = np.pi * q
    drive = fade * np.cos(beat - 0.12)
    heave = fade * np.sin(2 * beat - 0.48)
    sway = fade * np.sin(beat - 0.32)
    # The taller athlete surfaces sooner and drops the balancing stroke first.
    early = 0.56 if rest[1, 2] > 95 else 0.0
    depth = 1 - ease(q + early, 1.4, 5.7)
    breath = np.sin(F * (2 * np.pi / 402) + early)
    # Eyes come up ahead of the chest at the surface. Look down at the lip,
    # then pick up the horizon; a quick check right with a slower follow-through.
    look = curve(
        F, [1152, 1172, 1212, 1237, 1267, 1294, 1341, 1361, 1400], [0, 6, 55, 59, 54, 51, 5, -1.6, 1]
    )
    turn = curve(F, [1163, 1195, 1241, 1285, 1345, 1385], [0, 3, 11, 10, 2, 0])
    nod = curve(
        F,
        [0, 75, 135, 205, 261, 411, 680, 815, 966, 1112, 1175, 1227, 1270, 1350, 1400],
        [31, 32, 18, 3, -5, 5, 11, 15, 2, 1, 4, -4, -2, 3, 0.5],
    )
    lean = (
        curve(
            F,
            [0, 72, 152, 267, 640, 825, 961, 1110, 1152, 1215, 1314, 1400],
            [22, 23, 16, 11, 13, 14, 5, 3, 5, 1, 2, 1.5],
        )
        + 0.54 * breath
        + 1.62 * heave
    )
    roll = 2.5 * sway + 0.32 * breath - 0.16 * turn
    twist = -5.3 * drive + turn + 0.7 * breath
    rot[2] = xyz(0.35 * roll, lean * 0.77, 0.35 * twist)
    rot[3] = xyz(roll, lean, twist)
    gaze = look - 1.65 * drive + 1.45 * breath + 3.2 * np.sin(F * 0.017) * fade
    nod += 0.65 * heave
    rot[4] = xyz(0.7 * roll, 0.44 * lean + 0.56 * nod, 0.45 * twist + 0.55 * gaze)
    rot[5] = xyz(0.4 * roll - 0.052 * look, nod, gaze)
    sweep = ease(q, 4, 9.5)
    for k, side in ((9, -1), (16, 1)):
        # In deep water a broad scull and soft elbows; narrow to a reciprocal
        # arm drive as the hands break the water. Distal swing trails the shoulder.
        stroke = np.sin(0.025 * F + side * 1.12 + early * 1.6)
        back = side * fade * np.cos(beat + 0.06)
        lead = side * fade * np.cos(beat - 0.31)
        lift = depth * (3 + 3 * stroke) + 0.62 * breath
        rot[k - 3] = xyz(roll + side * lift, lean, twist - 1.6 * drive)
        upper = -11 + (16 + 7 * sweep) * back - 8 * depth + 3 * depth * stroke + side * turn * 0.34
        fore = 16 + (25 + 4 * sweep) * lead + depth * (24 + 9 * stroke - 3 * side) + side * turn * 0.47
        upper += 4 * ease(q, 11, 12.7)
        fore -= (5 - side) * ease(q, 11.3, 12.85)

        def direction(angle, outward):
            a = np.deg2rad(angle)
            return np.c_[np.sin(a), side * outward, -np.cos(a)]

        u = align(
            rest[k - 1] - rest[k - 2], direction(upper, 0.36 + depth * (0.12 + 0.1 * stroke - 0.05 * side))
        )
        v = align(u @ (rest[k] - rest[k - 1]), direction(fore, 0.08 + 0.16 * depth - 0.054 * lead)) @ u
        rot[k - 2], rot[k - 1] = u, v
        # The relaxed bind hand points inward relative to the forearm. Aim
        # the long finger rather than carrying that offset through the thigh.
        finger = [11.5, side * 2.6, -13]
        flick = 5 * side * fade * np.sin(beat - 0.72) + 2.5 * stroke * depth
        fingertips = direction(fore - 6 - flick, -0.055 + 0.19 * depth - 0.02 * lead)
        rot[k] = align(v @ finger, fingertips) @ v
    return root, pelvis, rot


def bake(name):
    rest, feet = rig(name)
    root, pelvis, rot = pose(rest, feet)
    delta = (pelvis - root - rest[1]) @ TO_WORLD
    matrices = np.stack([rot[i] for i in range(len(rest))], axis=1)
    mesh = TO_WORLD.T @ matrices @ TO_WORLD
    quats = Rotation.from_matrix(mesh.reshape(-1, 3, 3)).as_quat(canonical=True)
    samples = np.c_[root, delta, quats.reshape(len(F), -1)]
    return struct.pack("<4sIf", b"AFA1", len(F), FPS) + samples.astype("<f4").tobytes()


if __name__ == "__main__":
    for athlete in ("Mira", "Theo"):
        out = MOTION / f"{athlete}.afa"
        out.write_bytes(bake(athlete))
        print(out, len(F), "samples", F[-1] / FPS, "seconds")

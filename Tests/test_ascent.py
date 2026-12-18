"""Offline replay checks for the two baked barefoot stair takes. Run directly."""

import struct
import sys
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from Tools.Shore.ascent import LAND, TO_WORLD, bake, lower_body, phase, pose, rig, steps

NAMES = ("Mira", "Theo")


def replay(name, halfway=False):
    """Independent FStudioMotion::Evaluate, including the pawn's -90 yaw."""
    with (BASE / f"Content/Motion/{name}.afm").open("rb") as f:
        f.seek(8)
        joints = [struct.unpack("<24si3f", f.read(40)) for _ in range(20)]
    rest = np.array([j[2:] for j in joints])
    data = (BASE / f"Content/Motion/{name}.afa").read_bytes()
    magic, n, fps = struct.unpack_from("<4sIf", data)
    assert (magic, n, fps) == (b"AFA1", 1401, 120.0)
    frames = np.frombuffer(data, dtype="<f4", offset=12).reshape(n, 86).astype(float)
    assert np.isfinite(frames).all()
    q = frames[:, 6:].reshape(n, 20, 4)
    np.testing.assert_allclose(np.linalg.norm(q, axis=2), 1, atol=1e-6)
    assert (q[:, 0] == [0, 0, 0, 1]).all()
    assert (q[1:] * q[:-1]).sum(2).min() > 0.999
    if halfway:  # At alpha=.5 normalized linear interpolation equals SLERP.
        frames = 0.5 * (frames[1:] + frames[:-1])
        n -= 1
    body = Rotation.from_euler("z", -90, degrees=True).as_matrix()
    rot = body @ Rotation.from_quat(frames[:, 6:].reshape(-1, 4)).as_matrix().reshape(n, 20, 3, 3)
    pos = np.zeros((n, 20, 3))
    pos[:, 0] = frames[:, :3]
    for i, (_, parent, *_) in enumerate(joints[1:], 1):
        pos[:, i] = pos[:, parent] + rot[:, parent] @ (rest[i] - rest[parent])
        if i == 1:
            pos[:, i] += frames[:, 3:6] @ body.T
    return pos, rot, rest


class Ascent(unittest.TestCase):
    def test_barefoot_rigs(self):
        for name, height, count in zip(NAMES, [89.63, 100.75], [463, 502]):
            rest, feet = rig(name)
            self.assertAlmostEqual(rest[1, 2], height, places=2)
            for i, side in [(12, -1), (19, 1)]:
                self.assertGreater(rest[i, 1] * side, 17)
                self.assertEqual(feet[i].shape, (count, 3))
                self.assertTrue(-7.5 < feet[i][:, 2].min() < -7.0)
                self.assertGreater(feet[i][:, 0].max(), 17)

    def test_exact_tread_contacts(self):
        for name in NAMES:
            _, feet = rig(name)
            for k, cloud in feet.items():
                pos, rot = steps(k, cloud)
                points = (rot @ cloud.T).transpose(0, 2, 1) + pos[:, None]
                x, z = points[..., 0], points[..., 2]
                gap = z + 19 * np.clip(np.ceil(-x / 36), 0, 9)
                self.assertGreater(gap.min(), -0.001, (name, k, np.unravel_index(gap.argmin(), gap.shape)))
                self.assertLess(np.abs(z[:72].min(1) + 171).max(), 0.001)
                seq = [180, 282, 379, 472, 561, 646, 728, 807, 884, 959, 1027, 1095, 1160]
                for i, t in enumerate(seq):
                    if (k == 12) != (i % 2 == 0):
                        continue
                    foot = points[t : t + 32]
                    self.assertLess(abs(foot[..., 2].min(1) + 19 * max(0, 8 - i)).max(), 0.001)
                    self.assertLess(np.ptp(foot[20:], axis=0).max(), 0.001)
                self.assertLess(np.ptp(points[1180:], axis=0).max(), 0.001)
                self.assertGreater(pos[-1, 0], 150)
                self.assertLess(pos[-1, 0], 180)

    def test_leg_reach(self):
        for name in NAMES:
            rest, feet = rig(name)
            root, pelvis, rot = lower_body(rest, feet)
            self.assertTrue(np.all(np.diff(root[:, 0]) >= -1e-6))
            self.assertTrue(np.all(np.diff(root[:, 2]) >= -1e-6))
            self.assertLess(abs(root[:, 1]).max(), 6)
            np.testing.assert_array_equal(root[[0, -1], 2], [-171, 0])
            for k, cloud in feet.items():
                hip = pelvis + rot[1] @ (rest[k - 2] - rest[1])
                knee = hip + rot[k - 2] @ (rest[k - 1] - rest[k - 2])
                ankle = knee + rot[k - 1] @ (rest[k] - rest[k - 1])
                target, _ = steps(k, cloud)
                np.testing.assert_allclose(ankle, target, atol=0.001)
                self.assertGreater((knee[:, 0] - 0.5 * (hip[:, 0] + ankle[:, 0])).min(), 3)
                self.assertLess(np.linalg.norm(np.diff(knee, axis=0), axis=1).max(), 2.5)
                self.assertGreater((knee[:, 2] + 19 * np.clip(np.ceil(-knee[:, 0] / 36), 0, 9)).min(), 14)

    def test_ankle_flexion(self):
        for name in NAMES:
            rest, feet = rig(name)
            _, _, rot = lower_body(rest, feet)
            for k in feet:
                shank = rot[k - 1] @ (rest[k] - rest[k - 1])
                local = np.einsum("tij,ti->tj", rot[k], shank)
                dorsiflex = np.degrees(np.arctan2(-local[:, 0], -local[:, 2]))
                self.assertLess(dorsiflex.max(), 30, (name, k, dorsiflex.argmax()))
                self.assertGreater(dorsiflex.min(), -42)
                upper = rot[k - 2] @ (rest[k - 1] - rest[k - 2])
                lengths = np.linalg.norm(shank, axis=1) * np.linalg.norm(upper, axis=1)
                flexion = np.degrees(np.arccos((shank * upper).sum(1) / lengths))
                self.assertLess(flexion[-1], 22)
                self.assertLess(flexion[940:1150].min(), 19)

    def test_expression_and_balance(self):
        for name in NAMES:
            rest, feet = rig(name)
            root, pelvis, rot = pose(rest, feet)
            chest = pelvis + rot[1] @ (rest[2] - rest[1]) + rot[2] @ (rest[3] - rest[2])
            head = chest + rot[3] @ (rest[4] - rest[3]) + rot[4] @ (rest[5] - rest[4])
            self.assertLess((head + rot[5] @ [0, 0, 15])[:72, 2].max(), -8)
            yaw = np.degrees(np.arctan2(rot[5][:, 1, 0], rot[5][:, 0, 0]))
            self.assertGreater(yaw[1160:1310].max(), 48)
            self.assertLess(abs(yaw[-1]), 5)
            self.assertLess(abs(np.diff(yaw)).max() * 120, 260)
            for k, side in [(9, -1), (16, 1)]:
                shoulder = chest + rot[3] @ (rest[k - 3] - rest[3]) + rot[k - 3] @ (rest[k - 2] - rest[k - 3])
                elbow = shoulder + rot[k - 2] @ (rest[k - 1] - rest[k - 2])
                hand = elbow + rot[k - 1] @ (rest[k] - rest[k - 1])
                self.assertGreater(((hand[:, 1] - pelvis[:, 1]) * side).min(), 22)
                self.assertGreater((shoulder[:, 2] - hand[:, 2]).min(), 24)
                excursion = hand[:, 0] - shoulder[:, 0]
                self.assertGreater(np.ptp(excursion[420:1095]), 34)
                self.assertLess(np.ptp(excursion[-30:]), 1)
                beat = side * np.cos(np.pi * phase()[400:1000])
                self.assertGreater(np.corrcoef(excursion[400:1000], beat)[0, 1], 0.75)

    def test_delivery(self):
        for name in NAMES:
            path = BASE / f"Content/Motion/{name}.afa"
            self.assertTrue(path.is_file(), f"missing take: {name}")
            # Permit last-bit roundoff across SciPy / BLAS implementations.
            delivered = np.fromfile(path, "<f4", offset=12)
            generated = np.frombuffer(bake(name), "<f4", offset=12)
            np.testing.assert_allclose(delivered, generated, atol=1e-6, err_msg="stale take")
            _, feet = rig(name)
            for interp in (False, True):
                pos, rot, rest = replay(name, interp)
                gaps = []
                for k, cloud in feet.items():
                    # World positions of the actual barefoot support hull.
                    skin = pos[:, k, None] + (rot[:, k] @ (cloud @ TO_WORLD).T).transpose(0, 2, 1)
                    gap = skin[..., 2] + 19 * np.clip(np.ceil(-skin[..., 0] / 36), 0, 9)
                    gaps.append(gap.min(1))
                    self.assertLess(np.linalg.norm(np.diff(skin, axis=0), axis=2).max(), 4)
                support = np.minimum(*gaps)
                print(name, "half" if interp else "keys", "support range cm", support.min(), support.max())
                self.assertLess(abs(support).max(), 0.025)

    def test_hand_clearance(self):
        # Distal third finger samples in mesh bind space, from the contact meshes.
        for name, tip in zip(NAMES, [[47.116, 28.067, 91.981], [54.073, 34.541, 101.194]]):
            pos, rot, rest = replay(name)
            for k, side in [(9, -1), (16, 1)]:
                direction = rot[:, k] @ (tip * np.array([-side, 1, 1]) - rest[k])
                arm = pos[:, k] - pos[:, k - 1]
                dot = (
                    (arm * direction).sum(1) / np.linalg.norm(arm, axis=1) / np.linalg.norm(direction, axis=1)
                )
                self.assertGreater(dot.min(), np.cos(np.radians(18)))
                lateral = side * (pos[:, k, 1] + direction[:, 1] - pos[:, 1, 1])
                self.assertGreater(lateral.min(), 22)

    def test_smooth_weight_transfer(self):
        for name in NAMES:
            pos, rot, _ = replay(name)
            acc = np.diff(pos[:, 1], n=2, axis=0) * 120**2
            self.assertLess(np.linalg.norm(acc, axis=1).max(), 480)
            # The grounded foot's instantaneous contact vertex, including
            # roll-through, must not skate. Check horizontal motion separately.
            for k, cloud in rig(name)[1].items():
                skin = pos[:, k, None] + (rot[:, k] @ (cloud @ TO_WORLD).T).transpose(0, 2, 1)
                gap = skin[..., 2] + 19 * np.clip(np.ceil(-skin[..., 0] / 36), 0, 9)
                speed = np.linalg.norm(np.diff(skin[..., :2], axis=0), axis=2) * 120
                planted = gap.min(1) < 0.001
                slip = speed[np.arange(len(speed)), gap.argmin(1)[:-1]][planted[:-1] & planted[1:]]
                self.assertLess(slip.max(), 0.08)

    def test_swing_over_noses(self):
        for name in NAMES:
            pos, rot, _ = replay(name)
            _, feet = rig(name)
            closest = np.inf
            for i, t in enumerate(LAND[:10]):
                k = 12 if i % 2 == 0 else 19
                swing = slice(100 if i == 0 else LAND[i - 1] + 15, t + 1)
                points = feet[k] @ TO_WORLD
                foot = pos[swing, k, None] + (rot[swing, k] @ points.T).transpose(0, 2, 1)
                for j in range(max(0, i - 1), min(8, i) + 1):
                    edge = np.hypot(foot[..., 0] - 36 * (j - 8), foot[..., 2] - 19 * (j - 8))
                    closest = min(closest, edge.min())
            self.assertGreater(closest, 2.4)

    def test_sculling(self):
        # Same cut points, but the swimmers break the surface at different
        # instants. Do not copy one athlete's stroke onto both skeletons.
        strokes = []
        for name in NAMES:
            pos, _, _ = replay(name)
            arm = pos[:480, [9, 16]] - pos[:480, [8, 15]]
            strokes.append(np.rad2deg(np.arctan2(arm[..., 0], -arm[..., 2])))
            self.assertLess(abs(strokes[-1]).max(), 80)
        self.assertGreater(np.std(strokes[0] - strokes[1]), 3)


if __name__ == "__main__":
    unittest.main()

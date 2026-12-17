"""Author two fitted Unreal strand grooms in rest space, in DCC centimetres.

The high-detail layer adds independently shaded curves, not a copy of the card texture.
Roots use the head of the actual rig. The radial field follows the silhouette of the
existing hairstyle so the light-weight geometry doubles as the underlayer and fallback.
These are rigid close-range guides; the ponytail below its tie stays on the animated mesh.
"""

from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

R = Path(__file__).resolve().parents[2]
CACHE = R / "Saved/Lab/Cache"


def unit(v):
    return v / np.maximum(1e-8, np.linalg.norm(v, axis=-1, keepdims=True))


def smooth(lo, hi, value):
    x = np.clip((value - lo) / (hi - lo), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def chart(a, b):
    a, b = np.deg2rad(a), np.deg2rad(b)
    return np.stack((np.sin(a) * np.cos(b), -np.cos(a) * np.cos(b), np.sin(b)), axis=-1)


class Head:
    def __init__(self, name):
        data = np.load(CACHE / (name + "_extras.npz"))
        fit = np.load(CACHE / (name + "_tailor.npz"))
        self.p = fit["p"].astype("f")
        self.female = name == "Mira"
        self.origin = np.array([0.0, -5.0 if self.female else -5.47, fit["centres"][0, 2] + 1.1])
        self.scenes = []
        for k in (0, 4):
            world = EmbreeScene()
            mesh = TriangleMesh(world, self.p, data["f"][data["materials"] == k].astype("i"))
            self.scenes.append((world, mesh))
        a, b = np.meshgrid(np.linspace(-180.0, 180.0, 1081), np.linspace(-68.0, 90.0, 475))
        ray = chart(a, b)
        skin = self.cast(ray, 0)
        shell = self.cast(ray, 1)
        self.skin = skin
        # Exclude the tied tail, ear folds and thin outward card spikes from the smooth support.
        pad = np.clip(shell - skin, 0.035, 1.06 if self.female else 1.94)
        self.smooth = gaussian_filter(pad, (3.4, 3.8), mode=("nearest", "wrap"))
        self.high = gaussian_filter(pad, (1.13, 1.27), mode=("nearest", "wrap"))
        angles = [
            0,
            10,
            20,
            30,
            35,
            40,
            45,
            50,
            53,
            55,
            57,
            60,
            65,
            70,
            75,
            80,
            85,
            90,
            95,
            100,
            105,
            110,
            120,
            135,
            150,
            165,
            180,
        ]
        if self.female:
            vals = [
                31.2,
                30.0,
                28.1,
                24.3,
                22.0,
                18.7,
                13.3,
                5.7,
                1.0,
                -3.0,
                -6.0,
                -9.3,
                -13.6,
                -14.5,
                -13.0,
                -11.0,
                -7.5,
                -3.0,
                -2.0,
                -4.0,
                -10.0,
                -19.0,
                -34.0,
                -48.0,
                -54.0,
                -57.0,
                -57.0,
            ]
        else:
            vals = [
                19.2,
                19.65,
                21.4,
                24.4,
                25.25,
                25.7,
                24.0,
                20.5,
                15.0,
                9.0,
                2.0,
                -12.0,
                -24.0,
                -27.0,
                -23.0,
                -17.0,
                -9.0,
                -0.4,
                1.1,
                1.7,
                -1.0,
                -24.0,
                -42.0,
                -47.0,
                -48.0,
                -48.5,
                -48.0,
            ]
        self.edge_fn = PchipInterpolator(angles, vals)

    def cast(self, dirs, mode):
        v = dirs.reshape(-1, 3)
        d = self.scenes[mode][0].run((self.origin + 25.0 * v).astype("f"), (-v).astype("f"), query="DISTANCE")
        return (25.0 - d).reshape(dirs.shape[:-1])

    def boundary(self, a):
        return (
            self.edge_fn(np.clip(abs(a), 0, 180))
            + 0.71 * np.sin(0.22 * a + 0.8)
            + 0.39 * np.sin(0.46 * a + 0.23)
            + 0.22 * np.sin(1.81 * a - 0.7)
            + 0.39 * np.sin(0.09 * a)
        )

    def support(self, v):
        a, b = np.rad2deg(np.arctan2(v[..., 0], -v[..., 1])), np.rad2deg(np.arcsin(v[..., 2].clip(-1, 1)))

        def field(src):
            return map_coordinates(src, [(b + 68) * 3, (a + 180) * 3], order=1, mode="nearest")

        skin = field(self.skin)
        pad = 0.59 * field(self.smooth) + 0.41 * field(self.high)
        return skin, pad


def make(name):
    head = Head(name)
    female = head.female
    rng = np.random.default_rng(74433 if female else 63144)
    k = 20
    t = np.linspace(0, 1, k)[None, :]
    s = np.sin(t * np.pi)
    batches = []

    def locks(zone, groups, copies, sign=1.0):
        n = groups * copies

        def group(a, b):
            return np.repeat(rng.uniform(a, b, (groups, 1)), copies, axis=0)

        def noise(g):
            return rng.normal(0, g, (n, 1))

        def unit_random():
            return rng.random((n, 1))

        if zone == 0:
            # Hairline. This band breaks above the temple; the individual sweep
            # is combed away from the face instead of an even row of spikes.
            az = group(-54, 54) + noise(0.64)
            # Stagger the short follicles below the denser root bed. Avoid an
            # even, clipped row parallel to the baked hair edge.
            b = head.boundary(az) + group(-0.6, 15.0) + noise(1.97)
            travel = group(28.0, 69.0) if female else group(17.0, 37.0)
            length_noise = 0.046
        elif zone == 1:
            az = group(-98.0, 98.0) + noise(1.2)
            b0 = np.maximum(16.0, head.boundary(az) + 7.0)
            b = np.rad2deg(
                np.arcsin(np.sin(np.deg2rad(b0)) + group(0.0, 1.0) * (0.999 - np.sin(np.deg2rad(b0))))
            ) + noise(0.88)
            travel = group(24.0, 66.0) if female else group(15.0, 35.0)
            length_noise = 0.082
        elif zone == 2:
            az = sign * (group(49.0, 108.0) + noise(0.61))
            h = head.boundary(az)
            b = h + (39.0 - h) * group(0.0, 1.0) + noise(1.16)
            travel = group(12.0, 38.0) if female else group(9.0, 24.0)
            length_noise = 0.104
        elif zone == 3:
            az = sign * (group(103.0, 180.0) + noise(0.8))
            h = head.boundary(az)
            b = np.rad2deg(
                np.arcsin(np.sin(np.deg2rad(h)) + (0.997 - np.sin(np.deg2rad(h))) * group(0.015, 1))
            ) + noise(0.65)
            travel = group(9.0, 24.0) if female else group(9.0, 20.0)
            length_noise = 0.11
        else:
            az = group(-73.0, 73.0) + noise(1.54)
            b = head.boundary(az) + group(-3.45, 3.8) + noise(1.64)
            # A mix of short lateral edge hairs and longer wisps that turn
            # into the part, not a row of shortened versions of the crown.
            soft = group(0.0, 1.0) < 0.56
            travel = np.where(soft, group(4.6, 9.3), group(9.1, 23.1) if female else group(8.7, 17.4))
            length_noise = 0.18
        b = np.maximum(b, head.boundary(az) - (5.92 if zone == 4 else 3.0))
        root = chart(az, b)

        # Tangent vectors are projected into each follicle's own surface plane.
        def local(v):
            return unit(v - root * np.sum(v * root, axis=-1, keepdims=True))

        if female:
            # A subtle off-centre division. Locks curve away from the part
            # near the forehead before turning smoothly toward the tie.
            part = np.tanh((az - 8.5) * 0.136) * smooth(64, 24, b) * smooth(64, 30, abs(az))
            goal = np.stack(
                (
                    group(-0.128, 0.09) + part * 0.175 + noise(0.021),
                    1.0 + noise(0.013),
                    group(0.33, 0.56) + noise(0.036),
                ),
                axis=-1,
            )
            bank = 0.111 if zone != 4 else 0.27
            guide = local(goal)
            if zone == 2:
                guide = unit(guide + local(np.array([0.0, 0.4, 1])) * smooth(0.0, -18.0, b)[..., None] * 0.32)
        else:
            if zone in (0, 1, 4):
                slope = group(-0.96, -0.62) + 0.12 * root[:, :, 0] + noise(0.08)
                goal = np.stack(
                    (slope, group(0.04, 0.77) + noise(0.1), group(0.46, 0.93) + noise(0.12)), axis=-1
                )
                guide = local(goal)
                bank = 0.207 if zone != 4 else 0.34
            else:
                goal = np.stack(
                    (
                        group(-0.22, 0.21) + noise(0.17),
                        group(0.57, 0.98) + noise(0.1),
                        group(-0.15, 0.42) + noise(0.1),
                    ),
                    axis=-1,
                )
                if zone == 3:
                    goal[:, :, 2] = group(-0.95, -0.46) + noise(0.09)
                guide = local(goal)
                bank = 0.126
        if zone == 4:
            # Draw a few very short curves across the receding contour, with
            # root-level variation and a bias in the direction of the comb.
            toward = np.where(az > 7.5, 1.0, -1.0) if female else np.where(group(0.0, 1.0) < 0.80, -1.0, 1.0)
            across = unit(np.cross(np.array([0.0, 0.0, 1.0]), root)) * toward[..., None]
            up = local(np.array([0.0, 0.0, 1.0]))
            curl = group(-0.09, 0.58) + noise(0.14)
            guide = np.where(
                soft[..., None],
                unit(across + up * curl[..., None]),
                unit(guide + across * (group(-0.28, 0.48) + noise(0.20))[..., None]),
            )
        side = unit(np.cross(root, guide))
        # The same division is used in each clump, but channels, radius, length,
        # curl phase, silhouette and tip position vary within the clump.
        travel = np.deg2rad(travel * np.clip(1.0 + noise(length_noise), 0.63, 1.43))
        fan = group(-bank, bank) + noise(0.055 if female else 0.103)
        progress = t * travel
        escaping = (unit_random() > (0.963 if zone != 4 else 0.82)).astype(float)
        twist = s * fan * travel * 0.42 + np.sin(
            t * group(3.0, 7.5) + group(-1.0, 1.0) + noise(0.12)
        ) * s * travel * (0.014 if female else 0.041)
        if female and zone in (0, 1, 4):
            twist -= part * s * (1.0 - t) * travel * 0.073
        twist += s * noise(0.008) + s * np.sin(t * 9.3 + noise(1.7)) * (0.0017 + 0.0042 * escaping)
        v = unit(
            root * np.cos(progress)[..., None] + guide * np.sin(progress)[..., None] + side * twist[..., None]
        )
        skin, pad = head.support(v)
        root_surf = head.cast(root, 0)
        root_depth = rng.uniform(0.012, 0.056, (n, 1))
        # Arc above the fitted hairstyle. Use a short rise followed by a much
        # longer taper, not a vertical radial spoke from scalp to surface.
        lift = (group(0.091, 0.302) if female else group(0.139, 0.452)) + noise(0.052)
        if zone == 2:
            lift *= 0.73
        if zone == 4:
            lift *= np.where(soft, 0.21, 0.45)
        lift = np.clip(lift + escaping * group(0.118, 0.432), 0.042, 0.90)
        delay = group(0.19, 0.46) if zone == 0 else group(0.21, 0.57)
        if zone == 4:
            delay += 0.11
        rise = smooth(-0.075, delay, t)
        # Isolated tips curl off the envelope. Avoid a ridge where adjacent
        # locks meet by easing the hair into shorter and longer elevation arcs.
        crest = np.power(np.maximum(0, s), 0.76) * lift
        if not female and zone == 0:
            crest += group(0.01, 0.29) * np.sin(np.pi * t**0.69)
        crest += s * noise(0.048) + s * np.sin(t * 7.9 + group(-0.7, 1.7) + noise(0.36)) * group(0.013, 0.079)
        end = group(0.007, 0.084) + 0.115 * escaping
        if zone in (0, 1):
            # Break the continuous specular band with low, overlapping locks
            # and just a few thinner fibres leaving their group. Use the same
            # per-lock and per-fibre samples as the original comb pattern.
            clump = np.sin(az*.254 + .19*b + .51*np.cos(az*.134))
            crest *= 1. + (.19 if female else .28)*clump
            crest += escaping * (.165 if female else .306)*np.maximum(0.,np.sin(np.pi*t**1.25))
            end += escaping * (.125 if female else .157)
        lift = np.clip(crest + end * t * t, 0.003, 1.31)
        if zone == 4:
            pad *= np.where(soft, 0.28, 0.74)
        surf = skin + pad * rise
        rad = gaussian_filter1d(surf + lift, 0.79, axis=1, mode="nearest")
        rad[:, 0] = root_surf[:, 0] - root_depth[:, 0]
        p = head.origin + rad[..., None] * v
        dif = np.diff(p, axis=1)
        seg = np.linalg.norm(dif, axis=-1)
        total = seg.sum(axis=1)
        bend = (unit(dif[:, 1:]) * unit(dif[:, :-1])).sum(-1)
        valid = (
            (skin.min(1) > 5.8)
            & (root_surf[:, 0] > 5.92)
            & (skin.max(1) < 13.3)
            & (total > 0.63)
            & (total < 18.3)
        )
        valid &= (seg.max(1) < 1.50) & (seg.min(1) > 0.009) & (bend.min(1) > 0.06)
        valid &= (p[:, :, 2].min(1) > (148.2 if female else 162.8)) & (
            p[:, :, 2].max(1) < (172.9 if female else 187.1)
        )
        valid &= (rad[:, 1:] - skin[:, 1:]).min(1) > -0.13
        # Don't comb across the face when projecting rear or side guide vectors.
        valid &= (
            ~(
                (p[:, :, 1] < -11.65)
                & (abs(p[:, :, 0]) < 5.09)
                & (p[:, :, 2] < (head.origin[2] + (2.94 if female else 2.45)))
            )
        ).all(1)
        # A radial hit at the side of the skull can be on the pinna instead
        # of the scalp. Discard these roots and any interpolating section that
        # would pass through the ear. Keep the short hair in front of it.
        for u in (0.0, 0.25, 0.5, 0.75, 1.0):
            x, y, z = np.moveaxis((1.0 - u) * p[:, :-1] + u * p[:, 1:], -1, 0)
            around = (np.abs(x) > 7.02) & (y > -6.44) & (y < -2.03)
            high = head.origin[2] + (-0.28 if female else 0.07) - 0.212 * (y + 4.46) ** 2
            valid &= ~(around & (z < high) & (z > head.origin[2] - 6.25)).any(1)
        # Width in cm, down to a soft tip. The radius domain in Blender is half the width.
        width = np.clip(group(0.0092, 0.0131) + noise(0.00127), 0.0067, 0.0160)
        if zone == 0:
            width *= 0.60 + 0.39 * smooth(-0.86, 12.4, b - head.boundary(az))
        if zone in (0, 1):
            width *= (.88 if zone == 0 else .895)*(1.-.41*escaping)
        elif zone == 2:
            # Leave a fine, graduated transition above either ear.
            width *= .57 + .192*smooth(-4.,35.,b)
        elif zone == 3:
            width *= .83
        if zone == 4:
            width *= np.where(soft, 0.36, 0.46)
        smooth_tip = (1.0 - 0.84 * smooth(0.42, 1.0, t)) * smooth(-0.33, 0.15, t)
        r = 0.5 * width * smooth_tip
        out = (
            p[valid].astype("f"),
            r[valid].astype("f"),
            np.full(int(valid.sum()), zone, np.uint8),
            -root_depth[valid, 0].astype("f"),
            lift.max(1)[valid].astype("f"),
        )
        batches.append(out)
        print(name, zone, sign, len(out[0]), "of", n, "strands")

    locks(0, 886, 10)
    locks(1, 1118, 10)
    for side in (-1, 1):
        locks(2, 654, 8, side)
        locks(3, 670, 8, side)
    locks(4, 1584, 3)
    p, r, labels, gap, height = [np.concatenate(group, axis=0) for group in zip(*batches)]
    # Interleave zones to avoid section- or index-based decimation of a whole temple.
    mix = rng.permutation(len(p))
    np.savez(
        CACHE / (name + "_groom.npz"),
        p=p[mix],
        radius=r[mix],
        zone=labels[mix],
        root_gap=gap[mix],
        height=height[mix],
    )
    print(name, len(p), "strands, bounds", p.min((0, 1)), p.max((0, 1)))


if __name__ == "__main__":
    for name in ("Mira", "Theo"):
        make(name)

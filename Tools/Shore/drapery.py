"""Cut free-hanging garments for the sample characters and write them as AFW1.

blender -b --factory-startup --python-exit-code 1 SourceArt/Lab/SK_Mira.blend \
    -P Tools/Shore/drapery.py -- Mira Content/Motion

Each garment is laid out flared and clear of the body, so its edges are the true size of the
fabric. The solver lets it fall. Only the rows marked as pinned follow the rig.
The .blend is read, never saved.
"""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pattern import write_pattern

FLIP = np.array([1.0, -1.0, 1.0])  # Blender to Unreal, both in cm


class Body:
    """Skin near the garment, without hair, head or hands, in AFW1 space."""

    def __init__(self):
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        obj = next(o for o in bpy.data.objects if o.type == "MESH" and o.find_armature())
        unit = 100 * bpy.context.scene.unit_settings.scale_length
        self.bones = [b.name for b in arm.data.bones]
        self.head = {b.name: np.array(b.head_local) * unit * FLIP for b in arm.data.bones}
        mesh = obj.data
        mesh.calc_loop_triangles()
        points = np.empty(len(mesh.vertices) * 3)
        mesh.vertices.foreach_get("co", points)
        space = np.array(arm.matrix_world.inverted() @ obj.matrix_world)
        points = (points.reshape(-1, 3) @ space[:3, :3].T + space[:3, 3]) * unit * FLIP
        slot = {g.index: self.bones.index(g.name) for g in obj.vertex_groups if g.name in self.bones}
        self.weight = np.zeros((len(points), len(self.bones)))
        for v in mesh.vertices:
            for g in v.groups:
                if g.group in slot:
                    self.weight[v.index, slot[g.group]] = g.weight
        faces = np.empty(len(mesh.loop_triangles) * 3, int)
        mesh.loop_triangles.foreach_get("vertices", faces)
        look = np.empty(len(mesh.loop_triangles), int)
        mesh.loop_triangles.foreach_get("material_index", look)
        skip = [i for i, n in enumerate(self.bones) if n in ("head", "hand_l", "hand_r")]
        ignored = np.isin(self.weight.argmax(1), skip)
        faces = faces.reshape(-1, 3)
        # Slot 0 is the skin and its fitted clothing, slot 5 the shoes.
        faces = faces[np.isin(look, (0, 5)) & ~ignored[faces].any(1)]
        a, b, c = (points[faces[:, k]] for k in range(3))
        if (np.cross(b - a, c - a) * a).sum() < 0:
            faces = faces[:, ::-1]
        self.points, self.faces = points, faces
        self.tree = BVHTree.FromPolygons(points.tolist(), faces.tolist())

    def clear(self, p, room):
        """True when p is outside the skin by at least room."""
        near, normal, _, distance = self.tree.find_nearest(Vector(p))
        return distance >= room and (Vector(p) - near).dot(normal) > 0

    def reach(self, angle, z, centre):
        """Skin distance from an upright axis, looking inward, ignoring the arms."""
        out = Vector((math.sin(angle), math.cos(angle), 0))
        best = 0.0
        for dz in (-1.0, 0.0, 1.0):
            origin = Vector((*centre, z + dz)) + out * 24
            hit = self.tree.ray_cast(origin, -out)[0]
            if hit is not None:
                best = max(best, (hit - Vector((*centre, hit.z))).length)
        return best

    def weights(self, p):
        """The four strongest bones at the nearest skin."""
        _, _, face, _ = self.tree.find_nearest(Vector(p))
        w = self.weight[self.faces[face]].mean(0)
        best = np.argsort(-w)[:4]
        return best.tolist(), (w[best] / w[best].sum()).tolist()


def smooth(values, passes, closed):
    values = np.array(values, float)
    for _ in range(passes):
        if closed:
            values = (np.roll(values, 1) + 2 * values + np.roll(values, -1)) / 4
        else:
            values[1:-1] = (values[:-2] + 2 * values[1:-1] + values[2:]) / 4
    return values


def write(path, body, grid, pinned, closed):
    """Grid is rows by columns by 3, from the attachment to the hem. Pinned counts rows per column."""
    rows, cols, _ = grid.shape
    pinned = np.broadcast_to(pinned, cols)
    faces = []
    for r in range(rows - 1):
        for c in range(cols if closed else cols - 1):
            a, b = r * cols + c, r * cols + (c + 1) % cols
            d, e = a + cols, b + cols
            # Alternate the diagonal so the weave has no preferred slant.
            faces += [(a, b, e), (a, e, d)] if (r + c) % 2 else [(a, b, d), (b, e, d)]
    points = grid.reshape(-1, 3)
    faces = np.array(faces)
    n = np.cross(points[faces[:, 2]] - points[faces[:, 0]], points[faces[:, 1]] - points[faces[:, 0]])
    middle = points.mean(0)
    if (n * (points[faces[:, 0]] - middle)).sum() < 0:
        faces = faces[:, [0, 2, 1]]
        n = -n
    normal = np.zeros_like(points)
    for k in range(3):
        np.add.at(normal, faces[:, k], n)
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    # Pinned points follow the skin under them, the rest hangs from the last pinned row.
    bind = [[body.weights(grid[r, c]) for r in range(pinned[c])] for c in range(cols)]
    used = sorted({b for column in bind for ids, w in column for b, v in zip(ids, w) if v > 0})
    slot = {b: i for i, b in enumerate(used)}
    down = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(grid, axis=0), axis=2).mean(1))])
    data = []
    for i, p in enumerate(points):
        r, c = divmod(i, cols)
        ids, w = bind[c][min(r, pinned[c] - 1)]
        data.append(
            (
                tuple(p),
                tuple(normal[i]),
                (c / cols * 3, down[r] / 100),
                1.0 if r < pinned[c] else 0.0,
                0.0 if r < pinned[c] else 60.0,
                0.3,
                -1,
                [slot.get(b, 0) if v > 0 else 0 for b, v in zip(ids, w)],
                [v if v > 0 else 0.0 for v in w],
            )
        )
    write_pattern(path, data, faces.reshape(-1).tolist(), [], [body.bones[b] for b in used])
    length = np.linalg.norm(points[faces[:, 0]] - points[faces[:, 1]], axis=1)
    print(
        f"DRAPERY {path.name}: {len(points)} points, {len(faces)} triangles, {pinned.sum()} pinned, "
        f"edge {np.median(length):.2f} cm, longest {length.max():.2f}, bones {[body.bones[b] for b in used]}"
    )


def skirt(body, waist, length, flare=42.0, cols=120, rows=26):
    """A circle skirt: a cone from the waist, pinned along a two-row band."""
    ring = [body.points[body.faces.reshape(-1)]][0]
    ring = ring[(abs(ring[:, 2] - waist) < 1.5) & (abs(ring[:, 0]) < 22)]
    centre = (0.0, float(ring[:, 1].min() + ring[:, 1].max()) / 2)
    angle = np.arange(cols) * 2 * math.pi / cols
    # Two pinned rows hug the body. The cone starts from the lower one.
    heights = (waist, waist - length / (rows - 1))
    band = [smooth([body.reach(a, z, centre) for a in angle], 2, True) + 0.45 for z in heights]
    lean = math.radians(flare)
    grid = np.zeros((rows, cols, 3))
    for r in range(rows):
        s = length * r / (rows - 1)
        # The band stands straight, then the cone opens.
        out = band[min(r, 1)] + max(0.0, s - 2.0) * math.sin(lean)
        z = waist - min(s, 2.0) - max(0.0, s - 2.0) * math.cos(lean)
        grid[r] = np.stack([centre[0] + np.sin(angle) * out, centre[1] + np.cos(angle) * out, np.full(cols, z)], 1)
    return grid


def cape(body, length, spread=80.0, flare=27.0, cols=88, rows=42):
    """A half cone from the neckline, over the shoulders and down the back.

    Returns the grid and how many rows of each column belong to the yoke that rests on the shoulders.
    """
    neck = body.head["neck"]
    collar = neck[2] + 2.0
    turn = np.radians(np.linspace(-spread, spread, cols))
    step = length / (rows - 1)
    grid = np.zeros((rows, cols, 3))
    # Angles here run from the back of the neck, reach() measures from the front.
    radius = smooth([body.reach(math.pi - a, collar, neck[:2]) for a in turn], 8, False) + 0.8
    for c, a in enumerate(turn):
        out = np.array([math.sin(a), -math.cos(a), 0.0])
        p = np.array([neck[0], neck[1], collar]) + out * radius[c]
        grid[0, c] = p
        for r in range(1, rows):
            # As steep as the flare allows, or flatter where the shoulder is in the way.
            for tilt in np.arange(90 - flare, -61, -3.0):
                lean = math.radians(tilt)
                q = p + step * (out * math.cos(lean) - np.array([0, 0, math.sin(lean)]))
                if body.clear(q, 0.8):
                    break
            else:
                raise ValueError(f"cape column {c} is stuck at row {r}")
            grid[r, c] = p = q
    # Even out neighbouring columns, then lift anything that sank back towards the skin.
    for _ in range(10):
        grid[1:, 1:-1] = (grid[1:, :-2] + 2 * grid[1:, 1:-1] + grid[1:, 2:]) / 4
    for p in grid.reshape(-1, 3):
        for _ in range(60):
            if body.clear(p, 0.5):
                break
            p[2] += 0.1
    # The yoke: short at the back, out to the shoulder points at the sides.
    yoke = np.ones(cols, int)
    for c, a in enumerate(turn):
        while yoke[c] * step < 7 + 6 * abs(math.sin(a)):
            _, _, _, away = body.tree.find_nearest(Vector(grid[yoke[c], c]))
            if away > 2.0:
                break
            yoke[c] += 1
    return grid, np.maximum(np.round(smooth(yoke, 2, False)).astype(int), 1)


def main():
    who, folder = sys.argv[sys.argv.index("--") + 1 :][:2]
    folder = Path(folder)
    body = Body()
    if who == "Mira":
        write(folder / "MiraSkirt.afw", body, skirt(body, 104.0, 50.0), 2, True)
        write(folder / "MiraCape.afw", body, *cape(body, 100.0), False)
    elif who == "Theo":
        write(folder / "TheoCape.afw", body, *cape(body, 112.0), False)
    else:
        raise ValueError("expected Mira or Theo")


if __name__ == "__main__":
    main()

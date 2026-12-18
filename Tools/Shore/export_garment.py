"""Export an already-fitted Blender garment to AFW1 (plus AFU1 for UV islands).

blender -b --factory-startup --python-exit-code 1 Kit.blend -P Tools/Shore/export_garment.py -- Jacket Jacket.afw
See Docs/Garments.md for the AF_Pin, AF_SeamA/B and optional AF_Order conventions.
"""

import math
from pathlib import Path
import sys

import bpy

if __package__:
    from .pattern import write_pattern
else:
    # The editor add-on uses a package-relative import. Do not change the artist's sys.path.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pattern import write_pattern


def _uvs(mesh):
    # Keep the last loop's UV per point for legacy readers. Never split the simulation mesh.
    tex = [None] * len(mesh.vertices)
    layer = mesh.uv_layers.active
    if layer is None:
        return tex, None
    values = [(entry.uv.x, 1.0 - entry.uv.y) for entry in layer.data]
    split = False
    for loop, value in zip(mesh.loops, values):
        i = loop.vertex_index
        if tex[i] is not None and tex[i] != value:
            split = True
        tex[i] = value
    if not split:
        return tex, None
    return tex, [values[i] for face in mesh.loop_triangles for i in face.loops]


def _stitches(sides, triangles):
    if len(sides[0]) != len(sides[1]):
        raise ValueError("AF_SeamA and AF_SeamB have different counts")
    stitches = [(a, b) for (_, a), (_, b) in zip(*map(sorted, sides))]
    if stitches:
        partner = dict(stitches)
        for face in triangles:
            ids = face.vertices
            if any(partner.get(i) in ids for i in ids):
                raise ValueError("Split the physical closure first: a face still connects a stitch pair")
    return stitches


def _to_ue(point):
    return point.x, -point.y, point.z


def export_object(obj, path, bone_names=None, leash_cm=18.0, gap_cm=1.2):
    if obj is None or obj.type != "MESH":
        raise ValueError("Specify a fitted mesh object, not a texture or armature")
    arm = obj.find_armature()
    if bone_names is None:
        if arm is None:
            raise ValueError("Bind to an armature before exporting")
        bone_names = [b.name for b in arm.data.bones if b.use_deform and b.name in obj.vertex_groups]
    if not bone_names:
        raise ValueError("No matching deform bones")
    bones = {name: i for i, name in enumerate(bone_names)}
    mesh = obj.data
    if mesh.shape_keys and any(abs(k.value) > 1e-4 for k in list(mesh.shape_keys.key_blocks)[1:]):
        raise ValueError("Use neutral rest geometry; apply intended fitting shapes first")

    # Model-to-armature bind space, then Unreal centimetres, +Y forward.
    space = arm.matrix_world.inverted() @ obj.matrix_world if arm else obj.matrix_world
    if space.to_3x3().determinant() <= 0:
        raise ValueError("Apply mirrors and recalculate outside normals first")
    normal = space.to_3x3().inverted().transposed()
    unit = 100 * bpy.context.scene.unit_settings.scale_length
    mesh.calc_loop_triangles()
    tex, corners = _uvs(mesh)

    def attribute(name, kind="FLOAT"):
        column = mesh.attributes.get(name)
        if column is not None and (column.domain != "POINT" or column.data_type != kind):
            raise ValueError(f"{name} must be a point-domain {kind.lower()} attribute")
        return column

    order = attribute("AF_Order")
    regions = attribute("AF_Region", "INT")
    clearance = attribute("AF_Gap")
    travel = attribute("AF_Travel")

    sides = [[], []]
    data = []
    for i, vert in enumerate(mesh.vertices):
        group = {obj.vertex_groups[g.group].name: g.weight for g in vert.groups}
        weights = sorted(
            ((v, bones[k]) for k, v in group.items() if k in bones and v > 0.00001), reverse=True
        )[:4]
        total = sum(v for v, _ in weights)
        if total < 1.0e-6:
            raise ValueError(f"Vertex {i} has no bone weight")
        weights += [(0.0, 0)] * (4 - len(weights))
        p = _to_ue(space @ vert.co * unit)
        n = _to_ue((normal @ vert.normal).normalized())
        for side, key in zip(sides, ("AF_SeamA", "AF_SeamB")):
            if group.get(key, 0) > 0.5:
                rank = order.data[i].value if order else -p[2]
                if not math.isfinite(rank):
                    raise ValueError(f"AF_Order must be finite at seam vertex {i}")
                side.append((rank, i))
        pin = group.get("AF_Pin", 0.0)
        uv = tex[i] or (p[0] / 100, p[2] / 100)
        slot = regions.data[i].value if regions is not None else -1
        gap = clearance.data[i].value if clearance is not None else gap_cm
        leash = travel.data[i].value if travel is not None else leash_cm
        if not -1 <= slot < 32:
            raise ValueError(f"AF_Region must be -1 or a slot in [0,31] at vertex {i}")
        if not 0 <= gap <= 100 or not 0 <= leash <= 500:
            raise ValueError(f"AF_Gap or AF_Travel out of range at vertex {i} (in cm)")
        data.append(
            (
                p,
                n,
                uv,
                pin,
                leash * (1 - pin),
                gap,
                slot,
                [k for _, k in weights],
                [v / total for v, _ in weights],
            )
        )
    if not any(row[3] > 0.95 for row in data):
        raise ValueError("Mark at least one pinned attachment in AF_Pin")
    stitches = _stitches(sides, mesh.loop_triangles)
    indices = [i for face in mesh.loop_triangles for i in face.vertices]
    write_pattern(path, data, indices, stitches, bone_names, corner_uvs=corners)
    if corners is not None:
        print(f"Afterform: {len(corners)} UV corners in {Path(path).with_suffix('.afu').name}")
    print(
        f"Afterform: {len(data)} points, {len(indices) // 3} triangles, "
        f"{len(stitches)} stitches, {len(bone_names)} bones"
    )


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(args) != 2:
        raise ValueError("Expected -- mesh-object-name output.afw")
    export_object(bpy.data.objects.get(args[0]), args[1])

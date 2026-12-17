"""Afterform. Run with blender -b --factory-startup --python Tools/sculpt.py"""

import math
from pathlib import Path

import bpy as b
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

root = Path(__file__).resolve().parents[1]
out = root / "SourceArt"
out.mkdir(exist_ok=True)
b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.unit_settings.system = "METRIC"
s.unit_settings.scale_length = 0.01
N = 192
K = 128
# A rounded, sealed study form. Columns in cm: height, half-width, depth radius, sagittal centre, shoulder crown.
profile = np.array(
    [
        [0, 13.4, 9.2, 0, 0],
        [0.22, 13.75, 9.52, 0, 0],
        [0.65, 13.76, 9.58, 0, 0],
        [4, 12.55, 9.15, 0.22, 0],
        [8, 12.2, 8.85, 0.45, 0],
        [13, 13.05, 9, 0.48, 0],
        [19, 14.55, 9.8, 0.4, 0],
        [25, 15.72, 10.05, 0.08, 0],
        [30, 16.3, 10.44, 0, 0],
        [33, 17.4, 10.65, 0.18, 0],
        [36, 19.65, 10.4, 0.65, 0],
        [39, 20.45, 9.4, 0.96, 0],
        [41.4, 19.55, 8.12, 1, 1.25],
        [42.9, 17.4, 6.36, 1.15, 2],
        [43.7, 14.6, 4.35, 1.3, 2.4],
        [44.12, 10.3, 2.22, 1.45, 2.44],
        [44.38, 4.8, 1.12, 1.49, 2.32],
        [44.45, 0, 0, 1.5, 2.28],
    ]
)
# Smooth Hermite sections sampled by centripetal-like chord length
P = profile[:, 1:]
t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(profile, axis=0), axis=1))]
D = np.gradient(profile, t, axis=0)


def sample(q):
    i = np.searchsorted(t, q, side="right") - 1
    h = t[i + 1] - t[i]
    u = (q - t[i]) / h
    return (
        (1 - 3 * u * u + 2 * u**3) * profile[i]
        + (3 * u * u - 2 * u**3) * profile[i + 1]
        + h * u * (1 - u) * ((1 - u) * D[i] - u * D[i + 1])
    )


sections = [(0, 6.7, 4.6, 0, 0), (0, 12.3, 8.6, 0, 0)] + [
    sample(q) for q in np.r_[0, 0.39, 0.78, np.linspace(1.2, t[-1], K, endpoint=False)]
]
R = len(sections)
z0, a, c, cy, crown = np.repeat(np.asarray(sections), N, axis=0).T
u = np.tile(np.arange(N) * math.tau / N - math.pi, R)
w = np.abs(u)
sin = np.sin(u)
cos = np.cos(u)


def g(x):
    return np.exp(-x * x)


def fade(x):
    h = np.clip(x, 0, 1)
    return h * h * (3 - 2 * h)


front = np.maximum(cos, 0)
side = np.sign(u)
z = z0 + crown * (1 - sin**2 * np.minimum(1, a / 17) ** 2)


# Shoulder cap, deltoid, ribs, waist and clavicle are continuous across both sides.
def shape(depth, drop, bulk, pec, soft):
    width = a * (1 + bulk * 0.125 + soft * 0.09 + pec * 0.09 * fade((z - 10) / 22))
    x = width * sin
    y = cy - c * cos * (1 + 0.08 * bulk + 0.08 * pec + 0.23 * soft)
    x += side * 0.54 * g((w - 1.42) / 0.37) * g((z - 38) / 3.2)
    y -= front * (
        0.53 * g((z - 6) / 5.5) * g(w / 0.64)
        + 0.25 * g((w - 0.32) / 0.17) * g((z - 12) / 7)
        + 0.33 * g((z - 19 + 4 * w) / 1.9) * g((w - 0.63) / 0.32)
    )
    y += front * (0.18 * g(w / 0.09) * g((z - 13) / 6) + 0.26 * g(w / 0.14) * g((z - 39) / 2.3))
    y -= 0.46 * front * g((z - 38.8 - 2.7 * w) / 0.95) * g((w - 0.5) / 0.52)
    y += 0.24 * g((w - 1.21) / 0.2) * g((z - 33) / 2.1)
    y -= soft * 2.35 * front**2 * g((z - 7) / 7.6) * fade(z / 3)
    y += 0.56 * fade(-cos) * g((w - 2.6) / 0.31) * g((z - 33) / 6)
    # Warp a patch in surface space, not a pair of glued-on spheres.
    h = z - (27.7 + pec * 1.6)
    l = (w - 0.505) / 0.503
    v = h / np.where(h > 0, 13.7, 8.25)
    p = 2 + pec * 0.92
    r = (np.abs(l) ** p + np.abs(v) ** p) ** (1 / p)
    core = np.maximum(0, 1 - r * r) ** 1.49
    mantle = np.maximum(0, 1 - (r / 1.26) ** 2) ** 2.4
    weight = (0.79 * core + 0.21 * mantle) * fade(w / 0.15)
    # Redistribute surface towards the perimeter to form rounded sides and an underfold.
    roll = depth / 12
    x += side * (roll * (7.4 * l + 1.06) * weight + pec * 0.7 * weight)
    y -= depth * weight * (1 - 0.12 * l) + pec * 0.85 * mantle
    zz = z + roll * 5.65 * v * weight - drop * weight
    return np.vstack([np.column_stack((x, y, zz)), [0, 0, 0], [0, 1.5, 46.73]]), weight


profiles = {
    "Basis": (12.6, 4.35, 0, 0, 0),
    "Compact": (4.2, 0.65, 0, 0, 0),
    "Pectoral": (2.45, 0.12, 1, 1, 0),
    "Adipose": (4.6, 1.95, 0.85, 0.08, 1),
}
base, mask = shape(*profiles["Basis"])
faces = []
for j in range(R):
    for i in range(N):
        k = j * N + i
        m = j * N + (i + 1) % N
        if j < R - 1:
            faces.append((k, m, m + N, k + N))
        if j == 0:
            faces.append((R * N, m, k))
        if j == R - 1:
            faces.append((R * N + 1, k, m))
me = b.data.meshes.new("Afterform_Surface")
me.from_pydata(base, [], faces)
me.update()
assert not me.validate()
me.shade_smooth()
ob = b.data.objects.new("SK_Torso", me)
s.collection.objects.link(ob)
for name, values in profiles.items():
    arr, _ = shape(*values)
    key = ob.shape_key_add(name=name, from_mix=False)
    key.data.foreach_set("co", arr.astype("f").ravel())
    tree = BVHTree.FromPolygons(arr.tolist(), faces)
    collisions = [(i, j) for i, j in tree.overlap(tree) if i < j and not set(faces[i]).intersection(faces[j])]
    print(
        "Surface",
        name,
        arr.ptp(axis=0) if hasattr(arr, "ptp") else np.ptp(arr, axis=0),
        "self crossings",
        len(collisions),
        flush=True,
    )
uv = me.uv_layers.new(name="SurfaceUV")
for f in me.polygons:
    for ii in f.loop_indices:
        idx = me.loops[ii].vertex_index
        tx = (idx % N) / N
        if idx >= R * N:
            tx = ((f.vertices[1] % N) + 0.5) / N
            ty = float(idx - R * N)
        else:
            if tx == 0 and any(v % N == N - 1 for v in f.vertices):
                tx = 1
            ty = (idx // N + 1) / (R + 1)
        uv.data[ii].uv = (tx, ty)
mat = b.data.materials.new("Porcelain")
mat.diffuse_color = (0.54, 0.71, 0.86, 1)
mat.use_nodes = True
bs = mat.node_tree.nodes.get("Principled BSDF")
bs.inputs["Base Color"].default_value = (0.51, 0.68, 0.85, 1)
bs.inputs["Roughness"].default_value = 0.55
me.materials.append(mat)
attr = me.color_attributes.new(name="Region", type="BYTE_COLOR", domain="CORNER")
left = mask * (u > 0)
right = mask * (u < 0)
colors = np.vstack(
    [
        np.column_stack((left, right, 1 - mask, np.ones(len(mask)))),
        [0, 0, 1, 1],
        [0, 0, 1, 1],
    ]
)
attr.data.foreach_set("color", colors[[i.vertex_index for i in me.loops]].astype("f").ravel())
b.ops.object.armature_add(enter_editmode=True)
rig = b.context.object
rig.name = "Armature"
arm = rig.data
arm.edit_bones.remove(arm.edit_bones[0])
prev = None
for name, start, end in [("root", 0, 4), ("spine", 4, 21), ("thorax", 21, 42)]:
    bone = arm.edit_bones.new(name)
    bone.head = (0, 0, start)
    bone.tail = (0, 0, end)
    bone.parent = prev
    prev = bone
b.ops.object.mode_set(mode="OBJECT")
ob.parent = rig
mod = ob.modifiers.new("Frame", "ARMATURE")
mod.object = rig
for name, weights in [
    ("spine", 1 - fade((base[:, 2] - 8) / 12)),
    ("thorax", fade((base[:, 2] - 8) / 12)),
    ("Region_L", colors[:, 0]),
    ("Region_R", colors[:, 1]),
]:
    group = ob.vertex_groups.new(name=name)
    for i, val in enumerate(weights):
        if val > 0:
            group.add([i], float(val), "REPLACE")
rig.select_set(True)
ob.select_set(True)
b.context.view_layer.objects.active = ob
b.ops.export_scene.fbx(
    filepath=str(out / "SK_Torso.fbx"),
    use_selection=True,
    apply_unit_scale=True,
    apply_scale_options="FBX_SCALE_UNITS",
    axis_forward="-Y",
    axis_up="Z",
    use_mesh_modifiers=False,
    add_leaf_bones=False,
    mesh_smooth_type="FACE",
    colors_type="LINEAR",
    bake_anim=False,
)
s.render.engine = "CYCLES"
s.cycles.samples = 6
s.cycles.use_denoising = True
s.render.resolution_x = 760
s.render.resolution_y = 900
s.render.resolution_percentage = 100
s.render.film_transparent = True
s.world = b.data.worlds.new("Studio")
s.world.color = (0.19, 0.25, 0.36)


def aim(obj, p):
    obj.rotation_euler = (Vector(p) - obj.location).to_track_quat("-Z", "Y").to_euler()


for pos, power, radius, col in [
    ((-43, -48, 85), 71000, 52, (0.93, 0.97, 1)),
    ((49, -27, 44), 24000, 42, (0.55, 0.74, 1)),
    ((19, 30, 61), 58000, 39, (0.66, 0.84, 1)),
]:
    b.ops.object.light_add(type="AREA", location=pos)
    o = b.context.object
    o.data.energy = power
    o.data.shape = "DISK"
    o.data.size = radius
    o.data.color = col
    aim(o, (0, 0, 25))
b.ops.object.camera_add(location=(86, -115, 56))
cam = b.context.object
cam.data.lens = 78
aim(cam, (0, -2.7, 23.7))
s.camera = cam
b.ops.object.select_all(action="DESELECT")
ob.select_set(True)
b.context.view_layer.objects.active = ob
s.render.filepath = "//Torso.png"
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGBA"
s.render.use_overwrite = True
b.context.preferences.filepaths.save_version = 0
b.ops.wm.save_as_mainfile(filepath=str(out / "Torso.blend"))
for n in profiles:
    for k in list(me.shape_keys.key_blocks)[1:]:
        k.value = float(n == k.name)
    s.render.filepath = str(root / "Saved" / (n + ".png"))
    b.ops.render.render(write_still=True)

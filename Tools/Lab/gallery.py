"""Afterform movement gallery. Flat playing area is unobstructed; scenery stays outside its bounds."""

from pathlib import Path
import math, random, json, sys
import bpy as b
from mathutils import Vector, Matrix, Euler
from math import sin, cos, pi

P = Path(__file__).resolve().parents[2] / "SourceArt/Hall"
P.mkdir(exist_ok=True)
b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.unit_settings.system = "METRIC"
s.unit_settings.scale_length = 0.01
rng = random.Random(741)
# Linear-light diffuse values or texture key, roughness, metallic and emission.
M = {
    "Floor": ("Floor", 0.53, 0, 0),
    "Track": ("Track", 0.67, 0, 0),
    "Oak": ("Oak", 0.41, 0, 0),
    "Plaster": ("Plaster", 0.69, 0, 0),
    "Ink": ((0.021, 0.031, 0.042), 0.38, 0.26, 0),
    "Steel": ((0.12, 0.148, 0.166), 0.325, 0.64, 0),
    "Shell": ((0.61, 0.64, 0.65), 0.56, 0.04, 0),
    "Ice": ((0.69, 0.784, 0.765), 0.55, 0.03, 0),
    "Band": ((0.12, 0.51, 0.493), 0.46, 0.08, 0),
    "Copper": ((0.9, 0.298, 0.092), 0.57, 0.05, 0),
    "Glow": ((1, 0.89, 0.73), 0.3, 0, 3.8),
    "Signal": ((0.25, 0.84, 0.83), 0.2, 0, 1.35),
    "Blue": ((0.048, 0.163, 0.196), 0.58, 0.04, 0),
    "Green": ((0.038, 0.144, 0.082), 0.52, 0, 0),
    "Lime": ((0.094, 0.235, 0.093), 0.65, 0, 0),
    "Hide": ((0.087, 0.092, 0.093), 0.71, 0.06, 0),
    "Dusk": ((0.038, 0.05, 0.057), 0.63, 0, 0),
}
(P / "surfaces.json").write_text(json.dumps(M))
V = []
F = []
I = []
UV = []
smooth = []


def poly(points, material, uv=None, soft=False):
    start = len(V)
    V.extend(points)
    F.append(tuple(range(start, start + len(points))))
    I.append(list(M).index(material))
    smooth.append(soft)
    if uv is None:
        d = 250 if material == "Oak" else (158 if material == "Track" else 510)
        axis = (Vector(points[1]) - Vector(points[0])).cross(Vector(points[2]) - Vector(points[0]))
        k = max(range(3), key=lambda j: abs(axis[j]))
        a, c = [(1, 2), (0, 2), (0, 1)][k]
        uv = [(p[a] / d, p[c] / d) for p in points]
    UV.extend(uv)


def box(c, size, mat, rotate=0, rx=0):
    x, y, z = c
    w, l, h = [v / 2 for v in size]
    T = Euler((rx, 0, rotate)).to_matrix()
    verts = [
        tuple(T @ Vector(v) + Vector(c))
        for v in [
            (-w, -l, -h),
            (w, -l, -h),
            (w, l, -h),
            (-w, l, -h),
            (-w, -l, h),
            (w, -l, h),
            (w, l, h),
            (-w, l, h),
        ]
    ]
    for tri in [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]:
        poly([verts[j] for j in tri], mat)


def bar(a, z, r, m, n=10, r2=None):
    d = Vector(z) - Vector(a)
    k = d.normalized()
    p = k.orthogonal().normalized()
    q = k.cross(p)
    A = []
    B = []
    for i in range(n):
        u = 2 * pi * i / n
        v = p * cos(u) + q * sin(u)
        A.append(tuple(Vector(a) + v * r))
        B.append(tuple(Vector(z) + v * (r if r2 is None else r2)))
    for i in range(n):
        poly([A[i - 1], A[i], B[i], B[i - 1]], m)
    poly(A[::-1], m)
    poly(B, m)


def arc(r, width, angle, span, mat, z=0.25, ctr=(0, 0)):
    def p(i, r):
        return (ctr[0] + cos(i) * r, ctr[1] + sin(i) * r, z)

    n = max(4, math.ceil(r * span / 8))
    for k in range(n):
        a = angle + k * span / n
        z2 = a + span / n
        poly([p(a, r), p(a, r + width), p(z2, r + width), p(z2, r)], mat)


def typeface(text, position, normal, size, mat):
    f = b.data.curves.new("Mark", "FONT")
    f.body = text
    f.align_x = "CENTER"
    f.align_y = "CENTER"
    f.extrude = 0.12
    f.size = size
    f.space_character = 1.15
    f.resolution_u = 4
    f.font = b.data.fonts.load("/usr/share/fonts/liberation/LiberationSans-Bold.ttf")
    o = b.data.objects.new("Mark", f)
    s.collection.objects.link(o)
    if normal[2] == 0:
        T = Matrix((Vector((0, 0, 1)).cross(Vector(normal)), Vector((0, 0, 1)), Vector(normal))).transposed()
    else:
        T = Matrix.Rotation(-pi / 2, 3, "Z")
    b.context.view_layer.update()
    mesh = b.data.meshes.new_from_object(o.evaluated_get(b.context.evaluated_depsgraph_get()))
    vv = [tuple(Vector(position) + T @ v.co) for v in mesh.vertices]
    for f in mesh.polygons:
        poly([vv[i] for i in f.vertices], mat)
    b.data.objects.remove(o, do_unlink=True)


def planter(x, y, h):
    bar((x, y, 1), (x, y, 44), 20, "Plaster", 20, 24)
    bar((x, y, 44), (x, y, 46), 22, "Dusk", 18)
    for i in range(32):
        a = i * 2.39
        r = rng.uniform(13, 54)
        height = h * rng.uniform(0.52, 1.17)
        w = rng.uniform(4.5, 9.3)
        t = Vector((cos(a), sin(a), 0))
        side = Vector((-sin(a), cos(a), 0))
        p = Vector((x, y, 44)) + t * rng.random() * 11
        color = rng.choice(["Green", "Green", "Lime"])
        v = p + t * r * 0.24 + Vector((0, 0, height * 0.4))
        tip = p + t * r + Vector((0, 0, height * 0.84))
        mid = p + t * r * 0.44 + Vector((0, 0, height * 0.8))
        bar(p, v, 1.13, "Green", 5, 0.71)
        for d in [1, -1]:
            points = [v, mid + d * side * w, tip, mid + Vector((0, 0, 7))]
            poly(points, color)
            poly(points[::-1], color)


box((0, 0, -13), (5600, 3100, 25.6), "Floor")
box((0, 0, -1.5), (4770, 1110, 3), "Track")
for j in [-1, 1]:
    # parallel sprint lanes and continuous route markings
    for y in [160, 355, 548]:
        box((0, j * y, 0.06), (4700, 2.4, 0.11), "Ice")
    box((0, j * 565, 0.12), (4750, 6, 0.22), "Band")
    for x in range(-2200, 2201, 100):
        box((x, j * 173, 0.16), (2.6, 16 if x % 500 else 24, 0.10), "Band" if x % 500 else "Copper")
        if x % 500 == 0:
            typeface(str(abs(x) // 100).zfill(2), (x + 18, j * 203, 0.32), (0, 0, 1), 20, "Ice")
    for x in range(-2210, 2211, 340):
        for k in [-1, 1]:
            box((x, j * 435 + 10 * k, 0.2), (3, 26, 0.1), "Ice", k * j * 0.6)
    for x in [-1990, 1990]:
        box((x, j * 319, 0.2), (7, 448, 0.11), "Ice")
    for i in range(4):
        box((j * (1950 - i * 35), 0, 0.19), (3, 296, 0.1), "Band")
    for x in range(-2200, 2201, 300):
        box((x, 850 * j, -0.08), (1.05, 556, 0.12), "Steel")
for j in range(4):
    arc(113, 1.3, pi * j * 0.5 + 0.036, pi / 2 - 0.072, "Ice")
    arc(119, 0.9, pi * j * 0.5 + 0.3, 0.95, "Band")
for j in range(60):
    a = j * pi / 30
    box(
        (125 * cos(a), 125 * sin(a), 0.24),
        (8 if j % 5 == 0 else 3.5, 1.2, 0.09),
        "Copper" if j % 5 == 0 else "Ice",
        a,
    )
# Frosted structural plinths, glazing ribs, end walls of oak fins over recessed black felt.
for side in [-1, 1]:
    box((0, side * 1290, 41), (4930, 35, 82), "Plaster")
    box((0, side * 1276, 83), (4930, 36, 6), "Oak")
    for x in range(-2400, 2401, 200):
        box((x, side * 1297, 329), (6.3, 19, 486), "Steel")
        if x % 600 == 0:
            box((x, side * 1248, 312), (38, 58, 624), "Plaster")
            box((x, side * 1217, 334), (8, 6, 522), "Ink")
            box((x, side * 1213, 313), (3, 3, 312), "Glow")
    for z in [310, 485, 560]:
        box((0, side * 1296, z), (4850, 12, 6), "Ink")
    box((0, side * 1280, 603), (4880, 108, 76), "Shell")
    # Closed, shorter wood-and-graphic backdrop on each end.
    box((side * 2470, 0, 310), (70, 2580, 620), "Plaster")
    box((side * 2431, 0, 246), (12, 2380, 488), "Ink")
    box((side * 2421, 0, 230), (15, 967, 436), "Dusk")
    for y in range(-1180, 1181, 17):
        if abs(y) < 456:
            continue
        box((side * 2402, y, 250), (32, 12.6, 447), "Oak")
        box((side * 2383, y, 250), (6, 3, 447), "Oak")
    for j in [-1, 1]:
        box((side * 2395, j * 449, 247), (12, 5, 460), "Glow")
    typeface("AFTERFORM", (side * 2400, 0, 224), (-side, 0, 0), 106, "Ice")
    typeface("M O T I O N     /     S T U D I O", (side * 2398, 0, 143), (-side, 0, 0), 25, "Signal")
    for i in range(3):
        box((side * 2396, (i - 1) * 32, 335), (9, 16, 76 + 18 * i), "Signal", 0, -0.34 * side)
    for y in range(-1040, 1050, 160):
        box((side * 2410, y, 532), (24, 128, 5), "Glow")
    box((side * 2406, 0, 30), (20, 2380, 28), "Steel")
    for x in [-1680, -480, 600, 1780]:
        for j in [-1, 1]:
            box((x + j * 91, side * 1124, 22), (8, 50, 44), "Ink")
        box((x, side * 1124, 43), (262, 50, 7), "Oak")
        box((x, side * 1123, 48), (254, 45, 5), "Hide")
    for x in [-2050, -1145, -168, 1000, 2160]:
        planter(x, side * 1142, rng.uniform(101, 179))
    for j in [-1, 1]:
        # slat divider walls and foam rollers off the playable surface
        for i in range(7):
            x = j * (1320 + 14 * i)
            bar((x, side * 1060, 0), (x, side * 1060, 82 + 5 * (i % 3)), 6.2, "Blue" if i % 2 else "Hide", 12)
        box((j * 1360, side * 1060, 5), (132, 28, 10), "Oak")
        for i in range(3):
            yy = side * (690 + i * 148)
            box((j * 2230, yy, 31), (104, 104, 62), "Oak")
            box((j * 2230, yy, 63), (104, 104, 7), "Hide")
            typeface(str(i + 1).zfill(2), (j * 2176, yy, 32), (-j, 0, 0), 32, "Ink")
# Glass canopy with clerestories. No invisible horizontal plane blocking the sunlight.
for x in range(-2400, 2401, 400):
    box((x, 0, 610), (21, 2620, 46), "Shell")
    box((x, 0, 584), (31, 2610, 8), "Steel")
    for j in [-1, 1]:
        box((x, j * 625, 576), (10, 652, 8), "Glow")
for y in [-1080, -689, 689, 1080]:
    box((0, y, 641), (4900, 330, 26), "Shell")
    box((0, y, 569), (4900, 16, 20), "Ink")
    box((0, y, 555), (4900, 9, 10), "Glow")


# Studio fixtures and facing windows are separate from the sky to keep the latter shadow-free.
def export(label, verts, faces, uvs, materials, ids):
    m = b.data.meshes.new(label)
    m.from_pydata(verts, [], faces)
    m.update()
    obj = b.data.objects.new(label, m)
    s.collection.objects.link(obj)
    for n in materials:
        m.materials.append(b.data.materials.new(n))
    for f, idx in zip(m.polygons, ids):
        f.material_index = idx
    lay = m.uv_layers.new(name="SurfaceUV")
    lay.data.foreach_set("uv", [v for p in uvs for v in p])
    m.validate()
    b.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    b.context.view_layer.objects.active = obj
    b.ops.export_scene.fbx(
        filepath=str(P / (label + ".fbx")),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        apply_unit_scale=True,
        use_mesh_modifiers=True,
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_triangles=True,
        bake_anim=False,
        path_mode="STRIP",
    )
    print(label, len(m.vertices), len(m.polygons))


export("SM_Gallery", V, F, UV, M, I)
V = []
F = []
UV = []
for i in range(128):
    for j in range(16):
        k = len(V)
        F.append((k, k + 1, k + 2, k + 3))
        for a, t in [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]:
            u = a / 128
            v = t / 16
            phi = (v - 0.5) * pi * 0.965
            theta = u * 2 * pi
            V.append((12000 * cos(theta) * cos(phi), 12000 * sin(theta) * cos(phi), 130 + 12000 * sin(phi)))
            UV.append((u, 0.5 + (v - 0.5) * 0.965))
export("SM_Vista", V, F, UV, ["Outside"], [0] * len(F))

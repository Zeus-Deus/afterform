"""Build UE-sized daylight mat, portrait cyclorama, pool apron and swimming lanes."""

from pathlib import Path
import bpy as b, math, json, random
from math import cos, sin, pi, atan2
from mathutils import Vector

D = Path(__file__).resolve().parents[2] / "SourceArt/Stage"
D.mkdir(exist_ok=True, parents=True)
# Albedo in linear RGB, roughness, metallic, emission; map-based surfaces use a texture family.
M = {
    "Canvas": ["Canvas", 0.51, 0, 0],
    "Terrazzo": ["Terrazzo", 0.39, 0, 0],
    "Water": ["Water", 0.09, 0, 0.19],
    "WallGym": ["WallGym", 0, 0, 3.2],
    "WallDeck": ["WallDeck", 0, 0, 3.2],
    "Cove": [(0.053, 0.066, 0.081), 0.72, 0, 0.03],
    "Porcelain": [(0.65, 0.71, 0.72), 0.34, 0.04, 0],
    "Lane": [(0.94, 0.39, 0.066), 0.45, 0.02, 0],
    "Safety": [(0.72, 0.037, 0.023), 0.4, 0.04, 0],
    "Navy": [(0.011, 0.052, 0.11), 0.22, 0.13, 0],
    "Joint": [(0.065, 0.070, 0.075), 0.57, 0.12, 0],
    "Inox": [(0.62, 0.65, 0.66), 0.22, 0.92, 0],
    "Tile": [(0.32, 0.52, 0.62), 0.17, 0.23, 0],
}
(D / "surfaces.json").write_text(json.dumps(M))
rng = random.Random(31416)


def reset():
    global V, F, UV, ids, slots, soft
    b.ops.wm.read_factory_settings(use_empty=True)
    s = b.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 0.01
    V = []
    F = []
    UV = []
    ids = []
    slots = []
    soft = []


def poly(points, mat, uv=None, smooth=False):
    if mat not in slots:
        slots.append(mat)
    if uv is None:
        scale = {"Canvas": 230, "Water": 425, "Terrazzo": 240}.get(mat, 160)
        n = (Vector(points[1]) - Vector(points[0])).cross(Vector(points[2]) - Vector(points[0]))
        k = max(range(3), key=lambda j: abs(n[j]))
        a, c = [(1, 2), (0, 2), (0, 1)][k]
        uv = [(v[a] / scale, v[c] / scale) for v in points]
    F.append(tuple(range(len(V), len(V) + len(points))))
    V.extend(points)
    UV.extend(uv)
    ids.append(slots.index(mat))
    soft.append(smooth)


def box(c, size, mat):
    x, y, z = c
    w, l, h = [v / 2 for v in size]
    verts = [
        (x + i * w, y + j * l, z + k * h) for k in (-1, 1) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ]
    for t in [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]:
        poly([verts[j] for j in t], mat)


def tube(a, b, r, mat, n=12):
    A = Vector(a)
    B = Vector(b)
    d = (B - A).normalized()
    i = d.orthogonal().normalized()
    j = d.cross(i)
    pts = [(i * cos(2 * pi * q / n) + j * sin(2 * pi * q / n)) * r for q in range(n)]
    t = [tuple(A + p) for p in pts]
    s = [tuple(B + p) for p in pts]
    for q in range(n):
        poly([t[q - 1], t[q], s[q], s[q - 1]], mat, smooth=True)
    poly(t[::-1], mat)
    poly(s, mat)


def ring(r, w, mat, ctr=(0, 0), z=0.11):
    def p(i, r):
        return (ctr[0] + r * cos(i * pi / 128), ctr[1] + r * sin(i * pi / 128), z)

    for i in range(256):
        poly([p(i, r), p(i, r + w), p(i + 1, r + w), p(i + 1, r)], mat)


def shell(mat, r, h):
    # Approximate parallax cylinder smoothly connected to a domed upper room.
    # Blender FBX +Y is -Y in our game. Preserve the panorama's horizontal handedness.
    profile = [(r, -45), (r, -2)] + [(r, z) for z in range(0, 841, 50)]
    profile.extend((r * cos(k * pi / 52), 850 + r * 0.38 * sin(k * pi / 52)) for k in range(1, 27))
    profile[-1] = (0.1, profile[-1][1])
    for k in range(192):
        for j in range(len(profile) - 1):
            p = []
            uv = []
            for i, t in [(k, j), (k, j + 1), (k + 1, j + 1), (k + 1, j)]:
                radius, z = profile[t]
                alpha = (i / 192 - 0.5) * pi * 2
                v = 0.5 - atan2(z - h, radius) / pi
                p.append((radius * cos(alpha), radius * sin(alpha), z))
                uv.append((i / 192, 1 - min(0.998, max(0.002, (v - 0.125) * 2))))
            poly(p, mat, uv)


def export(name):
    m = b.data.meshes.new(name)
    m.from_pydata(V, [], F)
    m.update()
    obj = b.data.objects.new(name, m)
    b.context.scene.collection.objects.link(obj)
    for n in slots:
        m.materials.append(b.data.materials.new(n))
    for f, k, s in zip(m.polygons, ids, soft):
        f.material_index = k
        f.use_smooth = s
    lay = m.uv_layers.new(name="SurfaceUV")
    lay.data.foreach_set("uv", [v for p in UV for v in p])
    m.validate()
    b.context.view_layer.objects.active = obj
    obj.select_set(True)
    # Weld matching vertices; use flat material transitions while smoothing the cove.
    b.ops.object.mode_set(mode="EDIT")
    b.ops.mesh.select_all(action="SELECT")
    b.ops.mesh.remove_doubles(threshold=0.00005)
    b.ops.object.mode_set(mode="OBJECT")
    b.ops.export_scene.fbx(
        filepath=str(D / (name + ".fbx")),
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
    print(name, len(m.vertices), len(m.polygons))


reset()
shell("WallGym", 1740, 197)
box((0, 0, -5), (3500, 3500, 10), "Canvas")
for cx in [-1280, 0, 1280]:
    ring(108, 4, "Lane", (cx, 0))
    ring(475, 74, "Lane", (cx, 0))
    ring(470, 3, "Porcelain", (cx, 0))
    ring(548, 5, "Navy", (cx, 0), 0.16)
    for sign in (-1, 1):
        box((cx, sign * 60, 0.12), (45, 5, 0.04), "Porcelain" if sign == 1 else "Safety")
export("SM_Gym")
reset()
shell("WallDeck", 2010, 337)
box((738, 0, -9), (2124, 4170, 18), "Terrazzo")
box((-1830, 0, -10), (460, 4120, 20), "Terrazzo")
box((-962, 0, -14), (1301, 4120, 4), "Water")
for side in [-1, 1]:
    box((-962, side * 1523, -2), (1300, 83, 4), "Terrazzo")
for k in range(-65, 66):
    box((-323.1, 30 * k, -1.16), (26, 29.8, 2.4), "Porcelain")
    for t in range(6):
        box((-302.1 + t * 2.2, 30 * k, 0.095), (1.32, 29.8, 0.14), "Inox" if t % 2 else "Joint")
    box((-343, 30 * k, -7.2), (15, 29.67, 14), "Navy")
    if k % 10 == 0:
        box((-277, 30 * k, 0.109), (15, 54, 0.11), "Navy")
for col in range(5):
    x = -531 - col * 225
    for k in range(-72, 72):
        y = k * 20.8
        z = -11.4 + 0.42 * sin(k * 0.24 + 0.9 * col)
        tube(
            (x, y, z),
            (x, y + 20.69, z),
            4.8,
            ("Safety" if k % 10 < 2 else "Porcelain") if col % 2 else ("Navy" if k % 10 < 3 else "Lane"),
            8,
        )
    for sign in [-1, 1]:
        y = sign * 1488
        box((x, y, 19), (53, 76, 45), "Inox")
        box((x, y, 44), (58, 81, 5.3), "Porcelain")
        box((x, y, 47), (54, 77, 2), "Navy")
for y in [-928, 862]:
    for yy in (y - 27, y + 27):
        points = (
            [(-272, yy, 0.3), (-272, yy, 47)]
            + [(-317 + 45 * cos(t * pi / 24), yy, 47 + 45 * sin(t * pi / 24)) for t in range(1, 25)]
            + [(-362, yy, -12)]
        )
        for a, bp in zip(points, points[1:]):
            tube(a, bp, 2.54, "Inox", 12)
        tube((-272, yy, 0.18), (-272, yy, 3.2), 7.4, "Inox")
    tube((-362, y - 27, 3), (-362, y + 27, 3), 2.6, "Inox")
export("SM_Deck")
reset()
profile = (
    [(0.12, 0), (350, 0), (1040, 0)]
    + [(1040 + 340 * sin(k * pi / 84), 340 - 340 * cos(k * pi / 84)) for k in range(1, 43)]
    + [(1380, 1760), (1, 1770)]
)
for k in range(128):
    for j in range(len(profile) - 1):

        def pt(i, j):
            r, z = profile[j]
            return (r * cos(i * pi / 64), r * sin(i * pi / 64), z)

        poly([pt(k, j), pt(k, j + 1), pt(k + 1, j + 1), pt(k + 1, j)], "Cove", smooth=True)
export("SM_Cove")

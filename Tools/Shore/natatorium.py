"""Waterline • a daylight pool hall. Mesh coordinates in cm. Run with Blender in factory mode."""

from pathlib import Path
import bpy as b
from math import sin, cos, pi
from mathutils import Vector

D = Path(__file__).resolve().parents[2] / "SourceArt/Shore"
D.mkdir(exist_ok=True, parents=True)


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
        scale = {"Deck": 240, "Glaze": 120, "Ash": 340, "Oak": 240}.get(mat, 160)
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


# Building origin is the top edge of the shallow stairs. Water is -8 cm.
# Camera and actors can see the real underwater faces through the top surface.
def span(x1, x2, y1, y2, z1, z2, m):
    box(((x1 + x2) / 2, (y1 + y2) / 2, (z1 + z2) / 2), (x2 - x1, y2 - y1, z2 - z1), m)


span(0, 1040, -1230, 1230, -21, 0, "Deck")
span(-2950, -2500, -1230, 1230, -21, 0, "Deck")
for side in [-1, 1]:
    box((-1250, side * 1005, -10), (2500, 450, 20), "Deck")
    box((-1250, side * 786, -88), (2500, 12, 175), "Glaze")
    box((-1250, side * 797, 0.1), (2500, 32, 0.2), "Porcelain")
    box((-1250, side * 825, 0.02), (2500, 22, 0.12), "Charcoal")
    for i in range(7):
        box((-1250, side * (817 + i * 2.7), 0.12), (2500, 1.58, 0.22), "Chrome")
span(-2500, 0, -780, 780, -179, -171, "Glaze")
span(-2510, -2500, -780, 780, -171, -0.1, "Glaze")
span(0, 10, -780, 780, -171, -0.1, "Glaze")
# A co-planar top deck would flicker; the beveled nosings sit above the mosaic.
for row in range(1, 9):
    top = -19 * row
    edge = -36 * row
    span(edge, edge + 36, -109, 109, -171, top, "Glaze")
    span(edge - 0.06, edge + 3.1, -109, 109, top - 0.87, top + 0.035, "Abyss")
    span(edge + 4.1, edge + 5.4, -109, 109, top - 0.3, top + 0.034, "Porcelain")
for x in [0, -2500]:
    d = 1 if x == 0 else -1
    box((x + d * 32, 0, 0.03), (22, 1560, 0.09), "Charcoal")
    for i in range(9):
        box((x + d * (22.4 + i * 2.37), 0, 0.14), (1.6, 1560, 0.22), "Porcelain")
    for i in range(-26, 26):
        box((x + d * 10.1, i * 30 + 15, -1.34), (20, 29.88, 2.81), "Porcelain")
    box((x, 0, -2.36), (0.44, 1560, 4.76), "Abyss")
    for k in range(-3, 4):
        if k == 0:
            continue
        box((x + d * 53, k * 222, 0.038), (7, 48, 0.09), "Abyss")
    box((x + d * 56, 108, 0.04), (16, 16, 0.09), "Float")
# Low-profile polished safety rails. Smooth, end-rounded returns.
for side in [-1, 1]:
    y = side * 95
    chain = [(92, y, 0), (92, y, 68)]
    chain += [(72 + 20 * cos(i * pi / 20), y, 68 + 20 * sin(i * pi / 20)) for i in range(1, 11)]
    chain.extend([(0, y, 88), (-305, y, -73)])
    chain.extend([(-305 - 15 * sin(i * pi / 20), y, -88 + 15 * cos(i * pi / 20)) for i in range(1, 11)])
    chain.append((-320, y, -171))
    for a, c in zip(chain, chain[1:]):
        tube(a, c, 2.24, "Chrome", 16)
    for x, z, base in [(92, 68, 0), (-144, 11, -94), (-320, -87, -171)]:
        tube((x, y, base), (x, y, z), 2.24, "Chrome", 16)
        tube((x, y, base), (x, y, base + 1.9), 6.2, "Chrome", 24)
        tube((x, y, base + 2), (x, y, base + 2.55), 3.1, "Charcoal", 20)
    for x in (-1870, -680):
        for sx in (x - 29, x + 29):
            tube((sx, side * 865, 0), (sx, side * 865, 44), 2.4, "Chrome", 14)
            tube((sx, side * 865, 0), (sx, side * 865, 2.5), 6.3, "Chrome", 18)
            for k in range(22):

                def loop(i):
                    return (sx, side * (805 + 60 * cos(i * pi / 22)), 44 + 60 * sin(i * pi / 22))

                tube(loop(k), loop(k + 1), 2.45, "Chrome", 12)
            tube((sx, side * 745, 44), (sx, side * 745, -134), 2.4, "Chrome", 12)
        for z in range(-119, 21, 29):
            box((x, side * 745, z), (60, 14, 2.2), "Chrome")
# Inlaid training lines and end markers on the bed; a clear central stair aisle.
for k in range(-3, 4):
    y = k * 220
    box((-1290, y, -170.87), (2050 if k else 1710, 19, 0.13), "Abyss")
    for x in (-2315, -265) if k else (-2145, -435):
        box((x, y, -170.86), (17, 78, 0.15), "Abyss")
    for x in [-2499.94, -0.06]:
        box((x, y, -83), (0.07, 16, 128), "Abyss")
        box((x, y, -55), (0.09, 64, 16), "Abyss")
    # Numbered starting platforms along the far wall.
    box((-2551, y, 17), (39, 40, 34), "Chrome")
    box((-2538, y, 39), (85, 69, 11), "Porcelain")
    box((-2538, y, 45), (81, 65, 1.45), "Abyss")
    for dx in [-2519, -2516, -2513]:
        box((dx, y, 45.9), (0.9, 64, 0.55), "Porcelain")
    tube((-2490, y - 23, 24), (-2490, y + 23, 24), 1.53, "Chrome")
    for off in [-22, 22]:
        tube((-2510, y + off, 37), (-2490, y + off, 24), 1.62, "Chrome")
for k in [-3, -2, -1, 1, 2, 3]:
    y = (1 if k > 0 else -1) * (abs(k) * 220 - 90)
    for i in range(150):
        x = -2498 + i * 16.64
        z = -7.55 + 0.45 * sin(i * 0.36 + k)
        hue = "Abyss" if abs(k) == 3 else "Pennant" if abs(k) == 2 else "Float"
        if i < 9 or i >= 141:
            hue = "Marker"
        elif i % 12 in [0, 1, 2]:
            hue = "Porcelain"
        tube((x, y, z), (x + 16.58, y, z), 4.42, hue, 10)
        if abs(k) == 1:
            for t in (1, 5, 9, 13):
                tube((x + t, y, z), (x + t + 1.5, y, z), 5.18, hue, 10)
# Suspended backstroke flags, striped by lane.
for x in [-1998, -552]:
    for y in [-876, 876]:
        tube((x, y, 0), (x, y, 236), 2.9, "Chrome")
        tube((x, y, 0), (x, y, 8), 7, "Chrome")
    for k in range(-26, 26):
        y = k * 33.6
        h = 218 + 0.023 * k * k
        tube((x, y, h), (x, y + 33.6, 218 + 0.023 * (k + 1) ** 2), 0.53, "Charcoal", 5)
        mat = ("Float", "Porcelain", "Abyss", "Porcelain")[k % 4]
        verts = [(x, y + 0.4, h), (x, y + 33.15, h), (x + 2.4 * cos(k), y + 17, h - 33)]
        poly(verts, mat)
        poly(verts[::-1], mat)
# Daylight wall on the sun side and a full-height panorama past the starting blocks.
for y in [-1190, 1190]:
    box((-925, y, 23), (3940, 33, 46), "Ash")
    box((-925, y, 622), (3940, 36, 82), "Ash")
    for k in range(26):
        x = -2870 + 155 * k
        box((x, y, 317), (6, 15, 554), "Charcoal")
        if k % 4 == 0:
            box((x, y - 22 * (1 if y > 0 else -1), 326), (27, 38, 652), "Oak")
    for height in (48, 265, 448, 579):
        box((-925, y, height), (3920, 13, 6), "Charcoal")
    if y < 0:
        box((-930, y - 19, 309), (3940, 2, 530), "Ash")
        for x in range(-2820, 1010, 21):
            box((x, y + 9, 312), (11, 6, 523), "Oak")
        box((-810, y + 18, 289), (1755, 6, 118), "Abyss")
        for signx in [-1580, -40]:
            for j in range(3):
                box((signx + j * 17, y + 21.5, 288), (7, 1, 54), "Float")
for x in [-2890, 1010]:
    box((x, 0, 20), (27, 2400, 40), "Ash")
    box((x, 0, 614), (32, 2400, 82), "Ash")
    for y in range(-1170, 1200, 130):
        box((x, y, 311), (18, 6, 550), "Charcoal")
    for z in [46, 259, 440, 575]:
        box((x, 0, z), (18, 2360, 6), "Charcoal")
    if x > 0:
        box((x + 10, 0, 328), (15, 2370, 594), "Ash")
        for y in range(-1170, 1200, 21):
            box((x - 8, y, 312), (14, 10, 530), "Oak")
        for y in [-808, -394, 0, 394, 808]:
            box((x - 14, y, 125), (21, 180, 249), "Charcoal")
            box((x - 26, y, 124), (13, 166, 235), "Abyss")
            box((x - 33, y, 138), (1.3, 1, 203), "Charcoal")
            for yy in (-14, 14):
                tube((x - 36, y + yy, 89), (x - 36, y + yy, 142), 1.55, "Chrome")
# Laminated roof trusses, skylight strips and warm task lighting.
for k in range(14):
    x = -2860 + 297 * k
    box((x, 0, 624), (18, 2385, 85), "Oak")
    box((x, 0, 581), (23, 2385, 5), "Charcoal")
    for y in [-741, -275, 275, 741]:
        for xx in (x + 68, x + 198):
            tube((xx, y, 647), (xx, y, 550), 0.58, "Charcoal", 5)
        box((x + 133, y, 549), (206, 10, 7), "Charcoal")
        box((x + 133, y, 544.85), (201, 8, 1.4), "Day")
for i in range(-29, 30):
    box((-940, 39 * i, 677), (3960, 24, 15), "Oak")
box((-940, 0, 698), (3970, 2420, 18), "Charcoal")
# Deck furnishings and acoustic benches.
for side in (-1, 1):
    y = side * 1090
    for x in [-2390, -1780, -1160, -540, 180, 810]:
        for dx in (-108, 108):
            box((x + dx, y, 18), (9, 50, 36), "Charcoal")
        for i in range(5):
            box((x, y - 22 + 11 * i, 41), (262, 10, 7), "Oak")
        for i in range(4):
            box((x, y + side * 25, 53 + 11 * i), (262, 6, 10), "Oak")
        for i in range(3):
            box((x - 51, y, 47 + 4 * i), (54, 42, 3.8), "Porcelain" if i != 1 else "Float")
        box((x + 41, y, 57), (75, 43, 24), "Abyss")
        for i in [-1, 1]:
            box((x + 41 + i * 18, y, 57), (7, 44, 25), "Charcoal")
export("SM_Natatorium")

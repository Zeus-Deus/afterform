"""Give a made-up character the face shapes of a made-up kit, and check what a player would see.

Needs Blender, but no ICT-FaceKit, no network and no graphics card: both heads are built here from a sheet with a mouth
and two eyes cut into it, and the points of the face are placed by hand. With ICT_FACEKIT set to the kit's folder, the
real kit is also tried on a real head, with the face found by itself (needs uv and a graphics card).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

if "bpy" not in sys.modules and not any("blender" in a.lower() for a in sys.argv[:1]):
    try:
        import bpy  # noqa: F401
    except ImportError:
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env["PATH"] = "/usr/bin:/bin:" + env.get("PATH", "")  # Blender takes its Python from the first one it meets
        with tempfile.TemporaryDirectory(prefix="add-shapes") as tmp:
            done = subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", __file__, "--", tmp],
                                  env=env, capture_output=True, text=True)
        lines = [x for x in done.stdout.splitlines() if x.startswith(("PASS", "SKIP"))]
        assert done.returncode == 0 and lines, done.stdout[-3000:] + done.stderr[-3000:]
        print(*lines, sep="\n")
        raise SystemExit

import contextlib  # noqa: E402
import io  # noqa: E402

import bpy  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(ROOT / "Tools" / "Face"))
import add_shapes as tool  # noqa: E402

TMP = Path(sys.argv[sys.argv.index("--") + 1])
MOUTH, EYE, HIGH = -3.5, 3.5, 1.1


def sheet(step, open_mouth=True):
    """A face as a bent sheet, facing +Z in centimetres: points, faces, and which side of each gap a point is on."""
    xs = np.arange(-round(8 / step), round(8 / step) + 1) * step
    ys = np.unique(np.round(np.r_[np.arange(MOUTH, -18, -step), np.arange(MOUTH, EYE, step), np.arange(EYE, 12, step)], 6))
    index = np.arange(len(xs) * len(ys)).reshape(len(ys), len(xs))
    gx, gy = np.meshgrid(xs, ys)
    lips = np.where(gy >= MOUTH, 1, -1).ravel()
    lids = np.where(gy >= EYE, 1, -1).ravel()
    x, y = gx.ravel().copy(), gy.ravel().copy()
    points, faces, cut = [x, y], [], {}
    count = len(x)
    extra = []  # x, y, how far behind the sheet, lip side, lid side

    def add(px, py, back, lip, lid):
        nonlocal count
        extra.append((px, py, back, lip, lid))
        count += 1
        return count - 1

    gaps = [(MOUTH, -2.2, 2.2, 0)] if open_mouth else []
    for level, a, b, high in gaps + [(EYE, 1.6, 4.4, HIGH), (EYE, -4.4, -1.6, HIGH)]:
        r = int(np.abs(ys - level).argmin())
        c = np.nonzero((xs >= a - 1e-6) & (xs <= b + 1e-6))[0]
        mid = (xs[c[0]] + xs[c[-1]]) / 2
        half = xs[c[-1]] - mid
        lens = lambda v: high * np.clip(1 - ((v - mid) / half) ** 2, 0, None)  # noqa: B023, E731
        fade = np.exp(-np.abs(y - level) / 1.2) * .5 * lens(x)
        move = np.where(gy.ravel() >= level, fade, -fade)
        is_mouth = high == 0
        upper = {k: index[r, k] for k in c}
        lower = {k: index[r, k] if k in (c[0], c[-1]) else add(xs[k], level - .5 * lens(xs[k]), 0, -1 if is_mouth else 1, 1 if is_mouth else -1)
                 for k in c}
        cut[r, tuple(c)] = lower
        y += move
        ends = {}
        for k in range(1, 5):  # the inside
            back, wide = k * .6, k * (.35 if is_mouth else .12)
            row = []
            for old, sign in ((upper, 1), (lower, -1)):
                new = {}
                for q in c:
                    if q in (c[0], c[-1]):
                        if (k, q) not in ends:
                            ends[k, q] = add(xs[q], level, back, 0, 0)
                        new[q] = ends[k, q]
                    else:
                        new[q] = add(xs[q], level + sign * (.5 * lens(xs[q]) + wide * (1 - ((xs[q] - mid) / half) ** 2)), back,
                                     sign if is_mouth else 1, 1 if is_mouth else sign)
                for q, w in zip(c[:-1], c[1:]):
                    f = [old[q], old[w], new[w], new[q]]
                    faces.append(f if sign > 0 else f[::-1])
                row.append(new)
            upper, lower = row
        for q, w in zip(c[:-1], c[1:]):
            faces.append([upper[q], upper[w], lower[w], lower[q]])
    for r in range(len(ys) - 1):
        for q in range(len(xs) - 1):
            top = [index[r + 1, q], index[r + 1, q + 1]]
            for (row, c), lower in cut.items():
                if row == r + 1 and q in c and q + 1 in c:  # below a gap: its lower edge
                    top = [lower[q], lower[q + 1]]
            faces.append([index[r, q], index[r, q + 1], top[1], top[0]])
    e = np.array(extra)
    x, y = np.r_[x, e[:, 0]], np.r_[y, e[:, 1]]
    back = np.r_[np.zeros(len(points[0])), e[:, 2]]
    z = depth(x, y) - back
    clean = [list(dict.fromkeys(f)) for f in faces]
    return np.stack([x, y, z], 1), [f for f in clean if len(f) > 2], np.r_[lips, e[:, 3]], np.r_[lids, e[:, 4]]


def depth(x, y):
    return 10.5 - .055 * x ** 2 - .02 * y ** 2 + 2.2 * np.exp(-(x ** 2 + (y - .3) ** 2) / 1.3)


def ball(x, rings=14):
    """An eyeball behind the opening."""
    t, a = np.meshgrid(np.linspace(0, np.pi, rings), np.linspace(0, 2 * np.pi, 2 * rings, endpoint=False), indexing="ij")
    p = np.stack([np.sin(t) * np.cos(a), np.sin(t) * np.sin(a), np.cos(t)], -1).reshape(-1, 3) * 1.6
    f = [[i * 2 * rings + j, (i + 1) * 2 * rings + j, (i + 1) * 2 * rings + (j + 1) % (2 * rings), i * 2 * rings + (j + 1) % (2 * rings)]
         for i in range(rings - 1) for j in range(2 * rings)]
    return p + [x, EYE, depth(x, EYE) - 1.75], f


def box(y):
    """A row of teeth."""
    p = np.array([(x, y + h, z) for x in np.linspace(-1.5, 1.5, 7) for h in (0, .7) for z in (7.4, 8.2)])
    f = [[4 * i + a, 4 * i + b, 4 * i + 4 + b, 4 * i + 4 + a] for i in range(6) for a, b in ((0, 1), (1, 3), (3, 2), (2, 0))]
    return p, f


def rows(*heights):
    """Boxes on top of each other, as one mesh."""
    p, f = box(0)
    return np.concatenate([p + [0, y, 0] for y in heights]), [[i + k * len(p) for i in q] for k in range(len(heights)) for q in f]


BUMPS = {"brow": (3, 6), "chee": (4.8, 0), "eyeS": (3, 2.4), "eyeW": (3, 4.6), "eyeL": (3, 4.4), "nose": (1, 1), "mout": (2.2, -3.5), "jaw": (0, -7)}


def movement(name, p, lip, lid):
    """What the made-up kit does for a shape."""
    d = np.zeros_like(p)
    side = 1 if name.endswith("Left") else -1 if name.endswith("Right") else 0
    if name in ("jawOpen", "mouthClose"):
        part = np.clip(1 - (p[:, 0] / 2.2) ** 2, 0, 1) * np.clip((p[:, 1] + 13) / 4, 0, 1) * (lip == -1)
        d[:, 1], d[:, 2] = -3.2 * part, -.8 * part
        if name == "mouthClose":  # like the real kit's, it squeezes the lips from the sides
            d = -d
            d[:, 0] = -.4 * p[:, 0] * np.exp(-((p[:, 1] - MOUTH) / 1.2) ** 2 - (p[:, 0] / 3) ** 4)
        return d
    if name.startswith("eyeBlink"):
        open_ = HIGH * np.clip(1 - ((p[:, 0] - 3 * side) / 1.4) ** 2, 0, None)
        above = np.clip(p[:, 1] - EYE - .5 * open_, 0, None)
        d[:, 1] = -open_ * np.exp(-(above / .9) ** 2) * (lid == 1) * (p[:, 1] < 7)
        return d
    x, y = BUMPS.get(name[:4], BUMPS["jaw"])
    middle = side == 0 and name not in ("browInnerUp", "cheekPuff")
    number = tool.NAMES.index(name.replace("Right", "Left"))
    way = np.array([(side or 1) * np.cos(number), np.sin(number), .4]) * .6
    for s in ([0] if middle else [side] if side else [1, -1]):
        turn_ = np.array([s if not side and s else 1, 1, 1])
        d += way * turn_ * np.exp(-((p[:, 0] - x * s) ** 2 + (p[:, 1] - y) ** 2) / 2.2)[:, None]
    return d


PLACES = {8: (0, -9), 17: (-5, 5.6), 19: (-3.6, 6.2), 20: (-2.6, 6.2), 21: (-1.3, 6), 22: (1.3, 6), 23: (2.6, 6.2), 24: (3.6, 6.2), 26: (5, 5.6),
          30: (0, .3), 33: (0, -1.6), 36: (-4.4, 3.5), 37: (-3.5, 4.1), 38: (-2.5, 4.1), 39: (-1.6, 3.5), 40: (-2.5, 2.9), 41: (-3.5, 2.9),
          42: (1.6, 3.5), 43: (2.5, 4.1), 44: (3.5, 4.1), 45: (4.4, 3.5), 46: (3.5, 2.9), 47: (2.5, 2.9), 48: (-2.2, -3.5),
          49: (-1.4, -3), 50: (-.7, -2.8), 51: (0, -2.8), 52: (.7, -2.8), 53: (1.4, -3), 54: (2.2, -3.5), 55: (1.4, -4.1), 56: (.7, -4.3),
          57: (0, -4.3), 58: (-.7, -4.3), 59: (-1.4, -4.1)}


class MadeUpKit:
    """Same shape as tool.Kit, without any data from the real one."""

    def __init__(self, folder=None):
        self.folder = TMP / "kit"
        self.folder.mkdir(exist_ok=True)
        (self.folder / "LICENSE").write_text("Notice of the made-up kit\n")
        skin, faces, lip, lid = sheet(.4)
        parts = [(skin, faces), box(-3.4), rows(-4.6, -5.2), ball(3), ball(-3)]
        start = np.cumsum([0] + [len(p) for p, _ in parts])
        self.rest = np.concatenate([p for p, _ in parts])
        self.tri = np.array([(f[0] + s, f[i - 1] + s, f[i] + s) for (_, fs), s in zip(parts, start) for f in fs for i in range(2, len(f))])
        self.skin = self.tri[(self.tri < start[1]).all(1)]
        gum = start[2] + len(box(0)[0])  # the last box is the tongue
        self.kind = np.where((self.tri[:, 0] >= start[1]) & (self.tri[:, 0] < gum), "M_Teeth", "M_GumsTongue")
        self.PART = {"face": (0, start[1]), "skin": (0, start[1]), "inside": (start[1], start[3]), "Left": (start[3], start[4]),
                     "Right": (start[4], start[5])}
        self.landmarks = np.zeros(68, int)
        for k, at in PLACES.items():
            self.landmarks[k] = np.linalg.norm(skin[:, :2] - at, axis=1).argmin()
        n = np.zeros(len(self.rest))
        self.shapes = {}
        for name in tool.NAMES:
            d = np.zeros_like(self.rest)
            d[:start[1]] = movement(name, skin, lip, lid)
            if name == "jawOpen":
                d[start[2]:start[3]] = (0, -3.2, -.8)
            self.shapes[name] = d
        # People differ in width and length.
        self.people = np.stack([self.rest * k + n[:, None] for k in ((.05, 0, 0), (0, .05, 0), (0, 0, .05))])


def character(open_mouth=True, step=.31, teeth=True, eyes=0.):
    """Another head than the kit's: wider, with a longer chin, in metres, facing -Y, with a skeleton and loose pieces.

    Without teeth its mouth is empty. Eyes says how far the eyeballs are pushed out through the lids.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    shape = lambda p: np.stack([p[:, 0] * 1.12, p[:, 1] * (1.05 - .012 * p[:, 1]), p[:, 2] * .95], 1)  # noqa: E731
    world = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1] + 160], 1) / 100  # noqa: E731
    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    bone = rig.data.edit_bones.new("head")
    bone.head, bone.tail = (0, 0, 1.5), (0, 0, 1.7)
    bpy.ops.object.mode_set(mode="OBJECT")
    skin, faces, _, _ = sheet(step, open_mouth)
    one, two = ball(3), ball(-3)
    pieces = {"Body": (skin, faces), "Eyes": (np.r_[one[0], two[0]], one[1] + [[i + len(one[0]) for i in f] for f in two[1]]),
              "LowerTeeth": box(-4.7), "UpperTeeth": box(-3.4),
              "Eyelashes": lash(3), "Hat": (np.array([(-7, 9, 12), (7, 9, 12), (7, 12, 11), (-7, 12, 11.)]), [[0, 1, 2, 3]])}
    if not teeth:
        del pieces["LowerTeeth"], pieces["UpperTeeth"]
    pieces["Eyes"] = pieces["Eyes"][0] + [0, 0, eyes], pieces["Eyes"][1]
    for name, (p, f) in pieces.items():
        me = bpy.data.meshes.new(name)
        o = bpy.data.objects.new(name, me)
        if name == "Body":  # a turned and scaled object must not turn or scale the shapes
            o.rotation_euler, o.scale = (0, 0, .6), (2, 2, 2)
        bpy.context.collection.objects.link(o)
        o.parent = rig
        bpy.context.view_layer.update()
        back = np.linalg.inv(np.array(o.matrix_world))
        me.from_pydata((world(shape(p)) @ back[:3, :3].T + back[:3, 3]).tolist(), [], f)
        me.materials.append(bpy.data.materials.new(name))
        layer = me.uv_layers.new(name="UV")
        layer.data.foreach_set("uv", np.random.RandomState(1).rand(len(me.loops) * 2).astype("f4"))
        o.vertex_groups.new(name="head").add(list(range(len(p))), 1, "REPLACE")
        o.modifiers.new("Rig", "ARMATURE").object = rig
    body = bpy.data.objects["Body"]
    body.shape_key_add(name="Basis", from_mix=False)
    for name in ("Smirk", "mouthPucker"):
        k = body.shape_key_add(name=name, from_mix=False)
        k.value = 0
        k.data[5].co.z += .001
    kit = MadeUpKit()
    for name, (mine, _) in tool.MARKS.items():
        o = bpy.data.objects.new(tool.MARK + name, None)
        o.location = world(shape(kit.rest[kit.landmarks[mine]][None]))[0]
        bpy.context.collection.objects.link(o)


def lash(x):
    """A strip that stands out from the left upper lid."""
    a = np.linspace(-1.1, 1.1, 9)
    edge = EYE + .5 * HIGH * np.clip(1 - (a / 1.4) ** 2, 0, None) + .03
    root = np.stack([x + a, edge, depth(x + a, edge) + .02], 1)
    return np.r_[root, root + [0, .15, .7]], [[i, i + 1, i + 10, i + 9] for i in range(8)]


def snapshot():
    """Everything about the meshes that must stay as it is."""
    out = {}
    for o in bpy.data.objects:
        if o.type == "MESH":
            me = o.data
            rest = me.shape_keys.reference_key.data if me.shape_keys else me.vertices
            out[o.name] = (np.array([v.co for v in rest]), [tuple(p.vertices) for p in me.polygons],
                           np.array([u.uv for u in me.uv_layers[0].data]), [[(g.group, round(g.weight, 5)) for g in v.groups] for v in me.vertices],
                           [m.name for m in me.materials], [m.type for m in o.modifiers], o.matrix_world.copy())
    return out


def run(*args):
    """Run the tool as from the command line. Gives its exit code and what it said."""
    said = io.StringIO()
    old, sys.argv = sys.argv, ["blender", "--", *map(str, args)]
    code = 0
    try:
        with contextlib.redirect_stdout(said):
            tool.main()
    except SystemExit as stop:
        code = stop.code
    finally:
        sys.argv = old
    return code, said.getvalue()


def moves(o):
    keys = o.data.shape_keys.key_blocks
    m = np.array(o.matrix_world)[:3, :3]
    rest = np.array([v.co for v in keys[0].data]) @ m.T
    return {k.name: (np.array([v.co for v in k.data]) @ m.T - rest) * 100 for k in keys[1:]}  # centimetres


def helpers():
    """The small parts on their own."""
    rng = np.random.RandomState(3)
    p = rng.randn(40, 3)
    r = tool.turn(30, 12)
    s, r2, t = tool.similarity(p, 2.5 * p @ r.T + [1, 2, 3])
    assert abs(s - 2.5) < 1e-9 and np.allclose(r, r2) and np.allclose(t, [1, 2, 3])
    assert np.allclose(tool.Warp(p, p * 1.3 + 1)(p), p * 1.3 + 1)
    # Two strips that touch but are not joined: nothing may spread from one to the other.
    x = np.linspace(0, 5, 26)
    co = np.concatenate([np.stack([x, np.full(26, y), np.zeros(26)], 1) for y in (0, .2, .2, .4)])
    quads = [(a + i, a + i + 1, b + i) for a, b in ((0, 26), (52, 78)) for i in range(25)]
    quads += [(a + i + 1, b + i + 1, b + i) for a, b in ((0, 26), (52, 78)) for i in range(25)]
    e = tool.edges_of(np.array(quads))
    value, trust = np.zeros((104, 1)), np.full(104, 1e-6)
    value[52:], trust[:26], trust[78:] = 1, 1, 1
    out = tool.settle(co, e, value, trust, .5)[:, 0]
    assert out[:52].max() < 1e-3 and out[52:].min() > .99
    assert len(np.unique(tool.components(104, e))) == 2
    c, radii, off = tool.ellipsoid(ball(3)[0])
    assert np.allclose(radii, 1.6, atol=1e-3) and off < 1e-3 and abs(c[0] - 3) < 1e-3


def new_teeth():
    """--teeth: only for an empty mouth, in one mesh with the skin, held by the head, moved by the jaw alone, never seen outside."""
    code, said = run(TMP / "character.blend", "--out", TMP / "own.blend", "--teeth")
    assert code == 0 and "already has teeth" in said, said
    bpy.ops.wm.open_mainfile(filepath=str(TMP / "own.blend"))
    assert not [m for m in bpy.data.materials if m.name.startswith(("Teeth", "Gums"))], "a second set of teeth"

    character(teeth=False)
    source = TMP / "empty.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    original, before = source.read_bytes(), snapshot()
    code, said = run(source, "--out", TMP / "plain.blend", "--report", TMP / "report.json")
    assert code == 0 and "teeth" not in said, said  # nothing is added without being asked for
    for out in ("teeth.blend", "teeth.fbx"):
        code, said = run(source, "--out", TMP / out, "--teeth", "--replace", "--report", TMP / "report.json")
        assert code == 0 and source.read_bytes() == original, said
        measured = json.loads((TMP / "report.json").read_text())["measures"]
        assert measured["teeth through the skin, points"] == 0 and measured["teeth seen between shut lips, square mm"] <= 1, measured
        assert measured["mouth still open with jawOpen and mouthClose"] < .02, measured
        if out.endswith(".blend"):
            bpy.ops.wm.open_mainfile(filepath=str(TMP / out))
        else:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=str(TMP / out))
        assert {o.name for o in bpy.data.objects if o.type == "MESH"} == set(before), "the teeth are not one mesh with the skin"
        body, old = bpy.data.objects["Body"], before["Body"]
        me, count = body.data, len(old[0])
        assert len(me.vertices) > count + 40
        assert [tuple(p.vertices) for p in me.polygons][:len(old[1])] == old[1], "the skin's own points were renumbered"
        assert [m.name for m in me.materials] == ["Body", "Teeth", "Gums", "BackTeeth"]
        white = me.materials[1].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
        assert .3 < min(white[:3]) and max(white[:3]) < .8, "teeth are off-white"
        assert np.allclose([u.uv for u in me.uv_layers[0].data][:len(old[2])], old[2], atol=1e-5) and len(me.uv_layers) == 1
        if out.endswith(".blend"):
            assert np.array_equal(np.array([v.co for v in me.shape_keys.reference_key.data])[:count], old[0]), "the rest shape changed"
        head = body.vertex_groups["head"].index
        assert all([(g.group, round(g.weight, 4)) for g in v.groups] == [(head, 1)] for v in me.vertices[count:])
        d = {k: np.linalg.norm(v[count:], axis=1) for k, v in moves(body).items() if k in tool.NAMES}
        assert set(d) == set(tool.NAMES) and {k for k, v in d.items() if v.max() > 1e-3} == {"jawOpen"}, "teeth follow the jaw alone"
        kind = np.zeros(len(me.vertices), int)
        for p in me.polygons:
            kind[p.vertices] = p.material_index
        down = moves(body)["jawOpen"][count:, 2]
        assert (down[kind[count:] == 2] < -1.5).all(), "the tongue follows"
        assert (np.abs(down) < 1e-3).any() and ((down < -1.5) | (np.abs(down) < 1e-3)).all(), "upper teeth stay, lower ones go"


def pushed_eyes():
    """Eyeballs that already cut through the lids: a blink still covers them, and the rest shape stays as it is."""
    character(eyes=.35)
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "pushed.blend"))
    before = snapshot()
    code, said = run(TMP / "pushed.blend", "--out", TMP / "pushed_out.blend", "--report", TMP / "report.json")
    assert code == 0 and "cuts through its lid in the rest shape" in said, said
    measured = json.loads((TMP / "report.json").read_text())["measures"]
    for side in ("left", "right"):
        assert measured[f"eye still open at full blink, {side}"] < .02, measured
        assert measured[f"dark corners at full blink, square mm, {side}"] < 6, measured
    bpy.ops.wm.open_mainfile(filepath=str(TMP / "pushed_out.blend"))
    after = snapshot()
    assert all(np.array_equal(before[n][0], after[n][0]) for n in before), "the rest shape changed"


def lips_keep_form(body):
    """With mouthClose on an open jaw the lips and their corners are not squeezed or stretched."""
    d = moves(body)
    co = np.array([body.matrix_world @ v.co for v in body.data.vertices]) * 100
    e = np.array([k.vertices for k in body.data.edges])
    mouth = np.array([0, 0, 160 + MOUTH * (1.05 - .012 * MOUTH)])
    near = (np.abs(co[e] - mouth)[..., [0, 2]] < [3.4, .9]).all((1, 2)) & (np.linalg.norm(co[e[:, 0]] - co[e[:, 1]], axis=1) > .05)
    shut = co + d["jawOpen"] + d["mouthClose"]
    ratio = np.linalg.norm(shut[e[near, 0]] - shut[e[near, 1]], axis=1) / np.linalg.norm(co[e[near, 0]] - co[e[near, 1]], axis=1)
    assert near.sum() > 40 and np.quantile(ratio, .02) > .7 and np.quantile(ratio, .98) < 1.5, np.quantile(ratio, [.02, .5, .98])


def main():
    helpers()
    tool.Kit = MadeUpKit
    source = TMP / "character.blend"
    character()
    bpy.ops.wm.save_as_mainfile(filepath=str(source))
    original = source.read_bytes()
    before = snapshot()

    code, said = run(source, "--out", TMP / "out.blend", "--report", TMP / "report.json")
    assert code == 0, said
    assert source.read_bytes() == original, "the input file was changed"
    report = json.loads((TMP / "report.json").read_text())
    assert report["made"] == 50 and report["kept"] == ["mouthPucker"], report
    assert "mouthPucker" in said and "--replace" in said
    assert "made-up kit" in (TMP / "out.LICENSE.txt").read_text()

    bpy.ops.wm.open_mainfile(filepath=str(TMP / "out.blend"))
    after = snapshot()
    assert set(before) == set(after), "extra objects were left behind"
    for name in before:
        for a, b in zip(before[name], after[name]):
            assert np.array_equal(a, b) if isinstance(a, np.ndarray) else a == b, name
    body = bpy.data.objects["Body"]
    names = [k.name for k in body.data.shape_keys.key_blocks]
    assert names[:3] == ["Basis", "Smirk", "mouthPucker"] and set(tool.NAMES) <= set(names)
    assert all(k.value == 0 for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:])
    assert bpy.data.objects["Rig"].data.pose_position == "POSE"

    measured = report["measures"]
    for side in ("left", "right"):
        assert measured[f"eye still open at full blink, {side}"] < .02, measured
    assert 2 < measured["lips apart with jawOpen, cm"] < 4.5, measured
    assert measured["mouth still open with jawOpen and mouthClose"] < .02, measured
    assert measured["movement below the neck"] == 0

    lips_keep_form(body)
    d = moves(body)
    co = np.array([body.matrix_world @ v.co for v in body.data.vertices]) * 100
    size = {k: np.linalg.norm(v, axis=1) for k, v in d.items()}
    for name in tool.NAMES:
        if name == "mouthPucker":
            continue
        assert size[name].max() > .1, name + " does nothing"
        if name.endswith("Left") and name not in ("jawLeft", "mouthLeft"):
            left, right = size[name], size[name[:-4] + "Right"]
            assert abs(left.max() / right.max() - 1) < .1, name
            assert left[co[:, 0] < -1.5].max() < .1 * left.max() and right[co[:, 0] > 1.5].max() < .1 * right.max(), name
    # No point may leave its neighbours behind.
    e = np.array([k.vertices for k in body.data.edges])
    near = np.linalg.norm(co[e[:, 0]] - co[e[:, 1]], axis=1)
    for name, v in d.items():
        assert (np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1) / np.maximum(near, .1)).max() < 9, name

    eyes, lashes = moves(bpy.data.objects["Eyes"]), moves(bpy.data.objects["Eyelashes"])
    assert {"eyeLookOutLeft", "eyeLookInRight", "eyeLookUpLeft"} <= set(eyes) and "jawOpen" not in eyes
    ball_ = np.array([bpy.data.objects["Eyes"].matrix_world @ v.co for v in bpy.data.objects["Eyes"].data.vertices]) * 100
    front = np.where(ball_[:, 0] > 0, -ball_[:, 1], -99).argmax()
    assert eyes["eyeLookOutLeft"][front][0] > .5 and eyes["eyeLookUpLeft"][front][2] > .4, "the eye turns the wrong way"
    # Each lash goes where the lid under its root goes: far in the middle of the eye, hardly at all in the corners.
    strip = bpy.data.objects["Eyelashes"]
    roots = np.array([strip.matrix_world @ v.co for v in strip.data.vertices])[:9] * 100
    blink = lashes["eyeBlinkLeft"][:9]
    under = np.linalg.norm(co[None] - roots[:, None], axis=2)
    lid = np.array([d["eyeBlinkLeft"][np.argsort(u)[:6]][:, 2].min() for u in under])
    assert blink[2:7, 2].max() < -.7 and blink[:, 2].max() < 0, "lashes stay behind"
    assert (blink[:, 2] > lid - .1).all() and "eyeBlinkRight" not in lashes, "lashes leave their lid"
    lower = moves(bpy.data.objects["LowerTeeth"])
    assert lower["jawOpen"][:, 2].max() < -1.5 and np.ptp(np.linalg.norm(lower["jawOpen"], axis=1)) < 1
    for name in ("UpperTeeth", "Hat"):
        keys = bpy.data.objects[name].data.shape_keys
        assert not keys or not any(np.abs(v).max() > 1e-3 for v in moves(bpy.data.objects[name]).values()), name + " moves"

    # The way into a game: write an FBX, read it again.
    code, said = run(source, "--out", TMP / "out.fbx", "--replace", "--report", TMP / "report.json")
    assert code == 0 and json.loads((TMP / "report.json").read_text())["made"] == 51, said
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(TMP / "out.fbx"))
    keys = bpy.data.objects["Body"].data.shape_keys.key_blocks
    assert set(tool.NAMES) | {"Smirk"} <= {k.name for k in keys} and all(k.value == 0 for k in keys[1:])
    assert "jawOpen" in moves(bpy.data.objects["LowerTeeth"])

    code, said = run(TMP / "out.fbx", "--out", TMP / "again.fbx")
    assert code == 2 and "already has all 51" in said, said

    new_teeth()
    pushed_eyes()

    # What cannot work is refused in words.
    code, said = run(source, "--out", source)
    assert code == 2 and source.read_bytes() == original
    code, said = run(TMP / "nothing.fbx", "--out", TMP / "x.fbx")
    assert code == 2 and "no file" in said, said
    character(open_mouth=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "sealed.blend"))
    code, said = run(TMP / "sealed.blend", "--out", TMP / "x.fbx")
    assert code == 2 and "lips are joined" in said and not (TMP / "x.fbx").exists(), said
    character()
    bpy.data.objects.remove(bpy.data.objects["Eyes"])
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "blind.blend"))
    code, said = run(TMP / "blind.blend", "--out", TMP / "x.fbx")
    assert code == 2 and "eyeballs" in said, said
    print("PASS face shapes: carried to another head, eyes shut, lips meet, nothing else changed, new teeth in one mesh, FBX read back, "
          "bad heads refused")


def real(folder):
    """The kit itself on a person made from it, with fewer points than the kit has."""
    import importlib
    import make_head
    importlib.reload(tool)
    make_head.main(folder, str(TMP / "person.fbx"), 7)
    o = bpy.data.objects["Face"]
    o.shape_key_clear()
    bpy.context.view_layer.objects.active = o
    o.modifiers.new("Fewer", "DECIMATE").ratio = .45
    bpy.ops.object.modifier_move_to_index(modifier="Fewer", index=0)
    bpy.ops.object.modifier_apply(modifier="Fewer")
    bpy.ops.wm.save_as_mainfile(filepath=str(TMP / "person.blend"))
    code, said = run(TMP / "person.blend", "--kit", folder, "--out", TMP / "person_face.fbx", "--sheet", TMP / "sheet.png",
                     "--report", TMP / "report.json")
    assert code == 0 and (TMP / "sheet.png").stat().st_size > 100000, said
    m = json.loads((TMP / "report.json").read_text())["measures"]
    assert max(m["eye still open at full blink, left"], m["eye still open at full blink, right"]) < .02, m
    assert m["mouth still open with jawOpen and mouthClose"] < .02 and m["lips apart with jawOpen, cm"] > 1.8, m
    print("PASS face shapes from the real kit, with the face found by itself")


main()
if os.environ.get("ICT_FACEKIT"):
    real(os.environ["ICT_FACEKIT"])
else:
    print("SKIP the real kit: set ICT_FACEKIT to its folder to try it too")

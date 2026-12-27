"""Give a character without face shapes the 51 usual ones (jawOpen, eyeBlinkLeft and so on).

git clone https://github.com/USC-ICT/ICT-FaceKit
blender -b --python-exit-code 1 --python Tools/Face/add_shapes.py -- character.fbx --out character_face.fbx \
    --kit ICT-FaceKit --sheet sheet.png

Reads .blend, .fbx, .glb and .vrm, writes .fbx, .glb or .blend, and never changes the file it reads. With
"blender -b character.blend --python ..." the open file is used. Needs uv (https://docs.astral.sh/uv) to find
the face by itself. If it cannot, run it with --marks marks.blend, put the named points in place in Blender
and run it again on that file.

The shapes come from the ICT Face Model Light (USC, MIT licence). Its notice is saved next to the result.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_head import LOOK, seal, turn, vertices  # noqa: E402

SIDES = (("Left", 1), ("Right", -1))
NAMES = sorted(
    ["jawForward", "jawLeft", "jawOpen", "jawRight", "mouthClose", "mouthFunnel", "mouthLeft", "mouthPucker",
     "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "browInnerUp", "cheekPuff"]
    + [n + s for s, _ in SIDES for n in (
        "browDown", "browOuterUp", "cheekSquint", "eyeBlink", "eyeLookDown", "eyeLookIn", "eyeLookOut", "eyeLookUp",
        "eyeSquint", "eyeWide", "mouthDimple", "mouthFrown", "mouthLowerDown", "mouthPress", "mouthSmile", "mouthStretch",
        "mouthUpperUp", "noseSneer")])
# Points a person can place by hand: the kit's own landmark number, and the one the face finder uses.
MARKS = {
    "EyeOuterLeft": (45, 263), "EyeInnerLeft": (42, 362), "EyeOuterRight": (36, 33), "EyeInnerRight": (39, 133),
    "BrowOuterLeft": (26, 276), "BrowInnerLeft": (22, 285), "BrowOuterRight": (17, 46), "BrowInnerRight": (21, 55),
    "NoseTip": (30, 1), "MouthLeft": (54, 291), "MouthRight": (48, 61), "LipTop": (51, 0), "LipBottom": (57, 17),
    "Chin": (8, 152)}
MARK = "AF_Face_"
# The outline of the face turns with the view, so the finder's points there are no fixed places on the skin.
OUTLINE = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149,
           150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
STILL = re.compile(r"hair|braid|scalp|hat\b|helmet|glass|goggle|mask|earring|horn", re.I)
FOLLOW = re.compile(r"brow(?!n)|(eye|^|[^a-z])lash|beard|moustache|mustache|stubble", re.I)


class Unsuitable(Exception):
    """A reason, in plain words, why this character cannot be done."""


def say(*text):
    print("FACE", *text, flush=True)


# ---------------------------------------------------------------- small geometry helpers


def components(count, edges):
    """Number of the connected piece each vertex belongs to."""
    p = np.arange(count)
    a, b = edges[:, 0], edges[:, 1]
    while len(a):
        x, y = p[a], p[b]
        ok = x != y
        a, b, x, y = a[ok], b[ok], x[ok], y[ok]
        np.minimum.at(p, np.maximum(x, y), np.minimum(x, y))
        while True:
            q = p[p]
            if np.array_equal(p, q):
                break
            p = q
    return p


def edges_of(tris):
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    return np.unique(e, axis=0) if len(e) else e.reshape(0, 2)


def normals(co, tris):
    q = co[tris]
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    out = np.stack([np.bincount(tris.ravel(), np.repeat(n[:, k], 3), len(co)) for k in range(3)], 1)
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-20)[:, None]


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Surface:
    """Triangles that can be asked for the nearest point or the first hit."""

    def __init__(self, co, tris):
        self.co, self.tris = np.asarray(co, "f8"), np.asarray(tris)
        self.tree = BVHTree.FromPolygons(self.co.tolist(), self.tris.tolist()) if len(self.tris) else None

    def weights(self, points, faces):
        a, b, c = (self.co[self.tris[faces, k]] for k in range(3))
        u, v, w = b - a, c - a, points - a
        d00, d01, d11, d20, d21 = ((x * y).sum(1) for x, y in ((u, u), (u, v), (v, v), (w, u), (w, v)))
        d = np.maximum(d00 * d11 - d01 * d01, 1e-24)
        v, w = (d11 * d20 - d01 * d21) / d, (d00 * d21 - d01 * d20) / d
        out = np.clip(np.stack([1 - v - w, v, w], 1), 0, 1)
        return out / out.sum(1)[:, None]

    def nearest(self, points, limit=1e9):
        """Face (or -1), weights of its corners, and distance."""
        face, at, far = np.full(len(points), -1), np.zeros((len(points), 3)), np.full(len(points), np.inf)
        if self.tree:
            for i, p in enumerate(points.tolist()):
                hit = self.tree.find_nearest(p, limit)
                if hit[2] is not None:
                    face[i], at[i], far[i] = hit[2], hit[0], hit[3]
        return face, self.weights(at, face), far

    def cast(self, starts, ways, limit=1e9):
        """Face (or -1) and distance along each ray."""
        face, far = np.full(len(starts), -1), np.full(len(starts), np.inf)
        if self.tree:
            for i, (s, w) in enumerate(zip(np.asarray(starts).tolist(), np.broadcast_to(ways, np.shape(starts)).tolist())):
                hit = self.tree.ray_cast(s, w, limit)
                if hit[2] is not None:
                    face[i], far[i] = hit[2], hit[3]
        return face, far


def similarity(source, target, weight=None):
    """Scale s, turn R and shift t so that s * source @ R.T + t is close to target."""
    w = np.ones(len(source)) if weight is None else weight
    w = w / w.sum()
    a, b = w @ source, w @ target
    x, y = source - a, target - b
    u, d, v = np.linalg.svd((y * w[:, None]).T @ x)
    f = np.diag([1, 1, np.sign(np.linalg.det(u @ v))])
    r = u @ f @ v
    s = (d * np.diag(f)).sum() / (w @ (x * x).sum(1))
    return s, r, b - s * r @ a


class Warp:
    """A smooth bend of space that takes each source point to its target; soft points are only drawn towards it."""

    def __init__(self, source, target, soft=0.):
        self.at = source
        n = len(source)
        k = np.linalg.norm(source[:, None] - source[None], axis=2)
        k[np.diag_indices(n)] -= soft  # this kernel is negative definite, so smoothing is a minus
        p = np.c_[np.ones(n), source]
        big = np.zeros((n + 4, n + 4))
        big[:n, :n], big[:n, n:], big[n:, :n] = k, p, p.T
        self.w = np.linalg.solve(big, np.r_[target - source, np.zeros((4, 3))])

    def __call__(self, points):
        out = np.empty_like(points)
        for i in range(0, len(points), 4000):
            q = points[i:i + 4000]
            k = np.sqrt(np.maximum((q ** 2).sum(1)[:, None] + (self.at ** 2).sum(1)[None] - 2 * q @ self.at.T, 0))
            out[i:i + 4000] = q + k @ self.w[:-4] + np.c_[np.ones(len(q)), q] @ self.w[-4:]
        return out


class Net:
    """Neighbours of each vertex, for spreading values over a surface."""

    def __init__(self, count, edges):
        e = np.concatenate([edges, edges[:, ::-1]])
        order = np.argsort(e[:, 0], kind="stable")
        self.to = e[order, 1]
        self.start = np.searchsorted(e[order, 0], np.arange(count + 1))
        self.count = np.diff(self.start)
        self.most = min(int(self.count.max(initial=1)), 24)
        self.pad = np.repeat(np.arange(count)[:, None], self.most, 1)
        for k in range(self.most):
            ok = self.count > k
            self.pad[ok, k] = self.to[self.start[:-1][ok] + k]

    def mean(self, x):
        return x[self.pad].mean(1)

    def spread(self, values, trust, rounds=300, stay=0.):
        """Keep trusted values and fill the rest in smoothly from them."""
        free = np.nonzero(trust < 1)[0]
        x = values * trust.reshape((-1,) + (1,) * (values.ndim - 1))
        if len(free):
            w = trust[free].reshape((-1,) + (1,) * (values.ndim - 1))
            near = self.pad[free]
            for _ in range(rounds):
                x[free] = w * values[free] + (1 - w) * (1 - stay) * x[near].mean(1)
        return x

    def walk(self, co, seeds, reach=np.inf):
        """Shortest way over the surface from the seeds: distance, and which seed."""
        import heapq
        far, seed = np.full(len(co), np.inf), np.full(len(co), -1)
        heap = []
        for s in seeds:
            far[s], seed[s] = 0, s
            heap.append((0., int(s)))
        heapq.heapify(heap)
        co_, to, start = co.tolist(), self.to.tolist(), self.start.tolist()
        best = far.tolist()
        while heap:
            d, i = heapq.heappop(heap)
            if d > best[i]:
                continue
            x, y, z = co_[i]
            for j in to[start[i]:start[i + 1]]:
                p = co_[j]
                e = d + ((x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2) ** .5
                if e < best[j] and e < reach:
                    best[j] = e
                    seed[j] = seed[i]
                    heapq.heappush(heap, (e, j))
        return np.array(best), seed


# ---------------------------------------------------------------- the character and the kit


class Character:
    """Every visible mesh in its rest shape, in world space, as one list of points and triangles."""

    def __init__(self, objects):
        self.objects, co, tri, part, one = [], [], [], [], []
        count = 0
        for o in objects:
            if o.type != "MESH" or not o.data.polygons:
                continue
            if any(m.type == "MIRROR" and m.show_viewport for m in o.modifiers):
                raise Unsuitable(f'"{o.name}" has an open Mirror modifier, so half of it is missing. Apply it in Blender first.')
            me = o.data
            n = len(me.vertices)
            p = np.empty(n * 3, "f4")
            (me.shape_keys.reference_key.data if me.shape_keys else me.vertices).foreach_get("co", p)
            m = np.array(o.matrix_world)
            p = p.reshape(-1, 3).astype("f8") @ m[:3, :3].T + m[:3, 3]
            me.calc_loop_triangles()
            t = np.empty(len(me.loop_triangles) * 3, "i4")
            me.loop_triangles.foreach_get("vertices", t)
            t = t.reshape(-1, 3)
            if np.linalg.det(m[:3, :3]) < 0:
                t = t[:, ::-1]
            # Game files split a vertex where the texture is cut. Join those again, but only along open edges:
            # closed lips may touch too and must stay apart.
            e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
            key, times = np.unique(e[:, 0].astype("i8") * n + e[:, 1], return_counts=True)
            rim = np.unique(np.r_[key[times == 1] // n, key[times == 1] % n])
            same = np.arange(n)
            if len(rim):
                _, first, back = np.unique(p[rim].astype("f4"), axis=0, return_index=True, return_inverse=True)
                same[rim] = rim[first[back.ravel()]]
            co.append(p), tri.append(t + count), one.append(same + count)
            part.append(np.full(n, len(self.objects)))
            self.objects.append(o)
            count += n
        if not count:
            raise Unsuitable("There is no visible mesh in this file.")
        self.co, self.tri, self.part, self.one = map(np.concatenate, (co, tri, part, one))
        self.first = np.searchsorted(self.part, np.arange(len(self.objects) + 1))
        self.edges = edges_of(self.one[self.tri])
        self.edges = self.edges[self.edges[:, 0] != self.edges[:, 1]]
        self.island = components(count, self.edges)[self.one]

    def slice(self, i):
        return slice(self.first[i], self.first[i + 1])


class Kit:
    """The ICT Face Model: rest shape, movements and differences between people. Y up, facing +Z, in centimetres."""

    PART = {"face": (0, 9409), "skin": (0, 14062), "inside": (14062, 21451), "Left": (21451, 23021), "Right": (23021, 24591)}

    def __init__(self, folder):
        folder = Path(folder)
        self.folder = folder
        folder = folder / "FaceXModel" if (folder / "FaceXModel").is_dir() else folder
        file = folder / "generic_neutral_mesh.obj"
        if not file.exists():
            raise Unsuitable(f"ICT-FaceKit is not in {self.folder}. Get it with\n"
                             "  git clone https://github.com/USC-ICT/ICT-FaceKit\nand pass its folder with --kit.")
        self.rest = vertices(file)
        faces, kind, names, now = [], [], [], 0
        for line in open(file):
            if line.startswith("usemtl"):
                name = line.split()[1]
                if name not in names:
                    names.append(name)
                now = names.index(name)
            elif line.startswith("f "):
                f = [int(p.split("/")[0]) - 1 for p in line.split()[1:]]
                for k in range(2, len(f)):
                    faces.append((f[0], f[k - 1], f[k]))
                    kind.append(now)
        self.tri, kind = np.array(faces), np.array(names)[kind]
        self.kind = kind
        self.landmarks = np.array(json.loads((folder / "vertex_indices.json").read_text())["idx_to_landmark_verts"])
        self.people = np.stack([vertices(p) - self.rest for p in sorted(folder.glob("identity*.obj"))])
        raw = {}
        for p in folder.glob("*.obj"):
            if not re.match("identity|generic|PupilDilate|cheekRaiser", p.stem):
                raw[p.stem.replace("_L", "Left").replace("_R", "Right")] = vertices(p) - self.rest
        for name in ("browInnerUp", "cheekPuff"):
            raw[name] = raw.pop(name + "Left") + raw.pop(name + "Right")
        if sorted(raw) != NAMES:
            raise Unsuitable(f"The kit in {self.folder} is not complete. Get it again.")
        self.shapes = raw
        lashes = np.unique(self.tri[kind == "M_EyeLashes"])
        for side, sign in SIDES:
            raw["eyeBlink" + side] = seal(self.rest, raw["eyeBlink" + side], sign, np.arange(*self.PART["face"]), lashes)
        skin = (self.tri < self.PART["skin"][1]).all(1)
        self.skin = self.tri[skin]


def ellipsoid(points):
    """Centre and radii of the round surface through these points (radii differ on flattened eyes)."""
    low, high = points.min(0), points.max(0)
    c = np.linalg.lstsq(np.c_[2 * points, np.ones(len(points))], (points ** 2).sum(1), rcond=None)[0][:3]
    r = np.sqrt(((points - c) ** 2).sum(1).mean())
    off = np.abs(np.linalg.norm(points - c, axis=1) / r - 1)
    if np.quantile(off, .9) > .06 and np.linalg.norm((high + low) / 2 - c) < .5 * r:
        c, r = (high + low) / 2, (high - low) / 2
        off = np.abs(np.linalg.norm((points - c) / r, axis=1) - 1)
    return c, np.ones(3) * r, float(np.quantile(off, .8))


# ---------------------------------------------------------------- pictures


def show_colour(material):
    """Make the preview draw the image that colours the surface, and not the first one it meets, such as a glow map."""
    tree = material.node_tree
    if not tree:
        return material
    images = [n for n in tree.nodes if n.type == "TEX_IMAGE"]
    for shader in [n for n in tree.nodes if "Base Color" in n.inputs]:
        todo, seen = [shader.inputs["Base Color"]], set()
        while todo:
            for link in todo.pop(0).links:
                node = link.from_node
                if node in images:
                    tree.nodes.active = node
                    return material
                if node.name not in seen:
                    seen.add(node.name)
                    todo += node.inputs
        if not shader.inputs["Base Color"].links:
            material.diffuse_color = shader.inputs["Base Color"].default_value
            for n in images:
                tree.nodes.remove(n)
            return material
    return material


class Studio:
    """Plain copies of the meshes in a scene of their own, so nothing in the user's file changes."""

    def __init__(self, parts):
        """parts: a mesh datablock and its materials' use, with the slice of points it shows."""
        self.scene = bpy.data.scenes.new("AF_View")
        self.scene.render.engine = "BLENDER_WORKBENCH"
        self.scene.view_settings.view_transform = "Standard"
        self.scene.render.image_settings.file_format = "PNG"
        self.scene.render.film_transparent = False
        shading = self.scene.display.shading
        shading.show_specular_highlight = False
        shading.light, shading.show_cavity, shading.show_object_outline = "STUDIO", False, False
        shading.background_type, shading.background_color = "VIEWPORT", (.32, .34, .37)
        self.scene.display.render_aa = "8"
        self.camera = bpy.data.objects.new("AF_View", bpy.data.cameras.new("AF_View"))
        self.camera.data.type = "ORTHO"
        self.scene.collection.objects.link(self.camera)
        self.scene.camera = self.camera
        self.parts = []
        for mesh, where in parts:
            o = bpy.data.objects.new("AF_View", mesh)
            self.scene.collection.objects.link(o)
            self.parts.append((o, where))

    @classmethod
    def of(cls, character):
        parts = []
        for i, o in enumerate(character.objects):
            me = o.data.copy()
            if me.shape_keys:
                t = bpy.data.objects.new("AF_View", me)
                t.shape_key_clear()
                bpy.data.objects.remove(t)
            for k, m in enumerate(me.materials):
                if m:
                    me.materials[k] = show_colour(m.copy())
            parts.append((me, character.slice(i)))
        return cls(parts)

    def brighten(self, file):
        """Set the exposure so that dark skin can be judged too."""
        image = bpy.data.images.load(str(file))
        wide, high = image.size
        x = np.empty(wide * high * 4, "f4")
        image.pixels.foreach_get(x)
        bpy.data.images.remove(image)
        x = x.reshape(high, wide, 4)[int(.3 * high):int(.7 * high), int(.35 * wide):int(.65 * wide), :3]
        light = max(float(np.median(x.mean(2)) ** 2.2), 1e-4)  # file values to light
        self.scene.view_settings.exposure = float(np.clip(np.log2(.2 / light), 0, 4))

    def pose(self, co, tri, one):
        n = normals(co, one[tri])[one]
        for o, where in self.parts:
            me = o.data
            me.vertices.foreach_set("co", co[where].astype("f4").ravel())
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.normals_split_custom_set_from_vertices(n[where].tolist())
            me.update()

    def shoot(self, file, axes, centre, size, pixels=640, colour="TEXTURE", label=None):
        s = self.scene
        s.display.shading.color_type = colour
        s.display.shading.single_color = (.72, .6, .52)
        s.render.resolution_x = s.render.resolution_y = pixels
        s.render.resolution_percentage = 100
        s.render.use_stamp = bool(label)
        if label:
            for k in dir(s.render):
                if k.startswith("use_stamp_") and k != "use_stamp_note":
                    setattr(s.render, k, False)
            s.render.use_stamp_note, s.render.stamp_note_text = True, label
            s.render.stamp_font_size, s.render.stamp_background = pixels // 16, (0, 0, 0, .55)
        m = np.eye(4)
        m[:3, :3] = np.asarray(axes).T
        m[:3, 3] = np.asarray(centre) + np.asarray(axes)[2] * size * 4
        self.camera.matrix_world = Matrix(m.tolist())
        c = self.camera.data
        c.ortho_scale, c.clip_start, c.clip_end = size, size * .01, size * 12
        s.render.filepath = str(file)
        try:
            bpy.ops.render.render(scene=s.name, write_still=True)
        except RuntimeError as error:
            raise Unsuitable(f"Blender could not draw the pictures it needs to find the face ({error}).")
        if not Path(file).exists():
            raise Unsuitable("Blender could not draw the pictures it needs to find the face. That takes a graphics card.")

    def close(self):
        for o, _ in self.parts:
            for m in {m for m in o.data.materials if m}:
                bpy.data.materials.remove(m)
            bpy.data.meshes.remove(o.data)
        bpy.data.cameras.remove(self.camera.data)
        bpy.data.scenes.remove(self.scene)


def finder(folder, model=None):
    """Face points in each picture of a folder, or None where there is no face."""
    script, out = Path(__file__).resolve().with_name("find_face.py"), Path(folder) / "found.json"
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    uv = shutil.which("uv") or next((str(p) for p in (Path.home() / ".local/bin/uv", Path.home() / ".cargo/bin/uv",
                                                      Path.home() / ".local/bin/uv.exe") if p.exists()), None)
    hint = "\nOr place the points of the face by hand: run this again with --marks marks.blend."
    if not uv:
        raise Unsuitable("Finding the face needs uv, a small program that fetches the face finder: https://docs.astral.sh/uv" + hint)
    call = [uv, "run", "-q", "--script", str(script), str(folder), str(out)] + ([str(model)] if model else [])
    done = subprocess.run(call, env=env, capture_output=True, text=True)
    if done.returncode or not out.exists():
        raise Unsuitable("The face finder did not run:\n" + "\n".join(done.stderr.strip().splitlines()[-4:]) + hint)
    found = json.loads(out.read_text())
    out.unlink()
    return {k: v and np.array(v) for k, v in found.items()}


def tilt(axes, yaw, pitch):
    """Move the camera round the head by some degrees."""
    return (turn(yaw, pitch) @ np.eye(3)).T @ axes


def measure(shots, found, surface):
    """Place the finder's points on the surface: the middle of what the views say, and how much they differ."""
    seen = []
    for name, (axes, centre, size) in shots.items():
        q = found.get(name)
        if q is None:
            continue
        u = np.c_[q[:, 0] - .5, .5 - q[:, 1]] * size
        start = centre + u @ axes[:2] + axes[2] * size * 2
        face, far = surface.cast(start, -axes[2])
        p = start - axes[2] * np.where(face < 0, np.nan, far)[:, None]
        seen.append(p)
    if not seen:
        return None, None
    seen = np.stack(seen)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mid = np.nanmedian(seen, 0)
            return mid, np.nanmedian(np.linalg.norm(seen - mid, axis=2), 0)


KIT_AXES = np.eye(3)
FRONT = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])  # Blender: up is Z and a character looks along -Y
LOOKS = [(0, 0), (13, 0), (-13, 0), (0, 9), (0, -9)]
GOOD = np.setdiff1d(np.arange(468), OUTLINE)


def kit_studio(kit):
    """The kit's head with plain colours; its eyes are opened so the iris shows."""
    tint = {"M_Face": (.72, .55, .47), "M_BackHead": (.72, .55, .47), "M_IrisLeft": (.16, .1, .07), "M_IrisRight": (.16, .1, .07)}
    skip = ("M_LacrimalFluid", "M_EyeBlend", "M_EyeOcclusion", "M_EyeLashes")
    keep = ~np.isin(kit.kind, skip)
    for side, _ in SIDES:
        a, b = kit.PART[side]
        c = ellipsoid(kit.rest[a:a + 770])[0]
        m = kit.rest[kit.tri].mean(1) - c
        keep &= ~((kit.kind == "M_Sclera" + side) & (m[:, 2] > 0) & (np.hypot(m[:, 0], m[:, 1]) < .62))
    me = bpy.data.meshes.new("AF_Kit")
    me.from_pydata(kit.rest.tolist(), [], kit.tri[keep].tolist())
    names = sorted(set(kit.kind[keep]))
    for n in names:
        m = bpy.data.materials.new("AF_" + n)
        m.diffuse_color = (*tint.get(n, (.85, .85, .82) if "Sclera" in n else (.6, .5, .45)), 1)
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [names.index(k) for k in kit.kind[keep]])
    s = Studio([(me, slice(None))])
    s.pose(kit.rest, kit.tri, np.arange(len(kit.rest)))
    return s, Surface(kit.rest, kit.tri[keep])


def head_windows(ch):
    """Where a head could be: near bones called head, or somewhere down from the top."""
    usual = np.array([np.ptp(ch.co[ch.slice(i), 2]) > 1e-3 * np.ptp(ch.co[:, 2]) for i in range(len(ch.objects))])
    co = ch.co[usual[ch.part]]
    top, low = co[:, 2].max(), co[:, 2].min()
    tall = top - low
    upper = co[co[:, 2] > top - .12 * tall]
    mid = np.median(upper, 0)
    out = []
    for rig in {m.object for o in ch.objects for m in o.modifiers if m.type == "ARMATURE" and m.object}:
        for b in rig.data.bones:
            if re.search(r"(^|[^a-z])head\d*$", b.name, re.I):
                p = np.array(rig.matrix_world @ b.head_local)
                own = max(top - p[2], .06 * tall)
                out += [(p + [0, 0, .4 * own], own * k) for k in (1.3, 1.9)]
    for k in (.1, .145, .21, .3, .44, .65, 1.1):
        out.append((np.r_[mid[:2], top - tall * k * .48], tall * k))
    return out


def find_head(ch, studio, kit, folder, model):
    """Which way the character looks and where its face is: a rough similarity from world to kit space."""
    ks, ksurf = kit_studio(kit)
    kit_shots = {}
    for i, (yaw, pitch) in enumerate(LOOKS):
        kit_shots[f"kit{i}"] = (tilt(KIT_AXES, yaw, pitch), np.array([0, 0, 5.]), 27.)
        ks.shoot(folder / f"kit{i}.png", *kit_shots[f"kit{i}"], colour="MATERIAL")
    ks.close()
    windows = head_windows(ch)
    turns = {"front": FRONT}
    for name, yaw in (("left", 90), ("right", -90), ("back", 180)):
        turns[name] = tilt(FRONT, yaw, 0)
    flat = np.array([[1., 0, 0], [0, 1, 0], [0, 0, 1]])
    turns["lying"], turns["lying2"] = flat, np.array([[1., 0, 0], [0, -1, 0], [0, 0, -1]])
    shots, kit_marks, best = {}, None, None
    for step in (["front"], ["left", "right", "back"], ["lying", "lying2"]):
        for old in folder.glob("view*.png"):
            old.unlink()
        for t in step:
            for i, (centre, size) in enumerate(windows):
                if t.startswith("lying"):
                    centre, size = ch.co.mean(0), np.ptp(ch.co, axis=0).max() * (.35 + .25 * (i % 4))
                for colour in ("TEXTURE", "SINGLE"):
                    name = f"view-{t}-{i}-{colour}"
                    shots[name] = (turns[t], centre, size)
                    studio.shoot(folder / f"{name}.png", *shots[name], pixels=448, colour=colour)
        found = finder(folder, model)
        if kit_marks is None:
            kit_marks, _ = measure(kit_shots, found, ksurf)
            if kit_marks is None:
                raise Unsuitable("The face finder does not find the face of the kit itself, so it does not work on this computer.")
            for p in folder.glob("kit*.png"):
                p.unlink()
        for name in [n for n in found if n.startswith("view") and found[n] is not None]:
            axes, centre, size = shots[name]
            q = ch.co[ch.tri].mean(1) - centre
            near = (np.abs(q @ axes[:2].T) < size * .6).all(1)
            p, _ = measure({name: shots[name]}, found, Surface(ch.co, ch.tri[near]))
            ok = GOOD[np.isfinite(p[GOOD]).all(1)]
            if len(ok) < 300:
                continue
            w = np.ones(len(ok))
            for _ in range(5):
                s, r, t = similarity(p[ok], kit_marks[ok], w)
                off = np.linalg.norm(s * p[ok] @ r.T + t - kit_marks[ok], axis=1)
                w = 1 / np.maximum(off, .3)
            score = np.median(off)
            straight = (r @ axes[2])[2]
            if straight > .6 and (best is None or score < best[0]):
                best = score, s, r, t, name
        if best and best[0] < 1.1:
            break
    if best is None or best[0] > 1.6:
        raise Unsuitable(
            "No face was found on this character. It needs a face with two eyes, a nose and a mouth, looking forward, with "
            "nothing in front of it.\nIf there is one, place its points by hand: run this again with --marks marks.blend, "
            "open that file, put the named points in place, save, and run this on it.")
    return best, kit_marks


def fine_marks(ch, studio, rough, kit_marks, folder, model):
    """Look again, close by and from the face's own front. Returns world to kit, points in kit space, and their spread."""
    score, s, r, t, name = rough
    for again in range(2):
        for old in folder.glob("*.png"):
            old.unlink()
        shots = {}
        centre = (np.array([0, 0, 5.]) - t) @ r / s
        axes = r  # rows are the face's own axes in world space
        for i, (yaw, pitch) in enumerate(LOOKS):
            for colour in ("TEXTURE", "SINGLE"):
                n = f"near{i}{colour}"
                shots[n] = (tilt(axes, yaw, pitch), centre, 25. / s)
                studio.shoot(folder / f"{n}.png", *shots[n], colour=colour)
        found = finder(folder, model)
        kit_co = s * ch.co @ r.T + t
        near = (np.abs(kit_co[ch.tri].mean(1) - [0, 0, 3]) < [13, 15, 14]).all(1)
        surface = Surface(ch.co, ch.tri[near])
        choice = None
        for colour in ("TEXTURE", "SINGLE", ""):
            p, spread = measure({k: v for k, v in shots.items() if k.endswith(colour)}, found, surface)
            if p is None:
                continue
            ok = GOOD[np.isfinite(p[GOOD]).all(1)]
            if len(ok) < 300:
                continue
            w = np.ones(len(ok))
            for _ in range(8):
                s2, r2, t2 = similarity(p[ok], kit_marks[ok], w)
                off = np.linalg.norm(s2 * p[ok] @ r2.T + t2 - kit_marks[ok], axis=1)
                w = 1 / np.maximum(off, .2)
            score = np.median(off) + np.nanmedian(spread) * s2
            if choice is None or score < choice[0]:
                choice = score, s2, r2, t2, p, spread * s2, colour
        if choice is None:
            raise Unsuitable("Something like a face was seen from afar, but not from close by. It may be too unlike a human face, "
                             "or something may be in front of it.")
        change = np.degrees(np.arccos(np.clip((np.trace(choice[2] @ r.T) - 1) / 2, -1, 1)))
        _, s, r, t, p, spread, colour = choice
        if change < 4:
            break
    return (s, r, t), s * p @ r.T + t, spread, colour


# ---------------------------------------------------------------- lips and lids

UPPER_LIP, LOWER_LIP = [2, 164, 0, 37, 267, 39, 269, 165, 391, 167, 393], [17, 84, 314, 181, 405, 18, 83, 313, 200, 182, 406]
UPPER_LID = {"Right": [221, 222, 223, 224, 225], "Left": [441, 442, 443, 444, 445]}
LOWER_LID = {"Right": [228, 229, 230, 231, 232], "Left": [448, 449, 450, 451, 452]}
CORNERS = {"Right": (133, 33), "Left": (362, 263)}  # inner, outer
AWAY = np.array([0., 0, -1])


class Skin:
    """The face's own surface in kit space, with its upper and lower lip and lids told apart.

    Lips may touch at rest. Which one a point belongs to is decided by the shortest way over the surface, which cannot
    jump across the gap.
    """

    def __init__(self, co, tri, marks):
        self.co, self.tri, self.marks = co, tri, marks
        self.net = Net(len(co), edges_of(tri))
        self.normal = normals(co, tri)
        self.all = Surface(co, tri)
        self.lip = self.split(UPPER_LIP, LOWER_LIP)
        self.lid = {s: self.split(UPPER_LID[s], LOWER_LID[s]) for s in UPPER_LID}

    def split(self, upper, lower):
        """1 for points nearer to the upper seeds, -1 for the lower ones."""
        far = []
        for seeds in (upper, lower):
            p = self.marks[seeds]
            face, w, _ = self.all.nearest(p[np.isfinite(p).all(1)])
            far.append(self.net.walk(self.co, np.unique(self.tri[face, w.argmax(1)]), 9.)[0])
        far = np.nan_to_num(np.stack(far), posinf=99.)
        return np.where(far[0] <= far[1], 1, -1)

    def front(self, x, y, surface=None):
        """First face seen from the front at these places, and its depth."""
        start = np.stack([x, y, np.full(len(x), 40.)], 1)
        face, far = (surface or self.all).cast(start, AWAY)
        return face, np.where(face < 0, -99., 40 - far)

    def side_at(self, face, x, y, label):
        """Upper or lower at a place on a face."""
        p = np.stack([x, y, np.zeros(len(x))], 1)
        q = self.co[self.tri[face]]
        near = np.linalg.norm((q - p[:, None])[..., :2], axis=2).argmin(1)
        return label[self.tri[face, near]]

    def mouth(self):
        """Find the gap between the lips. Gives its two ends and the lip edges along it, or None if there is no gap."""
        a, b = self.marks[61], self.marks[291]
        wide, mid = b[0] - a[0], (a + b) / 2
        e = edges_of(self.tri)
        e = e[self.lip[e[:, 0]] != self.lip[e[:, 1]]]
        c = self.co[e].mean(1)
        c = c[(np.abs(c[:, 1] - mid[1]) < .45 * wide) & (np.abs(c[:, 0] - mid[0]) < wide)]
        _, z = self.front(c[:, 0], c[:, 1])
        c = c[np.abs(z - c[:, 2]) < .12]  # only those that can be seen from the front
        right, left = c[c[:, 0] < mid[0]], c[c[:, 0] >= mid[0]]
        if not len(right) or not len(left):
            return None
        ends = right[right[:, 0].argmax()], left[left[:, 0].argmin()]
        if ends[1][0] - ends[0][0] < .4 * wide:
            return None
        n = 41
        x = np.linspace(ends[0][0], ends[1][0], n)[1:-1]
        line = np.interp(x, [ends[0][0], ends[1][0]], [ends[0][1], ends[1][1]])
        steps = np.arange(0, .35 * wide, .03)
        edge = []
        for sign, seeds in ((1, UPPER_LIP), (-1, LOWER_LIP)):
            # Walk from the outside of the lip towards the gap until the surface ends or the other lip starts.
            y = line[:, None] + sign * steps[::-1][None]
            xx = np.repeat(x[:, None], len(steps), 1)
            face, z = self.front(xx.ravel(), y.ravel())
            own = (self.side_at(face, xx.ravel(), y.ravel(), self.lip) == sign) & (face >= 0)
            own, z = own.reshape(y.shape), z.reshape(y.shape)
            # The gap may lie off the straight line between the ends, so go on past it.
            more = line[:, None] - sign * steps[1:][None]
            f2, z2 = self.front(np.repeat(x[:, None], len(steps) - 1, 1).ravel(), more.ravel())
            o2 = (self.side_at(f2, np.repeat(x, len(steps) - 1), more.ravel(), self.lip) == sign) & (f2 >= 0)
            y, own = np.c_[y, more], np.c_[own, o2.reshape(more.shape)]
            z = np.c_[z, z2.reshape(more.shape)]
            got = np.full((len(x), 3), np.nan)
            for i in range(len(x)):
                k = np.nonzero(own[i])[0]
                if not len(k):
                    continue
                k = k[0]
                while k + 1 < own.shape[1] and own[i, k + 1] and abs(z[i, k + 1] - z[i, k]) < .3:
                    k += 1
                got[i] = x[i], y[i, k], z[i, k]
            good = np.isfinite(got).all(1)
            q, skin, depth = got[good], got[good, 1], got[good, 2]
            gap = skin - sign * (steps[1] - steps[0])
            for _ in range(5):  # close in on the exact edge
                y = (skin + gap) / 2
                face, z = self.front(q[:, 0], y)
                on = (face >= 0) & (self.side_at(face, q[:, 0], y, self.lip) == sign) & (np.abs(z - depth) < .3)
                skin, gap, depth = np.where(on, y, skin), np.where(on, gap, y), np.where(on, z, depth)
            got[good, 1], got[good, 2] = skin, depth
            edge.append(got)
        ok = np.isfinite(edge[0]).all(1) & np.isfinite(edge[1]).all(1)
        if ok.sum() < 10:
            return None
        t = (x - ends[0][0]) / (ends[1][0] - ends[0][0])
        grid = np.linspace(.04, .96, 24)
        upper, lower = (np.stack([np.interp(grid, t[ok], g[ok, k]) for k in range(3)], 1) for g in edge)
        for e in (upper, lower):
            e[1:-1] = (e[:-2] + 2 * e[1:-1] + e[2:]) / 4
        self.beyond(self.lip, ends[0][0], ends[1][0], upper, lower)
        return dict(ends=np.stack(ends), upper=upper, lower=lower, t=grid)

    def beyond(self, label, a, b, upper, lower):
        """Tell the two sides apart again, now from the edges themselves. Past the ends of the gap it is just skin."""
        far = []
        for line, sign in ((upper, 1), (lower, -1)):
            own = np.nonzero(label == sign)[0] if label is self.lip else np.arange(len(label))
            p = np.stack([np.interp(np.linspace(1, len(line) - 2, 60), np.arange(len(line)), line[:, k]) for k in range(3)], 1)
            seeds = own[np.linalg.norm(self.co[own][None] - p[:, None], axis=2).argmin(1)]
            far.append(self.net.walk(self.co, np.unique(seeds), 5.)[0])
        known = np.isfinite(far[0]) | np.isfinite(far[1])
        label[known] = np.where(far[0] <= far[1], 1, -1)[known]
        label[(self.co[:, 0] < min(a, b)) | (self.co[:, 0] > max(a, b))] = 0

    def way_round(self, mouth):
        """How far it is over the surface from one lip to the other, in the middle of the mouth. Short if they are joined."""
        far = []
        part = [np.nonzero(self.lip == s)[0] for s in (1, -1)]
        for i in (8, 12, 16):
            a, b = (own[np.linalg.norm(self.co[own] - mouth[k][i], axis=1).argmin()] for own, k in zip(part, ("upper", "lower")))
            far.append(self.net.walk(self.co, [a], 8.)[0][b] - np.linalg.norm(self.co[a] - self.co[b]))
        return float(np.median(far))

    def eye(self, side, ball):
        """The opening between the lids, seen from the front: its corners and both edges. None if there is no opening."""
        a, b = self.marks[CORNERS[side][0]], self.marks[CORNERS[side][1]]
        wide, mid = abs(b[0] - a[0]), (a + b) / 2
        step = wide / 56
        gx, gy = np.arange(-.8 * wide, .8 * wide, step), np.arange(-.75 * wide, .75 * wide, step)
        x, y = (g.ravel() for g in np.meshgrid(mid[0] + gx, mid[1] + gy, indexing="ij"))
        poke = 0

        def bare(x, y):
            """Where the eyeball shows between the lids, and not because it cuts through one of them."""
            nonlocal poke
            face, skin = self.front(x, y)
            _, eye = self.front(x, y, ball)
            through = (eye - skin < .5) & (self.normal[self.tri[face]].mean(1)[:, 2] > .3)
            seen = (eye > skin) & (eye > -90)
            poke = max(poke, float((through & seen).sum() / max(seen.sum(), 1)))
            return seen & ~through

        seen = bare(x, y).reshape(len(gx), len(gy))
        cut = poke
        if not seen.any():
            return None
        # Keep the one patch around the middle of the eye.
        i, j = np.nonzero(seen)
        k = np.hypot(gx[i], gy[j]).argmin()
        patch = np.zeros_like(seen)
        patch[i[k], j[k]] = True
        while True:
            grown = patch.copy()
            grown[1:] |= patch[:-1]
            grown[:-1] |= patch[1:]
            grown[:, 1:] |= patch[:, :-1]
            grown[:, :-1] |= patch[:, 1:]
            grown &= seen
            if np.array_equal(grown, patch):
                break
            patch = grown
        cols = np.nonzero(patch.sum(1) >= 2)[0]
        if len(cols) < 12:
            return None
        x = mid[0] + gx[cols]
        edges = []
        for pick, sign in ((np.max, 1), (np.min, -1)):
            clear = mid[1] + np.array([gy[pick(np.nonzero(patch[c])[0])] for c in cols])
            lid = clear + sign * step
            for _ in range(5):  # close in on the exact edge
                y = (clear + lid) / 2
                seen = bare(x, y)
                clear, lid = np.where(seen, y, clear), np.where(seen, lid, y)
            _, z = self.front(x, lid)
            edges.append(np.stack([x, lid, z], 1))
        ends = np.stack([(edges[0][i] + edges[1][i]) / 2 for i in ((0, -1) if side == "Left" else (-1, 0))])
        t = (x - x[0]) / (x[-1] - x[0])
        if side == "Right":  # from the inner to the outer corner on both sides
            t, edges = 1 - t[::-1], [e[::-1] for e in edges]
        grid = np.linspace(.03, .97, 21)
        upper, lower = (np.stack([np.interp(grid, t, e[:, k]) for k in range(3)], 1) for e in edges)
        for e in (upper, lower):  # a lash hole or a fold can throw one depth off
            m = np.median(np.stack([np.roll(e[:, 2], s) for s in (-2, -1, 0, 1, 2)]), 0)
            m[:2], m[-2:] = m[2], m[-3]
            e[:, 2] = np.where(np.abs(e[:, 2] - m) > .25, m, e[:, 2])
            e[1:-1] = (e[:-2] + 2 * e[1:-1] + e[2:]) / 4
        self.beyond(self.lid[side], x[0], x[-1], upper, lower)
        return dict(cut=cut, ends=ends, upper=upper, lower=lower, t=grid, wide=float(np.ptp(x)), high=float((upper - lower)[:, 1].max()))


def find_eyes(co, tri, island, skin, others):
    """The islands that make up each eyeball, found through the opening between the lids."""
    eyes = {}
    if not len(others):
        return eyes
    t = tri[np.isin(island[tri[:, 0]], others)]
    all_ = Surface(co, t)
    for side in ("Left", "Right"):
        a, b = skin.marks[CORNERS[side][0]], skin.marks[CORNERS[side][1]]
        wide, mid = np.linalg.norm(a - b), (a + b) / 2
        g = np.linspace(-.4, .4, 21) * wide
        x, y = (v.ravel() for v in np.meshgrid(mid[0] + g, mid[1] + g * .4))
        start = np.stack([x, y, np.full(len(x), mid[2] + 3.)], 1)
        votes = {}
        for _ in range(6):  # lashes and shells may lie in front
            face, far = all_.cast(start, AWAY, 8.)
            ok = face >= 0
            for i in island[t[face[ok], 0]]:
                votes[i] = votes.get(i, 0) + 1
            start[ok, 2] -= far[ok] + 1e-3
        best = None
        for i, n in votes.items():
            p = co[island == i]
            size = np.ptp(p, axis=0)
            if n < 40 or len(p) < 12 or not .55 * wide < size[:2].max() < 4 * wide or np.abs((p.max(0) + p.min(0)) / 2 - mid)[:2].max() > .8 * wide:
                continue
            c, r, off = ellipsoid(p)
            if off < .2 and size[2] > .12 * size.max() and (best is None or size.max() > best[3] * 1.02):
                best = i, c, r, size.max(), off
        if best is None:
            continue
        i, c, r, *_ = best
        mine = [i]
        for j in others:
            p = co[island == j]
            if j != i and len(p) and np.quantile(np.linalg.norm((p - c) / r, axis=1), .95) < 1.14 and (p[:, 2].max() > c[2]):
                mine.append(j)
        eyes[side] = dict(islands=np.array(mine), centre=c, radii=r, surface=Surface(co, tri[np.isin(island[tri[:, 0]], mine)]))
    return eyes


# ---------------------------------------------------------------- fitting the kit to the character


class Zones:
    """Nearest-point search that keeps to the right lip and the right lid."""

    def __init__(self, skin, co=None):
        co = skin.co if co is None else co
        self.parts = {"all": Surface(co, skin.tri)}
        for name, label in [("lip", skin.lip)] + [("lid" + s, skin.lid[s]) for s in skin.lid]:
            for sign in (1, -1):
                self.parts[name, sign] = Surface(co, skin.tri[(label[skin.tri] != -sign).any(1)])

    @staticmethod
    def of(points, marks, skin):
        """Which search each point of a surface needs."""
        out = np.array(["all"] * len(points), dtype=object)
        for name, (a, b), label, high in [("lip", (61, 291), skin.lip, .55)] + [
                ("lid" + s, CORNERS[s], skin.lid[s], .6) for s in skin.lid]:
            a, b = marks[a], marks[b]
            wide, mid = abs(a[0] - b[0]), (a + b) / 2
            inside = (np.abs(points[:, 0] - mid[0]) < .8 * wide) & (np.abs(points[:, 1] - mid[1]) < high * wide)
            for i in np.nonzero(inside)[0]:
                if label[i]:
                    out[i] = (name, int(label[i]))
        return out

    def nearest(self, points, zone, limit=1e9):
        """Corners of the nearest face, their weights, and distance (inf where there is none)."""
        corner, w, far = np.zeros((len(points), 3), int), np.zeros((len(points), 3)), np.full(len(points), np.inf)
        for name, part in self.parts.items():
            i = np.nonzero([z == name for z in zone])[0]
            if len(i) and part.tree:
                f, w[i], far[i] = part.nearest(points[i], limit)
                corner[i] = part.tris[f]
        return corner, w, far


def outlines(skin, mouth, eyes):
    """Matching points along the lips and lids, in the same order for every head."""
    out = [mouth["ends"], (mouth["upper"] + mouth["lower"]) / 2]
    for side in ("Left", "Right"):
        if eyes.get(side):
            out += [eyes[side]["upper"], eyes[side]["lower"]]
    return out


def fit(kit, ks, kmouth, keyes, skin, mouth, eyes, spread, hand):
    """Bend the kit's head into the character's. Returns the bend and the kit's skin after it."""
    both = [s for s in ("Left", "Right") if eyes.get(s) and keyes.get(s)]
    source = np.concatenate(outlines(ks, kmouth, {s: keyes[s] for s in both}))
    target = np.concatenate(outlines(skin, mouth, {s: eyes[s] for s in both}))
    weight = np.full(len(source), 3.)
    if hand is None:
        # The finder's points, except those next to a lip or lid edge, which are known better by now.
        a, b = ks.marks[GOOD], skin.marks[GOOD]
        ok = np.isfinite(b).all(1) & (spread[GOOD] < .4)
        ok &= np.linalg.norm(a[:, None] - source[None], axis=2).min(1) > .35
        source, target = np.r_[source, a[ok]], np.r_[target, b[ok]]
        weight = np.r_[weight, .15 / (.15 + spread[GOOD][ok])]
    else:
        source, target = np.r_[source, hand[0]], np.r_[target, hand[1]]
        weight = np.r_[weight, np.full(len(hand[0]), 2.)]
    face, w, _ = ks.all.nearest(source)
    corner = ks.tri[face]
    at = lambda x: (x[corner] * w[..., None]).sum(1)
    people = kit.people[:, :len(ks.co)]
    basis = np.stack([at(p) for p in people])
    # Which of the kit's points can be seen from the front: the others have no sure partner.
    n = np.arange(kit.PART["face"][1])
    _, z = ks.front(ks.co[n, 0], ks.co[n, 1])
    seen = n[(z - ks.co[n, 2] < .1) & (ks.normal[n, 2] > .15) & (ks.co[n, 1] > -12)]
    zones, zone = Zones(skin), None
    x = ks.co.copy()

    def partners(limit):
        nonlocal zone
        zone = Zones.of(ks.co[seen], ks.marks, ks)
        c, cw, far = zones.nearest(x[seen], zone, limit)
        p = (skin.co[c] * cw[..., None]).sum(1)
        now = normals(x, ks.tri)[seen]
        good = (far < limit) & (((skin.normal[c] * cw[..., None]).sum(1) * now).sum(1) > .5)
        return p, good

    pick = np.arange(0, len(seen), 4)
    for turn_ in range(4):
        a = [basis.transpose(1, 2, 0) * weight[:, None, None] ** .5]
        y = [(target - at(ks.co)) * weight[:, None] ** .5]
        if turn_:
            p, good = partners(1.5)
            k = pick[good[pick]]
            a.append(people[:, seen[k]].transpose(1, 2, 0) * .3)
            y.append((p[k] - ks.co[seen[k]]) * .3)
        a, y = np.concatenate(a).reshape(-1, len(people)), np.concatenate(y).ravel()
        x = ks.co + np.tensordot(np.linalg.solve(a.T @ a + 2. * np.eye(len(people)), a.T @ y), people, 1)
    x = Warp(at(x), target, soft=np.where(weight >= 2, .05, 1 / np.minimum(weight, 1)))(x)
    for turn_ in range(8):
        p, good = partners(1.6 - .15 * turn_)
        pull, trust = np.zeros_like(x), np.zeros(len(x))
        pull[seen[good]], trust[seen[good]] = p[good] - x[seen[good]], .6
        r = ks.net.spread(pull, trust, 40)
        for _ in range(max(1, 8 - turn_)):
            r = ks.net.mean(r)
        x = x + r
        # Sliding along the surface must not carry the features away from where they were seen.
        now = at(x)
        keep = np.unique((x / 1.5).round().astype(int), axis=0, return_index=True)[1]
        far = np.linalg.norm(x[keep][:, None] - now[None], axis=2).min(1) > 1.6
        q = np.r_[now, x[keep[far]]]
        soft = np.r_[np.where(weight >= 2, .02, .5 / np.minimum(weight, 1)), np.full(far.sum(), .02)]
        x = Warp(q, q + np.r_[target - now, np.zeros((far.sum(), 3))], soft)(x)
    # The bend of space itself, for turning the kit's movements. It follows the proportions of the face, not every
    # little fold, or the folds would show up as dents in the movements.
    use = np.unique((ks.co / 2.5).round().astype(int), axis=0, return_index=True)[1]
    use = np.intersect1d(use, np.r_[seen, np.nonzero(ks.co[:, 2] < 6)[0]])
    bend = Warp(ks.co[use], x[use], soft=5.)
    return bend, x


def bent_shapes(kit, bend, count):
    """The kit's movements as they are after the bend, for its first points."""
    base = bend(kit.rest[:count])
    out = np.zeros((len(NAMES), count, 3), "f4")
    jaw = kit.shapes["jawOpen"][:count]
    for k, name in enumerate(NAMES):
        d = kit.shapes[name][:count]
        d = d * smoothstep(np.linalg.norm(d, axis=1), .004, .03)[:, None]
        go = np.nonzero(np.abs(d).max(1) > 0)[0]
        if name == "mouthClose":  # made to be used on top of an open jaw
            out[k, go] = bend(kit.rest[go] + jaw[go] + d[go]) - bend(kit.rest[go] + jaw[go])
        else:
            out[k, go] = bend(kit.rest[go] + d[go]) - base[go]
    return out


# ---------------------------------------------------------------- moving the character


def at(values, corner, w):
    """Values between the corners of faces: (..., points, 3)."""
    return (values[..., corner, :] * w[..., None]).sum(-2)


def settle(co, edges, values, trust, reach):
    """The smooth field closest to the trusted values. It spreads along the surface, never across a gap."""
    a, b = edges[:, 0], edges[:, 1]
    pull = reach ** 2 / np.maximum(((co[a] - co[b]) ** 2).sum(1), 1e-3)
    n = len(co)
    total = trust + np.bincount(a, pull, n) + np.bincount(b, pull, n) + 1e-9

    def push(x):
        out = x * total[:, None]
        for k in range(x.shape[1]):
            out[:, k] -= np.bincount(a, pull * x[b, k], n) + np.bincount(b, pull * x[a, k], n)
        return out

    x = values.copy()
    r = values * trust[:, None] - push(x)
    z = r / total[:, None]
    d, old = z.copy(), (r * z).sum(0)
    for _ in range(400):
        q = push(d)
        step = old / np.maximum((d * q).sum(0), 1e-30)
        x += step * d
        r -= step * q
        if np.abs(r / total[:, None]).max() < 1e-4:
            break
        z = r / total[:, None]
        new = (r * z).sum(0)
        d = z + new / np.maximum(old, 1e-30) * d
        old = new
    return x


def partner(ks, x, skin, pairs):
    """For every point of the character the matching place on the kit: corners of a face and their weights."""
    zone = Zones.of(skin.co, skin.marks, skin)
    corner, w, far = Zones(ks, x).nearest(skin.co, zone, 3.)
    ok = np.isfinite(far)
    agree = (at(normals(x, ks.tri), corner, w) * skin.normal).sum(1)
    _, z = skin.front(skin.co[:, 0], skin.co[:, 1])
    hidden = (z - skin.co[:, 2] > .1) & (skin.co[:, 2] > 3)
    trust = np.where(ok, (1 - smoothstep(far, .1, .5)) * smoothstep(agree, .2, .7) * np.where(hidden, .02, 1), 0) + 1e-4
    way = np.where(ok[:, None], at(ks.co, corner, w) - skin.co, 0)
    # Lip and lid edges are known on both heads. They lead, and the points inside follow them.
    for mine, theirs, label, sign in pairs:
        if len(mine) > 2:
            fine = np.linspace(0, len(mine) - 1, 5 * len(mine))
            mine, theirs = (np.stack([np.interp(fine, np.arange(len(q)), q[:, k]) for k in range(3)], 1) for q in (mine, theirs))
        part = Surface(skin.co, skin.tri[(label[skin.tri] == sign).any(1)]) if sign else skin.all
        face, v, _ = part.nearest(mine)
        c = part.tris[face]
        extra = np.bincount(c.ravel(), 4 * v.ravel(), len(way))
        lead = np.stack([np.bincount(c.ravel(), (4 * v * (theirs - mine)[:, k:k + 1]).ravel(), len(way)) for k in range(3)], 1)
        way = (way * trust[:, None] + lead) / (trust + extra)[:, None]
        trust = trust + extra
    way = settle(skin.co, edges_of(skin.tri), way, trust, .3)
    corner, w, _ = Zones(ks).nearest(skin.co + way, zone)
    return corner, w, way


def carry(ks, x, moves, skin, pairs):
    """Take the bent kit's movements over to the character's own points."""
    corner, w, _ = partner(ks, x, skin, pairs)
    ends = smoothstep(skin.co[:, 1], -15, -10).astype("f4")  # nothing moves below the neck
    return at(moves, corner, w.astype("f4")) * ends[:, None]


def along(points, line, values):
    """Read values given along a lip or lid at the points' places from side to side."""
    order = np.argsort(line[:, 0])
    return np.stack([np.interp(points[:, 0], line[order, 0], v) for v in np.atleast_2d(values.T)[:, order]], -1)


def ease_corners(skin, moves, corners, reach):
    """The corners of an eye or mouth take their movement from the skin around them, so they do not pinch."""
    far = np.linalg.norm(skin.co[:, None] - corners[None], axis=2).min(1)
    some = np.nonzero(far < 2.4)[0]
    place = np.full(len(skin.co), -1)
    place[some] = np.arange(len(some))
    links = place[edges_of(skin.tri)]
    links = links[(links >= 0).all(1)]
    trust = .3 + 300 * smoothstep(far[some], .3, 2) ** 2
    for move in moves:
        if fold(move[some]).max() > .02:
            move[some] = settle(skin.co[some], links, move[some], trust, reach)


def close_eye(skin, move, side, opening):
    """Make the upper lid of a full blink land on the lower one, all along the eye."""
    part = [Surface(skin.co, skin.tri[(skin.lid[side][skin.tri] == s).any(1)]) for s in (1, -1)]
    (fu, wu, _), (fl, wl, _) = part[0].nearest(opening["upper"]), part[1].nearest(opening["lower"])
    cu, cl = part[0].tris[fu], part[1].tris[fl]
    near = np.linalg.norm(skin.co - opening["upper"].mean(0), axis=1) < 2.2 * opening["wide"]
    top = np.nonzero(near & (skin.lid[side] >= 0))[0]
    own, t, corners = skin.co[top], opening["t"], opening["ends"]
    fine = np.stack([np.interp(np.linspace(0, 20, 80), np.arange(21), opening["upper"][:, k]) for k in range(3)], 1)
    off = np.linalg.norm(own[:, None] - fine[None], axis=2).min(1)
    a, b = np.sort(corners[:, 0])
    inner = np.exp(-(np.maximum(np.maximum(a - own[:, 0], own[:, 0] - b), 0) / .6) ** 2)[:, None]
    spread = lambda v: along(own, opening["upper"], v)
    def lower_lid():
        return np.r_[corners[:1], at(skin.co + move, cl, wl), corners[1:]]

    for soft in (.25, .15, .07):
        # Make the whole movement longer or shorter, a little different from place to place along the lid. It fades out
        # by itself towards the corners and the brow, so no new edges appear.
        mild, start = np.ones(len(t)), move[top].copy()
        for _ in range(6):
            up, line = at(skin.co + move, cu, wu), lower_lid()
            need = up[:, 1] - along(up, line, line)[:, 1] + .05 * np.sin(np.pi * t)
            mild = np.clip(mild * np.clip(1 + need / np.maximum(-at(move, cu, wu)[:, 1], .3), .6, 1.8), .5, 3.2)
            # No ripples, and the corners, which hardly move, do as the lid beside them.
            most = mild[(t > .15) & (t < .85)]
            mild = np.clip(np.polyval(np.polyfit(t, mild, 3, w=np.sin(np.pi * t)), t), most.min(), most.max())
            much = 1 + (spread(mild[:, None]) - 1) * inner
            move[top] = start * np.concatenate([np.minimum(much, 1), much, much], 1)  # further down, not further sideways
            # Where a lid has to go much further than on the kit, its rim is carried down whole instead of being turned over.
            rim = at(move, cu, wu)
            rim = np.stack([np.polyval(np.polyfit(t, rim[:, k], 5), t) for k in range(3)], 1)
            ends = smoothstep(np.minimum(t, 1 - t), 0, .2)[:, None]
            whole = (1 - smoothstep(off, .25, .8))[:, None] * smoothstep(much, 1.15, 1.8) * spread(ends)
            move[top] += (spread(rim) - move[top]) * whole
            # Nothing that was above the lower lid or level with a corner may end up below it.
            line, there = lower_lid(), own + move[top]
            above = own[:, 1] > along(own, line, line)[:, 1]
            move[top, 1] += np.where(above, np.maximum(along(there, line, line)[:, 1] - .05 - there[:, 1], 0), 0)
        ease_corners(skin, [move], corners, soft)
    for _ in range(3):  # what little is left, at the rim only
        up, line = at(skin.co + move, cu, wu), lower_lid()
        need = np.clip(up[:, 1] - along(up, line, line)[:, 1] + .03, 0, .3)
        need = np.convolve(np.pad(need, 2, "edge"), np.ones(5) / 5, "valid")
        move[top, 1] -= spread(need[:, None])[:, 0] * (1 - smoothstep(off, .1, .7)) * (own[:, 0] > a) * (own[:, 0] < b)
    return cu, wu, cl, wl


def ball_at(eye, points):
    """Direction from the middle of the eye, distance from it, and how far out the eyeball reaches there (0: nothing)."""
    way = points - eye["centre"]
    far = np.linalg.norm(way, axis=1)
    way = way / np.maximum(far, 1e-6)[:, None]
    face, hit = eye["surface"].cast(eye["centre"] + way * 9, -way)
    return way, far, np.where(face < 0, 0, 9 - hit)


def keep_out(skin, move, opening, eye):
    """Lift lids that would sink into the eyeball, at full strength or on the way there."""
    close = np.linalg.norm(skin.co - opening["upper"].mean(0), axis=1) < 1.6 * opening["wide"]
    tri = skin.tri[close[skin.tri].all(1) & (fold(move)[skin.tri].max(1) > .02)]
    if not len(tri):
        return
    # Look at the corners of each face and between them, since a flat face can cut into a ball that its corners miss.
    third = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [1 / 3, 1 / 3, 1 / 3], [.5, .5, 0], [0, .5, .5], [.5, 0, .5]])
    spots = lambda x: np.einsum("sk,tkj->tsj", third, x[tri]).reshape(-1, 3)
    rest = spots(skin.co)
    way, far, ball = ball_at(eye, rest)
    free = far - ball
    # Only the outside of the lid counts. Its inner side touches the eye and is never seen.
    q = skin.co[tri]
    n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n = np.repeat(n / np.maximum(fold(n), 1e-12)[:, None], len(third), 0)
    ok = (free > 0) & (ball > 0) & (way[:, 2] > 0) & ((n * way).sum(1) > .3)
    owner = np.repeat(tri, len(third), 0)
    edge = np.median(np.linalg.norm(skin.co[tri[:, 0]] - skin.co[tri[:, 1]], axis=1))
    rounds = int(np.clip(.6 / edge, 4, 16))
    for _ in range(3):
        need = np.zeros(len(skin.co))
        for part in (1, .5):
            way, far, ball = ball_at(eye, rest + part * spots(move))
            lift = np.where(ok & (ball > 0), np.clip(ball + np.minimum(free, .035) * part - far, 0, .5), 0) / part
            lift = np.minimum(lift, .5 if part == 1 else .2) * smoothstep(way[:, 2], 0, .3)
            for k in range(3):
                np.maximum.at(need, owner[:, k], lift)
        if need.max() < .004:
            break
        soft = need.copy()
        for _ in range(rounds):  # a smooth cover over all single needs
            soft = np.maximum(need, skin.net.mean(soft))
        for _ in range(rounds // 3):
            soft = skin.net.mean(soft)
        soft[fold(move) < .01] = 0
        out = skin.co + move - eye["centre"]
        move += out / np.maximum(fold(out), 1e-6)[:, None] * soft[:, None]


def lip_edges(skin, mouth):
    """The points of the surface on both lip edges."""
    part = [Surface(skin.co, skin.tri[(skin.lip[skin.tri] == s).any(1)]) for s in (1, -1)]
    (fu, wu, _), (fl, wl, _) = part[0].nearest(mouth["upper"]), part[1].nearest(mouth["lower"])
    return part[0].tris[fu], wu, part[1].tris[fl], wl


def close_mouth(skin, jaw, move, mouth, want):
    """Make the lips meet as they do on the kit when mouthClose is used with an open jaw."""
    cu, wu, cl, wl = lip_edges(skin, mouth)
    line = mouth["lower"]
    low = np.nonzero((skin.lip == -1) & (np.abs(skin.co - line.mean(0)) < [5, 4, 6]).all(1))[0]
    away = np.linalg.norm(skin.co[low][:, None] - line[None], axis=2).min(1)
    much = np.exp(-(away / 1.3) ** 2)[:, None]
    ends = smoothstep(np.minimum(mouth["t"], 1 - mouth["t"]), 0, .2)[:, None]
    for _ in range(4):
        shut = skin.co + jaw + move
        up, down = at(shut, cu, wu), at(shut, cl, wl)
        gap = (up - down - want) * ends
        move[low] += along(skin.co[low], line, gap) * much
    return cu, wu, cl, wl


def rigid(points, moved):
    s, r, t = similarity(points, moved)
    return r, moved.mean(0) - r @ points.mean(0)


def fold(x):
    return np.linalg.norm(x, axis=-1)


def turn_eye(points, eye, side, sign, limit):
    """The eyeball's own part in the four look shapes. Flattened eyes turn within their own outline."""
    out = {}
    q = (points - eye["centre"]) / eye["radii"]
    for key, degrees in LOOK.items():
        degrees = min(degrees, limit)
        yaw = {"eyeLookOut": sign, "eyeLookIn": -sign}.get(key, 0) * degrees
        pitch = {"eyeLookUp": 1, "eyeLookDown": -1}.get(key, 0) * degrees
        out[key + side] = (q @ turn(yaw, pitch).T - q) * eye["radii"]
    return out


class Work:
    """Everything known about one character's face, and its new shapes. Lengths are in the kit's centimetres."""

    def __init__(self, ch, kit, world, marks, spread, kit_marks, hand=None):
        self.ch, self.kit, self.world = ch, kit, world
        self.notes, self.numbers = [], {}
        s, r, t = world
        co = s * ch.co @ r.T + t
        self.co = co
        tri = ch.one[ch.tri]
        near = (np.abs(co[tri] - [0, -2, 0]) < [15, 18, 17]).all((1, 2))
        tri = tri[near]
        # The skin is whatever carries the nose, cheeks, lips and chin.
        ok = GOOD[np.isfinite(marks[GOOD]).all(1)] if hand is None else np.array([m[1] for m in MARKS.values()])
        ok = ok[(marks[ok, 1] < 2.6)]
        face, _, _ = Surface(co, tri).nearest(marks[ok])
        found, times = np.unique(ch.island[tri[face, 0]], return_counts=True)
        mine = found[times > .08 * times.sum()]
        skin_tri = tri[np.isin(ch.island[tri[:, 0]], mine)]
        self.index, back = np.unique(skin_tri, return_inverse=True)
        self.skin = skin = Skin(co[self.index], back.reshape(-1, 3), marks)
        self.others = np.setdiff1d(np.unique(ch.island[tri[:, 0]]), mine)
        self.tri = tri
        detail = int((np.linalg.norm(skin.co - [0, 0, 9], axis=1) < 6).sum())
        self.numbers["points in the face"] = detail
        if detail < 250:
            raise Unsuitable(f"The face has only {detail} points. Lips and lids need edge loops of their own to move; about 600 is the "
                             "least that looks right. Subdivide the head or use a more detailed one.")
        self.mouth = skin.mouth()
        joined = self.mouth is None or skin.way_round(self.mouth) < .45
        self.eyes = find_eyes(co, tri, ch.island, skin, self.others)
        self.open = {k: skin.eye(k, e["surface"]) for k, e in self.eyes.items()}
        self.open = {k: v for k, v in self.open.items() if v and v["high"] > .12 * v["wide"]}
        if joined:
            raise Unsuitable("The lips are joined: there is no gap between them, so the mouth cannot open. Cut the mesh along the "
                             "line between the lips and give it an inside, then run this again.")
        if not self.open:
            raise Unsuitable(
                "The eyes cannot be used: " + ("the lids are closed or have no opening." if self.eyes else
                "no separate eyeballs were found behind the lids. Eyes that are painted on the skin or part of it cannot blink or look."))
        for k, opening in self.open.items():
            if opening["cut"] > .06:
                self.notes.append(f"The {k.lower()} eyeball already cuts through its lid in the rest shape. Move it back a little for a "
                                  "clean blink.")
        for k, _ in SIDES:
            if k not in self.open:
                self.notes.append(f"The {k.lower()} eye has no opening or no eyeball, so it will not blink or look properly.")
        self.fit(marks, spread, kit_marks, hand)

    def fit(self, marks, spread, kit_marks, hand):
        kit, skin = self.kit, self.skin
        ks = Skin(kit.rest[:kit.PART["skin"][1]], kit.skin, kit_marks)
        keyes = {}
        for k, _ in SIDES:
            a, b = kit.PART[k]
            keyes[k] = ks.eye(k, Surface(kit.rest, kit.tri[(kit.tri >= a).all(1) & (kit.tri < b).all(1)]))
        self.kit_mouth = ks.mouth()
        bend, x = fit(kit, ks, self.kit_mouth, keyes, skin, self.mouth, self.open, spread, hand)
        self.bend = bend
        moves = bent_shapes(kit, bend, len(ks.co))
        pairs, kmouth = [], self.kit_mouth
        for sign, name in ((1, "upper"), (-1, "lower"), (0, "ends")):
            pairs.append((self.mouth[name], kmouth[name], skin.lip, sign))
            for k, opening in self.open.items():
                pairs.append((opening[name], keyes[k][name], skin.lid[k], sign))
        self.move = move = carry(ks, x, moves, skin, pairs)
        of = lambda n: move[NAMES.index(n)]
        self.rims = {}
        for k, opening in self.open.items():
            self.rims[k] = close_eye(skin, of("eyeBlink" + k), k, opening)
            for n in ("eyeBlink", "eyeSquint", "eyeLookDown", "eyeLookUp", "eyeLookIn", "eyeLookOut", "eyeWide", "cheekSquint"):
                keep_out(skin, of(n + k), opening, self.eyes[k])
        cu, wu, cl, wl = lip_edges(ks, self.kit_mouth)
        shut = ks.co + kit.shapes["jawOpen"][:len(ks.co)] + kit.shapes["mouthClose"][:len(ks.co)]
        want = at(shut, cu, wu) - at(shut, cl, wl)
        want[:, 1] = np.minimum(want[:, 1], 0)
        self.rims["lips"] = close_mouth(skin, of("jawOpen"), of("mouthClose"), self.mouth, want)
        ease_corners(skin, [of(n) for n in NAMES if n[:3] in ("jaw", "mou", "che", "nos")], self.mouth["ends"], .12)
        size = fold(move)
        move *= smoothstep(size, .004, .02)[..., None]
        self.collect()

    def collect(self):
        """Bring the skin, eyes, teeth, lashes and brows together as movements of the character's own points."""
        ch, kit, move = self.ch, self.kit, self.move
        self.roles = {"skin": len(self.index)}
        index, parts = [self.index], [move]
        part = slice(*kit.PART["inside"])  # gums, teeth and tongue
        inside = kit.rest[part]
        jaw = fold(kit.shapes["jawOpen"][part]) > 2
        low, high = self.bend(inside[jaw]), self.bend(inside[~jaw])
        turns = []
        for name in NAMES:
            d = kit.shapes[name][part][jaw]
            turns.append(rigid(low[::7], self.bend(inside[jaw][::7] + d[::7])) if fold(d).max() > .1 else None)
        used = set()
        for (k, sign) in SIDES:
            if k not in self.eyes:
                continue
            eye = self.eyes[k]
            i = np.nonzero(np.isin(ch.island, eye["islands"]))[0]
            half = np.degrees(np.arcsin(min(1, .5 * self.open[k]["wide"] / eye["radii"][0]))) if k in self.open else 30
            mine = np.zeros((len(NAMES), len(i), 3), "f4")
            for name, d in turn_eye(self.co[i], eye, k, sign, .85 * half).items():
                mine[NAMES.index(name)] = d
            index.append(i), parts.append(mine)
            used |= set(eye["islands"])
            self.roles["eyeball " + k.lower()] = len(i)
        most = fold(move).max(0)
        still = []
        for island in self.others:
            if island in used:
                continue
            i = np.nonzero(ch.island == island)[0]
            role, mine = self.follow(self.co[i], self.label(ch.objects[ch.part[i[0]]], i[0]), i, low, high, turns, most)
            if role:
                index.append(i), parts.append(mine)
                self.roles[role] = self.roles.get(role, 0) + len(i)
            else:
                still.append(island)
        parts[0] = self.under_hair(move, still)
        self.index_all = np.concatenate(index)
        self.move_all = np.concatenate(parts, 1)

    def under_hair(self, move, still):
        """Hold back skin that lies just under hair or a hat, so it does not push through."""
        skin = self.skin
        cover = Surface(self.co, self.tri[np.isin(self.ch.island[self.tri[:, 0]], still)])
        lines = np.concatenate([self.mouth["upper"]] + [o["upper"] for o in self.open.values()])
        free = np.linalg.norm(skin.co[:, None] - lines[None], axis=2).min(1) > 2
        some = np.nonzero(free & (fold(move).max(0) > .02))[0]
        face, _ = cover.cast(skin.co[some] - skin.normal[some] * .1, skin.normal[some], .8)
        hold = np.zeros(len(skin.co))
        hold[some[face >= 0]] = 1
        for _ in range(12):
            hold = np.maximum(hold * free, skin.net.mean(hold))
        return move * (1 - np.clip(hold, 0, 1)).astype("f4")[:, None]

    def label(self, o, vertex):
        """The object's name and the material of the face around a point."""
        if not hasattr(self, "_label"):
            self._label = {}
        if o.name not in self._label:
            me = o.data
            loops, kind = np.empty(len(me.loops), "i4"), np.empty(len(me.polygons), "i4")
            me.loops.foreach_get("vertex_index", loops)
            me.polygons.foreach_get("material_index", kind)
            total = np.empty(len(me.polygons), "i4")
            me.polygons.foreach_get("loop_total", total)
            mat = np.zeros(len(me.vertices), "i4")
            mat[loops] = np.repeat(kind, total)
            self._label[o.name] = mat, [m.name if m else "" for m in me.materials] or [""]
        mat, names = self._label[o.name]
        k = mat[vertex - self.ch.first[self.ch.part[vertex]]]
        return o.name + " " + names[min(k, len(names) - 1)]

    def follow(self, p, label, i, low, high, turns, most):
        """What a loose piece does: teeth and tongue go with the jaw, lashes and brows with the skin, the rest stays."""
        skin = self.skin
        lips = self.mouth["upper"].mean(0)
        if ((np.abs(p[:, 0]) < 4.2) & (np.abs(p[:, 1] - lips[1]) < 5.5) & (p[:, 2] > -1)).all() and not STILL.search(label):
            _, z = skin.front(p[::3, 0], p[::3, 1])
            if (z > p[::3, 2]).mean() > .9:
                def off(q):
                    a, b = p[::max(1, len(p) // 150)], q[::5]
                    return np.sqrt(((a[:, None] - b[None]) ** 2).sum(2).min(1))
                a, b = off(low), off(high)
                lower = 1. if a.mean() < b.mean() or re.search("tongue", label, re.I) else 0.
                w = np.full(len(p), lower)
                if np.ptp(p[:, 1]) > 3.4:  # one piece that holds both rows
                    w = smoothstep(-(p[:, 1] - lips[1]), -.3, .3)
                mine = np.zeros((len(NAMES), len(p), 3), "f4")
                for k, t in enumerate(turns):
                    if t:
                        mine[k] = (p @ t[0].T + t[1] - p) * w[:, None]
                return ("lower teeth and tongue" if w.mean() > .5 else "upper teeth"), (mine if w.any() else None) if w.any() else np.zeros_like(mine)
        named = FOLLOW.search(label)
        if STILL.search(label) and not named or np.abs(p).max() > 17:
            return None, None
        if p[:, 1].mean() < np.nanmin(skin.marks[[MARKS["Chin"][1], 17], 1]) + .3 and not named:
            return None, None  # a necklace or collar
        face, w, far = skin.all.nearest(p)
        corner = skin.tri[face]
        if np.median(far) > (1.2 if named else .3) or np.quantile(far, .9) > (3. if named else .8):
            return None, None
        if np.median(most[corner].max(1)) < .1:
            return None, None
        roots = np.nonzero(far <= max(np.quantile(far, .05) + .12, .12))[0]
        # A lash belongs to one lid only.
        middle = None
        for k, opening in self.open.items():
            if np.linalg.norm(p.mean(0) - opening["upper"].mean(0)) < .9 * opening["wide"]:
                up = np.linalg.norm(p[roots][:, None] - opening["upper"][None], axis=2).min(1).mean()
                down = np.linalg.norm(p[roots][:, None] - opening["lower"][None], axis=2).min(1).mean()
                if min(up, down) < .5:
                    sign = 1 if up <= down else -1
                    part = Surface(skin.co, skin.tri[(skin.lid[k][skin.tri] == sign).any(1)])
                    face, w, far = part.nearest(p)
                    corner, middle = part.tris[face], self.eyes[k]["centre"]
        own = {v: n for n, v in enumerate(i.tolist())}
        e = self.ch.edges
        e = e[np.isin(e[:, 0], i)]
        e = np.array([[own[a], own[b]] for a, b in e.tolist()]).reshape(-1, 2)
        one = np.array([own.get(v, 0) for v in self.ch.one[i].tolist()])
        root = Net(len(p), e).walk(p, np.unique(one[roots]))[1][one]
        root = np.where(root < 0, roots[0], root)
        some, back = np.unique(root, return_inverse=True)
        base = at(self.move, corner[some], w[some].astype("f4"))
        mine = base[:, back]
        if middle is None:
            net = Net(len(p), e)  # hold a card or bead together
            for _ in range(3):
                mine = net.mean(mine.transpose(1, 0, 2)).transpose(1, 0, 2)[:, one]
        else:
            # Lashes turn with the lid as it rolls over the eyeball.
            old = p[some] - middle
            new = old + base
            old, new = old / fold(old)[:, None], new / fold(new)[..., None]
            axis, cos = np.cross(old, new)[:, back], (old * new).sum(-1)[:, back, None]
            arm = p - p[root]
            side = np.cross(axis, arm)
            mine = mine + side + np.cross(axis, side) / (1 + cos)
        return "lashes, brows and other pieces on the skin", mine.astype("f4")

    def check(self):
        """Measure the result in the way it will be judged: is the eye shut, do the lips meet, does anything jump."""
        skin, move, n = self.skin, self.move, self.numbers
        of = lambda name: move[NAMES.index(name)]
        for k, opening in self.open.items():
            ball = self.eyes[k]["surface"]
            step = opening["wide"] / 60
            mid = (opening["upper"].mean(0) + opening["lower"].mean(0)) / 2
            x, y = (g.ravel() for g in np.meshgrid(mid[0] + np.arange(-.62 * opening["wide"], .62 * opening["wide"], step),
                                                   mid[1] + np.arange(-.6 * opening["high"], .6 * opening["high"], step)))
            seen = []
            for d in (0, of("eyeBlink" + k)):
                _, a = skin.front(x, y, Surface(skin.co + d, skin.tri))
                _, b = skin.front(x, y, ball)
                seen.append(int((b > a).sum()))
            n["eye still open at full blink, " + k.lower()] = round(seen[1] / max(seen[0], 1), 4)
        cu, wu, cl, wl = self.rims["lips"]
        jaw = of("jawOpen")
        n["lips apart with jawOpen, cm"] = round(float(np.median((at(skin.co + jaw, cu, wu) - at(skin.co + jaw, cl, wl))[:, 1])), 3)
        # How much of the open mouth can still be looked into once mouthClose is added.
        a, b = self.mouth["ends"]
        x, y = (g.ravel() for g in np.meshgrid(np.linspace(a[0], b[0], 70)[3:-3], np.linspace(a[1] - 5.5, a[1] + 1.5, 110)))
        inside = skin.front(skin.co[:, 0], skin.co[:, 1])[1] - skin.co[:, 2] > .3  # hidden at rest
        seen = []
        for d in (jaw, jaw + of("mouthClose")):
            face, _ = skin.front(x, y, Surface(skin.co + d, skin.tri))
            up, low = at(skin.co + d, cu, wu), at(skin.co + d, cl, wl)
            between = (y < np.interp(x, up[:, 0], up[:, 1]) + .3) & (y > np.interp(x, low[:, 0], low[:, 1]) - .3)
            seen.append(int((inside[skin.tri[face]].all(1) & (face >= 0) & between).sum()))
        n["mouth still open with jawOpen and mouthClose"] = round(seen[1] / max(seen[0], 1), 4)
        worst = {}
        for name, d in zip(NAMES, move):
            worst[name] = float(fold(d - skin.net.mean(d)).max())
        n["largest jump between neighbours"] = max(worst, key=worst.get), round(max(worst.values()), 3)
        size = fold(move).max(1)
        lop = {a[:-4]: float(size[NAMES.index(a)] / max(size[NAMES.index(a[:-4] + "Right")], 1e-6)) for a in NAMES
               if a.endswith("Left") and a[:-4] + "Right" in NAMES and a[:-4] not in ("jaw", "mouth")}
        far = max(lop, key=lambda a: abs(np.log(lop[a])))
        n["least equal left and right"] = far, round(lop[far], 3)
        n["movement below the neck"] = round(float(fold(move[:, skin.co[:, 1] < -15]).max(initial=0)), 5)
        for k in self.open:
            if n["eye still open at full blink, " + k.lower()] > .02:
                self.notes.append(f"The {k.lower()} eye does not close completely: {n['eye still open at full blink, ' + k.lower()]:.0%} "
                                  "of it still shows at a full blink. Look at eyeBlink in the preview.")
        if n["mouth still open with jawOpen and mouthClose"] > .02:
            self.notes.append("The lips do not meet completely when mouthClose is used with jawOpen. Look at that pose in the preview.")
        if n["lips apart with jawOpen, cm"] < .8:
            self.notes.append("The mouth opens very little. Look at jawOpen in the preview.")

    def world_moves(self):
        s, r, _ = self.world
        return self.move_all @ r.astype("f4") / s


# ---------------------------------------------------------------- pictures to judge by, and the files

SHEET = [
    ("neutral", {}), ("jawOpen", {"jawOpen": 1}), ("jawOpen + mouthClose", {"jawOpen": 1, "mouthClose": 1}),
    ("eyeBlink", {"eyeBlink*": 1}), ("mouthSmile", {"mouthSmile*": 1}), ("mouthFrown", {"mouthFrown*": 1}),
    ("mouthPucker", {"mouthPucker": 1}), ("mouthFunnel", {"mouthFunnel": 1}),
    ("brows up", {"browInnerUp": 1, "browOuterUp*": 1}), ("browDown", {"browDown*": 1}),
    ("look left", {"eyeLookOutLeft": 1, "eyeLookInRight": 1}), ("look right", {"eyeLookInLeft": 1, "eyeLookOutRight": 1}),
    ("look up", {"eyeLookUp*": 1}), ("look down", {"eyeLookDown*": 1}), ("cheekPuff", {"cheekPuff": 1}),
    ("noseSneer", {"noseSneer*": 1}), ("mouthRoll", {"mouthRollUpper": 1, "mouthRollLower": 1}),
    ("lips up and down", {"mouthUpperUp*": 1, "mouthLowerDown*": 1})]


def sheet(work, studio, file, folder, poses=SHEET, pixels=360, colour="TEXTURE"):
    """One labelled picture with the face from the front and from the side of every pose."""
    ch, (s, r, t) = work.ch, work.world
    moves, tiles = work.world_moves(), []
    centre = (np.array([0, -.6, 5.]) - t) @ r / s
    studio.scene.view_settings.exposure = 0
    studio.pose(ch.co, ch.tri, ch.one)
    studio.shoot(folder / "light.png", r, centre, 23.5 / s, pixels=200, colour=colour)
    studio.brighten(folder / "light.png")
    for k, (label, pose) in enumerate(poses):
        co = ch.co.copy()
        for name, much in pose.items():
            for n in ([name[:-1] + "Left", name[:-1] + "Right"] if name.endswith("*") else [name]):
                co[work.index_all] += much * moves[NAMES.index(n)]
        co = co[ch.one]
        studio.pose(co, ch.tri, ch.one)
        for yaw in (0, 38):
            p = folder / f"sheet{k}_{yaw}.png"
            studio.shoot(p, tilt(r, yaw, 0), centre, 23.5 / s, pixels=pixels, colour=colour, label=None if yaw else " " + label)
            image = bpy.data.images.load(str(p))
            tile = np.empty(pixels * pixels * 4, "f4")
            image.pixels.foreach_get(tile)
            tiles.append(tile.reshape(pixels, pixels, 4))
            bpy.data.images.remove(image)
            p.unlink()
    wide = 6
    while len(tiles) % wide:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.concatenate(tiles[i:i + wide], 1) for i in range(0, len(tiles), wide)]
    all_ = np.concatenate(rows[::-1], 0)
    image = bpy.data.images.new("AF_Sheet", all_.shape[1], all_.shape[0])
    image.pixels.foreach_set(all_.astype("f4").ravel())
    image.filepath_raw, image.file_format = str(Path(file).resolve()), "JPEG" if str(file).lower().endswith((".jpg", ".jpeg")) else "PNG"
    image.save()
    bpy.data.images.remove(image)


def write_shapes(work, replace):
    """Add the shapes to the character's own meshes. Everything else in them stays as it is."""
    ch, moves = work.ch, work.world_moves()
    main = np.bincount(ch.part[work.index]).argmax()
    slot = np.full(len(ch.co), -1)
    slot[work.index_all] = np.arange(len(work.index_all))
    slot = slot[ch.one]  # points that were split at texture seams move together
    kept, made = [], 0
    for i, o in enumerate(ch.objects):
        mine = slot[ch.slice(i)]
        has = mine >= 0
        if not has.any():
            continue
        turn_back = np.linalg.inv(np.array(o.matrix_world)[:3, :3]).T
        keys = o.data.shape_keys
        if not keys:
            o.shape_key_add(name="Basis", from_mix=False)
            keys = o.data.shape_keys
        rest = np.empty(len(mine) * 3, "f4")
        keys.reference_key.data.foreach_get("co", rest)
        for name, d in zip(NAMES, moves):
            step = np.zeros((len(mine), 3), "f4")
            step[has] = d[mine[has]] @ turn_back
            if i != main and not np.abs(step).any():
                continue
            key = keys.key_blocks.get(name)
            if key and not replace:
                kept.append(name)
                continue
            if not key:
                key = o.shape_key_add(name=name, from_mix=False)
                key.value = 0  # a new shape can start switched on
            key.data.foreach_set("co", rest + step.ravel())
            made += i == main
        o.data.update()
    return ch.objects[main], made, sorted(set(kept))


def family(work):
    """The meshes and skeleton that belong to the character, without the studio floor or other props."""
    main = work.ch.objects[np.bincount(work.ch.part[work.index]).argmax()]
    rig = main.find_armature() or next((p for p in (main.parent,) if p and p.type == "ARMATURE"), None)
    if not rig:
        return [o for o in bpy.context.scene.objects if o.type in ("MESH", "EMPTY") and not o.name.startswith(MARK)]
    return [rig] + [o for o in bpy.context.scene.objects if o.type == "MESH" and (o.find_armature() == rig or o.parent == rig)]


def export(file, objects, kit):
    file = Path(file).resolve()
    file.parent.mkdir(parents=True, exist_ok=True)
    kind = file.suffix.lower()
    if kind == ".blend":
        bpy.ops.wm.save_as_mainfile(filepath=str(file), copy=True, compress=True)
    else:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objects:
            o.select_set(True)
        if kind == ".fbx":
            packed = any(i.packed_file for i in bpy.data.images)
            bpy.ops.export_scene.fbx(filepath=str(file), use_selection=True, object_types={"ARMATURE", "MESH", "EMPTY"},
                                     add_leaf_bones=False, mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False,
                                     path_mode="COPY" if packed else "AUTO", embed_textures=packed)
        else:
            bpy.ops.export_scene.gltf(filepath=str(file), use_selection=True, export_morph_normal=False)
    text = next((p for p in (kit.folder / "LICENSE", kit.folder.parent / "LICENSE") if p.exists()), None)
    notice = text.read_text() if text else (Path(__file__).resolve().parents[2] / "Docs/Notices/ICT-FaceKit.txt").read_text()
    file.with_suffix(".LICENSE.txt").write_text(notice)


def hand_marks(kit):
    """The kit's own landmarks under the face finder's numbers, for characters whose points are placed by hand."""
    p = kit.rest[kit.landmarks]
    out = np.full((478, 3), np.nan)
    for number, mine in {2: 33, 0: 51, 37: 50, 267: 52, 39: 49, 269: 53, 17: 57, 84: 58, 314: 56, 181: 59, 405: 55, 61: 48,
                         291: 54, 133: 39, 33: 36, 362: 42, 263: 45, **{b: a for a, b in MARKS.values()}}.items():
        out[number] = p[mine]
    out[164] = (p[33] + p[51]) / 2
    for (up, low), lids, brow in (((UPPER_LID["Right"], LOWER_LID["Right"]), ((37, 41), (38, 40)), (19, 20)),
                                  ((UPPER_LID["Left"], LOWER_LID["Left"]), ((44, 46), (43, 47)), (24, 23))):
        for n, ((a, b), c) in enumerate(zip(lids, brow)):
            out[up[n + 1]], out[low[n + 1]] = (p[a] + p[c]) / 2, 2 * p[b] - p[a]
    return out


def placed(scene):
    return {o.name[len(MARK):].split(".")[0]: np.array(o.matrix_world.translation) for o in scene.objects if o.name.startswith(MARK)}


def from_hand(ch, kit, hand):
    """World to kit space and all needed points from the points a person placed."""
    kit_marks = hand_marks(kit)
    names = [n for n in MARKS if n in hand]
    a = np.stack([kit_marks[MARKS[n][1]] for n in names])
    b = np.stack([hand[n] for n in names])
    world = similarity(b, a)
    s, r, t = world
    if np.median(np.linalg.norm(s * b @ r.T + t - a, axis=1)) > 2:
        raise Unsuitable("The points placed by hand do not form a face. Left and right are the character's own left and right.")
    near = (np.abs(s * ch.co @ r.T + t - [0, 0, 3]) < [13, 15, 14]).all(1)
    surface = Surface(s * ch.co @ r.T + t, ch.tri[near[ch.tri].all(1)])
    aim = s * b @ r.T + t
    marks = np.full_like(kit_marks, np.nan)
    have = np.isfinite(kit_marks).all(1)
    face, w, _ = surface.nearest(Warp(a, aim)(kit_marks[have]))
    marks[have] = at(surface.co, surface.tris[face], w)
    return world, marks, kit_marks, (a, aim)


def save_marks(file, ch, kit, world, marks):
    """Write a copy of the scene with a named point on every place that matters, to be moved by hand."""
    if world is None:
        co = ch.co
        top, tall = co[:, 2].max(), np.ptp(co[:, 2])
        head = tall if tall < 1.8 * np.ptp(co[:, 0]) else tall / 7.5
        s = 24 / head
        world = s, FRONT, -FRONT @ np.r_[np.median(co[co[:, 2] > top - head], 0)[:2], top - .55 * head] * s
        marks = np.full((478, 3), np.nan)
        for a, b in MARKS.values():
            marks[b] = kit.rest[kit.landmarks[a]]
    s, r, t = world
    for name, (_, number) in MARKS.items():
        old = bpy.data.objects.get(MARK + name)
        if old:
            continue
        o = bpy.data.objects.new(MARK + name, None)
        o.empty_display_type, o.empty_display_size, o.show_name, o.show_in_front = "SPHERE", .22 / s, True, True
        o.location = (marks[number] - t) @ r / s
        bpy.context.scene.collection.objects.link(o)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(file).resolve()), copy=True, compress=True)


def read(file):
    """Open the input. The file itself is never written to."""
    file = Path(file)
    if not file.exists():
        raise Unsuitable(f"There is no file {file}.")
    kind = file.suffix.lower()
    if kind == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(file.resolve()))
        return
    if kind not in (".fbx", ".glb", ".gltf", ".vrm"):
        raise Unsuitable(f"{file.name} is not a .blend, .fbx, .glb or .vrm file.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if kind == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(file.resolve()))
    else:
        bpy.ops.import_scene.gltf(filepath=str(file.resolve()))


def find_kit(given, near):
    if given:
        return Path(given)
    places = [os.environ.get("ICT_FACEKIT"), "ICT-FaceKit", Path(__file__).resolve().parent / "ICT-FaceKit"]
    if near:
        places.append(Path(near).resolve().parent / "ICT-FaceKit")
    return next((Path(p) for p in places if p and Path(p).is_dir()), Path("ICT-FaceKit"))


def plain(name):
    return re.sub(r"[^a-z]", "", re.sub(r"left$", "l", re.sub(r"right$", "r", name.lower())))


def run(a):
    if a.input:
        read(a.input)
    kit = Kit(find_kit(a.kit, a.input or bpy.data.filepath))
    objects = [o for o in bpy.context.scene.objects if o.visible_get() and (not a.only or o.name in a.only)]
    rigs = {o.find_armature() for o in objects if o.type == "MESH"} - {None}
    was = {rig: rig.data.pose_position for rig in rigs}
    for rig in rigs:
        rig.data.pose_position = "REST"
    bpy.context.view_layer.update()
    ch = Character(objects)
    has = {plain(k.name): k.name for o in ch.objects if o.data.shape_keys for k in o.data.shape_keys.key_blocks}
    other = [has[plain(n)] for n in NAMES if plain(n) in has and has[plain(n)] != n]
    if not a.replace and sum(plain(n) in has for n in NAMES) == len(NAMES):
        raise Unsuitable("This character already has all 51 shapes" + (f' under other names, such as "{other[0]}". Afterform Face can use '
                         "them through its Rename setting" if other else "") + ". Nothing was changed. Use --replace to make them anew.")
    hand = {k: v for k, v in placed(bpy.context.scene).items() if k in MARKS}
    tmp = Path(tempfile.mkdtemp(prefix="afface"))
    studio = None
    try:
        world = marks = None
        try:
            studio = Studio.of(ch)
            studio.pose(ch.co, ch.tri, ch.one)
            if set(MARKS) <= set(hand):
                world, marks, kit_marks, fixed = from_hand(ch, kit, hand)
                spread = np.zeros(len(marks))
            else:
                rough, kit_marks = find_head(ch, studio, kit, tmp, a.model)
                world, marks, spread, _ = fine_marks(ch, studio, rough, kit_marks, tmp, a.model)
                fixed = None
                if np.nanmedian(spread) > .3:
                    raise Unsuitable("Something like a face was found, but its eyes, nose and mouth are not clear enough to place. "
                                     "If it is a face, place its points by hand: run this again with --marks marks.blend.")
                for name, p in hand.items():
                    marks[MARKS[name][1]] = world[0] * p @ world[1].T + world[2]
                    spread[MARKS[name][1]] = 0
        except Unsuitable:
            if not a.marks:
                raise
        if a.marks:
            studio.close()
            studio = None
            for rig, pose in was.items():
                rig.data.pose_position = pose
            save_marks(a.marks, ch, kit, world, marks)
            say(f"Wrote {a.marks} with {len(MARKS)} points named {MARK}... " + (
                "at the places found." if world is not None else "near the head. The face was not found, so move each point into place."))
            say("Open it in Blender, move the points onto the face, save, and run this again on that file.")
            return
        work = Work(ch, kit, world, marks, spread, kit_marks, fixed)
        work.check()
        say("Moving parts:", ", ".join(f"{k} ({v} points)" for k, v in work.roles.items()))
        for k, v in work.numbers.items():
            say(" ", k + ":", *(v if isinstance(v, tuple) else (v,)))
        if a.sheet:
            sheet(work, studio, a.sheet, tmp, colour="SINGLE" if a.clay else "TEXTURE")
        if a.sheet_all:
            sheet(work, studio, a.sheet_all, tmp, [(n, {n: 1}) for n in NAMES], 300, "SINGLE" if a.clay else "TEXTURE")
        studio.close()
        studio = None
        face, made, kept = write_shapes(work, a.replace)
        for rig, pose in was.items():
            rig.data.pose_position = pose
        if a.out:
            export(a.out, family(work), kit)
        if other:
            work.notes.append(f'The character also has shapes under other names, such as "{other[0]}". They were left as they are.')
        if kept:
            work.notes.append(f"Kept the character's own {', '.join(kept)}. Use --replace to make them anew.")
        for note in work.notes:
            say("Note:", note)
        if a.report:
            Path(a.report).write_text(json.dumps(dict(object=face.name, made=int(made), kept=kept, notes=work.notes, parts=work.roles,
                                                      measures=work.numbers), indent=1))
        say(f'Done: {made} shapes on "{face.name}"' + (f", saved to {a.out}. Keep the licence file next to it." if a.out else "."))
        return work
    finally:
        if studio:
            studio.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="add_shapes.py", description="Add the 51 usual face shapes to a character.")
    p.add_argument("input", nargs="?", help=".blend, .fbx, .glb or .vrm; leave out to use the file open in Blender")
    p.add_argument("--out", help="where to save the character: .fbx, .glb or .blend")
    p.add_argument("--kit", help="folder of ICT-FaceKit (default: ICT-FaceKit here or next to the character)")
    p.add_argument("--sheet", help="save a labelled picture of the main expressions")
    p.add_argument("--sheet-all", help="save a labelled picture of all 51 shapes")
    p.add_argument("--clay", action="store_true", help="draw the pictures in one plain colour")
    p.add_argument("--report", help="save the measurements as .json")
    p.add_argument("--marks", help="only write this .blend with named points on the face, to correct by hand")
    p.add_argument("--only", action="append", help="use only this object; repeat for more")
    p.add_argument("--replace", action="store_true", help="also remake shapes the character already has")
    p.add_argument("--model", help="face_landmarker.task, if this computer is offline")
    a = p.parse_args(args)
    if not (a.out or a.sheet or a.sheet_all or a.marks or a.report):
        p.error("say where to save the result with --out character_face.fbx")
    source = Path(a.input or bpy.data.filepath or ".").resolve()
    for target in (a.out, a.marks):
        if target and Path(target).resolve() == source:
            p.error("the output is the input file; choose another name, so your original stays as it is")
    if a.out and Path(a.out).suffix.lower() not in (".fbx", ".glb", ".blend"):
        p.error("--out must end in .fbx, .glb or .blend")
    try:
        run(a)
    except Unsuitable as reason:
        print("\nCANNOT ADD SHAPES:", reason, "\n", flush=True)
        sys.exit(2)


if __name__ == "__main__":
    main()

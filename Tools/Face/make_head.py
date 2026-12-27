"""Make a test head with all the usual face shapes from the ICT Face Model Light (USC, MIT licence).

git clone https://github.com/USC-ICT/ICT-FaceKit
blender -b --factory-startup --python Tools/Face/make_head.py -- ICT-FaceKit Head.fbx [seed]

The kit's look shapes move only the lids, so the eyeballs' turn is added to them here, and each blink is
made to meet the lower lid. A seed gives another face from the kit's 100 identity shapes.
"""
import glob
import re
import sys
from pathlib import Path

import bpy
import numpy as np

# Shells for special eye materials, and lashes that are a solid strip without their texture.
SKIP = ("M_LacrimalFluid", "M_EyeBlend", "M_EyeOcclusion", "M_EyeLashes")
COLOURS = {"M_Teeth": (.7, .66, .56), "M_GumsTongue": (.45, .14, .13), "M_Pupil": (.005, .005, .005)}
LOOK = {"eyeLookOut": 32, "eyeLookIn": 32, "eyeLookUp": 24, "eyeLookDown": 28}  # degrees at full strength


def vertices(path):
    return np.array([line.split()[1:4] for line in open(path) if line.startswith("v ")], "f8")


def read(folder):
    uv, faces, corners, material, names = [], [], [], [], []
    for line in open(folder / "generic_neutral_mesh.obj"):
        if line.startswith("vt "):
            uv.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("usemtl"):
            name = line.split()[1]
            if name not in names:
                names.append(name)
            now = names.index(name)
        elif line.startswith("f "):
            parts = [x.split("/") for x in line.split()[1:]]
            faces.append([int(p[0]) - 1 for p in parts])
            corners.append([int(p[1]) - 1 for p in parts])
            material.append(now)
    return np.array(uv), faces, corners, material, names


def turn(yaw, pitch):
    y, p = np.radians([yaw, pitch])
    a = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    return a @ np.array([[1, 0, 0], [0, np.cos(p), np.sin(p)], [0, -np.sin(p), np.cos(p)]])


def seal(rest, blink, sign, skin, lashes):
    """Stretch one blink so the upper lid just reaches the lower one."""
    moved = skin[np.abs(blink[skin]).max(1) > 1e-3]
    shut = rest + blink
    x = shut[:, 0] * sign
    upper = moved[blink[moved, 1] < -.35]
    lower = moved[(np.abs(blink[moved, 1]) < .12) & (rest[moved, 1] < np.median(rest[upper, 1]))]
    at = np.linspace(x[upper].min() - .1, x[upper].max() + .1, 40)
    gap, reach = np.full(40, np.nan), np.full(40, np.nan)
    for i, c in enumerate(at):
        a, b = upper[np.abs(x[upper] - c) < .14], lower[np.abs(x[lower] - c) < .14]
        if len(a) and len(b):
            edge = a[shut[a, 1].argmin()]
            gap[i], reach[i] = shut[edge, 1] - shut[b, 1].max(), -blink[edge, 1]
    ok = np.isfinite(gap)
    scale = 1 + np.clip(np.interp(at, at[ok], gap[ok]) + .02, 0, None) / np.maximum(np.interp(at, at[ok], reach[ok]), .25)
    scale = np.convolve(np.pad(scale, 2, "edge"), np.ones(5) / 5, "valid")
    both = np.r_[moved, lashes]
    both = both[blink[both, 1] < -.02]
    out = blink.copy()
    out[both] *= np.interp(x[both], at, scale)[:, None]
    return out


def main(kit, target, seed=None):
    folder = Path(kit) / "FaceXModel"
    uv, faces, corners, material, names = read(folder)
    base = vertices(folder / "generic_neutral_mesh.obj")
    rest = base.copy()
    if seed is not None:
        weights = np.random.RandomState(int(seed)).randn(24) * .62
        for w, path in zip(weights, sorted(glob.glob(str(folder / "identity*.obj")))):
            rest += w * (vertices(path) - base)
    part = {n: np.unique([v for f, m in zip(faces, material) if names[m] == n for v in f]) for n in names}
    # The kit's iris lies behind a clear cornea. Open the white of the eye there and give the pupil its own
    # material, so the eyes can be read with plain colours too.
    names.append("M_Pupil")
    clear = set()
    for side in ("Left", "Right"):
        p = rest[part["M_Sclera" + side]]
        centre = np.linalg.lstsq(np.c_[2 * p, np.ones(len(p))], (p ** 2).sum(1), rcond=None)[0][:3]
        for i, m in enumerate(material):
            if names[m] in ("M_Sclera" + side, "M_Iris" + side):
                x, y, z = rest[faces[i]].mean(0) - centre
                if names[m] == "M_Sclera" + side and z > 0 and np.hypot(x, y) < .62:
                    clear.add(i)
                elif names[m] == "M_Iris" + side and z > 0 and np.hypot(x, y) < .22:
                    material[i] = names.index("M_Pupil")
    shapes = {}
    for path in sorted(folder.glob("*.obj")):
        if re.match("identity|generic|PupilDilate|cheekRaiser", path.stem):
            continue
        name = path.stem.replace("_L", "Left").replace("_R", "Right")
        shapes[name] = vertices(path) - base
    for side, sign in (("Left", 1), ("Right", -1)):
        ball = np.r_[part["M_Sclera" + side], part["M_Iris" + side]]
        p = rest[part["M_Sclera" + side]]
        centre = np.linalg.lstsq(np.c_[2 * p, np.ones(len(p))], (p ** 2).sum(1), rcond=None)[0][:3]
        for key, degrees in LOOK.items():
            yaw = {"eyeLookOut": sign, "eyeLookIn": -sign}.get(key, 0) * degrees
            pitch = {"eyeLookUp": 1, "eyeLookDown": -1}.get(key, 0) * degrees
            q = rest[ball] - centre
            shapes[key + side][ball] = q @ turn(yaw, pitch).T - q
        shapes["eyeBlink" + side] = seal(rest, shapes["eyeBlink" + side], sign, part["M_Face"], part["M_EyeLashes"])
    # The usual list has one shape for the middle of the brows and one for both cheeks.
    for name in ("browInnerUp", "cheekPuff"):
        shapes[name] = shapes.pop(name + "Left") + shapes.pop(name + "Right")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = .01  # centimetres, as Unreal has it
    keep = [i for i, m in enumerate(material) if names[m] not in SKIP and i not in clear]
    used = np.unique([v for i in keep for v in faces[i]])
    index = np.full(len(rest), -1)
    index[used] = np.arange(len(used))
    # From Y up and facing +Z to Z up and facing -Y.
    convert = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)
    mesh = bpy.data.meshes.new("Face")
    mesh.from_pydata(convert(rest[used]).tolist(), [], [index[faces[i]].tolist() for i in keep])
    layer = mesh.uv_layers.new(name="UV")
    layer.data.foreach_set("uv", (uv[np.concatenate([corners[i] for i in keep])] % 1).astype("f4").ravel())
    slots = [n for n in names if n not in SKIP]
    for n in slots:
        m = bpy.data.materials.new(n)
        m.diffuse_color = (*COLOURS.get(n, (.6, .45, .37)), 1)
        mesh.materials.append(m)
    mesh.polygons.foreach_set("material_index", [slots.index(names[material[i]]) for i in keep])
    mesh.polygons.foreach_set("use_smooth", [True] * len(keep))
    head = bpy.data.objects.new("Face", mesh)  # not "Head": importers rename a bone that shares it
    bpy.context.collection.objects.link(head)
    head.shape_key_add(name="Basis", from_mix=False)
    for name in sorted(shapes):
        key = head.shape_key_add(name=name, from_mix=False)
        key.value = 0
        key.data.foreach_set("co", convert(rest[used] + shapes[name][used]).astype("f4").ravel())

    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    joints = {"root": (0, 0, -19), "neck": (0, 4, -15), "head": (0, 1.5, -5)}
    last = None
    for name, at in joints.items():
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = at, (at[0], at[1], at[2] + 4)
        bone.parent, last = last, bone
    bpy.ops.object.mode_set(mode="OBJECT")
    # The neck takes up the turn between the chest and the skull.
    y = rest[used, 1] + .35 * np.minimum(0, rest[used, 2])
    ramp = lambda a, b: np.clip((y - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((y - a) / (b - a), 0, 1))
    high, low = ramp(-13, -7), ramp(-19, -13)
    for name, weight in (("root", 1 - low), ("neck", low * (1 - high)), ("head", low * high)):
        group = head.vertex_groups.new(name=name)
        for i in np.nonzero(weight > 1e-4)[0]:
            group.add([int(i)], float(weight[i]), "REPLACE")
    head.parent = rig
    head.modifiers.new("Rig", "ARMATURE").object = rig
    bpy.ops.export_scene.fbx(filepath=str(Path(target).resolve()), object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False)
    # The head is made from the kit, so the kit's notice goes wherever the head goes.
    notice = Path(target).with_suffix(".LICENSE.txt")
    notice.write_text((Path(kit) / "LICENSE").read_text())
    print("HEAD", target, len(used), "vertices", len(shapes), "shapes")


if __name__ == "__main__":
    main(*sys.argv[sys.argv.index("--") + 1:])

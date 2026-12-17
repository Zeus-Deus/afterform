"""Pose a right-hand shell with the Blender MPFB authoring rig. Only the hand
surface is retained. It is the basis for a fully covered, separate studio glove.
Run in the same isolated authoring environment as athletes.py.
"""

from pathlib import Path
import sys, math
import numpy as np
import bpy as b
from mathutils import Quaternion

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
sys.path.insert(0, str(R / "Tools/Lab"))
from base import create

obj, rig, _ = create("Theo")
bones = rig.data.bones


def joint(name):
    return np.array(bones[name + ".R"].head_local[:], float)


def unit(x):
    return x / np.linalg.norm(x)


wrist = joint("wrist")
mcp = np.array([joint(f"finger{i}-1") for i in range(2, 6)])
z = unit(0.5 * (mcp[0] + mcp[2]) - wrist)
x = mcp[-1] - mcp[0]
x = unit(x - z * (x @ z))
y = unit(np.cross(z, x))
frame = np.stack([x, y, z], axis=1)


def local(v):
    return (np.array(v) - wrist) @ frame * 100


assert np.linalg.det(frame) > 0.999
sub = obj.modifiers.new("Glove fit", "SUBSURF")
sub.levels = 2
sub.render_levels = 2
sub.uv_smooth = "PRESERVE_BOUNDARIES"
# Local X flexion and small individual sideways offsets; preserve knuckle order.
settings = {
    "Rest": ([8, 10, 9], [9, 9, 7], [12, 14, 9], [15, 17, 13], [19, 20, 16]),
    "Point": ([22, 23, 14], [1, 1, 1], [38, 55, 26], [46, 58, 27], [51, 57, 31]),
    "Spread": ([1, 4, 0], [1, 1, 0], [2, 2, 1], [3, 3, 2], [5, 4, 2]),
    "Clasp": ([31, 29, 25], [28, 49, 26], [32, 52, 30], [36, 55, 33], [36, 59, 32]),
    "Fist": ([19, 22, 22], [58, 74, 45], [60, 77, 47], [63, 76, 50], [65, 73, 53]),
}
poses = {}
ids = None
for label, pose in settings.items():
    for i, angles in enumerate(pose):
        for k, r in enumerate(angles):
            bn = rig.pose.bones[f"finger{i + 1}-{k + 1}.R"]
            bn.rotation_mode = "QUATERNION"
            bn.rotation_quaternion = Quaternion((1, 0, 0), math.radians(r))
    b.context.view_layer.update()
    dg = b.context.evaluated_depsgraph_get()
    me = b.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    coords = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", coords)
    xyz = local(coords.reshape(-1, 3))
    if ids is None:
        me.calc_loop_triangles()
        tris = np.array([q.vertices[:] for q in me.loop_triangles])
        loops = np.array([q.loops[:] for q in me.loop_triangles])
        sel = (xyz[:, 2] > -4.1) & (xyz[:, 2] < 25) & (np.linalg.norm(xyz[:, :2], axis=1) < 13)
        take = sel[tris].all(1)
        ids, inv = np.unique(tris[take], return_inverse=True)
        faces = inv.reshape(-1, 3)
        uv = np.array([a.uv[:] for a in me.uv_layers.active.data])[loops[take]]
        # Per-finger local rig weights follow the evaluated surface through subdivision.
        lookup = {
            g.index: int(g.name[6]) if g.name.startswith("finger") and g.name.endswith(".R") else 0
            for g in obj.vertex_groups
        }
        weights = np.zeros((len(ids), 6))
        for j, k in enumerate(ids):
            for g in me.vertices[int(k)].groups:
                i = lookup[g.group]
                if i:
                    weights[j, i] += g.weight
        weights = np.minimum(1.0, weights)
        print(
            "AF BASE",
            len(ids),
            len(faces),
            np.percentile(xyz[ids], [0, 100], axis=0).round(2).tolist(),
            "uv",
            np.round([uv.min((0, 1)), uv.max((0, 1))], 5).tolist(),
        )
    poses[label] = xyz[ids]
    tips = [local(rig.pose.bones[f"finger{i}-3.R"].tail[:]) for i in range(1, 6)]
    print("AF TIPS", label, np.round(tips, 2).tolist())
    b.data.meshes.remove(me)
np.savez_compressed(C / "glove_pose.npz", f=faces, uv=uv, weights=weights, **poses)

"""Describe UV and attachment coordinates of the finished, fitted mesh for accessory fitting."""

from pathlib import Path
import bpy as b, numpy as np

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
for name in ["Mira", "Theo"]:
    b.ops.wm.open_mainfile(filepath=str(C / (name + ".blend")))
    o = next(ob for ob in b.context.scene.objects if ob.type == "MESH")
    mesh = o.data
    P = np.array([v.co[:] for v in mesh.vertices])
    mesh.calc_loop_triangles()
    V = np.array([f.vertices[:] for f in mesh.loop_triangles])
    S = np.array([f.material_index for f in mesh.loop_triangles])
    UV = np.array([t.uv[:] for t in mesh.uv_layers.active.data])
    F = np.array([f.loops[:] for f in mesh.loop_triangles])
    w = np.zeros((len(P), len(o.vertex_groups)))
    for v in mesh.vertices:
        for g in v.groups:
            w[v.index, g.group] = g.weight
    np.savez(
        C / (name + "_extras.npz"),
        p=P,
        f=V,
        materials=S,
        uv=UV[F],
        w=w,
        blink=np.array([v.co[:] for v in mesh.shape_keys.key_blocks["Blink"].data]) - P,
    )
    for i, slot in enumerate(mesh.materials):
        ids = np.unique(V[S == i])
        p = P[ids]
        print(name, slot.name, len(ids), ids.min(), ids.max(), p.min(0).round(2), p.max(0).round(2))
    print(list(o.vertex_groups.keys()))

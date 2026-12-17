import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from base import *

for name in ["Mira", "Theo"]:
    o, s, parts = create(name)
    for n in ("Base", "Eyebrows", "Eyelashes", "Eyes"):
        ob = parts[n]
        dg = b.context.evaluated_depsgraph_get()
        me = b.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        P = np.array([v.co[:] for v in me.vertices])
        print(name, n, "min/max", P.min(0).round(4), P.max(0).round(4))
        V = list(ob.vertex_groups.keys())
        if n == "Base":
            for g in [
                "orbicularis03.L",
                "orbicularis04.L",
                "oculi01.L",
                "levator03.L",
                "levator06.L",
                "eye.L",
                "oris03.L",
                "oris07.L",
                "risorius03.L",
            ]:
                if g not in V:
                    continue
                j = V.index(g)
                W = np.array([sum(w.weight for w in v.groups if w.group == j) for v in me.vertices])
                q = P[W > 0.25]
                if len(q):
                    print(g, len(q), np.round(q.min(0), 4), np.round(q.max(0), 4), "max", W.max().round(2))
            for bone in ["eye.L", "orbicularis03.L", "orbicularis04.L", "levator06.L", "oculi01.L"]:
                a = s.data.bones[bone]
                print(bone, "head/tail", np.round([a.head_local[:], a.tail_local[:]], 4))
        if n == "Eyes":
            q = P[P[:, 0] > 0]
            cen = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q**2).sum(1), rcond=None)[0][:3]
            print("center", cen, "rad", np.median(np.linalg.norm(q - cen, axis=1)))

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from base import *

for name in ["Mira", "Theo"]:
    body, rig, parts = create(name)
    for o in parts.values():
        for md in o.modifiers:
            md.show_viewport = False
    b.context.view_layer.update()
    for n, o in parts.items():
        me = b.data.meshes.new_from_object(
            o.evaluated_get(b.context.evaluated_depsgraph_get()),
            preserve_all_data_layers=True,
            depsgraph=b.context.evaluated_depsgraph_get(),
        )
        X = np.array([v.co[:] for v in me.vertices])
        G = list(o.vertex_groups.keys())
        if n == "Base":
            I = np.array([any(G[w.group] == "body" for w in v.groups) for v in me.vertices])
            X = X[I]
            print("AF groups", G[-88:])
            for z in np.arange(0.68, 1.41, 0.03):
                xx = X[(abs(X[:, 0]) < 0.17) & (abs(X[:, 2] - z) < 0.018)]
                if len(xx):
                    print(
                        "AF",
                        name,
                        round(float(z), 2),
                        np.round([xx[:, 1].min(), xx[:, 1].max(), xx[:, 0].max()], 3),
                    )
        print(
            "AF",
            n,
            len(me.vertices),
            len(X),
            np.round(X.min(0), 3),
            np.round(X.max(0), 3),
            np.round(np.mean(X, 0), 3),
            list(me.uv_layers.keys()),
        )
        if n == "Clothes":
            print("AF shoe groups", G[:15])
            print("AF shoe", np.histogram(X[:, 2], bins=14))
    print("AF fingers", [x for x in rig.data.bones.keys() if x.startswith("finger")][:25])

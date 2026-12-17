"""Merge fitted detail into the original shape keys. No change to body positions, indices or binding files."""

from pathlib import Path
import bpy as b, numpy as np

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
dest = R / "SourceArt/Lab"


def finish(n):
    b.ops.wm.open_mainfile(filepath=str(C / (n + ".blend")))
    o = next(ob for ob in b.context.scene.objects if ob.type == "MESH")
    arm = o.parent
    old = o.data
    d = np.load(C / (n + "_tailor.npz"))
    p = d["p"]
    w = d["w"]
    start = len(old.vertices)
    orig = np.array([v.co[:] for v in old.vertices], float)
    assert np.array_equal(p[:53514], orig[:53514])
    faces = [f.vertices[:] for f in old.polygons] + [tuple(q) for q in d["added"].tolist()]
    uv = np.vstack((np.array([t.uv[:] for t in old.uv_layers.active.data]), d["uv"].reshape(-1, 2)))
    mats = np.r_[[f.material_index for f in old.polygons], d["slot"]].astype("i")
    mesh = b.data.meshes.new(n + "_tailored")
    mesh.from_pydata(p.tolist(), [], faces)
    mesh.update()
    assert not mesh.validate()
    mesh.shade_smooth()
    for mat in old.materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set("material_index", mats)
    layer = mesh.uv_layers.new(name="SurfaceUV")
    assert len(layer.data) == len(uv)
    layer.data.foreach_set("uv", uv.astype("f").ravel())
    # Keep vertex groups independent of material order. Mesh reassignment can restore an empty group table.
    names = [g.name for g in o.vertex_groups]
    o.data = mesh
    o.vertex_groups.clear()
    for i, name in enumerate(names):
        g = o.vertex_groups.new(name=name)
        ones = np.nonzero(w[:, i] == 1.0)[0].tolist()
        if ones:
            g.add(ones, 1.0, "REPLACE")
        for k in np.nonzero((w[:, i] > 0) & (w[:, i] != 1.0))[0]:
            g.add([int(k)], float(w[k, i]), "REPLACE")
    lids = np.load(C / (n + "_lid_arc.npy"))
    effort = np.load(C / (n + "_effort.npz"))
    brow = np.load(C / (n + "_brow.npz"))
    for oldkey in list(old.shape_keys.key_blocks) + ["LookUp", "LidArc", "Exhale", "Brace", "BrowL", "BrowR"]:
        label = oldkey if isinstance(oldkey, str) else oldkey.name
        key = o.shape_key_add(name=label, from_mix=False)
        key.slider_min = -1.0
        key.slider_max = 1.0
        key.value = 0.0
        target = p.copy()
        if label in ("BrowL", "BrowR"):
            key.slider_min = -.58
            target[:start] += brow[label]
        elif label in ("Exhale", "Brace"):
            key.slider_min = 0.0
            target[:start] += effort[label]
        elif label == "LidArc":
            target[:start] += lids
        elif label in ("Look", "LookUp"):
            target[:start] += d["look" if label == "Look" else "up"]
        elif label != "Basis":
            original = np.empty(start * 3, dtype=np.float32)
            oldkey.data.foreach_get("co", original)
            target[:start] += original.reshape(-1, 3) - orig
            if label == "Legs":
                target[: len(d["legs"])] += d["legs"]
        key.data.foreach_set("co", target.astype("f").ravel())
    b.context.view_layer.update()
    b.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    o.select_set(True)
    b.context.view_layer.objects.active = o
    b.context.preferences.filepaths.save_version = 0
    assert len(o.data.materials) == 6 and len(o.vertex_groups) == 20
    assert o.data.shape_keys.key_blocks.get("LookUp") and len(o.data.shape_keys.key_blocks) > 39
    out = dest / ("SK_" + n + ".fbx")
    b.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        apply_unit_scale=True,
        use_mesh_modifiers=False,
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
    )
    b.ops.wm.save_as_mainfile(filepath=str(C / (n + "_finished.blend")))
    print(
        "AF tailored",
        n,
        len(p),
        "vertices",
        len(faces),
        "faces",
        len(o.data.shape_keys.key_blocks) - 1,
        "morphs",
    )


for n in ("Mira", "Theo"):
    finish(n)

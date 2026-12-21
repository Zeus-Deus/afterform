"""Blender background authoring of two reusable scan meshes. UE's legacy FBX import mirrors Blender Y."""

import argparse
import math
import sys
from pathlib import Path

import bpy as b
import numpy as np

root = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("inputs", type=Path)
p.add_argument("--out", type=Path, default=root / "SourceArt/Shoal")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
a.out.mkdir(exist_ok=True, parents=True)


def check(obj, ceiling):
    m = obj.data
    m.calc_loop_triangles()
    count = len(m.loop_triangles)
    assert ceiling * 0.75 < count < ceiling * 1.25, count
    assert len(m.uv_layers) == 1
    uv = np.empty(len(m.loops) * 2, "f")
    m.uv_layers.active.data.foreach_get("uv", uv)
    assert np.isfinite(uv).all() and np.quantile(uv, 0.99) > 0.83
    pos = np.empty(len(m.vertices) * 3, "f")
    m.vertices.foreach_get("co", pos)
    pos = pos.reshape(-1, 3)
    print(
        "SHOAL SCAN",
        obj.name,
        count,
        "triangles, bounds",
        pos.min(0).round(2),
        pos.max(0).round(2),
        flush=True,
    )
    assert np.isfinite(pos).all() and np.max(np.abs(pos)) < 260 and pos[:, 2].max() > 82
    return pos


for key, name, ceiling in [("coast_rocks_05", "CapeRock", 56200), ("boulder_01", "Basalt", 10600)]:
    b.ops.wm.read_factory_settings(use_empty=True)
    scene = b.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    b.ops.import_scene.gltf(filepath=str(a.inputs / "mesh" / key / (key + ".gltf")))
    (o,) = [obj for obj in scene.objects if obj.type == "MESH"]
    b.context.view_layer.objects.active = o
    o.select_set(True)
    o.data.materials.clear()
    o.data.materials.append(b.data.materials.new(name))
    o.name = o.data.name = "SM_" + name
    # glTF uses quaternion rotation mode. Bake a right-handed local (-Z,-X,Y) before UE mirrors Y.
    o.rotation_mode = "XYZ"
    o.rotation_euler[2] -= math.pi / 2
    o.scale = (100.0,) * 3
    b.ops.object.transform_apply(location=True, rotation=True, scale=True)
    scene.unit_settings.scale_length = 0.01
    m = o.data
    b.ops.object.mode_set(mode="EDIT")
    b.ops.mesh.select_all(action="SELECT")
    b.ops.mesh.remove_doubles(threshold=0.00005)
    b.ops.object.mode_set(mode="OBJECT")
    m.calc_loop_triangles()
    ratio = ceiling / len(m.loop_triangles)
    dec = o.modifiers.new("Survey proxy", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = ratio
    dec.use_collapse_triangulate = True
    b.ops.object.modifier_apply(modifier=dec.name)
    if o.data.has_custom_normals:
        b.ops.mesh.customdata_custom_splitnormals_clear()
    b.ops.object.shade_smooth()
    o.data.set_sharp_from_angle(angle=math.radians(61))
    expected = check(o, ceiling)
    target = (374.8, 403.9, 133.1) if name == "CapeRock" else (183.0, 127.2, 100.4)
    assert np.allclose(np.ptp(expected, axis=0), target, atol=2.0), "Wrong rotation relative to survey"
    dest = a.out / ("SM_" + name + ".fbx")
    b.ops.export_scene.fbx(
        filepath=str(dest),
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
    assert b"/home/" not in dest.read_bytes()
    b.ops.wm.read_factory_settings(use_empty=True)
    scene = b.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    b.ops.import_scene.fbx(filepath=str(dest), use_image_search=False)
    (fresh,) = [obj for obj in scene.objects if obj.type == "MESH"]
    actual = check(fresh, ceiling)
    assert np.allclose(expected.min(0), actual.min(0), atol=0.02) and np.allclose(
        expected.max(0), actual.max(0), atol=0.02
    )

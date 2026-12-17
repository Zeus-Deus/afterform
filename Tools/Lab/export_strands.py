"""Write editable, native Blender hair curves and an Unreal-ready static interchange file.

Use Blender 5.3 with --factory-startup. Data is in centimetres. The editable file is
in the actor's rest frame. The temporary export maps Blender's Y-up Alembic output
to Unreal's X, -Y, Z rest coordinates. In UE retain conversion rotation 0 and scale 1.
"""

from pathlib import Path
import bpy as b, numpy as np
from mathutils import Quaternion, Vector

R = Path(__file__).resolve().parents[2]
D = R / "SourceArt/Groom"
D.mkdir(exist_ok=True, parents=True)
for n in ("Mira", "Theo"):
    data = np.load(R / "Saved/Lab/Cache" / (n + "_groom.npz"))
    p = data["p"]
    r = data["radius"]
    zones = data["zone"]
    count, stride, _ = p.shape
    b.ops.wm.read_factory_settings(use_empty=True)
    scene = b.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    b.context.preferences.filepaths.save_version = 0
    curves = b.data.hair_curves.new("GR_" + n)
    ob = b.data.objects.new("GR_" + n, curves)
    b.context.collection.objects.link(ob)
    curves.add_curves([stride] * count)
    curves.set_types(type="POLY")
    curves.attributes.new("radius", "FLOAT", "POINT")
    curves.attributes["radius"].data.foreach_set("value", r.ravel())
    curves.position_data.foreach_set("vector", p.ravel())
    curves.attributes.new("area", "INT", "CURVE")
    curves.attributes["area"].data.foreach_set("value", zones.astype("i"))
    ob["Zones"] = "0 front, 1 crown, 2 temples, 3 rear, 4 baby hair"
    ob["Fit"] = "Rest frame of SK_" + n + ". Coordinates in cm. Keep the existing fitted mesh as underlayer."
    ob["Export"] = "Run Tools/Lab/export_strands.py to regenerate. The .abc is already in Unreal axes."
    b.context.view_layer.objects.active = ob
    ob.select_set(True)
    b.context.view_layer.update()
    mat = b.data.materials.new("Chestnut" if n == "Mira" else "Espresso")
    mat.use_nodes = True
    mat.diffuse_color = (0.061, 0.026, 0.014, 1) if n == "Mira" else (0.038, 0.017, 0.010, 1)
    mat.node_tree.nodes.clear()
    shader = mat.node_tree.nodes.new("ShaderNodeBsdfHairPrincipled")
    out = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    out.location = (330, 0)
    shader.parametrization = "MELANIN"
    shader.inputs["Melanin"].default_value = 0.59 if n == "Mira" else 0.72
    shader.inputs["Roughness"].default_value = 0.36
    mat.node_tree.links.new(shader.outputs[0], out.inputs[0])
    curves.materials.append(mat)
    scene.render.engine = "CYCLES"
    for screen in b.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.clip_start = 0.1
                sp.clip_end = 1600
                sp.region_3d.view_distance = 40.0
                sp.region_3d.view_location = Vector((0, -5, 163 if n == "Mira" else 176.0))
                sp.region_3d.view_rotation = Quaternion((0.836, 0.523, -0.092, -0.138)).normalized()
                sp.shading.color_type = "MATERIAL"
                sp.overlay.show_overlays = False
    target = D / ("GR_" + n + ".blend")
    b.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
    # Alembic serializes radius as diameter and writes (x, z, -y). Feed (x, -z, -y).
    abc = p[:, :, [0, 2, 1]] * [1.0, -1.0, -1.0]
    curves.position_data.foreach_set("vector", abc.astype("f").ravel())
    curves.attributes.remove(curves.attributes["area"])
    curves.update_tag()
    b.context.view_layer.update()
    target = D / ("GR_" + n + ".abc")
    b.ops.wm.alembic_export(
        filepath=str(target),
        start=1,
        end=1,
        selected=True,
        export_hair=True,
        flatten=True,
        curves_as_mesh=False,
        export_custom_properties=False,
        as_background_job=False,
    )
    raw = target.read_bytes()
    for j in (0, 10, 250):
        assert (p[j] * [1, -1, 1]).astype("<f").tobytes() in raw, "Wrong rest coordinates"
        assert (r[j] * 2).astype("<f").tobytes() in raw, "Wrong strand diameter"
    print(
        "PASS: exported",
        n,
        count,
        "curves",
        count * stride,
        "positions",
        target.stat().st_size,
        "Alembic bytes",
    )

"""FBX and companion editable Blender file for the optional fitted swim caps."""

from pathlib import Path
import bpy as b
import numpy as np

R = Path(__file__).resolve().parents[2]
D = R / "SourceArt/Pool"
C = R / "Saved/Lab/Cache"
for name in ("Mira", "Theo"):
    b.ops.wm.read_factory_settings(use_empty=True)
    scene = b.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    data = np.load(C / (name + "_cap.npz"))
    n = "SM_" + name + "Cap"
    mesh = b.data.meshes.new(n)
    mesh.from_pydata(data["v"].tolist(), [], data["f"].tolist())
    mesh.update()
    assert not mesh.validate()
    mesh.shade_smooth()
    uv = mesh.uv_layers.new(name="SurfaceUV")
    uv.data.foreach_set("uv", data["uv"].astype("f").ravel())
    mat = b.data.materials.new(name + "Cap")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.385
    img = mat.node_tree.nodes.new("ShaderNodeTexImage")
    img.location = (-610, 240)
    mesh.materials.append(mat)
    ob = b.data.objects.new(n, mesh)
    scene.collection.objects.link(ob)
    b.context.view_layer.objects.active = ob
    ob.select_set(True)
    b.context.preferences.filepaths.save_version = 0
    b.ops.export_scene.fbx(
        filepath=str(D / (n + ".fbx")),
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
    img.image = b.data.images.load(str(D / (name + "Cap.png")))
    mat.node_tree.links.new(img.outputs[0], bsdf.inputs["Base Color"])
    img.image.filepath = "//" + name + "Cap.png"
    for screen in b.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.region_3d.view_distance = 40.0
                sp.region_3d.view_location = (0.0, -5.0, 164.0 if name == "Mira" else 177.0)
                sp.shading.type = "SOLID"
                sp.shading.color_type = "TEXTURE"
    b.ops.wm.save_as_mainfile(filepath=str(D / (n + ".blend")), relative_remap=False, compress=True)
    print("AF swim cap", name, len(mesh.vertices), len(mesh.polygons))

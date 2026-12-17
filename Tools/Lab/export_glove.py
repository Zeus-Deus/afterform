"""Create a portable one-bone morph prop independent of either athlete skeleton."""

from pathlib import Path
import bpy as b
import numpy as np

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
D = R / "SourceArt/Touch"
q = np.load(C / "glove_fit.npz")
p = q["Rest"]
f = q["f"]
uv = q["uv"]
n = "SK_StudioGlove"
b.ops.wm.read_factory_settings(use_empty=True)
scene = b.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.01
mesh = b.data.meshes.new("Pulse shell")
mesh.from_pydata(p.tolist(), [], f.tolist())
mesh.update()
assert not mesh.validate()
mesh.shade_smooth()
layer = mesh.uv_layers.new(name="SurfaceUV")
layer.data.foreach_set("uv", uv.astype("f").ravel())
mat = b.data.materials.new("StudioGlove")
mesh.materials.append(mat)
ob = b.data.objects.new(n, mesh)
scene.collection.objects.link(ob)
b.context.view_layer.objects.active = ob
ob.select_set(True)
ob.shape_key_add(name="Basis", from_mix=False)
for key in ("Point", "Spread", "Clasp", "Fist"):
    sk = ob.shape_key_add(name=key, from_mix=False)
    sk.slider_min = 0.0
    sk.slider_max = 1.0
    sk.value = 0.0
    sk.data.foreach_set("co", q[key].astype("f").ravel())
b.ops.object.armature_add(enter_editmode=True)
arm = b.context.object
arm.name = "Armature"
eb = arm.data.edit_bones[0]
eb.name = "glove_root"
eb.head = (0, 0, 0)
eb.tail = (0, 4, 0)
b.ops.object.mode_set(mode="OBJECT")
arm.show_in_front = False
ob.parent = arm
ob.modifiers.new("Wrist", "ARMATURE").object = arm
vg = ob.vertex_groups.new(name="glove_root")
vg.add(list(range(len(p))), 1.0, "REPLACE")
b.ops.object.select_all(action="DESELECT")
arm.select_set(True)
ob.select_set(True)
b.context.view_layer.objects.active = ob
b.context.view_layer.update()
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
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes.get("Principled BSDF")
wire = nt.links.new
for i, (suffix, pin) in enumerate([("", "Base Color"), ("_R", "Roughness"), ("_N", "Normal")]):
    node = nt.nodes.new("ShaderNodeTexImage")
    node.location = (-860, 345 - i * 345)
    fn = "Glove" + suffix + ".png"
    node.image = b.data.images.load(str(D / fn))
    node.image.filepath = "//" + fn
    if i:
        node.image.colorspace_settings.name = "Non-Color"
    if i == 2:
        normal = nt.nodes.new("ShaderNodeNormalMap")
        normal.location = (-478, -237)
        wire(node.outputs[0], normal.inputs["Color"])
        node = normal
    wire(node.outputs[0], bsdf.inputs[pin])
for screen in b.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            sp = area.spaces.active
            sp.region_3d.view_distance = 38.0
            sp.region_3d.view_location = (0.0, 0.0, 7.0)
            sp.region_3d.view_rotation = (0.7071, 0.7071, 0.0, 0.0)
            sp.overlay.show_overlays = False
            sp.shading.type = "SOLID"
            sp.shading.color_type = "TEXTURE"
b.ops.wm.save_as_mainfile(filepath=str(D / (n + ".blend")), relative_remap=False, compress=True)
print("AF glove", len(p), len(f), "verts / faces and four shape keys")

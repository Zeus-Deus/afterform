"""Verify the display hand after an independent load. It has no collision rig."""

import unreal as u

mesh = u.load_asset("/Game/Lab/Touch/SK_StudioGlove")
assert mesh
assert {str(a) for a in mesh.get_all_morph_target_names()} == {"Clasp", "Point", "Fist", "Spread"}
assert mesh.get_editor_property("skeleton") and len(mesh.get_editor_property("materials")) == 1
component = u.SkeletalMeshComponent()
component.set_skeletal_mesh_asset(mesh)
assert component.get_num_bones() == 1 and component.get_material(0).get_name() == "M_StudioGlove"
for key in ("Point", "Spread", "Clasp", "Fist"):
    component.set_morph_target(key, 0.85)
    assert abs(component.get_morph_target(key) - 0.85) < 1e-4
    component.clear_morph_targets()
assert 8.0 < mesh.get_bounds().box_extent.z < 19.0, mesh.get_bounds()
mat = component.get_material(0)
for usage in ("used_with_skeletal_mesh", "used_with_morph_targets"):
    assert mat.get_editor_property(usage), "Missing cooked permutation: " + usage
for channel, texture in [("BASE_COLOR", "Glove"), ("NORMAL", "Glove_N"), ("ROUGHNESS", "Glove_R")]:
    node = u.MaterialEditingLibrary.get_material_property_input_node(
        mat, getattr(u.MaterialProperty, "MP_" + channel)
    )
    assert node.get_editor_property("texture").get_name() == texture
print(
    "AF PASS independent hand mesh, one rigid wrist, four finger poses, three material maps",
    mesh.get_bounds(),
)

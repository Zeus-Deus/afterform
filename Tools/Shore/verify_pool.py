"""Reopen the authored natatorium mesh and shader paths in UE, not just the FBX."""

import unreal as u

root = "/Game/Hall/Shore/"
mesh = u.load_asset(root + "SM_Natatorium")
assert mesh, "No swimming pool structure for the ascent"
slots = set(
    str(slot.get_editor_property("material_slot_name"))
    for slot in mesh.get_editor_property("static_materials")
)
assert {
    "Deck",
    "Glaze",
    "Ash",
    "Abyss",
    "Chrome",
    "Day",
    "Charcoal",
    "Pennant",
    "Float",
    "Porcelain",
    "Oak",
    "Marker",
} <= slots, slots
for s in slots:
    assert mesh.get_material(mesh.get_material_index(s)).get_name() == "M_" + s
water = u.load_asset(root + "M_Lagoon")
assert water
assert water.get_editor_property("blend_mode") == u.BlendMode.BLEND_TRANSLUCENT
assert u.MaterialEditingLibrary.get_material_property_input_node(water, u.MaterialProperty.MP_OPACITY)
deep = u.load_asset(root + "M_Depth")
assert deep.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER
assert u.MaterialEditingLibrary.get_material_property_input_node(deep, u.MaterialProperty.MP_NORMAL)
assert u.MaterialEditingLibrary.get_material_property_input_node(
    deep, u.MaterialProperty.MP_EMISSIVE_COLOR
), "No local froth shading"
deck = u.load_asset(root + "M_Deck")
vectors = {str(k) for k in u.MaterialEditingLibrary.get_vector_parameter_names(deck)}
assert {"SupportA", "SupportB", *[f"Print{k}" for k in range(6)]} <= vectors, "No dynamic wet tracks"
print("PASS natatorium, moving shore, deck tracks and submerged visibility", sorted(slots), mesh.get_bounds())

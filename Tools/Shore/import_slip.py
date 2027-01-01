"""One plain two-sided cloth material that takes its colour from the vertices."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
folder, name = "/Game/Hall/Shore", "M_Slip"
path = f"{folder}/{name}"
if u.EditorAssetLibrary.does_asset_exist(path):
    mat = u.load_asset(path)
    E.delete_all_material_expressions(mat)
else:
    mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
assert mat
mat.set_editor_property("two_sided", True)
paint = E.create_material_expression(mat, u.MaterialExpressionVertexColor, -420, 0)
rough = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, 240)
rough.set_editor_property("parameter_name", "Roughness")
rough.set_editor_property("default_value", 0.45)
assert E.connect_material_property(paint, "", P.MP_BASE_COLOR)
assert E.connect_material_property(rough, "", P.MP_ROUGHNESS)
assert u.EditorAssetLibrary.save_loaded_asset(mat, False)
u.log("SLIP READY")
